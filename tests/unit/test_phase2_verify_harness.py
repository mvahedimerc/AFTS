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
        self.assertIn("validity=INVALID", step8["detail"])
        self.assertFalse(report["execution_enabled"])


if __name__ == "__main__":
    unittest.main()
