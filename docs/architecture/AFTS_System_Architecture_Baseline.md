# AFTS — System Architecture Baseline (Single Source of Truth)

**Version:** 1.3 (Phase 1 Foundation In Progress)
**Status:** PARTIAL FOUNDATION — Phase 1 Python core/DB/API scaffold, CI workflow, and TS mirror exist. Zero MT5/MQL5/live trading/order execution implemented.
**Official Roadmap Authority:** `ADR-0001` & `docs/development/AFTS_Implementation_Roadmap.md` (7-phase acyclic roadmap: Phase 0 through Phase 7).

---

## 1. Document Precedence Hierarchy

When two documents mention the same requirement, the **higher-precedence canonical file** governs:

| Rank | Document | Authoritative Scope |
|---:|---|---|
| 1 | `docs/governance/AFTS_ADR_Log.md` | Accepted architecture decisions (`ADR-0001`–`ADR-0008`) |
| 2 | Domain Canonical Specifications (`AFTS_Risk_Engine_Specification.md`, `AFTS_Ledger_and_Accounting_Specification.md`, `AFTS_Order_State_Machine.md`, `AFTS_Interface_Contracts.md`, `AFTS_Security_and_Threat_Model.md`, `AFTS_Emergency_and_Recovery_Specification.md`) | Exact formulas, state machines, transaction boundaries, protocols, security threat model |
| 3 | `docs/development/AFTS_Implementation_Roadmap.md` & `docs/testing/AFTS_Test_Strategy_and_Results.md` | Official 7-phase sequence, `5A–5G` work packages, traceability matrix, Release Gates `A–H` |
| 4 | `docs/governance/AFTS_Readiness_Register.md` | `ARR-001`–`ARR-020` findings, `src/` Workbench inaccuracy audit, `OWN` decisions |
| 5 | `docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md` & `docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md` | Original master vision and engineering baseline (reconciled to the 7-phase roadmap) |
| 6 | `docs/phases/*.md` | Phase-oriented reading summaries mirrored in the Workbench `DocViewer.tsx` |

*Rule:* No alternative phase numbering is authoritative. Phase numbers (`Phase 0–7`) and Subsystem numbers (`P0–P15`, including `P1.5`) are strictly separate concepts.

---

## 2. Current Implementation Reality (Evidence-Verified)

- **Implemented (Frontend Demo/Workbench Only):** React 18 / Vite 6 / TypeScript 5.7 / Tailwind v4 Readiness Workbench (`src/`), displaying static architectural data, a policy visualizer (`EmergencyMachine.tsx`), a mathematically defective calculator (`RiskCalculator.tsx`), and a markdown viewer (`DocViewer.tsx`).
- **Not Implemented (`0%` Production Runtime):** Python Modular Monolith (`core/`, `apps/api/`), PostgreSQL schema/Alembic migrations, MT5 read-only/execution adapter, MQL5 Execution Gateway EA, `P7` Risk Authority, `P9` Canonical Ledger, `P8` Order State Machine, `Emergency Controller`, automated test suite (`pytest`/`vitest`), and CI workflow.
- **Runtime Boundary:** Windows desktop / Windows VPS is the target MT5 runtime. Google AI Studio is a development/documentation environment only — **not** a trading runtime and **not** a live dependency.

---

## 3. Non-Negotiable Execution Path & Subsystem Boundaries (`P0–P15`, incl. `P1.5`)

```text
P0 Mandate → P1 Data Quality → P1.5 Broker Intelligence → P2 Market Intel → P3 Alpha/Pred (advisory)
  → P4 Strategy Signal (no MT5 access) → P5 Portfolio Proposal → P7 Independent Risk Authority
  → Atomic DB Risk Reservation → Risk Authorization → P8 Order State Machine / Execution Auth
  → MQL5 EA Local Safety Guard → Broker (MT5, execution truth) → P9 Canonical Ledger & Reconcile
```

| Subsystem | Role & Hard Boundary | Phase |
|---|---|---|
| `P0` | Investment Mandate, Capital Registry ($2,000 base), 3 Risk Profiles, Mandate Versioning | Phase 3 |
| `P1` | Market Data Acquisition, Quality, Clock/Gap/Stale/Duplicate detection, Historical Data | Phase 5A |
| `P1.5` | **Distinct subsystem:** Broker Intelligence & Capability Discovery from real MT5 (`UNKNOWN` stays `UNKNOWN`) | Phase 2 |
| `P2` | Multi-Layer Market Intelligence & Feature Engineering (no look-ahead) | Phase 5B |
| `P3` | Alpha Generation & Predictive Intelligence (calibrated uncertainty; never scales lots autonomously) | Phase 5E |
| `P4` | Multi-Strategy Engine (signals only; zero direct MT5 access) | Phase 5C |
| `P5` | Portfolio Construction & Allocation (proposes only; cannot override `P7`) | Phase 5D |
| `P6` | FTAI — 8 advisory roles incl. Independent Challenge (zero execution or risk authority) | Phase 5F |
| `P7` | Independent Portfolio Risk Authority (final permission, Decimal sizing, atomic reservation) | Phase 3 |
| `P8` | Execution & Position Management (13-state machine, MQL5 EA Guard, SL/TP, partial close, liquidation) | Phase 4 |
| `P9` | Canonical Portfolio Ledger & Accounting (append-only, Unitized NAV, dual DD, broker reconciliation) | Phase 3 |
| `P10` | Profitability & Performance Intelligence (net after all costs, TWR/MWR, traceable to `P9`) | Phase 6 |
| `P11` | Research, Backtest, Walk-Forward, Purged/Embargo, Monte Carlo & Robustness Lab | Phase 5G / 6 Gov |
| `P12` | Model Governance (registry, lineage, calibration, drift, promotion/rollback) | Phase 6 |
| `P13` | Security, Audit & Governance (DPAPI, RBAC, IPC auth, replay protection, secret scan) | Phase 1 Base / 6 Full |
| `P14` | Monitoring, Reliability & Disaster Recovery (logging, health, watchdog, restart recovery, backups) | Phase 1 Base / 4 & 6 Full |
| `P15` | Investment Management Cockpit (Persian, full RTL, legal Peyda font, real backend data only) | Phase 6 |

---

## 4. Official Seven-Phase Sequence Summary

- **Phase 0:** Repository Audit & Architecture Baseline (`Gate A`)
- **Phase 1:** Engineering Foundation & Governance Infrastructure *(incl. observability, security, Decimal primitives, corrected calculator mirror, CI, hygiene)*
- **Phase 2:** MT5 Read-Only Integration & Broker Intelligence (`P1.5`, `IFC-07`) (`Gate B` — no orders)
- **Phase 3:** Investment Mandate, Risk Authority & Canonical Ledger (`P0`, `P7`, `P9`) (`Gate C` — required before order submission)
- **Phase 4:** Execution, Emergency Protection & Recovery (`P8`, EA Guard, `E0–E4/R`) (`Gate D`, `Gate E` — Demo only)
- **Phase 5:** Market Intelligence, Strategies, Portfolio & AI (`5A`–`5G`, `P1–P6`) (`Gate F`)
- **Phase 6:** Operational Governance, Reliability & Persian UI (`P10–P15`)
- **Phase 7:** Qualification, **≥ 90-Day Demo** & Release Governance (`Gate G` → explicit owner approval → `Gate H`)
