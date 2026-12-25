"""IFC-07 secure READ-ONLY local protocol foundation (ADR-0004).

Security Axiom: HMAC-SHA256 provides message integrity and authentication ONLY —
NOT confidentiality. Plaintext loopback TCP (127.0.0.1) does not protect against
same-host malware or privileged local processes.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, BinaryIO, Final, Protocol

from core.financial.decimal_math import format_utc_rfc3339, parse_strict_utc_str

PROTOCOL_VERSION_MAJOR: Final[int] = 1
PROTOCOL_VERSION_MINOR: Final[int] = 0
PROTOCOL_VERSION_STR: Final[str] = f"{PROTOCOL_VERSION_MAJOR}.{PROTOCOL_VERSION_MINOR}"

FRAME_HEADER_SIZE: Final[int] = 4
MAX_FRAME_SIZE_BYTES: Final[int] = 1_048_576  # 1 MiB
NONCE_SIZE_BYTES: Final[int] = 16  # 128-bit CSPRNG
DEFAULT_CLOCK_SKEW_SECONDS: Final[int] = 30
DEFAULT_IDLE_TIMEOUT_SECONDS: Final[int] = 60
DEFAULT_SESSION_TTL_SECONDS: Final[int] = 3600
DEFAULT_MAX_JSON_DEPTH: Final[int] = 16
DEFAULT_MAX_FAILURES_BEFORE_LOCKOUT: Final[int] = 5

# Strict Phase 2 READ-ONLY message allowlist. Zero execution commands exist.
PHASE2_READ_ONLY_MESSAGE_ALLOWLIST: Final[frozenset[str]] = frozenset(
    {
        "HELLO",
        "SERVER_CHALLENGE",
        "CLIENT_PROOF",
        "CLIENT_CHALLENGE",
        "SERVER_PROOF",
        "AUTH_OK",
        "READ_TERMINAL_INFO",
        "READ_ACCOUNT_INFO",
        "READ_SYMBOL_INFO",
        "READ_TICK",
        "READ_POSITIONS",
        "READ_ORDERS",
        "READ_HISTORY",
        "READ_BROKER_PROFILE",
        "HEARTBEAT",
        "CLOSE",
        "ERROR",
    }
)

_HANDSHAKE_TYPES: Final[frozenset[str]] = frozenset(
    {
        "HELLO",
        "SERVER_CHALLENGE",
        "CLIENT_PROOF",
        "CLIENT_CHALLENGE",
        "SERVER_PROOF",
        "AUTH_OK",
    }
)

_SENSITIVE_FINANCIAL_KEYS: Final[frozenset[str]] = frozenset(
    {
        "amount",
        "ask",
        "balance",
        "bid",
        "commission",
        "contract_size",
        "equity",
        "free_margin",
        "last",
        "loss",
        "margin",
        "margin_free",
        "margin_initial",
        "margin_maintenance",
        "point",
        "price",
        "price_open",
        "profit",
        "sl",
        "stops_level",
        "swap",
        "tick_size",
        "tick_value",
        "tp",
        "trade_tick_size",
        "trade_tick_value",
        "volume",
        "volume_current",
        "volume_initial",
        "volume_limit",
        "volume_max",
        "volume_min",
        "volume_step",
    }
)


class IFC07ErrorCode(StrEnum):
    """Canonical IFC-07 protocol rejection codes (Python + MQL5 parity)."""

    ERR_FRAME_ZERO_LENGTH = "ERR_FRAME_ZERO_LENGTH"
    ERR_FRAME_TOO_LARGE = "ERR_FRAME_TOO_LARGE"
    ERR_FRAME_TRUNCATED = "ERR_FRAME_TRUNCATED"
    ERR_UNEXPECTED_EOF = "ERR_UNEXPECTED_EOF"
    ERR_SCHEMA_INVALID = "ERR_SCHEMA_INVALID"
    ERR_FLOAT_FORBIDDEN = "ERR_FLOAT_FORBIDDEN"
    ERR_VERSION_MISMATCH = "ERR_VERSION_MISMATCH"
    ERR_AUTH_FAILED = "ERR_AUTH_FAILED"
    ERR_LOCKED_OUT = "ERR_LOCKED_OUT"
    ERR_UNAUTHORIZED_ACCOUNT = "ERR_UNAUTHORIZED_ACCOUNT"
    ERR_REPLAY = "ERR_REPLAY"
    ERR_STALE_EPOCH = "ERR_STALE_EPOCH"
    ERR_SEQ_GAP = "ERR_SEQ_GAP"
    ERR_CLOCK_SKEW = "ERR_CLOCK_SKEW"
    ERR_MESSAGE_EXPIRED = "ERR_MESSAGE_EXPIRED"
    ERR_SESSION_EXPIRED = "ERR_SESSION_EXPIRED"
    ERR_IDLE_TIMEOUT = "ERR_IDLE_TIMEOUT"
    ERR_READ_ONLY_MODE = "ERR_READ_ONLY_MODE"
    ERR_UNSUPPORTED_OPERATION = "ERR_UNSUPPORTED_OPERATION"
    ERR_SESSION_NOT_AUTHENTICATED = "ERR_SESSION_NOT_AUTHENTICATED"
    ERR_SESSION_CLOSED = "ERR_SESSION_CLOSED"


class IFC07Error(ValueError):
    """Fail-closed IFC-07 protocol violation."""

    def __init__(self, code: IFC07ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def generate_nonce_hex() -> str:
    """Generate a 128-bit cryptographically secure lowercase hex nonce."""
    return secrets.token_hex(NONCE_SIZE_BYTES)


def _check_json_depth(value: Any, *, max_depth: int, _depth: int = 0) -> None:
    if _depth > max_depth:
        raise IFC07Error(
            IFC07ErrorCode.ERR_SCHEMA_INVALID,
            f"JSON nesting depth exceeds maximum ({max_depth}).",
        )
    if isinstance(value, dict):
        for v in value.values():
            _check_json_depth(v, max_depth=max_depth, _depth=_depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_json_depth(item, max_depth=max_depth, _depth=_depth + 1)


def validate_no_binary_float_financial_values(obj: Any) -> None:
    """Reject JSON float numbers inside authoritative financial/volume fields."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, float) and str(k).lower() in _SENSITIVE_FINANCIAL_KEYS:
                raise IFC07Error(
                    IFC07ErrorCode.ERR_FLOAT_FORBIDDEN,
                    f"Binary float forbidden for financial field '{k}'. Use string.",
                )
            validate_no_binary_float_financial_values(v)
    elif isinstance(obj, list):
        for item in obj:
            validate_no_binary_float_financial_values(item)


