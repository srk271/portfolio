from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, enum_col, json_list_col, utcnow
from app.models.enums import (
    ClassificationMethod,
    EntityType,
    EventLevel,
    InputType,
    JobOrigin,
    JobStatus,
    JobStep,
    QueueStatus,
    ResearchMode,
    ResultAction,
)


class ResearchJob(Base):
    __tablename__ = "research_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    input_text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    normalized_input: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    input_type: Mapped[InputType] = enum_col(InputType, name="ck_research_jobs_input_type")
    classification_method: Mapped[ClassificationMethod] = enum_col(
        ClassificationMethod, name="ck_research_jobs_classification_method", default=ClassificationMethod.rule
    )
    classification: Mapped[dict] = mapped_column(sa.JSON, nullable=False, default=dict)
    mode: Mapped[ResearchMode] = enum_col(ResearchMode, name="ck_research_jobs_mode", default=ResearchMode.target)
    origin: Mapped[JobOrigin] = enum_col(JobOrigin, name="ck_research_jobs_origin", default=JobOrigin.user)
    target_company_id: Mapped[int | None] = mapped_column(sa.ForeignKey("companies.id", ondelete="SET NULL"))
    queue_item_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("research_queue.id", ondelete="SET NULL", use_alter=True, name="fk_jobs_queue_item")
    )
    status: Mapped[JobStatus] = enum_col(JobStatus, name="ck_research_jobs_status", default=JobStatus.queued)
    current_step: Mapped[JobStep] = enum_col(JobStep, name="ck_research_jobs_current_step", default=JobStep.queued)
    progress_percent: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    current_message: Mapped[str | None] = mapped_column(sa.String(500))
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    cancel_requested: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    worker_id: Mapped[str | None] = mapped_column(sa.String(64))
    summary: Mapped[str | None] = mapped_column(sa.Text)
    pending_tasks: Mapped[list] = json_list_col()
    warnings: Mapped[list] = json_list_col()
    error_code: Mapped[str | None] = mapped_column(sa.String(64))
    error_message: Mapped[str | None] = mapped_column(sa.Text)
    report_company: Mapped[str | None] = mapped_column(sa.Text)
    report_people: Mapped[str | None] = mapped_column(sa.Text)
    ledger: Mapped[list] = json_list_col()
    companies_found: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    contacts_found: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    opportunities_found: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    model: Mapped[str | None] = mapped_column(sa.String(64))
    input_tokens: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    cache_creation_input_tokens: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    cache_read_input_tokens: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    web_search_requests: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    web_fetch_requests: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(sa.Numeric(10, 4))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    target_company = relationship("Company", foreign_keys=[target_company_id])
    events = relationship("ResearchJobEvent", back_populates="job", cascade="all, delete-orphan",
                          passive_deletes=True, order_by="ResearchJobEvent.id")
    results = relationship("ResearchJobResult", back_populates="job", cascade="all, delete-orphan",
                           passive_deletes=True, order_by="ResearchJobResult.id")

    __table_args__ = (
        sa.Index("ix_jobs_status_created", "status", "created_at"),
        sa.Index("ix_jobs_batch", "batch_id"),
        sa.Index("ix_jobs_target_company", "target_company_id"),
        sa.Index("ix_jobs_normalized_input", "normalized_input"),
        sa.Index("ix_jobs_created", "created_at"),
        sa.CheckConstraint("progress_percent BETWEEN 0 AND 100", name="ck_research_jobs_progress_range"),
    )


class ResearchJobEvent(Base):
    __tablename__ = "research_job_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[EventLevel] = enum_col(EventLevel, name="ck_job_events_level", default=EventLevel.info)
    step: Mapped[JobStep] = enum_col(JobStep, name="ck_job_events_step")
    message: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    progress_percent: Mapped[int | None] = mapped_column(sa.Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    job = relationship("ResearchJob", back_populates="events")

    __table_args__ = (sa.Index("ix_job_events_job", "job_id", "id"),)


class ResearchJobResult(Base):
    __tablename__ = "research_job_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="CASCADE"), nullable=False)
    entity_type: Mapped[EntityType] = enum_col(EntityType, name="ck_job_results_entity_type")
    entity_id: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    action: Mapped[ResultAction] = enum_col(ResultAction, name="ck_job_results_action")
    entity_label: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    job = relationship("ResearchJob", back_populates="results")

    __table_args__ = (sa.UniqueConstraint("job_id", "entity_type", "entity_id", name="uq_job_results"),)


class ResearchQueueItem(Base):
    __tablename__ = "research_queue"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    input_text: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    reason: Mapped[str | None] = mapped_column(sa.Text)
    suggested_by_job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="SET NULL"))
    status: Mapped[QueueStatus] = enum_col(QueueStatus, name="ck_research_queue_status", default=QueueStatus.pending)
    job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("research_jobs.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    company = relationship("Company", back_populates="queue_items")
    job = relationship("ResearchJob", foreign_keys=[job_id])

    __table_args__ = (
        sa.Index("uq_queue_company_active", "company_id", unique=True,
                 sqlite_where=sa.text("status IN ('pending','queued')"),
                 postgresql_where=sa.text("status IN ('pending','queued')")),
        sa.Index("ix_queue_status_created", "status", "created_at"),
    )
