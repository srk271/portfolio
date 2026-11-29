"""api_router = /api; every router except health and auth requires auth (a no-op without PORTAL_PASSWORD)."""

from fastapi import APIRouter, Depends

from app.api import (
    auth,
    automation,
    companies,
    contacts,
    dashboard,
    export,
    health,
    opportunities,
    outreach,
    research,
    settings,
)
from app.security import require_auth

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
_protected = [Depends(require_auth)]
for _r in (settings.router, dashboard.router, research.router, companies.router, contacts.router,
           opportunities.router, outreach.router, automation.router, export.router):
    api_router.include_router(_r, dependencies=_protected)