def canonical_json_bytes(
    obj: Any,
    *,
    max_depth: int = DEFAULT_MAX_JSON_DEPTH,
) -> bytes:
    """Serialize deterministically to canonical UTF-8 JSON bytes."""
    _check_json_depth(obj, max_depth=max_depth)
    validate_no_binary_float_financial_values(obj)
    try:
        text = json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise IFC07Error(
            IFC07ErrorCode.ERR_SCHEMA_INVALID,
            f"Cannot serialize canonical JSON: {exc}",
        ) from exc
    return text.encode("utf-8")


def encode_frame(payload_bytes: bytes) -> bytes:
    """Prefix payload with 4-byte unsigned big-endian length (reject 0 or >1 MiB)."""
    length = len(payload_bytes)
    if length == 0:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_ZERO_LENGTH,
            "Zero-length IFC-07 frame is forbidden.",
        )
    if length > MAX_FRAME_SIZE_BYTES:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TOO_LARGE,
            f"Frame size {length} exceeds {MAX_FRAME_SIZE_BYTES} bytes.",
        )
    return struct.pack(">I", length) + payload_bytes


def decode_frame(raw_buffer: bytes) -> tuple[bytes, bytes]:
    """Decode one big-endian length-prefixed frame from raw_buffer.

    Returns (payload_bytes, remaining_bytes). Rejects zero, oversized (> 1 MiB),
    and truncated frames before copying/parsing payload JSON.
    """
    if len(raw_buffer) < FRAME_HEADER_SIZE:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TRUNCATED,
            "Incomplete 4-byte IFC-07 frame header.",
        )
    (declared_len,) = struct.unpack(">I", raw_buffer[:FRAME_HEADER_SIZE])
    if declared_len == 0:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_ZERO_LENGTH,
            "Zero-length IFC-07 frame rejected.",
        )
    if declared_len > MAX_FRAME_SIZE_BYTES:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TOO_LARGE,
            f"Declared frame size {declared_len} exceeds {MAX_FRAME_SIZE_BYTES}.",
        )
    end_idx = FRAME_HEADER_SIZE + declared_len
    if len(raw_buffer) < end_idx:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TRUNCATED,
            f"Truncated frame: expected {declared_len} payload bytes.",
        )
    return raw_buffer[FRAME_HEADER_SIZE:end_idx], raw_buffer[end_idx:]


