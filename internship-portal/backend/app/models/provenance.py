from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UTCDateTime, enum_col, utcnow
from app.models.enums import ChangeSource, EntityType, SourceType


class RecordSource(Base):
    __tablename__ = "record_sources"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    entity_type: Mapped[EntityType] = enum_col(EntityType, name="ck_record_sources_entity_type")
    entity_id: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    field: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="*")
    url: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    title: Mapped[str | None] = mapped_column(sa.String(500))
    source_type: Mapped[SourceType] = enum_col(SourceType, name="ck_record_sources_source_type",
                                               default=SourceType.other)
    snippet: Mapped[str | None] = mapped_column(sa.Text)
    page_age: Mapped[str | None] = mapped_column(sa.String(64))
    retrieved_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    __table_args__ = (
        sa.UniqueConstraint("entity_type", "entity_id", "field", "url", name="uq_record_sources"),
        sa.Index("ix_record_sources_entity", "entity_type", "entity_id"),
    )


class FieldChange(Base):
    __tablename__ = "field_changes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    entity_type: Mapped[EntityType] = enum_col(EntityType, name="ck_field_changes_entity_type")
    entity_id: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    field: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    old_value: Mapped[Any] = mapped_column(sa.JSON, nullable=True)
    new_value: Mapped[Any] = mapped_column(sa.JSON, nullable=True)
    change_source: Mapped[ChangeSource] = enum_col(ChangeSource, name="ck_field_changes_change_source")
    job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="SET NULL"))
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    __table_args__ = (sa.Index("ix_field_changes_entity", "entity_type", "entity_id", "changed_at"),)
