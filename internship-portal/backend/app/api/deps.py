"""Shared FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterator

from fastapi import Query, Request
from sqlalchemy.orm import Session

from app.config import Settings


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def today_local(settings: Settings) -> date:
    return datetime.now(settings.tz).date()


@dataclass
class PageParams:
    page: int
    page_size: int


def page_params(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def activity_page_params(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100)) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def notify_worker(request: Request) -> None:
    worker = getattr(request.app.state, "worker", None)
    if worker is not None:
        worker.notify()
