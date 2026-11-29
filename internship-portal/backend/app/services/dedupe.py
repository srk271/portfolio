"""Match rules (DATABASE.md §4.4)."""

from __future__ import annotations

from typing import Callable, TypeVar

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Company, Contact, Opportunity

T = TypeVar("T")


def match_company(session: Session, *, target_company_id: int | None, domain: str | None,
                  normalized_name: str) -> Company | None:
    if target_company_id:
        c = session.get(Company, target_company_id)
        if c is not None:
            return c
    if domain:
        c = session.scalars(select(Company).where(Company.domain == domain)).first()
        if c is not None:
            return c
    if normalized_name:
        q = select(Company).where(Company.normalized_name == normalized_name)
        if domain:
            q = q.where(Company.domain.is_(None))
        return session.scalars(q.order_by(Company.id)).first()
    return None


def same_person_name(a: str | None, b: str | None) -> bool:
    """Normalized names are equal, or share the same first and last token ("rahul k shah" ~ "rahul shah")."""
    ta, tb = (a or "").split(), (b or "").split()
    if not ta or not tb:
        return False
    return ta == tb or (ta[0] == tb[0] and ta[-1] == tb[-1])


def match_contact(session: Session, *, company_id: int, slug: str | None, normalized_name: str) -> Contact | None:
    """Slug match within the same company; across companies only when the names also match (the caller moves the
    contact and records the change). A slug owned by a differently named contact elsewhere is not a match."""
    if slug:
        c = session.scalars(select(Contact).where(Contact.linkedin_slug == slug)).first()
        if c is not None and (c.company_id == company_id or same_person_name(c.normalized_name, normalized_name)):
            return c
    q = select(Contact).where(Contact.company_id == company_id, Contact.normalized_name == normalized_name)
    if slug:
        q = q.where(or_(Contact.linkedin_slug.is_(None), Contact.linkedin_slug == slug))
    return session.scalars(q.order_by(Contact.id)).first()


def match_opportunity(session: Session, *, company_id: int, url_key: str | None,
                      normalized_title: str) -> Opportunity | None:
    if url_key:
        o = session.scalars(select(Opportunity).where(Opportunity.application_url_key == url_key)).first()
        if o is not None:
            return o
    q = select(Opportunity).where(Opportunity.company_id == company_id,
                                  Opportunity.normalized_title == normalized_title)
    if url_key:
        q = q.where(or_(Opportunity.application_url_key.is_(None), Opportunity.application_url_key == url_key))
    return session.scalars(q.order_by(Opportunity.id)).first()


def dedupe_within(items: list[T], keys: Callable[[T], list[str]], score: Callable[[T], int],
                  merge: Callable[[T, T], T]) -> list[T]:
    """Within-job dedupe: items sharing any key collapse into the one with the higher score."""
    out: list[T] = []
    index: dict[str, int] = {}
    for item in items:
        item_keys = [k for k in keys(item) if k]
        hit = next((index[k] for k in item_keys if k in index), None)
        if hit is None:
            out.append(item)
            pos = len(out) - 1
        else:
            keep, other = (out[hit], item) if score(out[hit]) >= score(item) else (item, out[hit])
            out[hit] = merge(keep, other)
            pos = hit
        for k in item_keys:
            index[k] = pos
    return out
