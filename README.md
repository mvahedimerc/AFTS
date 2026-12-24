# AFTS — Autonomous Investment, Profitability & Trading Intelligence Platform

**Current Status:** **Phase 1 Engineering Foundation + Batch 1 Schema `v2.0.0` (Corrective Pass Applied)** *(Phase 2 MT5 integration, Demo/Live orders, and Multi-Worker mode are NOT authorized).*

## Reality Check (No Fabricated Claims)
- **What exists today:**
  - Reconciled canonical documentation suite (`docs/`), official Phase 0–7 acyclic roadmap (`ADR-0001`), Database Precision Migration Plan (`docs/architecture/AFTS_Database_Precision_Migration_Plan.md`), and UI/UX Architecture Plan (`docs/architecture/AFTS_UI_UX_Architecture_Plan.md`).
  - Phase 1 Python Modular Monolith foundation + Batch 1 Schema `v2.0.0`: `core/domain/` (pinned SIX ISO-4217 `list-one-2026-09-17.xml` registry with 178 unique codes, 43-member `RiskRejectionCode`, runtime-validated `Money` with expanded `64/36` Decimal bounds), `core/financial/` (arbitrary-precision `ScaledInt` FX `DIRECT`/`INVERSE` ceiling `1e-8`, exact floor volume ladder, strict `datetime.UTC` validation), `core/risk/` (deeply immutable `PolicyGuard`, absorbing latch, `SingleInstanceLock`, full v2 engine `P01..P27` + `INV-FATAL`, complete `compute_evaluation_digest_sha256`, global `max_approved_demo_lot` across all 3 profiles, full provenance binding), `core/logging/`, `core/security/`, `core/config/` (ISO-4217 + single-worker + policy anchor settings), `database/` (SQLAlchemy 2 + Alembic reversible `0001_phase1_foundation` migration), `apps/api/` (FastAPI `/health`, PolicyGuard+DB-aware `/ready`, `/v1/status` with strict RFC-3339 trailing-`Z` UTC timestamps — zero order routes).
  - Shared cross-language fixtures (`contracts/fixtures/risk_calculation_vectors.json`, `contracts/fixtures/risk_calculation_vectors_v2.json`), pinned ISO-4217 artifact (`contracts/iso4217/list-one-2026-09-17.xml`), `.gitignore`, `.env.example`, `docker-compose.yml`, `pyproject.toml`, and `.github/workflows/ci.yml`.
  - React/Vite Readiness Workbench (`src/`) with v1 illustrative calculator (`src/lib/riskMath.ts`) and pure-TS BigInt Schema `v2.0.0` mirror (`src/lib/riskMathV2.ts`, mirror-only — never authorizes trades).
- **What does NOT exist yet:** Live PostgreSQL database verification in this container, `ruff`/`mypy`/`pytest`/`pip-audit`/`alembic` execution in this container (tools absent), GitHub repository/CI access from this container (`.git` absent), Windows/MT5 adapter, MQL5 Execution Gateway EA, `P1.5`, `P7` DB reservations, `P9` canonical ledger, `P8` order state machine, Emergency Controller, Multi-Worker coordination, and Phase 6 Persian/RTL/Peyda Cockpit.
- **Test Status:** See exact latest run counts reported per turn (`python3 -m unittest discover -s tests/unit`, `python3 -O -m unittest discover -s tests/unit`, `npm run lint`, `npm test`, `npm run build`).
- **Missing Container Tools:** `ruff`, `mypy`, `pytest`, `pip-audit`, `alembic`, `psql`, `gitleaks` are **`NOT VERIFIED`** in this container and must run in CI / local dev.
- **Phase 2–7 E2E acceptance tests:** **`NOT IMPLEMENTED`**.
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
