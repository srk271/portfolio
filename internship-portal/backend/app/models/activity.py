from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UTCDateTime, enum_col, utcnow
from app.models.enums import ActivityKind, EntityType


class ActivityLog(Base):
    __tablename__ = "activity_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    kind: Mapped[ActivityKind] = enum_col(ActivityKind, name="ck_activity_log_kind")
    message: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    entity_type: Mapped[EntityType | None] = enum_col(EntityType, name="ck_activity_log_entity_type", nullable=True)
    entity_id: Mapped[int | None] = mapped_column(sa.Integer)
    job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    __table_args__ = (sa.Index("ix_activity_created", "created_at"),)
