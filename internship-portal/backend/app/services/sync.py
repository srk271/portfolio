"""Phase 6 hook: one-way push of the export sheets (built by services/sheet_rows.py) to a sync target."""

from __future__ import annotations

from typing import Protocol

from app.services.sheet_rows import SheetData


class SyncTarget(Protocol):
    def push(self, sheets: list[SheetData]) -> None: ...


class NullSyncTarget:
    def push(self, sheets: list[SheetData]) -> None:  # noqa: D401 - intentionally does nothing
        return None
