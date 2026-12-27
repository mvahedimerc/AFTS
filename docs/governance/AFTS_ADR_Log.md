# AFTS — Architecture Decision Records (`ADR-0001` through `ADR-0013`)

**Status Taxonomy:** `PROPOSED` | `ACCEPTED` | `SUPERSEDED`

---

## ADR-0001 — Official Seven-Phase Roadmap (`Phase 0–7`) & Subphases `5A–5G`
- **Status:** `ACCEPTED` (Owner-directed baseline reconciliation)
- **Context:** Conflicting phase numbering existed across Spec v1.1 (0–9), Prompt v1.1 (0–9), Directive v1.2 (0–7), and Pasted Prompt (0–9).
- **Decision:** Lock the single 7-phase roadmap defined in `AFTS_Implementation_Roadmap.md` (with `5A–5G` subphases, `P1.5` preserved, early observability/logging/health/recovery in Phase 1, and Persian UI in Phase 6).
- **Alternatives:** Keeping Spec v1.1 numbering (rejected: placed Dashboard before Recovery); parallel UI/backend build (rejected: misleading mock states).
- **Consequences:** All active docs, gates, and future Workbench updates share one unambiguous sequence.
- **Security Impact:** Pulls security/logging/audit baseline forward to Phase 1.
- **Financial/Risk Impact:** Enforces completion & independent qualification of `P0/P7/P9` (Phase 3) before enabling order execution (Phase 4).
- **Related Requirements:** `Gate A–H`, `ARR-013`, `CNF-001`.
- **Owner Approval Status:** Approved as working roadmap; implementation start still awaits explicit authorization.

## ADR-0002 — Decimal Precision, Zero-Origin-Free Volume Ladder & Zero Double-Counting Cost Model
- **Status:** `ACCEPTED`
- **Context:** Current `RiskCalculator.tsx` uses binary float, `+1e-9`, `Math.round(1/step)`, no `volume_min` offset, dynamic scaling in Normal Mode, and unspecified spread basis.
- **Decision:** Python `Decimal` (`>= 28` digits), `ROUND_FLOOR` for volumes on `volume_min + n × volume_step`, `ROUND_CEILING` for costs/risk, single authoritative formula (`AFTS_Risk_Engine_Specification.md`), explicit price basis (`EXECUTABLE_PRICE_BASIS` preferred) so spread is counted exactly once, separate `fixed_order_costs`, reject on `UNKNOWN` essential broker specs.
- **Alternatives:** Patching binary float rounding (rejected: unacceptable financial error); universal pip-value formula (rejected: wrong on CFDs/metals/crosses).
- **Consequences:** Guarantees valid broker lots and prevents silent cost under/over-estimation; increases rejections when broker data is incomplete.
- **Security Impact:** Prevents client-side tampering by enforcing decisions in backend `P7` + EA Local Guard.
- **Financial/Risk Impact:** Directly prevents `LOT-001`, `LOT-003`, and spread double-count sizing errors.
- **Related Requirements:** `ARR-011`, `LOT-001..004`, `RSK-001`, `RSK-004`.
- **Owner Approval Status:** Engineering standard (no owner approval required).

## ADR-0003 — PostgreSQL ACID `SELECT ... FOR UPDATE` & Full Reservation Lifecycle
- **Status:** `ACCEPTED`
- **Context:** `asyncio.Lock` fails across multi-process workers and crashes; incomplete transition rules risk undercounting or double-counting risk during fills/timeouts/restarts.
- **Decision:** Serialize account-level risk reservations inside PostgreSQL transactions locking `account_risk_state`, implement the full 13-state / 18-scenario lifecycle (`AFTS_Ledger_and_Accounting_Specification.md`), hold reservations through `UNKNOWN`/`CANCEL_PENDING`, transfer `reserved → open_position_risk` atomically on unique `broker_deal_id`.
- **Alternatives:** `asyncio.Lock` (rejected: unsafe multi-process); Redis lock (rejected: extra infra & split-brain risk).
- **Consequences:** Strong ACID guarantees and restart recoverability with minimal infrastructure.
- **Security Impact:** Prevents race-condition exploitation of risk budgets.
- **Financial/Risk Impact:** Protects the `1.00%` (Normal) portfolio cap under concurrent requests and partial fills.
- **Related Requirements:** `ARR-005`, `RSK-002`, `RSK-007`, `RSK-008`.
- **Owner Approval Status:** Engineering standard (no owner approval required).

