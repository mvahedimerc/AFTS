"""Phase 2 P2-E and P2-F IFC-07 protocol security & Python/MQL5 parity tests.

Loads the shared contract fixture contracts/fixtures/ifc07_protocol_vectors.json
and verifies framing, canonical JSON, decimal-string enforcement, HMAC-SHA256,
mutual challenge-response handshake, replay/epoch/seq/nonce/clock/TTL/lockout
defenses, forbidden-command rejection, and MQL5 header constant parity.
"""

from __future__ import annotations

import io
import json
import pathlib
import re
import unittest
from datetime import UTC, datetime, timedelta
from typing import Any

from core.broker.ifc07 import (
    MAX_FRAME_SIZE_BYTES,
    PHASE2_READ_ONLY_MESSAGE_ALLOWLIST,
    PROTOCOL_VERSION_STR,
    IFC07Error,
    IFC07ErrorCode,
    IFC07Message,
    IFC07Session,
    InMemoryEpochStore,
    build_signed_message,
    canonical_json_bytes,
    compute_envelope_mac,
    decode_frame,
    encode_frame,
    read_frame_from_stream,
    reject_forbidden_message_type,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURE_PATH = REPO_ROOT / "contracts" / "fixtures" / "ifc07_protocol_vectors.json"
MQL5_HEADER_PATH = REPO_ROOT / "mql5" / "Include" / "AFTS_IFC07_ReadOnly.mqh"

_NOW = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)


def _load_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _make_session(key: bytes, *, epoch: int = 3) -> IFC07Session:
    return IFC07Session(
        key=key,
        expected_account_login="123456",
        expected_broker_server="DEMO-TEST-SERVER",
        expected_terminal_id="TERM-TEST-01",
        session_id="sess-001",
        session_epoch=epoch,
        created_at_utc=_NOW,
    )


def _sign(
    key: bytes,
    *,
    seq: int,
    msg_type: str,
    nonce: str,
    payload: dict[str, Any] | None = None,
    epoch: int = 3,
    session_id: str = "sess-001",
    account_login: str = "123456",
    broker_server: str = "DEMO-TEST-SERVER",
    terminal_id: str = "TERM-TEST-01",
    ts: datetime = _NOW,
    expires_at: datetime | None = None,
    version: str = PROTOCOL_VERSION_STR,
) -> IFC07Message:
    return build_signed_message(
        key=key,
        session_id=session_id,
        session_epoch=epoch,
        sequence=seq,
        message_type=msg_type,
        message_id=f"msg-{seq}",
        nonce=nonce,
        timestamp_utc=ts,
        expires_at_utc=expires_at,
        account_login=account_login,
        broker_server=broker_server,
        terminal_id=terminal_id,
        payload=payload or {},
        protocol_version=version,
    )


