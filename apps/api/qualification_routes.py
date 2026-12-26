"""Phase 2 strict READ-ONLY qualification & Gate B FastAPI router (GET ONLY).

Architecture boundary compliance:
- Imports ONLY fastapi and apps.application.read_only_qualification_service.
- Never imports database, infrastructure, core.risk, core.financial, or MetaTrader5.
- Zero POST/PUT/PATCH/DELETE mutation routes exist anywhere in this router.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response

from apps.application.read_only_qualification_service import ReadOnlyQualificationService


def _json_resp(status_code: int, body: dict[str, Any]) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=body)


def build_qualification_read_only_router(
    service: ReadOnlyQualificationService,
) -> APIRouter:
    """Construct strict GET-only router for Gate B matrix and qualification report."""
    router = APIRouter(tags=["qualification-read-only"])

    @router.get("/v1/qualification/latest")
    def latest_qualification_report() -> JSONResponse:
        code, payload = service.get_latest_report()
        return _json_resp(code, payload)

    @router.get("/v1/qualification/latest/download")
    def download_qualification_report() -> Response:
        code, payload = service.get_latest_report()
        if code != 200:
            return _json_resp(code, payload)
        body_bytes = (
            json.dumps(payload["report"], indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        return Response(
            content=body_bytes,
            status_code=200,
            media_type="application/json",
            headers={
                "Content-Disposition": (
                    'attachment; filename="afts_qualification_report_redacted.json"'
                ),
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get("/v1/qualification/gate-b")
    def gate_b_matrix() -> JSONResponse:
        code, payload = service.get_gate_b_matrix()
        return _json_resp(code, payload)

    return router
