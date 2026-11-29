"""ClaudeGateway: the only module that imports `anthropic`. Tests swap it for a fake."""

from __future__ import annotations

import logging
from typing import Any, Callable, Protocol

from app.config import Settings
from app.research.errors import ModelRefusal

log = logging.getLogger("app.research.client")

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeGateway(Protocol):
    def research(self, *, model: str, system: str, messages: list, tools: list, effort: str, max_tokens: int,
                 on_event: Callable[[Any], None]) -> Any: ...

    def structured(self, *, model: str, system: str, user: str, schema: dict, effort: str,
                   max_tokens: int) -> tuple[Any, str]: ...


class AnthropicGateway:
    def __init__(self, settings: Settings):
        import anthropic

        self.settings = settings
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=3, timeout=600.0)

    def _fallback_kwargs(self, model: str) -> dict:
        if self.settings.claude_refusal_fallback == "off" or model.startswith("claude-haiku"):
            return {}
        return {"betas": [FALLBACK_BETA], "fallbacks": "default"}

    def research(self, *, model, system, messages, tools, effort, max_tokens, on_event):
        fb = self._fallback_kwargs(model)
        api = self.client.beta.messages if fb else self.client.messages
        with api.stream(
            model=model,
            max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            tools=tools,
            thinking={"type": "adaptive"},
            output_config={"effort": effort},
            cache_control={"type": "ephemeral"},
            **fb,
        ) as stream:
            for event in stream:
                on_event(event)
            msg = stream.get_final_message()
        _log_usage(msg)
        return msg

    def structured(self, *, model, system, user, schema, effort, max_tokens):
        fb = self._fallback_kwargs(model)
        api = self.client.beta.messages if fb else self.client.messages
        params = dict(
            model=model,
            max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            **fb,
        )
        if max_tokens > 16000:  # large retries go through streaming to avoid HTTP timeouts
            with api.stream(**params) as stream:
                msg = stream.get_final_message()
        else:
            msg = api.create(**params)
        _log_usage(msg)
        if msg.stop_reason == "refusal":
            log.warning("Refusal (request id %s)", getattr(msg, "_request_id", None))
            raise ModelRefusal(msg.stop_details)
        text = next((b.text for b in msg.content if b.type == "text"), "")
        return msg, text


def _log_usage(msg: Any) -> None:
    usage = getattr(msg, "usage", None)
    stu = getattr(usage, "server_tool_use", None)
    log.info(
        "Claude call model=%s stop=%s in=%s out=%s cache_w=%s cache_r=%s searches=%s fetches=%s request_id=%s",
        getattr(msg, "model", None), getattr(msg, "stop_reason", None), getattr(usage, "input_tokens", None),
        getattr(usage, "output_tokens", None), getattr(usage, "cache_creation_input_tokens", None),
        getattr(usage, "cache_read_input_tokens", None), getattr(stu, "web_search_requests", None),
        getattr(stu, "web_fetch_requests", None), getattr(msg, "_request_id", None),
    )
