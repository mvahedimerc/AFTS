"""Phase 2 strict READ-ONLY qualification report & Gate B matrix service.

Depends ONLY on Python stdlib and core.broker.models. Never imports database,
infrastructure, fastapi, sqlalchemy, or MetaTrader5. Enforces size limits,
redaction of sensitive login fields, immutable safety invariants, and fail-closed
behavior when no verified qualification report exists on disk.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
from typing import Any, Final

from core.broker.models import ReadinessState, safety_invariants_dict

MAX_REPORT_BYTES: Final[int] = 1_048_576  # 1 MiB
_SENSITIVE_KEY_SUBSTRINGS: Final[tuple[str, ...]] = (
    "password",
    "secret",
    "token",
    "api_key",
    "private_key",
    "hmac_key",
)
_SECTION_HEADING_RE: Final[re.Pattern[str]] = re.compile(r"^##\s+\d+\.\s+(.+?)\s*$")
_DEFAULT_MATRIX_PATH: Final[pathlib.Path] = (
    pathlib.Path(__file__).resolve().parents[2]
    / "docs"
    / "phases"
    / "Phase-02_Gate_B_Qualification_Matrix.md"
)


def redact_login(login: str | None) -> str | None:
    """Mask MT5 account login to ***<last3> so full identifiers never leak."""
    if not login:
        return None
    cleaned = str(login).strip()
    if not cleaned:
        return None
    if cleaned in {"NOT_CONFIGURED", "REDACTED_SUPPLIED", "UNKNOWN"}:
        return cleaned
    if cleaned.startswith("***"):
        return cleaned
    if len(cleaned) <= 3:
        return "***"
    return f"***{cleaned[-3:]}"


def _scrub_report_obj(value: Any) -> Any:
    """Recursively drop secret-bearing keys and mask raw login strings."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            lower_key = key_str.lower()
            if any(tok in lower_key for tok in _SENSITIVE_KEY_SUBSTRINGS):
                cleaned[key_str] = "[REDACTED]"
            elif lower_key in {"login", "account_login", "account_id"} and isinstance(v, str):
                cleaned[key_str] = redact_login(v)
            else:
                cleaned[key_str] = _scrub_report_obj(v)
        return cleaned
    if isinstance(value, list):
        return [_scrub_report_obj(item) for item in value]
    return value


def _validate_safety_flags_if_present(report: dict[str, Any]) -> str | None:
    if report.get("trading_authorized") is True:
        return "Report violates immutable invariant: trading_authorized=true."
    if report.get("execution_enabled") is True:
        return "Report violates immutable invariant: execution_enabled=true."
    if report.get("demo_order_permission") is True:
        return "Report violates immutable invariant: demo_order_permission=true."
    if report.get("live_order_permission") is True:
        return "Report violates immutable invariant: live_order_permission=true."
    phase_4 = report.get("phase_4_execution")
    if phase_4 is not None and phase_4 != "NOT_AUTHORIZED":
        return "Report violates immutable invariant: phase_4_execution!=NOT_AUTHORIZED."
    return None


def _parse_gate_b_markdown(text: str) -> dict[str, Any]:
    """Parse canonical Phase-02_Gate_B_Qualification_Matrix.md cleanly."""
    sections: list[dict[str, Any]] = []
    current_title = "General"
    current_items: list[dict[str, str]] = []
    overall_decision = "BLOCKED"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if "Gate B Decision:" in line:
            for candidate in ("PASS", "FAIL", "BLOCKED", "NOT_VERIFIED"):
                if f"`{candidate}`" in line:
                    overall_decision = candidate
                    break
        heading = _SECTION_HEADING_RE.match(line)
        if heading:
            if current_items:
                sections.append({"title": current_title, "items": current_items})
            current_title = heading.group(1)
            current_items = []
            continue
        if not line.startswith("| `GB-"):
            continue
        parts = [cell.strip() for cell in line.strip("|").split("|")]
        if len(parts) < 3:
            continue
        item_id = parts[0].strip("`")
        requirement = parts[1]
        raw_status = parts[-1]
        match_status = re.search(
            r"\b(PASS|FAIL|WARN|NOT_VERIFIED|BLOCKED|NOT_APPLICABLE)\b", raw_status
        )
        status = match_status.group(1) if match_status else "NOT_VERIFIED"
        evidence = parts[2] if len(parts) >= 4 else ""
        current_items.append(
            {
                "id": item_id,
                "requirement": requirement,
                "evidence": evidence,
                "status": status,
            }
        )
    if current_items:
        sections.append({"title": current_title, "items": current_items})

    counts: dict[str, int] = {
        "PASS": 0,
        "FAIL": 0,
        "WARN": 0,
        "BLOCKED": 0,
        "NOT_VERIFIED": 0,
        "NOT_APPLICABLE": 0,
    }
    for sec in sections:
        for item in sec["items"]:
            st = item["status"]
            if st in counts:
                counts[st] += 1

    return {
        "overall_decision": overall_decision,
        "intended_broker": "IFC Markets",
        "broker_configuration_state": "IFCMarkets-Demo (OWNER_VERIFIED_STALE_QUOTE)",
        "baseline_commit": "0d82d68cef00e4df115fda2752f1be2030e764c2",
        "baseline_ci_run": "23",
        "counts": counts,
        "sections": sections,
    }


