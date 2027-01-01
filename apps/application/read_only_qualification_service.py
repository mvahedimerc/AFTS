"""Phase 2 strict READ-ONLY qualification report & Gate B matrix service.

Depends ONLY on Python stdlib and core.broker. Never imports database,
infrastructure, fastapi, sqlalchemy, or MetaTrader5. Enforces size limits,
JSON Schema validation backed by deploy/windows/qualification_report_schema.json,
redaction of sensitive login/secret fields, immutable safety invariants, and
fail-closed behavior when reports or matrix metadata are missing or invalid.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
from typing import Any, Final

from core.broker.models import ReadinessState, safety_invariants_dict
from core.broker.qualification_schema import (
    DEFAULT_SCHEMA_PATH,
    validate_qualification_report,
)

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
_BASELINE_LINE_PREFIX: Final[str] = "**Authoritative Baseline:**"
_BROKER_LINE_PREFIX: Final[str] = "**Authoritative Real Broker:**"
_DECISION_LINE_PREFIX: Final[str] = "**Gate B Decision:**"
_COMMIT_RE: Final[re.Pattern[str]] = re.compile(r"\bcommit\s+`([0-9a-fA-F]{7,40})`")
_CI_RUN_RE: Final[re.Pattern[str]] = re.compile(r"\bRun\s+#(\d+)\b")
_CI_RUN_ID_RE: Final[re.Pattern[str]] = re.compile(r"\bID\s+(\d+)\b")
_CI_CONCLUSION_RE: Final[re.Pattern[str]] = re.compile(
    r"`(SUCCESS|FAILURE|CANCELLED|SKIPPED)`"
)
_BROKER_NAME_RE: Final[re.Pattern[str]] = re.compile(
    r"^\*\*Authoritative Real Broker:\*\*\s*(?:\*\*`([^`]+)`\*\*|`([^`]+)`)"
)
_BROKER_ID_RE: Final[re.Pattern[str]] = re.compile(r"\bbroker_id=([A-Za-z0-9._-]+)")
_BROKER_SERVER_RE: Final[re.Pattern[str]] = re.compile(
    r"\bserver\s+(?:\*\*`([^`]+)`\*\*|`([^`]+)`)"
)
_ACCOUNT_TYPE_RE: Final[re.Pattern[str]] = re.compile(
    r"\baccount type\s+(?:\*\*`([^`]+)`\*\*|`([^`]+)`)"
)
_DECISION_VALUE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\*\*Gate B Decision:\*\*\s*(?:\*\*`([A-Z_]+)`\*\*|`([A-Z_]+)`)"
)
_VALID_DECISIONS: Final[frozenset[str]] = frozenset(
    {"PASS", "FAIL", "BLOCKED", "NOT_VERIFIED"}
)
_VALID_ROW_STATUSES: Final[tuple[str, ...]] = (
    "PASS",
    "FAIL",
    "WARN",
    "NOT_VERIFIED",
    "BLOCKED",
    "NOT_APPLICABLE",
)
_ROW_STATUS_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(PASS|FAIL|WARN|NOT_VERIFIED|BLOCKED|NOT_APPLICABLE)\b"
)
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


def _first_unique_match(
    pattern: re.Pattern[str],
    line: str,
    *,
    field_name: str,
    integrity_errors: list[str],
    required: bool = True,
    lowercase: bool = False,
) -> str | None:
    matches: list[str] = []
    for match in pattern.finditer(line):
        value = next((g for g in match.groups() if g is not None), "")
        cleaned = value.strip()
        if lowercase:
            cleaned = cleaned.lower()
        if cleaned and cleaned not in matches:
            matches.append(cleaned)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        integrity_errors.append(
            f"Ambiguous {field_name} in Gate B matrix: multiple conflicting values found."
        )
        return None
    if required:
        integrity_errors.append(f"Missing required {field_name} in Gate B matrix.")
    return None


def _parse_gate_b_markdown(text: str) -> dict[str, Any]:
    """Parse canonical Phase-02_Gate_B_Qualification_Matrix.md dynamically.

    Never invents baseline commit, CI run, broker identity, or overall decision
    when required metadata is missing or ambiguous; reports structured
    ``integrity_errors`` and sets invalid fields to ``None``.
    """
    sections: list[dict[str, Any]] = []
    current_title = "General"
    current_items: list[dict[str, str]] = []
    integrity_errors: list[str] = []

    baseline_lines: list[str] = []
    broker_lines: list[str] = []
    decision_lines: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith(_BASELINE_LINE_PREFIX):
            baseline_lines.append(line)
        elif line.startswith(_BROKER_LINE_PREFIX):
            broker_lines.append(line)
        elif line.startswith(_DECISION_LINE_PREFIX):
            decision_lines.append(line)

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
            integrity_errors.append(
                f"Malformed Gate B matrix row with {len(parts)} column(s)."
            )
            continue
        item_id = parts[0].strip("`")
        requirement = parts[1]
        raw_status = parts[-1]
        status_matches = _ROW_STATUS_RE.findall(raw_status)
        unique_statuses = list(dict.fromkeys(status_matches))
        if len(unique_statuses) == 1:
            status = unique_statuses[0]
        elif len(unique_statuses) > 1:
            status = "NOT_VERIFIED"
            integrity_errors.append(
                f"Ambiguous status in Gate B row '{item_id}'."
            )
        else:
            status = "NOT_VERIFIED"
            integrity_errors.append(
                f"Missing valid status in Gate B row '{item_id}'."
            )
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

    # Authoritative baseline metadata
    baseline_commit: str | None = None
    baseline_ci_run: str | None = None
    baseline_ci_run_id: str | None = None
    baseline_ci_conclusion: str | None = None
    if len(baseline_lines) == 1:
        b_line = baseline_lines[0]
        baseline_commit = _first_unique_match(
            _COMMIT_RE,
            b_line,
            field_name="baseline_commit",
            integrity_errors=integrity_errors,
            lowercase=True,
        )
        baseline_ci_run = _first_unique_match(
            _CI_RUN_RE,
            b_line,
            field_name="baseline_ci_run",
            integrity_errors=integrity_errors,
        )
        baseline_ci_run_id = _first_unique_match(
            _CI_RUN_ID_RE,
            b_line,
            field_name="baseline_ci_run_id",
            integrity_errors=integrity_errors,
            required=False,
        )
        baseline_ci_conclusion = _first_unique_match(
            _CI_CONCLUSION_RE,
            b_line,
            field_name="baseline_ci_conclusion",
            integrity_errors=integrity_errors,
            required=False,
        )
    elif len(baseline_lines) > 1:
        integrity_errors.append(
            "Ambiguous authoritative baseline: multiple baseline lines found."
        )
    else:
        integrity_errors.append(
            "Missing required Authoritative Baseline line in Gate B matrix."
        )

    # Authoritative broker metadata
    intended_broker: str | None = None
    broker_id: str | None = None
    broker_server: str | None = None
    account_type: str | None = None
    if len(broker_lines) == 1:
        br_line = broker_lines[0]
        intended_broker = _first_unique_match(
            _BROKER_NAME_RE,
            br_line,
            field_name="intended_broker",
            integrity_errors=integrity_errors,
        )
        broker_id = _first_unique_match(
            _BROKER_ID_RE,
            br_line,
            field_name="broker_id",
            integrity_errors=integrity_errors,
        )
        broker_server = _first_unique_match(
            _BROKER_SERVER_RE,
            br_line,
            field_name="broker_server",
            integrity_errors=integrity_errors,
        )
        account_type = _first_unique_match(
            _ACCOUNT_TYPE_RE,
            br_line,
            field_name="account_type",
            integrity_errors=integrity_errors,
            required=False,
        )
    elif len(broker_lines) > 1:
        integrity_errors.append(
            "Ambiguous authoritative broker: multiple broker lines found."
        )
    else:
        integrity_errors.append(
            "Missing required Authoritative Real Broker line in Gate B matrix."
        )

    # Gate B decision metadata
    overall_decision: str | None = None
    if len(decision_lines) == 1:
        raw_dec = _first_unique_match(
            _DECISION_VALUE_RE,
            decision_lines[0],
            field_name="overall_decision",
            integrity_errors=integrity_errors,
        )
        if raw_dec is not None:
            if raw_dec in _VALID_DECISIONS:
                overall_decision = raw_dec
            else:
                integrity_errors.append(
                    f"Invalid Gate B decision value '{raw_dec}'."
                )
    elif len(decision_lines) > 1:
        integrity_errors.append(
            "Ambiguous Gate B Decision: multiple decision lines found."
        )
    else:
        integrity_errors.append(
            "Missing required Gate B Decision line in Gate B matrix."
        )

    counts: dict[str, int] = {status: 0 for status in _VALID_ROW_STATUSES}
    for sec in sections:
        for item in sec["items"]:
            st = item["status"]
            if st in counts:
                counts[st] += 1

    if sum(counts.values()) == 0:
        integrity_errors.append("Gate B matrix contains zero parseable GB-* rows.")

    broker_configuration_state: str | None = None
    if broker_server is not None and account_type is not None:
        broker_configuration_state = f"{broker_server} ({account_type})"
    elif broker_server is not None:
        broker_configuration_state = broker_server

    return {
        "overall_decision": overall_decision,
        "intended_broker": intended_broker,
        "broker_id": broker_id,
        "broker_server": broker_server,
        "account_type": account_type,
        "broker_configuration_state": broker_configuration_state,
        "baseline_commit": baseline_commit,
        "baseline_ci_run": baseline_ci_run,
        "baseline_ci_run_id": baseline_ci_run_id,
        "baseline_ci_conclusion": baseline_ci_conclusion,
        "counts": counts,
        "sections": sections,
        "data_integrity_ok": len(integrity_errors) == 0,
        "integrity_errors": integrity_errors,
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
        schema_path: pathlib.Path | None = None,
    ) -> None:
        self._report_path = report_path
        self._matrix_path = matrix_path or _DEFAULT_MATRIX_PATH
        self._schema_path = schema_path or DEFAULT_SCHEMA_PATH

    def _resolve_candidates(self) -> tuple[pathlib.Path | None, int]:
        """Return (newest_candidate, older_candidate_count) deterministically."""
        target = self._report_path
        if target is None:
            return None, 0
        if target.is_file():
            return target, 0
        if target.is_dir():
            candidates = sorted(
                (p for p in target.glob("qualification_report_*.json") if p.is_file()),
                key=lambda p: p.name,
                reverse=True,
            )
            if candidates:
                return candidates[0], len(candidates) - 1
        return None, 0

    def _error_payload(
        self,
        *,
        readiness_state: ReadinessState,
        code: str,
        message: str,
        report_filename: str | None = None,
        older_reports_count: int = 0,
        validation_errors: tuple[str, ...] | list[str] = (),
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "ok": False,
            "readiness_state": readiness_state.value,
            "error": {
                "code": code,
                "message": message,
            },
            **safety_invariants_dict(),
        }
        if report_filename is not None:
            payload["report_filename"] = report_filename
        if older_reports_count > 0:
            payload["superseded_older_reports_count"] = older_reports_count
        if validation_errors:
            payload["validation_errors"] = list(validation_errors)
        return payload

    def _load_validated_report(self) -> tuple[int, dict[str, Any]]:
        if self._report_path is None:
            return 503, self._error_payload(
                readiness_state=ReadinessState.NOT_CONFIGURED,
                code="NO_QUALIFICATION_REPORT",
                message=(
                    "Qualification report path is not configured "
                    "(set AFTS_QUALIFICATION_REPORT_PATH on Windows host)."
                ),
            )
        latest_file, older_count = self._resolve_candidates()
        if latest_file is None:
            return 503, self._error_payload(
                readiness_state=ReadinessState.NOT_CONFIGURED,
                code="NO_QUALIFICATION_REPORT",
                message="No qualification_report_*.json file found yet.",
            )
        try:
            size = latest_file.stat().st_size
        except OSError as exc:
            return 503, self._error_payload(
                readiness_state=ReadinessState.STORAGE_UNAVAILABLE,
                code="REPORT_READ_FAILED",
                message=f"Unable to inspect report ({type(exc).__name__}).",
                report_filename=latest_file.name,
                older_reports_count=older_count,
            )
        if size > MAX_REPORT_BYTES:
            return 503, self._error_payload(
                readiness_state=ReadinessState.ERROR,
                code="REPORT_TOO_LARGE",
                message="Qualification report exceeds 1 MiB safety limit.",
                report_filename=latest_file.name,
                older_reports_count=older_count,
            )
        try:
            parsed: Any = json.loads(latest_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return 503, self._error_payload(
                readiness_state=ReadinessState.ERROR,
                code="REPORT_INVALID_JSON",
                message=f"Qualification report is invalid ({type(exc).__name__}).",
                report_filename=latest_file.name,
                older_reports_count=older_count,
            )
        if not isinstance(parsed, dict):
            return 503, self._error_payload(
                readiness_state=ReadinessState.ERROR,
                code="REPORT_INVALID_SCHEMA",
                message="Qualification report root must be a JSON object.",
                report_filename=latest_file.name,
                older_reports_count=older_count,
            )
        try:
            validation = validate_qualification_report(
                parsed, schema_path=self._schema_path
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            return 503, self._error_payload(
                readiness_state=ReadinessState.STORAGE_UNAVAILABLE,
                code="QUALIFICATION_SCHEMA_UNAVAILABLE",
                message=(
                    f"Unable to load qualification report schema ({type(exc).__name__})."
                ),
                report_filename=latest_file.name,
                older_reports_count=older_count,
            )
        if validation.safety_violations:
            return 503, self._error_payload(
                readiness_state=ReadinessState.POLICY_COMPROMISED,
                code="REPORT_SAFETY_VIOLATION",
                message=validation.safety_violations[0],
                report_filename=latest_file.name,
                older_reports_count=older_count,
                validation_errors=validation.all_errors,
            )
        if validation.schema_errors or validation.contradictions:
            all_errs = validation.schema_errors + validation.contradictions
            code = (
                "REPORT_CONTRADICTORY"
                if validation.contradictions and not validation.schema_errors
                else "REPORT_INVALID_SCHEMA"
            )
            return 503, self._error_payload(
                readiness_state=ReadinessState.ERROR,
                code=code,
                message=all_errs[0],
                report_filename=latest_file.name,
                older_reports_count=older_count,
                validation_errors=all_errs,
            )
        scrubbed = _scrub_report_obj(parsed)
        return 200, {
            "ok": True,
            "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
            "report_filename": latest_file.name,
            "schema_valid": True,
            "status_counts": validation.status_counts,
            "blockers": list(validation.blockers),
            "failed_results": list(validation.failed_results),
            "windows_evidence_required": list(validation.windows_evidence_required),
            "report": scrubbed,
            **safety_invariants_dict(),
        }

    def get_latest_report(self) -> tuple[int, dict[str, Any]]:
        """Return latest validated, redacted qualification report JSON envelope."""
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
        if not matrix["data_integrity_ok"]:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "source_document": "docs/phases/Phase-02_Gate_B_Qualification_Matrix.md",
                "error": {
                    "code": "GATE_B_MATRIX_INVALID",
                    "message": matrix["integrity_errors"][0],
                },
                "matrix": matrix,
                **safety_invariants_dict(),
            }
        return 200, {
            "ok": True,
            "source_document": "docs/phases/Phase-02_Gate_B_Qualification_Matrix.md",
            "matrix": matrix,
            **safety_invariants_dict(),
        }

    def get_status_summary(self) -> dict[str, Any]:
        """Return lightweight qualification availability summary for GET /v1/status."""
        rep_code, rep_body = self.get_latest_report()
        if rep_code == 200:
            rep_status = "AVAILABLE"
            rep_err_code: str | None = None
        else:
            err_obj = rep_body.get("error")
            rep_err_code = (
                str(err_obj.get("code"))
                if isinstance(err_obj, dict) and err_obj.get("code") is not None
                else "UNKNOWN"
            )
            if rep_err_code == "NO_QUALIFICATION_REPORT":
                rep_status = "NOT_CONFIGURED"
            elif rep_err_code == "REPORT_SAFETY_VIOLATION":
                rep_status = "SAFETY_VIOLATION"
            elif rep_body.get("readiness_state") == ReadinessState.STORAGE_UNAVAILABLE.value:
                rep_status = "STORAGE_UNAVAILABLE"
            else:
                rep_status = "INVALID"

        mat_code, mat_body = self.get_gate_b_matrix()
        matrix_obj = mat_body.get("matrix")
        if mat_code == 200 and isinstance(matrix_obj, dict):
            gate_b_decision = matrix_obj.get("overall_decision")
            gate_b_integrity_ok = bool(matrix_obj.get("data_integrity_ok", False))
        elif isinstance(matrix_obj, dict):
            gate_b_decision = "INVALID"
            gate_b_integrity_ok = False
        else:
            gate_b_decision = "UNAVAILABLE"
            gate_b_integrity_ok = False

        return {
            "report_available": rep_code == 200,
            "report_status": rep_status,
            "report_filename": rep_body.get("report_filename"),
            "report_error_code": rep_err_code,
            "gate_b_decision": gate_b_decision,
            "gate_b_data_integrity_ok": gate_b_integrity_ok,
        }


def build_default_qualification_service() -> ReadOnlyQualificationService:
    """Default read-only qualification service using env/LOCALAPPDATA report dir."""
    return ReadOnlyQualificationService(report_path=_default_report_dir())
