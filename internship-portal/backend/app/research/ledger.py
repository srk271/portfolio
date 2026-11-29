"""Source ledger: the engine's ground truth, built deterministically from tool-result blocks
(RESEARCH_ENGINE.md §6). The model's prose never adds entries."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Iterable

from app.models.enums import JobStep
from app.research.source_types import classify_source, is_broker
from app.services.normalize import base_domain, is_http_url, normalize_url

KIND_ORDER = ("cited", "fetched", "search_result", "user_input")
MAX_TEXT = 300_000
URL_IN_TEXT = re.compile(r"https?://[^\s\]\)>\"'⟦]+")
_LINE_KEYWORDS = ("@", "intern", "apply", "deadline", "stipend", "analyst")


def attr(obj: Any, name: str, default: Any = None) -> Any:
    """Read a field from an SDK model or a plain dict."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def iter_blocks(content: Iterable[Any] | None) -> Iterable[Any]:
    """Yield every block, descending into container blocks (e.g. nested tool calls with a `caller`)."""
    for block in content or []:
        yield block
        btype = attr(block, "type")
        if btype in ("text", "web_search_tool_result", "web_fetch_tool_result", "thinking", "server_tool_use"):
            continue
        inner = attr(block, "content")
        if isinstance(inner, list) and inner and attr(inner[0], "type") is not None:
            yield from iter_blocks(inner)


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str) and value:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            pass
    return datetime.now(UTC)


@dataclass
class LedgerEntry:
    id: str
    url: str
    key: str
    title: str | None = None
    kinds: set[str] = field(default_factory=set)
    page_age: str | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    snippets: list[str] = field(default_factory=list)
    text: str | None = None
    stages: set[str] = field(default_factory=set)

    def readable(self) -> str:
        return "\n".join(p for p in (self.text, "\n".join(self.snippets), self.title) if p)

    def kinds_sorted(self) -> list[str]:
        return [k for k in KIND_ORDER if k in self.kinds]

    @property
    def is_user_input_only(self) -> bool:
        return self.kinds == {"user_input"}


@dataclass
class IngestStats:
    searches: int = 0
    search_errors: int = 0
    fetches: int = 0
    fetch_errors: int = 0
    error_codes: list[str] = field(default_factory=list)


