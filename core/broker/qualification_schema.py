"""Shared stdlib-only validator backed by deploy/windows/qualification_report_schema.json.

Single source of truth for Phase 2 qualification report validation across both
the FastAPI application service (``apps.application``) and the offline CLI
validator (``deploy.windows.validate_qualification_report``).

Depends exclusively on the Python standard library so it remains usable in
stdlib-only environments and satisfies ADR-0009 layering rules.
"""

from __future__ import annotations

import json
import pathlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

DEFAULT_SCHEMA_PATH: Final[pathlib.Path] = (
    pathlib.Path(__file__).resolve().parents[2]
    / "deploy"
    / "windows"
    / "qualification_report_schema.json"
)

_SAFETY_INVARIANT_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "trading_authorized",
        "execution_enabled",
        "demo_order_permission",
        "live_order_permission",
        "secrets_included",
        "phase_4_execution",
    }
)
_RFC3339_UTC_RE: Final[re.Pattern[str]] = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$"
)
_BLOCKING_RESULT_STATUSES: Final[frozenset[str]] = frozenset(
    {"WARN", "NOT_VERIFIED", "BLOCKED"}
)
_BINDING_KEYS: Final[tuple[str, ...]] = (
    "broker_id_supplied",
    "expected_server_supplied",
    "expected_login_supplied",
    "terminal_id_supplied",
)


@dataclass(frozen=True, slots=True)
class QualificationValidationResult:
    """Structured result of validating a qualification report against JSON Schema."""

    schema_errors: tuple[str, ...]
    safety_violations: tuple[str, ...]
    contradictions: tuple[str, ...]
    blockers: tuple[str, ...]
    status_counts: dict[str, int]
    windows_evidence_required: tuple[str, ...]
    failed_results: tuple[str, ...] = ()

    @property
    def valid_schema(self) -> bool:
        return (
            not self.schema_errors
            and not self.safety_violations
            and not self.contradictions
            and not self.failed_results
        )

    @property
    def all_errors(self) -> tuple[str, ...]:
        return (
            self.schema_errors
            + self.safety_violations
            + self.contradictions
            + self.failed_results
        )


