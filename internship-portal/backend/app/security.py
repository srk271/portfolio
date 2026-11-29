"""Optional password auth: PORTAL_PASSWORD -> signed session cookie (ARCHITECTURE.md §4.3)."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import secrets
import sys
import time
from pathlib import Path

from fastapi import Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import Settings
from app.errors import ApiError

COOKIE_NAME = "portal_session"
SALT = "portal-session"
TOKEN_VERSION = 2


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


def password_version(settings: Settings) -> str:
    """HMAC of PORTAL_PASSWORD keyed with the session secret: changing the password revokes every session, and the
    cookie (readable, only signed) never carries anything that helps guess the password."""
    return hmac.new(session_secret(settings).encode("utf-8"), (settings.portal_password or "").encode("utf-8"),
                    hashlib.sha256).hexdigest()[:32]


def make_token(settings: Settings) -> str:
    return serializer(settings).dumps({"v": TOKEN_VERSION, "pv": password_version(settings), "iat": int(time.time())})


def is_authenticated(request: Request, settings: Settings) -> bool:
    if not settings.auth_enabled:
        return True
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return False
    max_age = settings.session_max_age_days * 86400
    try:
        data = serializer(settings).loads(token, max_age=max_age)
    except BadSignature:
        return False
    if not isinstance(data, dict) or data.get("v") != TOKEN_VERSION:
        return False  # tokens from before password versioning are not accepted
    if not hmac.compare_digest(str(data.get("pv", "")), password_version(settings)):
        return False
    iat = data.get("iat")
    now = time.time()
    return isinstance(iat, int) and iat <= now + 300 and now - iat <= max_age


# --- bind-address safety (ARCHITECTURE.md §4.3) --------------------------------------------------------------------

class InsecureBindError(RuntimeError):
    pass


def is_loopback(host: str) -> bool:
    h = (host or "").strip().strip("[]").lower()
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def check_bind_safety(host: str, settings: Settings) -> None:
    """Refuse to serve on a non-loopback address without a password, unless ALLOW_INSECURE_LAN=1."""
    if is_loopback(host) or settings.auth_enabled or settings.allow_insecure_lan:
        return
    raise InsecureBindError(
        f"Refusing to listen on {host}: PORTAL_PASSWORD is not set, so anyone on the network could use the portal "
        f"(and spend your Anthropic credit). Set PORTAL_PASSWORD in internship-portal/.env, bind to 127.0.0.1 "
        f"(the default), or set ALLOW_INSECURE_LAN=1 to accept the risk explicitly.")


def bind_host(settings: Settings, argv: list[str] | None = None) -> str:
    """The address being served: `--host` when running under the uvicorn CLI, otherwise HOST (settings.host)."""
    argv = sys.argv if argv is None else argv
    prog = (argv[0] if argv else "").replace("\\", "/")
    if "uvicorn" in os.path.basename(prog) or prog.endswith("uvicorn/__main__.py"):
        for i, arg in enumerate(argv):
            if arg == "--host" and i + 1 < len(argv):
                return argv[i + 1]
            if arg.startswith("--host="):
                return arg.split("=", 1)[1]
        return "127.0.0.1"  # uvicorn's own default
    return settings.host


def require_auth(request: Request) -> None:
    settings: Settings = request.app.state.settings
    if not is_authenticated(request, settings):
        raise ApiError(401, "auth_required", "Sign in to use the portal.", None)
