"""Fail-closed environment-based configuration (Phase 1 — zero secrets hardcoded)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # Database connection (required for /ready and migrations; supplied via env).
    database_url: SecretStr | None = None

    # API host/port & CORS allowlist (loopback default).
    afts_api_host: str = "127.0.0.1"
    afts_api_port: int = Field(default=8000, ge=1, le=65535)
    afts_cors_allowed_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    afts_account_currency: str = Field(default="USD", min_length=3, max_length=3)

    @field_validator("afts_account_currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        if not value.isalpha():
            raise ValueError("AFTS_ACCOUNT_CURRENCY must be a 3-letter ISO currency code.")
        return value.upper()

    @model_validator(mode="after")
    def _enforce_phase1_safety(self) -> Settings:
        if self.afts_trading_enabled:
            raise ValueError("Phase 1 invariant violation: AFTS_TRADING_ENABLED must remain false.")
        if self.afts_allow_live_mode:
            raise ValueError("Phase 1 invariant violation: AFTS_ALLOW_LIVE_MODE must remain false.")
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