def read_frame_from_stream(stream: BinaryIO) -> bytes:
    """Read one frame safely: validate 4-byte length BEFORE allocating payload."""
    header = stream.read(FRAME_HEADER_SIZE)
    if not header:
        raise IFC07Error(
            IFC07ErrorCode.ERR_UNEXPECTED_EOF,
            "Unexpected EOF while reading frame header.",
        )
    if len(header) < FRAME_HEADER_SIZE:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TRUNCATED,
            "Truncated 4-byte frame header.",
        )
    (declared_len,) = struct.unpack(">I", header)
    if declared_len == 0:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_ZERO_LENGTH,
            "Zero-length IFC-07 frame rejected.",
        )
    if declared_len > MAX_FRAME_SIZE_BYTES:
        raise IFC07Error(
            IFC07ErrorCode.ERR_FRAME_TOO_LARGE,
            f"Oversized frame {declared_len} rejected before allocation.",
        )
    payload = stream.read(declared_len)
    if len(payload) < declared_len:
        raise IFC07Error(
            IFC07ErrorCode.ERR_UNEXPECTED_EOF,
            f"Unexpected EOF: got {len(payload)} of {declared_len} bytes.",
        )
    return payload


def reject_forbidden_message_type(message_type: str) -> None:
    """Enforce Phase 2 READ-ONLY message allowlist (fail closed)."""
    if not isinstance(message_type, str) or not message_type.strip():
        raise IFC07Error(
            IFC07ErrorCode.ERR_SCHEMA_INVALID,
            "message_type must be a non-empty string.",
        )
    upper = message_type.strip().upper()
    if upper not in PHASE2_READ_ONLY_MESSAGE_ALLOWLIST:
        raise IFC07Error(
            IFC07ErrorCode.ERR_UNSUPPORTED_OPERATION,
            f"UNSUPPORTED_OPERATION / READ_ONLY_MODE: '{upper}' is forbidden.",
        )


def _signing_input_dict(
    *,
    protocol_version: str,
    session_id: str,
    session_epoch: int,
    sequence: int,
    message_type: str,
    message_id: str,
    nonce: str,
    timestamp_utc: str,
    expires_at_utc: str | None,
    account_login: str,
    broker_server: str,
    terminal_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "account_login": account_login,
        "broker_server": broker_server,
        "expires_at_utc": expires_at_utc,
        "message_id": message_id,
        "message_type": message_type,
        "nonce": nonce,
        "payload": payload,
        "protocol_version": protocol_version,
        "sequence": sequence,
        "session_epoch": session_epoch,
        "session_id": session_id,
        "terminal_id": terminal_id,
        "timestamp_utc": timestamp_utc,
    }


def compute_envelope_mac(key: bytes, envelope_fields: dict[str, Any]) -> str:
    """Compute HMAC-SHA256 hex digest over canonical UTF-8 JSON envelope."""
    if len(key) < 32:
        raise IFC07Error(
            IFC07ErrorCode.ERR_AUTH_FAILED,
            "IFC-07 HMAC key must be at least 256 bits (32 bytes).",
        )
    canonical = canonical_json_bytes(envelope_fields)
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def verify_envelope_mac(
    key: bytes,
    envelope_fields: dict[str, Any],
    provided_mac_hex: str,
) -> bool:
    """Constant-time HMAC-SHA256 verification."""
    if not isinstance(provided_mac_hex, str) or len(provided_mac_hex) != 64:
        return False
    expected = compute_envelope_mac(key, envelope_fields)
    return hmac.compare_digest(expected, provided_mac_hex.lower())


