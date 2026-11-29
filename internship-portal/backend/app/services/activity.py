from __future__ import annotations

from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import ActivityLog
from app.models.enums import ActivityKind, EntityType
from app.services.normalize import truncate


def log_activity(session: Session, kind: ActivityKind, message: str, *, entity_type: EntityType | None = None,
                 entity_id: int | None = None, job_id: int | None = None) -> ActivityLog:
    row = ActivityLog(kind=kind, message=truncate(message, 1000) or "", entity_type=entity_type,
                      entity_id=entity_id, job_id=job_id, created_at=utcnow())
    session.add(row)
    return row
