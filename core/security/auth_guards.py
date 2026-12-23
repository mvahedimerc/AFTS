"""Phase 1 security, audit event, and authorization-binding foundations.

NOTE: Production IFC-07 networking, DPAPI key storage, and MQL5 mutual
challenge-response belong strictly to Phase 2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from core.domain.models import (
    ExecutionAuthorization,
    RiskAuthorization,
    RiskRejectionCode,
    new_id,
    utc_now,
)
from core.logging.structured import get_correlation_id, redact_value


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Immutable redacted audit event schema (compatible with future P9/P13 tables)."""

    event_id: UUID
    event_type: str
    actor: str
    correlation_id: str
    occurred_at_utc: datetime
    payload: dict[str, Any] = field(default_factory=dict)


def build_audit_event(
    event_type: str,
    actor: str,
    payload: dict[str, Any] | None = None,
    *,
    correlation_id: str | None = None,
) -> AuditEvent:
    """Create a redacted, correlation-tagged UTC audit event."""
    if not event_type or not actor:
        raise ValueError("event_type and actor must be non-empty.")
    clean_payload = redact_value(payload or {})
    return AuditEvent(
        event_id=new_id(),
        event_type=event_type.strip().upper(),
        actor=actor.strip(),
        correlation_id=correlation_id or get_correlation_id(),
        occurred_at_utc=utc_now(),
        payload=clean_payload if isinstance(clean_payload, dict) else {"value": clean_payload},
    )


@dataclass(frozen=True, slots=True)
class AuthValidationResult:
    valid: bool
    code: RiskRejectionCode | None = None
    reason: str | None = None


def validate_execution_authorization_binding(
    *,
    exec_auth: ExecutionAuthorization | None,
    risk_auth: RiskAuthorization | None,
    current_broker_spec_version: str,
    current_mandate_version: str,
    current_data_version: str,
    requested_entry_price: Decimal,
    requested_stop_loss: Decimal,
    requested_volume: Decimal,
    seen_nonces: set[str],
    now_utc: datetime | None = None,
) -> AuthValidationResult:
    """Validate strict binding & separation of RiskAuthorization vs ExecutionAuthorization."""
    if risk_auth is None:
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_MISSING_RISK_AUTH,
            "RiskAuthorization is required.",
        )
    if exec_auth is None:
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_MISSING_RISK_AUTH,
            "ExecutionAuthorization is required.",
        )
    if exec_auth.risk_auth_id != risk_auth.risk_auth_id:
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_PARAM_MISMATCH,
            "ExecutionAuthorization.risk_auth_id does not match RiskAuthorization.",
        )

    now = now_utc or utc_now()
    if now > risk_auth.expires_at_utc or now > exec_auth.expires_at_utc:
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_EXPIRED,
            "Authorization has expired.",
        )

    if risk_auth.nonce in seen_nonces:
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_REPLAY,
            "Replayed RiskAuthorization nonce.",
        )

    if (
        risk_auth.broker_spec_version != current_broker_spec_version
        or exec_auth.broker_spec_version != current_broker_spec_version
    ):
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_STALE_BROKER_SPEC,
            "Broker spec changed after authorization.",
        )

    if (
        risk_auth.mandate_version != current_mandate_version
        or exec_auth.mandate_version != current_mandate_version
    ):
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_STALE_MANDATE,
            "Mandate version changed after authorization.",
        )

    if (
        risk_auth.data_version != current_data_version
        or exec_auth.data_version != current_data_version
    ):
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_STALE_DATA,
            "Market data version changed after authorization.",
        )

    if (
        risk_auth.entry_price != requested_entry_price
        or exec_auth.entry_price != requested_entry_price
        or risk_auth.stop_loss != requested_stop_loss
        or exec_auth.stop_loss != requested_stop_loss
        or risk_auth.approved_volume != requested_volume
        or exec_auth.volume != requested_volume
    ):
        return AuthValidationResult(
            False,
            RiskRejectionCode.ERR_AUTH_PARAM_MISMATCH,
            "Requested entry, stop-loss, or volume does not match bound authorizations.",
        )

    return AuthValidationResult(True)
