"""Filter / sort / paginate helpers shared by list endpoints (API.md §1.1)."""

from __future__ import annotations

import math
from enum import Enum
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.errors import validation_error


def like_pattern(q: str) -> str:
    q = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{q}%"


def ilike(col, q: str):
    return col.ilike(like_pattern(q), escape="\\")


def parse_multi(value: str | None, enum_cls: type[Enum], name: str) -> list[str] | None:
    if value is None or not value.strip():
        return None
    out = []
    allowed = {m.value for m in enum_cls}
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if part not in allowed:
            raise validation_error(["query", name], f"Invalid value '{part}' for {name}. "
                                                    f"Allowed: {', '.join(sorted(allowed))}", "enum")
        out.append(part)
    return out or None


def parse_strings(value: str | None) -> list[str] | None:
    if value is None:
        return None
    parts = [p.strip() for p in value.split(",") if p.strip()]
    return parts or None


def order_by(sort: str | None, allowed: dict[str, Any], default: str, id_col) -> list:
    raw = (sort or default).strip()
    desc = raw.startswith("-")
    key = raw[1:] if desc else raw
    if key not in allowed:
        raise validation_error(["query", "sort"], f"Invalid sort '{raw}'. Allowed: {', '.join(allowed)} "
                                                  f"(prefix with - for descending)", "enum")
    col = allowed[key]
    clause = col.desc().nulls_last() if desc else col.asc().nulls_last()
    return [clause, id_col.desc()]


def paginate(session: Session, stmt: Select, page: int, page_size: int) -> tuple[list, int, int]:
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(session.scalar(count_stmt) or 0)
    rows = session.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    pages = math.ceil(total / page_size) if total else 0
    return rows, total, pages


def page_envelope(items: list, total: int, page: int, page_size: int, pages: int) -> dict:
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}