def _default_report_dir() -> pathlib.Path | None:
    env_path = os.environ.get("AFTS_QUALIFICATION_REPORT_PATH", "").strip()
    if env_path:
        return pathlib.Path(env_path)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        return pathlib.Path(local_app_data) / "AFTS" / "reports"
    return None


class ReadOnlyQualificationService:
    """Loads redacted qualification reports and canonical Gate B matrix state."""

    def __init__(
        self,
        *,
        report_path: pathlib.Path | None = None,
        matrix_path: pathlib.Path | None = None,
    ) -> None:
        self._report_path = report_path
        self._matrix_path = matrix_path or _DEFAULT_MATRIX_PATH

    def _resolve_latest_file(self) -> pathlib.Path | None:
        target = self._report_path
        if target is None:
            return None
        if target.is_file():
            return target
        if target.is_dir():
            candidates = sorted(
                target.glob("qualification_report_*.json"),
                key=lambda p: p.name,
                reverse=True,
            )
            if candidates:
                return candidates[0]
        return None

    def _load_validated_report(self) -> tuple[int, dict[str, Any]]:
        if self._report_path is None:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.NOT_CONFIGURED.value,
                "error": {
                    "code": "NO_QUALIFICATION_REPORT",
                    "message": (
                        "Qualification report path is not configured "
                        "(set AFTS_QUALIFICATION_REPORT_PATH on Windows host)."
                    ),
                },
                **safety_invariants_dict(),
            }
        latest_file = self._resolve_latest_file()
        if latest_file is None:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.NOT_CONFIGURED.value,
                "error": {
                    "code": "NO_QUALIFICATION_REPORT",
                    "message": "No qualification_report_*.json file found yet.",
                },
                **safety_invariants_dict(),
            }
        try:
            size = latest_file.stat().st_size
        except OSError as exc:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.STORAGE_UNAVAILABLE.value,
                "error": {
                    "code": "REPORT_READ_FAILED",
                    "message": f"Unable to inspect report ({type(exc).__name__}).",
                },
                **safety_invariants_dict(),
            }
        if size > MAX_REPORT_BYTES:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "error": {
                    "code": "REPORT_TOO_LARGE",
                    "message": "Qualification report exceeds 1 MiB safety limit.",
                },
                **safety_invariants_dict(),
            }
        try:
            parsed: Any = json.loads(latest_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "error": {
                    "code": "REPORT_INVALID_JSON",
                    "message": f"Qualification report is invalid ({type(exc).__name__}).",
                },
                **safety_invariants_dict(),
            }
        if not isinstance(parsed, dict):
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "error": {
                    "code": "REPORT_INVALID_SCHEMA",
                    "message": "Qualification report root must be a JSON object.",
                },
                **safety_invariants_dict(),
            }
        violation = _validate_safety_flags_if_present(parsed)
        if violation is not None:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.POLICY_COMPROMISED.value,
                "error": {
                    "code": "REPORT_SAFETY_VIOLATION",
                    "message": violation,
                },
                **safety_invariants_dict(),
            }
        scrubbed = _scrub_report_obj(parsed)
        return 200, {
            "ok": True,
            "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
            "report_filename": latest_file.name,
            "report": scrubbed,
            **safety_invariants_dict(),
        }

    def get_latest_report(self) -> tuple[int, dict[str, Any]]:
        """Return latest redacted qualification report JSON envelope."""
        return self._load_validated_report()

    def get_gate_b_matrix(self) -> tuple[int, dict[str, Any]]:
        """Return canonical structured Gate B qualification matrix."""
        if not self._matrix_path.is_file():
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.STORAGE_UNAVAILABLE.value,
                "error": {
                    "code": "GATE_B_MATRIX_UNAVAILABLE",
                    "message": "Canonical Gate B qualification matrix document not found.",
                },
                **safety_invariants_dict(),
            }
        try:
            text = self._matrix_path.read_text(encoding="utf-8")
        except OSError as exc:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.STORAGE_UNAVAILABLE.value,
                "error": {
                    "code": "GATE_B_MATRIX_READ_FAILED",
                    "message": f"Failed to read Gate B matrix ({type(exc).__name__}).",
                },
                **safety_invariants_dict(),
            }
        matrix = _parse_gate_b_markdown(text)
        return 200, {
            "ok": True,
            "source_document": "docs/phases/Phase-02_Gate_B_Qualification_Matrix.md",
            "matrix": matrix,
            **safety_invariants_dict(),
        }


def build_default_qualification_service() -> ReadOnlyQualificationService:
    """Default read-only qualification service using env/LOCALAPPDATA report dir."""
    return ReadOnlyQualificationService(report_path=_default_report_dir())