@dataclass(frozen=True, slots=True)
class IFC07Message:
    """Signed IFC-07 read-only wire message envelope."""

    protocol_version: str
    session_id: str
    session_epoch: int
    sequence: int
    message_type: str
    message_id: str
    nonce: str
    timestamp_utc: str
    account_login: str
    broker_server: str
    terminal_id: str
    payload: dict[str, Any]
    mac_sha256: str
    expires_at_utc: str | None = None

    def signing_body(self) -> dict[str, Any]:
        return _signing_input_dict(
            protocol_version=self.protocol_version,
            session_id=self.session_id,
            session_epoch=self.session_epoch,
            sequence=self.sequence,
            message_type=self.message_type,
            message_id=self.message_id,
            nonce=self.nonce,
            timestamp_utc=self.timestamp_utc,
            expires_at_utc=self.expires_at_utc,
            account_login=self.account_login,
            broker_server=self.broker_server,
            terminal_id=self.terminal_id,
            payload=self.payload,
        )

    def to_wire_dict(self) -> dict[str, Any]:
        body = self.signing_body()
        body["mac_sha256"] = self.mac_sha256
        return body

    def encode_wire_frame(self) -> bytes:
        return encode_frame(canonical_json_bytes(self.to_wire_dict()))

    @classmethod
    def decode_wire_payload(cls, payload_bytes: bytes) -> IFC07Message:
        try:
            text = payload_bytes.decode("utf-8")
            parsed = json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                f"Malformed UTF-8 JSON payload: {exc}",
            ) from exc
        if not isinstance(parsed, dict):
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                "IFC-07 wire payload must be a JSON object.",
            )
        _check_json_depth(parsed, max_depth=DEFAULT_MAX_JSON_DEPTH)
        validate_no_binary_float_financial_values(parsed)
        required_str = (
            "protocol_version",
            "session_id",
            "message_type",
            "message_id",
            "nonce",
            "timestamp_utc",
            "account_login",
            "broker_server",
            "terminal_id",
            "mac_sha256",
        )
        for key in required_str:
            val = parsed.get(key)
            if not isinstance(val, str) or not val.strip():
                raise IFC07Error(
                    IFC07ErrorCode.ERR_SCHEMA_INVALID,
                    f"Missing or invalid string field '{key}'.",
                )
        for int_key in ("session_epoch", "sequence"):
            val = parsed.get(int_key)
            if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                raise IFC07Error(
                    IFC07ErrorCode.ERR_SCHEMA_INVALID,
                    f"Field '{int_key}' must be a non-negative integer.",
                )
        payload = parsed.get("payload")
        if not isinstance(payload, dict):
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                "Field 'payload' must be a JSON object.",
            )
        expires = parsed.get("expires_at_utc")
        if expires is not None and not isinstance(expires, str):
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                "Field 'expires_at_utc' must be string or null.",
            )
        return cls(
            protocol_version=parsed["protocol_version"],
            session_id=parsed["session_id"],
            session_epoch=parsed["session_epoch"],
            sequence=parsed["sequence"],
            message_type=parsed["message_type"],
            message_id=parsed["message_id"],
            nonce=parsed["nonce"],
            timestamp_utc=parsed["timestamp_utc"],
            expires_at_utc=expires,
            account_login=parsed["account_login"],
            broker_server=parsed["broker_server"],
            terminal_id=parsed["terminal_id"],
            payload=payload,
            mac_sha256=parsed["mac_sha256"],
        )


