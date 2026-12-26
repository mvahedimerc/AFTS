# AFTS — Official Implementation Roadmap (Phases 0–7 & Subphases 5A–5G)

**Status:** CANONICAL ROADMAP (`ADR-0001`) — No alternative phase numbering is authoritative.
**Note:** Phase numbers (`Phase 0–7`) and Subsystem numbers (`P0–P15`, incl. `P1.5`) are distinct concepts.

---

## Dependency Graph

```text
Phase 0 (Audit & Reconciled Baseline) [Gate A]
  └─▶ Phase 1 (Engineering Foundation: Python, PG/Alembic, Logging, Health, Security Base, CI, Decimal Mirror)
        └─▶ Phase 2 (MT5 Read-Only + P1.5 Broker Intel + IFC-07 Threat Model & Cross-Lang Tests) [Gate B]
              └─▶ Phase 3 (P0 Mandate + P7 Risk Authority + Atomic PG Reservation + P9 Dual-DD Ledger) [Gate C]
                    └─▶ Phase 4 (P8 Order SM + EA Local Guard + Emergency E0-E4/R + Recovery) [Gate D & E]
                          └─▶ Phase 5 (5A→5B→5C→5D→5E→5F→5G: P1–P6 & Research Lab) [Gate F]
                                └─▶ Phase 6 (P10–P14 Full Governance/Ops + P15 Persian RTL/Peyda UI)
                                      └─▶ Phase 7 (E2E + Failure Injection + Broker Qual + ≥90-day Demo) [Gate G → H]
```

---

## Phases 0–4 Summary

| Phase | Scope | Mandatory Entry Gate | Exit Gate / Acceptance |
|---|---|---|---|
| **Phase 0** | Audit, reconciliation, ADRs, canonical docs, contract inventory, dependency graph, test traceability | None | **`Gate A`:** Owner reviews & approves baseline + authorizes Phase 1 start |
| **Phase 1** | Python Modular Monolith, PostgreSQL, SQLAlchemy 2, Alembic, Config, Structured Logging, Correlation IDs, Error handling, Security baseline, CI/CD, Test infra, Domain models, API `/health`/`/ready`, Decimal primitives, corrected `RiskCalculator` mirror, repo hygiene (`.gitignore`, `.env.example`, lockfiles, `ARR-014` relocation) | `Gate A` | `ruff`, `mypy`, `pytest`, `tsc`, `vitest`, secret scan green; Alembic `upgrade/downgrade` green; `dist/` clean |
| **Phase 2** | Windows runtime discovery, MT5 terminal read-only connection, account/symbols/quotes/orders/positions/history, `P1.5 Broker Capability Profile`, `IFC-07` protocol + cross-language contract tests | Phase 1 complete + **Windows & owner-confirmed Demo account available** *(intended target: `Forexer`; historical `IFC Markets Demo` superseded — do not auto-connect; server/account/specs `NOT_CONFIGURED`)* | **`Gate B`:** `CON-001..006`, `RSK-004`, `IFC-07` Python+MQL5 vectors green; zero orders possible |
| **Phase 3** | `P0` Mandate/Capital Registry/3 Profiles/Versioning, `P7` Risk Authority, Decimal sizing, zero-double-count cost model, margin/exposure, PostgreSQL `Atomic Risk Reservation`, `P9` Canonical Ledger, `Unitized NAV`, Dual DD, Reconciliation | `Gate B` | **`Gate C`:** Independent qualification of `RSK-001..003, 009..012`, `CFG-001..002`, `LOT-001..004`, multi-conn PG stress test |
| **Phase 4** | `P8` Order Router, MQL5 Execution Gateway, EA Local Safety Guard, Execution Auth, 13-state machine, idempotency, partial fills, cancel/replace, SL/TP verification, Emergency `E0–E4/R`, position classes, controlled liquidation, restart recovery (Demo only) | `Gate C` | **`Gate D` & `Gate E`:** `RSK-007/008`, `EMG-001..018`, Demo crash/restart reconciliation verified |

---

## Phase 5 Work Packages (`5A`–`5G` — Independently Testable)

*Hard rule: No strategy or AI model in `5C–5F` may bypass `P7` or call MT5 directly.*

