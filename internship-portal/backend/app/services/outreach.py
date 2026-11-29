"""Manual outreach logging state machine (API.md §9.4). Reused by Gmail sync in Phase 4."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import utcnow
from app.errors import ApiError
from app.models import OutreachMessage, OutreachThread
from app.models.enums import (
    ActivityKind,
    EmailStatus,
    EntityType,
    MessageDirection,
    MessageKind,
    MessageStatus,
    OutreachStatus,
    RelationshipStatus,
)
from app.models.labels import MESSAGE_KIND_LABELS
from app.services.activity import log_activity

_CONTACT_KEEP = {OutreachStatus.replied.value, OutreachStatus.meeting_scheduled.value,
                 OutreachStatus.not_interested.value, OutreachStatus.do_not_contact.value}


def _bad(msg: str) -> ApiError:
    return ApiError(400, "bad_request", msg, None)


def log_message(session: Session, settings: Settings, thread: OutreachThread, kind: MessageKind,
                subject: str | None, body: str | None, occurred_at: datetime | None) -> OutreachMessage:
    kind = MessageKind(kind)
    occurred = occurred_at or utcnow()
    if occurred.tzinfo is None:
        occurred = occurred.replace(tzinfo=settings.tz)
    d = occurred.astimezone(settings.tz).date()
    kinds = {str(m.kind) for m in session.scalars(select(OutreachMessage).where(OutreachMessage.thread_id == thread.id))}
    contact = thread.contact

    if kind in (MessageKind.follow_up_1, MessageKind.follow_up_2) and MessageKind.reply.value in kinds:
        raise _bad("A reply was logged; follow-ups stop on reply.")
    if kind == MessageKind.initial and MessageKind.initial.value in kinds:
        raise _bad("An initial email is already logged for this thread.")
    if kind == MessageKind.follow_up_1:
        if MessageKind.initial.value not in kinds:
            raise _bad("Log the initial email before follow-up 1.")
        if MessageKind.follow_up_1.value in kinds:
            raise _bad("Follow-up 1 is already logged.")
    if kind == MessageKind.follow_up_2:
        if MessageKind.follow_up_1.value not in kinds:
            raise _bad("Log follow-up 1 before follow-up 2.")
        if MessageKind.follow_up_2.value in kinds:
            raise _bad("Follow-up 2 is already logged.")
    if kind == MessageKind.reply and MessageKind.initial.value not in kinds:
        raise _bad("Log the initial email before a reply.")

    if kind == MessageKind.reply:
        direction, status = MessageDirection.inbound, MessageStatus.received
    elif kind == MessageKind.note:
        direction, status = MessageDirection.outbound, MessageStatus.logged
    else:
        direction, status = MessageDirection.outbound, MessageStatus.sent

    msg = OutreachMessage(thread_id=thread.id, direction=direction, kind=kind, status=status,
                          subject=(subject or None) and subject[:500], body=body or None, occurred_at=occurred)
    session.add(msg)

    f1, f2 = settings.follow_up_1_days, settings.follow_up_2_days
    rel = str(thread.relationship_status)
    if kind == MessageKind.initial:
        thread.initial_sent_on = d
        thread.email_status = EmailStatus.sent
        if rel == RelationshipStatus.cold.value:
            thread.relationship_status = RelationshipStatus.contacted
        thread.next_action = "Send follow-up 1"
        thread.next_action_due_on = d + timedelta(days=f1)
        if not thread.subject and subject:
            thread.subject = subject[:500]
        if str(contact.outreach_status) not in _CONTACT_KEEP:
            contact.outreach_status = OutreachStatus.contacted
        contact.last_contacted_on = d
        contact.next_follow_up_on = d + timedelta(days=f1)
    elif kind == MessageKind.follow_up_1:
        thread.follow_up_count = 1
        thread.first_follow_up_on = d
        thread.next_action = "Send follow-up 2"
        thread.next_action_due_on = d + timedelta(days=f2)
        contact.last_contacted_on = d
        contact.next_follow_up_on = d + timedelta(days=f2)
    elif kind == MessageKind.follow_up_2:
        thread.follow_up_count = 2
        thread.second_follow_up_on = d
        due = d + timedelta(days=7)
        thread.next_action = f"Sequence complete — mark as No response if no reply by {due.isoformat()}"
        thread.next_action_due_on = due
        contact.last_contacted_on = d
        contact.next_follow_up_on = None
    elif kind == MessageKind.reply:
        thread.last_reply_on = d
        thread.email_status = EmailStatus.replied
        if rel in (RelationshipStatus.cold.value, RelationshipStatus.contacted.value):
            thread.relationship_status = RelationshipStatus.engaged
        thread.next_action = "Respond to reply"
        thread.next_action_due_on = d + timedelta(days=1)
        contact.outreach_status = OutreachStatus.replied
        contact.next_follow_up_on = None
    thread.updated_at = utcnow()
    session.flush()
    log_activity(session, ActivityKind.outreach_logged,
                 f"Logged {MESSAGE_KIND_LABELS[kind.value].lower()} for {contact.full_name}",
                 entity_type=EntityType.contact, entity_id=contact.id)
    return msg
