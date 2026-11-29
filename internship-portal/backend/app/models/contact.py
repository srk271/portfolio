from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, enum_col, json_list_col, utcnow
from app.models.enums import Confidence, OutreachPriority, OutreachStatus, RoleCategory, Seniority, VerificationStatus


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    full_name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    designation: Mapped[str | None] = mapped_column(sa.String(255))
    department: Mapped[str | None] = mapped_column(sa.String(255))
    role_category: Mapped[RoleCategory] = enum_col(
        RoleCategory, name="ck_contacts_role_category", default=RoleCategory.other
    )
    seniority: Mapped[Seniority] = enum_col(Seniority, name="ck_contacts_seniority", default=Seniority.other)
    location: Mapped[str | None] = mapped_column(sa.String(255))
    linkedin_url: Mapped[str | None] = mapped_column(sa.String(500))
    linkedin_slug: Mapped[str | None] = mapped_column(sa.String(200))
    professional_email: Mapped[str | None] = mapped_column(sa.String(320))
    email_status: Mapped[VerificationStatus] = enum_col(
        VerificationStatus, name="ck_contacts_email_status", default=VerificationStatus.not_available
    )
    email_source_url: Mapped[str | None] = mapped_column(sa.String(1000))
    email_pattern: Mapped[str | None] = mapped_column(sa.String(100))
    phone: Mapped[str | None] = mapped_column(sa.String(50))
    phone_status: Mapped[VerificationStatus] = enum_col(
        VerificationStatus, name="ck_contacts_phone_status", default=VerificationStatus.not_available
    )
    phone_source_url: Mapped[str | None] = mapped_column(sa.String(1000))
    other_contacts: Mapped[list] = json_list_col()
    background: Mapped[str | None] = mapped_column(sa.Text)
    previous_experience: Mapped[list] = json_list_col()
    education: Mapped[list] = json_list_col()
    why_relevant: Mapped[str | None] = mapped_column(sa.Text)
    recruitment_relevance: Mapped[str | None] = mapped_column(sa.Text)
    outreach_approach: Mapped[str | None] = mapped_column(sa.Text)
    relevance_score: Mapped[int | None] = mapped_column(sa.Integer)
    relevance_explanation: Mapped[str | None] = mapped_column(sa.Text)
    role_current_confidence: Mapped[Confidence] = enum_col(
        Confidence, name="ck_contacts_role_current_confidence", default=Confidence.medium
    )
    recommended_rank: Mapped[int | None] = mapped_column(sa.Integer)
    outreach_priority: Mapped[OutreachPriority] = enum_col(
        OutreachPriority, name="ck_contacts_outreach_priority", default=OutreachPriority.low
    )
    outreach_status: Mapped[OutreachStatus] = enum_col(
        OutreachStatus, name="ck_contacts_outreach_status", default=OutreachStatus.not_contacted
    )
    last_contacted_on: Mapped[date | None] = mapped_column(sa.Date)
    next_follow_up_on: Mapped[date | None] = mapped_column(sa.Date)
    is_submitted_input: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    source_url: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    discovered_by_job_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("research_jobs.id", ondelete="SET NULL", use_alter=True, name="fk_contacts_discovered_by_job")
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)
    locked_fields: Mapped[list] = json_list_col()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    company = relationship("Company", back_populates="contacts")
    outreach_threads = relationship(
        "OutreachThread", back_populates="contact", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        sa.Index("uq_contacts_linkedin_slug", "linkedin_slug", unique=True,
                 sqlite_where=sa.text("linkedin_slug IS NOT NULL"),
                 postgresql_where=sa.text("linkedin_slug IS NOT NULL")),
        sa.Index("ix_contacts_company_name", "company_id", "normalized_name"),
        sa.Index("ix_contacts_company", "company_id"),
        sa.Index("ix_contacts_relevance", "relevance_score"),
        sa.Index("ix_contacts_outreach_status", "outreach_status"),
        sa.Index("ix_contacts_email_status", "email_status"),
        sa.CheckConstraint("relevance_score IS NULL OR relevance_score BETWEEN 0 AND 10",
                           name="ck_contacts_relevance_range"),
        sa.CheckConstraint("recommended_rank IS NULL OR recommended_rank BETWEEN 1 AND 3",
                           name="ck_contacts_rank_range"),
        sa.CheckConstraint(
            "email_status <> 'estimated' OR (email_pattern IS NOT NULL AND email_source_url IS NOT NULL)",
            name="ck_contacts_estimated_has_pattern",
        ),
        sa.CheckConstraint("(email_status = 'not_available') = (professional_email IS NULL)",
                           name="ck_contacts_email_presence"),
    )