| Package | Objective & Scope | Deps | Inputs → Outputs | DB / API / Security | Failure Scenarios & Tests | Acceptance / Exit |
|---|---|---|---|---|---|---|
| **5A — Market Data Quality & Historical (`P1`)** | Tick/bar ingestion, clock/gap/stale/duplicate checks, spread/MAD cold-start (`N_min`), historical store | Phase 2–4 | MT5 raw → `IFC-01` clean series + quality scores | Timeseries/bar tables; RO data API; signed checksum lineage | Stale feed, clock jump, gaps, `MAD=0`, cold-start | Quality gates block entries on bad data; zero fabricated bars |
| **5B — Market Intel & Features (`P2`)** | Trend, momentum, volatility, structure, liquidity proxy, MTF, correlation, regime | `5A` | `IFC-01` → `IFC-02 FeatureSnapshot` w/ version | Feature version registry; deterministic replay | Missing bars, look-ahead leakage | Reproducible snapshots; zero future-bar leakage tests pass |
| **5C — Strategy Framework (`P4`)** | Strategy identity/version, parameter governance, entry/exit/SL/TP, cost model, regime eligibility, lifecycle/retirement/rollback | `5A, 5B, P0, P7` | `IFC-02` → `IFC-04 StrategySignal` | Strategy registry; RBAC promote/retire; audit log | Signal storm, duplicate signal, unauthorized MT5 call | `LOT-002`; static check proves zero direct MT5 import |
| **5D — Portfolio Construction (`P5`)** | Allocation budgets, correlation/covariance, currency concentration, stress scenarios, competition control | `5C, P9` | `IFC-04` + positions → `IFC-05` Proposal | Allocation snapshots; API for `P7` review | Over-concentration, correlated loss spike | `P7` still rejects over-budget proposals independently |
| **5E — Predictive Intel & Model Integration (`P3`, `P12` hooks)** | Probability, expected value, calibration, uncertainty, lineage, drift hook (optional — deterministic methods preferred when more reliable) | `5B, 5G` | `IFC-02` → `IFC-03 Prediction` | Model registry (`IFC-11`); read-only inference | Uncalibrated raw confidence, drift | Raw confidence never scales lots; unvalidated models blocked |
| **5F — FTAI Advisory (`P6`)** | 8 advisory roles incl. **Independent Challenge**; evidence/assumptions/risks/alternatives/limitations | `5C–5E, P9` *(minimal read-only snapshot interface only; NO `P10` dependency)* | System/ledger snapshots → Advisory reports | Report storage; zero write permission to `P0/P7/P8` | Hallucinated recommendation | Permission tests prove AI cannot alter mandate/risk/orders/Live |
| **5G — Research, Backtest & Robustness (`P11`)** | Isolated historical backtest, OOS, walk-forward, purged/embargo, Monte Carlo, parameter sensitivity, cost stress, survivorship check | `5A–5D` | Historical `IFC-01` → Evidence packs | Separate research schema/env (no Live creds) | Look-ahead, leakage, overfitting, unrealistic fills | Statistical & economic evidence pack required for **`Gate F`** |

*Acyclic Dependency Verification (`A1`):* All Phase `0–7` transitions and `5A–5G` internal edges (`5A→5B`, `5B→5C`, `5C→5D`, `5A–5D→5G`, `5B+5G→5E`, `5C–5E+P9→5F`, `Phase 5 → Phase 6 [P10–P15] → Phase 7`) form a strictly directed acyclic graph (DAG). Full `P10` Profitability/Performance Intelligence remains in Phase 6.

---

## Phase 6 — Operational Governance, Reliability & Persian UI (`P10–P15`)
- **Objective:** Complete `P10` Profitability/Performance (`TWR`/`DD_perf`/`MWR`), `P11` Research Governance, `P12` Model Governance (promotion/demotion/rollback/drift), `P13` Security & Audit (RBAC/DPAPI/scans), `P14` full Watchdog/Alerting/Encrypted Backup & Restore/14 Runbooks, and `P15` **Persian (`lang="fa"`), full RTL, right-side nav, light/dark themes, legal Peyda font, real-backend-connected Cockpit** with live MT5 controls (only active where real backend exists).
- **Precondition:** Backend APIs and operational data contracts stabilized.
- **Security:** RBAC + confirmation + audit trail for `Pause`, `Resume`, `Emergency Stop`, MT5 controls; explicit data-source tags (`LIVE/DEMO/SIMULATED/HISTORICAL/UNAVAILABLE`).
- **Acceptance:** Every displayed number matches real backend/ledger; zero fake Live indicators; RTL & numeric LTR rendering verified across desktop viewports.

---

