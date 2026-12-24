# AFTS — Canonical Risk Engine Specification (`P7`)

**Status:** AUTHORITATIVE SPECIFICATION — Batch 1 Schema `v2.0.0` core primitives implemented (`core/risk/engine.py`, `core/risk/policy.py`, `core/financial/decimal_math.py`, `src/lib/riskMathV2.ts`); full `P7` DB-backed atomic reservation service scheduled for Phase 3.
**Authority:** `ADR-0002`, `ADR-0006`.
**Critical Boundary:** Frontend calculators (`src/components/RiskCalculator.tsx` v1 preview and `src/lib/riskMathV2.ts` mirror) are illustrative only and never authorize trades. Final risk decisions execute exclusively in Python `P7` (Single-Worker in Batch 1) and are re-verified locally by the MQL5 EA Safety Guard.

---

## 1. Numeric Precision & Conservative Rounding

- **Arithmetic:** Python `decimal.Decimal` with precision **`>= 28` significant digits** (never IEEE-754 binary `float` or epsilon hacks like `+ 1e-9`).
- **Rounding Policy:**
  - Costs, fees, buffers, required margin, and risk estimates: **`ROUND_CEILING`** (conservative upper bound).
  - Position volumes and reduction volumes: **`ROUND_FLOOR`** (conservative lower bound).
- **Timestamp & Currency:** All timestamps in UTC; all risk monetary values converted to `account_currency` using verified, timestamped FX quotes on the conservative side (`Bid`/`Ask` against the position).

---

## 2. Broker Volume Ladder (Never Zero-Originated)

Valid volume set for every instrument:
```text
V = { volume_min + n × volume_step | n ∈ ℤ, n >= 0, V <= min(volume_max, symbol_volume_limit) }
```
- **Forbidden:** Assuming `0` is the ladder origin (e.g., `floor(v / step) * step`). With `volume_min = 0.10` and `volume_step = 0.25`, valid volumes are `0.10, 0.35, 0.60, 0.85, ...` — `0.25` is **INVALID**.
- **Forbidden:** `Math.round(1 / step)` (fails for non-unit fractions such as `0.03`, yielding `33` instead of exact Decimal division).
- **Forbidden:** Rounding upward to meet `volume_min` when `volume_min` breaches the risk or margin budget (`LOT-001`).

Exact ladder floor function:
```text
floor_to_ladder(upper_bound, volume_min, volume_step):
  if volume_step <= 0 or volume_min < 0 or upper_bound < volume_min:
      return REJECT_LOT_001
  n = floor((upper_bound - volume_min) / volume_step)   # exact Decimal integer floor
  v = volume_min + n * volume_step
  assert (v - volume_min) % volume_step == Decimal('0')
  assert v <= upper_bound
  return v
```

---

## 3. Single Authoritative Risk Formula & Zero Double-Counting Cost Model

### Authoritative Total Risk Formula
```text
R_trade(V) = fixed_order_costs
           + V × (loss_per_lot_at_sl
                + entry_spread_adjustment_per_lot
                + exit_spread_adjustment_per_lot
                + commission_per_lot_entry
                + commission_per_lot_exit
                + swap_allowance_per_lot
                + slippage_buffer_per_lot
                + exec_uncertainty_buffer_per_lot)
```
*(Fixed per-order costs are added **outside** the per-lot term and must NEVER also be baked into any per-lot component.)*

### Exactly-Once Cost Accounting Matrix

