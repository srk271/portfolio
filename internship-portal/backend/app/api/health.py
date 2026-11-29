from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.schemas.settings import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> dict:
    return {"status": "ok", "version": __version__}
