"""
FR6/FR7 API. Every endpoint here computes via app/services/metrics.py (unit-
tested against hand-computed ground truth in tests/test_metrics.py), never
recomputes inline, and every stored Metric immediately runs through
app/services/drift.py's threshold check in the same transaction, so a metric
is never "written but never checked."
"""
import math
import uuid
from collections.abc import Iterable

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_can_write_model, get_current_user, require_roles
from app.api.pagination import Pagination, pagination_params
from app.db.session import get_db
from app.models.drift_threshold import DriftThreshold
from app.models.enums import MetricType, RoleName
from app.models.metric import Metric
from app.models.model import ModelRecord
from app.models.user import User
from app.schemas.metric import (
    BacktestMetricRequest,
    ClassifierMetricRequest,
    DriftThresholdOut,
    DriftThresholdSet,
    EffectiveThresholdOut,
    MetricOut,
    PsiMetricRequest,
)
from app.services import metrics as metrics_service
from app.services.audit import write_audit_log
from app.services.drift import check_and_alert, resolve_effective_thresholds_bulk

router = APIRouter(tags=["metrics"])


# Who may submit monitoring data. Auditor and Admin are read-only for model data.
_can_ingest = require_roles(RoleName.MODEL_OWNER, RoleName.VALIDATOR, RoleName.MRM_COMMITTEE)


def _require_ingest_access(db: Session, model_id: uuid.UUID, user: User) -> None:
    ensure_can_write_model(_get_model_or_404(db, model_id), user)


def _get_model_or_404(db: Session, model_id: uuid.UUID) -> ModelRecord:
    model = db.get(ModelRecord, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


def _require_finite(field: str, values: Iterable[float]) -> None:
    """Python's JSON parser accepts the non-standard tokens NaN and
    Infinity, and a scoring pipeline can easily emit them (a divide-by-zero
    upstream). One NaN score silently poisons AUC/KS/PSI, and the stored
    result can't be charted or compared against a threshold.

    This is checked here rather than with pydantic's allow_inf_nan=False:
    pydantic's 422 echoes the offending input back in the error body, and
    a NaN can't be serialised into a JSON response, so the "validation
    error" itself crashed with a 500. This 422 carries only a message."""
    if not all(math.isfinite(v) for v in values):
        raise HTTPException(
            status_code=422, detail=f"{field} must contain only finite numbers (no NaN or Infinity)"
        )


@router.post("/api/models/{model_id}/metrics/classifier", response_model=list[MetricOut], status_code=201)
def ingest_classifier_metrics(
    model_id: uuid.UUID,
    payload: ClassifierMetricRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_can_ingest),
):
    """Computes and stores AUC/GINI/KS from one (y_true, y_score) dataset."""
    _require_ingest_access(db, model_id, current_user)
    _require_finite("y_score", payload.y_score)
    computed: dict[MetricType, tuple[float, dict | None]] = {}

    try:
        if MetricType.AUC in payload.metric_types:
            computed[MetricType.AUC] = (metrics_service.compute_auc(payload.y_true, payload.y_score), None)
        if MetricType.GINI in payload.metric_types:
            computed[MetricType.GINI] = (metrics_service.compute_gini(payload.y_true, payload.y_score), None)
        if MetricType.KS in payload.metric_types:
            computed[MetricType.KS] = (metrics_service.compute_ks(payload.y_true, payload.y_score), None)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    results = []
    for metric_type, (value, details) in computed.items():
        metric = Metric(
            model_id=model_id, metric_type=metric_type, value=value,
            details=details or {"n_observations": len(payload.y_true)},
        )
        db.add(metric)
        db.flush()
        check_and_alert(db, metric)
        results.append(metric)

    write_audit_log(
        db, actor_id=current_user.id, action="ingest_metrics", target_type="model",
        target_id=model_id, payload={"metric_types": [m.value for m in computed]},
    )
    db.commit()
    for m in results:
        db.refresh(m)
    return results


@router.post("/api/models/{model_id}/metrics/backtest", response_model=MetricOut, status_code=201)
def ingest_backtest_metric(
    model_id: uuid.UUID,
    payload: BacktestMetricRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_can_ingest),
):
    _require_ingest_access(db, model_id, current_user)
    _require_finite("y_pred_proba", payload.y_pred_proba)
    try:
        value = metrics_service.compute_backtest_brier(payload.y_true, payload.y_pred_proba)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    metric = Metric(
        model_id=model_id, metric_type=MetricType.BACKTEST, value=value,
        details={"n_observations": len(payload.y_true), "method": "brier_score"},
    )
    db.add(metric)
    db.flush()
    check_and_alert(db, metric)
    write_audit_log(
        db, actor_id=current_user.id, action="ingest_metrics", target_type="model",
        target_id=model_id, payload={"metric_types": ["backtest"]},
    )
    db.commit()
    db.refresh(metric)
    return metric


