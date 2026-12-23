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
    DateTime,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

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
