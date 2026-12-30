"""AFTS Phase 2 — Verifiable Windows Qualification Evidence & Aggregator.

Zero external dependencies (Python stdlib + optional Windows DPAPI helper).
Replaces hardcoded NOT_VERIFIED placeholders with hash-verified, timestamped,
tamper-evident evidence artifacts. Never logs or stores secrets or raw logins.
"""

from __future__ import annotations

import argparse
import datetime as dt
import getpass
import hashlib
import hmac
import json
import os
import pathlib
import posixpath
import re
import sys
from collections.abc import Callable
from typing import Any, Final

from core.broker.models import safety_invariants_dict

EVIDENCE_SCHEMA_VERSION: Final[str] = "1.0.0"
DEFAULT_PARITY_MIN_PASS: Final[int] = 38
DEFAULT_PARITY_SUITE_VERSION: Final[str] = "2.00"
DEFAULT_MAX_CLOCK_OFFSET_SECONDS: Final[float] = 30.0
DEFAULT_DPAPI_MAX_AGE_SECONDS: Final[int] = 7 * 86400
DEFAULT_ARTIFACT_MAX_AGE_SECONDS: Final[int] = 14 * 86400

_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")
_METAEDITOR_RESULT_RE: Final[re.Pattern[str]] = re.compile(
    r"Result:\s*(\d+)\s+errors?,\s*(\d+)\s+warnings?",
    re.IGNORECASE,
)
_METAEDITOR_COMPILE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?m)^(?:[\d:. \t-]*\s)?Compile\s+"
    r'(?P<source>"[^"\r\n]+?\.mq5"|\'[^\'\r\n]+?\.mq5\'|[^\r\n]+?\.mq5)'
    r"\s*(?:\r?\n\s*)?-\s*(?P<errors>\d+)\s+errors?,\s*(?P<warnings>\d+)\s+warnings?"
    r"(?P<tail>[^\r\n]*)",
    re.IGNORECASE,
)
_METAEDITOR_COMPILE_HEADER_RE: Final[re.Pattern[str]] = re.compile(
    r"(?m)^(?:[\d:. \t-]*\s)?Compile\s+"
    r'(?P<source>"[^"\r\n]+?\.mq5"|\'[^\'\r\n]+?\.mq5\'|[^\r\n]+?\.mq5)'
    r"(?:\s|$)"
)
_PARITY_SUMMARY_RE: Final[re.Pattern[str]] = re.compile(
    r"AFTS_IFC07_PARITY_SUMMARY\s+pass=(\d+)\s+fail=(\d+)\s+"
    r"trading_authorized=(true|false)\s+execution_enabled=(true|false)",
    re.IGNORECASE,
)
_PARITY_PASS_RE: Final[re.Pattern[str]] = re.compile(r"\[PASS\]\s+[A-Z0-9_-]+")
_PARITY_FAIL_RE: Final[re.Pattern[str]] = re.compile(r"\[FAIL\]\s+[A-Z0-9_-]+")
_UNSYNCED_CLOCK_SOURCES: Final[tuple[str, ...]] = (
    "local cmos clock",
    "free-running system clock",
    "unknown",
    "none",
    "",
)
_BROAD_ACL_PRINCIPALS: Final[tuple[str, ...]] = (
    "everyone",
    "builtin\\users",
    "nt authority\\authenticated users",
)
_SAFETY_FLAGS: Final[tuple[tuple[str, object], ...]] = (
    ("trading_authorized", False),
    ("execution_enabled", False),
    ("phase_4_execution", "NOT_AUTHORIZED"),
    ("demo_order_permission", False),
    ("live_order_permission", False),
    ("secrets_included", False),
)
_ALLOWED_STATUSES: Final[frozenset[str]] = frozenset(
    {"PASS", "FAIL", "WARN", "NOT_VERIFIED", "BLOCKED", "NOT_APPLICABLE"}
)


def _utc_now(clock: Callable[[], dt.datetime] | None = None) -> dt.datetime:
    now = clock() if clock is not None else dt.datetime.now(tz=dt.UTC)
    return now.astimezone(dt.UTC) if now.tzinfo else now.replace(tzinfo=dt.UTC)


def _format_utc(ts: dt.datetime) -> str:
    return ts.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc(value: object) -> dt.datetime | None:
    if not isinstance(value, str) or len(value) < 20:
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.UTC)
    return parsed.astimezone(dt.UTC)


