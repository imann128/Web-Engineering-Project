"""
FR8: findings tracker. Two entry points for a finding:
1. Automatic: app/services/workflow.py creates one when a Validator raises a
   CHALLENGE (that finding is tied to the workflow transition).
2. Manual: this router's POST, for a finding logged outside a formal
   challenge (e.g. an ad-hoc observation during ongoing monitoring), still
   scoped to a model, per Section 3's "lightweight issue tracker" framing.
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.api.pagination import Pagination, pagination_params
from app.db.session import get_db
from app.models.enums import FindingStatus, RoleName
from app.models.finding import Finding
from app.models.model import ModelRecord
from app.models.user import User
from app.schemas.finding import FindingCreate, FindingListOut, FindingOut, FindingStatusUpdate
from app.services.audit import write_audit_log

router = APIRouter(tags=["findings"])


def _get_model_or_404(db: Session, model_id: uuid.UUID) -> ModelRecord:
    model = db.get(ModelRecord, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.post(
    "/api/models/{model_id}/findings", response_model=FindingOut, status_code=201
)
def create_finding(
    model_id: uuid.UUID,
    payload: FindingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleName.VALIDATOR, RoleName.MRM_COMMITTEE)),
):
    _get_model_or_404(db, model_id)
    # Without this check, an unknown assignee only fails at the database's
    # foreign-key constraint on commit, which surfaces as a 500. It is a
    # client input error, so it gets a 422 that says what is wrong.
    if db.get(User, payload.assigned_to) is None:
        raise HTTPException(status_code=422, detail="Assigned user not found")

    finding = Finding(
        model_id=model_id,
        description=payload.description,
        assigned_to=payload.assigned_to,
        created_by=current_user.id,
        due_date=payload.due_date,
        status=FindingStatus.OPEN,
    )
    db.add(finding)
    db.flush()
    write_audit_log(
        db, actor_id=current_user.id, action="create_finding",
        target_type="finding", target_id=finding.id,
        payload={"model_id": str(model_id)},
    )
    db.commit()
    db.refresh(finding)
    return finding


@router.get("/api/models/{model_id}/findings", response_model=list[FindingOut])
def list_findings(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Oldest first, so the tracker reads in the order issues were raised.
    An unknown model is a 404, not an empty list: an empty list would read
    as "this model has no findings" when the model doesn't exist at all."""
    _get_model_or_404(db, model_id)
    return list(
        db.scalars(
            select(Finding).where(Finding.model_id == model_id).order_by(Finding.created_at)
        )
    )


@router.get("/api/findings", response_model=list[FindingListOut])
def list_all_findings(
    model_id: uuid.UUID | None = None,
    status: FindingStatus | None = None,
    mine: bool = Query(default=False, description="Only findings assigned to the caller"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: Pagination = Depends(pagination_params),
):
    """Portfolio-wide findings tracker (FR8), used by the Findings page and
    the Dashboard. Filtering runs in the database, not in the browser.

    Newest first, since the tracker is a work queue. Read access matches
    the per-model list above and GET /api/models: any signed-in user.
    """
    stmt = (
        select(Finding, ModelRecord.name, User.name)
        .join(ModelRecord, ModelRecord.id == Finding.model_id)
        .join(User, User.id == Finding.assigned_to)
    )
    if model_id is not None:
        stmt = stmt.where(Finding.model_id == model_id)
    if status is not None:
        stmt = stmt.where(Finding.status == status)
    if mine:
        stmt = stmt.where(Finding.assigned_to == current_user.id)
    stmt = stmt.order_by(Finding.created_at.desc(), Finding.id).limit(page.limit).offset(page.offset)

    return [
        FindingListOut(
            **FindingOut.model_validate(finding).model_dump(),
            model_name=model_name,
            assignee_name=assignee_name,
        )
        for finding, model_name, assignee_name in db.execute(stmt)
    ]


@router.patch("/api/findings/{finding_id}/status", response_model=FindingOut)
def update_finding_status(
    finding_id: uuid.UUID,
    payload: FindingStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    The assignee or the creator may move a finding between Open and In
    remediation. Only the creator may resolve or reopen it, so an owner cannot
    close a finding raised against their own model.
    """
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    if current_user.id not in (finding.assigned_to, finding.created_by):
        raise HTTPException(
            status_code=403,
            detail="Only the finding's assignee or creator can change its status",
        )

    old_status = finding.status
    closing_or_reopening = FindingStatus.RESOLVED in (old_status, payload.status)
    if closing_or_reopening and current_user.id != finding.created_by:
        raise HTTPException(status_code=403, detail="Only whoever raised the finding can resolve or reopen it")

    finding.status = payload.status
    if payload.status == FindingStatus.RESOLVED:
        finding.resolved_at = datetime.now(timezone.utc)
    else:
        # Reopening a resolved finding must clear the old resolution time,
        # otherwise an open finding would still report when it was "resolved".
        finding.resolved_at = None

    write_audit_log(
        db, actor_id=current_user.id, action="update_finding_status",
        target_type="finding", target_id=finding.id,
        payload={"from": old_status.value, "to": payload.status.value},
    )
    db.commit()
    db.refresh(finding)
    return finding
