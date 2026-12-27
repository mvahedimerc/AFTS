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
            report_file.write_text(
                json.dumps(
                    {
                        "overall_status": "BLOCKED",
                        "account_login": "555666777",
                        "secret_value": "top-secret",
                        "trading_authorized": False,
                        "execution_enabled": False,
                        "phase_4_execution": "NOT_AUTHORIZED",
                        "demo_order_permission": False,
                        "live_order_permission": False,
                    }
                ),
                encoding="utf-8",
            )
            client = self._build_client(report_file)
            resp = client.get("/v1/qualification/latest")
            self.assertEqual(resp.status_code, 200)
            payload = resp.json()
            self.assertEqual(payload["report"]["account_login"], "***777")
            self.assertEqual(payload["report"]["secret_value"], "[REDACTED]")

            dl = client.get("/v1/qualification/latest/download")
            self.assertEqual(dl.status_code, 200)
            self.assertIn(
                'filename="afts_qualification_report_redacted.json"',
                dl.headers.get("content-disposition", ""),
            )
            self.assertEqual(dl.headers.get("x-content-type-options"), "nosniff")
            parsed = json.loads(dl.text)
            self.assertEqual(parsed["account_login"], "***777")
            self.assertEqual(parsed["secret_value"], "[REDACTED]")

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
