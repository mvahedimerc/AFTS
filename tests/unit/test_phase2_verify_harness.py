"""Unit tests for the 15-check Phase 2 MT5 verification harness (SIMULATED only)."""

from __future__ import annotations

import json
import unittest

from deploy.windows.verify_mt5_readonly import run_verification
from tests.unit.test_phase2_mt5_and_discovery import (
    _BASE_NOW,
    _FakeMT5ReadOnlyClient,
    _sample_symbol,
)


class TestVerifyMT5ReadOnlyHarness(unittest.TestCase):
    def test_simulated_harness_runs_all_15_checks_and_redacts_login(self) -> None:
        report = run_verification(
            broker_id="NOT_CONFIGURED",
            expected_server="SIMULATED-DEMO-SERVER",
            expected_login="123456",
            expected_terminal_id="TERM-SIM-01",
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(login=123456, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        self.assertEqual(report["run_mode"], "SIMULATED")
        self.assertFalse(report["mixed_sources_allowed"])
        self.assertFalse(report["secrets_included"])
        self.assertFalse(report["trading_authorized"])
        self.assertFalse(report["execution_enabled"])
        self.assertEqual(report["phase_4_execution"], "NOT_AUTHORIZED")
        self.assertEqual(len(report["checks"]), 15)
        self.assertEqual([c["step"] for c in report["checks"]], list(range(1, 16)))
        for check in report["checks"]:
            self.assertEqual(check["source"], "SIMULATED")
            self.assertEqual(check["status"], "PASS", f"Failed check: {check}")
        # Ensure full raw login string never leaks in exported JSON
        serialized = json.dumps(report)
        self.assertNotIn('"123456"', serialized)
        self.assertIn("***456", serialized)
        self.assertEqual(len(report["broker_profile_sha256"]), 64)

    def test_stale_quote_marks_source_stale_and_warns(self) -> None:
        report = run_verification(
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(tick_age_seconds=120),
            clock=lambda: _BASE_NOW,
        )
        step14 = next(c for c in report["checks"] if c["step"] == 14)
        self.assertEqual(step14["source"], "STALE")
        self.assertEqual(step14["status"], "WARN")
        self.assertEqual(report["overall_status"], "WARN")

    def test_binding_mismatch_fails_closed(self) -> None:
        report = run_verification(
            broker_id="Forexer",
            expected_server="OTHER-SERVER",
            expected_login="999999",
            expected_terminal_id="TERM-SIM-01",
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(login=123456, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertEqual(report["readiness_state"], "ERROR")
        self.assertFalse(report["trading_authorized"])
        step3 = next(c for c in report["checks"] if c["step"] == 3)
        step15 = next(c for c in report["checks"] if c["step"] == 15)
        self.assertEqual(step3["status"], "FAIL")
        self.assertEqual(step15["status"], "FAIL")

    def test_missing_account_and_incomplete_symbol_spec_report_fail_and_warn(self) -> None:
        no_acct = run_verification(
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(account_present=False, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        for step_id in (3, 4, 5):
            entry = next(c for c in no_acct["checks"] if c["step"] == step_id)
            self.assertEqual(entry["status"], "FAIL")
            self.assertEqual(entry["source"], "UNKNOWN")
        self.assertEqual(no_acct["overall_status"], "FAIL")

        inc_sym = _sample_symbol(
            "EURUSD", profit_currency=None, trade_tick_value=None, calc_mode=None
        )
        inc_report = run_verification(
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(symbols=[inc_sym], tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        step7 = next(c for c in inc_report["checks"] if c["step"] == 7)
        step12 = next(c for c in inc_report["checks"] if c["step"] == 12)
        self.assertEqual(step7["status"], "WARN")
        self.assertEqual(step12["status"], "WARN")
        self.assertEqual(inc_report["overall_status"], "WARN")

    def test_inverted_quote_reports_invalid_validity(self) -> None:
        report = run_verification(
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(tick_bid=1.09, tick_ask=1.08, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        step8 = next(c for c in report["checks"] if c["step"] == 8)
        self.assertEqual(step8["status"], "FAIL")
        self.assertEqual(step8["source"], "INVALID")
        self.assertIn("validity=INVALID", step8["detail"])
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["execution_enabled"])

    def test_symbol_spec_and_redacted_profile_summary_captured_without_raw_login(self) -> None:
        report = run_verification(
            broker_id="Forexer",
            expected_server="SIMULATED-DEMO-SERVER",
            expected_login="987654",
            expected_terminal_id="TERM-SIM-01",
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(login=987654, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        step7 = next(c for c in report["checks"] if c["step"] == 7)
        step12 = next(c for c in report["checks"] if c["step"] == 12)
        self.assertEqual(step7["data"]["field_count"], 27)
        self.assertEqual(step7["data"]["symbol_spec"]["symbol"], "EURUSD")
        summary = step12["data"]["profile_summary"]
        self.assertEqual(summary["account_id_redacted"], "***654")
        self.assertEqual(summary["symbol_count"], summary["complete_symbol_count"])
        serialized = json.dumps(report)
        self.assertNotIn('"987654"', serialized)

    def test_validate_qualification_report_enforces_schema_safety_and_honesty(self) -> None:
        from deploy.windows.validate_qualification_report import validate_qualification_bundle

        base_qual: dict[str, object] = {
            "schema_version": "1.0.0",
            "timestamp_utc": "2026-12-26T12:00:00Z",
            "intended_broker": "Forexer",
            "broker_id_supplied": "Forexer",
            "expected_server_supplied": "SIMULATED-DEMO-SERVER",
            "expected_login_supplied": "REDACTED_SUPPLIED",
            "terminal_id_supplied": "TERM-01",
            "symbol_checked": "EURUSD",
            "trading_authorized": False,
            "execution_enabled": False,
            "phase_4_execution": "NOT_AUTHORIZED",
            "demo_order_permission": False,
            "live_order_permission": False,
            "secrets_included": False,
            "results": {
                "preflight": "PASS",
                "mt5_readonly_15_checks": "PASS",
                "api_loopback_health": "PASS",
                "metaeditor_mql5_compile": "NOT_VERIFIED",
                "mql5_runtime_ifc07_parity": "NOT_VERIFIED",
            },
            "artifacts": {
                "preflight_report": "prereq.json",
                "mt5_verification_report": "mt5.json",
                "api_health_report": "health.json",
            },
            "gate_b_status": "BLOCKED",
        }
        sim_mt5 = run_verification(
            broker_id="Forexer",
            expected_server="SIMULATED-DEMO-SERVER",
            expected_login="123456",
            expected_terminal_id="TERM-01",
            symbol="EURUSD",
            mt5_client=_FakeMT5ReadOnlyClient(login=123456, tick_age_seconds=2),
            clock=lambda: _BASE_NOW,
        )
        res_blocked = validate_qualification_bundle(base_qual, sim_mt5, forbidden_login="123456")
        self.assertTrue(res_blocked["valid_schema"])
        self.assertEqual(res_blocked["verdict"], "BLOCKED")

        # Tampered safety flag fails immediately
        tampered = {**base_qual, "trading_authorized": True}
        res_bad = validate_qualification_bundle(tampered)
        self.assertFalse(res_bad["valid_schema"])
        self.assertEqual(res_bad["verdict"], "FAIL")

        # Mixed REAL + SIMULATED sources fail immediately
        mixed_mt5 = {
            **sim_mt5,
            "run_mode": "REAL_MT5_PROBE",
            "checks": [
                {**c, "source": "REAL"} if i == 0 else c
                for i, c in enumerate(sim_mt5["checks"])
            ],
        }
        res_mixed = validate_qualification_bundle(base_qual, mixed_mt5)
        self.assertEqual(res_mixed["verdict"], "FAIL")

        # Leaked raw login fails immediately
        res_leak = validate_qualification_bundle(
            {**base_qual, "expected_server_supplied": "leak-123456"},
            forbidden_login="123456",
        )
        self.assertEqual(res_leak["verdict"], "FAIL")

        # Complete real-mode bundle reaches READY_FOR_GATE_B_SIGN_OFF
        all_pass_qual = {
            **base_qual,
            "results": {
                "preflight": "PASS",
                "mt5_readonly_15_checks": "PASS",
                "api_loopback_health": "PASS",
                "metaeditor_mql5_compile": "PASS",
                "mql5_runtime_ifc07_parity": "PASS",
            },
            "gate_b_status": "READY_FOR_REVIEW",
        }
        real_mt5 = {
            **sim_mt5,
            "run_mode": "REAL_MT5_PROBE",
            "checks": [{**c, "source": "REAL"} for c in sim_mt5["checks"]],
        }
        res_ready = validate_qualification_bundle(all_pass_qual, real_mt5, forbidden_login="123456")
        self.assertTrue(res_ready["valid_schema"])
        self.assertEqual(res_ready["verdict"], "READY_FOR_GATE_B_SIGN_OFF")


if __name__ == "__main__":
    unittest.main()