def _canonical_sha256(payload: dict[str, Any]) -> str:
    """Compute SHA-256 over canonical JSON excluding the content_sha256 field."""
    filtered = {k: v for k, v in payload.items() if k != "content_sha256"}
    blob = json.dumps(filtered, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _seal_evidence(payload: dict[str, Any]) -> dict[str, Any]:
    sealed = dict(payload)
    sealed.update(safety_invariants_dict())
    sealed["secrets_included"] = False
    sealed["content_sha256"] = _canonical_sha256(sealed)
    return sealed


def _file_sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _decode_text_auto(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    if b"\x00" in raw[:128]:
        return raw.decode("utf-16-le", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def _check_safety_and_seal(doc: dict[str, Any], label: str) -> list[str]:
    errors: list[str] = []
    if doc.get("schema_version") != EVIDENCE_SCHEMA_VERSION:
        errors.append(f"{label}: invalid schema_version")
    for field, expected in _SAFETY_FLAGS:
        if doc.get(field) != expected or type(doc.get(field)) is not type(expected):
            errors.append(f"{label}: safety invariant {field} must be {expected!r}")
    recorded_hash = doc.get("content_sha256")
    if not isinstance(recorded_hash, str) or not _SHA256_RE.match(recorded_hash):
        errors.append(f"{label}: missing or invalid content_sha256")
    else:
        expected_hash = _canonical_sha256(doc)
        if not hmac.compare_digest(recorded_hash, expected_hash):
            errors.append(f"{label}: content_sha256 mismatch (artifact tampered)")
    return errors


def _check_freshness(
    doc: dict[str, Any],
    label: str,
    *,
    max_age_seconds: int,
    now_utc: dt.datetime,
) -> list[str]:
    ts = _parse_utc(doc.get("timestamp_utc"))
    if ts is None:
        return [f"{label}: missing or invalid timestamp_utc"]
    age = (now_utc - ts).total_seconds()
    if age < -300:
        return [f"{label}: timestamp_utc is in the future ({age:.0f}s)"]
    if age > max_age_seconds:
        return [f"{label}: stale evidence ({age:.0f}s > {max_age_seconds}s)"]
    return []


# ---------------------------------------------------------------------------
# 4.1 Secure account binding (SHA-256 domain-separated digest; no raw CLI login)
# ---------------------------------------------------------------------------


def compute_account_login_digest(broker_id: str, server: str, login: str) -> str:
    """Compute domain-separated SHA-256 hex digest for account binding verification."""
    norm_broker = broker_id.strip().lower()
    norm_server = server.strip().lower()
    norm_login = login.strip()
    if not norm_login:
        raise ValueError("Login must be non-empty when computing binding digest.")
    material = f"afts-mt5-login-v1:{norm_broker}:{norm_server}:{norm_login}".encode()
    return hashlib.sha256(material).hexdigest()


def verify_account_binding_digest(
    broker_id: str, server: str, login: str, expected_sha256: str
) -> bool:
    """Constant-time verification of observed login against expected SHA-256 digest."""
    expected = expected_sha256.strip().lower()
    if not _SHA256_RE.match(expected) or not login.strip():
        return False
    observed = compute_account_login_digest(broker_id, server, login)
    return hmac.compare_digest(observed, expected)


def resolve_expected_login_sha256(
    *,
    explicit_sha256: str | None = None,
    env_var: str = "AFTS_EXPECTED_LOGIN_SHA256",
    binding_file: str | pathlib.Path | None = None,
) -> str | None:
    """Load optional expected login digest from arg, env var, or hash-only file."""
    candidates: list[str | None] = [explicit_sha256, os.environ.get(env_var)]
    if binding_file is not None:
        path = pathlib.Path(binding_file)
        if path.is_file():
            candidates.append(path.read_text(encoding="utf-8").strip())
    for raw in candidates:
        if raw and raw.strip():
            norm = raw.strip().lower()
            if not _SHA256_RE.match(norm):
                raise ValueError(
                    "Expected login digest must be a 64-character lowercase SHA-256 hex string."
                )
            return norm
    return None


# ---------------------------------------------------------------------------
# 4.2 Windows DPAPI round-trip evidence generator & validator
# ---------------------------------------------------------------------------


def run_dpapi_roundtrip_evidence(
    *,
    protect_fn: Callable[[bytes], bytes] | None = None,
    unprotect_fn: Callable[[bytes], bytes] | None = None,
    available_fn: Callable[[], bool] | None = None,
    platform_name: str | None = None,
    clock: Callable[[], dt.datetime] | None = None,
) -> dict[str, Any]:
    """Execute ephemeral 32-byte DPAPI round-trip and return sealed evidence dict."""
    if protect_fn is None or unprotect_fn is None or available_fn is None:
        from infrastructure.security.dpapi import (
            dpapi_protect,
            dpapi_unprotect,
            is_dpapi_available,
        )

        protect_fn = protect_fn or dpapi_protect
        unprotect_fn = unprotect_fn or dpapi_unprotect
        available_fn = available_fn or is_dpapi_available

    plat = platform_name or sys.platform
    now = _utc_now(clock)
    status = "FAIL"
    equality_verified = False
    ciphertext_differs = False
    error_detail: str | None = None
    byte_len = 32

    if not available_fn():
        error_detail = "DPAPI_UNAVAILABLE"
    else:
        sample = os.urandom(byte_len)
        try:
            ciphertext = protect_fn(sample)
            recovered = unprotect_fn(ciphertext)
            ciphertext_differs = bool(ciphertext) and not hmac.compare_digest(ciphertext, sample)
            equality_verified = hmac.compare_digest(recovered, sample)
            if equality_verified and ciphertext_differs:
                status = "PASS"
            else:
                error_detail = "DPAPI_ROUNDTRIP_MISMATCH"
        except Exception as exc:  # noqa: BLE001 — fail closed without secret leak
            error_detail = f"DPAPI_ERROR:{type(exc).__name__}"

    return _seal_evidence(
        {
            "schema_version": EVIDENCE_SCHEMA_VERSION,
            "evidence_type": "dpapi_roundtrip",
            "timestamp_utc": _format_utc(now),
            "platform": plat,
            "status": status,
            "roundtrip_byte_length": byte_len,
            "equality_verified": equality_verified,
            "ciphertext_differs": ciphertext_differs,
            "error_code": error_detail,
        }
    )


def validate_dpapi_evidence(
    doc: dict[str, Any],
    *,
    max_age_seconds: int = DEFAULT_DPAPI_MAX_AGE_SECONDS,
    now_utc: dt.datetime | None = None,
) -> tuple[str, list[str]]:
    """Validate DPAPI round-trip evidence; reject fabricated/non-Windows/stale PASS."""
    errors = _check_safety_and_seal(doc, "dpapi_evidence")
    errors.extend(
        _check_freshness(
            doc,
            "dpapi_evidence",
            max_age_seconds=max_age_seconds,
            now_utc=now_utc or _utc_now(),
        )
    )
    if doc.get("evidence_type") != "dpapi_roundtrip":
        errors.append("dpapi_evidence: wrong evidence_type")
    if doc.get("platform") != "win32":
        errors.append("dpapi_evidence: PASS is only valid on Windows (win32)")
    if doc.get("status") != "PASS":
        errors.append(f"dpapi_evidence: status is {doc.get('status')!r}")
    byte_len = doc.get("roundtrip_byte_length")
    if not isinstance(byte_len, int) or isinstance(byte_len, bool) or byte_len < 32:
        errors.append("dpapi_evidence: roundtrip_byte_length must be >= 32")
    if doc.get("equality_verified") is not True:
        errors.append("dpapi_evidence: equality_verified must be true")
    if doc.get("ciphertext_differs") is not True:
        errors.append("dpapi_evidence: ciphertext_differs must be true")
    return ("PASS" if not errors else "FAIL"), errors


# ---------------------------------------------------------------------------
# 4.3 MetaEditor compile evidence parser & validator
# ---------------------------------------------------------------------------


def _normalize_compile_path(raw: str | pathlib.Path) -> str:
    """Normalize Windows/POSIX .mq5 paths for strict case-insensitive matching."""
    text = str(raw).strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1].strip()
    text = text.replace("\\", "/")
    unc_prefix = "//" if text.startswith("//") else ""
    text = re.sub(r"/+", "/", text.lstrip("/") if unc_prefix else text)
    normalized = posixpath.normpath(text).lower()
    return f"{unc_prefix}{normalized}" if unc_prefix else normalized


def _empty_compile_parse(
    *,
    error_reason: str,
    ambiguous: bool = False,
    match_count: int = 0,
) -> dict[str, Any]:
    return {
        "has_result_line": False,
        "errors": None,
        "warnings": None,
        "result_line": None,
        "log_format": None,
        "matched_source": None,
        "ambiguous": ambiguous,
        "match_count": match_count,
        "error_reason": error_reason,
    }


def _match_from_compile_entry(match: re.Match[str]) -> dict[str, Any]:
    raw_src = match.group("source").strip()
    if len(raw_src) >= 2 and raw_src[0] == raw_src[-1] and raw_src[0] in {'"', "'"}:
        raw_src = raw_src[1:-1].strip()
    normalized_line = " ".join(part.strip() for part in match.group(0).splitlines() if part.strip())
    return {
        "has_result_line": True,
        "errors": int(match.group("errors")),
        "warnings": int(match.group("warnings")),
        "result_line": normalized_line,
        "log_format": "metaeditor_compile",
        "matched_source": raw_src,
        "ambiguous": False,
        "match_count": 1,
        "error_reason": None,
    }


def _match_from_legacy_result(match: re.Match[str]) -> dict[str, Any]:
    return {
        "has_result_line": True,
        "errors": int(match.group(1)),
        "warnings": int(match.group(2)),
        "result_line": match.group(0).strip(),
        "log_format": "legacy_result",
        "matched_source": None,
        "ambiguous": False,
        "match_count": 1,
        "error_reason": None,
    }


def parse_metaeditor_compile_log(
    log_text: str,
    *,
    expected_source: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Parse MetaEditor compile output log (UTF-8 or UTF-16 decoded).

    Supports both:
    - Real MetaEditor format: `Compile <path>.mq5 - N errors, N warnings...`
      (single-line or wrapped onto the next line starting with `-`)
    - Legacy format: `Result: N errors, N warnings` (only when no `Compile`
      entries are present in the log, to prevent cross-target attribution).
    """
    compile_matches = list(_METAEDITOR_COMPILE_RE.finditer(log_text))
    compile_headers = list(_METAEDITOR_COMPILE_HEADER_RE.finditer(log_text))

    if compile_matches or compile_headers:
        if expected_source is None:
            if len(compile_matches) == 1 and len(compile_headers) <= 1:
                return _match_from_compile_entry(compile_matches[0])
            if len(compile_matches) > 1:
                return _empty_compile_parse(
                    error_reason=(
                        f"ambiguous compile log: found {len(compile_matches)} "
                        "Compile entries without expected_source"
                    ),
                    ambiguous=True,
                    match_count=len(compile_matches),
                )
            return _empty_compile_parse(
                error_reason="compile log contains incomplete 'Compile' entry",
                match_count=0,
            )

        target_norm = _normalize_compile_path(expected_source)
        target_matches = [
            m
            for m in compile_matches
            if _normalize_compile_path(m.group("source")) == target_norm
        ]
        if len(target_matches) == 1:
            return _match_from_compile_entry(target_matches[0])
        if len(target_matches) > 1:
            return _empty_compile_parse(
                error_reason=(
                    f"ambiguous compile log: found {len(target_matches)} matching "
                    f"entries for '{expected_source}'"
                ),
                ambiguous=True,
                match_count=len(target_matches),
            )
        return _empty_compile_parse(
            error_reason=f"missing matching compile entry for '{expected_source}'",
            match_count=0,
        )

    legacy_matches = list(_METAEDITOR_RESULT_RE.finditer(log_text))
    if len(legacy_matches) == 1:
        return _match_from_legacy_result(legacy_matches[0])
    if len(legacy_matches) > 1:
        return _empty_compile_parse(
            error_reason=(
                f"ambiguous compile log: found {len(legacy_matches)} 'Result:' entries"
            ),
            ambiguous=True,
            match_count=len(legacy_matches),
        )
    return _empty_compile_parse(
        error_reason="compile log missing matching compile result entry",
        match_count=0,
    )


def _inspect_compile_target(
    *,
    name: str,
    source_path: pathlib.Path,
    log_path: pathlib.Path,
    ex5_path: pathlib.Path,
) -> dict[str, Any]:
    issues: list[str] = []
    if not source_path.is_file():
        issues.append(f"{name}: missing source .mq5")
    if not log_path.is_file():
        issues.append(f"{name}: missing compile log")
    if not ex5_path.is_file():
        issues.append(f"{name}: missing compiled .ex5 binary")

    src_hash: str | None = _file_sha256(source_path) if source_path.is_file() else None
    log_hash: str | None = _file_sha256(log_path) if log_path.is_file() else None
    ex5_hash: str | None = _file_sha256(ex5_path) if ex5_path.is_file() else None
    parsed: dict[str, Any] = _empty_compile_parse(
        error_reason="compile log not inspected"
    )
    if log_path.is_file():
        parsed = parse_metaeditor_compile_log(
            _decode_text_auto(log_path.read_bytes()),
            expected_source=source_path,
        )
        if not parsed["has_result_line"]:
            reason = parsed.get("error_reason") or "missing compile result entry"
            issues.append(f"{name}: {reason}")
        elif parsed["errors"] != 0 or parsed["warnings"] != 0:
            issues.append(
                f"{name}: compile reported {parsed['errors']} error(s), "
                f"{parsed['warnings']} warning(s)"
            )
    if (
        source_path.is_file()
        and log_path.is_file()
        and log_path.stat().st_mtime + 2 < source_path.stat().st_mtime
    ):
        issues.append(f"{name}: compile log is older than .mq5 source (stale)")
    if (
        source_path.is_file()
        and ex5_path.is_file()
        and ex5_path.stat().st_mtime + 2 < source_path.stat().st_mtime
    ):
        issues.append(f"{name}: compiled .ex5 is older than .mq5 source (stale)")
    if ex5_path.is_file() and ex5_path.stat().st_size == 0:
        issues.append(f"{name}: compiled .ex5 is empty")

    return {
        "target": name,
        "status": "PASS" if not issues else "FAIL",
        "source_sha256": src_hash,
        "log_sha256": log_hash,
        "ex5_sha256": ex5_hash,
        "ex5_size_bytes": ex5_path.stat().st_size if ex5_path.is_file() else 0,
        "errors": parsed["errors"],
        "warnings": parsed["warnings"],
        "result_line": parsed["result_line"],
        "log_format": parsed.get("log_format"),
        "matched_source": parsed.get("matched_source"),
        "issues": issues,
    }


def build_metaeditor_compile_evidence(
    *,
    ea_source: pathlib.Path,
    ea_log: pathlib.Path,
    ea_ex5: pathlib.Path,
    parity_source: pathlib.Path,
    parity_log: pathlib.Path,
    parity_ex5: pathlib.Path,
    clock: Callable[[], dt.datetime] | None = None,
) -> dict[str, Any]:
    """Build sealed MetaEditor compile evidence for EA and parity test script."""
    targets = [
        _inspect_compile_target(
            name="AFTS_ReadOnly_Telemetry_EA",
            source_path=ea_source,
            log_path=ea_log,
            ex5_path=ea_ex5,
        ),
        _inspect_compile_target(
            name="AFTS_IFC07_Parity_Test",
            source_path=parity_source,
            log_path=parity_log,
            ex5_path=parity_ex5,
        ),
    ]
    overall = "PASS" if all(t["status"] == "PASS" for t in targets) else "FAIL"
    return _seal_evidence(
        {
            "schema_version": EVIDENCE_SCHEMA_VERSION,
            "evidence_type": "metaeditor_mql5_compile",
            "timestamp_utc": _format_utc(_utc_now(clock)),
            "status": overall,
            "targets": targets,
        }
    )


def validate_compile_evidence(
    doc: dict[str, Any],
    *,
    max_age_seconds: int = DEFAULT_ARTIFACT_MAX_AGE_SECONDS,
    now_utc: dt.datetime | None = None,
) -> tuple[str, list[str]]:
    """Validate sealed MetaEditor compile evidence artifact."""
    errors = _check_safety_and_seal(doc, "compile_evidence")
    errors.extend(
        _check_freshness(
            doc,
            "compile_evidence",
            max_age_seconds=max_age_seconds,
            now_utc=now_utc or _utc_now(),
        )
    )
    if doc.get("evidence_type") != "metaeditor_mql5_compile":
        errors.append("compile_evidence: wrong evidence_type")
    if doc.get("status") != "PASS":
        errors.append(f"compile_evidence: status is {doc.get('status')!r}")

    required_targets = {"AFTS_ReadOnly_Telemetry_EA", "AFTS_IFC07_Parity_Test"}
    targets = doc.get("targets")
    if not isinstance(targets, list):
        errors.append("compile_evidence: targets must be a list")
        return "FAIL", errors

    seen: set[str] = set()
    for entry in targets:
        if not isinstance(entry, dict):
            errors.append("compile_evidence: target entry must be object")
            continue
        name = str(entry.get("target", ""))
        seen.add(name)
        if entry.get("status") != "PASS":
            errors.append(f"compile_evidence[{name}]: status is {entry.get('status')!r}")
        if entry.get("errors") != 0 or entry.get("warnings") != 0:
            errors.append(f"compile_evidence[{name}]: requires 0 errors and 0 warnings")
        for hfield in ("source_sha256", "log_sha256", "ex5_sha256"):
            hval = entry.get(hfield)
            if not isinstance(hval, str) or not _SHA256_RE.match(hval):
                errors.append(f"compile_evidence[{name}]: invalid {hfield}")
        sz = entry.get("ex5_size_bytes")
        if not isinstance(sz, int) or isinstance(sz, bool) or sz <= 0:
            errors.append(f"compile_evidence[{name}]: ex5_size_bytes must be > 0")
    missing = sorted(required_targets - seen)
    if missing:
        errors.append(f"compile_evidence: missing targets {missing}")
    return ("PASS" if not errors else "FAIL"), errors


# ---------------------------------------------------------------------------
# 4.4 MQL5 runtime parity evidence parser & validator
# ---------------------------------------------------------------------------


def count_parity_assertions_in_source(source_path: pathlib.Path) -> int | None:
    """Count AssertTrue(...) invocations inside AFTS_IFC07_Parity_Test.mq5."""
    if not source_path.is_file():
        return None
    text = source_path.read_text(encoding="utf-8", errors="replace")
    # Subtract the single void AssertTrue(...) declaration; expand fixed for-loops
    loop_17 = 1 if "for(int i = 0; i < 17; i++)" in text else 0
    loop_12 = 1 if "for(int j = 0; j < 12; j++)" in text else 0
    raw_calls = len(re.findall(r"\bAssertTrue\s*\(", text)) - 1
    if raw_calls < 1:
        return None
    return raw_calls + (16 * loop_17) + (11 * loop_12)


def parse_mql5_parity_log(
    log_text: str,
    *,
    expected_min_pass: int = DEFAULT_PARITY_MIN_PASS,
) -> dict[str, Any]:
    """Parse MT5 Experts/Journal log and validate latest AFTS_IFC07_PARITY_SUMMARY."""
    matches = list(_PARITY_SUMMARY_RE.finditer(log_text))
    if not matches:
        return {
            "status": "FAIL",
            "found_summary": False,
            "pass_count": 0,
            "fail_count": 0,
            "trading_authorized_flag": None,
            "execution_enabled_flag": None,
            "issues": ["parity_log: AFTS_IFC07_PARITY_SUMMARY not found"],
        }
    last = matches[-1]
    prev_end = matches[-2].end() if len(matches) >= 2 else 0
    segment = log_text[prev_end : last.end()]

    pass_count = int(last.group(1))
    fail_count = int(last.group(2))
    ta_flag = last.group(3).lower() == "true"
    ee_flag = last.group(4).lower() == "true"
    fail_lines = len(_PARITY_FAIL_RE.findall(segment))
    pass_lines = len(_PARITY_PASS_RE.findall(segment))

    issues: list[str] = []
    if fail_count != 0:
        issues.append(f"parity_log: summary reported fail={fail_count}")
    if fail_lines > 0:
        issues.append(f"parity_log: segment contains {fail_lines} [FAIL] line(s)")
    if pass_count < expected_min_pass:
        issues.append(
            f"parity_log: pass={pass_count} below expected minimum {expected_min_pass}"
        )
    if pass_lines > 0 and pass_lines != pass_count:
        issues.append(
            f"parity_log: [PASS] line count ({pass_lines}) contradicts summary pass={pass_count}"
        )
    if ta_flag is not False:
        issues.append("parity_log: trading_authorized must be false")
    if ee_flag is not False:
        issues.append("parity_log: execution_enabled must be false")

    return {
        "status": "PASS" if not issues else "FAIL",
        "found_summary": True,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "expected_min_pass": expected_min_pass,
        "pass_lines_observed": pass_lines,
        "fail_lines_observed": fail_lines,
        "trading_authorized_flag": ta_flag,
        "execution_enabled_flag": ee_flag,
        "summary_line": last.group(0).strip(),
        "issues": issues,
    }


def build_parity_evidence(
    *,
    log_path: pathlib.Path,
    source_path: pathlib.Path | None = None,
    suite_version: str = DEFAULT_PARITY_SUITE_VERSION,
    expected_min_pass: int | None = None,
    clock: Callable[[], dt.datetime] | None = None,
) -> dict[str, Any]:
    """Build sealed MQL5 runtime parity evidence artifact from real MT5 log."""
    detected_min = (
        count_parity_assertions_in_source(source_path) if source_path is not None else None
    )
    min_pass = expected_min_pass or detected_min or DEFAULT_PARITY_MIN_PASS

    if not log_path.is_file():
        return _seal_evidence(
            {
                "schema_version": EVIDENCE_SCHEMA_VERSION,
                "evidence_type": "mql5_runtime_ifc07_parity",
                "timestamp_utc": _format_utc(_utc_now(clock)),
                "status": "FAIL",
                "suite_version": suite_version,
                "expected_min_pass": min_pass,
                "log_sha256": None,
                "source_sha256": _file_sha256(source_path)
                if source_path and source_path.is_file()
                else None,
                "issues": ["parity_log: file not found"],
            }
        )

    parsed = parse_mql5_parity_log(
        _decode_text_auto(log_path.read_bytes()),
        expected_min_pass=min_pass,
    )
    issues = list(parsed["issues"])
    if (
        source_path is not None
        and source_path.is_file()
        and log_path.stat().st_mtime + 2 < source_path.stat().st_mtime
    ):
        issues.append("parity_log: log is older than parity source .mq5 (stale)")

    status = "PASS" if not issues else "FAIL"
    return _seal_evidence(
        {
            "schema_version": EVIDENCE_SCHEMA_VERSION,
            "evidence_type": "mql5_runtime_ifc07_parity",
            "timestamp_utc": _format_utc(_utc_now(clock)),
            "status": status,
            "suite_version": suite_version,
            "expected_min_pass": min_pass,
            "pass_count": parsed["pass_count"],
            "fail_count": parsed["fail_count"],
            "pass_lines_observed": parsed.get("pass_lines_observed", 0),
            "fail_lines_observed": parsed.get("fail_lines_observed", 0),
            "summary_line": parsed.get("summary_line"),
            "log_sha256": _file_sha256(log_path),
            "source_sha256": _file_sha256(source_path)
            if source_path and source_path.is_file()
            else None,
            "issues": issues,
        }
    )


def validate_parity_evidence(
    doc: dict[str, Any],
    *,
    expected_min_pass: int = DEFAULT_PARITY_MIN_PASS,
    max_age_seconds: int = DEFAULT_ARTIFACT_MAX_AGE_SECONDS,
    now_utc: dt.datetime | None = None,
) -> tuple[str, list[str]]:
    """Validate sealed MQL5 runtime parity evidence artifact."""
    errors = _check_safety_and_seal(doc, "parity_evidence")
    errors.extend(
        _check_freshness(
            doc,
            "parity_evidence",
            max_age_seconds=max_age_seconds,
            now_utc=now_utc or _utc_now(),
        )
    )
    if doc.get("evidence_type") != "mql5_runtime_ifc07_parity":
        errors.append("parity_evidence: wrong evidence_type")
    if doc.get("status") != "PASS":
        errors.append(f"parity_evidence: status is {doc.get('status')!r}")
    log_hash = doc.get("log_sha256")
    if not isinstance(log_hash, str) or not _SHA256_RE.match(log_hash):
        errors.append("parity_evidence: invalid log_sha256")
    pass_count = doc.get("pass_count")
    fail_count = doc.get("fail_count")
    if not isinstance(pass_count, int) or isinstance(pass_count, bool):
        errors.append("parity_evidence: pass_count must be int")
    elif pass_count < expected_min_pass:
        errors.append(f"parity_evidence: pass_count {pass_count} < {expected_min_pass}")
    if fail_count != 0:
        errors.append(f"parity_evidence: fail_count must be 0, got {fail_count!r}")
    if doc.get("fail_lines_observed", 0) != 0:
        errors.append("parity_evidence: fail_lines_observed must be 0")
    return ("PASS" if not errors else "FAIL"), errors


# ---------------------------------------------------------------------------
# 4.5 Windows ACL & Time Sync validators
# ---------------------------------------------------------------------------


def validate_time_sync_evidence(
    doc: dict[str, Any],
    *,
    max_offset_seconds: float = DEFAULT_MAX_CLOCK_OFFSET_SECONDS,
) -> tuple[str, list[str]]:
    """Validate actual Windows w32tm sync evidence (not merely service running)."""
    issues: list[str] = []
    source = str(doc.get("source") or "").strip().lower()
    if any(source == bad or (bad and bad in source) for bad in _UNSYNCED_CLOCK_SOURCES):
        issues.append(f"time_sync: unsynchronized clock source {doc.get('source')!r}")
    stratum = doc.get("stratum")
    if not isinstance(stratum, int) or isinstance(stratum, bool) or not (1 <= stratum <= 15):
        issues.append(f"time_sync: invalid stratum {stratum!r} (expected 1..15)")
    offset = doc.get("offset_seconds")
    if not isinstance(offset, (int, float)) or isinstance(offset, bool):
        issues.append("time_sync: missing numeric offset_seconds")
    elif abs(float(offset)) > max_offset_seconds:
        issues.append(
            f"time_sync: clock offset {offset}s exceeds +/-{max_offset_seconds}s window"
        )
    last_sync = str(doc.get("last_successful_sync") or "").strip()
    if not last_sync or last_sync.lower() in {"unspecified", "never", "n/a"}:
        issues.append("time_sync: missing last_successful_sync timestamp")
    return ("PASS" if not issues else "WARN"), issues


def validate_acl_evidence(doc: dict[str, Any]) -> tuple[str, list[str]]:
    """Validate ACL restriction results across sensitive AFTS directories."""
    issues: list[str] = []
    dirs = doc.get("directories")
    if not isinstance(dirs, dict) or not dirs:
        return "WARN", ["acl: missing directories map"]
    for req_dir in ("logs", "run", "reports", "evidence"):
        entry = dirs.get(req_dir)
        if not isinstance(entry, dict):
            issues.append(f"acl: missing check for '{req_dir}'")
            continue
        broad = entry.get("broad_aces")
        if isinstance(broad, list) and any(
            str(item).strip().lower() in _BROAD_ACL_PRINCIPALS for item in broad
        ):
            issues.append(f"acl[{req_dir}]: broad ACEs present ({broad})")
        elif entry.get("status") != "PASS":
            issues.append(f"acl[{req_dir}]: status is {entry.get('status')!r}")
    return ("PASS" if not issues else "WARN"), issues


# ---------------------------------------------------------------------------
# 4.7 Consolidated Qualification Report Aggregator
# ---------------------------------------------------------------------------


def _load_json_object(path: pathlib.Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    raw = json.loads(_decode_text_auto(path.read_bytes()))
    return raw if isinstance(raw, dict) else None


def _extract_prereq_substatus(prereq_doc: dict[str, Any] | None, check_name: str) -> str:
    if not prereq_doc:
        return "NOT_VERIFIED"
    checks = prereq_doc.get("checks")
    if not isinstance(checks, list):
        return "NOT_VERIFIED"
    for item in checks:
        if isinstance(item, dict) and item.get("check") == check_name:
            val = str(item.get("status", "NOT_VERIFIED"))
            return val if val in _ALLOWED_STATUSES else "NOT_VERIFIED"
    return "NOT_VERIFIED"


def _validate_mt5_substatus(
    mt5_doc: dict[str, Any] | None,
) -> tuple[str, str, str, list[str]]:
    """Return (mt5_status, open_market_quote_status, binding_mode, errors)."""
    if not mt5_doc:
        return "NOT_VERIFIED", "NOT_VERIFIED", "NOT_CONFIGURED", []
    errors: list[str] = []
    for field, expected in _SAFETY_FLAGS:
        if mt5_doc.get(field) != expected or type(mt5_doc.get(field)) is not type(expected):
            errors.append(f"mt5: safety invariant {field} violated")
    run_mode = mt5_doc.get("run_mode")
    overall = str(mt5_doc.get("overall_status", "FAIL"))
    quote_status = "NOT_VERIFIED"
    binding_mode = str(mt5_doc.get("account_binding_mode") or "TERMINAL_OBSERVED_REDACTED")
    checks = mt5_doc.get("checks")
    seen_sources: set[str] = set()
    if isinstance(checks, list):
        for entry in checks:
            if not isinstance(entry, dict):
                continue
            src = entry.get("source")
            if isinstance(src, str):
                seen_sources.add(src)
            if entry.get("step") == 14:
                st14 = str(entry.get("status", "WARN"))
                if st14 == "PASS" and run_mode == "REAL_MT5_PROBE":
                    quote_status = "PASS"
                elif st14 == "PASS":
                    quote_status = "NOT_VERIFIED"
                elif st14 == "FAIL":
                    quote_status = "FAIL"
                else:
                    quote_status = "WARN"
    if "REAL" in seen_sources and "SIMULATED" in seen_sources:
        errors.append("mt5: mixed REAL and SIMULATED sources forbidden")
    if errors:
        return "FAIL", "FAIL", binding_mode, errors
    if run_mode != "REAL_MT5_PROBE":
        return "NOT_VERIFIED", quote_status, binding_mode, errors
    if overall == "PASS":
        return "PASS", quote_status, binding_mode, errors
    if overall == "WARN":
        return "WARN", quote_status, binding_mode, errors
    return "FAIL", quote_status, binding_mode, errors


def aggregate_qualification_report(
    *,
    broker_id: str,
    expected_server: str,
    terminal_id: str,
    symbol: str = "EURUSD",
    preflight_path: pathlib.Path | None = None,
    mt5_report_path: pathlib.Path | None = None,
    api_health_path: pathlib.Path | None = None,
    dpapi_evidence_path: pathlib.Path | None = None,
    compile_evidence_path: pathlib.Path | None = None,
    parity_evidence_path: pathlib.Path | None = None,
    expected_login_mode: str = "TERMINAL_OBSERVED_REDACTED",
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """Aggregate strictly validated evidence into canonical qualification report."""
    now = now_utc or _utc_now()
    prereq_doc = _load_json_object(preflight_path)
    mt5_doc = _load_json_object(mt5_report_path)
    health_doc = _load_json_object(api_health_path)
    dpapi_doc = _load_json_object(dpapi_evidence_path)
    compile_doc = _load_json_object(compile_evidence_path)
    parity_doc = _load_json_object(parity_evidence_path)

    validation_notes: list[str] = []

    prereq_status = "NOT_VERIFIED"
    if prereq_doc is not None:
        raw_p = str(prereq_doc.get("overall_status", "FAIL"))
        prereq_status = raw_p if raw_p in {"PASS", "WARN", "FAIL"} else "FAIL"

    acl_status = _extract_prereq_substatus(prereq_doc, "dir_acl_restricted")
    time_sync_status = _extract_prereq_substatus(prereq_doc, "windows_clock_sync")

    mt5_status, quote_status, binding_mode, mt5_errs = _validate_mt5_substatus(mt5_doc)
    validation_notes.extend(mt5_errs)

    api_status = "NOT_VERIFIED"
    if health_doc is not None:
        raw_a = str(health_doc.get("overall_status", "FAIL"))
        api_status = raw_a if raw_a in {"PASS", "FAIL"} else "FAIL"

    dpapi_status = "NOT_VERIFIED"
    if dpapi_doc is not None:
        dpapi_status, errs = validate_dpapi_evidence(dpapi_doc, now_utc=now)
        validation_notes.extend(errs)

    compile_status = "NOT_VERIFIED"
    if compile_doc is not None:
        compile_status, errs = validate_compile_evidence(compile_doc, now_utc=now)
        validation_notes.extend(errs)

    parity_status = "NOT_VERIFIED"
    if parity_doc is not None:
        parity_status, errs = validate_parity_evidence(parity_doc, now_utc=now)
        validation_notes.extend(errs)

    results = {
        "preflight": prereq_status,
        "mt5_readonly_15_checks": mt5_status,
        "api_loopback_health": api_status,
        "metaeditor_mql5_compile": compile_status,
        "mql5_runtime_ifc07_parity": parity_status,
        "dpapi_roundtrip": dpapi_status,
        "windows_acl_validation": acl_status,
        "time_sync": time_sync_status,
        "quote_freshness_open_market": quote_status,
    }

    # Resolve redacted login binding field without ever requiring raw CLI login
    login_supplied = expected_login_mode
    if login_supplied not in {"REDACTED_SUPPLIED", "DIGEST_VERIFIED", "NOT_CONFIGURED"}:
        login_supplied = (
            "DIGEST_VERIFIED"
            if binding_mode == "DIGEST_VERIFIED"
            else ("REDACTED_SUPPLIED" if mt5_status in {"PASS", "WARN"} else "NOT_CONFIGURED")
        )

    statuses = list(results.values())
    if "FAIL" in statuses or mt5_errs:
        gate_b = "FAIL"
    elif (
        broker_id != "NOT_CONFIGURED"
        and bool(expected_server and expected_server != "NOT_CONFIGURED")
        and terminal_id != "NOT_CONFIGURED"
        and binding_mode != "MISMATCH"
        and all(s == "PASS" for s in statuses)
    ):
        gate_b = "READY_FOR_REVIEW"
    else:
        gate_b = "BLOCKED"

    return {
        "schema_version": "1.0.0",
        "timestamp_utc": _format_utc(now),
        "intended_broker": "IFC Markets",
        "broker_id_supplied": broker_id,
        "expected_server_supplied": expected_server or "NOT_CONFIGURED",
        "expected_login_supplied": login_supplied,
        "terminal_id_supplied": terminal_id,
        "symbol_checked": symbol,
        **safety_invariants_dict(),
        "secrets_included": False,
        "results": results,
        "artifacts": {
            "preflight_report": str(preflight_path) if preflight_path else "",
            "mt5_verification_report": str(mt5_report_path) if mt5_report_path else "",
            "api_health_report": str(api_health_path) if api_health_path else None,
        },
        "gate_b_status": gate_b,
    }


def _write_json(path: pathlib.Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AFTS Phase 2 verifiable qualification evidence helper."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_hash = sub.add_parser("hash-login", help="Compute SHA-256 binding digest via stdin/prompt.")
    p_hash.add_argument("--broker-id", required=True)
    p_hash.add_argument("--expected-server", required=True)
    p_hash.add_argument("--output", default=None)

    p_dpapi = sub.add_parser("dpapi-check", help="Run Windows DPAPI round-trip evidence.")
    p_dpapi.add_argument("--output", required=True)

    p_comp = sub.add_parser("compile-check", help="Verify MetaEditor EA + parity compile logs.")
    p_comp.add_argument("--ea-source", required=True)
    p_comp.add_argument("--ea-log", required=True)
    p_comp.add_argument("--ea-ex5", required=True)
    p_comp.add_argument("--parity-source", required=True)
    p_comp.add_argument("--parity-log", required=True)
    p_comp.add_argument("--parity-ex5", required=True)
    p_comp.add_argument("--output", required=True)

    p_par = sub.add_parser("parity-check", help="Validate real MT5 MQL5 parity log.")
    p_par.add_argument("--log", required=True)
    p_par.add_argument("--source", default=None)
    p_par.add_argument("--expected-min-pass", type=int, default=None)
    p_par.add_argument("--output", required=True)

    p_agg = sub.add_parser("aggregate", help="Build consolidated qualification report.")
    p_agg.add_argument("--broker-id", default="NOT_CONFIGURED")
    p_agg.add_argument("--expected-server", default="NOT_CONFIGURED")
    p_agg.add_argument("--terminal-id", default="NOT_CONFIGURED")
    p_agg.add_argument("--symbol", default="EURUSD")
    p_agg.add_argument("--preflight", default=None)
    p_agg.add_argument("--mt5-report", default=None)
    p_agg.add_argument("--api-health", default=None)
    p_agg.add_argument("--dpapi-evidence", default=None)
    p_agg.add_argument("--compile-evidence", default=None)
    p_agg.add_argument("--parity-evidence", default=None)
    p_agg.add_argument("--login-mode", default="AUTO")
    p_agg.add_argument("--output", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "hash-login":
        raw_login = (
            sys.stdin.readline().strip()
            if not sys.stdin.isatty()
            else getpass.getpass("Enter MT5 account login (hidden, never echoed): ").strip()
        )
        digest = compute_account_login_digest(args.broker_id, args.expected_server, raw_login)
        if args.output:
            out = pathlib.Path(args.output)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(digest + "\n", encoding="utf-8")
            print(f"Binding SHA-256 saved (no raw login stored): {out}")
        else:
            print(digest)
        return 0

    if args.command == "dpapi-check":
        doc = run_dpapi_roundtrip_evidence()
        _write_json(pathlib.Path(args.output), doc)
        print(f"DPAPI evidence: {doc['status']} -> {args.output}")
        return 0 if doc["status"] == "PASS" else 1

    if args.command == "compile-check":
        doc = build_metaeditor_compile_evidence(
            ea_source=pathlib.Path(args.ea_source),
            ea_log=pathlib.Path(args.ea_log),
            ea_ex5=pathlib.Path(args.ea_ex5),
            parity_source=pathlib.Path(args.parity_source),
            parity_log=pathlib.Path(args.parity_log),
            parity_ex5=pathlib.Path(args.parity_ex5),
        )
        _write_json(pathlib.Path(args.output), doc)
        print(f"MetaEditor compile evidence: {doc['status']} -> {args.output}")
        return 0 if doc["status"] == "PASS" else 1

    if args.command == "parity-check":
        doc = build_parity_evidence(
            log_path=pathlib.Path(args.log),
            source_path=pathlib.Path(args.source) if args.source else None,
            expected_min_pass=args.expected_min_pass,
        )
        _write_json(pathlib.Path(args.output), doc)
        print(f"MQL5 parity evidence: {doc['status']} -> {args.output}")
        return 0 if doc["status"] == "PASS" else 1

    if args.command == "aggregate":
        doc = aggregate_qualification_report(
            broker_id=args.broker_id,
            expected_server=args.expected_server,
            terminal_id=args.terminal_id,
            symbol=args.symbol,
            preflight_path=pathlib.Path(args.preflight) if args.preflight else None,
            mt5_report_path=pathlib.Path(args.mt5_report) if args.mt5_report else None,
            api_health_path=pathlib.Path(args.api_health) if args.api_health else None,
            dpapi_evidence_path=pathlib.Path(args.dpapi_evidence)
            if args.dpapi_evidence
            else None,
            compile_evidence_path=pathlib.Path(args.compile_evidence)
            if args.compile_evidence
            else None,
            parity_evidence_path=pathlib.Path(args.parity_evidence)
            if args.parity_evidence
            else None,
            expected_login_mode=args.login_mode,
        )
        _write_json(pathlib.Path(args.output), doc)
        print(f"Consolidated Gate B report: {doc['gate_b_status']} -> {args.output}")
        return 1 if doc["gate_b_status"] == "FAIL" else 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
