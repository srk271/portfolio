from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, enum_col, utcnow
from app.models.enums import EmailStatus, MessageDirection, MessageKind, MessageStatus, RelationshipStatus


class OutreachThread(Base):
    __tablename__ = "outreach_threads"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    contact_id: Mapped[int] = mapped_column(sa.ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False)
    email_address: Mapped[str | None] = mapped_column(sa.String(320))
    subject: Mapped[str | None] = mapped_column(sa.String(500))
    initial_sent_on: Mapped[date | None] = mapped_column(sa.Date)
    email_status: Mapped[EmailStatus] = enum_col(EmailStatus, name="ck_threads_email_status",
                                                 default=EmailStatus.draft)
    follow_up_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    first_follow_up_on: Mapped[date | None] = mapped_column(sa.Date)
    second_follow_up_on: Mapped[date | None] = mapped_column(sa.Date)
    last_reply_on: Mapped[date | None] = mapped_column(sa.Date)
    next_action: Mapped[str | None] = mapped_column(sa.String(300))
    next_action_due_on: Mapped[date | None] = mapped_column(sa.Date)
    relationship_status: Mapped[RelationshipStatus] = enum_col(
        RelationshipStatus, name="ck_threads_relationship_status", default=RelationshipStatus.cold
    )
    gmail_thread_id: Mapped[str | None] = mapped_column(sa.String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    contact = relationship("Contact", back_populates="outreach_threads")
    messages = relationship("OutreachMessage", back_populates="thread", cascade="all, delete-orphan",
                            passive_deletes=True, order_by="OutreachMessage.occurred_at")

    __table_args__ = (
        sa.Index("ix_threads_contact", "contact_id"),
        sa.Index("ix_threads_status", "email_status"),
        sa.Index("uq_threads_gmail_thread", "gmail_thread_id", unique=True,
                 sqlite_where=sa.text("gmail_thread_id IS NOT NULL"),
                 postgresql_where=sa.text("gmail_thread_id IS NOT NULL")),
    )


class OutreachMessage(Base):
    __tablename__ = "outreach_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    thread_id: Mapped[int] = mapped_column(sa.ForeignKey("outreach_threads.id", ondelete="CASCADE"), nullable=False)
    direction: Mapped[MessageDirection] = enum_col(MessageDirection, name="ck_messages_direction")
    kind: Mapped[MessageKind] = enum_col(MessageKind, name="ck_messages_kind")
    status: Mapped[MessageStatus] = enum_col(MessageStatus, name="ck_messages_status")
    subject: Mapped[str | None] = mapped_column(sa.String(500))
    body: Mapped[str | None] = mapped_column(sa.Text)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    gmail_message_id: Mapped[str | None] = mapped_column(sa.String(128))
    gmail_draft_id: Mapped[str | None] = mapped_column(sa.String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    thread = relationship("OutreachThread", back_populates="messages")

    __table_args__ = (
        sa.Index("ix_messages_thread", "thread_id", "occurred_at"),
        sa.Index("uq_messages_gmail_id", "gmail_message_id", unique=True,
                 sqlite_where=sa.text("gmail_message_id IS NOT NULL"),
                 postgresql_where=sa.text("gmail_message_id IS NOT NULL")),
    )