## ADR-0004 — `IFC-07` Local Protocol Security & Honest Confidentiality Model
- **Status:** `ACCEPTED`
- **Context:** HMAC-SHA256 and `127.0.0.1` binding alone do not ensure peer authentication, replay protection across restarts, terminal isolation, or confidentiality against local malware.
- **Decision:** Adopt the complete 20-point specification in `AFTS_Security_and_Threat_Model.md`: `4-byte uint32 BE` framing (`<= 1 MiB`), string-encoded Decimals, DPAPI key protection, mutual challenge-response, durable `session_epoch + sequence`, account/terminal binding, lockout on auth failure, explicit same-host confidentiality caveat (upgrade path: Named Pipe ACL / local mTLS), and mandatory Python+MQL5 cross-language contract tests.
- **Alternatives:** Localhost HTTP without framing/mutual auth (rejected: weaker MQL5 fit & SSRF surface); plaintext hardcoded EA key (rejected: credential leakage).
- **Consequences:** Eliminates replay/cross-account injection; requires cross-language test vectors in Phase 2.
- **Security Impact:** High — core local IPC defense boundary.
- **Financial/Risk Impact:** Prevents unauthorized or replayed execution instructions.
- **Related Requirements:** `ARR-004`, `CON-001..006`, `RSK-011`.
- **Owner Approval Status:** Engineering standard (revisit confidentiality upgrade if threat model changes).

## ADR-0005 — Dual Drawdown Metrics (`Performance DD` vs `Account Equity DD`) & Append-Only Ledger
- **Status:** `ACCEPTED`
- **Context:** One raw equity DD metric conflates investor cashflows with trading losses; conversely, pure TWR NAV can mask real dollar stress after withdrawals.
- **Decision:** Maintain immutable append-only `P9` `ledger_events` and compute both `DD_perf` (`Unitized NAV`, cashflow-neutral `TWR`) and `DD_equity` (actual broker equity vs explicit operational reference `E_ref`), plus separate `MWR/XIRR` (`AFTS_Ledger_and_Accounting_Specification.md`).
- **Alternatives:** Raw peak-equity DD only (rejected: false E2/E3 on withdrawals); NAV only (rejected: potential operational blind spot).
- **Consequences:** Clean separation of investment performance vs capital protection; supports late events, corrections, and reversals without overwriting history.
- **Security Impact:** Immutable audit trail prevents silent history tampering.
- **Financial/Risk Impact:** Prevents spurious emergency triggers or hidden real dollar drawdowns.
- **Related Requirements:** `ARR-006`, `RSK-009`, `RSK-012`.
- **Owner Approval Status:** Engineering standard (`E_ref` cashflow rule recorded for Demo baseline validation).

## ADR-0006 — Strict Frontend/Backend Authority Separation
- **Status:** `ACCEPTED`
- **Context:** Existing React Workbench contains client-side risk math (`RiskCalculator.tsx`), creating risk of divergence or misplaced trust.
- **Decision:** Python backend (`P7/P9`) and MQL5 EA Local Guard are the sole authoritative engines. Frontend (`src/` and future `P15`) consumes real backend APIs and labels every value's source (`LIVE/DEMO/SIMULATED/HISTORICAL/UNAVAILABLE`).
- **Alternatives:** Client-authoritative risk calculations (rejected: unsafe, bypassable).
- **Consequences:** Workbench stays clearly marked `فقط نمایشی` until Phase 6 API integration.
- **Security Impact:** Eliminates client-side authorization bypass.
- **Financial/Risk Impact:** Ensures single deterministic risk truth.
- **Related Requirements:** `ARR-001`, `ARR-007`.
- **Owner Approval Status:** Approved principle.

