"""Phase 2 strict READ-ONLY FastAPI router (GET endpoints ONLY).

Architecture boundary compliance:
- Imports ONLY fastapi and apps.application.read_only_mt5_service.
- Never imports database, infrastructure, core.risk, core.financial, or MetaTrader5.
- Zero POST/PUT/PATCH/DELETE mutation routes exist anywhere in this router.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService


def _parse_utc_query(raw: str, param_name: str) -> tuple[datetime | None, str | None]:
    text = raw.strip()
    if not text:
        return None, f"{param_name} must not be empty."
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None, f"{param_name} must be a valid RFC-3339 UTC timestamp."
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        return None, f"{param_name} must include UTC timezone offset."
    return parsed.astimezone(UTC), None


def _json_resp(status_code: int, body: dict[str, Any]) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=body)


def build_mt5_read_only_router(
    service: ReadOnlyMT5ApplicationService,
) -> APIRouter:
    """Construct strict GET-only router for Phase 2 read-only MT5 endpoints."""
    router = APIRouter(tags=["mt5-read-only"])

    @router.get("/v1/mt5/status")
    def mt5_status() -> JSONResponse:
        code, payload = service.get_status()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/terminal")
    def mt5_terminal() -> JSONResponse:
        code, payload = service.get_terminal_info()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/account")
    def mt5_account() -> JSONResponse:
        code, payload = service.get_account_info()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/symbols")
    def mt5_symbols() -> JSONResponse:
        code, payload = service.get_symbols()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/symbols/{symbol}")
    def mt5_symbol_info(symbol: str) -> JSONResponse:
        code, payload = service.get_symbol_info(symbol)
        return _json_resp(code, payload)

    @router.get("/v1/mt5/quotes/{symbol}")
    def mt5_quote(symbol: str) -> JSONResponse:
        code, payload = service.get_quote(symbol)
        return _json_resp(code, payload)

    @router.get("/v1/mt5/positions")
    def mt5_positions() -> JSONResponse:
        code, payload = service.get_positions()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/orders")
    def mt5_orders() -> JSONResponse:
        code, payload = service.get_orders()
        return _json_resp(code, payload)

    @router.get("/v1/mt5/history")
    def mt5_history(
        start_utc: str = Query(..., description="RFC-3339 UTC start timestamp"),
        end_utc: str = Query(..., description="RFC-3339 UTC end timestamp"),
    ) -> JSONResponse:
        start_dt, start_err = _parse_utc_query(start_utc, "start_utc")
        if start_err is not None or start_dt is None:
            return _json_resp(
                400,
                {
                    "ok": False,
                    "readiness_state": "ERROR",
                    "error": {"code": "INVALID_TIME_RANGE", "message": start_err},
                    "trading_authorized": False,
                    "execution_enabled": False,
                    "phase_4_execution": "NOT_AUTHORIZED",
                    "demo_order_permission": False,
                    "live_order_permission": False,
                },
            )
        end_dt, end_err = _parse_utc_query(end_utc, "end_utc")
        if end_err is not None or end_dt is None:
            return _json_resp(
                400,
                {
                    "ok": False,
                    "readiness_state": "ERROR",
                    "error": {"code": "INVALID_TIME_RANGE", "message": end_err},
                    "trading_authorized": False,
                    "execution_enabled": False,
                    "phase_4_execution": "NOT_AUTHORIZED",
                    "demo_order_permission": False,
                    "live_order_permission": False,
                },
            )
        code, payload = service.get_history(start_utc=start_dt, end_utc=end_dt)
        return _json_resp(code, payload)

    @router.get("/v1/broker/profile")
    def broker_profile() -> JSONResponse:
        code, payload = service.get_broker_profile()
        return _json_resp(code, payload)

    return router
