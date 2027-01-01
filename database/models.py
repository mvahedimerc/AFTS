"""Phase 1 foundational ORM models ONLY.

Deliberately excludes full P9 trading ledger, order state machine, and atomic
risk reservation tables (scheduled for Phase 3–4). Designed to remain forward-
compatible with future P9/P13 schema expansion.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base


class SystemMeta(Base):
    """Schema & runtime governance metadata."""

    __tablename__ = "system_meta"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class AuditEventRecord(Base):
    """Append-only foundation audit log (never stores raw secrets)."""

    __tablename__ = "audit_events"

    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    occurred_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class MandateVersionStub(Base):
    """Versioned mandate foundation compatible with future P0/P9 expansion."""

    __tablename__ = "mandate_versions"
    __table_args__ = (
        UniqueConstraint("account_id", "version_number", name="uq_mandate_account_version"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    profile: Mapped[str] = mapped_column(String(32), nullable=False)
    base_capital: Mapped[Any] = mapped_column(Numeric(28, 8), nullable=False)
    account_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approved_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class BrokerSpecSnapshotStub(Base):
    """Broker spec snapshot placeholder compatible with future P1.5 discovery."""

    __tablename__ = "broker_spec_snapshots"
    __table_args__ = (
        UniqueConstraint("symbol", "spec_version", name="uq_broker_spec_symbol_version"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    spec_version: Mapped[str] = mapped_column(String(64), nullable=False)
    profit_calc_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    volume_min: Mapped[Any | None] = mapped_column(Numeric(28, 8), nullable=True)
    volume_max: Mapped[Any | None] = mapped_column(Numeric(28, 8), nullable=True)
    volume_step: Mapped[Any | None] = mapped_column(Numeric(28, 8), nullable=True)
    symbol_volume_limit: Mapped[Any | None] = mapped_column(Numeric(28, 8), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    captured_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class BrokerCapabilityProfileRecord(Base):
    """Append-only Phase 2 broker capability profile snapshot (no raw login/secrets)."""

    __tablename__ = "broker_capability_profiles"
    __table_args__ = (
        UniqueConstraint(
            "broker_id",
            "broker_server",
            "terminal_id",
            "account_binding_digest",
            "profile_version",
            "raw_content_sha256",
            name="uq_bcp_binding_version_digest",
        ),
        CheckConstraint("is_complete = true", name="ck_bcp_is_complete_true"),
        CheckConstraint("symbol_count > 0", name="ck_bcp_symbol_count_pos"),
        CheckConstraint("length(raw_content_sha256) = 64", name="ck_bcp_raw_digest_len"),
        CheckConstraint(
            "length(redacted_content_sha256) = 64",
            name="ck_bcp_redacted_digest_len",
        ),
        CheckConstraint(
            "length(account_binding_digest) = 64",
            name="ck_bcp_binding_digest_len",
        ),
        CheckConstraint(
            "account_binding_scheme IN ('HMAC_SHA256', 'SHA256_DOMAIN_SCOPED')",
            name="ck_bcp_binding_scheme",
        ),
        CheckConstraint(
            "source_status IN ('LIVE_MT5_READ_ONLY', 'SIMULATED')",
            name="ck_bcp_source_status",
        ),
        Index(
            "ix_bcp_latest_lookup",
            "broker_id",
            "broker_server",
            "terminal_id",
            "account_binding_digest",
            "captured_at_utc",
            "persisted_at_utc",
        ),
        Index("ix_bcp_captured_at_utc", "captured_at_utc"),
        Index("ix_bcp_redacted_sha256", "redacted_content_sha256"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    broker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    broker_company: Mapped[str] = mapped_column(String(160), nullable=False)
    broker_server: Mapped[str] = mapped_column(String(128), nullable=False)
    account_id_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    account_binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    account_binding_scheme: Mapped[str] = mapped_column(String(32), nullable=False)
    account_currency: Mapped[str] = mapped_column(String(16), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)
    terminal_id: Mapped[str] = mapped_column(String(128), nullable=False)
    profile_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_status: Mapped[str] = mapped_column(String(32), nullable=False)
    symbol_count: Mapped[int] = mapped_column(Integer, nullable=False)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    redacted_content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    captured_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    persisted_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    symbols: Mapped[list[BrokerProfileSymbolRecord]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="BrokerProfileSymbolRecord.symbol",
    )


class BrokerProfileSymbolRecord(Base):
    """Normalized 27-field SymbolSpecDTO row preserving exact Decimal strings."""

    __tablename__ = "broker_profile_symbols"
    __table_args__ = (
        UniqueConstraint("profile_id", "symbol", name="uq_bps_profile_symbol"),
        Index("ix_bps_symbol", "symbol"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey("broker_capability_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    base_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    quote_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    profit_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    margin_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    digits: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Stored as validated exact decimal text to preserve scale & trailing zeros
    # identically across PostgreSQL/SQLite without float or scale-normalization drift.
    point: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trade_tick_size: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trade_tick_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contract_size: Mapped[str | None] = mapped_column(String(64), nullable=True)
    volume_min: Mapped[str | None] = mapped_column(String(64), nullable=True)
    volume_max: Mapped[str | None] = mapped_column(String(64), nullable=True)
    volume_step: Mapped[str | None] = mapped_column(String(64), nullable=True)
    volume_limit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stops_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    freeze_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trade_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    calculation_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    execution_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    filling_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expiration_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    swap_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    swap_long: Mapped[str | None] = mapped_column(String(64), nullable=True)
    swap_short: Mapped[str | None] = mapped_column(String(64), nullable=True)
    margin_initial: Mapped[str | None] = mapped_column(String(64), nullable=True)
    margin_maintenance: Mapped[str | None] = mapped_column(String(64), nullable=True)
    allowed_order_types_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    profile: Mapped[BrokerCapabilityProfileRecord] = relationship(back_populates="symbols")
