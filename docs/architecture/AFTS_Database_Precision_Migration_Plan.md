# AFTS — Database Precision & Multi-Currency Migration Plan (`AUD-10`)

**Status:** `DEFERRED` (Controlled Phase 3 Migration — NOT executed in Batch 1).
**Scope:** Resolves schema drift between Phase 1 ORM stubs (`database/models.py`, migration `0001_phase1_foundation.py`) and Batch 1 Schema `v2.0.0` (`core/domain/models.py`, `core/risk/engine.py`).
**Hard Rule:** `database/migrations/versions/0001_phase1_foundation.py` MUST NOT be rewritten retroactively. All changes ship as a new, forward-only reversible Alembic revision (`0002_schema_v2_precision_and_multicurrency`) during Phase 3 once live PostgreSQL CI is active.

---

## 1. Identified Mismatches

| Table | Column / Constraint | Current (`0001_phase1_foundation`) | Schema `v2.0.0` Contract | Risk / Impact |
|---|---|---|---|---|
| `mandate_versions` | `base_capital` | `Numeric(28, 8)` | Max 64 total digits, max 36 fractional digits (`NUMERIC(64, 36)`) | Values with `> 20` integer digits or `> 8` fractional digits overflow or truncate silently on write. |
| `broker_spec_snapshots` | `volume_min`, `volume_max`, `volume_step`, `symbol_volume_limit` | `Numeric(28, 8)` | `NUMERIC(64, 36)` (exact scaled decimal, no implicit rounding) | High-precision broker step/limit specs cannot be persisted losslessly. |
| `broker_spec_snapshots` | `broker_id` | Missing | Required `String(64) NOT NULL` | Multi-broker uniqueness cannot be enforced (`uq_broker_spec_symbol_version` lacks `broker_id`). |
| `broker_spec_snapshots` | `base_asset`, `quote_currency`, `account_currency`, `profit_currency`, `margin_currency` | Missing | Required `String(3) NOT NULL` (validated against pinned ISO-4217 registry or active extension) | Cannot persist full denomination metadata for FX binding & audit replay. |
| `broker_spec_snapshots` | `margin_calc_mode` | Missing | Required `String(32) NOT NULL` | Cannot fail closed on unsupported margin modes from persisted snapshots. |
| `broker_spec_snapshots` | `contract_size`, `tick_size`, `tick_value`, `stops_level` | Missing | Nullable `NUMERIC(64, 36)` (validated non-null/positive before approval) | Incomplete audit record for deterministic P7 replay. |
| `broker_spec_snapshots` | Unique constraint | `(symbol, spec_version)` | `(broker_id, symbol, spec_version)` | Two brokers using the same symbol/version collide. |

*(Note: Full `P7` risk reservation, `P9` canonical ledger, `fx_conversion_quotes`, and `cost_provenance_records` tables remain scheduled for Phase 3–4 per `ADR-0001`.)*

---

## 2. Precision Strategy & Alternative Comparison

- **Recommended Option A — `NUMERIC(64, 36)`** (PostgreSQL supports arbitrary `NUMERIC(p, s)` up to `p=1000`):
  - Wait: `NUMERIC(64, 36)` allows `64 - 36 = 28` integer digits AND `36` fractional digits simultaneously.
  - **Edge case caveat:** Schema `v2.0.0` allows up to `64` total digits with *variable* split (e.g., `1E+63` has 64 integer digits and 0 fractional digits). `NUMERIC(64, 36)` would reject `1E+63`!
- **Recommended Option B — Exact Lossless Storage (`NUMERIC(100, 36)` or `NUMERIC` + CHECK constraint):**
  - PostgreSQL unbounded `NUMERIC` (or `NUMERIC(100, 36)`) combined with an explicit SQL `CHECK` or application-layer validator enforcing `total_digits <= 64` and `scale <= 36` stores **every** legal Schema `v2.0.0` value losslessly without truncation.
  - Recommendation for Phase 3: **`NUMERIC(100, 36)`** with `CHECK` constraints for non-negativity/positivity and an explicit Alembic `upgrade()` + `downgrade()` test against real PostgreSQL.

---

## 3. Backward-Compatibility & Rollout Plan (Phase 3)

1. **Expand (`0002_schema_v2_precision_and_multicurrency`):**
   - Widen `Numeric(28, 8)` columns to `NUMERIC(100, 36)` (lossless widen in PostgreSQL; requires table rewrite only on large tables — negligible in Phase 1/3).
   - Add new broker-scoping & currency columns as `NULL` first (or with explicit legacy sentinel `'LEGACY_UNMIGRATED'` rejected by `P7` fail-closed guards), backfill existing rows if any, then tighten `NOT NULL` and update unique constraint to `(broker_id, symbol, spec_version)`.
2. **Verify:**
   - Run `alembic upgrade head && alembic downgrade -1 && alembic upgrade head` against live PostgreSQL in CI.
   - Assert exact round-trip of: `Decimal("1E+63")`, `Decimal("0." + "0"*35 + "1")`, `Decimal("1" * 28 + "." + "0" * 36)`, and `JPY`/`BHD`/`CLF` minor-unit boundaries.
3. **Contract:**
   - Remove temporary nullable transition defaults only after all producers write full Schema `v2.0.0` rows.

---

## 4. Rollback Plan

- `downgrade()` restores `(symbol, spec_version)` constraint and drops added columns; if any stored value exceeds `Numeric(28, 8)`, `downgrade()` MUST abort with an explicit error rather than silently truncating financial precision.