## ADR-0007 — Normal Mode Fixed Demo Volume Mandate
- **Status:** `ACCEPTED` (Owner-mandated Demo default)
- **Context:** Dynamic equity-scaled sizing during early Demo validation obscures execution/cost behavior and conflicts with `LOT-003`.
- **Decision:** Initial Demo uses `Normal` profile (`$2,000` base, `0.20%` target / `0.35%` max / `1.00%` open cap / `3%/4.5%/6%/7%` DD) with an explicit `fixed_demo_lot` per `Symbol + Strategy + Timeframe`. Equity growth never auto-increases it; reject if invalid or over risk cap. Never silently substitute volume or switch profiles.
- **Alternatives:** Auto-scaling volume in Normal Mode (rejected by owner & `LOT-003`).
- **Consequences:** Predictable Demo evidence; higher rejection rate if broker min lot exceeds budget on `$2,000`.
- **Security Impact:** Prevents silent risk expansion.
- **Financial/Risk Impact:** Caps Demo risk per trade; requires Live re-validation before `Gate H`.
- **Related Requirements:** `CFG-001`, `CFG-002`, `LOT-001`, `LOT-003`.
- **Owner Approval Status:** Approved by owner for Demo baseline.

## ADR-0008 — Explicit AI/FTAI Advisory Boundary & No Mandatory AI Dependency
- **Status:** `ACCEPTED`
- **Context:** AI/LLM predictions and FTAI advisory outputs carry uncalibrated confidence and drift risks.
- **Decision:** Preserve all 8 FTAI advisory roles (`P6`) strictly advisory. No AI/LLM model may change Mandate, raise risk limits, bypass `P7`, place orders directly, weaken emergency controls, or activate Live. Deterministic strategies remain valid where more reliable/economical.
- **Alternatives:** Direct AI-to-MT5 execution (rejected: violates core non-negotiable architecture).
- **Consequences:** Bounded downside from model error; deterministic safety remains intact if AI services go offline.
- **Security Impact:** Neutralizes prompt-injection/model-tamper paths to trading execution.
- **Financial/Risk Impact:** Prevents uncalibrated confidence from inflating leverage/lot sizes.
- **Related Requirements:** `P3`, `P6`, `P12`, `Gate F`.
- **Owner Approval Status:** Approved core architecture principle.

## ADR-0009 — Modular Monolith Import Boundaries, Dependency Inversion (`D.5`) & Public Exports
- **Status:** `ACCEPTED` (Implemented & AST-enforced in `B2.0`)
- **Date:** `2026-12-25`
- **Related Roadmap Phase & Increment:** `Phase 1` / `B2.0` (Baseline & Architecture Boundaries)
- **Context:** Without automated boundary checks, future `B2.1–B2.5` work could accidentally introduce upward imports from `core.domain`/`core.financial`/`core.risk` into `database`/`apps.api`, circular imports, `MetaTrader5` references, or production imports of `core.risk._testing`.
- **Decision:** Enforce strict unidirectional modular-monolith dependency inversion (`D.5`) via stdlib AST checks (`tests/unit/test_arch_boundaries.py`): `core.domain` has zero internal/infra deps; `core.financial` imports only `core.domain`; `core.risk` imports only `core.domain`/`core.financial`/`core.config`/`core.logging` (no `database`, `apps`, `fastapi`, `sqlalchemy`); `core.security`/`core.config`/`core.logging` remain infra-agnostic; `database` never imports `apps`; global ban on `MetaTrader5` imports and production imports of `core.risk._testing`; explicit `__all__` public exports with zero internal test helper leakage; acyclic package dependency graph.
- **Alternatives Considered:** Microservices / separate worker packages (rejected: premature operational overhead for Single-Worker `$2,000` baseline); manual code review only (rejected: drift-prone across increments).
- **Consequences:** Immediate automated failure on architectural regression or cycle without adding external linter dependencies; preserves full `B2.1+` extensibility.
- **Security and Financial Implications:** Prevents test-only policy bypass helpers (`evaluate_trade_risk_v2_with_policy`, `build_test_governance_policy`) and unauthorized broker SDK calls from entering authoritative risk evaluation code.

