"""Integration tests for FastAPI endpoints, settings guards, and PostgreSQL/Alembic.

Requires third-party dev dependencies (fastapi, httpx, pydantic-settings, sqlalchemy, alembic)
and a reachable PostgreSQL DATABASE_URL for DB migration checks.
"""

from __future__ import annotations

import os
import subprocess

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
pydantic = pytest.importorskip("pydantic")

from apps.api.main import create_app  # noqa: E402
from core.config.settings import Settings  # noqa: E402


def test_settings_forbid_trading_enabled_in_phase1() -> None:
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_trading_enabled=True)


def test_settings_forbid_live_mode_in_phase1() -> None:
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_allow_live_mode=True)


def test_api_health_ready_fail_closed_and_status() -> None:
    cfg = Settings(database_url=None)
    app = create_app(settings=cfg, db_engine=None)
    client = fastapi_testclient.TestClient(app)

    h = client.get("/health", headers={"X-Correlation-ID": "ci-corr-1"})
    assert h.status_code == 200
    assert h.headers["X-Correlation-ID"] == "ci-corr-1"
    assert h.json()["status"] == "ok"

    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["ready"] is False
    assert r.json()["trading_enabled"] is False

    s = client.get("/v1/status")
    assert s.status_code == 200
    assert s.json()["order_submission"] == "DISABLED"
    assert s.json()["mt5_integration"] == "NOT_IMPLEMENTED_PHASE_2"


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set (PostgreSQL unavailable)")
def test_alembic_upgrade_downgrade_upgrade_cycle() -> None:
    for cmd in (["alembic", "upgrade", "head"], ["alembic", "downgrade", "base"], ["alembic", "upgrade", "head"]):
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
        assert result.returncode == 0, f"{cmd} failed: {result.stderr}"
