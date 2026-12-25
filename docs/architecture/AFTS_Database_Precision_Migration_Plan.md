# AFTS — Database Precision & Multi-Currency Migration Plan (`AUD-10` / `ADR-0011`)

**Status:** `DEFERRED` (Target: `B2.1` / Phase 3 Controlled Migration — **NOT executed in `B2.0`**).
**Scope:** Resolves schema drift between Phase 1 ORM stubs (`database/models.py`, migration `0001_phase1_foundation.py`) and Batch 1 Schema `v2.0.0` (`core/domain/models.py`, `core/risk/engine.py`), plus `E.3` ERD integrity requirements.
**Hard Rule:** `database/migrations/versions/0001_phase1_foundation.py` MUST NOT be rewritten retroactively. All changes ship as a new, forward-only reversible Alembic revision (`0002_schema_v2_precision_and_multicurrency`) during `B2.1` once live PostgreSQL CI is active.

---

## 1. Identified Mismatches

| Table | Column / Constraint | Current (`0001_phase1_foundation`) | Schema `v2.0.0` / `B2.1` Target Contract | Risk / Impact |
|---|---|---|---|---|
| `mandate_versions` | `base_capital` | `Numeric(28, 8)` | `NUMERIC(100, 36)` + SQL `CHECK` (`<= 64` total, `<= 36` frac) | Values with `> 20` integer digits or `> 8` fractional digits overflow or truncate silently on write. |
| `broker_spec_snapshots` | `volume_min`, `volume_max`, `volume_step`, `symbol_volume_limit` | `Numeric(28, 8)` | `NUMERIC(100, 36)` + SQL `CHECK` (`<= 64` total, `<= 36` frac) | High-precision broker step/limit specs cannot be persisted losslessly. |
| `broker_spec_snapshots` | `broker_id` | Missing | Required `String(64) NOT NULL` | Multi-broker uniqueness cannot be enforced (`uq_broker_spec_symbol_version` lacks `broker_id`). |
| `broker_spec_snapshots` | `base_asset`, `quote_currency`, `account_currency`, `profit_currency`, `margin_currency` | Missing | Required `String(3) NOT NULL` (validated against pinned ISO-4217 registry or active extension) | Cannot persist full denomination metadata for FX binding & audit replay. |
| `broker_spec_snapshots` | `margin_calc_mode` | Missing | Required `String(32) NOT NULL` | Cannot fail closed on unsupported margin modes from persisted snapshots. |
| `broker_spec_snapshots` | `contract_size`, `tick_size`, `tick_value`, `stops_level` | Missing | Nullable `NUMERIC(100, 36)` + SQL `CHECK` (validated non-null/positive before approval) | Incomplete audit record for deterministic `P7` replay. |
| `broker_spec_snapshots` | Unique constraint | `(symbol, spec_version)` | `(broker_id, symbol, spec_version)` (handling nullable legacy `broker_id` safely) | Two brokers using the same symbol/version collide, or `NULL` bypasses uniqueness. |

*(Note: Full `P7` risk reservation, `P9` canonical ledger, `fx_conversion_quotes`, and `cost_provenance_records` tables remain scheduled for `B2.1` / Phase 3–4 per `ADR-0001`.)*

---

## 2. Exact Precision Proof (`VARCHAR(72)` Retired — `ADR-0011`)

From `core/domain/models.py` (`MAX_DECIMAL_TOTAL_DIGITS = 64`, `MAX_DECIMAL_FRACTIONAL_DIGITS = 36`) and `core/financial/decimal_math.py` (grammar `^[+-]?\d+(\.\d+)?$`):

| Case | Structure | Exact Max Length (signed) |
|---|---|---|
| Pure integer max (`frac = 0`) | `±` + 64 integer digits | **`65` chars** |
| Mixed integer + fraction max (`frac = 36`) | `±` + 28 integer digits + `.` + 36 fractional digits | **`66` chars** (`65` unsigned) |
| Zero with max negative exponent (`0E-36`) | `±` + `0.` + 36 fractional zeros | **`39` chars** |
| Unconstrained PostgreSQL `NUMERIC(100, 36)` | `±` + 64 integer digits + `.` + 36 fractional digits | **`102` chars** |