## ADR-0010 — Single-Worker Lifecycle, Operational State Machine, `D.6` Config Transaction & `D.7` Trust Boundaries
- **Status:** `PROPOSED` (Design reconciled for `B2.1–B2.5`; NOT implemented in `B2.0`)
- **Date:** `2026-12-25`
- **Related Roadmap Phase & Increment:** `Phase 1` / `Phase 3` (`B2.1–B2.5`)
- **Context:** Batch 2 diagrams (`D.6`, `D.7`, Operational State Machine) need consistent concurrency, failure, and threat semantics before `B2.1–B2.5` implementation begins. Single-Worker `RLock` does not coordinate across multiple OS processes, and in-memory `PolicyGuard` can diverge from DB commits if reloaded out-of-band.
- **Decision:** (1) Keep execution strictly **Single-Worker** (`workers=1`) until a future distributed lock design is approved. (2) Operational State Machine separates `STARTING → DEGRADED_NO_DB / READY_READONLY / POLICY_COMPROMISED / SHUTTING_DOWN`; `OPERATIONAL_READINESS != TRADING_AUTHORIZATION` and no operational state enables trading (`TRADING_AUTHORIZED = false`). (3) `D.6` configuration updates commit atomically inside one DB transaction (`mandate_versions` / `policy_versions` + `audit_events` + idempotency key), and in-memory `PolicyGuard` refreshes *only after* commit under lock (TOCTOU-safe; on refresh error, latch `POLICY_COMPROMISED` and fail closed). (4) `D.7` localhost trust boundary treats `127.0.0.1` loopback HTTP as non-confidential against same-host malware; mutating routes require auth + CSRF + origin/host checks once introduced in `B2.2`. (5) `audit_events` hash-chain uses explicit deterministic genesis (`prev_hash = "0" * 64`), append-only writes, and fail-closed verification on any broken link; pre-chain legacy rows require a documented one-time cutoff anchor rather than retroactive forgery.
- **Alternatives Considered:** Multi-worker FastAPI deployment with Python `RLock` (rejected: broken mutual exclusion across processes); optimistic in-memory policy update before DB commit (rejected: split-brain/TOCTOU risk); skipping audit chain genesis rules (rejected: ambiguous legacy verification).
- **Consequences:** Clear implementation contract for `B2.1–B2.5` with minimal moving parts; intentional refusal to scale horizontally until shared coordination exists.
- **Security and Financial Implications:** Prevents partial/un-audited mandate changes, TOCTOU policy drift, silent audit tampering, and false assumption that localhost equals trusted security boundary.

## ADR-0011 — `B2.1` Exact Decimal Precision Contract (Open Design — `NUMERIC(100,36)` Pre-`CHECK` Rounding Risk & Unbounded `NUMERIC` Candidate)
- **Status:** `PROPOSED` (**OPEN — NOT FINALIZED FOR `B2.1`**; NO migration executed in `B2.0`; requires PostgreSQL 16 verification before lock)
- **Date:** `2026-12-25`
- **Related Roadmap Phase & Increment:** `Phase 3` (`B2.1` — Database Schema `0002` & Precision Contract)
- **Context:** Batch 1 enforces `MAX_DECIMAL_TOTAL_DIGITS = 64` and `MAX_DECIMAL_FRACTIONAL_DIGITS = 36` matching `^[+-]?\d+(\.\d+)?$`. Previous draft docs paired `NUMERIC(100, 36)` with `*_exact_text VARCHAR(72)`, which has **two defects**:
  1. **Length mismatch (`VARCHAR(72)` retired):** Pure integer max (`64` digits + sign) is `65` chars; mixed max (`28` int + `.` + `36` frac + sign) is `66` chars; `0E-36` + sign is `39` chars; unconstrained `NUMERIC(100, 36)` (`64` int + `.` + `36` frac + sign) is `102` chars.
  2. **Pre-`CHECK` silent rounding risk in `NUMERIC(100, 36)`:** In PostgreSQL, casting an input with `> 36` fractional digits (e.g., `0.` + `37` digits) into a typmod-constrained `NUMERIC(100, 36)` column **silently rounds the input BEFORE any `CHECK` constraint executes**. A `CHECK` constraint attached to `NUMERIC(100, 36)` therefore **cannot detect or reject** excess fractional precision!
