"""FastAPI application factory: API under /api, built SPA at / with fallback (ARCHITECTURE.md §4)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.config import Settings, get_settings, set_settings
from app.db import create_all, make_engine, make_session_factory
from app.errors import envelope, register_error_handlers
from app.logging_config import configure_logging

log = logging.getLogger("app.main")

MAX_BODY = 256 * 1024
NOT_BUILT_HTML = (
    "<!doctype html><html><head><meta charset='utf-8'><title>Frontend not built</title></head>"
    "<body style='font-family:system-ui;padding:2rem'><h1>Frontend not built</h1>"
    "<p>Frontend not built. Run <code>npm run build</code> in internship-portal/frontend, or use the Vite dev "
    "server on :5173. The API keeps working under <code>/api</code>.</p></body></html>"
)


def create_app(settings: Settings | None = None, *, gateway_factory: Callable | None = None) -> FastAPI:
    settings = settings or get_settings()
    set_settings(settings)
    configure_logging(settings.log_level)
    engine = make_engine(settings.effective_database_url)
    session_factory = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from app.worker import ResearchWorker, recover_interrupted_jobs

        settings.data_path.mkdir(parents=True, exist_ok=True)
        create_all(engine)
        recover_interrupted_jobs(session_factory, settings)
        app.state.worker = None
        if settings.worker_enabled:
            app.state.worker = ResearchWorker(settings, session_factory, gateway_factory).start()
        log.info(
            "Internship Portal %s | model=%s fast=%s extract=%s | anthropic key present: %s | db=%s (%s) | "
            "worker=%s | auth=%s",
            __version__, settings.claude_model, settings.claude_fast_model, settings.extract_model,
            "yes" if settings.anthropic_configured else "no", settings.database_backend, settings.database_location,
            "on" if settings.worker_enabled else "off", "on" if settings.auth_enabled else "off",
        )
        try:
            yield
        finally:
            if app.state.worker is not None:
                app.state.worker.stop()
            engine.dispose()

    app = FastAPI(title="Internship Research Portal API", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.worker = None
    register_error_handlers(app)

    if settings.cors_origin_list:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                           allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def body_size_limit(request: Request, call_next):
        length = request.headers.get("content-length")
        if length is not None:
            try:
                too_big = int(length) > MAX_BODY
            except ValueError:
                too_big = False
            if too_big:
                return envelope(413, "payload_too_large", "Request body is larger than 256 KB.")
        return await call_next(request)

    from app.api import api_router

    app.include_router(api_router)

    @app.api_route("/api", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    async def api_not_found(request: Request) -> JSONResponse:
        return envelope(404, "not_found", f"No API route for {request.method} {request.url.path}.",
                        {"resource": "route", "id": request.url.path})

    dist: Path = settings.frontend_dist_path
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        index = dist / "index.html"
        if full_path:
            try:
                candidate = (dist / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(dist.resolve()):
                    return FileResponse(candidate)
            except (OSError, ValueError):
                pass
        if not index.is_file():
            return HTMLResponse(NOT_BUILT_HTML, status_code=503)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


def __getattr__(name: str):
    # `uvicorn app.main:app` resolves the app lazily, so importing this module (e.g. in tests) has no side effects.
    if name == "app":
        global app
        app = create_app()
        return app
    raise AttributeError(name)
