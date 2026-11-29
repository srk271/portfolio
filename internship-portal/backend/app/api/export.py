from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db
from app.config import Settings
from app.models.enums import ActivityKind
from app.services.activity import log_activity
from app.services.export_excel import render_workbook
from app.services.sheet_rows import build_sheets

router = APIRouter(prefix="/export", tags=["export"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/xlsx")
def export_xlsx(include_unshortlisted: bool = Query(False), db: Session = Depends(get_db),
                settings: Settings = Depends(get_app_settings)) -> Response:
    sheets = build_sheets(db, include_unshortlisted, settings.tz)
    content = render_workbook(sheets, settings.tz)
    filename = f"internship-portal-{datetime.now(settings.tz).strftime('%Y%m%d-%H%M')}.xlsx"
    counts = ", ".join(f"{s.name}: {len(s.rows)}" for s in sheets)
    log_activity(db, ActivityKind.export_generated, f"Exported Excel workbook ({counts})")
    db.commit()
    return Response(content=content, media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
