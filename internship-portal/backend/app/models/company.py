from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, enum_col, json_list_col, utcnow
from app.models.enums import HiringStatus, IndiaPresence, ResearchDepth, Tristate


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    domain: Mapped[str | None] = mapped_column(sa.String(255))
    website: Mapped[str | None] = mapped_column(sa.String(500))
    linkedin_url: Mapped[str | None] = mapped_column(sa.String(500))
    industry: Mapped[str | None] = mapped_column(sa.String(255))
    company_size: Mapped[str | None] = mapped_column(sa.String(100))
    headquarters: Mapped[str | None] = mapped_column(sa.String(255))
    office_locations: Mapped[list] = json_list_col()
    description: Mapped[str | None] = mapped_column(sa.Text)
    core_business: Mapped[str | None] = mapped_column(sa.Text)
    relevant_departments: Mapped[list] = json_list_col()
    finance_divisions: Mapped[list] = json_list_col()
    india_presence: Mapped[IndiaPresence] = enum_col(
        IndiaPresence, name="ck_companies_india_presence", default=IndiaPresence.unknown
    )
    hiring_status: Mapped[HiringStatus] = enum_col(
        HiringStatus, name="ck_companies_hiring_status", default=HiringStatus.unknown
    )
    internship_availability: Mapped[str | None] = mapped_column(sa.Text)
    runs_internship_program: Mapped[Tristate] = enum_col(
        Tristate, name="ck_companies_runs_internship_program", default=Tristate.unknown
    )
    careers_url: Mapped[str | None] = mapped_column(sa.String(1000))
    recent_announcements: Mapped[list] = json_list_col()
    recruitment_updates: Mapped[list] = json_list_col()
    domain_fit_score: Mapped[int | None] = mapped_column(sa.Integer)
    domain_fit_explanation: Mapped[str | None] = mapped_column(sa.Text)
    priority_score: Mapped[int | None] = mapped_column(sa.Integer)
    priority_explanation: Mapped[str | None] = mapped_column(sa.Text)
    outreach_strategy: Mapped[str | None] = mapped_column(sa.Text)
    research_notes: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    research_depth: Mapped[ResearchDepth] = enum_col(
        ResearchDepth, name="ck_companies_research_depth", default=ResearchDepth.light
    )
    discovered_from_company_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("companies.id", ondelete="SET NULL")
    )
    discovered_by_job_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("research_jobs.id", ondelete="SET NULL", use_alter=True, name="fk_companies_discovered_by_job")
    )
    locked_fields: Mapped[list] = json_list_col()
    first_researched_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_researched_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    contacts = relationship("Contact", back_populates="company", cascade="all, delete-orphan", passive_deletes=True)
    opportunities = relationship(
        "Opportunity", back_populates="company", cascade="all, delete-orphan", passive_deletes=True
    )
    queue_items = relationship(
        "ResearchQueueItem", back_populates="company", cascade="all, delete-orphan", passive_deletes=True
    )
    discovered_from = relationship("Company", remote_side=[id], foreign_keys=[discovered_from_company_id])

    __table_args__ = (
        sa.Index("uq_companies_domain", "domain", unique=True,
                 sqlite_where=sa.text("domain IS NOT NULL"), postgresql_where=sa.text("domain IS NOT NULL")),
        sa.Index("ix_companies_normalized_name", "normalized_name"),
        sa.Index("ix_companies_priority", "priority_score"),
        sa.Index("ix_companies_hiring_status", "hiring_status"),
        sa.Index("ix_companies_industry", "industry"),
        sa.CheckConstraint("priority_score IS NULL OR priority_score BETWEEN 0 AND 10",
                           name="ck_companies_priority_range"),
        sa.CheckConstraint("domain_fit_score IS NULL OR domain_fit_score BETWEEN 0 AND 10",
                           name="ck_companies_fit_range"),
    )