class SourceLedger:
    def __init__(self) -> None:
        self.entries: list[LedgerEntry] = []
        self._by_key: dict[str, LedgerEntry] = {}
        self._by_id: dict[str, LedgerEntry] = {}
        self.rendered_ids: set[str] = set()

    # --- construction -------------------------------------------------------------------------
    def _entry(self, url: str | None, stage: str, title: str | None = None) -> LedgerEntry | None:
        if not url or not is_http_url(url) or is_broker(url):
            return None
        key = normalize_url(url)
        if not key:
            return None
        entry = self._by_key.get(key)
        if entry is None:
            entry = LedgerEntry(id=f"S{len(self.entries) + 1}", url=url.strip(), key=key, title=title or None)
            self.entries.append(entry)
            self._by_key[key] = entry
            self._by_id[entry.id] = entry
        elif title and not entry.title:
            entry.title = title
        entry.stages.add(str(stage))
        return entry

    def add_user_input(self, url: str, stage: str = JobStep.research_company) -> LedgerEntry | None:
        entry = self._entry(url, stage)
        if entry is not None:
            entry.kinds.add("user_input")
        return entry

    def ingest(self, responses: Iterable[Any], stage: str) -> IngestStats:
        stats = IngestStats()
        for resp in responses:
            for block in iter_blocks(attr(resp, "content")):
                btype = attr(block, "type")
                if btype == "web_search_tool_result":
                    content = attr(block, "content")
                    if isinstance(content, list):
                        stats.searches += 1
                        for result in content:
                            if attr(result, "type") != "web_search_result":
                                continue
                            e = self._entry(attr(result, "url"), stage, attr(result, "title"))
                            if e is not None:
                                e.kinds.add("search_result")
                                if attr(result, "page_age") and not e.page_age:
                                    e.page_age = str(attr(result, "page_age"))
                    else:
                        stats.searches += 1
                        stats.search_errors += 1
                        stats.error_codes.append(f"Search failed: {attr(content, 'error_code', 'unknown')}")
                elif btype == "web_fetch_tool_result":
                    content = attr(block, "content")
                    if attr(content, "type") == "web_fetch_result":
                        stats.fetches += 1
                        doc = attr(content, "content")
                        e = self._entry(attr(content, "url"), stage, attr(doc, "title"))
                        if e is not None:
                            e.kinds.add("fetched")
                            e.retrieved_at = _parse_dt(attr(content, "retrieved_at"))
                            source = attr(doc, "source")
                            if attr(source, "type") == "text":
                                data = attr(source, "data") or ""
                                e.text = data[:MAX_TEXT]
                    else:
                        stats.fetches += 1
                        stats.fetch_errors += 1
                        stats.error_codes.append(f"Fetch failed: {attr(content, 'error_code', 'unknown')}")
                elif btype == "text":
                    for cit in attr(block, "citations") or []:
                        if attr(cit, "type") != "web_search_result_location":
                            continue
                        e = self._entry(attr(cit, "url"), stage, attr(cit, "title"))
                        if e is None:
                            continue
                        e.kinds.add("cited")
                        cited = (attr(cit, "cited_text") or "").strip()[:150]
                        if cited and cited not in e.snippets and len(e.snippets) < 5:
                            e.snippets.append(cited)
        return stats

    # --- lookup ---------------------------------------------------------------------------------
    def get(self, source_id: str | None) -> LedgerEntry | None:
        return self._by_id.get(source_id or "")

    def by_url(self, url: str | None) -> LedgerEntry | None:
        key = normalize_url(url) if url else None
        return self._by_key.get(key) if key else None

    def evidence(self, source_id: str) -> str:
        e = self.get(source_id)
        return e.readable() if e else ""

    def domains(self, kinds: set[str]) -> set[str]:
        return {d for e in self.entries if e.kinds & kinds for d in [base_domain(e.url)] if d}

    # --- report annotation and rendering -------------------------------------------------------------
    def _citation_ids(self, block: Any) -> list[str]:
        ids: list[str] = []
        for cit in attr(block, "citations") or []:
            e = self.by_url(attr(cit, "url"))
            if e is not None and e.id not in ids:
                ids.append(e.id)
        return ids

    def annotate(self, responses: Iterable[Any], stage: str) -> str:
        chunks: list[str] = []
        for resp in responses:
            parts: list[str] = []
            for block in attr(resp, "content") or []:
                if attr(block, "type") != "text":
                    continue
                text = attr(block, "text") or ""
                ids = self._citation_ids(block)
                parts.append(text + (f" ⟦{', '.join(ids)}⟧" if ids else ""))
            if parts:
                chunks.append("".join(parts))
        emitted = "\n\n".join(chunks)

        def _mark(m: re.Match) -> str:
            raw = m.group(0)
            url = raw.rstrip(".,;:")
            tail = raw[len(url):]
            e = self.by_url(url)
            return f"{url} ⟦{e.id if e else 'NOT IN LEDGER'}⟧{tail}"

        return URL_IN_TEXT.sub(_mark, emitted)

    def render(self, stage: str, report_text: str = "", cap: int = 100) -> str:
        stage = str(stage)
        referenced = {normalize_url(u.rstrip(".,;:")) for u in URL_IN_TEXT.findall(report_text or "")}
        mine = [e for e in self.entries if stage in e.stages]
        buckets = [
            [e for e in mine if "cited" in e.kinds],
            [e for e in mine if "fetched" in e.kinds],
            [e for e in mine if e.key in referenced],
            [e for e in mine if "user_input" in e.kinds],
            [e for e in mine if "search_result" in e.kinds and base_domain(e.url) == "linkedin.com"],
        ]
        chosen: list[LedgerEntry] = []
        seen: set[str] = set()
        for bucket in buckets:
            for e in bucket:
                if e.id not in seen and len(chosen) < cap:
                    chosen.append(e)
                    seen.add(e.id)
        chosen.sort(key=lambda e: int(e.id[1:]))
        self.rendered_ids |= seen
        lines: list[str] = []
        for e in chosen:
            title = (e.title or "").replace('"', "'")
            lines.append(f"[{e.id}] kind={','.join(e.kinds_sorted())} | {e.url} | title: \"{title}\" | "
                         f"page_age: {e.page_age or '—'} | retrieved: {e.retrieved_at.date().isoformat()}")
            for snip in e.snippets:
                lines.append(f"     quote: \"{snip}\"")
            if e.text:
                excerpt = re.sub(r"\s+", " ", e.text[:1200]).strip()
                lines.append(f"     excerpt: \"{excerpt}\"")
                picked = 0
                for raw in e.text.splitlines():
                    line = raw.strip()
                    if line and any(k in line.lower() for k in _LINE_KEYWORDS):
                        lines.append(f"     line: \"{line[:200]}\"")
                        picked += 1
                        if picked >= 10:
                            break
        return "\n".join(lines) if lines else "(no sources were retrieved)"

    def persisted(self, company_domain: str | None) -> list[dict]:
        out = []
        for e in self.entries:
            if e.id not in self.rendered_ids:
                continue
            out.append({
                "id": e.id,
                "url": e.url,
                "title": e.title,
                "kinds": e.kinds_sorted(),
                "source_type": classify_source(e.url, company_domain, e.kinds).value,
                "page_age": e.page_age,
                "retrieved_at": e.retrieved_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "snippets": list(e.snippets),
            })
        return out


def collect_text(responses: Iterable[Any]) -> str:
    chunks = []
    for resp in responses:
        parts = [attr(b, "text") or "" for b in (attr(resp, "content") or []) if attr(b, "type") == "text"]
        joined = "".join(parts).strip()
        if joined:
            chunks.append(joined)
    return "\n\n".join(chunks)