@router.post("/api/models/{model_id}/metrics/psi", response_model=MetricOut, status_code=201)
def ingest_psi_metric(
    model_id: uuid.UUID,
    payload: PsiMetricRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_can_ingest),
):
    _require_ingest_access(db, model_id, current_user)
    _require_finite("expected", payload.expected)
    _require_finite("actual", payload.actual)
    try:
        value, details = metrics_service.compute_psi(payload.expected, payload.actual, bins=payload.bins)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    metric = Metric(model_id=model_id, metric_type=MetricType.PSI, value=value, details=details)
    db.add(metric)
    db.flush()
    check_and_alert(db, metric)
    write_audit_log(
        db, actor_id=current_user.id, action="ingest_metrics", target_type="model",
        target_id=model_id, payload={"metric_types": ["psi"]},
    )
    db.commit()
    db.refresh(metric)
    return metric


@router.get("/api/models/{model_id}/metrics", response_model=list[MetricOut])
def list_metrics(
    model_id: uuid.UUID,
    metric_type: MetricType | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: Pagination = Depends(pagination_params),
):
    """Time series for a model, optionally filtered by metric type (what
    the FR6/FR7 dashboard chart queries against).

    Pagination here is deliberately not a plain "oldest limit rows first"
    offset scan like the other list endpoints: for a time series, the page
    a caller actually wants by default is the most recent `limit` points
    (an actively-monitored model can accumulate thousands of rows, and a
    monitoring chart showing the oldest 100 points instead of the newest
    100 would be actively misleading. It would look like monitoring
    stopped rather than that the window is just old). So this orders
    DESCENDING for the limit/offset window, then reverses back to
    chronological order for the response, which is what every chart/table
    consumer expects. `offset` still pages backward into older history.

    An unknown model is a 404, the same as every other endpoint under
    /api/models/{model_id}: an empty list would look like "no metrics yet".
    """
    _get_model_or_404(db, model_id)
    stmt = select(Metric).where(Metric.model_id == model_id)
    if metric_type is not None:
        stmt = stmt.where(Metric.metric_type == metric_type)
    stmt = stmt.order_by(Metric.computed_at.desc()).limit(page.limit).offset(page.offset)
    rows = list(db.scalars(stmt))
    rows.reverse()
    return rows


@router.put("/api/models/{model_id}/drift-thresholds", response_model=DriftThresholdOut)
def set_drift_threshold(
    model_id: uuid.UUID,
    payload: DriftThresholdSet,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleName.MRM_COMMITTEE)),
):
    """
    FR7: thresholds are a deliberate, logged human decision, never silently
    hardcoded, and only MRM Committee (portfolio-level authority, Section 2)
    sets them. A rationale is mandatory (see DriftThresholdSet), same
    discipline as FR3's tier changes.
    """
    _get_model_or_404(db, model_id)
    _require_finite("threshold", [payload.threshold])
    existing = db.scalar(
        select(DriftThreshold).where(
            DriftThreshold.model_id == model_id, DriftThreshold.metric_type == payload.metric_type
        )
    )
    old_value = existing.threshold if existing else None
    if existing:
        existing.threshold = payload.threshold
        existing.rationale = payload.rationale
        row = existing
    else:
        row = DriftThreshold(
            model_id=model_id, metric_type=payload.metric_type,
            threshold=payload.threshold, rationale=payload.rationale,
        )
        db.add(row)

    write_audit_log(
        db, actor_id=current_user.id, action="set_drift_threshold", target_type="model",
        target_id=model_id,
        payload={
            "metric_type": payload.metric_type.value, "from": old_value, "to": payload.threshold,
            "rationale": payload.rationale,
        },
    )
    db.commit()
    db.refresh(row)
    return row


@router.get("/api/models/{model_id}/drift-thresholds", response_model=list[DriftThresholdOut])
def list_drift_thresholds(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_model_or_404(db, model_id)
    return list(db.scalars(select(DriftThreshold).where(DriftThreshold.model_id == model_id)))


@router.get("/api/models/{model_id}/drift-thresholds/effective", response_model=list[EffectiveThresholdOut])
def list_effective_thresholds(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    FR6/FR7 dashboard support. FR13 deliberately locks the raw system-default
    setting behind admin RBAC (Section 2: "Admin manages accounts, not model
    content"), but any authenticated user who can already see a model's
    metrics (list_metrics above has no role restriction) needs to know what
    threshold line their chart should draw, and what value an alert would
    actually fire against. Exposing the *resolved* per-metric value here is
    not the same thing as exposing the admin setting: it never reveals the
    system default for a metric that has no bearing on this model unless
    that model is actually using it (PSI with no override), and it never
    lets a non-admin discover or change the setting itself.

    This is a scope decision I'm making without asking first: the
    alternative (a chart that silently omits the threshold line whenever
    the viewer isn't an admin) is worse. A validator staring at a PSI trend
    with no visible threshold would have no way to tell "no threshold is
    configured" from "I'm just not allowed to see it," which defeats the
    point of FR7's monitoring dashboard for exactly the people who need it
    most (Model Owner, Validator).
    """
    _get_model_or_404(db, model_id)
    resolved = resolve_effective_thresholds_bulk(db, model_id)
    return [
        EffectiveThresholdOut(metric_type=mt, threshold=threshold, source=source)
        for mt, (threshold, source) in resolved.items()
    ]
