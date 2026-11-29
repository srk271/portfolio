from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, enum_col, json_list_col, utcnow
from app.models.enums import (
    Accessibility,
    ApplicationStatus,
    InternshipSeason,
    OpportunityDomain,
    OpportunityStatus,
    RoleFamily,
)


class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    normalized_title: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    domain: Mapped[OpportunityDomain] = enum_col(OpportunityDomain, name="ck_opportunities_domain")
    role_family: Mapped[RoleFamily] = enum_col(RoleFamily, name="ck_opportunities_role_family",
                                               default=RoleFamily.target)
    description: Mapped[str | None] = mapped_column(sa.Text)
    qualifications: Mapped[str | None] = mapped_column(sa.Text)
    required_skills: Mapped[list] = json_list_col()
    preferred_education: Mapped[str | None] = mapped_column(sa.Text)
    location: Mapped[str | None] = mapped_column(sa.String(255))
    duration: Mapped[str | None] = mapped_column(sa.String(100))
    stipend: Mapped[str | None] = mapped_column(sa.String(150))
    deadline: Mapped[date | None] = mapped_column(sa.Date)
    deadline_text: Mapped[str | None] = mapped_column(sa.String(100))
    application_url: Mapped[str | None] = mapped_column(sa.String(1000))
    application_url_key: Mapped[str | None] = mapped_column(sa.String(1000))
    status: Mapped[OpportunityStatus] = enum_col(
        OpportunityStatus, name="ck_opportunities_status", default=OpportunityStatus.unverified
    )
    status_evidence: Mapped[str | None] = mapped_column(sa.Text)
    season: Mapped[InternshipSeason] = enum_col(
        InternshipSeason, name="ck_opportunities_season", default=InternshipSeason.unspecified
    )
    accessibility: Mapped[Accessibility] = enum_col(
        Accessibility, name="ck_opportunities_accessibility", default=Accessibility.india
    )
    relevance_score: Mapped[int | None] = mapped_column(sa.Integer)
    relevance_explanation: Mapped[str | None] = mapped_column(sa.Text)
    shortlisted: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    application_status: Mapped[ApplicationStatus] = enum_col(
        ApplicationStatus, name="ck_opportunities_application_status", default=ApplicationStatus.not_applied
    )
    source_url: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    last_checked_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    discovered_by_job_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("research_jobs.id", ondelete="SET NULL", use_alter=True, name="fk_opps_discovered_by_job")
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)
    locked_fields: Mapped[list] = json_list_col()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    company = relationship("Company", back_populates="opportunities")

    __table_args__ = (
        sa.Index("uq_opportunities_app_url_key", "application_url_key", unique=True,
                 sqlite_where=sa.text("application_url_key IS NOT NULL"),
                 postgresql_where=sa.text("application_url_key IS NOT NULL")),
        sa.Index("ix_opportunities_company_title", "company_id", "normalized_title"),
        sa.Index("ix_opportunities_status", "status"),
        sa.Index("ix_opportunities_domain", "domain"),
        sa.Index("ix_opportunities_deadline", "deadline"),
        sa.Index("ix_opportunities_shortlisted_rel", "shortlisted", "relevance_score"),
        sa.CheckConstraint("relevance_score IS NULL OR relevance_score BETWEEN 0 AND 10",
                           name="ck_opportunities_relevance_range"),
    )
