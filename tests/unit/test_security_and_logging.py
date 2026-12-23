"""Unit tests for Phase 1 structured logging, redaction, audit events, and auth binding."""

from __future__ import annotations

import json
import logging
import unittest
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from core.domain.models import (
    ExecutionAuthorization,
    Money,
    RiskAuthorization,
    RiskRejectionCode,
    utc_now,
)
from core.logging.structured import JsonLogFormatter, redact_value, set_correlation_id
from core.security.auth_guards import build_audit_event, validate_execution_authorization_binding


class TestLoggingAndAuditFoundation(unittest.TestCase):
    def test_redact_nested_secrets(self) -> None:
        raw = {
            "user": "alice",
            "password": "super-secret-value",
            "nested": {"api_key": "sk-123", "note": "token=xyz987 visible"},
        }
        clean = redact_value(raw)
        self.assertEqual(clean["user"], "alice")
        self.assertEqual(clean["password"], "[REDACTED]")
        self.assertEqual(clean["nested"]["api_key"], "[REDACTED]")
        self.assertIn("token=[REDACTED]", clean["nested"]["note"])

    def test_json_formatter_includes_correlation_id(self) -> None:
        cid = set_correlation_id("corr-test-123")
        self.assertEqual(cid, "corr-test-123")
        formatter = JsonLogFormatter()
        record = logging.LogRecord(
            name="afts.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello password=secret",
            args=(),
            exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        self.assertEqual(parsed["correlation_id"], "corr-test-123")
        self.assertIn("password=[REDACTED]", parsed["message"])
        self.assertNotIn("=secret", parsed["message"])

    def test_build_audit_event_redacts_payload(self) -> None:
        event = build_audit_event(
            "MANDATE_CHECK",
            "system",
            {"database_url": "postgres://u:p@h/db"},
        )
        self.assertEqual(event.payload["database_url"], "[REDACTED]")
        self.assertIsNotNone(event.occurred_at_utc.tzinfo)


class TestAuthorizationBindingAndSeparation(unittest.TestCase):
    def _make_pair(self) -> tuple[RiskAuthorization, ExecutionAuthorization]:
        now = utc_now()
        exp = now + timedelta(seconds=60)
        risk_id = uuid4()
        risk_auth = RiskAuthorization(
            risk_auth_id=risk_id,
            reservation_id=uuid4(),
            idempotency_key="idem-1",
            nonce="nonce-1",
            account_id="acct-demo-1",
            symbol="EURUSD",
            mandate_version="m-v1",
            broker_spec_version="b-v1",
            data_version="d-v1",
            entry_price=Decimal("1.10000"),
            stop_loss=Decimal("1.09800"),
            approved_volume=Decimal("0.01"),
            reserved_risk=Money(Decimal("2.65"), "USD"),
            issued_at_utc=now,
            expires_at_utc=exp,
        )
        exec_auth = ExecutionAuthorization(
            execution_auth_id=uuid4(),
            risk_auth_id=risk_id,
            client_order_id="ord-1",
            symbol="EURUSD",
            mandate_version="m-v1",
            broker_spec_version="b-v1",
            data_version="d-v1",
            entry_price=Decimal("1.10000"),
            stop_loss=Decimal("1.09800"),
            volume=Decimal("0.01"),
            issued_at_utc=now,
            expires_at_utc=exp,
        )
        return risk_auth, exec_auth

    def test_valid_pair_passes(self) -> None:
        risk_auth, exec_auth = self._make_pair()
        res = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertTrue(res.valid)

    def test_missing_risk_auth_rejected(self) -> None:
        _, exec_auth = self._make_pair()
        res = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=None,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertFalse(res.valid)
        self.assertEqual(res.code, RiskRejectionCode.ERR_MISSING_RISK_AUTH)

    def test_post_auth_invalidation_cases(self) -> None:
        risk_auth, exec_auth = self._make_pair()

        # Broker spec changed
        r1 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v2",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertEqual(r1.code, RiskRejectionCode.ERR_AUTH_STALE_BROKER_SPEC)

        # Mandate changed
        r2 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v2",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertEqual(r2.code, RiskRejectionCode.ERR_AUTH_STALE_MANDATE)

        # Data version changed
        r3 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v2",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertEqual(r3.code, RiskRejectionCode.ERR_AUTH_STALE_DATA)

        # Entry / SL / volume tamper
        r4 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09500"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
        )
        self.assertEqual(r4.code, RiskRejectionCode.ERR_AUTH_PARAM_MISMATCH)

        # Replay nonce
        r5 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces={"nonce-1"},
        )
        self.assertEqual(r5.code, RiskRejectionCode.ERR_AUTH_REPLAY)

        # Expired
        r6 = validate_execution_authorization_binding(
            exec_auth=exec_auth,
            risk_auth=risk_auth,
            current_broker_spec_version="b-v1",
            current_mandate_version="m-v1",
            current_data_version="d-v1",
            requested_entry_price=Decimal("1.10000"),
            requested_stop_loss=Decimal("1.09800"),
            requested_volume=Decimal("0.01"),
            seen_nonces=set(),
            now_utc=risk_auth.expires_at_utc + timedelta(seconds=1),
        )
        self.assertEqual(r6.code, RiskRejectionCode.ERR_AUTH_EXPIRED)


if __name__ == "__main__":
    unittest.main()