def build_signed_message(
    *,
    key: bytes,
    session_id: str,
    session_epoch: int,
    sequence: int,
    message_type: str,
    message_id: str,
    nonce: str,
    timestamp_utc: datetime,
    account_login: str,
    broker_server: str,
    terminal_id: str,
    payload: dict[str, Any],
    expires_at_utc: datetime | None = None,
    protocol_version: str = PROTOCOL_VERSION_STR,
) -> IFC07Message:
    """Build and HMAC-sign an allowlisted Phase 2 read-only message."""
    reject_forbidden_message_type(message_type)
    ts_str = format_utc_rfc3339(timestamp_utc)
    exp_str = format_utc_rfc3339(expires_at_utc) if expires_at_utc else None
    body = _signing_input_dict(
        protocol_version=protocol_version,
        session_id=session_id,
        session_epoch=session_epoch,
        sequence=sequence,
        message_type=message_type,
        message_id=message_id,
        nonce=nonce,
        timestamp_utc=ts_str,
        expires_at_utc=exp_str,
        account_login=account_login,
        broker_server=broker_server,
        terminal_id=terminal_id,
        payload=payload,
    )
    mac = compute_envelope_mac(key, body)
    return IFC07Message(
        protocol_version=protocol_version,
        session_id=session_id,
        session_epoch=session_epoch,
        sequence=sequence,
        message_type=message_type,
        message_id=message_id,
        nonce=nonce,
        timestamp_utc=ts_str,
        expires_at_utc=exp_str,
        account_login=account_login,
        broker_server=broker_server,
        terminal_id=terminal_id,
        payload=payload,
        mac_sha256=mac,
    )


class DurableEpochStorePort(Protocol):
    """Durable store keeping strictly monotonic session_epoch across restarts."""

    def read_epoch(self, terminal_id: str) -> int: ...

    def advance_epoch(self, terminal_id: str, new_epoch: int) -> None: ...


class InMemoryEpochStore:
    """In-memory test double for DurableEpochStorePort."""

    def __init__(self) -> None:
        self._epochs: dict[str, int] = {}

    def read_epoch(self, terminal_id: str) -> int:
        return self._epochs.get(terminal_id, 0)

    def advance_epoch(self, terminal_id: str, new_epoch: int) -> None:
        current = self._epochs.get(terminal_id, 0)
        if new_epoch <= current:
            raise IFC07Error(
                IFC07ErrorCode.ERR_STALE_EPOCH,
                f"Cannot regress epoch from {current} to {new_epoch}.",
            )
        self._epochs[terminal_id] = new_epoch