## Phase 7 — Qualification, ≥ 90-Day Demo & Release Governance
- **Objective:** Full E2E integration, security penetration/audit checks, failure injection (Python/EA/MT5/DB/Internet crash), recovery drills, strategy qualification, full **Broker Qualification** (Spec Sec. 15 incl. legal entity, license, KYC, EA/API terms, actual withdrawal test), and **minimum 90 days automated Demo operation**.
- **Exit:** **`Gate G`** (extend Demo if evidence is insufficient — time alone never passes a Gate) → **`Gate H`** (**explicit written owner approval** to enable Live). Live stays strictly disabled otherwise.

---

## Batch 2 Increment Mapping (Non-Competing Sub-Increments Inside Official Phases 1 / 3 / 6)

*Batch 2 does NOT replace or reorder Phases `0–7` (`ADR-0001`, `ADR-0012`).*  
**Authorization Invariant:** `OPERATIONAL_READINESS != TRADING_AUTHORIZATION`. Capital base remains **USD 2,000** (no external funding assumptions). **Phase 2 / MT5 / Demo / Live remain `NOT AUTHORIZED` (`TRADING_AUTHORIZED = false`).**

| Increment | Maps Into Official Phase | Scope Summary | Current Status |
|---|---|---|---|
| **`B2.0`** | Phase 1 | Baseline hygiene closure, AST import-boundary & cycle guard (`D.5`), trailing-zero FX parity & digest regression tests | **COMPLETE per reported GitHub Actions Run #11 (`51853306564`, commit `627c6878b53b1ecc49571f1d4e176d674832a4b7`); remote re-verification `NOT VERIFIED` in container** |
| **`B2.1`** | Phase 3 | Forward-only Alembic migration `0002`, open precision contract pending PG16 verification (candidate: unbounded `NUMERIC` + `scale`/`total_digits`/`NaN`/`Inf` `CHECK`, `VARCHAR(66)` pre-cast text if added; `VARCHAR(72)` retired & `NUMERIC(100,36)` pre-`CHECK` rounding risk documented), `NULL` uniqueness, `ON DELETE RESTRICT` (`ADR-0011`) | `DEFERRED` (Not Authorized) |
| **`B2.2`** | Phase 1 / 6 (`P13`) | Localhost auth/CSRF/hashing/DPAPI secret boundary (`D.7`) | `DEFERRED` (Not Authorized) |
| **`B2.3`** | Phase 3 (`P9` / `P13`) | Append-only `audit_events` hash-chain w/ genesis & legacy cutoff rules (`ADR-0010`) | `DEFERRED` (Not Authorized) |
| **`B2.4`** | Phase 3 / 6 | Transaction-atomic `D.6` config update API & read-only governance endpoints | `DEFERRED` (Not Authorized) |
| **`B2.5`** | Phase 1 / 6 (`P14`) | Single-Worker lifecycle, Operational State Machine, backup/restore drills (`ADR-0010`) | `DEFERRED` (Not Authorized) |
| **`B2.6`** | Phase 6 (`P15`) | Final Persian RTL UI build (`Vazirmatn` interim until Peyda license verified; Research disabled; Market data disconnected) | `DEFERRED` (Not Authorized) |
| **`B2.7`** | Phase 1 / 6 | Batch 2 qualification, security review & operational readiness sign-off (still `TRADING_AUTHORIZED = false`) | `DEFERRED` (Not Authorized) |

**Phase 2 Read-Only Implementation Status (`2026-12-26`):** `P2-A..P2-I` read-only software foundation (`core/broker/`, `apps/application/`, `infrastructure/mt5/`, `infrastructure/security/dpapi.py`, `apps/api/mt5_routes.py`, `apps/api/qualification_routes.py`, `mql5/`, `deploy/windows/`, shared `IFC-07` vectors, tests, and the Persian RTL Phase 2 Operational Dashboard in `src/` — distinct from the final Phase 6 UI) is **`IMPLEMENTED`**. Baseline **GitHub CI Run #16 (`51865979531`, commit `e063bbdae31701cf75e5d970fdea356638f15348`)** passed prior to this cycle's dashboard/qualification-API additions, which await the next CI run. See the single consolidated matrix: `docs/phases/Phase-02_Gate_B_Qualification_Matrix.md`. Real Windows runtime, `Forexer` MT5 profile (`NOT_CONFIGURED`; historical `IFC Markets Demo` superseded), MetaEditor MQL5 compilation, and MQL5 runtime parity remain **`BLOCKED` / `NOT_VERIFIED` (`Gate B = BLOCKED`)**. `TRADING_AUTHORIZED = false`, `EXECUTION_ENABLED = false`.
