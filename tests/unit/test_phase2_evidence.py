"""Unit tests for Phase 2 verifiable evidence modules & aggregator."""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import tempfile
import unittest

from deploy.windows.qualification_evidence import (
    aggregate_qualification_report,
    build_metaeditor_compile_evidence,
    build_parity_evidence,
    compute_account_login_digest,
    count_parity_assertions_in_source,
    parse_metaeditor_compile_log,
    parse_mql5_parity_log,
    resolve_expected_login_sha256,
    run_dpapi_roundtrip_evidence,
    validate_acl_evidence,
    validate_compile_evidence,
    validate_dpapi_evidence,
    validate_parity_evidence,
    validate_time_sync_evidence,
    verify_account_binding_digest,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_NOW = dt.datetime(2026, 12, 30, 12, 0, 0, tzinfo=dt.UTC)


def _write_json(path: pathlib.Path, obj: dict[str, object]) -> pathlib.Path:
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    return path


class TestQualificationEvidence(unittest.TestCase):
    def test_account_binding_digest_constant_time_and_resolution(self) -> None:
        digest = compute_account_login_digest("ifc_markets", "IFCMarkets-Demo", "55512345")
        self.assertEqual(len(digest), 64)
        self.assertTrue(
            verify_account_binding_digest("IFC_MARKETS", "ifcmarkets-demo", "55512345", digest)
        )
        self.assertFalse(
            verify_account_binding_digest("ifc_markets", "IFCMarkets-Demo", "99999999", digest)
        )
        self.assertFalse(
            verify_account_binding_digest("ifc_markets", "IFCMarkets-Demo", "55512345", "bad")
        )
        with tempfile.TemporaryDirectory() as tmp:
            bfile = pathlib.Path(tmp) / "binding.sha256"
            bfile.write_text(digest + "\n", encoding="utf-8")
            self.assertEqual(resolve_expected_login_sha256(binding_file=bfile), digest)
            bfile.write_text("not-a-hash\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                resolve_expected_login_sha256(binding_file=bfile)

    def test_dpapi_evidence_generation_validation_and_tamper_rejection(self) -> None:
        ev = run_dpapi_roundtrip_evidence(
            protect_fn=lambda b: bytes(x ^ 0xAA for x in b),
            unprotect_fn=lambda b: bytes(x ^ 0xAA for x in b),
            available_fn=lambda: True,
            platform_name="win32",
            clock=lambda: _NOW,
        )
        self.assertEqual(ev["status"], "PASS")
        status, errors = validate_dpapi_evidence(ev, now_utc=_NOW)
        self.assertEqual(status, "PASS", errors)

        # Tampered field breaks content_sha256
        tampered = {**ev, "roundtrip_byte_length": 64}
        st_t, errs_t = validate_dpapi_evidence(tampered, now_utc=_NOW)
        self.assertEqual(st_t, "FAIL")
        self.assertTrue(any("content_sha256" in e for e in errs_t))

        # Fabricated non-Windows PASS is rejected even when properly sealed
        non_win = run_dpapi_roundtrip_evidence(
            protect_fn=lambda b: bytes(x ^ 0xAA for x in b),
            unprotect_fn=lambda b: bytes(x ^ 0xAA for x in b),
            available_fn=lambda: True,
            platform_name="linux",
            clock=lambda: _NOW,
        )
        st_nw, errs_nw = validate_dpapi_evidence(non_win, now_utc=_NOW)
        self.assertEqual(st_nw, "FAIL")
        self.assertTrue(any("win32" in e for e in errs_nw))

        # Stale evidence rejected
        later = _NOW + dt.timedelta(days=10)
        st_stale, errs_stale = validate_dpapi_evidence(ev, now_utc=later)
        self.assertEqual(st_stale, "FAIL")
        self.assertTrue(any("stale" in e for e in errs_stale))

    def test_metaeditor_compile_evidence_utf16_and_stale_rejection(self) -> None:
        parsed_ok = parse_metaeditor_compile_log(
            "Compiling...\nResult: 0 errors, 0 warnings, 120 ms"
        )
        self.assertTrue(parsed_ok["has_result_line"])
        self.assertEqual(parsed_ok["errors"], 0)
        self.assertEqual(parsed_ok["warnings"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            ea_src = root / "ea.mq5"
            ea_log = root / "ea.log"
            ea_ex5 = root / "ea.ex5"
            pa_src = root / "pa.mq5"
            pa_log = root / "pa.log"
            pa_ex5 = root / "pa.ex5"

            ea_src.write_text("// ea source\n", encoding="utf-8")
            pa_src.write_text("// parity source\n", encoding="utf-8")
            # Write UTF-16 LE BOM log just like Windows MetaEditor
            ea_log.write_bytes("Result: 0 errors, 0 warnings\r\n".encode("utf-16"))
            pa_log.write_bytes("Result: 0 errors, 0 warnings\r\n".encode("utf-16"))
            ea_ex5.write_bytes(b"EX5BIN" * 16)
            pa_ex5.write_bytes(b"EX5BIN" * 16)

            ev = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=ea_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=pa_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev["status"], "PASS")
            st, errs = validate_compile_evidence(ev, now_utc=_NOW)
            self.assertEqual(st, "PASS", errs)

            # Warnings must fail
            ea_log.write_bytes("Result: 0 errors, 1 warnings\r\n".encode("utf-16"))
            ev_warn = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=ea_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=pa_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev_warn["status"], "FAIL")

            # Stale log older than source must fail
            ea_log.write_bytes("Result: 0 errors, 0 warnings\r\n".encode("utf-16"))
            old_ts = ea_src.stat().st_mtime - 600
            os.utime(ea_log, (old_ts, old_ts))
            ev_stale = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=ea_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=pa_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev_stale["status"], "FAIL")

    def test_metaeditor_actual_format_target_association_and_ambiguity(self) -> None:
        ea_win = (
            r"C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\ABC"
            r"\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5"
        )
        parity_win = (
            r"C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\ABC"
            r"\MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5"
        )
        # Wrapped two-line MetaEditor format in shared log
        shared_wrapped = (
            f"Compile {ea_win}\r\n"
            "- 0 errors, 0 warnings, 900 ms elapsed, cpu='X64 Regular'\r\n"
            f"Compile {parity_win}\r\n"
            "- 0 errors, 0 warnings, 746 ms elapsed, cpu='X64 Regular'\r\n"
        )
        ea_res = parse_metaeditor_compile_log(shared_wrapped, expected_source=ea_win)
        self.assertTrue(ea_res["has_result_line"])
        self.assertEqual(ea_res["log_format"], "metaeditor_compile")
        self.assertEqual(ea_res["errors"], 0)
        self.assertEqual(ea_res["warnings"], 0)
        self.assertEqual(ea_res["matched_source"], ea_win)

        # Case-insensitive slash normalization matches Windows path
        parity_slash = parity_win.replace("\\", "/").lower()
        pa_res = parse_metaeditor_compile_log(shared_wrapped, expected_source=parity_slash)
        self.assertTrue(pa_res["has_result_line"])
        self.assertEqual(pa_res["matched_source"], parity_win)

        # Single-line format with EA failing and later Parity passing must NOT cross-attribute
        shared_ea_fail = (
            f"Compile {ea_win} - 1 errors, 0 warnings, 900 ms elapsed, cpu='X64 Regular'\n"
            f"Compile {parity_win} - 0 errors, 0 warnings, 746 ms elapsed, cpu='X64 Regular'\n"
        )
        ea_fail = parse_metaeditor_compile_log(shared_ea_fail, expected_source=ea_win)
        self.assertTrue(ea_fail["has_result_line"])
        self.assertEqual(ea_fail["errors"], 1)
        self.assertEqual(ea_fail["warnings"], 0)
        pa_ok = parse_metaeditor_compile_log(shared_ea_fail, expected_source=parity_win)
        self.assertTrue(pa_ok["has_result_line"])
        self.assertEqual(pa_ok["errors"], 0)

        # Missing matching target in Compile log must FAIL even if another target/Result exists
        mixed_unmatched = (
            f"Compile {parity_win} - 0 errors, 0 warnings, 746 ms elapsed, cpu='X64 Regular'\n"
            "Result: 0 errors, 0 warnings\n"
        )
        missing_ea = parse_metaeditor_compile_log(mixed_unmatched, expected_source=ea_win)
        self.assertFalse(missing_ea["has_result_line"])
        self.assertIn("missing matching compile entry", missing_ea["error_reason"])

        # Same basename under a different directory must NOT match
        wrong_dir_ea = r"C:\Other\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5"
        wrong_dir = parse_metaeditor_compile_log(shared_wrapped, expected_source=wrong_dir_ea)
        self.assertFalse(wrong_dir["has_result_line"])

        # Duplicate matching entries for same target must FAIL as ambiguous
        dup_ea = (
            f"Compile {ea_win} - 1 errors, 0 warnings, 800 ms elapsed\n"
            f"Compile {ea_win} - 0 errors, 0 warnings, 900 ms elapsed\n"
        )
        ambig = parse_metaeditor_compile_log(dup_ea, expected_source=ea_win)
        self.assertFalse(ambig["has_result_line"])
        self.assertTrue(ambig["ambiguous"])
        self.assertEqual(ambig["match_count"], 2)

        # Duplicate legacy Result: entries must FAIL as ambiguous
        ambig_legacy = parse_metaeditor_compile_log(
            "Result: 1 errors, 0 warnings\nResult: 0 errors, 0 warnings\n"
        )
        self.assertFalse(ambig_legacy["has_result_line"])
        self.assertTrue(ambig_legacy["ambiguous"])

        # Full end-to-end build_metaeditor_compile_evidence with shared UTF-16 MetaEditor log
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            ea_src = root / "AFTS_ReadOnly_Telemetry_EA.mq5"
            pa_src = root / "AFTS_IFC07_Parity_Test.mq5"
            shared_log = root / "metaeditor_shared.log"
            ea_ex5 = root / "AFTS_ReadOnly_Telemetry_EA.ex5"
            pa_ex5 = root / "AFTS_IFC07_Parity_Test.ex5"
            ea_src.write_text("// ea\n", encoding="utf-8")
            pa_src.write_text("// parity\n", encoding="utf-8")
            ea_ex5.write_bytes(b"EX5EA" * 16)
            pa_ex5.write_bytes(b"EX5PA" * 16)
            shared_log.write_bytes(
                (
                    f"Compile {ea_src}\r\n"
                    "- 0 errors, 0 warnings, 900 ms elapsed, cpu='X64 Regular'\r\n"
                    f"Compile {pa_src}\r\n"
                    "- 0 errors, 0 warnings, 746 ms elapsed, cpu='X64 Regular'\r\n"
                ).encode("utf-16")
            )
            ev_ok = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=shared_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=shared_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev_ok["status"], "PASS")
            st_ok, errs_ok = validate_compile_evidence(ev_ok, now_utc=_NOW)
            self.assertEqual(st_ok, "PASS", errs_ok)
            for tgt in ev_ok["targets"]:
                self.assertEqual(tgt["log_format"], "metaeditor_compile")
                self.assertEqual(len(tgt["source_sha256"]), 64)
                self.assertEqual(len(tgt["log_sha256"]), 64)
                self.assertEqual(len(tgt["ex5_sha256"]), 64)

            # Nonzero warning on parity target fails overall evidence
            shared_log.write_bytes(
                (
                    f"Compile {ea_src}\r\n"
                    "- 0 errors, 0 warnings, 900 ms elapsed, cpu='X64 Regular'\r\n"
                    f"Compile {pa_src}\r\n"
                    "- 0 errors, 2 warnings, 746 ms elapsed, cpu='X64 Regular'\r\n"
                ).encode("utf-16")
            )
            ev_warn = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=shared_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=shared_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev_warn["status"], "FAIL")

            # Stale shared log older than source fails
            shared_log.write_bytes(
                (
                    f"Compile {ea_src}\r\n"
                    "- 0 errors, 0 warnings, 900 ms elapsed, cpu='X64 Regular'\r\n"
                    f"Compile {pa_src}\r\n"
                    "- 0 errors, 0 warnings, 746 ms elapsed, cpu='X64 Regular'\r\n"
                ).encode("utf-16")
            )
            old_ts = ea_src.stat().st_mtime - 600
            os.utime(shared_log, (old_ts, old_ts))
            ev_stale = build_metaeditor_compile_evidence(
                ea_source=ea_src,
                ea_log=shared_log,
                ea_ex5=ea_ex5,
                parity_source=pa_src,
                parity_log=shared_log,
                parity_ex5=pa_ex5,
                clock=lambda: _NOW,
            )
            self.assertEqual(ev_stale["status"], "FAIL")

    def test_mql5_parity_source_count_and_log_validation(self) -> None:
        parity_mq5 = REPO_ROOT / "mql5" / "Scripts" / "AFTS_IFC07_Parity_Test.mq5"
        self.assertEqual(count_parity_assertions_in_source(parity_mq5), 38)

        good_log = (
            "[PASS] SAFETY_INVARIANTS :: ok\n"
            "AFTS_IFC07_PARITY_SUMMARY pass=38 fail=0 "
            "trading_authorized=false execution_enabled=false\n"
        )
        # Contradictory [PASS] line count (1 vs 38) must fail
        contradict = parse_mql5_parity_log(good_log, expected_min_pass=38)
        self.assertEqual(contradict["status"], "FAIL")

        # Summary-only line (no individual [PASS] lines) succeeds
        summary_only = (
            "AFTS_IFC07_PARITY_SUMMARY pass=38 fail=0 "
            "trading_authorized=false execution_enabled=false\n"
        )
        self.assertEqual(parse_mql5_parity_log(summary_only)["status"], "PASS")

        # Version-aware 40/40 test suite succeeds
        suite_v3 = (
            "AFTS_IFC07_PARITY_SUMMARY pass=40 fail=0 "
            "trading_authorized=false execution_enabled=false\n"
        )
        self.assertEqual(
            parse_mql5_parity_log(suite_v3, expected_min_pass=40)["status"], "PASS"
        )

        # Fail count or tampered safety flag fails
        bad_flag = (
            "AFTS_IFC07_PARITY_SUMMARY pass=38 fail=0 "
            "trading_authorized=true execution_enabled=false\n"
        )
        self.assertEqual(parse_mql5_parity_log(bad_flag)["status"], "FAIL")
        self.assertEqual(
            parse_mql5_parity_log(
                "AFTS_IFC07_PARITY_SUMMARY pass=37 fail=1 "
                "trading_authorized=false execution_enabled=false\n"
            )["status"],
            "FAIL",
        )

        with tempfile.TemporaryDirectory() as tmp:
            log_path = pathlib.Path(tmp) / "experts.log"
            full_pass_lines = "".join(f"[PASS] CHECK_{i} :: ok\n" for i in range(38))
            log_path.write_text(full_pass_lines + summary_only, encoding="utf-8")
            ev = build_parity_evidence(
                log_path=log_path, source_path=parity_mq5, clock=lambda: _NOW
            )
            self.assertEqual(ev["status"], "PASS")
            st, errs = validate_parity_evidence(ev, now_utc=_NOW)
            self.assertEqual(st, "PASS", errs)

    def test_time_sync_and_acl_validators(self) -> None:
        st_ok, _ = validate_time_sync_evidence(
            {
                "source": "time.windows.com,0x9",
                "stratum": 4,
                "offset_seconds": 0.12,
                "last_successful_sync": "2026-12-30T11:55:00Z",
            }
        )
        self.assertEqual(st_ok, "PASS")
        st_cmos, _ = validate_time_sync_evidence(
            {
                "source": "Local CMOS Clock",
                "stratum": 1,
                "offset_seconds": 0.0,
                "last_successful_sync": "2026-12-30T11:55:00Z",
            }
        )
        self.assertEqual(st_cmos, "WARN")
        st_skew, _ = validate_time_sync_evidence(
            {
                "source": "time.windows.com",
                "stratum": 3,
                "offset_seconds": 45.0,
                "last_successful_sync": "2026-12-30T11:55:00Z",
            }
        )
        self.assertEqual(st_skew, "WARN")

        st_acl_ok, _ = validate_acl_evidence(
            {
                "directories": {
                    k: {"status": "PASS", "broad_aces": []}
                    for k in ("logs", "run", "reports", "evidence")
                }
            }
        )
        self.assertEqual(st_acl_ok, "PASS")
        st_acl_bad, _ = validate_acl_evidence(
            {
                "directories": {
                    "logs": {"status": "PASS", "broad_aces": ["Everyone"]},
                    "run": {"status": "PASS", "broad_aces": []},
                    "reports": {"status": "PASS", "broad_aces": []},
                    "evidence": {"status": "PASS", "broad_aces": []},
                }
            }
        )
        self.assertEqual(st_acl_bad, "WARN")

    def test_aggregator_requires_all_validated_real_evidence_for_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            prereq = _write_json(
                root / "prereq.json",
                {
                    "overall_status": "PASS",
                    "checks": [
                        {"check": "dir_acl_restricted", "status": "PASS"},
                        {"check": "windows_clock_sync", "status": "PASS"},
                    ],
                },
            )
            mt5_real_stale = _write_json(
                root / "mt5_stale.json",
                {
                    "run_mode": "REAL_MT5_PROBE",
                    "overall_status": "WARN",
                    "account_binding_mode": "DIGEST_VERIFIED",
                    "trading_authorized": False,
                    "execution_enabled": False,
                    "phase_4_execution": "NOT_AUTHORIZED",
                    "demo_order_permission": False,
                    "live_order_permission": False,
                    "secrets_included": False,
                    "checks": [{"step": 14, "status": "WARN", "source": "STALE"}],
                },
            )
            health = _write_json(root / "health.json", {"overall_status": "PASS"})
            dpapi_ev = _write_json(
                root / "dpapi.json",
                run_dpapi_roundtrip_evidence(
                    protect_fn=lambda b: bytes(x ^ 0x55 for x in b),
                    unprotect_fn=lambda b: bytes(x ^ 0x55 for x in b),
                    available_fn=lambda: True,
                    platform_name="win32",
                    clock=lambda: _NOW,
                ),
            )
            ea_src = root / "ea.mq5"
            ea_log = root / "ea.log"
            ea_ex5 = root / "ea.ex5"
            pa_src = root / "pa.mq5"
            pa_log = root / "pa.log"
            pa_ex5 = root / "pa.ex5"
            for f in (ea_src, pa_src):
                f.write_text("// src\n", encoding="utf-8")
            for f in (ea_log, pa_log):
                f.write_text("Result: 0 errors, 0 warnings\n", encoding="utf-8")
            for f in (ea_ex5, pa_ex5):
                f.write_bytes(b"EX5DATA" * 8)
            comp_ev = _write_json(
                root / "compile.json",
                build_metaeditor_compile_evidence(
                    ea_source=ea_src,
                    ea_log=ea_log,
                    ea_ex5=ea_ex5,
                    parity_source=pa_src,
                    parity_log=pa_log,
                    parity_ex5=pa_ex5,
                    clock=lambda: _NOW,
                ),
            )
            par_log = root / "experts.log"
            par_log.write_text(
                "AFTS_IFC07_PARITY_SUMMARY pass=38 fail=0 "
                "trading_authorized=false execution_enabled=false\n",
                encoding="utf-8",
            )
            par_ev = _write_json(
                root / "parity.json",
                build_parity_evidence(log_path=par_log, clock=lambda: _NOW),
            )

            # Stale quote MUST keep Gate B BLOCKED with WARN preserved
            rep_blocked = aggregate_qualification_report(
                broker_id="ifc_markets",
                expected_server="IFCMarkets-Demo",
                terminal_id="WIN-TERM-01",
                preflight_path=prereq,
                mt5_report_path=mt5_real_stale,
                api_health_path=health,
                dpapi_evidence_path=dpapi_ev,
                compile_evidence_path=comp_ev,
                parity_evidence_path=par_ev,
                now_utc=_NOW,
            )
            self.assertEqual(rep_blocked["gate_b_status"], "BLOCKED")
            self.assertEqual(rep_blocked["results"]["mt5_readonly_15_checks"], "WARN")
            self.assertEqual(rep_blocked["results"]["quote_freshness_open_market"], "WARN")
            self.assertEqual(rep_blocked["expected_login_supplied"], "DIGEST_VERIFIED")

            # Open-market FRESH REAL probe reaches READY_FOR_REVIEW (no raw CLI login!)
            mt5_real_fresh = _write_json(
                root / "mt5_fresh.json",
                {
                    "run_mode": "REAL_MT5_PROBE",
                    "overall_status": "PASS",
                    "account_binding_mode": "DIGEST_VERIFIED",
                    "trading_authorized": False,
                    "execution_enabled": False,
                    "phase_4_execution": "NOT_AUTHORIZED",
                    "demo_order_permission": False,
                    "live_order_permission": False,
                    "secrets_included": False,
                    "checks": [{"step": 14, "status": "PASS", "source": "REAL"}],
                },
            )
            rep_ready = aggregate_qualification_report(
                broker_id="ifc_markets",
                expected_server="IFCMarkets-Demo",
                terminal_id="WIN-TERM-01",
                preflight_path=prereq,
                mt5_report_path=mt5_real_fresh,
                api_health_path=health,
                dpapi_evidence_path=dpapi_ev,
                compile_evidence_path=comp_ev,
                parity_evidence_path=par_ev,
                now_utc=_NOW,
            )
            self.assertEqual(rep_ready["gate_b_status"], "READY_FOR_REVIEW")
            self.assertEqual(rep_ready["expected_login_supplied"], "DIGEST_VERIFIED")


if __name__ == "__main__":
    unittest.main()
