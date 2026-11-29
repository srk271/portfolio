"""Test configuration: temp SQLite per test, worker disabled, FakeGateway for Claude."""

from __future__ import annotations

import uuid
from typing import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db import create_all, make_engine, make_session_factory
from app.main import create_app
from app.models import ResearchJob
from app.models.enums import JobOrigin
from app.research.classifier import classify_rule, provisional
from app.research.pipeline import run_job
from app.services.jobs import create_job
from tests.fakes import FakeGateway, full_pipeline_gateway


def make_settings(tmp_path, **overrides) -> Settings:
    base = dict(_env_file=None, data_dir=str(tmp_path / "data"), worker_enabled=False, anthropic_api_key=None,
                frontend_dist=str(tmp_path / "no-dist"), research_daily_cost_limit_usd=15.0)
    base.update(overrides)
    return Settings(**base)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return make_settings(tmp_path, anthropic_api_key="test-key-not-real")


@pytest.fixture
def settings_no_key(tmp_path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def session_factory(settings):
    engine = make_engine(settings.effective_database_url)
    create_all(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    s = session_factory()
    yield s
    s.close()


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client_no_key(settings_no_key):
    app = create_app(settings_no_key)
    with TestClient(app) as c:
        yield c


def submit_job(session_factory, text: str, origin: JobOrigin = JobOrigin.user, **kw) -> int:
    with session_factory() as s:
        input_type, classification, mode = provisional(classify_rule(text))
        job = create_job(s, input_text=text, input_type=input_type, classification=classification, mode=mode,
                         origin=origin, batch_id=str(uuid.uuid4()), **kw)
        s.commit()
        return job.id


def run_with(session_factory, settings, job_id: int, gateway: FakeGateway) -> str:
    return run_job(job_id, gateway=gateway, settings=settings, session_factory=session_factory,
                   sleep=lambda _s: None)


@pytest.fixture
def populated(client, settings):
    """Run one full pipeline job with the mocked gateway against the app's DB; returns (client, job_id, gateway)."""
    sf = client.app.state.session_factory
    job_id = submit_job(sf, "Example Capital Advisors")
    gw = full_pipeline_gateway()
    status = run_with(sf, settings, job_id, gw)
    assert status == "succeeded", status
    return client, job_id, gw
