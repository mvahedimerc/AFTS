# AFTS — Autonomous Investment, Profitability & Trading Intelligence Platform

**Current Status:** **Phase 0 Documentation Baseline (Reconciled)** — *Implementation of Phase 1 is NOT yet authorized.*

## Reality Check (No Fabricated Claims)
- **What exists today:** A React 18 / Vite 6 / TypeScript / Tailwind CSS v4 **Architecture Readiness Workbench** (`src/`, display-only) plus the reconciled architecture, governance, risk, ledger, protocol, state-machine, emergency, roadmap, and test-strategy specifications under `docs/`.
- **What does NOT exist yet:** Python Modular Monolith backend (`core/`, `apps/api/`), PostgreSQL schema/Alembic migrations, MT5 adapter, MQL5 Execution Gateway EA, `P7` Risk Authority, `P9` Ledger, `P8` Order State Machine, automated `pytest`/`vitest` suites, or CI pipeline.
- **Test Status:** `42 / 42` acceptance test IDs are **`NOT IMPLEMENTED`**. Zero `PASS` results exist.
- **Runtime Boundary:** The live/demo trading runtime requires **Windows + MetaTrader 5**. Google AI Studio is strictly a development/documentation environment, never a trading runtime.

## Official Document Hierarchy (Single Source of Truth)
1. **ADR Log:** `docs/governance/AFTS_ADR_Log.md` (`ADR-0001`–`ADR-0008`)
2. **System Baseline:** `docs/architecture/AFTS_System_Architecture_Baseline.md`
3. **Canonical Domain Specs:**
   - Risk Engine (`P7`): `docs/architecture/AFTS_Risk_Engine_Specification.md`
   - Ledger, Dual DD & Atomic Reservation (`P7`/`P9`): `docs/architecture/AFTS_Ledger_and_Accounting_Specification.md`
   - Interface Contracts (`IFC-01`–`IFC-16`): `docs/architecture/AFTS_Interface_Contracts.md`
   - Security & `IFC-07` Threat Model: `docs/architecture/AFTS_Security_and_Threat_Model.md`
   - Order State Machine (`P8`): `docs/architecture/AFTS_Order_State_Machine.md`
   - Emergency & Recovery: `docs/architecture/AFTS_Emergency_and_Recovery_Specification.md`
4. **Official 7-Phase Roadmap (`5A–5G`):** `docs/development/AFTS_Implementation_Roadmap.md`
5. **QA, Traceability & Release Gates:** `docs/testing/AFTS_Test_Strategy_and_Results.md`
6. **Readiness Register & Owner Decisions:** `docs/governance/AFTS_Readiness_Register.md`
7. **Reconciled v1.1 Master Docs:** `docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md`, `docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md`
8. **Phase Summaries (in-app `Phase Reports & Docs` tab):** `docs/phases/*.md`

## Running the Existing Read-Only Workbench
```bash
npm install
npm run dev       # http://localhost:3000 (development preview only)
npm run build     # Type/bundle check
npm run lint      # tsc --noEmit
```

## Applying Documentation Updates to GitHub (`mvahedimerc/AFTS`)
This AI Studio container does **not** include `.git` metadata. To commit these reconciled docs safely:
1. Verify repository visibility is **Private** on GitHub.
2. Create a dedicated branch from `main` (e.g., `git checkout -b docs/phase0-reconciliation`).
3. Copy the updated `README.md` and `docs/` tree into that branch.
4. Review `git status` and `git diff`, commit, push, and open a PR for owner review before merging to `main`.
