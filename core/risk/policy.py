"""Deeply immutable governance policy, TrustAnchor, kill latch, and Single-Worker lock (F-034).

Security model (Batch 1):
- Single-Worker / Single-Process ONLY (AFTS_RISK_AUTHORITY_WORKERS=1).
- Windows-compatible exclusive OS single-instance lock (msvcrt.LK_NBLCK on win32, flock on POSIX).
- threading.RLock guarantees atomicity STRICTLY within a single process (no I/O or await inside).
- One-way absorbing kill latch: UNINITIALIZED -> VERIFIED -> COMPROMISED (terminal; no reset).
- TrustAnchor expected SHA-256 and version come strictly from outside the policy file.
- At P7 authorization boundary, BOTH live policy content AND snapshot content are re-hashed
  and bound to evaluation_digest_sha256; snapshot.policy_sha256 is NEVER trusted alone.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sys
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any, TypeVar

from core.domain._iso4217_generated import ISO4217_ACTIVE_FIAT_CODES
from core.domain.models import (
    SCHEMA_VERSION_V2,
    MarginCalcMode,
    PolicyIntegrityError,
    RiskProfile,
    utc_now,
)
from core.financial.decimal_math import (
    format_utc_rfc3339,
    parse_scaled_int,
    scaled_cmp,
    validate_utc_datetime,
)

SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
WORKERS_ARG_RE = re.compile(r"(?:--workers(?:=|\s+)|-w\s*)(\d+)")

_T = TypeVar("_T")


class PolicyState(StrEnum):
    """Three-state absorbing policy guard lifecycle."""

    UNINITIALIZED = "UNINITIALIZED"
    VERIFIED = "VERIFIED"
    COMPROMISED = "COMPROMISED"


@dataclass(frozen=True, slots=True)
class ProfileLimits:
    """Immutable risk-profile percentage limits (engineering defaults, ADR-0007)."""

    target_risk_pct: Decimal
    max_risk_pct: Decimal
    open_portfolio_cap_pct: Decimal
    dd_warn_pct: Decimal
    dd_reduce_pct: Decimal
    dd_freeze_pct: Decimal
    dd_hard_stop_pct: Decimal


@dataclass(frozen=True, slots=True)
class BrokerCurrencyExtension:
    """Governed non-ISO broker currency extension (default empty; e.g., CNH not enabled)."""

    extension_code: str
    broker_id: str
    settlement_currency: str
    governance_ref: str
    effective_from_utc: datetime
    expires_at_utc: datetime


@dataclass(frozen=True, slots=True)
class BrokerSymbolMapping:
    """Explicit broker-scoped FX symbol mapping (forbids string concatenation)."""

    broker_id: str
    mapping_ref: str
    broker_symbol: str
    base_currency: str
    counter_currency: str
    authorized_quote_sources: frozenset[str]


@dataclass(frozen=True, slots=True)
class TrustAnchor:
    """Independent deployment-level trust anchor (never sourced from policy file itself)."""

    expected_version: str
    expected_sha256: str
    source_tag: str


@dataclass(frozen=True, slots=True)
class RiskGovernancePolicyV2:
    """Deeply immutable Schema v2.0.0 risk governance policy."""

    schema_version: str
    policy_version: str
    policy_sha256: str
    supported_monetary_currencies: frozenset[str]
    currency_extensions: tuple[BrokerCurrencyExtension, ...]
    symbol_mappings: tuple[BrokerSymbolMapping, ...]
    authorized_fx_quote_sources: frozenset[str]
    fx_source_priority: tuple[str, ...]
    authorized_zero_spread_sources: frozenset[str]
    supported_margin_modes: frozenset[MarginCalcMode]
    parity_currency_pairs: frozenset[tuple[str, str]]
    max_broker_spec_age_seconds: int
    max_fx_quote_age_seconds: int
    max_spread_age_seconds: int
    max_cost_age_seconds: int
    max_clock_drift_seconds: int
    min_exec_uncertainty_samples: int
    max_approved_demo_lot: Decimal | None
    profile_limits: Mapping[RiskProfile, ProfileLimits]


def _canonicalize_value(val: Any) -> Any:
    if val is None or type(val) in (bool, int, str):
        return val
    if type(val) is Decimal:
        return format(val, "f")
    if type(val) is datetime:
        return format_utc_rfc3339(val)
    if isinstance(val, StrEnum):
        return val.value
    if type(val) is frozenset:
        items = [_canonicalize_value(x) for x in val]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")))
    if type(val) is tuple:
        return [_canonicalize_value(x) for x in val]
    if type(val) is MappingProxyType:
        return {
            (k.value if isinstance(k, StrEnum) else str(k)): _canonicalize_value(v)
            for k, v in val.items()
        }
    if isinstance(val, (ProfileLimits, BrokerCurrencyExtension, BrokerSymbolMapping)):
        return {
            slot: _canonicalize_value(getattr(val, slot))
            for slot in val.__slots__  # type: ignore[attr-defined]
        }
    raise PolicyIntegrityError(
        f"Non-canonical mutable or unsupported type in policy: {type(val).__name__}"
    )


def canonical_json_bytes_excluding_self_hash(policy: RiskGovernancePolicyV2) -> bytes:
    """Serialize policy canonically (RFC 8785 / JCS style), excluding self-field policy_sha256."""
    payload: dict[str, Any] = {}
    for slot in policy.__slots__:  # type: ignore[attr-defined]
        if slot == "policy_sha256":
            continue
        payload[slot] = _canonicalize_value(getattr(policy, slot))
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return encoded.encode("utf-8")


def compute_policy_content_sha256(policy: RiskGovernancePolicyV2) -> str:
    """Compute SHA-256 hex digest over actual canonical policy content."""
    return hashlib.sha256(canonical_json_bytes_excluding_self_hash(policy)).hexdigest()


def _assert_deep_immutable_types(policy: RiskGovernancePolicyV2) -> None:
    """Verify no mutable container or unexpected subclass replaced frozen fields."""
    if type(policy) is not RiskGovernancePolicyV2:
        raise PolicyIntegrityError("Policy object class tampered.")
    if type(policy.supported_monetary_currencies) is not frozenset:
        raise PolicyIntegrityError("supported_monetary_currencies must be frozenset.")
    if type(policy.currency_extensions) is not tuple:
        raise PolicyIntegrityError("currency_extensions must be tuple.")
    for ext in policy.currency_extensions:
        if type(ext) is not BrokerCurrencyExtension:
            raise PolicyIntegrityError("currency_extensions element tampered.")
    if type(policy.symbol_mappings) is not tuple:
        raise PolicyIntegrityError("symbol_mappings must be tuple.")
    for mapping in policy.symbol_mappings:
        if type(mapping) is not BrokerSymbolMapping:
            raise PolicyIntegrityError("symbol_mappings element tampered.")
        if type(mapping.authorized_quote_sources) is not frozenset:
            raise PolicyIntegrityError("mapping.authorized_quote_sources must be frozenset.")
    if type(policy.authorized_fx_quote_sources) is not frozenset:
        raise PolicyIntegrityError("authorized_fx_quote_sources must be frozenset.")
    if type(policy.fx_source_priority) is not tuple:
        raise PolicyIntegrityError("fx_source_priority must be tuple.")
    if type(policy.authorized_zero_spread_sources) is not frozenset:
        raise PolicyIntegrityError("authorized_zero_spread_sources must be frozenset.")
    if type(policy.supported_margin_modes) is not frozenset:
        raise PolicyIntegrityError("supported_margin_modes must be frozenset.")
    if type(policy.parity_currency_pairs) is not frozenset:
        raise PolicyIntegrityError("parity_currency_pairs must be frozenset.")
    if type(policy.profile_limits) is not MappingProxyType:
        raise PolicyIntegrityError("profile_limits must be MappingProxyType.")
    for prof_key, lim in policy.profile_limits.items():
        if type(prof_key) is not RiskProfile or type(lim) is not ProfileLimits:
            raise PolicyIntegrityError("profile_limits entry tampered.")


def _validate_policy_semantics(policy: RiskGovernancePolicyV2) -> None:
    """Validate structural and financial constraints of a governance policy."""
    _assert_deep_immutable_types(policy)
    if policy.schema_version != SCHEMA_VERSION_V2:
        raise PolicyIntegrityError(
            f"Unsupported policy schema_version: {policy.schema_version!r} "
            f"(expected {SCHEMA_VERSION_V2!r})."
        )
    if type(policy.policy_version) is not str or not policy.policy_version.strip():
        raise PolicyIntegrityError("policy_version must be a non-empty string.")
    for ccy in policy.supported_monetary_currencies:
        if ccy not in ISO4217_ACTIVE_FIAT_CODES:
            raise PolicyIntegrityError(
                f"supported_monetary_currencies contains non-fiat/invalid code: {ccy!r}."
            )
    if len(set(policy.fx_source_priority)) != len(policy.fx_source_priority):
        raise PolicyIntegrityError("fx_source_priority contains duplicate entries.")
    if frozenset(policy.fx_source_priority) != policy.authorized_fx_quote_sources:
        raise PolicyIntegrityError(
            "fx_source_priority must match authorized_fx_quote_sources exactly."
        )
    for ext in policy.currency_extensions:
        start_us = validate_utc_datetime(ext.effective_from_utc, field_name="effective_from_utc")
        end_us = validate_utc_datetime(ext.expires_at_utc, field_name="expires_at_utc")
        if end_us <= start_us:
            raise PolicyIntegrityError(
                "BrokerCurrencyExtension expires_at_utc <= effective_from_utc."
            )
    for ttl_name in (
        "max_broker_spec_age_seconds",
        "max_fx_quote_age_seconds",
        "max_spread_age_seconds",
        "max_cost_age_seconds",
        "max_clock_drift_seconds",
    ):
        val = getattr(policy, ttl_name)
        if type(val) is not int or val <= 0:
            raise PolicyIntegrityError(f"{ttl_name} must be positive int (not bool).")
    if (
        type(policy.min_exec_uncertainty_samples) is not int
        or policy.min_exec_uncertainty_samples < 1
    ):
        raise PolicyIntegrityError("min_exec_uncertainty_samples must be int >= 1.")
    if policy.max_approved_demo_lot is not None:
        lot_s = parse_scaled_int(policy.max_approved_demo_lot, field_name="max_approved_demo_lot")
        if lot_s.coeff <= 0:
            raise PolicyIntegrityError("max_approved_demo_lot must be > 0.")

    for prof in RiskProfile:
        if prof not in policy.profile_limits:
            raise PolicyIntegrityError(f"Missing profile_limits entry for {prof.value}.")
        lim = policy.profile_limits[prof]
        t_pct = parse_scaled_int(lim.target_risk_pct, field_name="target_risk_pct")
        m_pct = parse_scaled_int(lim.max_risk_pct, field_name="max_risk_pct")
        c_pct = parse_scaled_int(lim.open_portfolio_cap_pct, field_name="open_portfolio_cap_pct")
        one = parse_scaled_int("1", field_name="one")
        if not (
            t_pct.coeff > 0
            and scaled_cmp(t_pct, m_pct) <= 0
            and scaled_cmp(m_pct, c_pct) <= 0
            and scaled_cmp(c_pct, one) <= 0
        ):
            raise PolicyIntegrityError(f"Invalid risk pct ordering for profile {prof.value}.")
        dd_w = parse_scaled_int(lim.dd_warn_pct, field_name="dd_warn_pct")
        dd_r = parse_scaled_int(lim.dd_reduce_pct, field_name="dd_reduce_pct")
        dd_f = parse_scaled_int(lim.dd_freeze_pct, field_name="dd_freeze_pct")
        dd_h = parse_scaled_int(lim.dd_hard_stop_pct, field_name="dd_hard_stop_pct")
        if not (
            dd_w.coeff >= 0
            and scaled_cmp(dd_w, dd_r) < 0
            and scaled_cmp(dd_r, dd_f) < 0
            and scaled_cmp(dd_f, dd_h) < 0
            and scaled_cmp(dd_h, one) < 0
        ):
            raise PolicyIntegrityError(f"Invalid drawdown pct ordering for profile {prof.value}.")


def deep_clone_frozen_policy(policy: RiskGovernancePolicyV2) -> RiskGovernancePolicyV2:
    """Return a detached, freshly allocated, deeply immutable copy of policy."""
    _assert_deep_immutable_types(policy)
    exts = tuple(
        BrokerCurrencyExtension(
            extension_code=e.extension_code,
            broker_id=e.broker_id,
            settlement_currency=e.settlement_currency,
            governance_ref=e.governance_ref,
            effective_from_utc=e.effective_from_utc,
            expires_at_utc=e.expires_at_utc,
        )
        for e in policy.currency_extensions
    )
    mappings = tuple(
        BrokerSymbolMapping(
            broker_id=m.broker_id,
            mapping_ref=m.mapping_ref,
            broker_symbol=m.broker_symbol,
            base_currency=m.base_currency,
            counter_currency=m.counter_currency,
            authorized_quote_sources=frozenset(m.authorized_quote_sources),
        )
        for m in policy.symbol_mappings
    )
    limits_copy = MappingProxyType(
        {
            k: ProfileLimits(
                target_risk_pct=v.target_risk_pct,
                max_risk_pct=v.max_risk_pct,
                open_portfolio_cap_pct=v.open_portfolio_cap_pct,
                dd_warn_pct=v.dd_warn_pct,
                dd_reduce_pct=v.dd_reduce_pct,
                dd_freeze_pct=v.dd_freeze_pct,
                dd_hard_stop_pct=v.dd_hard_stop_pct,
            )
            for k, v in policy.profile_limits.items()
        }
    )
    return RiskGovernancePolicyV2(
        schema_version=policy.schema_version,
        policy_version=policy.policy_version,
        policy_sha256=policy.policy_sha256,
        supported_monetary_currencies=frozenset(policy.supported_monetary_currencies),
        currency_extensions=exts,
        symbol_mappings=mappings,
        authorized_fx_quote_sources=frozenset(policy.authorized_fx_quote_sources),
        fx_source_priority=tuple(policy.fx_source_priority),
        authorized_zero_spread_sources=frozenset(policy.authorized_zero_spread_sources),
        supported_margin_modes=frozenset(policy.supported_margin_modes),
        parity_currency_pairs=frozenset(policy.parity_currency_pairs),
        max_broker_spec_age_seconds=policy.max_broker_spec_age_seconds,
        max_fx_quote_age_seconds=policy.max_fx_quote_age_seconds,
        max_spread_age_seconds=policy.max_spread_age_seconds,
        max_cost_age_seconds=policy.max_cost_age_seconds,
        max_clock_drift_seconds=policy.max_clock_drift_seconds,
        min_exec_uncertainty_samples=policy.min_exec_uncertainty_samples,
        max_approved_demo_lot=policy.max_approved_demo_lot,
        profile_limits=limits_copy,
    )


def validate_single_worker_configuration(env: Mapping[str, str] | None = None) -> None:
    """Enforce strictly Single-Worker / Single-Process authority mode for Batch 1."""
    source = os.environ if env is None else env
    explicit_workers = source.get("AFTS_RISK_AUTHORITY_WORKERS")
    if explicit_workers is not None and explicit_workers.strip() != "1":
        raise PolicyIntegrityError(
            "MULTI_WORKER_NOT_AUTHORIZED_IN_BATCH_1: "
            f"AFTS_RISK_AUTHORITY_WORKERS={explicit_workers!r}"
        )
    for var_name in ("WEB_CONCURRENCY", "UVICORN_WORKERS", "GUNICORN_WORKERS"):
        raw = source.get(var_name)
        if raw is not None and raw.strip() != "":
            if raw.strip() != "1":
                raise PolicyIntegrityError(
                    f"MULTI_WORKER_NOT_AUTHORIZED_IN_BATCH_1: {var_name}={raw!r}"
                )
    for cmd_var in ("GUNICORN_CMD_ARGS", "UVICORN_CMD_ARGS"):
        cmd_val = source.get(cmd_var, "")
        for match in WORKERS_ARG_RE.finditer(cmd_val):
            if int(match.group(1)) != 1:
                raise PolicyIntegrityError(
                    "MULTI_WORKER_NOT_AUTHORIZED_IN_BATCH_1: "
                    f"{cmd_var} requests workers={match.group(1)}"
                )


class SingleInstanceLock:
    """Cross-platform non-blocking exclusive OS single-instance lock (Windows + POSIX)."""

    def __init__(self, lock_path: Path) -> None:
        self._lock_path = lock_path
        self._fh: Any = None
        self._acquired = False

    @property
    def acquired(self) -> bool:
        return self._acquired

    def acquire(self) -> None:
        if self._acquired:
            return
        try:
            self._lock_path.parent.mkdir(parents=True, exist_ok=True)
            fh = open(self._lock_path, "a+b")  # noqa: SIM115
            fh.seek(0)
            if fh.read(1) == b"":
                fh.write(b"1")
                fh.flush()
            fh.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._fh = fh
            self._acquired = True
        except OSError as exc:
            if "fh" in locals() and fh is not None:
                try:
                    fh.close()
                except OSError:
                    pass
            raise PolicyIntegrityError(
                f"SINGLE_INSTANCE_LOCK_FAILED: cannot acquire exclusive lock "
                f"{self._lock_path}: {exc}"
            ) from exc

    def release(self) -> None:
        if not self._acquired or self._fh is None:
            return
        try:
            self._fh.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        finally:
            try:
                self._fh.close()
            finally:
                self._fh = None
                self._acquired = False

    def __enter__(self) -> SingleInstanceLock:
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


class PolicyGuard:
    """Thread-safe single-worker policy guard with absorbing one-way kill latch (F-034)."""

    def __init__(
        self,
        *,
        on_compromise: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._state = PolicyState.UNINITIALIZED
        self._anchor: TrustAnchor | None = None
        self._policy: RiskGovernancePolicyV2 | None = None
        self._compromise_event: dict[str, Any] | None = None
        self._on_compromise = on_compromise

    @property
    def state(self) -> PolicyState:
        with self._lock:
            return self._state

    @property
    def compromise_event(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._compromise_event) if self._compromise_event is not None else None

    def is_ready(self) -> bool:
        with self._lock:
            return self._state == PolicyState.VERIFIED and self._policy is not None

    def _trip_latch_locked(self, reason: str, computed_sha256: str | None) -> None:
        if self._state == PolicyState.COMPROMISED:
            return
        self._state = PolicyState.COMPROMISED
        self._policy = None
        event = {
            "event": "POLICY_INTEGRITY_COMPROMISED",
            "utc_now": format_utc_rfc3339(utc_now()),
            "pid": os.getpid(),
            "expected_version": self._anchor.expected_version if self._anchor else None,
            "expected_sha256": self._anchor.expected_sha256 if self._anchor else None,
            "computed_sha256": computed_sha256,
            "reason": reason,
        }
        self._compromise_event = event
        if self._on_compromise is not None:
            try:
                self._on_compromise(dict(event))
            except Exception:  # noqa: S110  # shutdown hook must never break latch
                pass

    def initialize(
        self,
        policy: RiskGovernancePolicyV2,
        anchor: TrustAnchor,
        *,
        env: Mapping[str, str] | None = None,
        enforce_single_worker: bool = True,
    ) -> None:
        """One-time startup verification. Transitions UNINITIALIZED -> VERIFIED or COMPROMISED."""
        with self._lock:
            if self._state == PolicyState.COMPROMISED:
                raise PolicyIntegrityError("COMPROMISED_LATCH_ACTIVE: process restart required.")
            if self._state == PolicyState.VERIFIED:
                raise PolicyIntegrityError("POLICY_ALREADY_VERIFIED: runtime reload forbidden.")
            try:
                if enforce_single_worker:
                    validate_single_worker_configuration(env)
                if type(anchor) is not TrustAnchor:
                    raise PolicyIntegrityError("Invalid TrustAnchor instance.")
                if not anchor.expected_version.strip():
                    raise PolicyIntegrityError("TrustAnchor expected_version must be non-empty.")
                if not SHA256_HEX_RE.fullmatch(anchor.expected_sha256):
                    raise PolicyIntegrityError(
                        "TrustAnchor expected_sha256 must be 64 lowercase hex chars."
                    )
                self._anchor = TrustAnchor(
                    expected_version=anchor.expected_version,
                    expected_sha256=anchor.expected_sha256,
                    source_tag=anchor.source_tag,
                )
                detached = deep_clone_frozen_policy(policy)
                _validate_policy_semantics(detached)
                computed = compute_policy_content_sha256(detached)
                if not hmac.compare_digest(computed, self._anchor.expected_sha256):
                    raise PolicyIntegrityError(
                        "Policy SHA-256 mismatch against TrustAnchor "
                        f"({computed} != {self._anchor.expected_sha256})."
                    )
                if detached.policy_version != self._anchor.expected_version:
                    raise PolicyIntegrityError(
                        f"Policy version mismatch ({detached.policy_version!r} "
                        f"!= {self._anchor.expected_version!r})."
                    )
                self._policy = detached
                self._state = PolicyState.VERIFIED
            except Exception as exc:
                self._trip_latch_locked(f"STARTUP_VERIFY_FAILED:{type(exc).__name__}:{exc}", None)
                if isinstance(exc, PolicyIntegrityError):
                    raise
                raise PolicyIntegrityError(f"Policy startup verification failed: {exc}") from exc

    def acquire_verified_snapshot(
        self,
        *,
        env: Mapping[str, str] | None = None,
    ) -> tuple[RiskGovernancePolicyV2, str] | None:
        """Verify live policy under RLock and return detached snapshot + actual content SHA-256."""
        source = os.environ if env is None else env
        with self._lock:
            if self._state != PolicyState.VERIFIED or self._policy is None or self._anchor is None:
                if self._state == PolicyState.UNINITIALIZED:
                    self._trip_latch_locked("EVAL_BEFORE_INIT", None)
                return None
            try:
                _validate_policy_semantics(self._policy)
                computed = compute_policy_content_sha256(self._policy)
                env_sha = source.get("AFTS_RISK_POLICY_SHA256")
                if env_sha is not None and not hmac.compare_digest(
                    env_sha, self._anchor.expected_sha256
                ):
                    self._trip_latch_locked("RUNTIME_TRUST_ANCHOR_DRIFT", env_sha)
                    return None
                if not hmac.compare_digest(computed, self._anchor.expected_sha256):
                    self._trip_latch_locked("LIVE_POLICY_HASH_MISMATCH", computed)
                    return None
                if self._policy.policy_version != self._anchor.expected_version:
                    self._trip_latch_locked("LIVE_POLICY_VERSION_MISMATCH", computed)
                    return None
                snapshot = deep_clone_frozen_policy(self._policy)
                snap_sha = compute_policy_content_sha256(snapshot)
                if not hmac.compare_digest(snap_sha, self._anchor.expected_sha256):
                    self._trip_latch_locked("SNAPSHOT_CLONE_HASH_MISMATCH", snap_sha)
                    return None
                return snapshot, snap_sha
            except Exception as exc:
                self._trip_latch_locked(f"VERIFY_EXCEPTION:{type(exc).__name__}", None)
                return None

    def verify_and_authorize_atomic(
        self,
        snapshot: RiskGovernancePolicyV2,
        expected_policy_content_sha256: str,
        expected_eval_digest_sha256: str,
        recompute_eval_digest: Callable[[str], str],
        commit_fn: Callable[[RiskGovernancePolicyV2, str], _T],
        *,
        approved: bool,
        env: Mapping[str, str] | None = None,
    ) -> _T:
        """P7 atomic boundary: re-hashes BOTH live policy AND actual snapshot payload."""
        source = os.environ if env is None else env
        with self._lock:
            if self._state != PolicyState.VERIFIED or self._policy is None or self._anchor is None:
                raise PolicyIntegrityError("COMPROMISED_LATCH_ACTIVE")
            try:
                _validate_policy_semantics(self._policy)
                live_sha = compute_policy_content_sha256(self._policy)
                _validate_policy_semantics(snapshot)
                snap_sha = compute_policy_content_sha256(snapshot)
            except Exception as exc:
                self._trip_latch_locked(f"P7_STRUCTURE_INVALID:{type(exc).__name__}", None)
                raise PolicyIntegrityError("POLICY_OR_SNAPSHOT_CONTENT_COMPROMISED") from exc

            env_sha = source.get("AFTS_RISK_POLICY_SHA256")
            if env_sha is not None and not hmac.compare_digest(
                env_sha, self._anchor.expected_sha256
            ):
                self._trip_latch_locked("RUNTIME_TRUST_ANCHOR_DRIFT", env_sha)
                raise PolicyIntegrityError("TRUST_ANCHOR_DRIFT")

            hashes_ok = (
                hmac.compare_digest(live_sha, self._anchor.expected_sha256)
                and hmac.compare_digest(snap_sha, self._anchor.expected_sha256)
                and hmac.compare_digest(live_sha, snap_sha)
                and self._policy.policy_version == self._anchor.expected_version
                and snapshot.policy_version == self._anchor.expected_version
                and self._policy.schema_version == SCHEMA_VERSION_V2
                and snapshot.schema_version == SCHEMA_VERSION_V2
            )
            if not hashes_ok:
                self._trip_latch_locked("P7_CONTENT_HASH_MISMATCH", snap_sha)
                raise PolicyIntegrityError("POLICY_OR_SNAPSHOT_CONTENT_COMPROMISED")

            if not approved:
                raise PolicyIntegrityError("CANNOT_AUTHORIZE_UNAPPROVED_RESULT")

            recomputed_eval_digest = recompute_eval_digest(snap_sha)
            if not (
                hmac.compare_digest(expected_policy_content_sha256, snap_sha)
                and hmac.compare_digest(expected_eval_digest_sha256, recomputed_eval_digest)
            ):
                self._trip_latch_locked(
                    "EVALUATION_RESULT_BINDING_MISMATCH", recomputed_eval_digest
                )
                raise PolicyIntegrityError("EVALUATION_RESULT_BINDING_MISMATCH")

            return commit_fn(snapshot, snap_sha)


# Module-private production guard instance (NO hardcoded fallback policy).
_PRODUCTION_GUARD = PolicyGuard()


def get_production_policy_guard() -> PolicyGuard:
    """Return the process-wide production PolicyGuard (Single-Worker Batch 1)."""
    return _PRODUCTION_GUARD