- **Mathematical mismatch retired:** Previous draft text pairing `NUMERIC(100, 36)` with `*_exact_text VARCHAR(72)` is **mathematically inconsistent** and **RETIRED** (it fits neither the exact Batch 1 cap of `66` tightly nor the unconstrained `NUMERIC(100, 36)` cap of `102`).
- **Locked `B2.1` Target Contract:**
  1. Use PostgreSQL **`NUMERIC(100, 36)`** as the numeric storage envelope (unlike `NUMERIC(64, 36)`, it never rejects legal `Decimal("1E+63")`).
  2. Enforce Batch 1 bounds via explicit SQL `CHECK` constraints (`total_digits <= 64`, `fractional_digits <= 36`, plus non-negativity/positivity where required).
  3. If `*_exact_text` columns are added in `B2.1`, size them strictly as **`VARCHAR(66)`** scoped to Batch 1-bounded canonical values (or **`VARCHAR(102)`** only if ever storing unconstrained `NUMERIC(100, 36)` values).

---

## 3. `E.3` ERD Integrity, Reproducibility & Audit Hash-Chain Rules (`B2.1` / `B2.3`)

1. **`NULL` Uniqueness Safety:** Any unique constraint spanning a nullable column (e.g., transitional `broker_id` during legacy migration) MUST use PostgreSQL `NULLS NOT DISTINCT` or an explicit partial unique index (`WHERE broker_id IS NOT NULL` + separate sentinel uniqueness) so duplicate `NULL` rows can never bypass uniqueness.
2. **Non-Cascading Historical Integrity:** All foreign keys referencing historical financial, mandate, broker-spec, risk-evaluation, reservation, ledger, or audit rows MUST use **`ON DELETE RESTRICT`** (never `ON DELETE CASCADE` or `ON DELETE SET NULL` that erases provenance).
3. **Evaluation Reproducibility References:** Persisted risk evaluations MUST store immutable references/snapshots for `mandate_version`, `financial_config_version`, `risk_policy_version`, `policy_content_sha256`, `broker_spec_snapshot`, full FX/cost/account input snapshots, `eval_now_utc` (RFC-3339 `Z`), and `evaluation_digest_sha256` (keeping `NULL` for rejected evaluations per accepted Batch 1 contract).
4. **`audit_events` Hash-Chain Genesis & Legacy Backfill (`B2.3`):** Define deterministic genesis anchor `prev_hash = "0" * 64` for the first chained event. Pre-chain legacy rows (if any) are marked explicitly with `chain_status = 'LEGACY_PRE_CHAIN'` up to a recorded cutoff event ID/timestamp rather than rewritten retroactively. Verification fails closed on any broken hash link, gap, or unexpected sequence mutation.

---

## 4. Backward-Compatibility & Rollout Plan (`B2.1`)

1. **Expand (`0002_schema_v2_precision_and_multicurrency`):**
   - Widen `Numeric(28, 8)` columns to `NUMERIC(100, 36)` + SQL `CHECK` constraints (`<= 64` total, `<= 36` frac).
   - Add new broker-scoping & currency columns as `NULL` first (or explicit `'LEGACY_UNMIGRATED'` sentinel rejected by `P7` fail-closed guards), backfill existing rows if any, tighten `NOT NULL`, and apply `NULLS NOT DISTINCT` / `(broker_id, symbol, spec_version)` uniqueness.
2. **Verify:**
   - Run `alembic upgrade head && alembic downgrade -1 && alembic upgrade head` against live PostgreSQL in CI.
   - Assert exact round-trip of: `Decimal("1E+63")`, `Decimal("0." + "0"*35 + "1")`, `Decimal("1" * 28 + "." + "0" * 36)`, `Decimal("0E-36")`, and `JPY`/`BHD`/`CLF` minor-unit boundaries.
   - Verify `VARCHAR(66)` rejects `67`-char strings and accepts max legal Batch 1 `66`-char mixed signed values.
3. **Contract:**
   - Remove temporary nullable transition defaults only after all producers write full Schema `v2.0.0` rows.

---

## 5. Rollback Plan

- `downgrade()` restores `(symbol, spec_version)` constraint and drops added columns; if any stored value exceeds `Numeric(28, 8)`, `downgrade()` MUST abort with an explicit error rather than silently truncating financial precision.
