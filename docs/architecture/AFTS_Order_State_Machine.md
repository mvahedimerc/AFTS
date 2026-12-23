# AFTS — Canonical Order State Machine & Entity Relationships (`P8`)

**Status:** AUTHORITATIVE SPECIFICATION — Implementation scheduled for Phase 4 (`Gate D`, Demo only).
**Precondition:** Phase 3 (`P0`, `P7`, `P9`) qualified (`Gate C`).

---

## 1. Entity Relationship Chain
```text
StrategySignal (P4) → PortfolioAllocation (P5) → RiskAssessment (P7)
  → RiskReservation (DB locked) → RiskAuthorization (P7 bound token)
  → ExecutionAuthorization (P8 pre-dispatch re-check + EA Local Guard)
  → Order (client_order_id) → BrokerOrder (MT5 ticket)
  → Deal(s) (unique broker_deal_id, 0..N) → Position (MT5 live state)
  → LedgerEvent(s) (P9 append-only)
```
Every state transition records a durable audit event (`IFC-12`) with `correlation_id`, `idempotency_key`, `actor`, `from_state`, `to_state`, `reason`, and `timestamp_utc`.

---

## 2. Official 13-State Transition Matrix

| Current State | Allowed Next States | Transition Guard / Reservation Effect | Trigger Event |
|---|---|---|---|
| `CREATED` | `VALIDATED`, `REJECTED` | Schema + `UNIQUE(client_order_id)` valid | `ORDER_VALIDATE` |
| `VALIDATED` | `AUTHORIZED`, `REJECTED`, `EXPIRED` | Valid `RiskReservation` + bound `RiskAuthorization` | `RISK_DECISION` |
| `AUTHORIZED` | `SUBMITTED`, `EXPIRED`, `CANCELLED`, `REJECTED` | Fresh Execution Auth + EA Local Guard check; reservation locked to `order_id` | `EXEC_DISPATCH` |
| `SUBMITTED` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | Broker reply or `10s` timeout (`TIMEOUT → UNKNOWN`, hold reservation) | `BROKER_ACK` / `TIMEOUT` |
| `ACKNOWLEDGED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `REJECTED`, `UNKNOWN` | Broker execution/cancel update or disconnect | `BROKER_EVENT` / `DISCONNECT` |
| `PARTIALLY_FILLED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `UNKNOWN` | Unique `broker_deal_id`; atomic `reserved → open_position_risk` transfer | `DEAL_FILL` / `CANCEL_REQ` |
| `CANCEL_PENDING` | `CANCELLED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | Fill may race cancel; hold residual reservation until broker confirms | `CANCEL_RESULT` / `TIMEOUT` |
| `UNKNOWN` | **`RECONCILING` ONLY** | **No retry, no resend, no reservation release** | `START_RECONCILE` |
| `RECONCILING` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `CANCELLED`, `REJECTED`, `EXPIRED`, `UNKNOWN` | Match MT5 active orders + history deals + positions by ticket/`client_order_id` | `RECONCILE_RESULT` |
| `FILLED` | *(Terminal)* | `RiskReservation = CONSUMED`; full risk tracked in open position | — |
| `REJECTED` | *(Terminal)* | Only with proven `0` fills → release reservation | — |
| `CANCELLED` | *(Terminal)* | Only after broker confirms no pending fill → release unfilled residual | — |
| `EXPIRED` | *(Terminal)* | Only after broker confirms expired without fill → release unfilled residual | — |

### Forbidden Transitions (Raise Exception + Fail Closed + Critical Audit Alert)
- `UNKNOWN → SUBMITTED`, `UNKNOWN → CREATED`, `UNKNOWN → AUTHORIZED` (violates No Blind Retry).
- Any outgoing transition from terminal states (`FILLED`, `REJECTED`, `CANCELLED`, `EXPIRED`) — late broker corrections create `RECONCILIATION_DIFFERENCE` + `P9` `CORRECTION`/`REVERSAL`, **never** silent state rewrites!
- Cancel/Replace is modeled as explicit `CANCEL_PENDING → CANCELLED` (verified) followed by a **new** `Order` + `RiskReservation` (or atomic amend only if broker supports server-side modify verified in `P1.5`).

### Terminal Confirmation Rule Under Delayed Broker Data
An order may move to terminal `CANCELLED`/`REJECTED`/`EXPIRED` **only** when MT5 explicitly reports the final order state **and** history deal scan confirms exact cumulative filled volume equals recorded `filled_volume`. While data is incomplete or delayed, it stays **`UNKNOWN` / `RECONCILING`**.
