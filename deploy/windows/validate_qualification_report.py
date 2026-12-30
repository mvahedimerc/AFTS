"""AFTS Phase 2 — Offline Gate B Qualification Report Validator (zero external deps).

Validates exported JSON qualification artifacts against
`deploy/windows/qualification_report_schema.json` and cross-checks optional
15-check MT5 verification reports for:
- Exact required keys & zero unexpected extra keys
- Immutable Phase 2 safety invariants (`trading_authorized=false`, etc.)
- `secrets_included=false` and zero leaked raw login strings
- No mixing of `SIMULATED` and `REAL` sources
- Valid 64-char hex `broker_profile_sha256` when present
- Honest Gate B verdict (`READY_FOR_GATE_B_SIGN_OFF` | `BLOCKED` | `FAIL`)

Usage:
  python -m deploy.windows.validate_qualification_report \\
      --qual-report qualification_report.json \\
      [--mt5-report mt5_readonly_verification_report.json] \\
      [--forbidden-login 123456]
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Final

REQUIRED_QUAL_KEYS: Final[frozenset[str]] = frozenset(
    {
        "schema_version",
        "timestamp_utc",
        "intended_broker",
        "broker_id_supplied",
        "expected_server_supplied",
        "expected_login_supplied",
        "terminal_id_supplied",
        "symbol_checked",
        "trading_authorized",
        "execution_enabled",
        "phase_4_execution",
        "demo_order_permission",
        "live_order_permission",
        "secrets_included",
        "results",
        "artifacts",
        "gate_b_status",
    }
)

REQUIRED_RESULT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "preflight",
        "mt5_readonly_15_checks",
        "api_loopback_health",
        "metaeditor_mql5_compile",
        "mql5_runtime_ifc07_parity",
    }
)

OPTIONAL_WINDOWS_RESULT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "dpapi_roundtrip",
        "windows_acl_validation",
        "time_sync",
        "quote_freshness_open_market",
    }
)

ALLOWED_RESULT_KEYS: Final[frozenset[str]] = (
    REQUIRED_RESULT_KEYS | OPTIONAL_WINDOWS_RESULT_KEYS
)

REQUIRED_ARTIFACT_KEYS: Final[frozenset[str]] = frozenset(
    {"preflight_report", "mt5_verification_report", "api_health_report"}
)

ALLOWED_RESULT_VALUES: Final[frozenset[str]] = frozenset(
    {"PASS", "FAIL", "WARN", "NOT_VERIFIED", "BLOCKED", "NOT_APPLICABLE"}
)
ALLOWED_GATE_B_VALUES: Final[frozenset[str]] = frozenset(
    {"BLOCKED", "FAIL", "READY_FOR_REVIEW"}
)
ALLOWED_SOURCE_LABELS: Final[frozenset[str]] = frozenset(
    {"REAL", "SIMULATED", "UNKNOWN", "STALE", "INVALID"}
)
_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")


def _validate_safety_flags(doc: dict[str, object], errors: list[str], prefix: str) -> None:
    if doc.get("trading_authorized") is not False:
        errors.append(f"{prefix}: trading_authorized must be strictly false")
    if doc.get("execution_enabled") is not False:
        errors.append(f"{prefix}: execution_enabled must be strictly false")
    if doc.get("phase_4_execution") != "NOT_AUTHORIZED":
        errors.append(f"{prefix}: phase_4_execution must be 'NOT_AUTHORIZED'")
    if doc.get("demo_order_permission") is not False:
        errors.append(f"{prefix}: demo_order_permission must be strictly false")
    if doc.get("live_order_permission") is not False:
        errors.append(f"{prefix}: live_order_permission must be strictly false")
    if doc.get("secrets_included") is not False:
        errors.append(f"{prefix}: secrets_included must be strictly false")


def validate_qualification_bundle(
    qual_doc: dict[str, object],
    mt5_doc: dict[str, object] | None = None,
    *,
    forbidden_login: str | None = None,
) -> dict[str, object]:
    """Validate consolidated qualification report and optional MT5 15-check report."""
    errors: list[str] = []
    blockers: list[str] = []

    qual_keys = set(qual_doc.keys())
    missing_qual = sorted(REQUIRED_QUAL_KEYS - qual_keys)
    extra_qual = sorted(qual_keys - REQUIRED_QUAL_KEYS)
    if missing_qual:
        errors.append(f"qual: missing required keys: {missing_qual}")
    if extra_qual:
        errors.append(f"qual: unexpected extra keys: {extra_qual}")

    if qual_doc.get("schema_version") != "1.0.0":
        errors.append("qual: schema_version must equal '1.0.0'")
    ts = qual_doc.get("timestamp_utc")
    if not isinstance(ts, str) or len(ts) < 20:
        errors.append("qual: timestamp_utc must be an RFC-3339 string >= 20 chars")
    if qual_doc.get("expected_login_supplied") not in {
        "REDACTED_SUPPLIED",
        "DIGEST_VERIFIED",
        "NOT_CONFIGURED",
    }:
        errors.append(
            "qual: expected_login_supplied must be 'REDACTED_SUPPLIED', "
            "'DIGEST_VERIFIED', or 'NOT_CONFIGURED'"
        )
    if qual_doc.get("gate_b_status") not in ALLOWED_GATE_B_VALUES:
        errors.append("qual: invalid gate_b_status value")

    _validate_safety_flags(qual_doc, errors, "qual")

    status_counts: dict[str, int] = {
        "PASS": 0,
        "FAIL": 0,
        "WARN": 0,
        "NOT_VERIFIED": 0,
        "BLOCKED": 0,
        "NOT_APPLICABLE": 0,
    }
    windows_evidence_required: list[str] = []

    results_obj = qual_doc.get("results")
    if not isinstance(results_obj, dict):
        errors.append("qual: results must be an object")
    else:
        r_keys = set(results_obj.keys())
        missing_res = sorted(REQUIRED_RESULT_KEYS - r_keys)
        extra_res = sorted(r_keys - ALLOWED_RESULT_KEYS)
        if missing_res:
            errors.append(f"qual.results: missing required keys: {missing_res}")
        if extra_res:
            errors.append(f"qual.results: unexpected extra keys: {extra_res}")
        for key in sorted(r_keys & ALLOWED_RESULT_KEYS):
            val = results_obj.get(key)
            if not isinstance(val, str) or val not in ALLOWED_RESULT_VALUES:
                errors.append(f"qual.results.{key}: invalid value '{val}'")
                continue
            status_counts[val] += 1
            if val == "FAIL":
                errors.append(f"qual.results.{key}: reported FAIL")
            elif val in {"WARN", "NOT_VERIFIED", "BLOCKED"}:
                blockers.append(f"qual.results.{key} is {val}")
                if key in OPTIONAL_WINDOWS_RESULT_KEYS or key in {
                    "metaeditor_mql5_compile",
                    "mql5_runtime_ifc07_parity",
                }:
                    windows_evidence_required.append(f"{key}:{val}")
        for win_key in sorted(OPTIONAL_WINDOWS_RESULT_KEYS - r_keys):
            windows_evidence_required.append(f"{win_key}:MISSING_NOT_VERIFIED")

    artifacts_obj = qual_doc.get("artifacts")
    if not isinstance(artifacts_obj, dict):
        errors.append("qual: artifacts must be an object")
    else:
        a_keys = set(artifacts_obj.keys())
        if a_keys != REQUIRED_ARTIFACT_KEYS:
            errors.append(
                "qual.artifacts: key mismatch; expected "
                f"{sorted(REQUIRED_ARTIFACT_KEYS)}, got {sorted(a_keys)}"
            )
        for req_str in ("preflight_report", "mt5_verification_report"):
            if not isinstance(artifacts_obj.get(req_str), str):
                errors.append(f"qual.artifacts.{req_str}: must be a string")
        api_rep = artifacts_obj.get("api_health_report")
        if api_rep is not None and not isinstance(api_rep, str):
            errors.append("qual.artifacts.api_health_report: must be string or null")

    if qual_doc.get("broker_id_supplied") == "NOT_CONFIGURED":
        blockers.append("broker_id_supplied is NOT_CONFIGURED")
    if qual_doc.get("expected_server_supplied") == "NOT_CONFIGURED":
        blockers.append("expected_server_supplied is NOT_CONFIGURED")
    if qual_doc.get("expected_login_supplied") == "NOT_CONFIGURED":
        blockers.append("expected_login_supplied is NOT_CONFIGURED")
    if qual_doc.get("terminal_id_supplied") == "NOT_CONFIGURED":
        blockers.append("terminal_id_supplied is NOT_CONFIGURED")

    if forbidden_login:
        qual_text = json.dumps(qual_doc)
        if forbidden_login in qual_text:
            errors.append("qual: raw forbidden login string leaked into report")

    if mt5_doc is not None:
        _validate_safety_flags(mt5_doc, errors, "mt5")
        if mt5_doc.get("schema_version") != "1.0.0":
            errors.append("mt5: schema_version must equal '1.0.0'")
        if mt5_doc.get("mixed_sources_allowed") is not False:
            errors.append("mt5: mixed_sources_allowed must be strictly false")

        run_mode = mt5_doc.get("run_mode")
        if run_mode == "SIMULATED":
            blockers.append("mt5.run_mode is SIMULATED (cannot satisfy Gate B real MT5 check)")
        elif run_mode != "REAL_MT5_PROBE":
            errors.append(f"mt5: unexpected run_mode '{run_mode}'")

        sha = mt5_doc.get("broker_profile_sha256")
        if sha is not None and (not isinstance(sha, str) or not _SHA256_RE.match(sha)):
            errors.append("mt5: broker_profile_sha256 must be 64 lowercase hex chars or null")

        checks_obj = mt5_doc.get("checks")
        if not isinstance(checks_obj, list):
            errors.append("mt5: checks must be a list")
        else:
            seen_steps: list[int] = []
            seen_sources: set[str] = set()
            for entry in checks_obj:
                if not isinstance(entry, dict):
                    errors.append("mt5.checks: entry must be an object")
                    continue
                step = entry.get("step")
                if not isinstance(step, int) or isinstance(step, bool):
                    errors.append("mt5.checks: step must be an int")
                else:
                    seen_steps.append(step)
                src = entry.get("source")
                if not isinstance(src, str) or src not in ALLOWED_SOURCE_LABELS:
                    errors.append(f"mt5.checks[{step}]: invalid source '{src}'")
                else:
                    seen_sources.add(src)
                st = entry.get("status")
                if st not in {"PASS", "FAIL", "WARN"}:
                    errors.append(f"mt5.checks[{step}]: invalid status '{st}'")
                elif st == "FAIL":
                    errors.append(f"mt5.checks[{step}]: failed ({entry.get('name')})")
                elif st == "WARN":
                    blockers.append(f"mt5.checks[{step}] ({entry.get('name')}) is WARN")

            if sorted(seen_steps) != list(range(1, 16)):
                errors.append(
                    f"mt5.checks: expected contiguous steps 1..15, got {sorted(seen_steps)}"
                )
            if "SIMULATED" in seen_sources and "REAL" in seen_sources:
                errors.append("mt5.checks: mixed SIMULATED and REAL sources forbidden")

        if forbidden_login:
            mt5_text = json.dumps(mt5_doc)
            if forbidden_login in mt5_text:
                errors.append("mt5: raw forbidden login string leaked into report")

    if errors:
        verdict = "FAIL"
    elif blockers:
        verdict = "BLOCKED"
    else:
        verdict = "READY_FOR_GATE_B_SIGN_OFF"

    return {
        "valid_schema": len(errors) == 0,
        "verdict": verdict,
        "errors": errors,
        "blockers": blockers,
        "status_counts": status_counts,
        "windows_evidence_required": windows_evidence_required,
        "trading_authorized": False,
        "execution_enabled": False,
        "phase_4_execution": "NOT_AUTHORIZED",
        "demo_order_permission": False,
        "live_order_permission": False,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate AFTS Phase 2 Gate B qualification JSON artifacts."
    )
    parser.add_argument("--qual-report", required=True)
    parser.add_argument("--mt5-report", default=None)
    parser.add_argument(
        "--forbidden-login-env",
        default="AFTS_FORBIDDEN_LOGIN",
        help="Optional env var name holding login to scan for leaks (avoids CLI arg).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    import os

    args = _parse_args(argv)
    qual_raw = json.loads(pathlib.Path(args.qual_report).read_text(encoding="utf-8"))
    if not isinstance(qual_raw, dict):
        raise SystemExit("qual-report root must be a JSON object")
    mt5_raw: dict[str, object] | None = None
    if args.mt5_report:
        loaded = json.loads(pathlib.Path(args.mt5_report).read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise SystemExit("mt5-report root must be a JSON object")
        mt5_raw = loaded
    forbidden_val = os.environ.get(args.forbidden_login_env) if args.forbidden_login_env else None
    summary = validate_qualification_bundle(
        qual_raw, mt5_raw, forbidden_login=(forbidden_val or None)
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if summary["verdict"] == "READY_FOR_GATE_B_SIGN_OFF" else 1


if __name__ == "__main__":
    sys.exit(main())