def load_qualification_schema(
    schema_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Load the authoritative qualification report JSON Schema document."""
    target = schema_path or DEFAULT_SCHEMA_PATH
    loaded: Any = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("Qualification report JSON Schema root must be an object.")
    return loaded


def _exact_equals(actual: object, expected: object) -> bool:
    """Compare JSON values strictly without Python bool/int coercion (0 != False)."""
    return type(actual) is type(expected) and actual == expected


def _is_safety_invariant_field(field_name: object) -> bool:
    """Return True when field_name names an immutable Phase 2 safety invariant."""
    return isinstance(field_name, str) and field_name in _SAFETY_INVARIANT_FIELDS


def _matches_json_type(value: object, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "null":
        return value is None
    return False


def _validate_node(
    value: object,
    schema: dict[str, Any],
    path: str,
    errors: list[str],
    *,
    is_safety_key: bool = False,
    safety_violations: list[str] | None = None,
) -> None:
    target_list = (
        safety_violations if is_safety_key and safety_violations is not None else errors
    )

    if "const" in schema:
        expected_const = schema["const"]
        if not _exact_equals(value, expected_const):
            target_list.append(
                f"{path}: must be strictly {expected_const!r} "
                f"(got type {type(value).__name__})"
            )
            return

    if "enum" in schema:
        allowed = schema["enum"]
        if not isinstance(allowed, list) or not any(
            _exact_equals(value, opt) for opt in allowed
        ):
            target_list.append(f"{path}: value does not match allowed enum")
            return

    if "type" in schema:
        expected_types = schema["type"]
        if isinstance(expected_types, str):
            type_list = [expected_types]
        elif isinstance(expected_types, list):
            type_list = [str(t) for t in expected_types]
        else:
            errors.append(f"{path}: invalid schema type specification")
            return
        if not any(_matches_json_type(value, t) for t in type_list):
            target_list.append(
                f"{path}: expected type {'|'.join(type_list)}, "
                f"got {type(value).__name__}"
            )
            return

    if isinstance(value, str) and "minLength" in schema:
        min_len = int(schema["minLength"])
        if len(value) < min_len:
            target_list.append(f"{path}: string length must be >= {min_len}")

    if isinstance(value, dict):
        props = schema.get("properties", {})
        if not isinstance(props, dict):
            props = {}
        required = schema.get("required", [])
        if isinstance(required, list):
            for req_name in required:
                if req_name not in value:
                    msg = f"{path}: missing required key '{req_name}'"
                    if (
                        _is_safety_invariant_field(req_name)
                        and safety_violations is not None
                    ):
                        safety_violations.append(msg)
                    else:
                        errors.append(msg)
        if schema.get("additionalProperties") is False:
            extra_keys = sorted(str(k) for k in value if k not in props)
            if extra_keys:
                errors.append(f"{path}: unexpected extra keys: {extra_keys}")
        for field_name, sub_schema in props.items():
            if field_name not in value or not isinstance(sub_schema, dict):
                continue
            child_is_safety = (
                path == "qual" and _is_safety_invariant_field(field_name)
            )
            _validate_node(
                value[field_name],
                sub_schema,
                f"{path}.{field_name}",
                errors,
                is_safety_key=child_is_safety,
                safety_violations=safety_violations,
            )


def _is_valid_rfc3339_utc(raw: str) -> bool:
    if not _RFC3339_UTC_RE.fullmatch(raw):
        return False
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() == UTC.utcoffset(parsed)


def _extract_result_enums(schema: dict[str, Any]) -> tuple[str, ...]:
    props = schema.get("properties", {})
    results_schema = props.get("results", {}) if isinstance(props, dict) else {}
    res_props = (
        results_schema.get("properties", {})
        if isinstance(results_schema, dict)
        else {}
    )
    if isinstance(res_props, dict):
        for sub in res_props.values():
            if isinstance(sub, dict) and isinstance(sub.get("enum"), list):
                return tuple(str(x) for x in sub["enum"])
    return ("PASS", "FAIL", "WARN", "NOT_VERIFIED", "BLOCKED", "NOT_APPLICABLE")


def _extract_optional_result_keys(schema: dict[str, Any]) -> frozenset[str]:
    props = schema.get("properties", {})
    results_schema = props.get("results", {}) if isinstance(props, dict) else {}
    if not isinstance(results_schema, dict):
        return frozenset()
    req = set(results_schema.get("required", []))
    all_props = set(results_schema.get("properties", {}).keys())
    return frozenset(all_props - req)


def validate_qualification_report(
    qual_doc: dict[str, Any],
    *,
    schema_path: pathlib.Path | None = None,
    schema: dict[str, Any] | None = None,
) -> QualificationValidationResult:
    """Validate a qualification report dict against the canonical JSON Schema.

    Never echoes sensitive field values in error messages — only field names,
    expected types, and structural diagnostics.
    """
    active_schema = schema if schema is not None else load_qualification_schema(schema_path)
    schema_errors: list[str] = []
    safety_violations: list[str] = []
    contradictions: list[str] = []
    failed_results: list[str] = []
    blockers: list[str] = []
    windows_evidence_required: list[str] = []

    _validate_node(
        qual_doc,
        active_schema,
        "qual",
        schema_errors,
        safety_violations=safety_violations,
    )

    ts = qual_doc.get("timestamp_utc")
    if isinstance(ts, str) and not _is_valid_rfc3339_utc(ts):
        schema_errors.append(
            "qual.timestamp_utc: must be a valid RFC-3339 UTC timestamp"
        )

    status_counts: dict[str, int] = {
        status: 0 for status in _extract_result_enums(active_schema)
    }
    optional_keys = _extract_optional_result_keys(active_schema)
    results_obj = qual_doc.get("results")
    has_fail_result = False
    has_blocking_result = False
    if isinstance(results_obj, dict):
        props = active_schema.get("properties", {})
        res_schema = props.get("results", {}) if isinstance(props, dict) else {}
        res_props = (
            res_schema.get("properties", {}) if isinstance(res_schema, dict) else {}
        )
        allowed_keys = set(res_props.keys()) if isinstance(res_props, dict) else set()
        for key in sorted(set(results_obj.keys()) & allowed_keys):
            val = results_obj.get(key)
            if not isinstance(val, str) or val not in status_counts:
                continue
            status_counts[val] += 1
            if val == "FAIL":
                has_fail_result = True
                failed_results.append(f"qual.results.{key}: reported FAIL")
            elif val in _BLOCKING_RESULT_STATUSES:
                has_blocking_result = True
                blockers.append(f"qual.results.{key} is {val}")
                if key in optional_keys or key in {
                    "metaeditor_mql5_compile",
                    "mql5_runtime_ifc07_parity",
                }:
                    windows_evidence_required.append(f"{key}:{val}")
        for opt_key in sorted(optional_keys - set(results_obj.keys())):
            windows_evidence_required.append(f"{opt_key}:MISSING_NOT_VERIFIED")

    has_unconfigured_binding = False
    for b_key in _BINDING_KEYS:
        if qual_doc.get(b_key) == "NOT_CONFIGURED":
            has_unconfigured_binding = True
            blockers.append(f"{b_key} is NOT_CONFIGURED")

    gate_b_status = qual_doc.get("gate_b_status")
    if gate_b_status == "READY_FOR_REVIEW" and (
        has_fail_result or has_blocking_result or has_unconfigured_binding
    ):
        contradictions.append(
            "qual.gate_b_status: READY_FOR_REVIEW contradicts FAIL, blocking, "
            "or NOT_CONFIGURED fields"
        )

    return QualificationValidationResult(
        schema_errors=tuple(schema_errors),
        safety_violations=tuple(safety_violations),
        contradictions=tuple(contradictions),
        blockers=tuple(blockers),
        status_counts=status_counts,
        windows_evidence_required=tuple(windows_evidence_required),
        failed_results=tuple(failed_results),
    )
