"""Phase 2 append-only broker capability profile persistence tables.

Revision ID: 0002_broker_capability_profiles
Revises: 0001_phase1_foundation
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_broker_capability_profiles"
down_revision: str | None = "0001_phase1_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "broker_capability_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("broker_id", sa.String(length=64), nullable=False),
        sa.Column("broker_company", sa.String(length=160), nullable=False),
        sa.Column("broker_server", sa.String(length=128), nullable=False),
        sa.Column("account_id_masked", sa.String(length=32), nullable=False),
        sa.Column("account_binding_digest", sa.String(length=64), nullable=False),
        sa.Column("account_binding_scheme", sa.String(length=32), nullable=False),
        sa.Column("account_currency", sa.String(length=16), nullable=False),
        sa.Column("account_type", sa.String(length=32), nullable=False),
        sa.Column("terminal_id", sa.String(length=128), nullable=False),
        sa.Column("profile_version", sa.String(length=64), nullable=False),
        sa.Column("source_status", sa.String(length=32), nullable=False),
        sa.Column("symbol_count", sa.Integer(), nullable=False),
        sa.Column(
            "is_complete",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("raw_content_sha256", sa.String(length=64), nullable=False),
        sa.Column("redacted_content_sha256", sa.String(length=64), nullable=False),
        sa.Column("captured_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "persisted_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_broker_capability_profiles"),
        sa.UniqueConstraint(
            "broker_id",
            "broker_server",
            "terminal_id",
            "account_binding_digest",
            "profile_version",
            "raw_content_sha256",
            name="uq_bcp_binding_version_digest",
        ),
        sa.CheckConstraint("is_complete = true", name="ck_bcp_is_complete_true"),
        sa.CheckConstraint("symbol_count > 0", name="ck_bcp_symbol_count_pos"),
        sa.CheckConstraint("length(raw_content_sha256) = 64", name="ck_bcp_raw_digest_len"),
        sa.CheckConstraint(
            "length(redacted_content_sha256) = 64",
            name="ck_bcp_redacted_digest_len",
        ),
        sa.CheckConstraint(
            "length(account_binding_digest) = 64",
            name="ck_bcp_binding_digest_len",
        ),
        sa.CheckConstraint(
            "account_binding_scheme IN ('HMAC_SHA256', 'SHA256_DOMAIN_SCOPED')",
            name="ck_bcp_binding_scheme",
        ),
        sa.CheckConstraint(
            "source_status IN ('LIVE_MT5_READ_ONLY', 'SIMULATED')",
            name="ck_bcp_source_status",
        ),
    )
    op.create_index(
        "ix_bcp_latest_lookup",
        "broker_capability_profiles",
        [
            "broker_id",
            "broker_server",
            "terminal_id",
            "account_binding_digest",
            "captured_at_utc",
            "persisted_at_utc",
        ],
    )
    op.create_index(
        "ix_bcp_captured_at_utc",
        "broker_capability_profiles",
        ["captured_at_utc"],
    )
    op.create_index(
        "ix_bcp_redacted_sha256",
        "broker_capability_profiles",
        ["redacted_content_sha256"],
    )

    op.create_table(
        "broker_profile_symbols",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("base_currency", sa.String(length=16), nullable=True),
        sa.Column("quote_currency", sa.String(length=16), nullable=True),
        sa.Column("profit_currency", sa.String(length=16), nullable=True),
        sa.Column("margin_currency", sa.String(length=16), nullable=True),
        sa.Column("digits", sa.Integer(), nullable=True),
        sa.Column("point", sa.String(length=64), nullable=True),
        sa.Column("trade_tick_size", sa.String(length=64), nullable=True),
        sa.Column("trade_tick_value", sa.String(length=64), nullable=True),
        sa.Column("contract_size", sa.String(length=64), nullable=True),
        sa.Column("volume_min", sa.String(length=64), nullable=True),
        sa.Column("volume_max", sa.String(length=64), nullable=True),
        sa.Column("volume_step", sa.String(length=64), nullable=True),
        sa.Column("volume_limit", sa.String(length=64), nullable=True),
        sa.Column("stops_level", sa.String(length=64), nullable=True),
        sa.Column("freeze_level", sa.String(length=64), nullable=True),
        sa.Column("trade_mode", sa.String(length=32), nullable=True),
        sa.Column("calculation_mode", sa.String(length=32), nullable=True),
        sa.Column("execution_mode", sa.String(length=32), nullable=True),
        sa.Column("filling_mode", sa.String(length=32), nullable=True),
        sa.Column("expiration_mode", sa.String(length=32), nullable=True),
        sa.Column("swap_mode", sa.String(length=32), nullable=True),
        sa.Column("swap_long", sa.String(length=64), nullable=True),
        sa.Column("swap_short", sa.String(length=64), nullable=True),
        sa.Column("margin_initial", sa.String(length=64), nullable=True),
        sa.Column("margin_maintenance", sa.String(length=64), nullable=True),
        sa.Column("allowed_order_types_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["broker_capability_profiles.id"],
            name="fk_bps_profile_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_broker_profile_symbols"),
        sa.UniqueConstraint("profile_id", "symbol", name="uq_bps_profile_symbol"),
    )
    op.create_index(
        "ix_bps_profile_id",
        "broker_profile_symbols",
        ["profile_id"],
    )
    op.create_index(
        "ix_bps_symbol",
        "broker_profile_symbols",
        ["symbol"],
    )


def downgrade() -> None:
    op.drop_index("ix_bps_symbol", table_name="broker_profile_symbols")
    op.drop_index("ix_bps_profile_id", table_name="broker_profile_symbols")
    op.drop_table("broker_profile_symbols")
    op.drop_index("ix_bcp_redacted_sha256", table_name="broker_capability_profiles")
    op.drop_index("ix_bcp_captured_at_utc", table_name="broker_capability_profiles")
    op.drop_index("ix_bcp_latest_lookup", table_name="broker_capability_profiles")
    op.drop_table("broker_capability_profiles")
