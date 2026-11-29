"""Shared research loop with pause_turn continuation (RESEARCH_ENGINE.md §5.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.enums import JobStep
from app.research.context import JobContext
from app.research.errors import BudgetExhausted, ModelRefusal
from app.research.ledger import attr, collect_text
from app.research.tools import build_web_tools


@dataclass
class StageResult:
    report: str
    annotated: str
    responses: list[Any] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)


def run_research_stage(ctx: JobContext, stage: JobStep, system: str, user_text: str, max_searches: int,
                       max_fetches: int, progress_range: tuple[int, int]) -> StageResult:
    settings = ctx.settings
    tools = build_web_tools(settings, max_searches, max_fetches)  # frozen for this stage
    messages: list[dict] = [{"role": "user", "content": user_text}]
    responses: list[Any] = []
    start, end = progress_range
    handler = ctx.progress_handler(stage, start, end, max_searches + max_fetches)
    completed = False
    for i in range(settings.research_max_continuations + 1):
        try:
            ctx.checkpoint()
        except BudgetExhausted as exc:
            if i == 0:
                raise
            ctx.budget_code = exc.code
            ctx.warn(f"{stage}: {exc.message}", stage, degrade=True)
            break
        resp = ctx.call_api(lambda: ctx.gateway.research(
            model=settings.claude_model, system=system, messages=messages, tools=tools,
            effort=settings.claude_research_effort, max_tokens=settings.research_max_output_tokens,
            on_event=handler,
        ))
        ctx.main_model = ctx.main_model or attr(resp, "model") or settings.claude_model
        ctx.add_usage(resp, str(stage))
        responses.append(resp)
        ctx.log_tool_calls(stage, resp)
        stop = attr(resp, "stop_reason")
        if stop == "refusal":
            raise ModelRefusal(attr(resp, "stop_details"))
        if stop == "pause_turn":
            if ctx.stage_tool_calls(stage) >= 1.5 * (max_searches + max_fetches):
                ctx.warn(f"{stage}: tool budget exhausted before the report was finished", stage, degrade=True)
                break
            messages.append({"role": "assistant", "content": attr(resp, "content")})  # unchanged; no extra text
            continue
        if stop == "max_tokens":
            ctx.warn(f"{stage}: report truncated at max_tokens", stage, degrade=True)
        completed = True
        break
    else:
        ctx.warn(f"{stage}: stopped after {settings.research_max_continuations} continuations", stage, degrade=True)
    _ = completed
    stats = ctx.ledger.ingest(responses, str(stage))
    if stats.searches and stats.search_errors == stats.searches:
        ctx.warn(f"{stage}: all web searches failed", stage, degrade=True)
    report = collect_text(responses)
    return StageResult(report=report, annotated=ctx.ledger.annotate(responses, str(stage)), responses=responses,
                       messages=messages)
