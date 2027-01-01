"""Integration tests for Phase 2 read-only qualification FastAPI endpoints."""

from __future__ import annotations

import json
import pathlib
import tempfile
import unittest

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
TestClient = fastapi_testclient.TestClient

from apps.api.main import create_app  # noqa: E402
from apps.application.read_only_qualification_service import (  # noqa: E402
    ReadOnlyQualificationService,
)
from core.config.settings import Settings  # noqa: E402


class QualificationRoutesIntegrationTests(unittest.TestCase):
    def _build_client(self, report_path: pathlib.Path | None) -> TestClient:
        settings = Settings(
            afts_env="development",
            afts_execution_mode="READ_ONLY",
            database_url=None,
        )
        service = ReadOnlyQualificationService(report_path=report_path)
        app = create_app(settings=settings, qualification_service=service)
        return TestClient(app)

    def test_latest_and_download_fail_closed_when_missing(self) -> None:
        client = self._build_client(None)
        resp = client.get("/v1/qualification/latest")
        self.assertEqual(resp.status_code, 503)
        body = resp.json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["readiness_state"], "NOT_CONFIGURED")
        self.assertFalse(body["trading_authorized"])

        dl = client.get("/v1/qualification/latest/download")
        self.assertEqual(dl.status_code, 503)

    def test_latest_download_returns_redacted_attachment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_file = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            valid_payload = {
                "schema_version": "1.0.0",
                "timestamp_utc": "2026-12-25T12:00:00Z",
                "intended_broker": "IFC Markets",
                "broker_id_supplied": "ifc_markets",
                "expected_server_supplied": "IFCMarkets-Demo",
                "expected_login_supplied": "REDACTED_SUPPLIED",
                "terminal_id_supplied": "TERM-IFC-01",
                "symbol_checked": "EURUSD",
                "trading_authorized": False,
                "execution_enabled": False,
                "phase_4_execution": "NOT_AUTHORIZED",
                "demo_order_permission": False,
                "live_order_permission": False,
                "secrets_included": False,
                "results": {
                    "preflight": "PASS",
                    "mt5_readonly_15_checks": "WARN",
                    "api_loopback_health": "PASS",
                    "metaeditor_mql5_compile": "PASS",
                    "mql5_runtime_ifc07_parity": "PASS",
                },
                "artifacts": {
                    "preflight_report": "preflight.json",
                    "mt5_verification_report": "mt5_verify.json",
                    "api_health_report": "api_health.json",
                },
                "gate_b_status": "BLOCKED",
            }
            report_file.write_text(json.dumps(valid_payload), encoding="utf-8")
            client = self._build_client(report_file)
            resp = client.get("/v1/qualification/latest")
            self.assertEqual(resp.status_code, 200)
            payload = resp.json()
            self.assertTrue(payload["schema_valid"])
            self.assertEqual(payload["report"]["schema_version"], "1.0.0")

            dl = client.get("/v1/qualification/latest/download")
            self.assertEqual(dl.status_code, 200)
            self.assertIn(
                'filename="afts_qualification_report_redacted.json"',
                dl.headers.get("content-disposition", ""),
            )
            self.assertEqual(dl.headers.get("x-content-type-options"), "nosniff")
            parsed = json.loads(dl.text)
            self.assertEqual(parsed["schema_version"], "1.0.0")
            self.assertEqual(parsed["expected_login_supplied"], "REDACTED_SUPPLIED")

    def test_invalid_report_with_secret_keys_fails_closed_no_leak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_file = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            report_file.write_text(
                json.dumps(
                    {
                        "overall_status": "BLOCKED",
                        "account_login": "555666777",
                        "secret_value": "top-secret-never-leak",
                        "trading_authorized": False,
                        "execution_enabled": False,
                        "phase_4_execution": "NOT_AUTHORIZED",
                        "demo_order_permission": False,
                        "live_order_permission": False,
                        "secrets_included": False,
                    }
                ),
                encoding="utf-8",
            )
            client = self._build_client(report_file)
            resp = client.get("/v1/qualification/latest")
            self.assertEqual(resp.status_code, 503)
            self.assertEqual(resp.json()["error"]["code"], "REPORT_INVALID_SCHEMA")
            self.assertNotIn("555666777", resp.text)
            self.assertNotIn("top-secret-never-leak", resp.text)

            dl = client.get("/v1/qualification/latest/download")
            self.assertEqual(dl.status_code, 503)
            self.assertNotIn("555666777", dl.text)
            self.assertNotIn("top-secret-never-leak", dl.text)

    def test_gate_b_endpoint_returns_blocked_matrix(self) -> None:
        client = self._build_client(None)
        resp = client.get("/v1/qualification/gate-b")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["matrix"]["overall_decision"], "BLOCKED")
        self.assertEqual(body["matrix"]["intended_broker"], "IFC Markets")

    def test_mutation_methods_rejected_405(self) -> None:
        client = self._build_client(None)
        for path in (
            "/v1/qualification/latest",
            "/v1/qualification/latest/download",
            "/v1/qualification/gate-b",
        ):
            self.assertEqual(client.post(path).status_code, 405)
            self.assertEqual(client.put(path).status_code, 405)
            self.assertEqual(client.delete(path).status_code, 405)


if __name__ == "__main__":
    unittest.main()
