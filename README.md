# AFTS — Autonomous Investment, Profitability & Trading Intelligence Platform

**Current Status:** **Phase 2 Strict Read-Only Integration + Operational Dashboard** *(CI Run #23 passed on baseline `0d82d68c`; **Gate B = `BLOCKED`** pending Windows preflight/DPAPI/time sync/API lifecycle, MetaEditor compile, MQL5 runtime parity, and open-market `FRESH` quote on `IFC Markets` / `IFCMarkets-Demo`. `TRADING_AUTHORIZED = false`, `EXECUTION_ENABLED = false`, `PHASE_4_EXECUTION = NOT_AUTHORIZED`, `DEMO_ORDER_PERMISSION = false`, `LIVE_ORDER_PERMISSION = false`.)*

## Reality Check (No Fabricated Claims)
- **What exists today:**
  - Reconciled canonical documentation suite (`docs/`), official Phase 0–7 acyclic roadmap (`ADR-0001`), Database Precision Migration Plan (`docs/architecture/AFTS_Database_Precision_Migration_Plan.md`), and UI/UX Architecture Plan (`docs/architecture/AFTS_UI_UX_Architecture_Plan.md`).
  - Phase 1 Python Modular Monolith foundation + Batch 1 Schema `v2.0.0`: `core/domain/`, `core/financial/`, `core/risk/`, `core/logging/`, `core/security/`, `core/config/`, `database/` (SQLAlchemy 2 + Alembic reversible `0001_phase1_foundation` migration), and `apps/api/main.py` (`/health`, `/ready`, `/v1/status`).
  - Phase 2 strict READ-ONLY MT5 & qualification layer: `core/broker/` (`SymbolSpecDTO` 27 fields, `BrokerCapabilityProfile`, `IFC-07` protocol), `infrastructure/mt5/` (15-call read-only allowlist), `infrastructure/security/dpapi.py`, `mql5/` (zero-execution telemetry EA/header), `deploy/windows/` (PS 5.1 preflight, lifecycle, qualification report schema & Persian operational guide), `apps/application/read_only_mt5_service.py` + `apps/api/mt5_routes.py` (10 strict `GET`-only routes), and `apps/application/read_only_qualification_service.py` + `apps/api/qualification_routes.py` (3 strict `GET`-only routes: `/v1/qualification/latest`, `/v1/qualification/latest/download`, `/v1/qualification/gate-b`).
  - **Phase 2 Persian RTL Operational Dashboard (`src/`)** connected to the actual FastAPI `GET` endpoints (default `http://127.0.0.1:8000`, configurable with non-loopback warning, zero mock data in production mode, honest `API در دسترس نیست` state, manual refresh + optional controlled polling). The original Phase 1 Workbench (`RiskCalculator`, `EmergencyMachine`, `DocViewer`, findings, matrices) is preserved under «ابزار طراحی فاز ۱». This is **NOT** the final Phase 6 UI and provides **zero** order-execution controls.
  - Shared cross-language fixtures (`contracts/fixtures/`), pinned ISO-4217 artifact (`contracts/iso4217/list-one-2026-09-17.xml`), `.gitignore`, `.env.example`, `docker-compose.yml`, `pyproject.toml`, and `.github/workflows/ci.yml`.
- **What does NOT exist / is NOT verified yet:** Full Windows x64 preflight/DPAPI/ACL/API-lifecycle/`w32tm` evidence, MetaEditor MQL5 compilation, live `IFC-07` TCP/HMAC parity loop, open-market `FRESH` quote on `IFCMarkets-Demo` (last EURUSD tick `2026-12-24 18:59:59 UTC` checked Sunday `2026-12-27` — genuine `STALE`), Phase 3 (`P0/P7/P9` DB ledger), Phase 4 order execution, and Phase 6 final Persian Cockpit.
- **Test Status:** See exact latest run counts reported per turn (`python3 -m unittest discover -s tests/unit`, `python3 -O -m unittest discover -s tests/unit`, `npm run lint`, `npm test`, `npm run build`).
- **Missing Container Tools:** `ruff`, `mypy`, `pytest`, `pip-audit`, `alembic`, `psql`, `gitleaks`, `pwsh`, `fastapi`, `pydantic`, and `httpx` are **`NOT_VERIFIED`** in this container and must run in GitHub Actions CI / Windows host.
- **Phase 3–7 E2E acceptance tests:** **`NOT IMPLEMENTED`**.
- **Runtime Boundary:** Live/demo MT5 verification requires **Windows + MetaTrader 5**. Google AI Studio is strictly a development/documentation environment, never a trading runtime.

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
