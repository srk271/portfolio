from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import Out


class IntegrationStatus(Out):
    connected: bool
    available_in_phase: int | None
    description: str


class AnthropicSettings(Out):
    configured: bool
    model: str
    fast_model: str
    extract_model: str
    research_effort: str
    web_search_tool: str
    web_fetch_tool: str
    dynamic_filtering: bool
    refusal_fallback: str
    setup_hint: str | None


class ResearchLimits(Out):
    max_searches_per_job: int
    max_fetches_per_job: int
    max_continuations_per_stage: int
    max_output_tokens_per_call: int
    fetch_max_content_tokens: int
    max_input_tokens_per_job: int
    daily_job_limit: int
    daily_cost_limit_usd: float
    max_inputs_per_batch: int


class UsageToday(Out):
    jobs: int
    estimated_cost_usd: float


class WorkerStatus(Out):
    enabled: bool
    alive: bool
    concurrency: int


class AuthInfo(Out):
    enabled: bool


class DatabaseInfo(Out):
    backend: str
    location: str


class Integrations(Out):
    anthropic: IntegrationStatus
    gmail: IntegrationStatus
    google_sheets: IntegrationStatus
    supabase_auth: IntegrationStatus


class SettingsResponse(Out):
    version: str
    anthropic: AnthropicSettings
    research_limits: ResearchLimits
    usage_today: UsageToday
    worker: WorkerStatus
    auth: AuthInfo
    database: DatabaseInfo
    integrations: Integrations


class AuthStatus(Out):
    auth_enabled: bool
    authenticated: bool


class LoginRequest(BaseModel):
    password: str


class HealthResponse(Out):
    status: str
    version: str
