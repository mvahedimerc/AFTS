"""Fail-closed environment-based configuration (Phase 1 — zero secrets hardcoded)."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.domain._iso4217_generated import ISO4217_ACTIVE_FIAT_CODES

_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


class Settings(BaseSettings):
    """Validated runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    afts_env: Literal["development", "test", "staging", "production"] = "development"
    afts_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    afts_log_format: Literal["json", "text"] = "json"

    # Hard Phase 1 safety guards — execution/live trading MUST remain disabled.
    afts_trading_enabled: bool = False
    afts_execution_mode: Literal["DISABLED", "READ_ONLY"] = "DISABLED"
    afts_allow_live_mode: bool = False

    # Batch 1 Single-Worker authority & external policy trust-anchor metadata (no secrets).
    afts_risk_authority_workers: int = Field(default=1, ge=1, le=1)
    afts_risk_policy_version: str | None = None
    afts_risk_policy_sha256: str | None = None

    # Database connection (required for /ready and migrations; supplied via env).
    database_url: SecretStr | None = None

    # API host/port & CORS allowlist (loopback default).
    afts_api_host: str = "127.0.0.1"
    afts_api_port: int = Field(default=8000, ge=1, le=65535)
    afts_cors_allowed_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    # Phase 2 optional read-only MT5 / broker identity binding (NO secrets; default None).
    afts_mt5_terminal_path: str | None = None
    afts_mt5_data_dir: str | None = None
    afts_broker_id: str | None = None
    afts_broker_server: str | None = None
    afts_account_login: str | None = None
    afts_terminal_id: str | None = None
    afts_quote_max_age_seconds: int = Field(default=15, ge=1, le=3600)
    afts_profile_max_age_seconds: int = Field(default=3600, ge=60, le=86400)
    afts_profile_capture_cooldown_seconds: int = Field(default=300, ge=10, le=86400)
    afts_profile_binding_key: SecretStr | None = None

    afts_account_currency: str = Field(default="USD", min_length=3, max_length=3)

    @field_validator("afts_account_currency")
    @classmethod
    def _validate_iso_currency(cls, value: str) -> str:
        code = value.strip().upper()
        if code not in ISO4217_ACTIVE_FIAT_CODES:
            raise ValueError(
                f"AFTS_ACCOUNT_CURRENCY {value!r} is not an active ISO-4217 fiat currency."
            )
        return code

    @field_validator("afts_risk_authority_workers", mode="before")
    @classmethod
    def _reject_bool_workers(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("AFTS_RISK_AUTHORITY_WORKERS must be integer 1, not boolean.")
        return value

    @field_validator("afts_risk_policy_version")
    @classmethod
    def _validate_policy_version(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("AFTS_RISK_POLICY_VERSION cannot be empty/whitespace.")
        return stripped

    @field_validator("afts_risk_policy_sha256")
    @classmethod
    def _validate_policy_sha256(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not _SHA256_HEX_RE.fullmatch(stripped):
            raise ValueError("AFTS_RISK_POLICY_SHA256 must be 64 lowercase hex characters.")
        return stripped

    @field_validator("afts_profile_binding_key")
    @classmethod
    def _validate_profile_binding_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not raw:
            return None
        if len(raw.encode("utf-8")) < 32:
            raise ValueError("AFTS_PROFILE_BINDING_KEY must be at least 32 UTF-8 bytes.")
        return SecretStr(raw)

    @model_validator(mode="after")
    def _enforce_phase1_safety(self) -> Settings:
        if self.afts_trading_enabled:
            raise ValueError("Phase 1 invariant violation: AFTS_TRADING_ENABLED must remain false.")
        if self.afts_allow_live_mode:
            raise ValueError("Phase 1 invariant violation: AFTS_ALLOW_LIVE_MODE must remain false.")
        if self.afts_risk_authority_workers != 1:
            raise ValueError(
                "MULTI_WORKER_NOT_AUTHORIZED_IN_BATCH_1: AFTS_RISK_AUTHORITY_WORKERS must be 1."
            )
        if self.afts_api_host.strip().lower() not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError(
                "LOOPBACK_ONLY_VIOLATION: AFTS_API_HOST must be 127.0.0.1, localhost, or ::1."
            )
        if "*" in self.cors_origins_list():
            raise ValueError("Wildcard CORS origin '*' is forbidden.")
        return self

    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.afts_cors_allowed_origins.split(",")
            if origin.strip()
        ]

    def require_database_url(self) -> str:
        if self.database_url is None or not self.database_url.get_secret_value().strip():
            raise RuntimeError("DATABASE_URL is not configured.")
        return self.database_url.get_secret_value().strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated Settings instance."""
    return Settings()
