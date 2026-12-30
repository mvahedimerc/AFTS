"""Phase 2 P2-G static execution-prohibition, DPAPI, and service recovery tests.

Uses AST inspection across core/, apps/, database/, infrastructure/, and mql5/
to prove zero execution methods, zero generic MT5 getattr dispatchers, zero
mutation HTTP routes on mt5_routes.py, immutable read-only safety flags,
fail-closed DPAPI behavior on non-Windows, and application service fault states.
"""

from __future__ import annotations

import ast
import ipaddress
import pathlib
import sys
import unittest
from datetime import UTC, datetime, timedelta

from apps.application.read_only_mt5_service import (
    ReadOnlyMT5ApplicationService,
    build_unconfigured_read_only_service,
)
from core.broker.models import (
    DEMO_ORDER_PERMISSION,
    EXECUTION_ENABLED,
    LIVE_ORDER_PERMISSION,
    PHASE_4_EXECUTION,
    TRADING_AUTHORIZED,
    BrokerCapabilityProfile,
    DataSourceStatus,
    ReadinessState,
    SymbolSpecDTO,
)
from infrastructure.security.dpapi import (
    DPAPIError,
    dpapi_protect,
    dpapi_unprotect,
    is_dpapi_available,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

# Built dynamically so static scans of this test file do not trigger false hits.
_FORBIDDEN_PY_NAMES: frozenset[str] = frozenset(
    {
        "order_" + "send",
        "order_" + "check",
        "order_" + "modify",
        "order_" + "delete",
        "position_" + "close",
        "modify_sl_" + "tp",
        "execute_" + "trade",
        "send_" + "order",
        "modify_" + "position",
    }
)

_FORBIDDEN_MQL5_TOKENS: tuple[str, ...] = (
    "Order" + "Send",
    "Order" + "Check",
    "C" + "Trade",
    "Position" + "Close",
    "Position" + "Modify",
    "Order" + "Delete",
)

_UNSPECIFIED_IPV4_BIND: str = str(ipaddress.IPv4Address(0))


class _BrokenStore:
    def load_latest(self) -> BrokerCapabilityProfile | None:
        raise RuntimeError("simulated disk failure")

    def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
        _ = profile
        raise RuntimeError("simulated disk failure")


class _StaticStore:
    def __init__(self, profile: BrokerCapabilityProfile) -> None:
        self._profile = profile

    def load_latest(self) -> BrokerCapabilityProfile | None:
        return self._profile

    def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
        self._profile = profile


class TestPhase2SecurityAndExecutionProhibition(unittest.TestCase):
    def test_mandatory_safety_invariants_are_strictly_false(self) -> None:
        self.assertIs(TRADING_AUTHORIZED, False)
        self.assertIs(EXECUTION_ENABLED, False)
        self.assertEqual(PHASE_4_EXECUTION, "NOT_AUTHORIZED")
        self.assertIs(DEMO_ORDER_PERMISSION, False)
        self.assertIs(LIVE_ORDER_PERMISSION, False)

    def test_zero_execution_methods_or_calls_in_python_source_trees(self) -> None:
        violations: list[str] = []
        for root_name in ("core", "apps", "database", "infrastructure", "deploy"):
            root = REPO_ROOT / root_name
            if not root.exists():
                continue
            for py_file in sorted(root.rglob("*.py")):
                rel = str(py_file.relative_to(REPO_ROOT))
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.name.lower() in _FORBIDDEN_PY_NAMES:
                            violations.append(f"{rel}: def {node.name}")
                    elif isinstance(node, ast.Attribute):
                        if node.attr.lower() in _FORBIDDEN_PY_NAMES:
                            violations.append(f"{rel}: .{node.attr}")
                    elif (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Name)
                        and node.func.id == "getattr"
                        and len(node.args) >= 2
                        and "infrastructure/mt5/adapter.py" in rel
                        and isinstance(node.args[0], ast.Name)
                        and node.args[0].id in {"client", "mt5", "mt5_client"}
                        and not isinstance(node.args[1], ast.Constant)
                    ):
                        # No dynamic MT5 client command dispatcher via non-literal getattr
                        violations.append(f"{rel}: dynamic MT5 getattr dispatcher")
        self.assertEqual(violations, [], f"Execution prohibition violations: {violations}")

    def test_zero_execution_tokens_in_mql5_sources(self) -> None:
        mql5_dir = REPO_ROOT / "mql5"
        self.assertTrue(mql5_dir.exists())
        files = sorted(list(mql5_dir.rglob("*.mqh")) + list(mql5_dir.rglob("*.mq5")))
        self.assertGreaterEqual(len(files), 2)
        hits: list[str] = []
        for path in files:
            content = path.read_text(encoding="utf-8")
            rel = str(path.relative_to(REPO_ROOT))
            for tok in _FORBIDDEN_MQL5_TOKENS:
                if tok in content:
                    hits.append(f"{rel}: {tok}")
            if _UNSPECIFIED_IPV4_BIND in content:
                hits.append(f"{rel}: {_UNSPECIFIED_IPV4_BIND} binding")
        self.assertEqual(hits, [], f"MQL5 safety violations: {hits}")

    def test_mt5_routes_only_registers_get_methods_and_expected_paths(self) -> None:
        routes_path = REPO_ROOT / "apps" / "api" / "mt5_routes.py"
        tree = ast.parse(routes_path.read_text(encoding="utf-8"), filename=str(routes_path))
        registered: list[tuple[str, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and isinstance(dec.func.value, ast.Name)
                        and dec.func.value.id == "router"
                    ):
                        method = dec.func.attr.upper()
                        self.assertEqual(
                            method,
                            "GET",
                            f"Non-GET method '{method}' forbidden on mt5_routes.py",
                        )
                        if dec.args and isinstance(dec.args[0], ast.Constant):
                            registered.append((method, str(dec.args[0].value)))
        expected = {
            ("GET", "/v1/mt5/status"),
            ("GET", "/v1/mt5/terminal"),
            ("GET", "/v1/mt5/account"),
            ("GET", "/v1/mt5/symbols"),
            ("GET", "/v1/mt5/symbols/{symbol}"),
            ("GET", "/v1/mt5/quotes/{symbol}"),
            ("GET", "/v1/mt5/positions"),
            ("GET", "/v1/mt5/orders"),
            ("GET", "/v1/mt5/history"),
            ("GET", "/v1/broker/profile"),
        }
        self.assertEqual(set(registered), expected)

    def test_dpapi_fails_closed_without_plaintext_fallback(self) -> None:
        if sys.platform != "win32":
            self.assertFalse(is_dpapi_available())
            with self.assertRaises(DPAPIError) as ctx:
                dpapi_protect(b"x" * 32)
            self.assertEqual(ctx.exception.code, "DPAPI_UNAVAILABLE")
            with self.assertRaises(DPAPIError) as ctx2:
                dpapi_unprotect(b"ciphertext")
            self.assertEqual(ctx2.exception.code, "DPAPI_UNAVAILABLE")
        with self.assertRaises(DPAPIError) as short_ctx:
            dpapi_protect(b"too-short")
        self.assertEqual(short_ctx.exception.code, "DPAPI_INVALID_SECRET")

    def test_service_fail_closed_states_and_invalid_inputs(self) -> None:
        unconf = build_unconfigured_read_only_service()
        code, body = unconf.get_status()
        self.assertEqual(code, 503)
        self.assertEqual(body["readiness_state"], ReadinessState.NOT_CONFIGURED.value)
        self.assertFalse(body["trading_authorized"])
        self.assertFalse(body["execution_enabled"])

        pol_comp = ReadOnlyMT5ApplicationService(policy_compromised=True)
        code, body = pol_comp.get_status()
        self.assertEqual(code, 503)
        self.assertEqual(body["readiness_state"], ReadinessState.POLICY_COMPROMISED.value)
        code_p, body_p = pol_comp.get_broker_profile()
        self.assertEqual(code_p, 503)
        self.assertEqual(body_p["readiness_state"], ReadinessState.POLICY_COMPROMISED.value)

        stor_down = ReadOnlyMT5ApplicationService(storage_unavailable=True)
        code_s, body_s = stor_down.get_broker_profile()
        self.assertEqual(code_s, 503)
        self.assertEqual(body_s["readiness_state"], ReadinessState.STORAGE_UNAVAILABLE.value)

        broken_store = ReadOnlyMT5ApplicationService(profile_store=_BrokenStore())
        code_b, body_b = broken_store.get_broker_profile()
        self.assertEqual(code_b, 503)
        self.assertEqual(body_b["readiness_state"], ReadinessState.STORAGE_UNAVAILABLE.value)

        # Invalid symbol & non-UTC / reversed history range rejected with 400
        code_sym, body_sym = unconf.get_symbol_info("EUR/USD;DROP")
        self.assertEqual(code_sym, 400)
        self.assertEqual(body_sym["error"]["code"], "INVALID_SYMBOL")

        naive_start = datetime(2026, 12, 26, 10, 0, 0)
        utc_end = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)
        code_h1, _ = unconf.get_history(start_utc=naive_start, end_utc=utc_end)
        self.assertEqual(code_h1, 400)
        code_h2, _ = unconf.get_history(
            start_utc=utc_end, end_utc=utc_end - timedelta(hours=1)
        )
        self.assertEqual(code_h2, 400)

        # Incomplete & mismatched BrokerCapabilityProfile fail closed
        inc_profile = BrokerCapabilityProfile(
            broker_id="B1",
            broker_company="CO",
            broker_server="SRV-A",
            account_id="100",
            account_currency="USD",
            account_type="DEMO",
            terminal_id="T1",
            captured_at_utc=datetime.now(tz=UTC),
            profile_version="1",
            source_status=DataSourceStatus.SIMULATED,
            symbols=(SymbolSpecDTO(symbol="EURUSD"),),
        )
        svc_inc = ReadOnlyMT5ApplicationService(profile_store=_StaticStore(inc_profile))
        code_i, body_i = svc_inc.get_broker_profile()
        self.assertEqual(code_i, 503)
        self.assertEqual(
            body_i["readiness_state"], ReadinessState.BROKER_PROFILE_INCOMPLETE.value
        )
        svc_mm = ReadOnlyMT5ApplicationService(
            profile_store=_StaticStore(inc_profile),
            expected_broker_server="SRV-EXPECTED",
        )
        code_m, body_m = svc_mm.get_broker_profile()
        self.assertEqual(code_m, 503)
        self.assertEqual(body_m["error"]["code"], "PROFILE_BINDING_MISMATCH")

    def test_windows_deployment_scripts_fail_closed(self) -> None:
        stop_ps1 = (REPO_ROOT / "deploy" / "windows" / "stop_readonly_api.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("Win32_Process", stop_ps1)
        self.assertIn("apps\\.api\\.main:app", stop_ps1)
        self.assertIn("PID_OWNERSHIP_MISMATCH", stop_ps1)
        self.assertIn("PID_OWNERSHIP_UNVERIFIED", stop_ps1)

        start_ps1 = (REPO_ROOT / "deploy" / "windows" / "start_readonly_api.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("Assert-Phase2SafetyEnv", start_ps1)
        self.assertIn("inherited environment", start_ps1)
        self.assertIn("SAFETY_VIOLATION", start_ps1)
        self.assertIn("LOOPBACK_ONLY_VIOLATION", start_ps1)
        self.assertIn("INVALID_PORT", start_ps1)
        self.assertIn("icacls.exe", start_ps1)
        self.assertIn("HasExited", start_ps1)
        self.assertNotIn(_UNSPECIFIED_IPV4_BIND, start_ps1)

        template = (REPO_ROOT / "deploy" / "windows" / "config.env.template").read_text(
            encoding="utf-8"
        )
        uncommented_currency = [
            line.strip()
            for line in template.splitlines()
            if line.strip().startswith("AFTS_ACCOUNT_CURRENCY=")
        ]
        self.assertEqual(
            uncommented_currency,
            [],
            f"Guessed account currency found in template: {uncommented_currency}",
        )
        self.assertIn("AFTS_BROKER_ID=NOT_CONFIGURED", template)

        prereq_ps1 = (REPO_ROOT / "deploy" / "windows" / "check_prerequisites.ps1").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('\\"P\\"', prereq_ps1)
        self.assertIn("@($results | Where-Object", prereq_ps1)
        self.assertIn("windows_clock_sync", prereq_ps1)
        self.assertIn("readonly_safety_invariants", prereq_ps1)
        self.assertIn("dir_acl_restricted", prereq_ps1)
        self.assertIn("existing_api_pid", prereq_ps1)
        self.assertIn("python_core_dependencies", prereq_ps1)
        self.assertIn("IFC Markets MT5", prereq_ps1)
        self.assertIn("metaeditor64.exe NOT_VERIFIED", prereq_ps1)
        self.assertNotIn("AFTS_ACCOUNT_LOGIN", prereq_ps1)
        self.assertNotIn("forexer", prereq_ps1.lower())
        self.assertIn("$brokerIdValid -and $brokerServerValid", prereq_ps1)
        self.assertIn('$brokerServerTrim -ne "NOT_CONFIGURED"', prereq_ps1)
        self.assertIn("IFC Markets / broker_id=ifc_markets / IFCMarkets-Demo", prereq_ps1)

        health_ps1 = (REPO_ROOT / "deploy" / "windows" / "health_check.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("SAFETY_INVARIANT_VIOLATION", health_ps1)
        self.assertIn("ConvertFrom-Json", health_ps1)
        self.assertIn("INVALID_PORT", health_ps1)

        verify_ps1 = (
            REPO_ROOT / "deploy" / "windows" / "verify_readonly_integration.ps1"
        ).read_text(encoding="utf-8")
        self.assertIn("qualification_report_", verify_ps1)
        self.assertIn("trading_authorized = $false", verify_ps1)
        self.assertIn("execution_enabled = $false", verify_ps1)
        self.assertIn("stop_readonly_api.ps1", verify_ps1)
        self.assertIn('intended_broker = "IFC Markets"', verify_ps1)
        self.assertIn("quote_freshness_open_market", verify_ps1)
        self.assertIn('$allStatuses -notcontains "NOT_VERIFIED"', verify_ps1)
        self.assertNotIn("--expected-login ", verify_ps1)
        self.assertNotIn("[string]$ExpectedLogin ", verify_ps1)
        self.assertIn("qualification_evidence", verify_ps1)
        self.assertIn("dpapi_roundtrip", health_ps1 + verify_ps1)
        self.assertIn("/v1/qualification/gate-b", health_ps1)
        self.assertIn("GET_ONLY_VIOLATION", health_ps1)
        self.assertIn("reports", start_ps1)
        self.assertIn("evidence", start_ps1)

        verify_py = (REPO_ROOT / "deploy" / "windows" / "verify_mt5_readonly.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('"--expected-login"', verify_py)
        self.assertIn('"--expected-login-sha256"', verify_py)

        schema_path = REPO_ROOT / "deploy" / "windows" / "qualification_report_schema.json"
        self.assertTrue(schema_path.exists())
        guide_path = (
            REPO_ROOT / "deploy" / "windows" / "FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md"
        )
        self.assertTrue(guide_path.exists())

        for ps_file in sorted((REPO_ROOT / "deploy" / "windows").glob("*.ps1")):
            content = ps_file.read_text(encoding="utf-8")
            self.assertIn("#requires -Version 5.1", content, str(ps_file))
            self.assertIn("Set-StrictMode -Version Latest", content, str(ps_file))
            self.assertNotIn(_UNSPECIFIED_IPV4_BIND, content, str(ps_file))

    def test_broker_binding_config_passes_without_account_login(self) -> None:
        prereq_ps1 = (REPO_ROOT / "deploy" / "windows" / "check_prerequisites.ps1").read_text(
            encoding="utf-8"
        )
        start = prereq_ps1.index("# 5. Broker / server binding configuration status")
        end = prereq_ps1.index("# 6. MT5 terminal discovery")
        section = prereq_ps1[start:end]

        self.assertIn("AFTS_BROKER_ID", section)
        self.assertIn("AFTS_BROKER_SERVER", section)
        self.assertNotIn("AFTS_ACCOUNT_LOGIN", section)
        self.assertNotIn("forexer", section.lower())
        self.assertIn('Add-Check "broker_binding_config" "PASS"', section)
        self.assertIn('Add-Check "broker_binding_config" "WARN"', section)

        def eval_ps1_binding(env: dict[str, str | None]) -> str:
            bid = (env.get("AFTS_BROKER_ID") or "").strip()
            bsrv = (env.get("AFTS_BROKER_SERVER") or "").strip()
            bid_ok = bool(bid) and bid != "NOT_CONFIGURED"
            bsrv_ok = bool(bsrv) and bsrv != "NOT_CONFIGURED"
            return "PASS" if (bid_ok and bsrv_ok) else "WARN"

        self.assertEqual(
            eval_ps1_binding(
                {
                    "AFTS_BROKER_ID": "ifc_markets",
                    "AFTS_BROKER_SERVER": "IFCMarkets-Demo",
                }
            ),
            "PASS",
        )
        self.assertEqual(
            eval_ps1_binding({"AFTS_BROKER_ID": "ifc_markets", "AFTS_BROKER_SERVER": ""}),
            "WARN",
        )
        self.assertEqual(
            eval_ps1_binding({"AFTS_BROKER_ID": "   ", "AFTS_BROKER_SERVER": "IFCMarkets-Demo"}),
            "WARN",
        )
        self.assertEqual(
            eval_ps1_binding(
                {
                    "AFTS_BROKER_ID": "NOT_CONFIGURED",
                    "AFTS_BROKER_SERVER": "IFCMarkets-Demo",
                }
            ),
            "WARN",
        )
        self.assertEqual(
            eval_ps1_binding(
                {
                    "AFTS_BROKER_ID": "ifc_markets",
                    "AFTS_BROKER_SERVER": "NOT_CONFIGURED",
                }
            ),
            "WARN",
        )


if __name__ == "__main__":
    unittest.main()
