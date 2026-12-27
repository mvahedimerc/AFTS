"""Unit tests for Phase 2 read-only qualification & Gate B API service."""

from __future__ import annotations

import ast
import json
import pathlib
import tempfile
import unittest
from datetime import UTC, datetime
from decimal import Decimal

from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService
from apps.application.read_only_qualification_service import (
    MAX_REPORT_BYTES,
    ReadOnlyQualificationService,
    redact_login,
)
from core.broker.models import (
    AccountInfoDTO,
    DataSourceStatus,
    DataValidityStatus,
    FreshnessStatus,
    ReadinessState,
    ReadOnlyEnvelope,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


class _FakeAccountPort:
    def get_readiness_state(self) -> ReadinessState:
        return ReadinessState.READ_ONLY_CONNECTED

    def get_source_status(self) -> DataSourceStatus:
        return DataSourceStatus.SIMULATED

    def read_account_info(self) -> AccountInfoDTO:
        now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
        env = ReadOnlyEnvelope(
            source_id="unit-test",
            source_status=DataSourceStatus.SIMULATED,
            terminal_id="term-01",
            broker_server="IFCMarkets-Demo",
            account_id="987654321",
            retrieved_at_utc=now,
            source_timestamp_utc=now,
            freshness=FreshnessStatus.FRESH,
            validity=DataValidityStatus.VALID,
        )
        return AccountInfoDTO(
            envelope=env,
            login="987654321",
            server="IFCMarkets-Demo",
            company="IFC Markets",
            currency="USD",
            account_type="DEMO",
            balance=Decimal("2000.00"),
            balance_raw="2000.00",
            equity=Decimal("2000.00"),
            equity_raw="2000.00",
            margin=Decimal("0"),
            margin_raw="0",
            margin_free=Decimal("2000.00"),
            margin_free_raw="2000.00",
            leverage=100,
            trade_allowed_observed=False,
            trade_expert_observed=False,
        )


class QualificationServiceTests(unittest.TestCase):
    def test_redact_login_masks_identifiers(self) -> None:
        self.assertIsNone(redact_login(None))
        self.assertIsNone(redact_login("   "))
        self.assertEqual(redact_login("123"), "***")
        self.assertEqual(redact_login("123456"), "***456")
        self.assertEqual(redact_login("***456"), "***456")
        self.assertEqual(redact_login("NOT_CONFIGURED"), "NOT_CONFIGURED")
        self.assertEqual(redact_login("REDACTED_SUPPLIED"), "REDACTED_SUPPLIED")

    def test_missing_report_fails_closed_503(self) -> None:
        svc = ReadOnlyQualificationService(report_path=None)
        code, body = svc.get_latest_report()
        self.assertEqual(code, 503)
        self.assertFalse(body["ok"])
        self.assertEqual(body["readiness_state"], "NOT_CONFIGURED")
        self.assertEqual(body["error"]["code"], "NO_QUALIFICATION_REPORT")
        self.assertFalse(body["trading_authorized"])
        self.assertFalse(body["execution_enabled"])
        self.assertEqual(body["phase_4_execution"], "NOT_AUTHORIZED")
        self.assertFalse(body["demo_order_permission"])
        self.assertFalse(body["live_order_permission"])

    def test_empty_directory_fails_closed_503(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            svc = ReadOnlyQualificationService(report_path=pathlib.Path(tmp))
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["error"]["code"], "NO_QUALIFICATION_REPORT")

    def test_oversized_report_rejected_503(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            target.write_bytes(b" " * (MAX_REPORT_BYTES + 1))
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["error"]["code"], "REPORT_TOO_LARGE")

    def test_invalid_json_rejected_503(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            target.write_text("{not-json", encoding="utf-8")
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["error"]["code"], "REPORT_INVALID_JSON")

    def test_tampered_safety_flag_triggers_policy_compromised(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            target.write_text(
                json.dumps(
                    {
                        "trading_authorized": True,
                        "execution_enabled": False,
                        "phase_4_execution": "NOT_AUTHORIZED",
                        "demo_order_permission": False,
                        "live_order_permission": False,
                    }
                ),
                encoding="utf-8",
            )
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["readiness_state"], "POLICY_COMPROMISED")
            self.assertEqual(body["error"]["code"], "REPORT_SAFETY_VIOLATION")

    def test_valid_report_loads_latest_and_scrubs_secrets_and_login(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dir_path = pathlib.Path(tmp)
            old_file = dir_path / "qualification_report_20261224T000000Z.json"
            new_file = dir_path / "qualification_report_20261225T120000Z.json"
            old_file.write_text(json.dumps({"overall_status": "FAIL"}), encoding="utf-8")
            new_file.write_text(
                json.dumps(
                    {
                        "overall_status": "BLOCKED",
                        "timestamp_utc": "2026-12-25T12:00:00Z",
                        "broker": {
                            "account_login": "123456789",
                            "api_key": "must-never-leak",
                        },
                        "nested": [{"hmac_key": "secret-hex", "login": "998877"}],
                        "trading_authorized": False,
                        "execution_enabled": False,
                        "phase_4_execution": "NOT_AUTHORIZED",
                        "demo_order_permission": False,
                        "live_order_permission": False,
                    }
                ),
                encoding="utf-8",
            )
            svc = ReadOnlyQualificationService(report_path=dir_path)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 200)
            self.assertTrue(body["ok"])
            self.assertEqual(body["report_filename"], new_file.name)
            rep = body["report"]
            self.assertEqual(rep["broker"]["account_login"], "***789")
            self.assertEqual(rep["broker"]["api_key"], "[REDACTED]")
            self.assertEqual(rep["nested"][0]["hmac_key"], "[REDACTED]")
            self.assertEqual(rep["nested"][0]["login"], "***877")

    def test_gate_b_matrix_parser_matches_canonical_doc(self) -> None:
        svc = ReadOnlyQualificationService(report_path=None)
        code, body = svc.get_gate_b_matrix()
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        matrix = body["matrix"]
        self.assertEqual(matrix["overall_decision"], "BLOCKED")
        self.assertEqual(matrix["intended_broker"], "IFC Markets")
        self.assertEqual(
            matrix["broker_configuration_state"],
            "IFCMarkets-Demo (OWNER_VERIFIED_STALE_QUOTE)",
        )
        self.assertEqual(len(matrix["sections"]), 5)
        self.assertEqual(
            matrix["counts"],
            {
                "PASS": 27,
                "FAIL": 0,
                "WARN": 1,
                "BLOCKED": 1,
                "NOT_VERIFIED": 7,
                "NOT_APPLICABLE": 2,
            },
        )

    def test_account_info_masks_login_without_leaking_raw_value(self) -> None:
        service = ReadOnlyMT5ApplicationService(port=_FakeAccountPort())  # type: ignore[arg-type]
        code, body = service.get_account_info()
        self.assertEqual(code, 200)
        self.assertEqual(body["data"]["login"], "***321")
        self.assertEqual(body["data"]["login_redacted"], "***321")

    def test_qualification_routes_are_strictly_get_only(self) -> None:
        routes_path = REPO_ROOT / "apps" / "api" / "qualification_routes.py"
        tree = ast.parse(routes_path.read_text(encoding="utf-8"))
        methods_found: list[str] = []
        route_paths: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for dec in node.decorator_list:
                    if (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and isinstance(dec.func.value, ast.Name)
                        and dec.func.value.id == "router"
                    ):
                        methods_found.append(dec.func.attr)
                        if dec.args and isinstance(dec.args[0], ast.Constant):
                            route_paths.append(str(dec.args[0].value))
        self.assertEqual(set(methods_found), {"get"})
        self.assertEqual(
            sorted(route_paths),
            [
                "/v1/qualification/gate-b",
                "/v1/qualification/latest",
                "/v1/qualification/latest/download",
            ],
        )


if __name__ == "__main__":
    unittest.main()
