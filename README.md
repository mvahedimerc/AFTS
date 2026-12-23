# AFTS — Autonomous Investment, Profitability & Trading Intelligence Platform

**Current Status:** **Phase 1 Engineering Foundation — Implementation In Progress** *(Phase 2 MT5 integration is NOT authorized).*

## Reality Check (No Fabricated Claims)
- **What exists today:**
  - Reconciled canonical documentation suite (`docs/`), official Phase 0–7 acyclic roadmap (`ADR-0001`), and archived prompt inputs (`docs/archive/`, removed from `public/` and verified absent from `dist/`).
  - Phase 1 Python Modular Monolith foundation: `core/domain/`, `core/financial/` (`Decimal >= 28` digits), `core/risk/` (3 profiles, zero-double-count cost model, slippage policy, fail-closed broker spec checks), `core/logging/` (JSON + correlation IDs + secret redaction), `core/security/` (audit events + `RiskAuthorization`/`ExecutionAuthorization` binding validator), `core/config/` (Pydantic v2 fail-closed settings), `database/` (SQLAlchemy 2 + Alembic reversible `0001_phase1_foundation` migration), `apps/api/` (FastAPI `/health`, `/ready`, `/v1/status` — zero order routes).
  - Shared cross-language fixture (`contracts/fixtures/risk_calculation_vectors.json`), `.gitignore`, `.env.example`, `docker-compose.yml`, `pyproject.toml`, and `.github/workflows/ci.yml`.
  - Updated React/Vite Readiness Workbench (`src/`) with exact BigInt decimal mirror (`src/lib/riskMath.ts`) and Vitest unit tests (`src/lib/__tests__/riskMath.test.ts`).
- **What does NOT exist yet:** Live PostgreSQL database verification in this container, FastAPI/SQLAlchemy/Ruff/Mypy/pytest execution in this container (missing `pip`/PostgreSQL), Windows/MT5 adapter, MQL5 Execution Gateway EA, `P1.5`, `P7` DB reservations, `P9` canonical ledger, `P8` order state machine, Emergency Controller, and Phase 6 Persian RTL Cockpit.
- **Test Status:**
  - Pure-stdlib Python unit tests (`tests/unit/`): **22/22 `PASS`** (`python3 -m unittest`).
  - Frontend TS mirror tests (`vitest run`): **12/12 `PASS`**.
  - `pytest`, `ruff`, `mypy`, `pip-audit`, FastAPI TestClient, Alembic `upgrade/downgrade`: **`BLOCKED`** inside this container (missing `pip`/tools/PostgreSQL) — configured to run in `.github/workflows/ci.yml`.
  - `42 / 42` Phase 2–7 E2E acceptance test IDs: **`NOT IMPLEMENTED`**.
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
4. **Official 7-Phase Roadmap (`5A–5G`, acyclic DAG):** `docs/development/AFTS_Implementation_Roadmap.md`
5. **QA, Traceability & Release Gates:** `docs/testing/AFTS_Test_Strategy_and_Results.md`
6. **Readiness Register & Owner Decisions:** `docs/governance/AFTS_Readiness_Register.md`
7. **Reconciled v1.1 Master Docs:** `docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md`, `docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md`
8. **Phase Summaries (in-app `Phase Reports & Docs` tab):** `docs/phases/*.md`

## Running Local Checks
```bash
# Frontend Workbench (reference/demo only)
npm install
npm run dev       # http://localhost:3000
npm run lint      # tsc --noEmit
npm test          # vitest run
npm run build     # production bundle check

# Python pure-stdlib unit tests (no extra installs needed)
python3 -m unittest discover -s tests/unit -v

# Full Python + PostgreSQL stack (local dev / CI)
docker compose up -d postgres
pip install -e ".[dev]"
ruff check core database apps tests
mypy
alembic upgrade head && alembic downgrade base && alembic upgrade head
pytest
```

## GitHub Governance (`mvahedimerc/AFTS` — Owner Verification Required)
This AI Studio container does **not** include `.git` metadata. Owner must verify on GitHub:
1. Repository visibility is **Private**.
2. `main` is protected (PR review required, no direct pushes/force pushes, CI checks required).
3. Changes are applied on a feature branch (never overwritten directly on `main`).
4. GitHub secret scanning, push protection, and dependency scanning are enabled.
