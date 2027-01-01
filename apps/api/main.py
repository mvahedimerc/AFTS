"""FastAPI Phase 1 Foundation Service — NO order submission, NO MT5 runtime.

Provides:
- Correlation-ID middleware & redacted structured error responses
- Strict explicit CORS allowlist (never wildcard)
- GET /health  (liveness)
- GET /ready   (DB-aware fail-closed readiness; returns 503 when DB unreachable)
- GET /v1/status (read-only phase & safety state)
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from core.config.settings import Settings, get_settings
from core.domain.models import utc_now
from core.financial.decimal_math import format_utc_rfc3339
from core.logging.structured import configure_logging, get_correlation_id, set_correlation_id
from core.risk.policy import get_production_policy_guard
from database.session import build_engine, check_database_health
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine

from apps.api.mt5_routes import build_mt5_read_only_router
from apps.api.qualification_routes import build_qualification_read_only_router
from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService
from apps.application.read_only_qualification_service import (
    ReadOnlyQualificationService,
    build_default_qualification_service,
)
from apps.runtime import ReadOnlyMT5Runtime, build_read_only_mt5_runtime

logger = logging.getLogger("afts.api")


def create_app(
    *,
    settings: Settings | None = None,
    db_engine: Engine | None = None,
    read_only_mt5_service: ReadOnlyMT5ApplicationService | None = None,
    qualification_service: ReadOnlyQualificationService | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.afts_log_level)

    mt5_runtime: ReadOnlyMT5Runtime | None = None
    if read_only_mt5_service is not None:
        mt5_service = read_only_mt5_service
    else:
        mt5_runtime = build_read_only_mt5_runtime(cfg)
        mt5_service = mt5_runtime.service

    qual_service = qualification_service or build_default_qualification_service()

    engine = db_engine
    if engine is None and cfg.database_url is not None:
        raw_url = cfg.database_url.get_secret_value().strip()
        if raw_url:
            engine = build_engine(raw_url)

    @asynccontextmanager
    async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if mt5_runtime is not None:
            mt5_runtime.startup()
        try:
            yield
        finally:
            if mt5_runtime is not None:
                mt5_runtime.shutdown()

    app = FastAPI(
        title="AFTS Phase 1 Foundation API",
        version="0.1.0",
        docs_url="/docs" if cfg.afts_env != "production" else None,
        redoc_url=None,
        lifespan=_lifespan if mt5_runtime is not None else None,
    )
    app.state.read_only_mt5_runtime = mt5_runtime

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list(),
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["X-Correlation-ID", "Content-Type"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming = request.headers.get("X-Correlation-ID")
        cid = set_correlation_id(incoming)
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = cid
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled API exception on %s: %s", request.url.path, type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "correlation_id": get_correlation_id(),
                "timestamp_utc": format_utc_rfc3339(utc_now()),
            },
        )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "afts-api-phase1",
            "timestamp_utc": format_utc_rfc3339(utc_now()),
            "correlation_id": get_correlation_id(),
        }

    @app.get("/ready")
    def ready() -> Response:
        db_ok, db_detail = check_database_health(engine)
        guard = get_production_policy_guard()
        policy_ready = guard.is_ready()
        is_ready = db_ok and policy_ready
        payload = {
            "ready": is_ready,
            "database": db_detail,
            "policy_ready": policy_ready,
            "policy_state": guard.state.value,
            "trading_enabled": False,
            "mt5_connected": False,
            "timestamp_utc": format_utc_rfc3339(utc_now()),
            "correlation_id": get_correlation_id(),
        }
        return JSONResponse(status_code=200 if is_ready else 503, content=payload)

    @app.get("/v1/status")
    def status() -> dict[str, Any]:
        db_ok, db_detail = check_database_health(engine)
        guard = get_production_policy_guard()
        policy_ready = guard.is_ready()
        return {
            "phase": "PHASE_1_FOUNDATION",
            "env": cfg.afts_env,
            "trading_enabled": False,
            "execution_mode": cfg.afts_execution_mode,
            "live_mode_allowed": False,
            "mt5_integration": "NOT_IMPLEMENTED_PHASE_2",
            "order_submission": "DISABLED",
            "database": db_detail,
            "policy_ready": policy_ready,
            "policy_state": guard.state.value,
            "ready": db_ok and policy_ready,
            "timestamp_utc": format_utc_rfc3339(utc_now()),
            "correlation_id": get_correlation_id(),
        }

    app.include_router(build_mt5_read_only_router(mt5_service))
    app.include_router(build_qualification_read_only_router(qual_service))

    return app


app = create_app()
