"""Integration tests for FastAPI endpoints, settings guards, and PostgreSQL/Alembic.

Requires third-party dev dependencies (fastapi, httpx, pydantic-settings, sqlalchemy, alembic)
and a reachable PostgreSQL DATABASE_URL for DB migration checks.
"""

from __future__ import annotations

import os

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
pydantic = pytest.importorskip("pydantic")
alembic_command = pytest.importorskip("alembic.command")
alembic_config = pytest.importorskip("alembic.config")

from apps.api.main import create_app  # noqa: E402
from core.config.settings import Settings  # noqa: E402


def test_settings_forbid_trading_enabled_in_phase1() -> None:
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_trading_enabled=True)


def test_settings_forbid_live_mode_in_phase1() -> None:
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_allow_live_mode=True)


def test_settings_iso4217_worker_policy_and_extra_forbid() -> None:
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_account_currency="ZZZ")
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_account_currency="XAU")
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_risk_authority_workers=2)
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_risk_authority_workers=True)  # type: ignore[arg-type]
    with pytest.raises(pydantic.ValidationError):
        Settings(afts_risk_policy_sha256="not-a-sha256")
    with pytest.raises(pydantic.ValidationError):
        Settings(unknown_unexpected_env_key="boom")  # type: ignore[call-arg]
    ok = Settings(
        afts_account_currency="usd",
        afts_risk_authority_workers=1,
        afts_risk_policy_sha256="a" * 64,
    )
    assert ok.afts_account_currency == "USD"
    assert ok.afts_risk_authority_workers == 1


def test_api_health_ready_fail_closed_and_status() -> None:
    cfg = Settings(database_url=None)
    app = create_app(settings=cfg, db_engine=None)
    client = fastapi_testclient.TestClient(app)

    h = client.get("/health", headers={"X-Correlation-ID": "ci-corr-1"})
    assert h.status_code == 200
    assert h.headers["X-Correlation-ID"] == "ci-corr-1"
    assert h.json()["status"] == "ok"
    assert h.json()["timestamp_utc"].endswith("Z")

    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["ready"] is False
    assert r.json()["policy_ready"] is False
    assert r.json()["policy_state"] == "UNINITIALIZED"
    assert r.json()["trading_enabled"] is False
    assert r.json()["timestamp_utc"].endswith("Z")

    s = client.get("/v1/status")
    assert s.status_code == 200
    status = s.json()
    assert status["phase"] == "PHASE_2_READ_ONLY"
    assert status["order_submission"] == "DISABLED"
    assert status["mt5_integration"] == "NOT_CONFIGURED"
    assert status["mt5_connected"] is False
    assert status["mt5_trading_ready"] is False
    assert status["database_ready"] is False
    assert status["policy_ready"] is False
    assert status["policy_state"] == "UNINITIALIZED"
    assert status["trading_authorized"] is False
    assert status["execution_enabled"] is False
    assert status["phase_4_execution"] == "NOT_AUTHORIZED"
    assert status["demo_order_permission"] is False
    assert status["live_order_permission"] is False
    assert status["timestamp_utc"].endswith("Z")


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"),
    reason="DATABASE_URL not set (PostgreSQL unavailable)",
)
def test_alembic_upgrade_downgrade_upgrade_cycle() -> None:
    """Exercise reversible migrations using Alembic's Python API (no subprocess)."""
    cfg = alembic_config.Config("alembic.ini")
    alembic_command.upgrade(cfg, "head")
    alembic_command.downgrade(cfg, "base")
    alembic_command.upgrade(cfg, "head")
