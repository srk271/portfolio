"""API error envelope: every non-2xx JSON response is {"error": {"code", "message", "details"}}."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app.errors")

ANTHROPIC_NOT_CONFIGURED_MESSAGE = (
    "Research needs an Anthropic API key. Add ANTHROPIC_API_KEY=... to internship-portal/.env "
    "and restart the server."
)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def not_found(resource: str, id_: Any) -> ApiError:
    label = resource.replace("_", " ").capitalize()  # "research_job" -> "Research job"
    return ApiError(404, "not_found", f"{label} {id_} not found.", {"resource": resource, "id": id_})


def anthropic_not_configured() -> ApiError:
    return ApiError(503, "anthropic_not_configured", ANTHROPIC_NOT_CONFIGURED_MESSAGE, {"missing": ["ANTHROPIC_API_KEY"]})


def validation_error(loc: list, msg: str, type_: str = "value_error") -> ApiError:
    return ApiError(422, "validation_error", msg, {"fields": [{"loc": loc, "msg": msg, "type": type_}]})


def envelope(status: int, code: str, message: str, details: Any = None, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "details": details}},
        headers=headers,
    )


_HTTP_CODES = {
    400: "bad_request",
    401: "auth_required",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "too_many_requests",
}


def _jsonable(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    return str(value)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return envelope(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "internal_error" if exc.status_code >= 500 else "bad_request")
        message = exc.detail if isinstance(exc.detail, str) else code.replace("_", " ").capitalize()
        if exc.status_code == 404 and message == "Not Found":
            message = "Not found."
        return envelope(exc.status_code, code, message, None, getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        fields = [
            {"loc": _jsonable(list(e.get("loc", []))), "msg": str(e.get("msg", "")), "type": str(e.get("type", ""))}
            for e in exc.errors()
        ]
        first = fields[0]["msg"] if fields else "Invalid request."
        return envelope(422, "validation_error", f"Validation failed: {first}", {"fields": fields})

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("Unhandled error", exc_info=exc)
        return envelope(500, "internal_error", "An unexpected error occurred. See the server log for details.")
