"""P2-C strict READ-ONLY MT5 adapter implementing core.broker.models.MT5ReadOnlyPort.

Architectural safety guarantees:
- Explicit frozen allowlist of read-only MT5 API names.
- ZERO generic MT5 getattr dispatcher.
- ZERO execution, order modification, closing, or deletion methods.
- Lazy importlib.import_module("MetaTrader5") — no top-level import.
- All injected test doubles are explicitly labeled DataSourceStatus.SIMULATED.
- Every numeric/price/margin/swap/volume field is converted via parse_exact_mt5_decimal.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from core.broker.models import (
    ADAPTER_VERSION,
    DEFAULT_QUOTE_MAX_AGE_SECONDS,
    UNKNOWN_SENTINEL,
    AccountInfoDTO,
    BarDTO,
    BrokerCapabilityProfile,
    DataSourceStatus,
    DataValidityStatus,
    FreshnessStatus,
    HistoryDealDTO,
    HistoryOrderDTO,
    MT5ReadOnlyError,
    OrderDTO,
    PositionDTO,
    ReadinessState,
    ReadOnlyEnvelope,
    SymbolSpecDTO,
    TerminalInfoDTO,
    TickQuoteDTO,
    evaluate_freshness,
    parse_exact_mt5_decimal,
)

# Explicit immutable allowlist of read-only MetaTrader5 functions this adapter calls.
ALLOWED_MT5_READ_OPERATIONS: Final[frozenset[str]] = frozenset(
    {
        "initialize",
        "shutdown",
        "version",
        "terminal_info",
        "account_info",
        "symbols_get",
        "symbol_info",
        "symbol_info_tick",
        "copy_rates_range",
        "copy_ticks_range",
        "positions_get",
        "orders_get",
        "history_orders_get",
        "history_deals_get",
        "last_error",
    }
)

_TIMEFRAME_ATTRS: Final[dict[str, str]] = {
    "M1": "TIMEFRAME_M1",
    "M5": "TIMEFRAME_M5",
    "M15": "TIMEFRAME_M15",
    "M30": "TIMEFRAME_M30",
    "H1": "TIMEFRAME_H1",
    "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
    "W1": "TIMEFRAME_W1",
}

_ACCOUNT_TRADE_MODES: Final[dict[int, str]] = {
    0: "DEMO",
    1: "CONTEST",
    2: "REAL",
}


def _opt_str(obj: Any, attr: str) -> str | None:
    raw = getattr(obj, attr, None)
    if raw is None:
        return None
    text = str(raw).strip()
    return text if text else None


def _opt_int(obj: Any, attr: str) -> int | None:
    raw = getattr(obj, attr, None)
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    return None


def _opt_bool(obj: Any, attr: str) -> bool | None:
    raw = getattr(obj, attr, None)
    return raw if isinstance(raw, bool) else None


def _opt_enum_str(obj: Any, attr: str) -> str | None:
    raw = getattr(obj, attr, None)
    if raw is None or isinstance(raw, bool):
        return None
    return str(raw)


def _epoch_to_utc(raw_ts: Any) -> datetime | None:
    if raw_ts is None or isinstance(raw_ts, bool):
        return None
    if isinstance(raw_ts, datetime):
        if raw_ts.tzinfo is None:
            return raw_ts.replace(tzinfo=UTC)
        return raw_ts.astimezone(UTC)
    if isinstance(raw_ts, (int, float)):
        if raw_ts <= 0:
            return None
        return datetime.fromtimestamp(float(raw_ts), tz=UTC)
    return None


def _decode_order_mode(raw: Any) -> tuple[str, ...] | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (list, tuple)):
        return tuple(str(x) for x in raw)
    if isinstance(raw, int):
        flags: list[tuple[int, str]] = [
            (1, "MARKET"),
            (2, "LIMIT"),
            (4, "STOP"),
            (8, "STOP_LIMIT"),
            (16, "SL"),
            (32, "TP"),
            (64, "CLOSEBY"),
        ]
        matched = tuple(name for bit, name in flags if raw & bit)
        return matched if matched else (str(raw),)
    return (str(raw),)


def _extract_item(record: Any, key: str) -> Any:
    if isinstance(record, dict):
        return record.get(key)
    try:
        return record[key]
    except (TypeError, KeyError, IndexError):
        return getattr(record, key, None)


def _map_symbol_spec(raw: Any) -> SymbolSpecDTO:
    name = _opt_str(raw, "name") or UNKNOWN_SENTINEL
    point_dec, _ = parse_exact_mt5_decimal(getattr(raw, "point", None), field_name="point")
    tick_sz, _ = parse_exact_mt5_decimal(
        getattr(raw, "trade_tick_size", None), field_name="trade_tick_size"
    )
    tick_val, _ = parse_exact_mt5_decimal(
        getattr(raw, "trade_tick_value", None), field_name="trade_tick_value"
    )
    contract_sz, _ = parse_exact_mt5_decimal(
        getattr(raw, "trade_contract_size", None), field_name="trade_contract_size"
    )
    vol_min, _ = parse_exact_mt5_decimal(
        getattr(raw, "volume_min", None), field_name="volume_min"
    )
    vol_max, _ = parse_exact_mt5_decimal(
        getattr(raw, "volume_max", None), field_name="volume_max"
    )
    vol_step, _ = parse_exact_mt5_decimal(
        getattr(raw, "volume_step", None), field_name="volume_step"
    )
    vol_limit, _ = parse_exact_mt5_decimal(
        getattr(raw, "volume_limit", None), field_name="volume_limit"
    )
    stops_lvl, _ = parse_exact_mt5_decimal(
        getattr(raw, "trade_stops_level", None), field_name="trade_stops_level"
    )
    freeze_lvl, _ = parse_exact_mt5_decimal(
        getattr(raw, "trade_freeze_level", None), field_name="trade_freeze_level"
    )
    swap_long, _ = parse_exact_mt5_decimal(
        getattr(raw, "swap_long", None), field_name="swap_long"
    )
    swap_short, _ = parse_exact_mt5_decimal(
        getattr(raw, "swap_short", None), field_name="swap_short"
    )
    margin_init, _ = parse_exact_mt5_decimal(
        getattr(raw, "margin_initial", None), field_name="margin_initial"
    )
    margin_maint, _ = parse_exact_mt5_decimal(
        getattr(raw, "margin_maintenance", None), field_name="margin_maintenance"
    )
    return SymbolSpecDTO(
        symbol=name,
        base_currency=_opt_str(raw, "currency_base"),
        quote_currency=_opt_str(raw, "currency_quote"),
        profit_currency=_opt_str(raw, "currency_profit"),
        margin_currency=_opt_str(raw, "currency_margin"),
        digits=_opt_int(raw, "digits"),
        point=point_dec,
        trade_tick_size=tick_sz,
        trade_tick_value=tick_val,
        contract_size=contract_sz,
        volume_min=vol_min,
        volume_max=vol_max,
        volume_step=vol_step,
        volume_limit=vol_limit,
        stops_level=stops_lvl,
        freeze_level=freeze_lvl,
        trade_mode=_opt_enum_str(raw, "trade_mode"),
        calculation_mode=_opt_enum_str(raw, "trade_calc_mode"),
        execution_mode=_opt_enum_str(raw, "trade_exemode"),
        filling_mode=_opt_enum_str(raw, "filling_mode"),
        expiration_mode=_opt_enum_str(raw, "expiration_mode"),
        swap_mode=_opt_enum_str(raw, "swap_mode"),
        swap_long=swap_long,
        swap_short=swap_short,
        margin_initial=margin_init,
        margin_maintenance=margin_maint,
        allowed_order_types=_decode_order_mode(getattr(raw, "order_mode", None)),
    )


class MT5ReadOnlyAdapter:
    """Strict READ-ONLY MetaTrader5 adapter (zero order/execution methods)."""

    def __init__(
        self,
        *,
        source_id: str = "mt5-readonly",
        terminal_id: str = UNKNOWN_SENTINEL,
        broker_id: str = UNKNOWN_SENTINEL,
        terminal_path: str | None = None,
        expected_account_login: str | None = None,
        expected_broker_server: str | None = None,
        quote_max_age_seconds: int = DEFAULT_QUOTE_MAX_AGE_SECONDS,
        mt5_client: Any | None = None,
        clock: Callable[[], datetime] | None = None,
        adapter_version: str = ADAPTER_VERSION,
    ) -> None:
        self._source_id = source_id
        self._terminal_id = terminal_id
        self._broker_id = broker_id
        self._terminal_path = terminal_path
        self._expected_account_login = expected_account_login
        self._expected_broker_server = expected_broker_server
        self._quote_max_age_seconds = quote_max_age_seconds
        self._injected_client = mt5_client
        self._clock = clock or (lambda: datetime.now(tz=UTC))
        self._adapter_version = adapter_version
        self._source_status = (
            DataSourceStatus.SIMULATED
            if mt5_client is not None
            else DataSourceStatus.LIVE_MT5_READ_ONLY
        )
        self._connected_client: Any | None = None

    def get_source_status(self) -> DataSourceStatus:
        return self._source_status

    def _now_utc(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() != UTC.utcoffset(now):
            raise MT5ReadOnlyError(
                "INVALID_CLOCK",
                "Adapter clock must return timezone-aware UTC datetime.",
                state=ReadinessState.ERROR,
            )
        return now

    def _ensure_connected(self) -> Any:
        if self._connected_client is not None:
            return self._connected_client
        if self._injected_client is not None:
            client = self._injected_client
        else:
            try:
                client = importlib.import_module("MetaTrader5")
            except ModuleNotFoundError as exc:
                self._source_status = DataSourceStatus.NOT_AVAILABLE
                raise MT5ReadOnlyError(
                    "MT5_PACKAGE_MISSING",
                    "MetaTrader5 package is not installed in this environment.",
                    state=ReadinessState.TERMINAL_NOT_FOUND,
                ) from exc
        ok = (
            bool(client.initialize(path=self._terminal_path))
            if self._terminal_path
            else bool(client.initialize())
        )
        if not ok:
            raise MT5ReadOnlyError(
                "TERMINAL_DISCONNECTED",
                "MT5 initialize() returned False.",
                state=ReadinessState.TERMINAL_DISCONNECTED,
            )
        self._connected_client = client
        return client

    def shutdown(self) -> None:
        if self._connected_client is not None:
            try:
                self._connected_client.shutdown()
            finally:
                self._connected_client = None

    def _read_identity(self, client: Any) -> tuple[Any, Any, str, str]:
        term = client.terminal_info()
        if term is None:
            raise MT5ReadOnlyError(
                "TERMINAL_DISCONNECTED",
                "terminal_info() returned None.",
                state=ReadinessState.TERMINAL_DISCONNECTED,
            )
        if not bool(getattr(term, "connected", False)):
            raise MT5ReadOnlyError(
                "TERMINAL_DISCONNECTED",
                "MT5 terminal is disconnected from broker server.",
                state=ReadinessState.TERMINAL_DISCONNECTED,
            )
        acct = client.account_info()
        if acct is None:
            raise MT5ReadOnlyError(
                "ACCOUNT_UNAVAILABLE",
                "account_info() returned None.",
                state=ReadinessState.ACCOUNT_UNAVAILABLE,
            )
        login = _opt_str(acct, "login") or UNKNOWN_SENTINEL
        server = _opt_str(acct, "server") or UNKNOWN_SENTINEL
        if (
            self._expected_account_login is not None
            and login != self._expected_account_login
        ):
            raise MT5ReadOnlyError(
                "IDENTITY_MISMATCH",
                "Observed MT5 account login does not match expected binding.",
                state=ReadinessState.ERROR,
            )
        if (
            self._expected_broker_server is not None
            and server != self._expected_broker_server
        ):
            raise MT5ReadOnlyError(
                "IDENTITY_MISMATCH",
                "Observed MT5 broker server does not match expected binding.",
                state=ReadinessState.ERROR,
            )
        return term, acct, login, server

    def _make_envelope(
        self,
        *,
        server: str,
        account_id: str,
        source_ts: datetime | None,
        validity: DataValidityStatus,
        symbol: str | None = None,
        max_age_seconds: int | None = None,
    ) -> ReadOnlyEnvelope:
        now = self._now_utc()
        freshness = (
            FreshnessStatus.UNKNOWN
            if source_ts is None
            else evaluate_freshness(
                source_ts,
                now,
                max_age_seconds=(
                    self._quote_max_age_seconds
                    if max_age_seconds is None
                    else max_age_seconds
                ),
            )
        )
        return ReadOnlyEnvelope(
            source_id=self._source_id,
            source_status=self._source_status,
            terminal_id=self._terminal_id,
            broker_server=server,
            account_id=account_id,
            retrieved_at_utc=now,
            source_timestamp_utc=source_ts,
            freshness=freshness,
            validity=validity,
            symbol=symbol,
            adapter_version=self._adapter_version,
        )

    def get_readiness_state(self) -> ReadinessState:
        try:
            client = self._ensure_connected()
            self._read_identity(client)
            return ReadinessState.READ_ONLY_CONNECTED
        except MT5ReadOnlyError as exc:
            return exc.state
        except Exception:
            return ReadinessState.ERROR

    def read_terminal_info(self) -> TerminalInfoDTO:
        client = self._ensure_connected()
        term, _, login, server = self._read_identity(client)
        raw_ver = client.version()
        ver_text = (
            ".".join(str(x) for x in raw_ver)
            if isinstance(raw_ver, (tuple, list)) and raw_ver
            else None
        )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=self._now_utc(),
            validity=DataValidityStatus.VALID,
        )
        return TerminalInfoDTO(
            envelope=env,
            connected=bool(getattr(term, "connected", False)),
            build=_opt_int(term, "build"),
            version_text=ver_text,
            terminal_path=_opt_str(term, "path"),
            data_path=_opt_str(term, "data_path"),
            company=_opt_str(term, "company"),
            name=_opt_str(term, "name"),
            trade_allowed_flag_observed=_opt_bool(term, "trade_allowed"),
        )

    def read_account_info(self) -> AccountInfoDTO:
        client = self._ensure_connected()
        _, acct, login, server = self._read_identity(client)
        bal, bal_raw = parse_exact_mt5_decimal(
            getattr(acct, "balance", None), field_name="balance"
        )
        eq, eq_raw = parse_exact_mt5_decimal(
            getattr(acct, "equity", None), field_name="equity"
        )
        mrg, mrg_raw = parse_exact_mt5_decimal(
            getattr(acct, "margin", None), field_name="margin"
        )
        mfree, mfree_raw = parse_exact_mt5_decimal(
            getattr(acct, "margin_free", None), field_name="margin_free"
        )
        so_call, _ = parse_exact_mt5_decimal(
            getattr(acct, "margin_so_call", None), field_name="margin_so_call"
        )
        so_so, _ = parse_exact_mt5_decimal(
            getattr(acct, "margin_so_so", None), field_name="margin_so_so"
        )
        mode_int = _opt_int(acct, "trade_mode")
        acct_type = _ACCOUNT_TRADE_MODES.get(mode_int, UNKNOWN_SENTINEL) if (
            mode_int is not None
        ) else None
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=self._now_utc(),
            validity=DataValidityStatus.VALID,
        )
        return AccountInfoDTO(
            envelope=env,
            login=login if login != UNKNOWN_SENTINEL else None,
            server=server if server != UNKNOWN_SENTINEL else None,
            company=_opt_str(acct, "company"),
            currency=_opt_str(acct, "currency"),
            account_type=acct_type,
            balance=bal,
            balance_raw=bal_raw,
            equity=eq,
            equity_raw=eq_raw,
            margin=mrg,
            margin_raw=mrg_raw,
            margin_free=mfree,
            margin_free_raw=mfree_raw,
            leverage=_opt_int(acct, "leverage"),
            trade_allowed_observed=_opt_bool(acct, "trade_allowed"),
            trade_expert_observed=_opt_bool(acct, "trade_expert"),
            margin_so_call=so_call,
            margin_so_so=so_so,
        )

    def read_symbols(self) -> tuple[SymbolSpecDTO, ...]:
        client = self._ensure_connected()
        self._read_identity(client)
        raw_symbols = client.symbols_get()
        if raw_symbols is None:
            raise MT5ReadOnlyError(
                "SYMBOLS_UNAVAILABLE",
                "symbols_get() returned None.",
                state=ReadinessState.ERROR,
            )
        mapped = tuple(_map_symbol_spec(item) for item in raw_symbols)
        return tuple(sorted(mapped, key=lambda s: s.symbol))

    def read_symbol_info(self, symbol: str) -> tuple[ReadOnlyEnvelope, SymbolSpecDTO]:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        raw = client.symbol_info(symbol)
        if raw is None:
            raise MT5ReadOnlyError(
                "SYMBOL_NOT_FOUND",
                f"Symbol '{symbol}' was not returned by MT5.",
                state=ReadinessState.ERROR,
            )
        spec = _map_symbol_spec(raw)
        validity = (
            DataValidityStatus.INCOMPLETE
            if spec.missing_essential_fields()
            else DataValidityStatus.VALID
        )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=_epoch_to_utc(getattr(raw, "time", None)),
            validity=validity,
            symbol=spec.symbol,
        )
        return env, spec

    def read_tick(self, symbol: str) -> TickQuoteDTO:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        raw = client.symbol_info_tick(symbol)
        if raw is None:
            raise MT5ReadOnlyError(
                "TICK_UNAVAILABLE",
                f"symbol_info_tick('{symbol}') returned None.",
                state=ReadinessState.ERROR,
            )
        bid, bid_raw = parse_exact_mt5_decimal(
            getattr(raw, "bid", None), field_name="bid"
        )
        ask, ask_raw = parse_exact_mt5_decimal(
            getattr(raw, "ask", None), field_name="ask"
        )
        last, _ = parse_exact_mt5_decimal(getattr(raw, "last", None), field_name="last")
        volume, _ = parse_exact_mt5_decimal(
            getattr(raw, "volume", None), field_name="volume"
        )
        src_ts = _epoch_to_utc(getattr(raw, "time", None))
        validity = (
            DataValidityStatus.INVALID
            if bid is None or ask is None or bid <= 0 or ask <= 0 or ask < bid
            else DataValidityStatus.VALID
        )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=src_ts,
            validity=validity,
            symbol=symbol,
        )
        return TickQuoteDTO(
            envelope=env,
            symbol=symbol,
            bid=bid,
            bid_raw=bid_raw,
            ask=ask,
            ask_raw=ask_raw,
            last=last,
            volume=volume,
        )

    def read_bars(
        self,
        symbol: str,
        timeframe: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> tuple[ReadOnlyEnvelope, tuple[BarDTO, ...]]:
        tf_attr = _TIMEFRAME_ATTRS.get(timeframe.upper())
        if tf_attr is None:
            raise MT5ReadOnlyError(
                "INVALID_TIMEFRAME",
                f"Unsupported timeframe '{timeframe}'.",
                state=ReadinessState.ERROR,
            )
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        tf_map: dict[str, Any] = {
            "M1": getattr(client, "TIMEFRAME_M1", None),
            "M5": getattr(client, "TIMEFRAME_M5", None),
            "M15": getattr(client, "TIMEFRAME_M15", None),
            "M30": getattr(client, "TIMEFRAME_M30", None),
            "H1": getattr(client, "TIMEFRAME_H1", None),
            "H4": getattr(client, "TIMEFRAME_H4", None),
            "D1": getattr(client, "TIMEFRAME_D1", None),
            "W1": getattr(client, "TIMEFRAME_W1", None),
        }
        tf_code = tf_map.get(timeframe.upper())
        if tf_code is None:
            raise MT5ReadOnlyError(
                "TIMEFRAME_UNAVAILABLE",
                f"MT5 client does not define {tf_attr}.",
                state=ReadinessState.ERROR,
            )
        raw_bars = client.copy_rates_range(symbol, tf_code, start_utc, end_utc)
        if raw_bars is None:
            raise MT5ReadOnlyError(
                "BARS_UNAVAILABLE",
                "copy_rates_range() returned None.",
                state=ReadinessState.ERROR,
            )
        bars: list[BarDTO] = []
        for rec in raw_bars:
            t_utc = _epoch_to_utc(_extract_item(rec, "time"))
            o_dec, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "open"), field_name="open", allow_none=False
            )
            h_dec, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "high"), field_name="high", allow_none=False
            )
            l_dec, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "low"), field_name="low", allow_none=False
            )
            c_dec, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "close"), field_name="close", allow_none=False
            )
            tv_raw = _extract_item(rec, "tick_volume")
            if t_utc is None or o_dec is None or h_dec is None or l_dec is None or (
                c_dec is None
            ):
                raise MT5ReadOnlyError(
                    "INVALID_BAR_RECORD",
                    "Bar record missing required OHLC/time fields.",
                    state=ReadinessState.ERROR,
                )
            bars.append(
                BarDTO(
                    symbol=symbol,
                    timeframe=timeframe.upper(),
                    time_utc=t_utc,
                    open_price=o_dec,
                    high_price=h_dec,
                    low_price=l_dec,
                    close_price=c_dec,
                    tick_volume=int(tv_raw) if tv_raw is not None else 0,
                )
            )
        last_ts = bars[-1].time_utc if bars else None
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=last_ts,
            validity=DataValidityStatus.VALID,
            symbol=symbol,
        )
        return env, tuple(bars)

    def read_ticks_history(
        self,
        symbol: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> tuple[ReadOnlyEnvelope, tuple[TickQuoteDTO, ...]]:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        flags = getattr(client, "COPY_TICKS_ALL", 0)
        raw_ticks = client.copy_ticks_range(symbol, start_utc, end_utc, flags)
        if raw_ticks is None:
            raise MT5ReadOnlyError(
                "TICKS_HISTORY_UNAVAILABLE",
                "copy_ticks_range() returned None.",
                state=ReadinessState.ERROR,
            )
        ticks: list[TickQuoteDTO] = []
        for rec in raw_ticks:
            bid, bid_raw = parse_exact_mt5_decimal(
                _extract_item(rec, "bid"), field_name="bid"
            )
            ask, ask_raw = parse_exact_mt5_decimal(
                _extract_item(rec, "ask"), field_name="ask"
            )
            last, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "last"), field_name="last"
            )
            vol, _ = parse_exact_mt5_decimal(
                _extract_item(rec, "volume"), field_name="volume"
            )
            t_utc = _epoch_to_utc(_extract_item(rec, "time"))
            t_env = self._make_envelope(
                server=server,
                account_id=login,
                source_ts=t_utc,
                validity=DataValidityStatus.VALID,
                symbol=symbol,
            )
            ticks.append(
                TickQuoteDTO(
                    envelope=t_env,
                    symbol=symbol,
                    bid=bid,
                    bid_raw=bid_raw,
                    ask=ask,
                    ask_raw=ask_raw,
                    last=last,
                    volume=vol,
                )
            )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=ticks[-1].envelope.source_timestamp_utc if ticks else None,
            validity=DataValidityStatus.VALID,
            symbol=symbol,
        )
        return env, tuple(ticks)

    def read_positions(self) -> tuple[ReadOnlyEnvelope, tuple[PositionDTO, ...]]:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        raw_positions = client.positions_get()
        if raw_positions is None:
            raise MT5ReadOnlyError(
                "POSITIONS_UNAVAILABLE",
                "positions_get() returned None.",
                state=ReadinessState.ERROR,
            )
        positions: list[PositionDTO] = []
        for rec in raw_positions:
            vol, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume", None), field_name="volume", allow_none=False
            )
            p_open, _ = parse_exact_mt5_decimal(
                getattr(rec, "price_open", None),
                field_name="price_open",
                allow_none=False,
            )
            sl, _ = parse_exact_mt5_decimal(getattr(rec, "sl", None), field_name="sl")
            tp, _ = parse_exact_mt5_decimal(getattr(rec, "tp", None), field_name="tp")
            profit, _ = parse_exact_mt5_decimal(
                getattr(rec, "profit", None), field_name="profit"
            )
            swap, _ = parse_exact_mt5_decimal(
                getattr(rec, "swap", None), field_name="swap"
            )
            pos_type = _opt_int(rec, "type")
            side = "BUY" if pos_type == 0 else ("SELL" if pos_type == 1 else UNKNOWN_SENTINEL)
            t_utc = _epoch_to_utc(getattr(rec, "time", None)) or self._now_utc()
            positions.append(
                PositionDTO(
                    ticket=int(getattr(rec, "ticket", 0)),
                    symbol=_opt_str(rec, "symbol") or UNKNOWN_SENTINEL,
                    side=side,
                    volume=vol if vol is not None else Decimal(0),
                    price_open=p_open if p_open is not None else Decimal(0),
                    sl=sl,
                    tp=tp,
                    profit=profit,
                    swap=swap,
                    time_utc=t_utc,
                )
            )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=self._now_utc(),
            validity=DataValidityStatus.VALID,
        )
        return env, tuple(positions)

    def read_orders(self) -> tuple[ReadOnlyEnvelope, tuple[OrderDTO, ...]]:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        raw_orders = client.orders_get()
        if raw_orders is None:
            raise MT5ReadOnlyError(
                "ORDERS_UNAVAILABLE",
                "orders_get() returned None.",
                state=ReadinessState.ERROR,
            )
        orders: list[OrderDTO] = []
        for rec in raw_orders:
            v_init, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume_initial", None),
                field_name="volume_initial",
                allow_none=False,
            )
            v_curr, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume_current", None),
                field_name="volume_current",
                allow_none=False,
            )
            p_open, _ = parse_exact_mt5_decimal(
                getattr(rec, "price_open", None),
                field_name="price_open",
                allow_none=False,
            )
            sl, _ = parse_exact_mt5_decimal(getattr(rec, "sl", None), field_name="sl")
            tp, _ = parse_exact_mt5_decimal(getattr(rec, "tp", None), field_name="tp")
            t_utc = _epoch_to_utc(getattr(rec, "time_setup", None)) or self._now_utc()
            orders.append(
                OrderDTO(
                    ticket=int(getattr(rec, "ticket", 0)),
                    symbol=_opt_str(rec, "symbol") or UNKNOWN_SENTINEL,
                    order_type=_opt_enum_str(rec, "type") or UNKNOWN_SENTINEL,
                    volume_initial=v_init if v_init is not None else Decimal(0),
                    volume_current=v_curr if v_curr is not None else Decimal(0),
                    price_open=p_open if p_open is not None else Decimal(0),
                    sl=sl,
                    tp=tp,
                    time_setup_utc=t_utc,
                )
            )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=self._now_utc(),
            validity=DataValidityStatus.VALID,
        )
        return env, tuple(orders)

    def read_history(
        self,
        start_utc: datetime,
        end_utc: datetime,
    ) -> tuple[
        ReadOnlyEnvelope, tuple[HistoryOrderDTO, ...], tuple[HistoryDealDTO, ...]
    ]:
        client = self._ensure_connected()
        _, _, login, server = self._read_identity(client)
        raw_orders = client.history_orders_get(start_utc, end_utc)
        raw_deals = client.history_deals_get(start_utc, end_utc)
        if raw_orders is None or raw_deals is None:
            raise MT5ReadOnlyError(
                "HISTORY_UNAVAILABLE",
                "history_orders_get() or history_deals_get() returned None.",
                state=ReadinessState.ERROR,
            )
        h_orders: list[HistoryOrderDTO] = []
        for rec in raw_orders:
            v_init, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume_initial", None),
                field_name="volume_initial",
                allow_none=False,
            )
            v_curr, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume_current", None),
                field_name="volume_current",
                allow_none=False,
            )
            h_orders.append(
                HistoryOrderDTO(
                    ticket=int(getattr(rec, "ticket", 0)),
                    symbol=_opt_str(rec, "symbol") or UNKNOWN_SENTINEL,
                    order_type=_opt_enum_str(rec, "type") or UNKNOWN_SENTINEL,
                    state=_opt_enum_str(rec, "state") or UNKNOWN_SENTINEL,
                    volume_initial=v_init if v_init is not None else Decimal(0),
                    volume_current=v_curr if v_curr is not None else Decimal(0),
                    time_done_utc=_epoch_to_utc(getattr(rec, "time_done", None)),
                )
            )
        h_deals: list[HistoryDealDTO] = []
        for rec in raw_deals:
            vol, _ = parse_exact_mt5_decimal(
                getattr(rec, "volume", None), field_name="volume", allow_none=False
            )
            price, _ = parse_exact_mt5_decimal(
                getattr(rec, "price", None), field_name="price", allow_none=False
            )
            comm, _ = parse_exact_mt5_decimal(
                getattr(rec, "commission", None), field_name="commission"
            )
            swap, _ = parse_exact_mt5_decimal(
                getattr(rec, "swap", None), field_name="swap"
            )
            profit, _ = parse_exact_mt5_decimal(
                getattr(rec, "profit", None), field_name="profit"
            )
            t_utc = _epoch_to_utc(getattr(rec, "time", None)) or self._now_utc()
            h_deals.append(
                HistoryDealDTO(
                    ticket=int(getattr(rec, "ticket", 0)),
                    order_ticket=int(getattr(rec, "order", 0)),
                    symbol=_opt_str(rec, "symbol") or UNKNOWN_SENTINEL,
                    deal_type=_opt_enum_str(rec, "type") or UNKNOWN_SENTINEL,
                    volume=vol if vol is not None else Decimal(0),
                    price=price if price is not None else Decimal(0),
                    commission=comm,
                    swap=swap,
                    profit=profit,
                    time_utc=t_utc,
                )
            )
        env = self._make_envelope(
            server=server,
            account_id=login,
            source_ts=self._now_utc(),
            validity=DataValidityStatus.VALID,
        )
        return env, tuple(h_orders), tuple(h_deals)

    def capture_broker_profile(self, profile_version: str) -> BrokerCapabilityProfile:
        acct = self.read_account_info()
        symbols = self.read_symbols()
        return BrokerCapabilityProfile(
            broker_id=self._broker_id,
            broker_company=acct.company or UNKNOWN_SENTINEL,
            broker_server=acct.server or UNKNOWN_SENTINEL,
            account_id=acct.login or UNKNOWN_SENTINEL,
            account_currency=acct.currency or UNKNOWN_SENTINEL,
            account_type=acct.account_type or UNKNOWN_SENTINEL,
            terminal_id=self._terminal_id,
            captured_at_utc=self._now_utc(),
            profile_version=profile_version,
            source_status=self._source_status,
            symbols=symbols,
        )
