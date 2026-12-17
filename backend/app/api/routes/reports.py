import re
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.model import ModelRecord
from app.models.user import User
from app.services.audit import write_audit_log
from app.services.reports import generate_model_audit_package_pdf, generate_portfolio_summary_xlsx

router = APIRouter(tags=["reports"])


def _safe_filename_part(name: str) -> str:
    """Model names are free text. Putting one straight into the
    Content-Disposition header breaks the download when it contains a
    double quote, a slash or non-ASCII characters (HTTP headers are
    latin-1, so e.g. an Urdu or accented name raised an encoding error).
    Keep only letters, digits, dot, dash and underscore."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned or "model"


@router.get("/api/models/{model_id}/reports/audit-package")
def get_model_audit_package(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model = db.get(ModelRecord, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")

    pdf_bytes = generate_model_audit_package_pdf(db, model)
    filename = f"modelguard-audit-package-{_safe_filename_part(model.name)}.pdf"
    # FR9/FR10: an export is a read of sensitive records, so it is logged
    # like any write. The Reports page's "Recent exports" list reads these
    # entries back (GET /api/audit-log?category=report matches export_*).
    write_audit_log(
        db, actor_id=current_user.id, action="export_audit_package",
        target_type="model", target_id=model.id,
    )
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/reports/portfolio-summary")
def get_portfolio_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    xlsx_bytes = generate_portfolio_summary_xlsx(db)
    write_audit_log(
        db, actor_id=current_user.id, action="export_portfolio_summary",
        target_type="report", target_id=None,
    )
    db.commit()
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="modelguard-portfolio-summary.xlsx"'},
    )
