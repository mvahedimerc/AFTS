"""PostgreSQL + Alembic integration tests for Phase 2 broker profile persistence.

Requires reachable PostgreSQL via ``DATABASE_URL`` environment variable.
Skipped cleanly when ``DATABASE_URL`` is unset.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
alembic_command = pytest.importorskip("alembic.command")
alembic_config = pytest.importorskip("alembic.config")
sqlalchemy = pytest.importorskip("sqlalchemy")

from apps.api.main import create_app  # noqa: E402
from core.broker.models import (  # noqa: E402
    BrokerCapabilityProfile,
    DataSourceStatus,
    SymbolSpecDTO,
)
from core.config.settings import Settings  # noqa: E402
from database.models import (  # noqa: E402
    AuditEventRecord,
    BrokerCapabilityProfileRecord,
    BrokerSpecSnapshotStub,
)
from database.session import build_engine, build_session_factory  # noqa: E402
from infrastructure.persistence.broker_profile_store import (  # noqa: E402
    SQLAlchemyBrokerProfileStore,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"),
    reason="DATABASE_URL not set (PostgreSQL unavailable)",
)

_RAW_LOGIN = "765432198"
_MASKED_LOGIN = "***198"
_BINDING_TEXT = "afts-pg-integration-deterministic-32bytes"
_BINDING_BYTES = _BINDING_TEXT.encode("utf-8")


def _sample_profile(
    captured_at_utc: datetime,
    *,
    swap_long: str = "-2.500",
) -> BrokerCapabilityProfile:
    return BrokerCapabilityProfile(
        broker_id="ifc_markets",
        broker_company="IFC Markets Corp.",
        broker_server="IFCMarkets-Demo",
        account_id=_RAW_LOGIN,
        account_currency="USD",
        account_type="DEMO",
        terminal_id="TERM-PG-01",
        captured_at_utc=captured_at_utc,
        profile_version="p1.5-readonly-live",
        source_status=DataSourceStatus.LIVE_MT5_READ_ONLY,
        symbols=(
            SymbolSpecDTO(
                symbol="EURUSD",
                base_currency="EUR",
                quote_currency="USD",
                profit_currency="USD",
                margin_currency="EUR",
                digits=5,
                point=Decimal("0.00001"),
                trade_tick_size=Decimal("0.00001"),
                trade_tick_value=Decimal("1.0000"),
                contract_size=Decimal("100000.0000"),
                volume_min=Decimal("0.01"),
                volume_max=Decimal("100.00"),
                volume_step=Decimal("0.01"),
                volume_limit=Decimal("500.00"),
                stops_level=Decimal("10"),
                freeze_level=Decimal("5"),
                trade_mode="FULL",
                calculation_mode="FOREX",
                execution_mode="MARKET",
                filling_mode="FOK",
                expiration_mode="GTC",
                swap_mode="POINTS",
                swap_long=Decimal(swap_long),
                swap_short=Decimal("0.500"),
                margin_initial=Decimal("0.00"),
                margin_maintenance=Decimal("0.00"),
                allowed_order_types=("MARKET", "LIMIT", "STOP"),
            ),
        ),
    )


def test_migration_0002_reversible_and_preserves_phase1_table() -> None:
    db_url = os.environ["DATABASE_URL"]
    cfg = alembic_config.Config("alembic.ini")
    alembic_command.upgrade(cfg, "0001_phase1_foundation")

    engine = build_engine(db_url)
    session_factory = build_session_factory(engine)
    stub_id = uuid4()
    stub_symbol = f"SYM{stub_id.hex[:8].upper()}"
    try:
        with session_factory() as session:
            session.add(
                BrokerSpecSnapshotStub(
                    id=stub_id,
                    symbol=stub_symbol,
                    spec_version="v1-phase1",
                    profit_calc_mode="FOREX",
                    volume_min=Decimal("0.01"),
                    is_verified=False,
                )
            )
            session.commit()

        alembic_command.upgrade(cfg, "head")
        alembic_command.downgrade(cfg, "0001_phase1_foundation")
        alembic_command.upgrade(cfg, "head")

        with session_factory() as session:
            preserved = session.execute(
                sqlalchemy.select(BrokerSpecSnapshotStub).where(
                    BrokerSpecSnapshotStub.id == stub_id
                )
            ).scalar_one_or_none()
            assert preserved is not None
            assert preserved.symbol == stub_symbol
            session.delete(preserved)
            session.commit()
    finally:
        engine.dispose()


def test_postgres_profile_store_roundtrip_concurrency_and_api_get_only() -> None:
    db_url = os.environ["DATABASE_URL"]
    cfg = alembic_config.Config("alembic.ini")
    alembic_command.upgrade(cfg, "head")

    engine = build_engine(db_url)
    session_factory = build_session_factory(engine)
    now_utc = datetime.now(tz=UTC).replace(microsecond=0)
    store = SQLAlchemyBrokerProfileStore(
        session_factory=session_factory,
        expected_broker_id="ifc_markets",
        expected_broker_server="IFCMarkets-Demo",
        expected_terminal_id="TERM-PG-01",
        binding_secret=_BINDING_BYTES,
        allow_simulated=False,
        record_audit_event=True,
    )
    try:
        with session_factory() as session:
            session.execute(sqlalchemy.delete(BrokerCapabilityProfileRecord))
            session.execute(
                sqlalchemy.delete(AuditEventRecord).where(
                    AuditEventRecord.event_type == "broker_profile.snapshot_saved"
                )
            )
            session.commit()

        older = _sample_profile(now_utc - timedelta(minutes=15), swap_long="-2.500")
        newer = _sample_profile(now_utc, swap_long="-2.750")
        r1 = store.save_snapshot_record(older)

        # Concurrent save of the exact same snapshot across two independent store
        # instances exercises PostgreSQL unique constraint & IntegrityError recovery.
        peer_store = SQLAlchemyBrokerProfileStore(
            session_factory=session_factory,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-PG-01",
            binding_secret=_BINDING_BYTES,
            allow_simulated=False,
            record_audit_event=True,
        )
        barrier = threading.Barrier(2)
        ids: list[str] = []
        errs: list[Exception] = []

        def _save_newer(writer: SQLAlchemyBrokerProfileStore) -> None:
            try:
                barrier.wait(timeout=5)
                ids.append(writer.save_snapshot_record(newer).snapshot_id)
            except Exception as exc:
                errs.append(exc)

        t1 = threading.Thread(target=_save_newer, args=(store,))
        t2 = threading.Thread(target=_save_newer, args=(peer_store,))
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)
        assert errs == []
        assert len(ids) == 2
        assert ids[0] == ids[1]

        loaded = store.load_latest_record()
        assert loaded is not None
        assert loaded.snapshot_id == ids[0]
        assert loaded.profile.account_id == _MASKED_LOGIN
        assert loaded.profile.captured_at_utc.utcoffset() == timedelta(0)
        assert format(loaded.profile.symbols[0].swap_long or Decimal(0), "f") == "-2.750"
        assert store.verify_account_binding(loaded, _RAW_LOGIN) is True
        assert store.verify_account_binding(loaded, "000000000") is False

        history = store.load_history(limit=10)
        assert [item.snapshot_id for item in history] == [ids[0], r1.snapshot_id]

        with session_factory() as session:
            audits = session.execute(
                sqlalchemy.select(AuditEventRecord).where(
                    AuditEventRecord.event_type == "broker_profile.snapshot_saved"
                )
            ).scalars().all()
            assert len(audits) == 2
            for row in audits:
                dump = json.dumps(row.payload_json)
                assert _RAW_LOGIN not in dump
                assert loaded.account_binding_digest not in dump
                assert loaded.raw_content_sha256 not in dump

        # FastAPI integration check with real PostgreSQL engine (GET-only, redacted)
        app = create_app(
            settings=Settings(
                database_url=db_url,  # type: ignore[arg-type]
                afts_execution_mode="READ_ONLY",
                afts_broker_id="ifc_markets",
                afts_broker_server="IFCMarkets-Demo",
                afts_mt5_terminal_path=r"C:\Program Files\IFC Markets MT5\terminal64.exe",
                afts_terminal_id="TERM-PG-01",
                afts_account_login=_RAW_LOGIN,
                afts_profile_binding_key=_BINDING_TEXT,  # type: ignore[arg-type]
            ),
            db_engine=engine,
        )
        with fastapi_testclient.TestClient(app) as client:
            st = client.get("/v1/status")
            assert st.status_code == 200
            st_body = st.json()
            assert st_body["database_ready"] is True
            assert st_body["broker_profile"]["configured"] is True
            assert st_body["broker_profile"]["storage_mode"] == "CONFIGURED"
            assert st_body["broker_profile"]["state"] == "AVAILABLE"
            assert _RAW_LOGIN not in st.text

            prof = client.get("/v1/broker/profile")
            assert prof.status_code == 200
            prof_body = prof.json()
            assert prof_body["profile_state"] == "AVAILABLE"
            assert prof_body["profile"]["account_id"] == _MASKED_LOGIN
            assert _RAW_LOGIN not in prof.text
            assert client.post("/v1/broker/profile").status_code == 405
            assert prof_body["trading_authorized"] is False
            assert prof_body["execution_enabled"] is False
            assert prof_body["phase_4_execution"] == "NOT_AUTHORIZED"
            assert prof_body["demo_order_permission"] is False
            assert prof_body["live_order_permission"] is False
    finally:
        engine.dispose()
