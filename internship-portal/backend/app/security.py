"""Optional password auth: PORTAL_PASSWORD -> signed session cookie (ARCHITECTURE.md §4.3)."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from fastapi import Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import Settings
from app.errors import ApiError

COOKIE_NAME = "portal_session"
SALT = "portal-session"


def session_secret(settings: Settings) -> str:
    if settings.session_secret:
        return settings.session_secret
    path: Path = settings.data_path / ".session_secret"
    try:
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    except OSError:
        pass
    value = secrets.token_urlsafe(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(value)
    return value


def serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(session_secret(settings), salt=SALT)


def make_token(settings: Settings) -> str:
    return serializer(settings).dumps({"v": 1})


def is_authenticated(request: Request, settings: Settings) -> bool:
    if not settings.auth_enabled:
        return True
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return False
    try:
        serializer(settings).loads(token, max_age=settings.session_max_age_days * 86400)
        return True
    except BadSignature:
        return False


def require_auth(request: Request) -> None:
    settings: Settings = request.app.state.settings
    if not is_authenticated(request, settings):
        raise ApiError(401, "auth_required", "Sign in to use the portal.", None)