- **Decision (Candidate Design — Pending PostgreSQL 16 Verification in `B2.1`):**
  1. **Retire `VARCHAR(72)`** everywhere and **do NOT lock `NUMERIC(100, 36)` as final** for `B2.1`.
  2. **Testable Primary Candidate:** Use PostgreSQL **unbounded `NUMERIC`** (no typmod scale cast, so zero silent rounding occurs before validation) combined with:
     - `CHECK (scale(val) <= 36)` (PostgreSQL 13+ `scale()` inspects exact stored fractional digits),
     - Exact total-digit `CHECK` (integer + fractional digits `<= 64`, rejecting `65`-digit integers and overflowing mixed values),
     - Plus non-negativity/positivity `CHECK`s per column semantics.
  3. **Optional Exact Text Companion:** If `*_exact_text` columns are added in `B2.1`, validate raw strings against Batch 1 regex **prior to casting** and size them strictly at **`VARCHAR(66)`** for Batch 1-bounded canonical values (`VARCHAR(102)` only if unconstrained `(64, 36)` storage were ever authorized).
  4. **Integrity rules retained for `B2.1`:** `NULLS NOT DISTINCT` (or partial unique index) on nullable `broker_id` uniqueness keys, and `ON DELETE RESTRICT` on historical financial/risk/audit rows.
- **Alternatives Considered:** `NUMERIC(64, 36)` (rejected: rejects legal `1E+63` and rounds >36 frac digits); `NUMERIC(100, 36)` + `CHECK` alone (rejected as final: silently rounds >36 frac digits *before* `CHECK`); retaining `VARCHAR(72)` (rejected: inconsistent size); `ON DELETE CASCADE` (rejected: destroys audit history).
- **Consequences:** Eliminates false confidence in `NUMERIC(100, 36)` + `CHECK` and gives `B2.1` a concrete, falsifiable PostgreSQL 16 test matrix (`37` fractional digits rejected, `65` total digits rejected, `1E+63` / `0E-36` / signed `28+36` accepted) without altering Batch 1 or executing any migration in `B2.0`.
- **Security and Financial Implications:** Prevents silent rounding/truncation of financial values on DB write, eliminates `NULL` uniqueness bypass, and protects historical audit integrity.

## ADR-0012 — Batch 2 Sequencing Inside Official 7-Phase Roadmap, Deferred RTL UI & `Vazirmatn` Interim Font
- **Status:** `ACCEPTED` (Governance) / `DEFERRED` (Final UI Build)
- **Date:** `2026-12-25`
- **Related Roadmap Phase & Increment:** `Phase 1` / `Phase 3` / `Phase 6` (`B2.0–B2.7`)
- **Context:** Batch 2 engineering increments (`B2.0–B2.7`) must not create a competing roadmap parallel to `ADR-0001`'s official 7-phase sequence, nor imply trading readiness or ship unlicensed Peyda font assets.
- **Decision:** Map Batch 2 strictly inside the existing official 7-phase roadmap (`AFTS_Implementation_Roadmap.md`) without renaming or reordering Phases `0–7`. Keep `OPERATIONAL_READINESS != TRADING_AUTHORIZATION`, capital base at **USD 2,000** (no external funding assumptions), `TRADING_AUTHORIZED = false`, and Phase 2 / MT5 / Research / Live strictly `NOT AUTHORIZED` / disabled. Defer final Persian RTL UI build to `B2.6` / Phase 6; use `Vazirmatn` (SIL OFL 1.1) strictly as the legal interim fallback font until Peyda commercial license & `.woff2` assets are owner-verified (`OWN-004`).
- **Alternatives Considered:** Creating a parallel Batch-2-only roadmap (rejected: violates `ADR-0001`); shipping unverified Peyda font files from mirrors (rejected: licensing/legal violation); enabling Research/UI stubs implying live connectivity (rejected: violates truthfulness rules).
- **Consequences:** One canonical roadmap, honest UI capability labeling, zero legal font risk, and clear non-trading authorization boundary.
- **Security and Financial Implications:** Prevents premature Demo/Live activation and eliminates misleading UI comfort or third-party font licensing exposure.

