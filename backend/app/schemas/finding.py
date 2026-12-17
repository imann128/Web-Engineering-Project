import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import FindingStatus


# A finding is a short issue description (comparable to a GitHub issue
# title plus a paragraph), not a document: documents have their own upload
# endpoint. The cap keeps one request from storing an arbitrarily large
# text blob in the findings table and in every audit-package PDF.
_MAX_DESCRIPTION_LENGTH = 5000


class FindingCreate(BaseModel):
    description: str = Field(..., max_length=_MAX_DESCRIPTION_LENGTH)
    assigned_to: uuid.UUID
    due_date: date | None = None

    @field_validator("description")
    @classmethod
    def _strip_and_require_text(cls, v: str) -> str:
        """Whitespace-only descriptions are rejected here, at the schema
        layer, so the client gets a normal 422 validation error. The stored
        text is stripped so the tracker and the PDF don't show stray
        leading/trailing blank lines."""
        v = v.strip()
        if not v:
            raise ValueError("Finding requires a non-empty description")
        return v


class FindingStatusUpdate(BaseModel):
    status: FindingStatus


class FindingOut(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID
    description: str
    assigned_to: uuid.UUID
    created_by: uuid.UUID
    status: FindingStatus
    due_date: date | None
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True, "protected_namespaces": ()}


class FindingListOut(FindingOut):
    """A row in the portfolio-wide findings tracker (GET /api/findings).
    Carries the model and assignee names so the Findings and Dashboard pages
    can render a table without one extra request per row."""

    model_name: str
    assignee_name: str
