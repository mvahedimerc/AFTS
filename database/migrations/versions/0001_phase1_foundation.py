"""Phase 1 engineering foundation tables (reversible initial migration).

Revision ID: 0001_phase1_foundation
Revises: None
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_phase1_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "system_meta",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "updated_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key", name="pk_system_meta"),
    )

    op.create_table(
        "audit_events",
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name="pk_audit_events"),
    )
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])
    op.create_index("ix_audit_events_correlation_id", "audit_events", ["correlation_id"])
    op.create_index("ix_audit_events_occurred_at_utc", "audit_events", ["occurred_at_utc"])

    op.create_table(
        "mandate_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("profile", sa.String(length=32), nullable=False),
        sa.Column("base_capital", sa.Numeric(precision=28, scale=8), nullable=False),
        sa.Column("account_currency", sa.String(length=3), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approved_by", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_mandate_versions"),
        sa.UniqueConstraint("account_id", "version_number", name="uq_mandate_account_version"),
    )
    op.create_index("ix_mandate_versions_account_id", "mandate_versions", ["account_id"])

    op.create_table(
        "broker_spec_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("spec_version", sa.String(length=64), nullable=False),
        sa.Column("profit_calc_mode", sa.String(length=32), nullable=False),
        sa.Column("volume_min", sa.Numeric(precision=28, scale=8), nullable=True),
        sa.Column("volume_max", sa.Numeric(precision=28, scale=8), nullable=True),
        sa.Column("volume_step", sa.Numeric(precision=28, scale=8), nullable=True),
        sa.Column("symbol_volume_limit", sa.Numeric(precision=28, scale=8), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "captured_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_broker_spec_snapshots"),
        sa.UniqueConstraint("symbol", "spec_version", name="uq_broker_spec_symbol_version"),
    )
    op.create_index("ix_broker_spec_snapshots_symbol", "broker_spec_snapshots", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_broker_spec_snapshots_symbol", table_name="broker_spec_snapshots")
    op.drop_table("broker_spec_snapshots")
    op.drop_index("ix_mandate_versions_account_id", table_name="mandate_versions")
    op.drop_table("mandate_versions")
    op.drop_index("ix_audit_events_occurred_at_utc", table_name="audit_events")
    op.drop_index("ix_audit_events_correlation_id", table_name="audit_events")
    op.drop_index("ix_audit_events_event_type", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("system_meta")