## ADR-0013 — Phase 2 Strict Read-Only MT5 Adapter Boundary, Lazy Loading & Broker-Neutral Contracts
- **Status:** `ACCEPTED` (CI Run #23 `PASS` on `0d82d68c`; real read-only `IFC Markets` / `IFCMarkets-Demo` connection owner-verified; open-market quote freshness, DPAPI, MetaEditor compile, and MQL5 parity `WARN`/`NOT_VERIFIED` — see `docs/phases/Phase-02_Gate_B_Qualification_Matrix.md`)
- **Date:** `2026-12-26` (updated `2026-12-27`)
- **Related Roadmap Phase & Increment:** `Phase 2` (`P2-B..P2-H`, `Gate B`)
- **Context:** Phase 2 introduces MT5 runtime discovery, a read-only MT5 adapter, `P1.5 BrokerCapabilityProfile`, `IFC-07` protocol verification, DPAPI key protection, MQL5 telemetry peer, and read-only FastAPI routes — while preserving `ADR-0009` (`core/` and `apps/` never import `MetaTrader5`, `database`, or `infrastructure`) and keeping zero order-execution capability. The earlier draft note referencing `Forexer` has been superseded by the owner-verified Windows 10 operational environment using **`IFC Markets` (`broker_id=ifc_markets`, `IFCMarkets-Demo`, `DEMO`)**.
- **Decision:** (1) Place pure read-only DTOs, `MT5ReadOnlyPort`, `BrokerCapabilityProfile`, and `IFC-07` protocol logic in `core/broker/` (stdlib + `core.financial.decimal_math` only). (2) Orchestrate exclusively through `apps/application/read_only_mt5_service.py` (no DB/infra/FastAPI deps) and expose strict `GET`-only routes in `apps/api/mt5_routes.py`. (3) Keep the Windows-only `MetaTrader5` SDK confined to `infrastructure/mt5/` loaded lazily via `importlib.import_module("MetaTrader5")` behind an explicit 15-call read-only allowlist (zero generic `getattr` dispatcher, zero execution methods). (4) Tag every injected test double `DataSourceStatus.SIMULATED`. (5) Keep `BrokerCapabilityProfile` strictly broker-neutral; document **`IFC Markets` (`broker_id=ifc_markets`, `IFCMarkets-Demo`)** as the active operational Demo broker without hardcoding logins, currencies, leverage, or credentials in the repo. (6) Fail closed on non-Windows DPAPI (`DPAPI_UNAVAILABLE`, zero plaintext fallback).
- **Alternatives Considered:** Top-level `import MetaTrader5` (rejected: breaks Linux CI and violates `ADR-0009` + Batch 1 hygiene guards); hardcoding account credentials or fabricated specs (rejected: security/truthfulness violation); allowing mutation HTTP routes guarded by flags (rejected: weaker than structural absence).
- **Consequences:** All Phase 2 Python contracts, security guards, and Python/fixture `IFC-07` vectors run cleanly in Linux CI without `MetaTrader5`, while `Gate B` stays honestly `BLOCKED` until real Windows/MT5/MetaEditor verification completes.
- **Security and Financial Implications:** Guarantees structural read-only isolation (`TRADING_AUTHORIZED = false`, `EXECUTION_ENABLED = false`, `DEMO_ORDER_PERMISSION = false`, `LIVE_ORDER_PERMISSION = false`).
