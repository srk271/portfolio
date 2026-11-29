from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import EmailStatus, MessageKind, RelationshipStatus
from app.schemas.common import ContactRef, ISODateTime, Out


class OutreachThreadSummary(Out):
    id: int
    contact: ContactRef
    email_address: str | None
    subject: str | None
    initial_sent_on: date | None
    email_status: str
    follow_up_count: int
    first_follow_up_on: date | None
    second_follow_up_on: date | None
    last_reply_on: date | None
    next_action: str | None
    next_action_due_on: date | None
    relationship_status: str
    created_at: ISODateTime
    updated_at: ISODateTime


class OutreachMessageOut(Out):
    id: int
    thread_id: int
    direction: str
    kind: str
    status: str
    subject: str | None
    body: str | None
    occurred_at: ISODateTime
    created_at: ISODateTime


class OutreachThreadDetail(OutreachThreadSummary):
    messages: list[OutreachMessageOut]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateOutreachThreadRequest(_In):
    contact_id: int
    email_address: str | None = None
    subject: str | None = None
    relationship_status: RelationshipStatus | None = None


class UpdateOutreachThreadRequest(_In):
    email_address: str | None = None
    subject: str | None = None
    email_status: EmailStatus | None = None
    relationship_status: RelationshipStatus | None = None
    next_action: str | None = None
    next_action_due_on: date | None = None


class CreateOutreachMessageRequest(_In):
    kind: MessageKind
    subject: str | None = None
    body: str | None = None
    occurred_at: datetime | None = None
