"""Shared response models (API.md §3). Field names and nullability mirror the TypeScript contract."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer


def _iso_z(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


ISODateTime = Annotated[datetime, PlainSerializer(_iso_z, return_type=str)]
ISODate = date

T = TypeVar("T")


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


class Paginated(Out, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class CompanyRef(Out):
    id: int
    display_id: str
    name: str


class ContactRef(Out):
    id: int
    display_id: str
    full_name: str
    designation: str | None
    company: CompanyRef


class NewsItem(Out):
    title: str
    date: ISODate | None
    url: str


class OtherContact(Out):
    label: str
    value: str
    url: str | None


class FacetValue(Out):
    value: str
    count: int


class SourceRef(Out):
    id: int
    url: str
    title: str | None
    source_type: str
    field: str
    snippet: str | None
    page_age: str | None
    retrieved_at: ISODateTime
    job_id: int | None


class FieldChangeOut(Out):
    id: int
    entity_type: str
    entity_id: int
    field: str
    old_value: Any = None
    new_value: Any = None
    change_source: str
    job_id: int | None
    changed_at: ISODateTime