| Component | Meaning | Basis A: `EXECUTABLE_PRICE_BASIS` (Preferred: MT5 `OrderCalcProfit(entry_exec, sl_exec)`) | Basis B: `MID_OR_SIGNAL_PRICE_BASIS` | Counted Exactly Once Rule |
|---|---|---|---|---|
| **Entry Price** | Expected fill quote | BUY: `Ask` / SELL: `Bid` | Reference/Mid quote | Must be explicitly tagged on every `RiskAssessment` |
| **Stop Trigger Price** | Broker stop execution trigger | BUY: `Bid` / SELL: `Ask` | Reference SL price | Side-matched with entry |
| **LossPerVolumeAtSL** | Loss for `1.00` lot from Entry to SL | Computed via MT5 `OrderCalcProfit` or verified `tick_size`/`tick_value`/`contract_size`/`profit_calc_mode` + FX conversion | Distance-based estimate | **Never** use a universal `pip_value` formula |
| **Entry Spread** | Half-spread / full-spread cost on entry | **`0`** (already embedded in executable quote spread) | `0.5 × spread_entry` (or full `1.0×` if exit is `0`) | Zero double-count enforced by schema validator |
| **Exit Spread** | Spread cost when SL executes | **`0`** if BUY SL evaluated at `Bid` & SELL SL evaluated at `Ask`; add adjustment **only** if widening buffer is modeled separately | `0.5 × spread_exit` (if entry is `0.5×`) | Explicitly separated from Slippage |
| **Commission (per lot)** | Broker volume fee | `commission_entry_per_lot + commission_exit_per_lot` | Same | Per-side rates stored separately in `P1.5` |
| **Fixed Min Commission** | Ticket-level floor fee | `fixed_order_costs` (added once, NOT multiplied by `V`) | Same | Outside `V × (...)` term |
| **Swap Allowance** | Financing for planned horizon | `holding_days × adverse_swap_rate` incl. triple-swap day (`0` if strictly intraday & enforced) | Same | Converted to `account_currency` |
| **Slippage Buffer** | Adverse execution deviation beyond quote | Configurable conservative model (`ENGINEERING DEFAULT` when uncalibrated); empirical Demo percentile once `sample_count >= min_slippage_samples` | Same | Never shrinks risk estimate; normal entry vs emergency exit separated |
| **Execution Uncertainty** | Gap/latency/requote/cost-model uncertainty buffer | Positive buffer (`ROUND_CEILING`) when broker cost data has measured variance or partial availability | Same | Higher conservative buffer if commission is inferred |

### Slippage Buffer Estimation & Tolerance Policy (`A4`)
Arbitrary coefficients (such as `0.10 × ATR_14` or `0.25 × StopDistance`) are **not** empirically validated and must **not** be treated as authoritative constants.
- **Empirical Mode (Sufficient Demo Data):** When `sample_count >= min_slippage_samples` (configurable `ENGINEERING DEFAULT`, e.g., `30` executions per `symbol + session + order_type`), estimate **adverse** slippage using an explicit documented method and high percentile (e.g., `p95` of `max(0, adverse_fill_deviation)`, `ROUND_CEILING`), recording `method`, `sample_count`, `percentile`, and `data_window_utc`.
- **Strategy Tolerance Cap:** Every strategy declares `max_slippage_tolerance_per_lot`. If the conservative estimated slippage exceeds that tolerance → **REJECT (`REJECT_SLIPPAGE_TOLERANCE`)** for new entries.
- **Insufficient Data Fallback:** When `sample_count < min_slippage_samples`, apply either an explicitly tagged `ENGINEERING DEFAULT` conservative fallback buffer (`slippage_fallback_mode = CONSERVATIVE_DEFAULT`) or fail closed (`slippage_fallback_mode = REJECT_INSUFFICIENT_DATA`). Never silently assume `0` slippage.
- **No Risk Shrinking:** Slippage estimation must **never** shrink the total risk estimate merely to fit inside a budget or tolerance cap.
- **Emergency Exits (`E3/E4`):** Slippage is recorded and evaluated for exit sequencing, but must **never** indefinitely veto required emergency exits.

### Fallback & `UNKNOWN` Broker Specification Policy
- **Hard Reject (`REJECT_INVALID_BROKER_SPEC`):** If ANY of `volume_min`, `volume_max`, `volume_step`, `symbol_volume_limit`, `contract_size`, `tick_size`, `tick_value`, `profit_calculation_mode`, `account_currency_fx_rate`, or `stops_level` is `UNKNOWN`, stale, zero (where positive required), or invalid.
- **Cost-Model Uncertainty:** If `commission` is temporarily not exposed directly by MT5 API but has been empirically measured on the same account/symbol in `P1.5`, tag as `ESTIMATED_MEASURED` with explicit `exec_uncertainty_buffer`. If neither exposed nor measured → `UNKNOWN` → **Fail Closed (`REJECT_UNKNOWN_COST`)**.

