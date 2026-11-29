"""Merge rules (DATABASE.md §5): re-research never destroys known data; every change is recorded."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import FieldChange
from app.models.enums import (
    CONFIRMED_OPP_STATUSES,
    EMAIL_RANK,
    ChangeSource,
    EntityType,
    OpportunityStatus,
    ResearchDepth,
    VerificationStatus,
)

UNTRACKED = {
    "id", "normalized_name", "normalized_title", "application_url_key", "linkedin_slug", "locked_fields",
    "created_at", "updated_at", "last_researched_at", "last_verified_at", "last_checked_at", "first_researched_at",
}
USER_OWNED = {"notes", "outreach_status", "last_contacted_on", "next_follow_up_on", "application_status"}
NEWS_FIELDS = {"recent_announcements", "recruitment_updates"}
LIST_FIELDS = {
    "office_locations", "relevant_departments", "finance_divisions", "recent_announcements", "recruitment_updates",
    "other_contacts", "previous_experience", "education", "required_skills",
}
# Enum values that carry no information and never overwrite a known value.
WEAK_ENUM_VALUES = {
    "hiring_status": {"unknown"}, "india_presence": {"unknown"}, "runs_internship_program": {"unknown"},
    "role_category": {"other"}, "seniority": {"other"}, "season": {"unspecified"},
}
# Derived field -> the user-editable field it is computed from. A derived value is never recomputed by research while
# its parent is locked (e.g. a user-set website keeps its domain).
DERIVED_FROM = {
    EntityType.company: {"normalized_name": "name", "domain": "website"},
    EntityType.contact: {"normalized_name": "full_name", "linkedin_slug": "linkedin_url"},
    EntityType.opportunity: {"normalized_title": "title", "application_url_key": "application_url"},
}
EMAIL_FIELDS = ("professional_email", "email_status", "email_source_url", "email_pattern")
PHONE_FIELDS = ("phone", "phone_status", "phone_source_url")


def to_json(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, list):
        return [to_json(v) for v in value]
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items()}
    return value


def _norm(value: Any) -> Any:
    return value.value if isinstance(value, Enum) else value


def is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def record_change(session: Session, entity_type: EntityType, entity_id: int, field: str, old: Any, new: Any,
                  source: ChangeSource, job_id: int | None = None) -> None:
    session.add(FieldChange(
        entity_type=entity_type, entity_id=entity_id, field=field, old_value=to_json(old), new_value=to_json(new),
        change_source=source, job_id=job_id, changed_at=utcnow(),
    ))


def record_creation(session: Session, entity_type: EntityType, entity_id: int, job_id: int | None,
                    source: ChangeSource = ChangeSource.research) -> None:
    record_change(session, entity_type, entity_id, "*", None, "created", source, job_id)


def set_field(session: Session, entity_type: EntityType, entity, field: str, value: Any, source: ChangeSource,
              job_id: int | None = None, lock: bool = False) -> bool:
    """Set one field, writing a field_changes row when the value changes. Optionally lock it."""
    old = getattr(entity, field)
    changed = _norm(old) != _norm(value)
    if changed:
        setattr(entity, field, value)
        if field not in UNTRACKED:
            record_change(session, entity_type, entity.id, field, old, value, source, job_id)
    if lock:
        lock_field(entity, field)
    return changed


def lock_field(entity, field: str) -> None:
    locked = list(entity.locked_fields or [])
    if field not in locked:
        locked.append(field)
        entity.locked_fields = locked


def unlock_fields(entity, fields: list[str]) -> None:
    locked = [f for f in (entity.locked_fields or []) if f not in set(fields)]
    if locked != list(entity.locked_fields or []):
        entity.locked_fields = locked


def _item_key(item: Any) -> str:
    if isinstance(item, dict):
        for k in ("url", "value", "title", "label"):
            v = item.get(k)
            if v:
                return str(v).strip().lower()
        return ""
    return " ".join(str(item).split()).lower()


def union_lists(existing: list, incoming: list, field: str) -> tuple[list, bool]:
    out = list(existing or [])
    seen = {_item_key(x) for x in out}
    added = []
    for item in incoming or []:
        if isinstance(item, str):
            item = " ".join(item.split())
        k = _item_key(item)
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(item)
        added.append(k)
    if field in NEWS_FIELDS:
        out.sort(key=lambda x: (x.get("date") or "") if isinstance(x, dict) else "", reverse=True)
        out = out[:5]
    else:
        out = out[:30]
    grew = any(_item_key(x) in set(added) for x in out)
    return out, grew


def _merge_contact_channel(session: Session, existing, incoming: dict, fields: tuple[str, ...], job_id: int | None,
                           warnings: list[str] | None, label: str) -> bool:
    value_field, status_field = fields[0], fields[1]
    if value_field not in incoming and status_field not in incoming:
        return False
    if value_field in (existing.locked_fields or []) or status_field in (existing.locked_fields or []):
        return False
    inc_status = VerificationStatus(_norm(incoming.get(status_field)) or "not_available")
    inc_value = incoming.get(value_field)
    if inc_status == VerificationStatus.not_available or not inc_value:
        return False
    ex_status = VerificationStatus(_norm(getattr(existing, status_field)) or "not_available")
    if EMAIL_RANK[inc_status] < EMAIL_RANK[ex_status]:
        return False
    ex_value = getattr(existing, value_field)
    if EMAIL_RANK[inc_status] == EMAIL_RANK[ex_status] and ex_value and str(ex_value).lower() != str(inc_value).lower():
        if warnings is not None:
            warnings.append(f"Conflicting {label} for {existing.full_name}; kept existing")
        return False
    changed = False
    for f in fields:
        new = incoming.get(f)
        if f == "email_pattern" and inc_status != VerificationStatus.estimated:
            new = None
        changed |= set_field(session, EntityType.contact, existing, f, new, ChangeSource.research, job_id)
    return changed


def merge_entity(session: Session, entity_type: EntityType, existing, incoming: dict[str, Any],
                 job_id: int | None, warnings: list[str] | None = None) -> bool:
    """Merge research output into an existing row. Returns True if any tracked field changed."""
    locked = set(existing.locked_fields or [])
    changed = False
    incoming = dict(incoming)
    derived = DERIVED_FROM.get(EntityType(entity_type), {})

    if entity_type == EntityType.contact:
        changed |= _merge_contact_channel(session, existing, incoming, EMAIL_FIELDS, job_id, warnings, "email")
        changed |= _merge_contact_channel(session, existing, incoming, PHONE_FIELDS, job_id, warnings, "phone")
        for f in EMAIL_FIELDS + PHONE_FIELDS:
            incoming.pop(f, None)

    for field, new in incoming.items():
        if field in locked or field in USER_OWNED:
            continue
        if field in derived and derived[field] in locked:
            continue
        if is_empty(new):
            continue
        new_n = _norm(new)
        if field in WEAK_ENUM_VALUES and new_n in WEAK_ENUM_VALUES[field]:
            continue
        old = getattr(existing, field)
        if field in LIST_FIELDS:
            merged, grew = union_lists(old or [], new, field)
            if grew:
                setattr(existing, field, merged)
                record_change(session, entity_type, existing.id, field, old, merged, ChangeSource.research, job_id)
                changed = True
            continue
        if entity_type == EntityType.opportunity and field == "status":
            if new_n == OpportunityStatus.unverified and _norm(old) in {s.value for s in CONFIRMED_OPP_STATUSES}:
                continue
        if field == "research_depth":
            if not (_norm(old) == ResearchDepth.light and new_n == ResearchDepth.full):
                continue
        if field in UNTRACKED:
            if _norm(old) != new_n:
                setattr(existing, field, new)
            continue
        changed |= set_field(session, entity_type, existing, field, new, ChangeSource.research, job_id)

    if entity_type == EntityType.opportunity and "status" in incoming and "status" not in locked:
        if _norm(incoming["status"]) != OpportunityStatus.unverified:
            existing.last_checked_at = utcnow()
    return changed