class TestIFC07ProtocolAndParity(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = _load_fixture()
        self.key = bytes.fromhex(self.fixture["test_hmac_key_hex"])

    def test_shared_fixture_allowlist_and_forbidden_parity(self) -> None:
        self.assertEqual(
            set(self.fixture["allowlist_messages"]),
            set(PHASE2_READ_ONLY_MESSAGE_ALLOWLIST),
        )
        for msg_type in self.fixture["allowlist_messages"]:
            reject_forbidden_message_type(msg_type)
        for forbidden in self.fixture["forbidden_messages"]:
            with self.subTest(forbidden=forbidden):
                with self.assertRaises(IFC07Error) as ctx:
                    reject_forbidden_message_type(forbidden)
                self.assertEqual(ctx.exception.code, IFC07ErrorCode.ERR_UNSUPPORTED_OPERATION)

    def test_shared_fixture_frame_vectors_and_stream_prealloc_guard(self) -> None:
        for vec in self.fixture["frame_vectors"]:
            with self.subTest(id=vec["id"]):
                if vec["valid"]:
                    header = bytes.fromhex(vec["expected_header_hex"])
                    payload = vec["payload_utf8"].encode("utf-8")
                    encoded = encode_frame(payload)
                    self.assertEqual(encoded[:4], header)
                    decoded, rem = decode_frame(encoded)
                    self.assertEqual(decoded, payload)
                    self.assertEqual(rem, b"")
                    streamed = read_frame_from_stream(io.BytesIO(encoded))
                    self.assertEqual(streamed, payload)
                else:
                    if "raw_hex" in vec:
                        raw = bytes.fromhex(vec["raw_hex"])
                        with self.assertRaises(IFC07Error) as ctx:
                            decode_frame(raw)
                    else:
                        raw = bytes.fromhex(vec["header_hex"])
                        with self.assertRaises(IFC07Error) as ctx:
                            read_frame_from_stream(io.BytesIO(raw))
                    self.assertEqual(ctx.exception.code.value, vec["expected_code"])
        # Oversized frame header alone MUST fail BEFORE attempting payload read.
        huge_header = (MAX_FRAME_SIZE_BYTES + 1).to_bytes(4, "big")
        with self.assertRaises(IFC07Error) as ctx:
            read_frame_from_stream(io.BytesIO(huge_header))
        self.assertEqual(ctx.exception.code, IFC07ErrorCode.ERR_FRAME_TOO_LARGE)

    def test_canonical_json_and_hmac_fixture_parity(self) -> None:
        for vec in self.fixture["canonical_json_vectors"]:
            with self.subTest(id=vec["id"]):
                out = canonical_json_bytes(vec["input"]).decode("utf-8")
                self.assertEqual(out, vec["expected_utf8"])
        # Binary float in authoritative financial field MUST be rejected.
        with self.assertRaises(IFC07Error) as float_ctx:
            canonical_json_bytes({"bid": 1.269})
        self.assertEqual(float_ctx.exception.code, IFC07ErrorCode.ERR_FLOAT_FORBIDDEN)
        hv = self.fixture["hmac_vector"]
        mac = compute_envelope_mac(self.key, hv["envelope"])
        self.assertEqual(mac, hv["expected_hmac_sha256"])
        # Tampered payload changes HMAC.
        tampered = {**hv["envelope"], "payload": {"symbol": "GBPUSD"}}
        self.assertNotEqual(compute_envelope_mac(self.key, tampered), mac)

    def test_malformed_utf8_and_json_depth_rejected(self) -> None:
        with self.assertRaises(IFC07Error) as ctx:
            IFC07Message.decode_wire_payload(b"\xff\xfe\xfd")
        self.assertEqual(ctx.exception.code, IFC07ErrorCode.ERR_SCHEMA_INVALID)
        nested: dict[str, Any] = {}
        cur = nested
        for _ in range(25):
            nxt: dict[str, Any] = {}
            cur["a"] = nxt
            cur = nxt
        with self.assertRaises(IFC07Error) as ctx2:
            canonical_json_bytes(nested)
        self.assertEqual(ctx2.exception.code, IFC07ErrorCode.ERR_SCHEMA_INVALID)

    def test_mutual_challenge_response_and_authenticated_read(self) -> None:
        sess = _make_session(self.key)
        s_chal = sess.issue_server_challenge()
        c_chal = sess.issue_client_challenge()

        # Unauthenticated data read must fail closed.
        with self.assertRaises(IFC07Error) as unauth:
            sess.verify_incoming(
                _sign(self.key, seq=0, msg_type="READ_TICK", nonce="n-unauth"),
                now_utc=_NOW,
            )
        self.assertEqual(unauth.exception.code, IFC07ErrorCode.ERR_SESSION_NOT_AUTHENTICATED)

        sess.verify_incoming(
            _sign(self.key, seq=0, msg_type="HELLO", nonce="n-0"), now_utc=_NOW
        )
        sess.verify_incoming(
            _sign(
                self.key,
                seq=1,
                msg_type="CLIENT_PROOF",
                nonce="n-1",
                payload={"challenge": s_chal},
            ),
            now_utc=_NOW,
        )
        sess.verify_incoming(
            _sign(
                self.key,
                seq=2,
                msg_type="SERVER_PROOF",
                nonce="n-2",
                payload={"challenge": c_chal},
            ),
            now_utc=_NOW,
        )
        sess.verify_incoming(
            _sign(self.key, seq=3, msg_type="AUTH_OK", nonce="n-3"), now_utc=_NOW
        )
        self.assertTrue(sess.authenticated)
        tick_msg = _sign(
            self.key,
            seq=4,
            msg_type="READ_TICK",
            nonce="n-4",
            payload={"symbol": "EURUSD", "bid": "1.08452"},
        )
        wire = tick_msg.encode_wire_frame()
        raw_payload, rem = decode_frame(wire)
        self.assertEqual(rem, b"")
        parsed = IFC07Message.decode_wire_payload(raw_payload)
        sess.verify_incoming(parsed, now_utc=_NOW)

    def test_security_rejections_replay_epoch_mac_binding_skew_lockout(self) -> None:
        # 1) Wrong MAC + repeated failure lockout
        s_lock = _make_session(self.key)
        bad_mac = IFC07Message(
            **{
                **_sign(self.key, seq=0, msg_type="HELLO", nonce="n-bad").to_wire_dict(),
                "mac_sha256": "0" * 64,
            }
        )
        for _ in range(5):
            with self.assertRaises(IFC07Error) as ctx:
                s_lock.verify_incoming(bad_mac, now_utc=_NOW)
            self.assertEqual(ctx.exception.code, IFC07ErrorCode.ERR_AUTH_FAILED)
        self.assertTrue(s_lock.locked_out)
        with self.assertRaises(IFC07Error) as locked_ctx:
            s_lock.verify_incoming(
                _sign(self.key, seq=0, msg_type="HELLO", nonce="n-after"), now_utc=_NOW
            )
        self.assertEqual(locked_ctx.exception.code, IFC07ErrorCode.ERR_LOCKED_OUT)

        # 2) Wrong account/server binding closes session
        s_bind = _make_session(self.key)
        with self.assertRaises(IFC07Error) as bind_ctx:
            s_bind.verify_incoming(
                _sign(self.key, seq=0, msg_type="HELLO", nonce="n-b", account_login="999"),
                now_utc=_NOW,
            )
        self.assertEqual(bind_ctx.exception.code, IFC07ErrorCode.ERR_UNAUTHORIZED_ACCOUNT)
        self.assertTrue(s_bind.closed)

        # 3) Stale epoch & DurableEpochStore rollback defense
        store = InMemoryEpochStore()
        store.advance_epoch("TERM-TEST-01", 5)
        with self.assertRaises(IFC07Error) as epoch_ctx:
            store.advance_epoch("TERM-TEST-01", 4)
        self.assertEqual(epoch_ctx.exception.code, IFC07ErrorCode.ERR_STALE_EPOCH)
        s_ep = _make_session(self.key, epoch=5)
        with self.assertRaises(IFC07Error) as ep_msg_ctx:
            s_ep.verify_incoming(
                _sign(self.key, seq=0, msg_type="HELLO", nonce="n-ep", epoch=4),
                now_utc=_NOW,
                min_epoch=store.read_epoch("TERM-TEST-01"),
            )
        self.assertEqual(ep_msg_ctx.exception.code, IFC07ErrorCode.ERR_STALE_EPOCH)

        # 4) Duplicate nonce, sequence replay, sequence gap
        s_rep = _make_session(self.key)
        s_rep.verify_incoming(
            _sign(self.key, seq=0, msg_type="HELLO", nonce="dup-n"), now_utc=_NOW
        )
        with self.assertRaises(IFC07Error) as dup_ctx:
            s_rep.verify_incoming(
                _sign(self.key, seq=1, msg_type="HEARTBEAT", nonce="dup-n"), now_utc=_NOW
            )
        self.assertEqual(dup_ctx.exception.code, IFC07ErrorCode.ERR_REPLAY)
        with self.assertRaises(IFC07Error) as seq_rep_ctx:
            s_rep.verify_incoming(
                _sign(self.key, seq=0, msg_type="HELLO", nonce="new-n"), now_utc=_NOW
            )
        self.assertEqual(seq_rep_ctx.exception.code, IFC07ErrorCode.ERR_REPLAY)
        with self.assertRaises(IFC07Error) as gap_ctx:
            s_rep.verify_incoming(
                _sign(self.key, seq=3, msg_type="HELLO", nonce="gap-n"), now_utc=_NOW
            )
        self.assertEqual(gap_ctx.exception.code, IFC07ErrorCode.ERR_SEQ_GAP)

        # 5) Clock skew, expired message, version mismatch, idle timeout, session TTL
        s_time = _make_session(self.key)
        with self.assertRaises(IFC07Error) as skew_ctx:
            s_time.verify_incoming(
                _sign(
                    self.key,
                    seq=0,
                    msg_type="HELLO",
                    nonce="n-sk",
                    ts=_NOW - timedelta(seconds=60),
                ),
                now_utc=_NOW,
            )
        self.assertEqual(skew_ctx.exception.code, IFC07ErrorCode.ERR_CLOCK_SKEW)
        with self.assertRaises(IFC07Error) as exp_ctx:
            s_time.verify_incoming(
                _sign(
                    self.key,
                    seq=0,
                    msg_type="HELLO",
                    nonce="n-ex",
                    expires_at=_NOW - timedelta(seconds=1),
                ),
                now_utc=_NOW,
            )
        self.assertEqual(exp_ctx.exception.code, IFC07ErrorCode.ERR_MESSAGE_EXPIRED)
        with self.assertRaises(IFC07Error) as ver_ctx:
            s_time.verify_incoming(
                _sign(self.key, seq=0, msg_type="HELLO", nonce="n-v", version="2.0"),
                now_utc=_NOW,
            )
        self.assertEqual(ver_ctx.exception.code, IFC07ErrorCode.ERR_VERSION_MISMATCH)
        s_time.verify_incoming(
            _sign(self.key, seq=0, msg_type="HELLO", nonce="n-ok"), now_utc=_NOW
        )
        with self.assertRaises(IFC07Error) as idle_ctx:
            s_time.verify_incoming(
                _sign(
                    self.key,
                    seq=1,
                    msg_type="HEARTBEAT",
                    nonce="n-idle",
                    ts=_NOW + timedelta(seconds=120),
                ),
                now_utc=_NOW + timedelta(seconds=120),
            )
        self.assertEqual(idle_ctx.exception.code, IFC07ErrorCode.ERR_IDLE_TIMEOUT)

        # 5b) Session TTL expiration (ERR_SESSION_EXPIRED)
        s_ttl = _make_session(self.key)
        s_ttl.verify_incoming(
            _sign(self.key, seq=0, msg_type="HELLO", nonce="n-ttl-0"), now_utc=_NOW
        )
        later = _NOW + timedelta(seconds=3601)
        with self.assertRaises(IFC07Error) as ttl_ctx:
            s_ttl.verify_incoming(
                _sign(self.key, seq=1, msg_type="HEARTBEAT", nonce="n-ttl-1", ts=later),
                now_utc=later,
            )
        self.assertEqual(ttl_ctx.exception.code, IFC07ErrorCode.ERR_SESSION_EXPIRED)

        # 5c) Bad handshake challenge response fails closed with ERR_AUTH_FAILED
        s_chal = _make_session(self.key)
        s_chal.issue_server_challenge()
        s_chal.verify_incoming(
            _sign(self.key, seq=0, msg_type="HELLO", nonce="n-ch-0"), now_utc=_NOW
        )
        with self.assertRaises(IFC07Error) as chal_ctx:
            s_chal.verify_incoming(
                _sign(
                    self.key,
                    seq=1,
                    msg_type="CLIENT_PROOF",
                    nonce="n-ch-1",
                    payload={"challenge": "wrong-challenge"},
                ),
                now_utc=_NOW,
            )
        self.assertEqual(chal_ctx.exception.code, IFC07ErrorCode.ERR_AUTH_FAILED)

        # 6) Forbidden command injected directly via IFC07Message closes session
        s_forb = _make_session(self.key)
        forbidden_name = self.fixture["forbidden_messages"][0]
        bad_msg = IFC07Message(
            **{
                **_sign(self.key, seq=0, msg_type="HELLO", nonce="n-f").to_wire_dict(),
                "message_type": forbidden_name,
            }
        )
        with self.assertRaises(IFC07Error) as forb_ctx:
            s_forb.verify_incoming(bad_msg, now_utc=_NOW)
        self.assertEqual(forb_ctx.exception.code, IFC07ErrorCode.ERR_UNSUPPORTED_OPERATION)
        self.assertTrue(s_forb.closed)

    def test_mql5_header_constants_match_python_contract(self) -> None:
        header = MQL5_HEADER_PATH.read_text(encoding="utf-8")
        self.assertIn(f'AFTS_MAX_FRAME_SIZE_BYTES      {MAX_FRAME_SIZE_BYTES}', header)
        self.assertIn(f'AFTS_PROTOCOL_VERSION_STR      "{PROTOCOL_VERSION_STR}"', header)
        self.assertIn("AFTS_TRADING_AUTHORIZED        false", header)
        self.assertIn("AFTS_EXECUTION_ENABLED         false", header)
        self.assertIn("AFTS_DEMO_ORDER_PERMISSION     false", header)
        self.assertIn("AFTS_LIVE_ORDER_PERMISSION     false", header)
        for msg_type in PHASE2_READ_ONLY_MESSAGE_ALLOWLIST:
            self.assertIn(f'msgType == "{msg_type}"', header)
        for code in IFC07ErrorCode:
            self.assertIn(f'"{code.value}"', header)
        # Ensure zero trade execution symbols appear anywhere in MQL5 header.
        banned_pattern = re.compile(
            r"\b(Order" + r"Send|Order" + r"Check|C" + r"Trade|Position" + r"Close)\b"
        )
        self.assertIsNone(banned_pattern.search(header))

    def test_mql5_parity_script_covers_fixture_vectors(self) -> None:
        script_path = REPO_ROOT / "mql5" / "Scripts" / "AFTS_IFC07_Parity_Test.mq5"
        script = script_path.read_text(encoding="utf-8")
        self.assertIn("#include <AFTS_IFC07_ReadOnly.mqh>", script)
        for msg_type in self.fixture["allowlist_messages"]:
            self.assertIn(f'"{msg_type}"', script)
        for forbidden in self.fixture["forbidden_messages"]:
            self.assertIn(f'"{forbidden}"', script)
        for fid in (
            "FRAME-01-BE-TINY",
            "FRAME-02-ZERO-LEN",
            "FRAME-03-OVERSIZED",
            "FRAME-04-TRUNCATED-HDR",
        ):
            self.assertIn(fid, script)


if __name__ == "__main__":
    unittest.main()
