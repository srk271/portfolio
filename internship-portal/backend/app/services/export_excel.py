"""Render SheetData into a formatted .xlsx workbook with openpyxl (DATABASE.md §6)."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.services.sheet_rows import SheetData

HEADER_FILL = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)
WRAP_ALIGN = Alignment(wrap_text=True, vertical="top")
MAX_CELL = 32000


def _fill(color: str) -> PatternFill:
    return PatternFill(start_color=color, end_color=color, fill_type="solid")


TEXT_RULES = {
    "VERIFICATION": [("Verified", "C6EFCE"), ("Publicly listed but unverified", "FFEB9C"), ("Estimated", "FCE4D6"),
                     ("Not available", "EDEDED")],
    "OPP_STATUS": [("Currently Open", "C6EFCE"), ("Applications Not Yet Open", "DDEBF7"), ("Unverified", "FFEB9C"),
                   ("Networking Opportunity Only", "E4DFEC"), ("Closed", "EDEDED")],
    "JOB_STATUS": [("Completed", "C6EFCE"), ("Completed with warnings", "FFEB9C"), ("Failed", "FFC7CE"),
                   ("Cancelled", "EDEDED")],
    "OUTREACH": [("Replied", "C6EFCE"), ("Meeting scheduled", "C6EFCE"), ("Contacted", "DDEBF7"),
                 ("Not interested", "EDEDED"), ("Do not contact", "EDEDED")],
}
SCORE_RULES = [(("9", "10"), "C6EFCE"), (("7", "8"), "E2F0D9"), (("5", "6"), "FFEB9C"), (("0", "4"), "FFC7CE")]


def safe_text(value: str) -> str:
    return ILLEGAL_CHARACTERS_RE.sub("", value)[:MAX_CELL]


def _is_link(url: str) -> bool:
    u = url.strip().lower()
    return u.startswith("http://") or u.startswith("https://") or u.startswith("mailto:")


def _write(ws, row: int, col: int, value, kind: str, tz: ZoneInfo, wrap: bool) -> None:
    cell = ws.cell(row=row, column=col)
    if value is None or value == "" or value == []:
        return
    if isinstance(value, list):
        value = "; ".join(str(v) for v in value if v)
    if kind in ("link", "mailto") and isinstance(value, str):
        text = safe_text(value.strip())
        target = f"mailto:{text}" if kind == "mailto" and not text.lower().startswith("mailto:") else text
        cell.value = text
        if _is_link(target) and " " not in target:
            cell.hyperlink = target
            cell.style = "Hyperlink"
        if text[:1] in ("=", "+", "-", "@"):
            cell.data_type = "s"
        return
    if isinstance(value, datetime):
        local = value.astimezone(tz) if value.tzinfo else value
        if kind == "date":
            cell.value = local.date()
            cell.number_format = "yyyy-mm-dd"
        else:
            cell.value = local.replace(tzinfo=None)
            cell.number_format = "yyyy-mm-dd hh:mm"
    elif isinstance(value, date):
        cell.value = value
        cell.number_format = "yyyy-mm-dd"
    elif isinstance(value, bool):
        cell.value = "Yes" if value else "No"
    elif isinstance(value, (int, float)):
        cell.value = value
    else:
        text = safe_text(str(value))
        cell.value = text
        if text[:1] in ("=", "+", "-", "@"):
            cell.data_type = "s"  # formula-injection guard: store as a literal string
    if wrap:
        cell.alignment = WRAP_ALIGN


def render_workbook(sheets: list[SheetData], tz: ZoneInfo) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for sheet in sheets:
        ws = wb.create_sheet(title=sheet.name)
        ncols = len(sheet.columns)
        last_col = get_column_letter(ncols)
        for ci, spec in enumerate(sheet.columns, start=1):
            cell = ws.cell(row=1, column=ci, value=spec.header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = HEADER_ALIGN
            ws.column_dimensions[get_column_letter(ci)].width = spec.width
        ws.row_dimensions[1].height = 30
        for ri, row in enumerate(sheet.rows, start=2):
            for ci, spec in enumerate(sheet.columns, start=1):
                value = row[ci - 1] if ci - 1 < len(row) else None
                wrap = spec.kind == "wrap" or (spec.width >= 40 and spec.kind in ("text", "wrap"))
                _write(ws, ri, ci, value, spec.kind, tz, wrap)
        last_row = len(sheet.rows) + 1
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{last_col}{max(last_row, 1)}"
        if last_row >= 2:
            for ci, spec in enumerate(sheet.columns, start=1):
                if not spec.rule:
                    continue
                letter = get_column_letter(ci)
                rng = f"{letter}2:{letter}{last_row}"
                if spec.rule == "SCORE":
                    for (lo, hi), color in SCORE_RULES:
                        ws.conditional_formatting.add(rng, CellIsRule(operator="between", formula=[lo, hi],
                                                                      fill=_fill(color)))
                else:
                    for text, color in TEXT_RULES[spec.rule]:
                        ws.conditional_formatting.add(rng, FormulaRule(formula=[f'${letter}2="{text}"'],
                                                                       fill=_fill(color)))
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