---

## 4. Three Risk Profiles & Owner-Approved Normal Demo Mandate

Reference base capital: **USD 2,000** (no external capital injection assumed). All values are Demo engineering defaults requiring validation before Live.

| Parameter | Capital Preservation | Normal (Approved Demo Default) | Controlled Growth |
|---|---:|---:|---:|
| Target risk / trade | `0.10%` (`$2.00`) | `0.20%` (`$4.00`) | `0.35%` (`$7.00`) |
| Max risk / trade | `0.20%` (`$4.00`) | `0.35%` (`$7.00`) | `0.50%` (`$10.00`) |
| Open portfolio risk cap | `0.50%` (`$10.00`) | `1.00%` (`$20.00`) | `1.50%` (`$30.00`) |
| DD warning (`E1`) | `2.0%` | `3.0%` | `4.0%` |
| Risk reduction threshold | `3.0%` | `4.5%` | `6.0%` |
| New entry freeze (`E2`) | `4.0%` | `6.0%` | `8.0%` |
| Hard protection (`E3`) | `5.0%` | `7.0%` | `10.0%` |

### Profile Sizing Rules
1. **Normal Mode (Demo):** Uses an explicitly configured **`fixed_demo_lot` per `Symbol + Strategy + Timeframe`**. Equity growth **must NOT** automatically increase this volume (`LOT-003`). Before every authorization, verify exact ladder membership, `[volume_min, min(volume_max, symbol_volume_limit)]`, `R_trade(fixed_demo_lot) <= min(max_risk_per_trade, remaining_portfolio_budget)`, and `margin <= free_margin_after_buffer`. If invalid or over budget → **REJECT** (never silently switch profiles or substitute a different volume).
2. **Capital Preservation:** Uses `volume_min` **only** if `R_trade(volume_min)` and margin pass all caps.
3. **Controlled Growth:** Dynamic risk-based sizing floored onto the exact broker ladder using `min(target_bound, max_bound, margin_bound, volume_max, symbol_volume_limit)`. AI confidence alone **never** increases volume or risk limits.

---

## 5. Spread/MAD Gate & Cold Start Policy (`ARR-009`)
- Entry gate: `SpreadLimit = min(StrategyCostLimit, MedianSpread + 3 × MAD)` (valid only when `sample_count >= spread_min_samples`, configurable default `100` valid quotes per `symbol + session` — **not** a universal constant).
- `sample_count < spread_min_samples` → explicit `COLD_START` → `NO_TRADE` (no fabricated thresholds).
- `MAD == 0` → `LOW_VARIANCE_FALLBACK` using conservative `StrategyCostLimit`.
- Emergency exits (`E3/E4`) are **never** indefinitely vetoed by spread/slippage limits.

---

## 6. Workbench Calculator Status (`src/components/RiskCalculator.tsx`)
The historical Phase 0 float-based calculator defects listed in earlier drafts were replaced in Phase 1 by `src/lib/riskMath.ts` (exact BigInt v1 mirror). Note that:
1. `src/components/RiskCalculator.tsx` currently renders the **Phase 1 v1 preview** (`src/lib/riskMath.ts`), **not** the full Schema `v2.0.0` engine (`src/lib/riskMathV2.ts`).
2. The comparison-table helper cells inside `RiskCalculator.tsx` use display-only `Number(equity)` / `.toFixed(2)` formatting; they are strictly non-authoritative UI previews.
3. Full Schema `v2.0.0` Persian/RTL/Peyda UI migration is deferred until the dedicated UI/UX implementation phase (`docs/architecture/AFTS_UI_UX_Architecture_Plan.md`).
