from __future__ import annotations

import hmac
import time

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_app_settings
from app.config import Settings
from app.errors import ApiError
from app.schemas.settings import AuthStatus, LoginRequest
from app.security import COOKIE_NAME, is_authenticated, make_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatus)
def auth_status(request: Request, settings: Settings = Depends(get_app_settings)) -> dict:
    return {"auth_enabled": settings.auth_enabled, "authenticated": is_authenticated(request, settings)}


@router.post("/login", status_code=204)
def login(body: LoginRequest, settings: Settings = Depends(get_app_settings)) -> Response:
    response = Response(status_code=204)
    if not settings.auth_enabled:
        return response
    if not hmac.compare_digest(body.password.encode("utf-8"), (settings.portal_password or "").encode("utf-8")):
        time.sleep(0.5)
        raise ApiError(401, "invalid_credentials", "Incorrect password.", None)
    response.set_cookie(COOKIE_NAME, make_token(settings), max_age=settings.session_max_age_days * 86400,
                        httponly=True, samesite="lax", path="/", secure=settings.cookie_secure)
    return response


@router.post("/logout", status_code=204)
def logout(settings: Settings = Depends(get_app_settings)) -> Response:
    response = Response(status_code=204)
    response.set_cookie(COOKIE_NAME, "", max_age=0, httponly=True, samesite="lax", path="/",
                        secure=settings.cookie_secure)
    return response
