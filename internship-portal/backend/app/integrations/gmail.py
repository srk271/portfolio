"""Phase 4 hook. Gmail is not connected in the MVP; nothing here sends email."""

from __future__ import annotations

from typing import Protocol


class GmailClient(Protocol):
    def create_draft(self, to: str, subject: str, body: str) -> str: ...

    def send(self, draft_id: str) -> str: ...

    def list_replies(self, thread_id: str) -> list[dict]: ...


def is_connected() -> bool:
    return False
