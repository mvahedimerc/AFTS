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

from core.broker.qualification_schema import validate_qualification_report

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
    qual_result = validate_qualification_report(qual_doc)
    errors: list[str] = list(qual_result.all_errors)
    blockers: list[str] = list(qual_result.blockers)
    status_counts: dict[str, int] = dict(qual_result.status_counts)
    windows_evidence_required: list[str] = list(qual_result.windows_evidence_required)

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
