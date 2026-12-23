"""Structured JSON logging with correlation ID propagation and secret redaction."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

_CORRELATION_ID: ContextVar[str] = ContextVar("afts_correlation_id", default="unset")

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "hmac_key",
        "private_key",
        "database_url",
        "dsn",
        "cookie",
    }
)

_SECRET_PATTERN = re.compile(
    r"(?i)(password|secret|token|api[_-]?key|authorization)\s*[:=]\s*[^\s,;\"']+"
)


def get_correlation_id() -> str:
    return _CORRELATION_ID.get()


def set_correlation_id(value: str | None = None) -> str:
    cid = value.strip() if value and value.strip() else str(uuid4())
    _CORRELATION_ID.set(cid)
    return cid


def redact_value(obj: Any) -> Any:
    """Recursively redact sensitive keys and inline secret patterns before logging."""
    if isinstance(obj, dict):
        sanitized: dict[str, Any] = {}
        for key, value in obj.items():
            if str(key).lower() in _SENSITIVE_KEYS:
                sanitized[str(key)] = "[REDACTED]"
            else:
                sanitized[str(key)] = redact_value(value)
        return sanitized
    if isinstance(obj, list):
        return [redact_value(item) for item in obj]
    if isinstance(obj, str):
        return _SECRET_PATTERN.sub(lambda m: f"{m.group(1)}=[REDACTED]", obj)
    return obj


class JsonLogFormatter(logging.Formatter):
    """Deterministic single-line UTC JSON formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": get_correlation_id(),
            "message": redact_value(record.getMessage()),
        }
        extra_data = getattr(record, "afts_data", None)
        if extra_data is not None:
            payload["data"] = redact_value(extra_data)
        if record.exc_info:
            payload["exception"] = redact_value(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
