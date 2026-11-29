"""JobContext: progress writes, events, usage, budgets, checkpoints and warnings for one job run."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import utcnow
from app.models import ResearchJob, ResearchJobEvent
from app.models.enums import EventLevel, JobStep
from app.research.errors import ApiCallFailed, BudgetExhausted, JobCancelled, WorkerStopping
from app.research.ledger import attr, iter_blocks
from app.research.pricing import estimate_cost, is_priced
from app.services.normalize import truncate

log = logging.getLogger("app.research.context")

MAX_EVENTS = 300


def today_bounds_utc(settings: Settings) -> tuple[datetime, datetime]:
    now_local = datetime.now(settings.tz)
    start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    return start_local, start_local + timedelta(days=1)


def todays_cost(session: Session, settings: Settings, exclude_job_id: int | None = None) -> float:
    start, end = today_bounds_utc(settings)
    q = select(func.coalesce(func.sum(ResearchJob.estimated_cost_usd), 0)).where(
        ResearchJob.created_at >= start, ResearchJob.created_at < end)
    if exclude_job_id is not None:
        q = q.where(ResearchJob.id != exclude_job_id)
    return float(session.scalar(q) or 0)


class JobContext:
    def __init__(self, job_id: int, *, gateway, settings: Settings, session_factory: sessionmaker[Session],
                 stop_event: threading.Event | None = None, sleep: Callable[[float], None] = time.sleep):
        from app.research.ledger import SourceLedger

        self.job_id = job_id
        self.gateway = gateway
        self.settings = settings
        self.session_factory = session_factory
        self.stop_event = stop_event
        self.sleep = sleep
        self.ledger = SourceLedger()
        self.warnings: list[str] = []
        self.pending_tasks: list[str] = []
        self.degraded = False
        self.budget_code: str | None = None
        self.usage = defaultdict(int)
        self.cost = 0.0
        self.unpriced_models: set[str] = set()
        self.main_model: str | None = None
        self.stage_tool_counts: dict[str, int] = defaultdict(int)
        self.stage_stream_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"web_search": 0, "web_fetch": 0})
        self.stage_usage: dict[str, dict[str, int]] = defaultdict(lambda: {"searches": 0, "fetches": 0})
        self._last_progress = 0.0
        self._event_count: int | None = None

    # --- DB helpers ---------------------------------------------------------------------------------
    def session(self) -> Session:
        return self.session_factory()

    def update_job(self, **fields: Any) -> None:
        with self.session() as s:
            job = s.get(ResearchJob, self.job_id)
            if job is None:
                return
            for k, v in fields.items():
                setattr(job, k, v)
            s.commit()

    def event(self, level: EventLevel, step: JobStep | str, message: str, progress: int | None = None) -> None:
        with self.session() as s:
            if self._event_count is None:
                self._event_count = s.scalar(
                    select(func.count(ResearchJobEvent.id)).where(ResearchJobEvent.job_id == self.job_id)) or 0
            if self._event_count >= MAX_EVENTS and level == EventLevel.info:
                return
            s.add(ResearchJobEvent(job_id=self.job_id, level=level, step=JobStep(step),
                                   message=truncate(message, 1000) or "", progress_percent=progress,
                                   created_at=utcnow()))
            s.commit()
            self._event_count += 1

    def progress(self, step: JobStep, percent: float, message: str | None = None, *, force: bool = False,
                 event: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_progress < 1.0:
            return
        self._last_progress = now
        pct = max(0, min(100, int(percent)))
        fields: dict[str, Any] = {"current_step": step, "progress_percent": pct, "heartbeat_at": utcnow()}
        if message is not None:
            fields["current_message"] = truncate(message, 500)
        self.update_job(**fields)
        if event and message:
            self.event(EventLevel.info, step, message, pct)

    def warn(self, message: str, step: JobStep | str | None = None, *, degrade: bool = False) -> None:
        if message not in self.warnings:
            self.warnings.append(message)
        if degrade:
            self.degraded = True
        if step is not None:
            self.event(EventLevel.warning, step, message)

    def add_pending(self, task: str) -> None:
        if task and task not in self.pending_tasks:
            self.pending_tasks.append(task)

    # --- usage and cost --------------------------------------------------------------------------------
    def add_usage(self, resp: Any, stage: str | None = None) -> None:
        usage = attr(resp, "usage")
        stu = attr(usage, "server_tool_use")
        vals = {
            "input_tokens": attr(usage, "input_tokens") or 0,
            "output_tokens": attr(usage, "output_tokens") or 0,
            "cache_creation_input_tokens": attr(usage, "cache_creation_input_tokens") or 0,
            "cache_read_input_tokens": attr(usage, "cache_read_input_tokens") or 0,
            "web_search_requests": attr(stu, "web_search_requests") or 0,
            "web_fetch_requests": attr(stu, "web_fetch_requests") or 0,
        }
        for k, v in vals.items():
            self.usage[k] += int(v)
        if stage:
            self.stage_usage[stage]["searches"] += int(vals["web_search_requests"])
            self.stage_usage[stage]["fetches"] += int(vals["web_fetch_requests"])
        model = attr(resp, "model")
        if not is_priced(model) and str(model) not in self.unpriced_models:
            self.unpriced_models.add(str(model))
            log.warning("No price known for model %s (job %s); estimating at the highest known rate", model,
                        self.job_id)
            self.warn(f"No price known for model {model}; cost estimated at the highest known rate")
        # Always summed: one unpriced call must never null the job's cost (that would disable the daily cap).
        self.cost += estimate_cost(model, vals["input_tokens"], vals["output_tokens"],
                                   vals["cache_creation_input_tokens"], vals["cache_read_input_tokens"],
                                   vals["web_search_requests"])
        self.persist_usage()

    def estimated_cost(self) -> Decimal:
        return Decimal(str(round(self.cost, 4)))

    def persist_usage(self) -> None:
        self.update_job(
            input_tokens=self.usage["input_tokens"], output_tokens=self.usage["output_tokens"],
            cache_creation_input_tokens=self.usage["cache_creation_input_tokens"],
            cache_read_input_tokens=self.usage["cache_read_input_tokens"],
            web_search_requests=self.usage["web_search_requests"],
            web_fetch_requests=self.usage["web_fetch_requests"],
            estimated_cost_usd=self.estimated_cost(), model=self.main_model,
        )

    # --- checkpoints -------------------------------------------------------------------------------------
    def checkpoint(self, budget: bool = True) -> None:
        if self.stop_event is not None and self.stop_event.is_set():
            raise WorkerStopping()
        with self.session() as s:
            cancel = s.scalar(select(ResearchJob.cancel_requested).where(ResearchJob.id == self.job_id))
            if cancel:
                raise JobCancelled()
            if not budget:
                return
            total_in = (self.usage["input_tokens"] + self.usage["cache_creation_input_tokens"]
                        + self.usage["cache_read_input_tokens"])
            if total_in >= self.settings.research_max_input_tokens_per_job:
                raise BudgetExhausted("budget_exhausted",
                                      "The job reached RESEARCH_MAX_INPUT_TOKENS_PER_JOB; remaining research was skipped.")
            limit = self.settings.research_daily_cost_limit_usd
            if limit and limit > 0:
                spent = todays_cost(s, self.settings, exclude_job_id=self.job_id) + self.cost
                if spent >= limit:
                    raise BudgetExhausted("daily_budget_exhausted",
                                          "Today's research cost limit was reached; remaining research was skipped.")

    # --- tool-call progress --------------------------------------------------------------------------------
    def progress_handler(self, stage: JobStep, start: int, end: int, total_budget: int) -> Callable[[Any], None]:
        counts = self.stage_stream_counts[str(stage)]

        def handle(event: Any) -> None:
            if attr(event, "type") != "content_block_start":
                return
            block = attr(event, "content_block")
            if attr(block, "type") != "server_tool_use":
                return
            name = attr(block, "name")
            if name not in ("web_search", "web_fetch"):
                return
            counts[name] += 1
            calls = counts["web_search"] + counts["web_fetch"]
            msg = (f"Searching the web… ({counts['web_search']} searches)" if name == "web_search"
                   else f"Reading pages… ({counts['web_fetch']} fetched)")
            pct = start + (end - start) * min(1.0, calls / max(1, total_budget))
            self.progress(stage, pct, msg)

        return handle

    def log_tool_calls(self, stage: JobStep, resp: Any) -> None:
        for block in iter_blocks(attr(resp, "content")):
            btype = attr(block, "type")
            if btype == "server_tool_use":
                name = attr(block, "name")
                inp = attr(block, "input") or {}
                if name == "web_search":
                    self.stage_tool_counts[str(stage)] += 1
                    self.event(EventLevel.info, stage, f'Searched: "{attr(inp, "query", "")}"')
                elif name == "web_fetch":
                    self.stage_tool_counts[str(stage)] += 1
                    self.event(EventLevel.info, stage, f"Fetched: {attr(inp, 'url', '')}")
            elif btype in ("web_search_tool_result", "web_fetch_tool_result"):
                content = attr(block, "content")
                if not isinstance(content, list) and attr(content, "type", "").endswith("_error"):
                    kind = "Search" if btype == "web_search_tool_result" else "Fetch"
                    self.event(EventLevel.warning, stage, f"{kind} failed: {attr(content, 'error_code', 'unknown')}")

    def stage_tool_calls(self, stage: JobStep) -> int:
        s = str(stage)
        streamed = sum(self.stage_stream_counts[s].values())
        used = self.stage_usage[s]["searches"] + self.stage_usage[s]["fetches"]
        return max(self.stage_tool_counts[s], streamed, used)

    # --- API calls with the documented retry policy ------------------------------------------------------------
    def call_api(self, fn: Callable[[], Any]) -> Any:
        import anthropic

        retried = False
        while True:
            try:
                return fn()
            except anthropic.RateLimitError as e:
                if retried:
                    raise ApiCallFailed("anthropic_rate_limited",
                                        "Anthropic rate limit reached. Try again in a few minutes.") from e
                retried = True
                wait = 60.0
                try:
                    wait = min(60.0, float(e.response.headers.get("retry-after", 60)))
                except (TypeError, ValueError, AttributeError):
                    pass
                log.warning("Rate limited (request id %s); retrying in %.0fs", getattr(e, "request_id", None), wait)
                self.sleep(wait)
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
                raise ApiCallFailed("anthropic_auth_failed",
                                    "Anthropic rejected the API key. Check ANTHROPIC_API_KEY in internship-portal/.env."
                                    ) from e
            except anthropic.BadRequestError as e:
                log.error("Anthropic bad request: %s (request id %s)", e.message, getattr(e, "request_id", None))
                raise ApiCallFailed("anthropic_bad_request",
                                    "Anthropic rejected the request (configuration or schema problem). "
                                    "See the server log.") from e
            except (anthropic.APIConnectionError, anthropic.InternalServerError) as e:
                if retried:
                    raise ApiCallFailed("anthropic_unavailable",
                                        "The Anthropic API is unavailable right now. Try again later.") from e
                retried = True
                log.warning("Anthropic unavailable (%s); retrying in 30s", type(e).__name__)
                self.sleep(30.0)
            except anthropic.APIStatusError as e:
                if e.status_code >= 500 and not retried:
                    retried = True
                    self.sleep(30.0)
                    continue
                code = "anthropic_unavailable" if e.status_code >= 500 else "anthropic_bad_request"
                raise ApiCallFailed(code, f"Anthropic API error {e.status_code}. See the server log.") from e
