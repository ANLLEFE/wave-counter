from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from wavecounter.api import router
from wavecounter.auth_api import AuthLimits
from wavecounter.auth_api import router as auth_router
from wavecounter.calibration_api import router as calibration_router
from wavecounter.config import Settings
from wavecounter.database import Database, DatabaseCode, DatabaseError
from wavecounter.http import (
    RequestBoundary,
    build_logger,
    handle_http_error,
    handle_validation_error,
)

WEB_ROOT = Path(__file__).resolve().parent / "web"


def open_database(settings: Settings) -> Database:
    try:
        path = settings.database_path.resolve()
    except OSError:
        raise DatabaseError(DatabaseCode.UNAVAILABLE, "Database path is unavailable.") from None
    if path.is_relative_to(WEB_ROOT):
        raise DatabaseError(DatabaseCode.UNAVAILABLE, "Database must be outside the web root.")
    database = Database(path, settings.database_busy_timeout_ms)
    database.initialize()
    return database


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()
    logger = build_logger(settings.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.database = await run_in_threadpool(open_database, settings)
        logger.info("application_started")
        try:
            yield
        finally:
            del application.state.database
            logger.info("application_stopped")

    app = FastAPI(
        title="WaveCounter",
        debug=False,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.expose_openapi else None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.auth_limits = AuthLimits()
    app.add_middleware(RequestBoundary, logger=logger, auth_origin=settings.auth_origin)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.include_router(router)
    app.include_router(auth_router)
    app.include_router(calibration_router)
    app.mount("/assets", StaticFiles(directory=WEB_ROOT / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/login", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    @app.get("/kiosk", include_in_schema=False)
    async def web_page(request: Request) -> Response:
        path = request.url.path
        if (
            settings.auth_origin == "http://127.0.0.1:8000"
            and request.url.scheme == "http"
            and request.headers.getlist("host") == ["localhost:8000"]
            and request.client is not None
            and request.client.host == "127.0.0.1"
        ):
            return RedirectResponse(
                settings.auth_origin + path, headers={"Cache-Control": "no-store"}
            )
        if path == "/":
            return FileResponse(WEB_ROOT / "index.html", headers={"Cache-Control": "no-cache"})
        return FileResponse(WEB_ROOT / "access.html", headers={"Cache-Control": "no-store"})

    return app
