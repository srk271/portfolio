from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.api.deps import get_app_settings, get_db
from app.config import Settings
from app.integrations import gmail, google_sheets
from app.models import ResearchJob
from app.research.context import today_bounds_utc, todays_cost
from app.schemas.settings import SettingsResponse

router = APIRouter(tags=["settings"])

SETUP_HINT = ("Create internship-portal/.env with ANTHROPIC_API_KEY=sk-ant-... and restart the backend. "
              "Get a key at console.anthropic.com.")
GMAIL_DESC = ("Gmail is not connected. Phase 4 adds Google OAuth: drafts are created for your approval, nothing is "
              "sent without explicit approval, replies are monitored, and follow-ups are scheduled at +5 and +7 days.")
SHEETS_DESC = "Google Sheets sync is not connected (Phase 6). Use the Excel export meanwhile."
SUPABASE_DESC = "Single-user mode. Supabase Auth is planned for Phase 6."


@router.get("/settings", response_model=SettingsResponse)
def get_settings_endpoint(request: Request, db: Session = Depends(get_db),
                          settings: Settings = Depends(get_app_settings)) -> dict:
    start, end = today_bounds_utc(settings)
    jobs_today = db.scalar(select(func.count(ResearchJob.id)).where(ResearchJob.created_at >= start,
                                                                    ResearchJob.created_at < end)) or 0
    worker = getattr(request.app.state, "worker", None)
    configured = settings.anthropic_configured
    return {
        "version": __version__,
        "anthropic": {
            "configured": configured, "model": settings.claude_model, "fast_model": settings.claude_fast_model,
            "extract_model": settings.extract_model, "research_effort": settings.claude_research_effort,
            "web_search_tool": settings.claude_web_search_tool, "web_fetch_tool": settings.claude_web_fetch_tool,
            "dynamic_filtering": settings.research_dynamic_filtering,
            "refusal_fallback": "off" if settings.claude_refusal_fallback == "off" else "default",
            "setup_hint": None if configured else SETUP_HINT,
        },
        "research_limits": {
            "max_searches_per_job": settings.research_max_searches_per_job,
            "max_fetches_per_job": settings.research_max_fetches_per_job,
            "max_continuations_per_stage": settings.research_max_continuations,
            "max_output_tokens_per_call": settings.research_max_output_tokens,
            "fetch_max_content_tokens": settings.research_fetch_max_content_tokens,
            "max_input_tokens_per_job": settings.research_max_input_tokens_per_job,
            "daily_job_limit": settings.research_daily_job_limit,
            "daily_cost_limit_usd": float(settings.research_daily_cost_limit_usd),
            "max_inputs_per_batch": settings.research_max_inputs_per_batch,
        },
        "usage_today": {"jobs": int(jobs_today), "estimated_cost_usd": round(todays_cost(db, settings), 4)},
        "worker": {"enabled": settings.worker_enabled, "alive": bool(worker and worker.is_alive()),
                   "concurrency": settings.worker_threads},
        "auth": {"enabled": settings.auth_enabled},
        "database": {"backend": settings.database_backend, "location": settings.database_location},
        "integrations": {
            "anthropic": {"connected": configured, "available_in_phase": None,
                          "description": ("Anthropic API key configured. Research runs with Claude's server-side "
                                          "web search and web fetch tools." if configured else
                                          "Not configured. " + SETUP_HINT)},
            "gmail": {"connected": gmail.is_connected(), "available_in_phase": 4, "description": GMAIL_DESC},
            "google_sheets": {"connected": google_sheets.is_connected(), "available_in_phase": 6,
                              "description": SHEETS_DESC},
            "supabase_auth": {"connected": False, "available_in_phase": 6, "description": SUPABASE_DESC},
        },
    }
