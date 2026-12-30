"""AFTS Phase 2 — Guided Real MT5 Strict READ-ONLY Verification Harness (15 checks).

Executes on the owner's Windows machine with an already-running, manually signed-in
MT5 terminal. Strictly READ-ONLY:
- Never submits, modifies, or closes orders/positions.
- Never logs in automatically or asks for passwords.
- Never alters MT5 terminal or account settings.
- Never mixes SIMULATED and REAL observations.
- Every check records one of: REAL | SIMULATED | UNKNOWN | STALE | INVALID.
- Exports a redacted JSON report excluding credentials and sensitive fields.

Usage (Windows):
  python -m deploy.windows.verify_mt5_readonly --terminal-path "C:\\...\\terminal64.exe"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
from typing import Any, Literal

from core.broker.models import (
    DEFAULT_QUOTE_MAX_AGE_SECONDS,
    DataSourceStatus,
    DataValidityStatus,
    FreshnessStatus,
    MT5ReadOnlyError,
    ReadinessState,
    SymbolSpecDTO,
    safety_invariants_dict,
    serialize_broker_profile,
    validate_profile_binding,
)
from infrastructure.mt5.adapter import MT5ReadOnlyAdapter
from infrastructure.mt5.discovery import discover_mt5_runtime

from deploy.windows.qualification_evidence import (
    resolve_expected_login_sha256,
    verify_account_binding_digest,
)

SourceLabel = Literal["REAL", "SIMULATED", "UNKNOWN", "STALE", "INVALID"]


def _source_label(status: DataSourceStatus, *, fallback_real: bool = True) -> SourceLabel:
    if status == DataSourceStatus.SIMULATED:
        return "SIMULATED"
    if status == DataSourceStatus.LIVE_MT5_READ_ONLY:
        return "REAL" if fallback_real else "UNKNOWN"
    return "UNKNOWN"


def _record(
    results: list[dict[str, Any]],
    *,
    step: int,
    name: str,
    status: Literal["PASS", "FAIL", "WARN"],
    source: SourceLabel,
    detail: str,
    data: dict[str, Any] | None = None,
) -> None:
    entry: dict[str, Any] = {
        "step": step,
        "name": name,
        "status": status,
        "source": source,
        "detail": detail,
    }
    if data is not None:
        entry["data"] = data
    results.append(entry)


def _redact_account_login(login: str | None) -> str | None:
    if not login:
        return None
    if len(login) <= 3:
        return "***"
    return f"***{login[-3:]}"


def run_verification(
    *,
    terminal_path: str | None = None,
    data_dir: str | None = None,
    broker_id: str = "NOT_CONFIGURED",
    expected_server: str | None = None,
    expected_login: str | None = None,
    expected_login_sha256: str | None = None,
    expected_terminal_id: str = "NOT_CONFIGURED",
    symbol: str = "EURUSD",
    history_days: int = 7,
    quote_max_age_seconds: int = DEFAULT_QUOTE_MAX_AGE_SECONDS,
    mt5_client: Any | None = None,
    clock: Any | None = None,
) -> dict[str, Any]:
    """Execute all 15 read-only verification checks without merging REAL & SIMULATED."""
    now_utc = clock() if clock is not None else dt.datetime.now(tz=dt.UTC)
    run_mode = "SIMULATED" if mt5_client is not None else "REAL_MT5_PROBE"
    results: list[dict[str, Any]] = []
    account_binding_mode = "TERMINAL_OBSERVED_REDACTED"

    # 1. Terminal discovered
    disc = discover_mt5_runtime(
        terminal_path=terminal_path,
        data_dir=data_dir,
        mt5_loader=(lambda: mt5_client) if mt5_client is not None else None,
    )
    disc_src = _source_label(disc.source_status)
    discovered = disc.mt5_package_installed and (
        disc.terminal_binary_exists or mt5_client is not None
    )
    _record(
        results,
        step=1,
        name="terminal_discovered",
        status="PASS" if discovered else "FAIL",
        source=disc_src,
        detail=disc.detail,
        data={
            "is_windows": disc.is_windows,
            "python_version": disc.python_version,
            "python_bits": disc.python_architecture_bits,
            "mt5_package_installed": disc.mt5_package_installed,
            "mt5_package_version": disc.mt5_package_version,
            "terminal_binary_exists": disc.terminal_binary_exists,
        },
    )

    adapter = MT5ReadOnlyAdapter(
        source_id="verify-mt5-readonly",
        terminal_id=expected_terminal_id,
        broker_id=broker_id,
        terminal_path=terminal_path,
        expected_account_login=expected_login,
        expected_broker_server=expected_server,
        quote_max_age_seconds=quote_max_age_seconds,
        mt5_client=mt5_client,
        clock=clock,
    )
    base_src = _source_label(adapter.get_source_status())

    # 2. Terminal connected
    term_info = None
    try:
        term_info = adapter.read_terminal_info()
        _record(
            results,
            step=2,
            name="terminal_connected",
            status="PASS" if term_info.connected else "FAIL",
            source=_source_label(term_info.envelope.source_status),
            detail=f"connected={term_info.connected}, build={term_info.build}",
            data={
                "build": term_info.build,
                "version_text": term_info.version_text,
                "company": term_info.company,
                "trade_allowed_flag_observed": term_info.trade_allowed_flag_observed,
            },
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=2,
            name="terminal_connected",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 3-5. Account identity, broker server, account currency
    acct_info = None
    try:
        acct_info = adapter.read_account_info()
        acct_src = _source_label(acct_info.envelope.source_status)
        _record(
            results,
            step=3,
            name="account_identity_read",
            status="PASS" if acct_info.login else "FAIL",
            source=acct_src if acct_info.login else "UNKNOWN",
            detail="Account identity read (login redacted in report).",
            data={
                "login_redacted": _redact_account_login(acct_info.login),
                "account_type": acct_info.account_type,
                "company": acct_info.company,
                "leverage": acct_info.leverage,
            },
        )
        _record(
            results,
            step=4,
            name="broker_server_read",
            status="PASS" if acct_info.server else "FAIL",
            source=acct_src if acct_info.server else "UNKNOWN",
            detail=f"server={acct_info.server or 'UNKNOWN'}",
        )
        _record(
            results,
            step=5,
            name="account_currency_read",
            status="PASS" if acct_info.currency else "FAIL",
            source=acct_src if acct_info.currency else "UNKNOWN",
            detail=f"currency={acct_info.currency or 'UNKNOWN'}",
        )
    except MT5ReadOnlyError as exc:
        for idx, nm in (
            (3, "account_identity_read"),
            (4, "broker_server_read"),
            (5, "account_currency_read"),
        ):
            _record(
                results,
                step=idx,
                name=nm,
                status="FAIL",
                source="UNKNOWN",
                detail=f"{exc.code}: {exc.message}",
            )

    # 6. Symbol list read
    symbols: tuple[SymbolSpecDTO, ...] = ()
    try:
        symbols = adapter.read_symbols()
        _record(
            results,
            step=6,
            name="symbol_list_read",
            status="PASS" if symbols else "WARN",
            source=base_src if symbols else "UNKNOWN",
            detail=f"Read {len(symbols)} symbols.",
            data={"count": len(symbols), "sample": [s.symbol for s in symbols[:10]]},
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=6,
            name="symbol_list_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 7. Symbol specification read (27 fields)
    target_symbol = symbol if not symbols or any(s.symbol == symbol for s in symbols) else (
        symbols[0].symbol
    )
    try:
        sym_env, spec = adapter.read_symbol_info(target_symbol)
        missing = list(spec.missing_essential_fields())
        _record(
            results,
            step=7,
            name="symbol_specifications_read",
            status="PASS" if not missing else "WARN",
            source=_source_label(sym_env.source_status),
            detail=(
                f"Read 27-field spec for {spec.symbol}; missing_essential={missing}"
            ),
            data={
                "symbol": spec.symbol,
                "field_count": len(spec.to_dict()),
                "missing_essential_fields": missing,
                "validity": sym_env.validity.value,
                "symbol_spec": spec.to_dict(),
            },
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=7,
            name="symbol_specifications_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 8 & 14. Current quote read + Data freshness validation
    try:
        tick = adapter.read_tick(target_symbol)
        tick_src = _source_label(tick.envelope.source_status)
        q_source: SourceLabel = (
            "STALE"
            if tick.envelope.freshness == FreshnessStatus.STALE
            else (
                "INVALID"
                if tick.envelope.freshness == FreshnessStatus.INVALID
                else tick_src
            )
        )
        quote_invalid = tick.envelope.validity == DataValidityStatus.INVALID
        quote_step_status: Literal["PASS", "FAIL"] = (
            "PASS"
            if (tick.bid is not None and tick.ask is not None and not quote_invalid)
            else "FAIL"
        )
        quote_step_source: SourceLabel = "INVALID" if quote_invalid else tick_src
        _record(
            results,
            step=8,
            name="current_quotes_read",
            status=quote_step_status,
            source=quote_step_source,
            detail=f"symbol={tick.symbol}, validity={tick.envelope.validity.value}",
            data={
                "symbol": tick.symbol,
                "bid": str(tick.bid) if tick.bid is not None else None,
                "ask": str(tick.ask) if tick.ask is not None else None,
                "validity": tick.envelope.validity.value,
            },
        )
        src_ts = tick.envelope.source_timestamp_utc
        ret_ts = tick.envelope.retrieved_at_utc
        age_sec: float | None = None
        if src_ts is not None and ret_ts is not None:
            age_sec = round((ret_ts - src_ts).total_seconds(), 3)
        weekend_utc = ret_ts is not None and ret_ts.weekday() >= 5
        fresh_invalid = (
            quote_invalid or tick.envelope.freshness == FreshnessStatus.INVALID
        )
        if fresh_invalid:
            step14_status: Literal["PASS", "FAIL", "WARN"] = "FAIL"
            step14_source: SourceLabel = "INVALID"
            closure_suspected = False
            note = "Quote failed validity/integrity check (fail-closed INVALID)."
        elif tick.envelope.freshness == FreshnessStatus.FRESH:
            step14_status = "PASS"
            step14_source = tick_src
            closure_suspected = False
            note = "Quote freshness is within max_age_seconds threshold."
        elif tick.envelope.freshness == FreshnessStatus.STALE:
            step14_status = "WARN"
            step14_source = "STALE"
            closure_suspected = weekend_utc
            note = (
                "Genuine STALE quote on weekend UTC (market closure suspected; "
                "re-verify during open market; threshold NOT weakened)."
                if weekend_utc
                else (
                    "Genuine STALE quote exceeds max_age_seconds; "
                    "re-verify live feed (threshold NOT weakened)."
                )
            )
        else:
            step14_status = "WARN"
            step14_source = q_source
            closure_suspected = False
            note = "Quote freshness is UNKNOWN; cannot satisfy Gate B."
        _record(
            results,
            step=14,
            name="data_freshness_validated",
            status=step14_status,
            source=step14_source,
            detail=f"freshness={tick.envelope.freshness.value}; {note}",
            data={
                "freshness": tick.envelope.freshness.value,
                "validity": tick.envelope.validity.value,
                "source_timestamp_utc": (
                    src_ts.strftime("%Y-%m-%dT%H:%M:%SZ") if src_ts else None
                ),
                "retrieved_at_utc": (
                    ret_ts.strftime("%Y-%m-%dT%H:%M:%SZ") if ret_ts else None
                ),
                "quote_age_seconds": age_sec,
                "max_age_seconds": quote_max_age_seconds,
                "market_closure_suspected": closure_suspected,
                "explanatory_note": note,
            },
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=8,
            name="current_quotes_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )
        _record(
            results,
            step=14,
            name="data_freshness_validated",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 9. Positions read
    try:
        p_env, positions = adapter.read_positions()
        _record(
            results,
            step=9,
            name="positions_read",
            status="PASS",
            source=_source_label(p_env.source_status),
            detail=f"Read {len(positions)} open positions.",
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=9,
            name="positions_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 10. Pending orders read
    try:
        o_env, orders = adapter.read_orders()
        _record(
            results,
            step=10,
            name="pending_orders_read",
            status="PASS",
            source=_source_label(o_env.source_status),
            detail=f"Read {len(orders)} pending orders.",
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=10,
            name="pending_orders_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 11. History read
    try:
        h_env, h_orders, h_deals = adapter.read_history(
            now_utc - dt.timedelta(days=history_days), now_utc
        )
        _record(
            results,
            step=11,
            name="history_read",
            status="PASS",
            source=_source_label(h_env.source_status),
            detail=(
                f"Read {len(h_orders)} history orders and {len(h_deals)} deals "
                f"({history_days}d)."
            ),
        )
    except MT5ReadOnlyError as exc:
        _record(
            results,
            step=11,
            name="history_read",
            status="FAIL",
            source="UNKNOWN",
            detail=f"{exc.code}: {exc.message}",
        )

    # 12, 13, 15. BrokerCapabilityProfile generation, SHA-256 reproducibility, binding
    profile = None
    try:
        profile = adapter.capture_broker_profile("p1.5-gate-b-verify")
        p_src = _source_label(profile.source_status)
        missing_by_sym = profile.missing_essential_by_symbol()
        _record(
            results,
            step=12,
            name="broker_capability_profile_generated",
            status="PASS" if profile.is_complete() else "WARN",
            source=p_src,
            detail=(
                f"symbols={len(profile.symbols)}, is_complete={profile.is_complete()}, "
                f"missing={len(missing_by_sym)}"
            ),
            data={
                "profile_summary": {
                    "broker_id": profile.broker_id,
                    "broker_company": profile.broker_company,
                    "broker_server": profile.broker_server,
                    "account_id_redacted": _redact_account_login(profile.account_id),
                    "account_currency": profile.account_currency,
                    "account_type": profile.account_type,
                    "terminal_id": profile.terminal_id,
                    "profile_version": profile.profile_version,
                    "source_status": profile.source_status.value,
                    "symbol_count": len(profile.symbols),
                    "complete_symbol_count": len(profile.symbols) - len(missing_by_sym),
                    "is_complete": profile.is_complete(),
                    "missing_essential_by_symbol": {
                        k: list(v) for k, v in missing_by_sym.items()
                    },
                }
            },
        )
        ser_a = serialize_broker_profile(profile)
        ser_b = serialize_broker_profile(profile)
        sha_a = profile.content_sha256()
        sha_ok = ser_a == ser_b and len(sha_a) == 64
        _record(
            results,
            step=13,
            name="profile_sha256_reproducible",
            status="PASS" if sha_ok else "FAIL",
            source=p_src if sha_ok else "INVALID",
            detail=f"content_sha256={sha_a}",
        )
        binding = validate_profile_binding(
            profile,
            expected_broker_id=(
                None if broker_id == "NOT_CONFIGURED" else broker_id
            ),
            expected_broker_server=expected_server,
            expected_account_id=expected_login,
            expected_terminal_id=(
                None if expected_terminal_id == "NOT_CONFIGURED" else expected_terminal_id
            ),
        )
        mismatched = list(binding.mismatched_fields)
        if expected_login_sha256:
            digest_ok = verify_account_binding_digest(
                broker_id=profile.broker_id,
                server=profile.broker_server,
                login=profile.account_id,
                expected_sha256=expected_login_sha256,
            )
            if digest_ok:
                account_binding_mode = "DIGEST_VERIFIED"
            else:
                account_binding_mode = "MISMATCH"
                if "account_id_digest" not in mismatched:
                    mismatched.append("account_id_digest")
        elif expected_login:
            account_binding_mode = "IN_PROCESS_MATCH" if binding.valid else "MISMATCH"
        elif not binding.valid:
            account_binding_mode = "MISMATCH"
        else:
            account_binding_mode = "TERMINAL_OBSERVED_REDACTED"
        binding_ok = binding.valid and not mismatched
        _record(
            results,
            step=15,
            name="account_terminal_binding_validated",
            status="PASS" if binding_ok else "FAIL",
            source=p_src if binding_ok else "INVALID",
            detail=(
                f"Binding validated (mode={account_binding_mode})."
                if binding_ok
                else f"Mismatch fields: {mismatched} (mode={account_binding_mode})"
            ),
            data={"binding_mode": account_binding_mode},
        )
    except MT5ReadOnlyError as exc:
        account_binding_mode = "MISMATCH"
        for idx, nm in (
            (12, "broker_capability_profile_generated"),
            (13, "profile_sha256_reproducible"),
            (15, "account_terminal_binding_validated"),
        ):
            _record(
                results,
                step=idx,
                name=nm,
                status="FAIL",
                source="UNKNOWN",
                detail=f"{exc.code}: {exc.message}",
            )
    finally:
        adapter.shutdown()

    results.sort(key=lambda r: int(r["step"]))
    has_fail = any(r["status"] == "FAIL" for r in results)
    has_warn = any(r["status"] == "WARN" for r in results)
    overall = "FAIL" if has_fail else ("WARN" if has_warn else "PASS")
    readiness = (
        ReadinessState.READ_ONLY_CONNECTED.value
        if not has_fail
        else ReadinessState.ERROR.value
    )
    return {
        "schema_version": "1.0.0",
        "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_mode": run_mode,
        "overall_status": overall,
        "readiness_state": readiness,
        "account_binding_mode": account_binding_mode,
        "mixed_sources_allowed": False,
        "secrets_included": False,
        "broker_profile_sha256": profile.content_sha256() if profile else None,
        "checks": results,
        **safety_invariants_dict(),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AFTS Phase 2 Read-Only MT5 Verification Harness (15 checks)",
        allow_abbrev=False,
    )
    parser.add_argument("--terminal-path", default=None)
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--broker-id", default="NOT_CONFIGURED")
    parser.add_argument("--expected-server", default=None)
    parser.add_argument(
        "--expected-login-sha256",
        default=None,
        help="Optional SHA-256 binding digest (no raw login accepted on CLI).",
    )
    parser.add_argument(
        "--binding-file",
        default=None,
        help="Optional file containing only the 64-char SHA-256 binding digest.",
    )
    parser.add_argument("--terminal-id", default="NOT_CONFIGURED")
    parser.add_argument("--symbol", default="EURUSD")
    parser.add_argument("--history-days", type=int, default=7)
    parser.add_argument(
        "--output",
        default="mt5_readonly_verification_report.json",
        help="Path to write redacted JSON verification report",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    expected_digest = resolve_expected_login_sha256(
        explicit_sha256=args.expected_login_sha256,
        binding_file=args.binding_file,
    )
    report = run_verification(
        terminal_path=args.terminal_path,
        data_dir=args.data_dir,
        broker_id=args.broker_id,
        expected_server=args.expected_server,
        expected_login_sha256=expected_digest,
        expected_terminal_id=args.terminal_id,
        symbol=args.symbol,
        history_days=args.history_days,
    )
    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Overall: {report['overall_status']} | Mode: {report['run_mode']}")
    print(f"Report saved (redacted, no secrets): {out_path}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
