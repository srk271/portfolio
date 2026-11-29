"""Application settings (pydantic-settings).

Loaded from the process environment and ``internship-portal/.env``. Empty values in the
environment or the .env file are ignored, so ``CLAUDE_MODEL=`` falls back to the default.
Secrets (API key, password, session secret) are never logged or returned by the API.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

PORTAL_ROOT = Path(__file__).resolve().parents[2]

_BROKER_DOMAINS = (
    "rocketreach.co,zoominfo.com,apollo.io,contactout.com,lusha.com,signalhire.com,leadiq.com,adapt.io"
)
_FETCH_EXTRA = "linkedin.com,lnkd.in,glassdoor.com,glassdoor.co.in"

# Always blocked, whatever the env lists say (F7: LinkedIn is never fetched; contact-data brokers are never used).
ALWAYS_SEARCH_BLOCKED = tuple(_BROKER_DOMAINS.split(","))
ALWAYS_FETCH_BLOCKED = ALWAYS_SEARCH_BLOCKED + ("linkedin.com", "www.linkedin.com", "lnkd.in")


def _split(value: str) -> list[str]:
    return [v.strip().lower() for v in (value or "").split(",") if v.strip()]


def _union(primary: list[str], extra: tuple[str, ...]) -> list[str]:
    out = list(dict.fromkeys(primary))
    out += [d for d in extra if d not in out]
    return out


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PORTAL_ROOT / ".env"),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    # --- Anthropic -----------------------------------------------------------------
    anthropic_api_key: str | None = None
    claude_model: str = "claude-sonnet-5-5"
    claude_fast_model: str = "claude-haiku-5-5"
    claude_extract_model: str = ""
    claude_research_effort: str = "medium"
    claude_extract_effort: str = "low"
    claude_refusal_fallback: str = "default"
    claude_web_search_tool: str = "web_search_20260209"
    claude_web_fetch_tool: str = "web_fetch_20260209"

    # --- Research limits -------------------------------------------------------------
    research_dynamic_filtering: bool = True
    research_max_searches_per_job: int = 20
    research_max_fetches_per_job: int = 15
    research_max_continuations: int = 4
    research_max_output_tokens: int = 16000
    research_fetch_max_content_tokens: int = 12000
    research_max_input_tokens_per_job: int = 1_500_000
    research_daily_job_limit: int = 40
    research_daily_cost_limit_usd: float = 15.0
    research_max_inputs_per_batch: int = 20
    research_max_new_contacts: int = 5
    research_min_new_contacts: int = 2
    research_max_similar_companies: int = 5
    research_discovery_max_companies: int = 3
    research_user_country: str = "IN"
    research_user_city: str = ""
    research_search_blocked_domains: str = _BROKER_DOMAINS
    research_fetch_blocked_domains: str = _BROKER_DOMAINS + "," + _FETCH_EXTRA

    # --- Worker ------------------------------------------------------------------------
    worker_enabled: bool = True
    worker_concurrency: int = 1
    worker_poll_seconds: float = 2.0
    job_max_attempts: int = 2
    # A running job whose heartbeat is older than this is re-queued/failed by the worker's sweep (0 = no sweep).
    job_stale_after_seconds: int = 1800

    # --- Storage / app -------------------------------------------------------------------
    database_url: str = ""
    app_timezone: str = "Asia/Kolkata"
    portal_password: str | None = None
    session_secret: str | None = None
    session_max_age_days: int = 14
    cookie_secure: bool = False
    follow_up_1_days: int = 5
    follow_up_2_days: int = 7
    frontend_dist: str = ""
    cors_origins: str = ""
    log_level: str = "INFO"
    data_dir: str = ""
    # Bind address used by start.sh / `python -m app.serve`. A non-loopback address requires PORTAL_PASSWORD
    # unless ALLOW_INSECURE_LAN=1 is set explicitly.
    host: str = "127.0.0.1"
    port: int = 8000
    allow_insecure_lan: bool = False

    # --- Derived values -------------------------------------------------------------------
    @property
    def anthropic_configured(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.strip())

    @property
    def extract_model(self) -> str:
        return self.claude_extract_model or self.claude_model

    @property
    def search_blocked_domain_list(self) -> list[str]:
        return _union(_split(self.research_search_blocked_domains), ALWAYS_SEARCH_BLOCKED)

    @property
    def fetch_blocked_domain_list(self) -> list[str]:
        return _union(_split(self.research_fetch_blocked_domains), ALWAYS_FETCH_BLOCKED)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in (self.cors_origins or "").split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir) if self.data_dir else PORTAL_ROOT / "data"

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_path / 'portal.db'}"

    @property
    def database_backend(self) -> str:
        return "sqlite" if self.effective_database_url.startswith("sqlite") else "postgresql"

    @property
    def database_location(self) -> str:
        url = self.effective_database_url
        if not url.startswith("sqlite"):
            return "postgresql (host hidden)"
        path = url.split("sqlite:///", 1)[-1]
        try:
            return str(Path(path).resolve().relative_to(PORTAL_ROOT))
        except ValueError:
            return path

    @property
    def frontend_dist_path(self) -> Path:
        return Path(self.frontend_dist) if self.frontend_dist else PORTAL_ROOT / "frontend" / "dist"

    @property
    def auth_enabled(self) -> bool:
        return bool(self.portal_password)

    @cached_property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)

    @property
    def worker_threads(self) -> int:
        return max(1, min(3, self.worker_concurrency))


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def set_settings(settings: Settings | None) -> None:
    """Replace the process-wide settings (used by create_app and tests)."""
    global _settings
    _settings = settings
