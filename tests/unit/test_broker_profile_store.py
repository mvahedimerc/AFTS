"""Unit tests for Phase 2 persistent broker profile lifecycle and store adapter.

Pure stdlib tests always run (no SQLAlchemy or live MT5 required).
SQLAlchemy-backed adapter tests run automatically when ``sqlalchemy`` is
installed (in CI / developer venv) using an isolated in-memory SQLite engine
with foreign keys enabled.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import threading
import unittest
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService
from apps.application.read_only_qualification_service import (
    ReadOnlyQualificationService,
)
from apps.runtime import (
    ReadOnlyMT5Runtime,
    build_read_only_mt5_runtime,
    build_system_status_payload,
)
from core.broker.models import (
    BrokerCapabilityProfile,
    DataSourceStatus,
    MT5ReadOnlyError,
    ReadinessState,
    StoredBrokerProfileRecord,
    SymbolSpecDTO,
    compute_account_binding_digest,
)

_BASE_UTC = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)
_RAW_LOGIN = "876543219"
_MASKED_LOGIN = "***219"
_BINDING_BYTES_A = bytes(range(32))
_BINDING_BYTES_B = bytes(range(1, 33))
_HAS_SQLALCHEMY = importlib.util.find_spec("sqlalchemy") is not None


def _make_symbol(
    symbol: str = "EURUSD",
    *,
    contract_size: Decimal | None = Decimal("100000.00"),
    trade_tick_value: Decimal | None = Decimal("1.0000"),
    swap_long: Decimal | None = Decimal("-2.50"),
    allowed_order_types: tuple[str, ...] | None = ("MARKET", "LIMIT", "STOP"),
) -> SymbolSpecDTO:
    return SymbolSpecDTO(
        symbol=symbol,
        base_currency="EUR",
        quote_currency="USD",
        profit_currency="USD",
        margin_currency="EUR",
        digits=5,
        point=Decimal("0.00001"),
        trade_tick_size=Decimal("0.00001"),
        trade_tick_value=trade_tick_value,
        contract_size=contract_size,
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
        swap_long=swap_long,
        swap_short=Decimal("0.50"),
        margin_initial=Decimal("0.00"),
        margin_maintenance=Decimal("0.00"),
        allowed_order_types=allowed_order_types,
    )


def _make_profile(
    *,
    broker_id: str = "ifc_markets",
    broker_company: str = "IFC Markets Corp.",
    broker_server: str = "IFCMarkets-Demo",
    account_id: str = _RAW_LOGIN,
    account_currency: str = "USD",
    account_type: str = "DEMO",
    terminal_id: str = "TERM-IFC-01",
    captured_at_utc: datetime | None = None,
    profile_version: str = "p1.5-readonly-live",
    source_status: DataSourceStatus = DataSourceStatus.LIVE_MT5_READ_ONLY,
    symbols: tuple[SymbolSpecDTO, ...] | None = None,
) -> BrokerCapabilityProfile:
    return BrokerCapabilityProfile(
        broker_id=broker_id,
        broker_company=broker_company,
        broker_server=broker_server,
        account_id=account_id,
        account_currency=account_currency,
        account_type=account_type,
        terminal_id=terminal_id,
        captured_at_utc=captured_at_utc if captured_at_utc is not None else _BASE_UTC,
        profile_version=profile_version,
        source_status=source_status,
        symbols=symbols if symbols is not None else (_make_symbol("EURUSD"),),
    )


def _recompute_digest(profile_dict: dict[str, Any]) -> str:
    body = {k: v for k, v in profile_dict.items() if k != "content_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _assert_safety_flags(body: dict[str, Any]) -> None:
    assert body["trading_authorized"] is False
    assert body["execution_enabled"] is False
    assert body["phase_4_execution"] == "NOT_AUTHORIZED"
    assert body["demo_order_permission"] is False
    assert body["live_order_permission"] is False


class _FakePort:
    def __init__(
        self,
        *,
        state: ReadinessState = ReadinessState.READ_ONLY_CONNECTED,
        source_status: DataSourceStatus = DataSourceStatus.LIVE_MT5_READ_ONLY,
        profile_to_capture: BrokerCapabilityProfile | None = None,
        capture_exc: Exception | None = None,
    ) -> None:
        self._state = state
        self._source_status = source_status
        self._profile_to_capture = profile_to_capture
        self._capture_exc = capture_exc
        self.capture_calls = 0

    def get_readiness_state(self) -> ReadinessState:
        return self._state

    def get_source_status(self) -> DataSourceStatus:
        return self._source_status

    def capture_broker_profile(self, profile_version: str) -> BrokerCapabilityProfile:
        self.capture_calls += 1
        if self._capture_exc is not None:
            raise self._capture_exc
        if self._profile_to_capture is not None:
            return self._profile_to_capture
        return _make_profile(
            captured_at_utc=datetime.now(tz=UTC),
            profile_version=profile_version,
            source_status=self._source_status,
        )


class _InMemoryVerifiableStore:
    def __init__(
        self,
        *,
        initial_record: StoredBrokerProfileRecord | None = None,
        load_exc: Exception | None = None,
        save_exc: Exception | None = None,
        binding_bytes: bytes | None = None,
    ) -> None:
        self.records: list[StoredBrokerProfileRecord] = (
            [initial_record] if initial_record is not None else []
        )
        self.load_exc = load_exc
        self.save_exc = save_exc
        self._binding_bytes = binding_bytes

    def load_latest_record(self) -> StoredBrokerProfileRecord | None:
        if self.load_exc is not None:
            raise self.load_exc
        if not self.records:
            return None
        return self.records[-1]

    def load_latest(self) -> BrokerCapabilityProfile | None:
        rec = self.load_latest_record()
        return None if rec is None else rec.profile

    def save_snapshot_record(
        self, profile: BrokerCapabilityProfile
    ) -> StoredBrokerProfileRecord:
        if self.save_exc is not None:
            raise self.save_exc
        masked = f"***{profile.account_id[-3:]}" if len(profile.account_id) > 3 else "***"
        digest, scheme = compute_account_binding_digest(
            profile.account_id,
            broker_id=profile.broker_id,
            broker_server=profile.broker_server,
            binding_key=self._binding_bytes,
        )
        redacted_profile = BrokerCapabilityProfile(
            broker_id=profile.broker_id,
            broker_company=profile.broker_company,
            broker_server=profile.broker_server,
            account_id=masked,
            account_currency=profile.account_currency,
            account_type=profile.account_type,
            terminal_id=profile.terminal_id,
            captured_at_utc=profile.captured_at_utc,
            profile_version=profile.profile_version,
            source_status=profile.source_status,
            symbols=profile.symbols,
        )
        rec = StoredBrokerProfileRecord(
            snapshot_id=str(uuid4()),
            profile=redacted_profile,
            account_id_masked=masked,
            account_binding_digest=digest,
            account_binding_scheme=scheme,
            raw_content_sha256=profile.content_sha256(),
            redacted_content_sha256=_recompute_digest(redacted_profile.to_dict()),
            persisted_at_utc=datetime.now(tz=UTC),
        )
        self.records.append(rec)
        return rec

    def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
        self.save_snapshot_record(profile)

    def verify_account_binding(
        self,
        record: StoredBrokerProfileRecord,
        expected_account_id: str,
    ) -> bool:
        if record.account_binding_scheme == "HMAC_SHA256":
            if self._binding_bytes is None:
                return False
            exp, _ = compute_account_binding_digest(
                expected_account_id,
                broker_id=record.profile.broker_id,
                broker_server=record.profile.broker_server,
                binding_key=self._binding_bytes,
            )
            return exp == record.account_binding_digest
        exp, _ = compute_account_binding_digest(
            expected_account_id,
            broker_id=record.profile.broker_id,
            broker_server=record.profile.broker_server,
            binding_key=None,
        )
        return exp == record.account_binding_digest


class TestAccountBindingDigest(unittest.TestCase):
    def test_hmac_vs_domain_scoped_and_validation(self) -> None:
        d_unkeyed, scheme_u = compute_account_binding_digest(
            _RAW_LOGIN,
            broker_id="ifc_markets",
            broker_server="IFCMarkets-Demo",
            binding_key=None,
        )
        self.assertEqual(scheme_u, "SHA256_DOMAIN_SCOPED")
        self.assertEqual(len(d_unkeyed), 64)

        d_hmac_a, scheme_a = compute_account_binding_digest(
            _RAW_LOGIN,
            broker_id="ifc_markets",
            broker_server="IFCMarkets-Demo",
            binding_key=_BINDING_BYTES_A,
        )
        d_hmac_b, scheme_b = compute_account_binding_digest(
            _RAW_LOGIN,
            broker_id="ifc_markets",
            broker_server="IFCMarkets-Demo",
            binding_key=_BINDING_BYTES_B,
        )
        self.assertEqual(scheme_a, "HMAC_SHA256")
        self.assertEqual(scheme_b, "HMAC_SHA256")
        self.assertNotEqual(d_unkeyed, d_hmac_a)
        self.assertNotEqual(d_hmac_a, d_hmac_b)

        # Deterministic & domain-separated across broker/server/account
        d_other_server, _ = compute_account_binding_digest(
            _RAW_LOGIN,
            broker_id="ifc_markets",
            broker_server="Other-Server",
            binding_key=_BINDING_BYTES_A,
        )
        self.assertNotEqual(d_hmac_a, d_other_server)

        with self.assertRaises(MT5ReadOnlyError) as ctx:
            compute_account_binding_digest(
                _RAW_LOGIN,
                broker_id="ifc_markets",
                broker_server="IFCMarkets-Demo",
                binding_key=b"too-short",
            )
        self.assertEqual(ctx.exception.code, "INVALID_BINDING_KEY")


class TestServiceBrokerProfileLifecycle(unittest.TestCase):
    def test_storage_failure_keeps_mt5_connected_and_profile_get_fails_closed(
        self,
    ) -> None:
        port = _FakePort()
        broken_store = _InMemoryVerifiableStore(load_exc=RuntimeError("db down"))
        svc = ReadOnlyMT5ApplicationService(
            port=port,  # type: ignore[arg-type]
            profile_store=broken_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
        )
        s_code, s_body = svc.get_status()
        self.assertEqual(s_code, 200)
        self.assertTrue(s_body["ok"])
        self.assertEqual(s_body["readiness_state"], "READ_ONLY_CONNECTED")
        self.assertTrue(s_body["broker_profile_configured"])
        self.assertEqual(s_body["profile_storage_mode"], "UNAVAILABLE")
        self.assertEqual(s_body["profile_state"], "STORAGE_UNAVAILABLE")
        _assert_safety_flags(s_body)

        p_code, p_body = svc.get_broker_profile()
        self.assertEqual(p_code, 503)
        self.assertEqual(p_body["readiness_state"], "STORAGE_UNAVAILABLE")
        self.assertEqual(p_body["profile_storage_mode"], "UNAVAILABLE")
        self.assertEqual(p_body["profile_state"], "STORAGE_UNAVAILABLE")
        self.assertEqual(port.capture_calls, 0)
        _assert_safety_flags(p_body)

    def test_get_profile_reads_strictly_from_store_never_triggers_capture(self) -> None:
        port = _FakePort()
        store = _InMemoryVerifiableStore(binding_bytes=_BINDING_BYTES_A)
        svc = ReadOnlyMT5ApplicationService(
            port=port,  # type: ignore[arg-type]
            profile_store=store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
            profile_max_age_seconds=3600,
            capture_cooldown_seconds=300,
        )

        # Empty store -> MISSING, zero capture calls
        c_miss, b_miss = svc.get_broker_profile()
        self.assertEqual(c_miss, 503)
        self.assertEqual(b_miss["error"]["code"], "PROFILE_MISSING")
        self.assertEqual(b_miss["profile_state"], "MISSING")
        self.assertEqual(port.capture_calls, 0)
        _, st_miss = svc.get_status()
        self.assertEqual(st_miss["readiness_state"], "READ_ONLY_CONNECTED")
        self.assertEqual(st_miss["profile_state"], "MISSING")

        # Bounded capture persists once
        cap_code, cap_body = svc.capture_and_persist_profile(force=False)
        self.assertEqual(cap_code, 200)
        self.assertTrue(cap_body["persisted"])
        self.assertEqual(port.capture_calls, 1)
        self.assertNotIn(_RAW_LOGIN, json.dumps(cap_body))
        self.assertEqual(cap_body["profile"]["account_id"], _MASKED_LOGIN)

        # Subsequent GET serves persisted profile without calling capture again
        g_code, g_body = svc.get_broker_profile()
        self.assertEqual(g_code, 200)
        self.assertEqual(g_body["profile_storage_mode"], "CONFIGURED")
        self.assertEqual(g_body["profile_state"], "AVAILABLE")
        self.assertEqual(g_body["profile"]["account_id"], _MASKED_LOGIN)
        self.assertEqual(
            g_body["profile"]["content_sha256"],
            _recompute_digest(g_body["profile"]),
        )
        self.assertNotIn(_RAW_LOGIN, json.dumps(g_body))
        self.assertEqual(port.capture_calls, 1)
        _assert_safety_flags(g_body)

        # Non-forced capture skips MT5 discovery when fresh snapshot exists
        cap2_code, cap2_body = svc.capture_and_persist_profile(force=False)
        self.assertEqual(cap2_code, 200)
        self.assertFalse(cap2_body["persisted"])
        self.assertEqual(port.capture_calls, 1)

        # Status reflects durable snapshot metadata (redacted digest only)
        _, st_ok = svc.get_status()
        self.assertEqual(st_ok["profile_state"], "AVAILABLE")
        self.assertEqual(st_ok["last_profile_digest"], g_body["profile"]["content_sha256"])
        self.assertEqual(st_ok["last_profile_source_status"], "LIVE_MT5_READ_ONLY")
        self.assertEqual(st_ok["last_profile_symbol_count"], 1)
        self.assertNotIn(_RAW_LOGIN, json.dumps(st_ok))

    def test_stale_incomplete_and_binding_mismatch_states(self) -> None:
        now = datetime.now(tz=UTC)
        # 1. Stale
        stale_store = _InMemoryVerifiableStore(binding_bytes=_BINDING_BYTES_A)
        stale_store.save_snapshot(_make_profile(captured_at_utc=now - timedelta(hours=3)))
        svc_stale = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=stale_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
            profile_max_age_seconds=3600,
        )
        self.assertEqual(svc_stale.get_status()[1]["profile_state"], "STALE")
        code_st, body_st = svc_stale.get_broker_profile()
        self.assertEqual(code_st, 503)
        self.assertEqual(body_st["profile_state"], "STALE")

        # 2. Incomplete
        inc_store = _InMemoryVerifiableStore()
        inc_store.save_snapshot(
            _make_profile(
                captured_at_utc=now,
                symbols=(_make_symbol("EURUSD", contract_size=None),),
            )
        )
        svc_inc = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=inc_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
        )
        self.assertEqual(svc_inc.get_status()[1]["profile_state"], "INCOMPLETE")
        code_inc, body_inc = svc_inc.get_broker_profile()
        self.assertEqual(code_inc, 503)
        self.assertEqual(body_inc["profile_state"], "INCOMPLETE")

        # 3. Binding mismatch via wrong account login (verified against HMAC digest)
        svc_wrong_acct = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=stale_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id="999999999",
            expected_terminal_id="TERM-IFC-01",
        )
        self.assertEqual(svc_wrong_acct.get_status()[1]["profile_state"], "BINDING_MISMATCH")
        code_mm, body_mm = svc_wrong_acct.get_broker_profile()
        self.assertEqual(code_mm, 503)
        self.assertEqual(body_mm["profile_state"], "BINDING_MISMATCH")
        self.assertIn("account_id", body_mm["mismatched_fields"])

        # 4. HMAC record without secret key fails closed
        no_key_store = _InMemoryVerifiableStore(
            initial_record=stale_store.records[0], binding_bytes=None
        )
        svc_nokey = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=no_key_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        self.assertEqual(svc_nokey.get_status()[1]["profile_state"], "BINDING_MISMATCH")

    def test_validate_loaded_binding_with_and_without_optional_verifier(self) -> None:
        now = datetime.now(tz=UTC)

        # 1. Store WITH verify_account_binding: matching succeeds, mismatch fails closed
        verifiable_store = _InMemoryVerifiableStore(binding_bytes=_BINDING_BYTES_A)
        verifiable_store.save_snapshot(_make_profile(captured_at_utc=now))
        svc_ver_ok = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=verifiable_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        code_ok, body_ok = svc_ver_ok.get_broker_profile()
        self.assertEqual(code_ok, 200)
        self.assertEqual(body_ok["profile_state"], "AVAILABLE")
        self.assertEqual(body_ok["profile"]["account_id"], _MASKED_LOGIN)

        svc_ver_fail = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=verifiable_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id="123456789",
            expected_terminal_id="TERM-IFC-01",
        )
        code_fail, body_fail = svc_ver_fail.get_broker_profile()
        self.assertEqual(code_fail, 503)
        self.assertEqual(body_fail["profile_state"], "BINDING_MISMATCH")
        self.assertIn("account_id", body_fail["mismatched_fields"])

        # 2. Basic store WITHOUT verify_account_binding falls back to direct binding check
        class _BasicStore:
            def __init__(self, profile: BrokerCapabilityProfile) -> None:
                self._profile = profile

            def load_latest(self) -> BrokerCapabilityProfile | None:
                return self._profile

            def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
                self._profile = profile

        basic_match = _BasicStore(_make_profile(captured_at_utc=now))
        svc_basic_ok = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=basic_match,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        code_bok, body_bok = svc_basic_ok.get_broker_profile()
        self.assertEqual(code_bok, 200)
        self.assertEqual(body_bok["profile_state"], "AVAILABLE")
        self.assertEqual(body_bok["profile"]["account_id"], _MASKED_LOGIN)

        svc_basic_mismatch = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=basic_match,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id="123456789",
            expected_terminal_id="TERM-IFC-01",
        )
        code_bmm, body_bmm = svc_basic_mismatch.get_broker_profile()
        self.assertEqual(code_bmm, 503)
        self.assertEqual(body_bmm["profile_state"], "BINDING_MISMATCH")
        self.assertIn("account_id", body_bmm["mismatched_fields"])

        # 3. Store with non-callable verify_account_binding=None fails closed on masked profile
        class _NullVerifierStore:
            verify_account_binding = None

            def __init__(self, rec: StoredBrokerProfileRecord) -> None:
                self._rec = rec

            def load_latest_record(self) -> StoredBrokerProfileRecord | None:
                return self._rec

            def load_latest(self) -> BrokerCapabilityProfile | None:
                return self._rec.profile

            def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
                _ = profile

        svc_null_ver = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=_NullVerifierStore(verifiable_store.records[0]),
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        code_nv, body_nv = svc_null_ver.get_broker_profile()
        self.assertEqual(code_nv, 503)
        self.assertEqual(body_nv["profile_state"], "BINDING_MISMATCH")
        self.assertIn("account_id", body_nv["mismatched_fields"])

    def test_capture_rejects_simulated_incomplete_mismatch_and_enforces_cooldown(
        self,
    ) -> None:
        # 1. SIMULATED rejected when allow_simulated_persistence=False
        sim_port = _FakePort(source_status=DataSourceStatus.SIMULATED)
        store = _InMemoryVerifiableStore()
        svc_sim = ReadOnlyMT5ApplicationService(
            port=sim_port,  # type: ignore[arg-type]
            profile_store=store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
            capture_cooldown_seconds=600,
        )
        c1, b1 = svc_sim.capture_and_persist_profile(force=False)
        self.assertEqual(c1, 503)
        self.assertEqual(b1["error"]["code"], "NON_LIVE_PROFILE_NOT_PERSISTED")
        self.assertEqual(len(store.records), 0)

        # Second call inside cooldown window skips discovery
        c2, b2 = svc_sim.capture_and_persist_profile(force=False)
        self.assertEqual(c2, 503)
        self.assertEqual(b2["error"]["code"], "CAPTURE_COOLDOWN_ACTIVE")
        self.assertEqual(sim_port.capture_calls, 1)

        # 2. Incomplete profile rejected
        inc_port = _FakePort(
            profile_to_capture=_make_profile(
                captured_at_utc=datetime.now(tz=UTC),
                symbols=(_make_symbol("EURUSD", trade_tick_value=None),),
            )
        )
        svc_inc = ReadOnlyMT5ApplicationService(
            port=inc_port,  # type: ignore[arg-type]
            profile_store=store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
        )
        ci, bi = svc_inc.capture_and_persist_profile(force=True)
        self.assertEqual(ci, 503)
        self.assertEqual(bi["error"]["code"], "BROKER_PROFILE_INCOMPLETE")
        self.assertEqual(len(store.records), 0)

        # 3. Binding mismatch rejected
        mm_port = _FakePort(
            profile_to_capture=_make_profile(
                broker_server="WRONG-SERVER",
                captured_at_utc=datetime.now(tz=UTC),
            )
        )
        svc_mm = ReadOnlyMT5ApplicationService(
            port=mm_port,  # type: ignore[arg-type]
            profile_store=store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
        )
        cm, bm = svc_mm.capture_and_persist_profile(force=True)
        self.assertEqual(cm, 503)
        self.assertEqual(bm["error"]["code"], "PROFILE_BINDING_MISMATCH")
        self.assertEqual(len(store.records), 0)

    def test_status_payload_includes_broker_profile_lifecycle_fields(self) -> None:
        store = _InMemoryVerifiableStore(binding_bytes=_BINDING_BYTES_A)
        store.save_snapshot(_make_profile(captured_at_utc=datetime.now(tz=UTC)))
        svc = ReadOnlyMT5ApplicationService(
            port=_FakePort(),  # type: ignore[arg-type]
            profile_store=store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        payload = build_system_status_payload(
            env="development",
            execution_mode="READ_ONLY",
            mt5_service=svc,
            qualification_service=ReadOnlyQualificationService(report_path=None),
            mt5_runtime=None,
            db_ok=True,
            db_detail="ok",
            policy_ready=True,
            policy_state="READY",
            timestamp_utc="2027-01-01T12:00:00Z",
            correlation_id="corr-prof-1",
        )
        bp = payload["broker_profile"]
        self.assertTrue(bp["configured"])
        self.assertEqual(bp["storage_mode"], "CONFIGURED")
        self.assertEqual(bp["state"], "AVAILABLE")
        self.assertIsNotNone(bp["last_captured_at_utc"])
        self.assertEqual(len(bp["last_digest"]), 64)
        self.assertEqual(bp["last_source_status"], "LIVE_MT5_READ_ONLY")
        self.assertEqual(bp["last_symbol_count"], 1)
        self.assertNotIn(_RAW_LOGIN, json.dumps(payload))
        _assert_safety_flags(payload)

    def test_runtime_startup_attempts_bounded_capture_without_crashing(self) -> None:
        port = _FakePort()
        failing_store = _InMemoryVerifiableStore(load_exc=RuntimeError("db unreachable"))
        svc = ReadOnlyMT5ApplicationService(
            port=port,  # type: ignore[arg-type]
            profile_store=failing_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
        )
        rt = ReadOnlyMT5Runtime(
            service=svc,
            adapter=port,  # type: ignore[arg-type]
            enabled=True,
            startup_state=ReadinessState.NOT_CONFIGURED,
        )
        # Startup stays READ_ONLY_CONNECTED even when profile DB is down
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        self.assertEqual(port.capture_calls, 0)
        # Second startup call is idempotent
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)

        ok_store = _InMemoryVerifiableStore(binding_bytes=_BINDING_BYTES_A)
        ok_port = _FakePort()
        ok_svc = ReadOnlyMT5ApplicationService(
            port=ok_port,  # type: ignore[arg-type]
            profile_store=ok_store,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_account_id=_RAW_LOGIN,
            expected_terminal_id="TERM-IFC-01",
        )
        ok_rt = ReadOnlyMT5Runtime(
            service=ok_svc,
            adapter=ok_port,  # type: ignore[arg-type]
            enabled=True,
            startup_state=ReadinessState.NOT_CONFIGURED,
        )
        self.assertEqual(ok_rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        self.assertEqual(ok_port.capture_calls, 1)
        self.assertEqual(len(ok_store.records), 1)
        self.assertEqual(ok_svc.get_broker_profile()[0], 200)
        # GET still never triggers additional discovery
        self.assertEqual(ok_port.capture_calls, 1)


@unittest.skipUnless(
    _HAS_SQLALCHEMY or os.environ.get("AFTS_REQUIRE_SQLALCHEMY_TESTS") == "1",
    "sqlalchemy not installed in stdlib-only container",
)
class TestSQLAlchemyBrokerProfileStore(unittest.TestCase):
    def setUp(self) -> None:
        from database.base import Base
        from database.session import build_session_factory
        from infrastructure.persistence.broker_profile_store import (
            SQLAlchemyBrokerProfileStore,
        )
        from sqlalchemy import create_engine, event
        from sqlalchemy.pool import StaticPool

        self._sa_event = event
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_conn: Any, _rec: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.session_factory = build_session_factory(self.engine)
        self.store = SQLAlchemyBrokerProfileStore(
            session_factory=self.session_factory,
            expected_broker_id="ifc_markets",
            expected_broker_server="IFCMarkets-Demo",
            expected_terminal_id="TERM-IFC-01",
            binding_secret=_BINDING_BYTES_A,
            allow_simulated=False,
            record_audit_event=True,
        )

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_round_trip_preserves_exact_decimals_and_redacts_raw_login(self) -> None:
        from database.models import AuditEventRecord, BrokerCapabilityProfileRecord
        from sqlalchemy import select

        profile = _make_profile(
            symbols=(
                _make_symbol(
                    "EURUSD",
                    contract_size=Decimal("100000.0000"),
                    trade_tick_value=Decimal("1.00000"),
                    swap_long=Decimal("-2.500"),
                ),
                _make_symbol(
                    "XAUUSD",
                    contract_size=Decimal("100.00"),
                    trade_tick_value=Decimal("0.10"),
                    swap_long=Decimal("-15.25"),
                    allowed_order_types=("MARKET", "LIMIT"),
                ),
            )
        )
        saved = self.store.save_snapshot_record(profile)
        self.assertEqual(saved.account_id_masked, _MASKED_LOGIN)
        self.assertEqual(saved.account_binding_scheme, "HMAC_SHA256")
        self.assertEqual(len(saved.account_binding_digest), 64)
        self.assertEqual(len(saved.raw_content_sha256), 64)
        self.assertEqual(len(saved.redacted_content_sha256), 64)
        self.assertNotEqual(saved.raw_content_sha256, saved.redacted_content_sha256)

        loaded = self.store.load_latest_record()
        assert loaded is not None
        self.assertEqual(loaded.snapshot_id, saved.snapshot_id)
        self.assertEqual(loaded.profile.account_id, _MASKED_LOGIN)
        self.assertEqual(loaded.profile.captured_at_utc, _BASE_UTC)
        self.assertEqual(loaded.profile.captured_at_utc.utcoffset(), timedelta(0))
        self.assertEqual(len(loaded.profile.symbols), 2)

        eurusd = next(s for s in loaded.profile.symbols if s.symbol == "EURUSD")
        self.assertEqual(format(eurusd.contract_size or Decimal(0), "f"), "100000.0000")
        self.assertEqual(format(eurusd.trade_tick_value or Decimal(0), "f"), "1.00000")
        self.assertEqual(format(eurusd.swap_long or Decimal(0), "f"), "-2.500")
        self.assertEqual(
            loaded.redacted_content_sha256,
            _recompute_digest(loaded.profile.to_dict()),
        )

        # Verify raw login is nowhere in DB header or audit event payloads
        with self.session_factory() as session:
            db_rows = session.execute(select(BrokerCapabilityProfileRecord)).scalars().all()
            self.assertEqual(len(db_rows), 1)
            self.assertEqual(db_rows[0].account_id_masked, _MASKED_LOGIN)
            self.assertNotIn(_RAW_LOGIN, repr(db_rows[0].__dict__))

            audits = session.execute(select(AuditEventRecord)).scalars().all()
            self.assertEqual(len(audits), 1)
            self.assertEqual(audits[0].event_type, "broker_profile.snapshot_saved")
            audit_json = json.dumps(audits[0].payload_json)
            self.assertNotIn(_RAW_LOGIN, audit_json)
            self.assertNotIn(saved.account_binding_digest, audit_json)
            self.assertNotIn(saved.raw_content_sha256, audit_json)

        # Constant-time binding verification
        self.assertTrue(self.store.verify_account_binding(loaded, _RAW_LOGIN))
        self.assertFalse(self.store.verify_account_binding(loaded, "111111111"))
        self.assertFalse(self.store.verify_account_binding(loaded, _MASKED_LOGIN))

    def test_append_only_history_idempotency_and_concurrency(self) -> None:
        p1 = _make_profile(captured_at_utc=_BASE_UTC)
        p2 = _make_profile(
            captured_at_utc=_BASE_UTC + timedelta(minutes=10),
            symbols=(_make_symbol("EURUSD", swap_long=Decimal("-3.10")),),
        )
        r1 = self.store.save_snapshot_record(p1)
        r1_dup = self.store.save_snapshot_record(p1)
        self.assertEqual(r1.snapshot_id, r1_dup.snapshot_id)

        r2 = self.store.save_snapshot_record(p2)
        self.assertNotEqual(r1.snapshot_id, r2.snapshot_id)

        latest = self.store.load_latest_record()
        assert latest is not None
        self.assertEqual(latest.snapshot_id, r2.snapshot_id)

        history = self.store.load_history(limit=10)
        self.assertEqual([h.snapshot_id for h in history], [r2.snapshot_id, r1.snapshot_id])

        # Concurrent identical saves succeed idempotently with a single row
        from database.models import AuditEventRecord, BrokerCapabilityProfileRecord
        from sqlalchemy import select

        p3 = _make_profile(captured_at_utc=_BASE_UTC + timedelta(minutes=20))
        barrier = threading.Barrier(2)
        results: list[str] = []
        errors: list[Exception] = []

        def _worker() -> None:
            try:
                barrier.wait(timeout=5)
                rec = self.store.save_snapshot_record(p3)
                results.append(rec.snapshot_id)
            except Exception as exc:
                errors.append(exc)

        t1 = threading.Thread(target=_worker)
        t2 = threading.Thread(target=_worker)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], results[1])

        history_after = self.store.load_history(limit=10)
        self.assertEqual(
            [h.snapshot_id for h in history_after],
            [results[0], r2.snapshot_id, r1.snapshot_id],
        )
        with self.session_factory() as session:
            db_rows = session.execute(select(BrokerCapabilityProfileRecord)).scalars().all()
            self.assertEqual(len(db_rows), 3)
            audit_rows = session.execute(select(AuditEventRecord)).scalars().all()
            self.assertEqual(len(audit_rows), 3)

        # Simulated cross-instance race: winner commits before SAVEPOINT flush hits IntegrityError
        from unittest import mock

        from sqlalchemy.exc import IntegrityError

        p4 = _make_profile(captured_at_utc=_BASE_UTC + timedelta(minutes=30))
        winner = self.store.save_snapshot_record(p4)
        real_find = self.store._find_existing_snapshot
        calls = {"n": 0}

        def _hide_first_lookup(session: Any, **kwargs: Any) -> Any:
            calls["n"] += 1
            if calls["n"] == 1:
                # Force attempt to take the INSERT path and hit the DB UNIQUE constraint.
                return None
            return real_find(session, **kwargs)

        with mock.patch.object(
            self.store, "_find_existing_snapshot", side_effect=_hide_first_lookup
        ):
            recovered = self.store.save_snapshot_record(p4)
        self.assertEqual(recovered.snapshot_id, winner.snapshot_id)
        with self.session_factory() as session:
            self.assertEqual(
                len(session.execute(select(BrokerCapabilityProfileRecord)).scalars().all()),
                4,
            )
            self.assertEqual(
                len(session.execute(select(AuditEventRecord)).scalars().all()),
                4,
            )

        # Real non-unique IntegrityError with no existing winner still fails closed
        p5 = _make_profile(captured_at_utc=_BASE_UTC + timedelta(minutes=40))
        with (
            mock.patch(
                "sqlalchemy.orm.Session.flush",
                side_effect=IntegrityError("INSERT", {}, Exception("check violation")),
            ),
            self.assertRaises(IntegrityError),
        ):
            self.store.save_snapshot_record(p5)
        self.assertEqual(len(self.store.load_history(limit=10)), 4)

    def test_latest_record_does_not_fallback_past_mismatched_snapshot(self) -> None:
        from infrastructure.persistence.broker_profile_store import (
            SQLAlchemyBrokerProfileStore,
        )

        # Older snapshot matches IFC Markets
        self.store.save_snapshot_record(_make_profile(captured_at_utc=_BASE_UTC))

        # Newer snapshot belongs to another terminal stored directly
        other_store = SQLAlchemyBrokerProfileStore(
            session_factory=self.session_factory,
            binding_secret=_BINDING_BYTES_A,
        )
        other_store.save_snapshot_record(
            _make_profile(
                terminal_id="TERM-OTHER-99",
                captured_at_utc=_BASE_UTC + timedelta(minutes=5),
            )
        )
        latest = self.store.load_latest_record()
        assert latest is not None
        self.assertEqual(latest.profile.terminal_id, "TERM-OTHER-99")

    def test_rejects_invalid_profiles_and_simulated_under_real_broker(self) -> None:
        from infrastructure.persistence.broker_profile_store import (
            BrokerProfilePersistenceError,
            SQLAlchemyBrokerProfileStore,
        )

        bad_cases = [
            ("incomplete", _make_profile(symbols=(_make_symbol(contract_size=None),))),
            (
                "duplicate_sym",
                _make_profile(symbols=(_make_symbol("EURUSD"), _make_symbol("EURUSD"))),
            ),
            ("masked_account", _make_profile(account_id="***219")),
            ("unknown_account", _make_profile(account_id="UNKNOWN")),
            ("naive_ts", _make_profile(captured_at_utc=datetime(2027, 1, 1, 12, 0, 0))),
            (
                "non_utc_ts",
                _make_profile(
                    captured_at_utc=datetime(
                        2027, 1, 1, 12, 0, 0, tzinfo=timezone(timedelta(hours=2))
                    )
                ),
            ),
            ("simulated_default", _make_profile(source_status=DataSourceStatus.SIMULATED)),
            ("unknown_source", _make_profile(source_status=DataSourceStatus.UNKNOWN)),
            ("binding_mismatch", _make_profile(broker_server="OTHER-SERVER")),
            (
                "nan_decimal",
                _make_profile(symbols=(_make_symbol(swap_long=Decimal("NaN")),)),
            ),
            (
                "float_decimal",
                _make_profile(symbols=(_make_symbol(swap_long=1.5),)),  # type: ignore[arg-type]
            ),
        ]
        for label, bad_profile in bad_cases:
            with (
                self.subTest(case=label),
                self.assertRaises(BrokerProfilePersistenceError),
            ):
                self.store.save_snapshot_record(bad_profile)

        # Even with allow_simulated=True, real IFC Markets identity rejects SIMULATED
        sim_store = SQLAlchemyBrokerProfileStore(
            session_factory=self.session_factory,
            allow_simulated=True,
        )
        with self.assertRaises(BrokerProfilePersistenceError) as ctx:
            sim_store.save_snapshot_record(
                _make_profile(source_status=DataSourceStatus.SIMULATED)
            )
        self.assertEqual(ctx.exception.code, "SIMULATED_REAL_BROKER_FORBIDDEN")

    def test_integrity_mismatch_detected_on_tampered_row(self) -> None:
        from database.models import BrokerCapabilityProfileRecord
        from infrastructure.persistence.broker_profile_store import (
            BrokerProfilePersistenceError,
        )
        from sqlalchemy import update

        self.store.save_snapshot_record(_make_profile())
        with self.session_factory() as session:
            session.execute(
                update(BrokerCapabilityProfileRecord).values(
                    redacted_content_sha256="0" * 64
                )
            )
            session.commit()
        with self.assertRaises(BrokerProfilePersistenceError) as ctx:
            self.store.load_latest_record()
        self.assertEqual(ctx.exception.code, "PROFILE_INTEGRITY_MISMATCH")

    def test_runtime_wires_sqlalchemy_store_when_db_engine_passed(self) -> None:
        from dataclasses import dataclass

        from infrastructure.persistence.broker_profile_store import (
            SQLAlchemyBrokerProfileStore,
        )

        @dataclass
        class _Cfg:
            afts_trading_enabled: bool = False
            afts_allow_live_mode: bool = False
            afts_risk_authority_workers: int = 1
            afts_execution_mode: str = "READ_ONLY"
            afts_broker_id: str | None = "ifc_markets"
            afts_broker_server: str | None = "IFCMarkets-Demo"
            afts_mt5_terminal_path: str | None = r"C:\MT5\terminal64.exe"
            afts_account_login: str | None = None
            afts_terminal_id: str | None = "TERM-IFC-01"
            afts_quote_max_age_seconds: int = 15
            afts_profile_max_age_seconds: int = 3600
            afts_profile_capture_cooldown_seconds: int = 300
            afts_profile_binding_key: Any = None

        rt = build_read_only_mt5_runtime(_Cfg(), db_engine=self.engine)  # type: ignore[arg-type]
        self.assertTrue(rt.service.has_profile_store)
        self.assertIsInstance(rt.service._profile_store, SQLAlchemyBrokerProfileStore)
        rt.shutdown()


if __name__ == "__main__":
    unittest.main()
