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
    _scrub_report_obj,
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


def _valid_schema_report(**overrides: object) -> dict[str, object]:
    """Construct a valid schema 1.0.0 qualification report dictionary."""
    base: dict[str, object] = {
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
    base.update(overrides)
    return base


def _minimal_matrix_markdown(
    *,
    commit: str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    ci_run: str = "99",
    ci_run_id: str = "12345678901",
    ci_conclusion: str = "SUCCESS",
    broker: str = "IFC Markets",
    broker_id: str = "ifc_markets",
    server: str = "IFCMarkets-Demo",
    account_type: str = "DEMO",
    decision: str = "BLOCKED",
    rows: list[str] | None = None,
) -> str:
    body_rows = rows or [
        "| `GB-T01` | Read-only check | unit-test | `PASS` |",
        "| `GB-T02` | Freshness check | weekend | `WARN` |",
    ]
    return "\n".join(
        [
            "# Synthetic Gate B Matrix",
            "",
            (
                f"**Authoritative Baseline:** GitHub `main` commit `{commit}` "
                f"· CI **Run #{ci_run} (`ID {ci_run_id}`, `{ci_conclusion}`)**"
            ),
            (
                f"**Authoritative Real Broker:** **`{broker}`** "
                f"(`broker_id={broker_id}`, server **`{server}`**, "
                f"account type **`{account_type}`**)."
            ),
            f"**Gate B Decision:** **`{decision}`** (test fixture).",
            "",
            "## 1. Synthetic Checks",
            "",
            "| ID | Requirement | Artifact | Status |",
            "|---|---|---|---|",
            *body_rows,
            "",
        ]
    )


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
                json.dumps(_valid_schema_report(trading_authorized=True)),
                encoding="utf-8",
            )
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["readiness_state"], "POLICY_COMPROMISED")
            self.assertEqual(body["error"]["code"], "REPORT_SAFETY_VIOLATION")

    def test_safety_flags_enforce_exact_types(self) -> None:
        cases = (
            _valid_schema_report(trading_authorized="false"),
            _valid_schema_report(execution_enabled=0),
            _valid_schema_report(demo_order_permission="false"),
            _valid_schema_report(secrets_included=0),
            _valid_schema_report(phase_4_execution="DEMO"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx, payload in enumerate(cases):
                target = pathlib.Path(tmp) / f"case_{idx}.json"
                target.write_text(json.dumps(payload), encoding="utf-8")
                svc = ReadOnlyQualificationService(report_path=target)
                code, body = svc.get_latest_report()
                self.assertEqual(code, 503, f"case {idx} should fail closed")
                self.assertEqual(
                    body["readiness_state"],
                    "POLICY_COMPROMISED",
                    f"case {idx} must flag POLICY_COMPROMISED",
                )
                self.assertEqual(body["error"]["code"], "REPORT_SAFETY_VIOLATION")

            missing_live = _valid_schema_report()
            missing_live.pop("live_order_permission")
            target = pathlib.Path(tmp) / "missing_live.json"
            target.write_text(json.dumps(missing_live), encoding="utf-8")
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["readiness_state"], "POLICY_COMPROMISED")
            self.assertEqual(body["error"]["code"], "REPORT_SAFETY_VIOLATION")

    def test_valid_report_loads_latest_schema_1_0_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dir_path = pathlib.Path(tmp)
            old_file = dir_path / "qualification_report_20261224T000000Z.json"
            new_file = dir_path / "qualification_report_20261225T120000Z.json"
            old_file.write_text(json.dumps({"overall_status": "FAIL"}), encoding="utf-8")
            new_file.write_text(
                json.dumps(_valid_schema_report()),
                encoding="utf-8",
            )
            svc = ReadOnlyQualificationService(report_path=dir_path)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 200)
            self.assertTrue(body["ok"])
            self.assertTrue(body["schema_valid"])
            self.assertEqual(body["report_filename"], new_file.name)
            self.assertEqual(body["report"]["schema_version"], "1.0.0")
            self.assertEqual(body["status_counts"]["PASS"], 4)
            self.assertEqual(body["status_counts"]["WARN"], 1)

    def test_latest_invalid_report_never_falls_back_to_older_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dir_path = pathlib.Path(tmp)
            older = dir_path / "qualification_report_20261224T000000Z.json"
            newer = dir_path / "qualification_report_20261225T120000Z.json"
            older.write_text(json.dumps(_valid_schema_report()), encoding="utf-8")
            newer.write_text("{corrupt", encoding="utf-8")
            svc = ReadOnlyQualificationService(report_path=dir_path)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["error"]["code"], "REPORT_INVALID_JSON")
            self.assertEqual(body["report_filename"], newer.name)
            self.assertEqual(body["superseded_older_reports_count"], 1)

    def test_extra_secret_or_login_keys_rejected_without_leak(self) -> None:
        raw_login = "123456789"
        secret_tok = "must-never-leak-token-value"
        payload = _valid_schema_report(
            broker={"account_login": raw_login, "api_key": secret_tok}
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "qualification_report_20261225T120000Z.json"
            target.write_text(json.dumps(payload), encoding="utf-8")
            svc = ReadOnlyQualificationService(report_path=target)
            code, body = svc.get_latest_report()
            self.assertEqual(code, 503)
            self.assertEqual(body["error"]["code"], "REPORT_INVALID_SCHEMA")
            serialized = json.dumps(body)
            self.assertNotIn(raw_login, serialized)
            self.assertNotIn(secret_tok, serialized)

    def test_scrub_report_obj_masks_nested_secrets_and_login(self) -> None:
        scrubbed = _scrub_report_obj(
            {
                "broker": {
                    "account_login": "123456789",
                    "api_key": "must-never-leak",
                },
                "nested": [{"hmac_key": "secret-hex", "login": "998877"}],
            }
        )
        self.assertEqual(scrubbed["broker"]["account_login"], "***789")
        self.assertEqual(scrubbed["broker"]["api_key"], "[REDACTED]")
        self.assertEqual(scrubbed["nested"][0]["hmac_key"], "[REDACTED]")
        self.assertEqual(scrubbed["nested"][0]["login"], "***877")

    def test_schema_validation_rejects_bad_version_timestamp_and_enum(self) -> None:
        missing_ver = _valid_schema_report()
        missing_ver.pop("schema_version")
        missing_results = _valid_schema_report()
        missing_results.pop("results")
        missing_artifacts = _valid_schema_report()
        missing_artifacts.pop("artifacts")
        bad_cases = (
            missing_ver,
            _valid_schema_report(schema_version="2.0.0"),
            missing_results,
            missing_artifacts,
            _valid_schema_report(timestamp_utc="not-a-timestamp"),
            _valid_schema_report(timestamp_utc="2026-12-25T12:00:00+02:00"),
            _valid_schema_report(
                results={
                    "preflight": "MAYBE",
                    "mt5_readonly_15_checks": "PASS",
                    "api_loopback_health": "PASS",
                    "metaeditor_mql5_compile": "PASS",
                    "mql5_runtime_ifc07_parity": "PASS",
                }
            ),
            _valid_schema_report(unexpected_extra="nope"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx, payload in enumerate(bad_cases):
                target = pathlib.Path(tmp) / f"bad_{idx}.json"
                target.write_text(json.dumps(payload), encoding="utf-8")
                svc = ReadOnlyQualificationService(report_path=target)
                code, body = svc.get_latest_report()
                self.assertEqual(code, 503, f"bad case {idx} should return 503")
                self.assertEqual(body["error"]["code"], "REPORT_INVALID_SCHEMA")

    def test_ready_for_review_contradictions_rejected(self) -> None:
        passing_results = {
            "preflight": "PASS",
            "mt5_readonly_15_checks": "PASS",
            "api_loopback_health": "PASS",
            "metaeditor_mql5_compile": "PASS",
            "mql5_runtime_ifc07_parity": "PASS",
        }
        contradictory = (
            _valid_schema_report(
                gate_b_status="READY_FOR_REVIEW",
                results={**passing_results, "preflight": "FAIL"},
            ),
            _valid_schema_report(
                gate_b_status="READY_FOR_REVIEW",
                results={**passing_results, "mt5_readonly_15_checks": "WARN"},
            ),
            _valid_schema_report(
                gate_b_status="READY_FOR_REVIEW",
                results={**passing_results, "api_loopback_health": "NOT_VERIFIED"},
            ),
            _valid_schema_report(
                gate_b_status="READY_FOR_REVIEW",
                results={**passing_results, "metaeditor_mql5_compile": "BLOCKED"},
            ),
            _valid_schema_report(
                gate_b_status="READY_FOR_REVIEW",
                results=passing_results,
                expected_login_supplied="NOT_CONFIGURED",
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx, payload in enumerate(contradictory):
                target = pathlib.Path(tmp) / f"contra_{idx}.json"
                target.write_text(json.dumps(payload), encoding="utf-8")
                svc = ReadOnlyQualificationService(report_path=target)
                code, body = svc.get_latest_report()
                self.assertEqual(code, 503, f"contradiction {idx} must fail")
                self.assertEqual(body["error"]["code"], "REPORT_CONTRADICTORY")

    def test_gate_b_matrix_parser_matches_canonical_doc(self) -> None:
        svc = ReadOnlyQualificationService(report_path=None)
        code, body = svc.get_gate_b_matrix()
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        matrix = body["matrix"]
        self.assertTrue(matrix["data_integrity_ok"])
        self.assertEqual(matrix["integrity_errors"], [])
        self.assertEqual(
            matrix["baseline_commit"],
            "963a0e4a5aca05c761fc794bd9b611a0a2b351fd",
        )
        self.assertEqual(matrix["baseline_ci_run"], "24")
        self.assertEqual(matrix["baseline_ci_run_id"], "52072501640")
        self.assertEqual(matrix["baseline_ci_conclusion"], "SUCCESS")
        self.assertEqual(matrix["overall_decision"], "BLOCKED")
        self.assertEqual(matrix["intended_broker"], "IFC Markets")
        self.assertEqual(matrix["broker_id"], "ifc_markets")
        self.assertEqual(matrix["broker_server"], "IFCMarkets-Demo")
        self.assertEqual(matrix["account_type"], "DEMO")
        self.assertEqual(
            matrix["broker_configuration_state"],
            "IFCMarkets-Demo (DEMO)",
        )
        self.assertEqual(len(matrix["sections"]), 5)
        self.assertEqual(
            matrix["counts"],
            {
                "PASS": 30,
                "FAIL": 0,
                "WARN": 1,
                "BLOCKED": 1,
                "NOT_VERIFIED": 4,
                "NOT_APPLICABLE": 2,
            },
        )

    def test_gate_b_matrix_parser_tracks_dynamic_updates(self) -> None:
        md = _minimal_matrix_markdown(
            commit="1234567890abcdef1234567890abcdef12345678",
            ci_run="42",
            ci_run_id="99999999999",
            server="IFCMarkets-Demo-Alt",
            account_type="DEMO",
            decision="NOT_VERIFIED",
        )
        with tempfile.TemporaryDirectory() as tmp:
            matrix_file = pathlib.Path(tmp) / "matrix.md"
            matrix_file.write_text(md, encoding="utf-8")
            svc = ReadOnlyQualificationService(matrix_path=matrix_file)
            code, body = svc.get_gate_b_matrix()
            self.assertEqual(code, 200)
            matrix = body["matrix"]
            self.assertEqual(
                matrix["baseline_commit"],
                "1234567890abcdef1234567890abcdef12345678",
            )
            self.assertEqual(matrix["baseline_ci_run"], "42")
            self.assertEqual(matrix["baseline_ci_run_id"], "99999999999")
            self.assertEqual(matrix["broker_server"], "IFCMarkets-Demo-Alt")
            self.assertEqual(matrix["overall_decision"], "NOT_VERIFIED")
            self.assertEqual(
                matrix["counts"],
                {
                    "PASS": 1,
                    "FAIL": 0,
                    "WARN": 1,
                    "NOT_VERIFIED": 0,
                    "BLOCKED": 0,
                    "NOT_APPLICABLE": 0,
                },
            )

    def test_gate_b_matrix_missing_or_malformed_fails_closed_503(self) -> None:
        missing_meta = "\n".join(
            [
                "## 1. Broken",
                "| `GB-T01` | Check | ev | `PASS` |",
            ]
        )
        malformed_row = _minimal_matrix_markdown(
            rows=[
                "| `GB-T01` | Missing col |",
                "| `GB-T02` | Ambiguous | ev | `PASS` or `FAIL` |",
            ]
        )
        no_rows = _minimal_matrix_markdown(rows=["No table rows here."])
        # Replace rows list cleanly for empty rows case
        empty_rows_md = "\n".join(
            line for line in no_rows.splitlines() if "No table rows here." not in line
        )
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in (
                ("missing_meta.md", missing_meta),
                ("malformed_row.md", malformed_row),
                ("empty_rows.md", empty_rows_md),
            ):
                p = pathlib.Path(tmp) / name
                p.write_text(content, encoding="utf-8")
                svc = ReadOnlyQualificationService(matrix_path=p)
                code, body = svc.get_gate_b_matrix()
                self.assertEqual(code, 503, f"{name} must fail closed")
                self.assertFalse(body["ok"])
                self.assertEqual(body["error"]["code"], "GATE_B_MATRIX_INVALID")
                self.assertFalse(body["matrix"]["data_integrity_ok"])
                self.assertTrue(len(body["matrix"]["integrity_errors"]) > 0)
                if name == "malformed_row.md":
                    self.assertEqual(body["matrix"]["counts"]["PASS"], 0)
                    self.assertEqual(body["matrix"]["counts"]["NOT_VERIFIED"], 1)

    def test_status_summary_reflects_report_and_matrix_states(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dir_path = pathlib.Path(tmp)
            # Missing report, valid matrix
            svc_missing = ReadOnlyQualificationService(report_path=dir_path)
            s_missing = svc_missing.get_status_summary()
            self.assertFalse(s_missing["report_available"])
            self.assertEqual(s_missing["report_status"], "NOT_CONFIGURED")
            self.assertEqual(s_missing["gate_b_decision"], "BLOCKED")
            self.assertTrue(s_missing["gate_b_data_integrity_ok"])

            # Valid report
            valid_file = dir_path / "qualification_report_20261225T120000Z.json"
            valid_file.write_text(
                json.dumps(_valid_schema_report()),
                encoding="utf-8",
            )
            s_ok = ReadOnlyQualificationService(report_path=dir_path).get_status_summary()
            self.assertTrue(s_ok["report_available"])
            self.assertEqual(s_ok["report_status"], "AVAILABLE")
            self.assertEqual(s_ok["report_filename"], valid_file.name)
            self.assertIsNone(s_ok["report_error_code"])

            # Safety-violating report
            bad_file = dir_path / "qualification_report_20261226T000000Z.json"
            bad_file.write_text(
                json.dumps(_valid_schema_report(trading_authorized=True)),
                encoding="utf-8",
            )
            s_sec = ReadOnlyQualificationService(
                report_path=dir_path
            ).get_status_summary()
            self.assertFalse(s_sec["report_available"])
            self.assertEqual(s_sec["report_status"], "SAFETY_VIOLATION")
            self.assertEqual(s_sec["report_error_code"], "REPORT_SAFETY_VIOLATION")

            # Invalid matrix
            bad_matrix = dir_path / "bad_matrix.md"
            bad_matrix.write_text("# Empty", encoding="utf-8")
            s_mat = ReadOnlyQualificationService(
                report_path=bad_file, matrix_path=bad_matrix
            ).get_status_summary()
            self.assertEqual(s_mat["gate_b_decision"], "INVALID")
            self.assertFalse(s_mat["gate_b_data_integrity_ok"])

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
