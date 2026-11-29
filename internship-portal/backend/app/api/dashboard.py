from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db, today_local
from app.config import Settings
from app.schemas.dashboard import OverviewResponse
from app.services.dashboard import overview

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=OverviewResponse)
def get_overview(db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    return overview(db, settings, today_local(settings))
