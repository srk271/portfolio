"""FakeGateway: returns SDK-shaped Message objects built from JSON fixtures (tests only)."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from anthropic.types import Message

FIXTURES = Path(__file__).parent / "fixtures" / "claude"


def load_json(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def message(name_or_dict: str | dict, **overrides) -> Message:
    data = load_json(name_or_dict) if isinstance(name_or_dict, str) else copy.deepcopy(name_or_dict)
    data.update(overrides)
    return Message.model_validate(data)


def structured_message(obj: Any, *, stop_reason: str = "end_turn", model: str = "claude-sonnet-5-5") -> Message:
    text = obj if isinstance(obj, str) else json.dumps(obj)
    return Message.model_validate({
        "id": "msg_structured", "type": "message", "role": "assistant", "model": model,
        "stop_reason": stop_reason, "stop_sequence": None, "stop_details": None,
        "content": [{"type": "thinking", "thinking": "", "signature": "sig"}, {"type": "text", "text": text}],
        "usage": {"input_tokens": 3000, "output_tokens": 800, "cache_creation_input_tokens": 0,
                  "cache_read_input_tokens": 0, "server_tool_use": None},
    })


class FakeGateway:
    """Implements ClaudeGateway. Items in the queues may be Message objects or exceptions to raise."""

    def __init__(self, research: list | None = None, structured: list | None = None):
        self.research_queue = list(research or [])
        self.structured_queue = list(structured or [])
        self.research_calls: list[dict] = []
        self.structured_calls: list[dict] = []

    def research(self, *, model, system, messages, tools, effort, max_tokens, on_event):
        self.research_calls.append({
            "model": model, "system_hash": hashlib.sha256(system.encode()).hexdigest(), "tools": copy.deepcopy(tools),
            "messages": list(messages), "n_messages": len(messages), "effort": effort, "max_tokens": max_tokens,
        })
        if not self.research_queue:
            raise AssertionError("FakeGateway.research called more times than scripted")
        item = self.research_queue.pop(0)
        if isinstance(item, Exception):
            raise item
        for block in item.content:  # mimic streaming content_block_start events for server tools
            if block.type == "server_tool_use":
                on_event(SimpleNamespace(type="content_block_start", content_block=block))
        return item

    def structured(self, *, model, system, user, schema, effort, max_tokens):
        self.structured_calls.append({"model": model, "system": system, "user": user, "schema": schema,
                                      "effort": effort, "max_tokens": max_tokens})
        if not self.structured_queue:
            raise AssertionError("FakeGateway.structured called more times than scripted")
        item = self.structured_queue.pop(0)
        if isinstance(item, Exception):
            raise item
        text = next((b.text for b in item.content if b.type == "text"), "")
        return item, text


def full_pipeline_gateway() -> FakeGateway:
    return FakeGateway(
        research=[message("company_stage_a_1.json"), message("company_stage_a_2.json"), message("people_stage_b.json")],
        structured=[structured_message(load_json("structure_company.json")),
                    structured_message(load_json("structure_people.json"))],
    )