@dataclass(slots=True)
class IFC07Session:
    """Fail-closed IFC-07 read-only session verifier with mutual challenge-response.

    Note: HMAC-SHA256 provides integrity & authentication only — NOT encryption.
    """

    key: bytes
    expected_account_login: str
    expected_broker_server: str
    expected_terminal_id: str
    session_id: str
    session_epoch: int
    created_at_utc: datetime
    clock_skew_seconds: int = DEFAULT_CLOCK_SKEW_SECONDS
    idle_timeout_seconds: int = DEFAULT_IDLE_TIMEOUT_SECONDS
    session_ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS
    max_failures: int = DEFAULT_MAX_FAILURES_BEFORE_LOCKOUT
    authenticated: bool = False
    closed: bool = False
    last_sequence: int = -1
    last_activity_utc: datetime | None = None
    failure_count: int = 0
    locked_out: bool = False
    seen_nonces: set[str] = field(default_factory=set)
    security_events: list[dict[str, str]] = field(default_factory=list)
    _client_challenge_nonce: str | None = None
    _server_challenge_nonce: str | None = None

    def _record_event(self, code: IFC07ErrorCode, detail: str) -> None:
        self.security_events.append({"code": code.value, "detail": detail})

    def _register_failure(self, code: IFC07ErrorCode, detail: str) -> None:
        self.failure_count += 1
        self._record_event(code, detail)
        if self.failure_count >= self.max_failures:
            self.locked_out = True
            self.close()

    def close(self) -> None:
        self.closed = True
        self.authenticated = False

    def _check_major_version(self, version_str: str) -> None:
        parts = version_str.split(".")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise IFC07Error(
                IFC07ErrorCode.ERR_VERSION_MISMATCH,
                f"Malformed protocol version '{version_str}'.",
            )
        if int(parts[0]) != PROTOCOL_VERSION_MAJOR:
            raise IFC07Error(
                IFC07ErrorCode.ERR_VERSION_MISMATCH,
                f"Incompatible protocol major version '{version_str}'.",
            )

    def _check_timestamps(self, msg: IFC07Message, now_utc: datetime) -> None:
        try:
            msg_ts, _ = parse_strict_utc_str(msg.timestamp_utc, field_name="timestamp_utc")
        except Exception as exc:
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                f"Invalid UTC timestamp: {exc}",
            ) from exc
        skew = abs((now_utc - msg_ts).total_seconds())
        if skew > self.clock_skew_seconds:
            raise IFC07Error(
                IFC07ErrorCode.ERR_CLOCK_SKEW,
                f"Clock skew {skew:.1f}s exceeds ±{self.clock_skew_seconds}s.",
            )
        if msg.expires_at_utc is not None:
            try:
                exp_ts, _ = parse_strict_utc_str(
                    msg.expires_at_utc, field_name="expires_at_utc"
                )
            except Exception as exc:
                raise IFC07Error(
                    IFC07ErrorCode.ERR_SCHEMA_INVALID,
                    f"Invalid expires_at_utc: {exc}",
                ) from exc
            if now_utc > exp_ts:
                raise IFC07Error(
                    IFC07ErrorCode.ERR_MESSAGE_EXPIRED,
                    "IFC-07 message has expired.",
                )

    def _check_session_timeouts(self, now_utc: datetime) -> None:
        if (now_utc - self.created_at_utc).total_seconds() > self.session_ttl_seconds:
            self.close()
            raise IFC07Error(
                IFC07ErrorCode.ERR_SESSION_EXPIRED,
                "Session TTL exceeded.",
            )
        if self.last_activity_utc is not None:
            idle = (now_utc - self.last_activity_utc).total_seconds()
            if idle > self.idle_timeout_seconds:
                self.close()
                raise IFC07Error(
                    IFC07ErrorCode.ERR_IDLE_TIMEOUT,
                    f"Idle timeout ({self.idle_timeout_seconds}s) exceeded.",
                )

    def issue_server_challenge(self) -> str:
        self._server_challenge_nonce = generate_nonce_hex()
        return self._server_challenge_nonce

    def issue_client_challenge(self) -> str:
        self._client_challenge_nonce = generate_nonce_hex()
        return self._client_challenge_nonce

    def verify_incoming(
        self,
        msg: IFC07Message,
        *,
        now_utc: datetime,
        min_epoch: int | None = None,
    ) -> None:
        """Verify EVERY IFC-07 security invariant; fail closed on any breach."""
        if self.locked_out:
            raise IFC07Error(
                IFC07ErrorCode.ERR_LOCKED_OUT,
                "Session locked out after repeated authentication failures.",
            )
        if self.closed:
            raise IFC07Error(
                IFC07ErrorCode.ERR_SESSION_CLOSED,
                "Session is closed.",
            )
        if now_utc.tzinfo is None or now_utc.utcoffset() != UTC.utcoffset(now_utc):
            raise IFC07Error(
                IFC07ErrorCode.ERR_SCHEMA_INVALID,
                "now_utc must be timezone-aware UTC.",
            )
        self._check_session_timeouts(now_utc)
        self._check_major_version(msg.protocol_version)

        # 1) Allowlist check first — never route forbidden/trade message types.
        try:
            reject_forbidden_message_type(msg.message_type)
        except IFC07Error as exc:
            self._record_event(exc.code, f"Blocked forbidden message {msg.message_type}")
            self.close()
            raise

        # 2) Session & identity binding.
        if msg.session_id != self.session_id:
            self._register_failure(IFC07ErrorCode.ERR_AUTH_FAILED, "session_id mismatch")
            raise IFC07Error(IFC07ErrorCode.ERR_AUTH_FAILED, "session_id mismatch.")
        if (
            msg.account_login != self.expected_account_login
            or msg.broker_server != self.expected_broker_server
            or msg.terminal_id != self.expected_terminal_id
        ):
            self._register_failure(
                IFC07ErrorCode.ERR_UNAUTHORIZED_ACCOUNT,
                "account/server/terminal binding mismatch",
            )
            self.close()
            raise IFC07Error(
                IFC07ErrorCode.ERR_UNAUTHORIZED_ACCOUNT,
                "Account, broker server, or terminal identity mismatch.",
            )

        # 3) Epoch monotonicity.
        required_epoch = self.session_epoch if min_epoch is None else max(
            self.session_epoch, min_epoch
        )
        if msg.session_epoch < required_epoch:
            self._record_event(IFC07ErrorCode.ERR_STALE_EPOCH, "stale session_epoch")
            raise IFC07Error(
                IFC07ErrorCode.ERR_STALE_EPOCH,
                f"Stale epoch {msg.session_epoch} < {required_epoch}.",
            )

        # 4) Constant-time HMAC verification.
        if not verify_envelope_mac(self.key, msg.signing_body(), msg.mac_sha256):
            self._register_failure(IFC07ErrorCode.ERR_AUTH_FAILED, "HMAC mismatch")
            raise IFC07Error(IFC07ErrorCode.ERR_AUTH_FAILED, "HMAC verification failed.")

        # 5) Timestamp & expiration checks.
        self._check_timestamps(msg, now_utc)

        # 6) Nonce replay defense.
        if msg.nonce in self.seen_nonces:
            self._record_event(IFC07ErrorCode.ERR_REPLAY, "duplicate nonce")
            raise IFC07Error(IFC07ErrorCode.ERR_REPLAY, "Duplicate nonce detected.")

        # 7) Strict monotonic sequence check (no replay, no unexpected gap).
        if msg.sequence <= self.last_sequence:
            self._record_event(IFC07ErrorCode.ERR_REPLAY, "sequence rollback/replay")
            raise IFC07Error(
                IFC07ErrorCode.ERR_REPLAY,
                f"Replayed sequence {msg.sequence} <= {self.last_sequence}.",
            )
        if self.last_sequence >= 0 and msg.sequence != self.last_sequence + 1:
            self._record_event(IFC07ErrorCode.ERR_SEQ_GAP, "sequence jump")
            self.close()
            raise IFC07Error(
                IFC07ErrorCode.ERR_SEQ_GAP,
                f"Sequence jump {self.last_sequence} -> {msg.sequence}.",
            )

        # 8) Handshake vs authenticated state enforcement.
        msg_type = msg.message_type.upper()
        if msg_type == "CLIENT_PROOF":
            expected_nonce = self._server_challenge_nonce
            if expected_nonce is None or msg.payload.get("challenge") != expected_nonce:
                self._register_failure(
                    IFC07ErrorCode.ERR_AUTH_FAILED, "invalid server challenge echo"
                )
                raise IFC07Error(
                    IFC07ErrorCode.ERR_AUTH_FAILED,
                    "CLIENT_PROOF did not match issued server challenge.",
                )
        elif msg_type == "SERVER_PROOF":
            expected_nonce = self._client_challenge_nonce
            if expected_nonce is None or msg.payload.get("challenge") != expected_nonce:
                self._register_failure(
                    IFC07ErrorCode.ERR_AUTH_FAILED, "invalid client challenge echo"
                )
                raise IFC07Error(
                    IFC07ErrorCode.ERR_AUTH_FAILED,
                    "SERVER_PROOF did not match issued client challenge.",
                )
        elif msg_type == "AUTH_OK":
            self.authenticated = True
        elif msg_type == "CLOSE":
            self.close()
        elif msg_type not in _HANDSHAKE_TYPES and not self.authenticated:
            self._record_event(
                IFC07ErrorCode.ERR_SESSION_NOT_AUTHENTICATED,
                f"unauthenticated {msg_type}",
            )
            raise IFC07Error(
                IFC07ErrorCode.ERR_SESSION_NOT_AUTHENTICATED,
                f"Message '{msg_type}' requires completed mutual authentication.",
            )

        self.seen_nonces.add(msg.nonce)
        self.last_sequence = msg.sequence
        self.last_activity_utc = now_utc
        self.failure_count = 0
