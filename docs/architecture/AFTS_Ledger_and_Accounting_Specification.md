# AFTS — Canonical Ledger, Accounting & Atomic Risk Reservation Specification (`P7`/`P9`)

**Status:** AUTHORITATIVE SPECIFICATION — Implementation scheduled for Phase 3 (`Gate C`).
**Authority:** `ADR-0003`, `ADR-0005`.

---

## 1. Atomic Risk Reservation Lifecycle (PostgreSQL ACID)

### Critical Invariant (Zero Undercount / Zero Double-Count)
At every committed database state:
```text
TotalCommittedRisk(account) = Σ(open_position_risk_actual) + Σ(active_unfilled_reserved_risk)
TotalCommittedRisk(account) <= portfolio_cap(account)
```
No `asyncio.Lock` alone is accepted as sufficient protection. All budget checks and state transitions execute inside **PostgreSQL transactions** locking `account_risk_state` with **`SELECT ... FOR UPDATE`** (account-level serialization).

### 13 Reservation Lifecycle States
*(Note: The lifecycle has exactly **13 states** below; the table following defines **18 operational scenarios** exercising those states — never conflate these two counts.)*
`REQUESTED → RESERVED → SUBMITTED → ACKNOWLEDGED → PARTIALLY_FILLED → CONSUMED`
Additional controlled states: `REJECTED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `UNKNOWN`, `RECONCILING`, `RELEASED`.

### Complete 18-Scenario Operational Specification

| # | Scenario | Transaction / Locking Rule | Budget Effect |
|---:|---|---|---|
| 1 | Reservation creation | `BEGIN` → `SELECT ... FOR UPDATE` on `account_risk_state` → check `open + active_reserved + req <= cap` → `INSERT RESERVED` → `COMMIT` | `active_reserved += req` |
| 2 | Idempotent duplicate request | `UNIQUE(account_id, idempotency_key)` checked inside tx; return stored record | No change |
| 3 | Authorization issuance | Same tx or linked FK `risk_authorizations(reservation_id)` bound to mandate/broker/data/SL/vol/expiry | Remains `active_reserved` |
| 4 | Authorization expiry (never submitted) | Only if **zero linked submitted order** exists: `RESERVED → EXPIRED → RELEASED` | `active_reserved -= remaining` |
| 5 | Submission to EA | Atomic link `order_id` + `client_order_id`, status `SUBMITTED`. **Local TTL expiry can no longer auto-release!** | Remains `active_reserved` |
| 6 | Broker acknowledgement | Record `broker_order_ticket`, transition `SUBMITTED → ACKNOWLEDGED` | Remains `active_reserved` |
| 7 | Partial fill | In **one atomic tx**: insert unique `broker_deal_id`, `consumed += fill_risk`, `remaining -= fill_risk`, `open_position_risk += fill_risk`, status `PARTIALLY_FILLED` | Net delta = `0` (plus any slippage overage) |
| 8 | Multiple fills | Same atomic tx per unique `broker_deal_id`; idempotent replay ignored | Exact transfer per fill |
| 9 | Full fill | Last fill transfers remaining; status `CONSUMED`, `remaining = 0`; adjust `open_position_risk` to actual verified SL/fill risk | Reserved `0` / Open = actual |
| 10 | Rejection | Broker terminal reject with `0` fills → `REJECTED → RELEASED` | `active_reserved -= remaining` |
| 11 | Cancellation | `CANCEL_PENDING` keeps reservation active until broker confirms terminal `CANCELLED` | Only unfilled `remaining` released |
| 12 | Cancellation timeout | Transition `CANCEL_PENDING → UNKNOWN` → **HOLD reservation** until `RECONCILING` resolves | Remains `active_reserved` |
| 13 | Unknown broker response | `SUBMITTED/ACKNOWLEDGED/CANCEL_PENDING → UNKNOWN` (**never release, never retry**) | Remains `active_reserved` |
| 14 | Python restart | Reload state from PostgreSQL; enter `R` recovery; block new entries until broker reconciliation | All held reservations intact |
| 15 | Database restart | Fail closed (`503`/entry halt); verify WAL durability; reconcile against MT5 before resuming | No in-memory-only risk state |
| 16 | MT5 restart | EA re-authenticates with incremented `session_epoch`; full snapshot sync & reconciliation | Unresolved orders stay held |
| 17 | Broker reconnection | Transition unresolved orders/reservations to `RECONCILING`; match by `broker_order_ticket`/`client_order_id`/`deal_id` | Recomputed against broker truth |
| 18 | Reconciliation vs positions/deals | Rebuild `open_position_risk` from verified MT5 open positions; release residual reservations only when order is provably terminal & all deals ingested | Emit `RECONCILIATION_DIFFERENCE` on mismatch |

**Core Uniqueness Constraints:** `UNIQUE(account_id, idempotency_key)` on `risk_reservations`, `UNIQUE(account_id, broker_deal_id)` on `deals`, `UNIQUE(account_id, client_order_id)` on `orders`, `CHECK (remaining_reserved >= 0)`, `CHECK (open_risk_amount >= 0)`.

---

## 2. Two Distinct Drawdown Metrics & Accounting Formulas (`ADR-0005`)

| Metric | Formula | Purpose | Cashflow Behavior |
|---|---|---|---|
| **Balance** | Cumulative realized closed P&L + deposits − withdrawals + realized fees/swaps | Broker cash balance | Changes with deposits/withdrawals |
| **Equity** | `Balance + Unrealized P&L` | Real-time liquidation value proxy | Changes with deposits/withdrawals |
| **Free Margin** | `Equity − Used Margin` | Available margin for new trades | Changes with cashflows & open risk |
| **Units (`U`)** | `U_0 = E_0 / 1.0`; on external cashflow `CF`: `ΔU = CF / NAV_pre`; `U_post = U_pre + ΔU` | Investor share count | Mints/redeems units |
| **Unitized NAV** | `NAV_t = Equity_t / U_t` (`NAV_0 = 1.00000000`) | Cashflow-neutral price per unit | **Invariant** across deposits/withdrawals |
| **Performance HWM (`HWM_nav`)** | `max(NAV_0, ..., NAV_t)` (updated only on reconciled snapshots) | Performance peak | Adjusted automatically by `U` |
| **Performance DD (`DD_perf`)** | `max(0, (HWM_nav − NAV_t) / HWM_nav)` | **Performance reporting & strategy evaluation** | Unaffected by deposits/withdrawals |
| **Operational Reference (`E_ref`)** | Explicit dollar HWM of actual broker equity; on deposit `E_ref += CF`; on withdrawal `E_ref = max(Equity_post, E_ref − |CF|)` (owner-auditable policy) | Capital-protection reference | Explicitly adjusted on documented cashflows only |
| **Account Equity DD (`DD_equity`)** | `max(0, (E_ref − Equity_actual) / E_ref)` | **Capital-protection & emergency triggers (`E1–E4`)** | Reflects actual dollar stress |
| **TWR** | `(NAV_t / NAV_0) − 1` | Time-weighted investment return | Cashflow-independent |
| **MWR / XIRR** | Internal rate of return solving `Σ CF_i / (1 + r)^((t_i − t_0)/365) + E_end / (1 + r)^T = 0` | Money-weighted realized investor return | Cashflow-sensitive |

- **Trading Costs:** Commissions, swaps, and fees reduce `Equity_pre` → directly reduce `NAV_t`, `TWR`, and worsen `DD_perf` and `DD_equity`.
- **Emergency Trigger Rule:** Protection states (`E1–E4`) evaluate `max(DD_equity, DD_perf)` unless Mandate sets separate explicit thresholds, so neither withdrawals trigger false halts nor real dollar drops hide behind `NAV`.
- **Edge-Case Tests Required:** Deposit before profit/loss, withdrawal during drawdown, full withdrawal to near-zero `E_pre`, zero/negative equity guard, triple-swap rollover, commission billed separately from deal close, concurrent snapshot + cashflow ordering.

---

## 3. Canonical Append-Only Portfolio Ledger (`P9`)

- **Immutability:** `ledger_events` is strictly **append-only** (no `UPDATE` or `DELETE` on historical financial facts).
- **Mandatory Event Types:** `ORDER_CREATED`, `ORDER_SUBMITTED`, `ORDER_ACKNOWLEDGED`, `PARTIAL_FILL`, `FULL_FILL`, `POSITION_OPENED`, `POSITION_MODIFIED`, `POSITION_REDUCED`, `POSITION_CLOSED`, `COMMISSION`, `SWAP`, `FEE`, `DEPOSIT`, `WITHDRAWAL`, `BALANCE_ADJUSTMENT`, `CORRECTION`, `REVERSAL`, `RECONCILIATION_DIFFERENCE`.
- **Ingestion & Idempotency:** Every broker event carries a composite unique key `(account_id, broker_event_type, broker_event_id)`. Duplicate deliveries are logged as duplicates and skipped without mutating balances.
- **Late / Out-of-Order Events:** Ordered by `(effective_broker_time_utc, ingestion_seq)`. If a late event precedes the last computed NAV snapshot, trigger deterministic replay from that snapshot forward and record a new `ledger_snapshot_version`.
- **Corrections & Reversals:** Never overwrite historical rows. Emit a `REVERSAL` referencing `reverses_event_id` plus a new `CORRECTION` event with audit reason and source evidence.
- **Partial Fill / Partial Close:** Track lot-level FIFO/broker-position mapping with exact realized P&L, proportional commission, swap, and remaining open volume.
- **Currency Conversion:** Store both `original_amount` + `original_currency` and `account_amount` + `account_currency` + `fx_rate` + `fx_source` + `fx_timestamp_utc`.
- **Reconciliation Differences:** Any delta exceeding symbol/currency rounding tolerance emits `RECONCILIATION_DIFFERENCE`, halts new entries (`E2`) until classified and resolved, and requires audit sign-off for unexplained variances.
