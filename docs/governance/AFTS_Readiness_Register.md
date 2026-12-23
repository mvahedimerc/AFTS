# AFTS — Readiness Register (`ARR-001`–`ARR-020`), Workbench Audit & Owner Decisions

**Last Verified:** 2026-12-23 (Part A blockers A1–A7 resolved locally; Phase 1 foundation implemented in progress; PG/pip/ruff/mypy/pytest/GitHub remote remain unverified inside container).

---

## 1. Readiness Findings Register (`ARR-001`–`ARR-020`)

| ID | Sev | Exact File / Location | Evidence & Root Cause | Consequence | Required Correction | Acceptance Criteria | Owner Approval |
|---|---|---|---|---|---|---|---|
| `ARR-001` | `CRITICAL` | Whole repo / `src/data/aftsSpec.ts`, `src/App.tsx` | Phase 1 Python foundation (`core/`, `database/`, `apps/api/`), CI workflow, and updated Workbench now exist. Phase 2–7 runtime (MT5/MQL5/PG execution) does not exist yet. | No Demo/Live trading possible yet. | Finish Phase 1 CI/PG verification; defer Phase 2 until authorized. | Full Phase 1 CI + Alembic green. | No |
| `ARR-002` | `CRITICAL` | Container runtime / `Spec Sec.10` | Linux preview container lacks Windows, MT5 terminal, `pip`, `ruff`, `mypy`, `pytest`, PostgreSQL, and `.git`. | Cannot test MT5 TCP/DPAPI/EA or PG migrations locally in AI Studio. | Separate AI Studio vs PG/CI vs Windows/MT5 test evidence. | Real Windows Demo logs for `Gate B`. | No |
| `ARR-003` | `HIGH` | `P1.5` (not implemented) | Zero real **IFC Markets Demo** symbol/account specs extracted yet. | Sizing on `$2,000` may hit `LOT-001` rejections if min lot > `$7`. | Extract real specs in Phase 2; `UNKNOWN` fails closed. | Versioned `BrokerCapabilityProfile` saved. | Yes (Demo account access) |
| `ARR-004` | `HIGH` | `AFTS_Security_and_Threat_Model.md` | Spec v1.1 lacked full 20-point threat model, DPAPI, epoch persistence, confidentiality caveat. | Replay/account-mismatch/local-eavesdropping risks. | Completed in docs; implement & cross-lang test in Phase 2. | Python + MQL5 test vectors pass. | No |
| `ARR-005` | `HIGH` | `AFTS_Ledger_and_Accounting_Specification.md` | Spec v1.1 omitted multi-process locking & full fill/timeout/restart reservation lifecycle. | Risk budget race condition or under/double-counting. | Completed in docs (13 lifecycle states / 18 scenarios); implement PG `SELECT ... FOR UPDATE` in Phase 3. | `RSK-002` multi-conn PG stress pass. | No |
| `ARR-006` | `HIGH` | `AFTS_Ledger_and_Accounting_Specification.md` | One generic DD term conflated investor cashflow TWR with real equity stress. | False `E2/E3` on withdrawals or hidden dollar loss. | Separated into `DD_perf` (`Unitized NAV`) & `DD_equity` (`E_ref`). | Deposit/withdrawal invariance tests pass. | No |
| `ARR-007` | `MEDIUM` | `src/components/RiskCalculator.tsx` | Client-side math inside UI workbench. | Risk of diverging from backend `P7`. | Enforced `ADR-0006` banner + shared fixture parity via `src/lib/riskMath.ts`. | Zero trading logic dependency on `src/`. | No |
| `ARR-008` | `MEDIUM` | `AFTS_Order_State_Machine.md` | Spec v1.1 listed 13 states without transition guards or terminal delay rules. | Risk of blind `UNKNOWN → SUBMITTED` retry. | Full matrix documented; enforce in Phase 4. | `RSK-007`, `EMG-010` property tests pass. | No |
| `ARR-009` | `MEDIUM` | `AFTS_Risk_Engine_Specification.md` | Spec Sec.7.8 omitted `N_min`, `MAD=0` fallback, cold-start handling. | Silent permanent `NO_TRADE` or uncalibrated spread pass. | Configurable `spread_min_samples` + `COLD_START`/`LOW_VARIANCE_FALLBACK`. | Cold-start & outlier unit tests pass. | No |
| `ARR-010` | `LOW` | Repo root | `.gitignore`, `.env.example`, `docker-compose.yml`, `pyproject.toml`, `alembic.ini`, `.github/workflows/ci.yml` created locally. Remote GitHub controls unverified. | Remote repo protection not yet confirmed. | Owner verifies GitHub branch protection & scans. | Clean CI + secret scan on GitHub. | Yes (GitHub settings) |
| `ARR-011` | `CRITICAL` | `core/financial/decimal_math.py`, `core/risk/engine.py`, `src/lib/riskMath.ts`, `src/components/RiskCalculator.tsx` | Replaced defective `floorToStep` & dynamic Normal scaling with exact Python `Decimal` (`34` digits) & TS `BigInt` fixed-point mirror; aligned validation for negative/zero/float/invalid/unknown inputs. | Prevents invalid lots, upward rounding, float errors, spread double-count. | Executed shared vectors `TST-VOL-01..11`, `VEC-01..04`, `VAL-01..18` (`23/23` Python `unittest`, `30/30` TS `vitest` `PASS`). MQL5 parity pending Phase 2. | Phase 2 MQL5 parity + Phase 3 `P7` qualification. | No |
| `ARR-012` | `HIGH` | Environment (`git status`) | `fatal: not a git repository` — no `.git`, commit SHA, branch, or GitHub remote visibility metadata inside AI Studio container. | Cannot branch, diff, commit, or verify repo privacy from container. | Owner applies workspace updates to private GitHub repo on a feature branch. | Verified branch/PR diff on GitHub. | Yes (repo host/privacy) |
| `ARR-013` | `HIGH` | `v1.1` docs & `src/data/aftsSpec.ts` | Official 7-phase roadmap (`ADR-0001`) now applied across docs **and** Workbench `RELEASE_GATES`; `5F → P10` circular dependency removed (`A1`). | Eliminated phase ambiguity and DAG cycle. | Maintain DAG acyclicity on future changes. | Single consistent roadmap everywhere. | No (approved) |
| `ARR-014` | `MEDIUM` | `docs/archive/Paste_December_23__2026_-_8_21PM_769e4d71` & `..._8_49PM_3686e151` | Moved out of `public/assets/aistudio/` preserving exact bytes (SHA-256 matched). `dist/` build verified **zero** leaked `Paste_*` / `aistudio` assets. | Public build exposure eliminated. | Run full `gitleaks` scan on real Git repo (grep ≠ full audit). | Zero internal prompts in `dist/`. | No |
| `ARR-015` | `MEDIUM` | `src/data/aftsSpec.ts:62, 434-481` | All 42 tests labeled `NOT EXECUTED` (should be `NOT IMPLEMENTED` until code exists); `ReadinessFinding` lacks `rootCause`/`acceptanceCriteria`. | Overstates test readiness inside Workbench. | Update `src/data/aftsSpec.ts` in Phase 1 (docs already fixed). | Exact 5-value status alignment. | No |
| `ARR-016` | `MEDIUM` | `vite.config.ts:10, 15` | `allowedHosts: true` required for AI Studio preview proxy, unsafe for local Windows prod exposure. | Potential Host-header / DNS rebinding risk in local prod. | Keep preview config separate; serve prod build on `127.0.0.1` w/ strict host check in Phase 6. | Prod binding verified loopback-only. | No |
| `ARR-017` | `LOW` | `package-lock.json` (`bun.lock` removed) | Standardized on `npm` with `package-lock.json`; removed conflicting `bun.lock`; CI switched to `npm ci --no-audit --no-fund`. | Reproducible frontend installs enabled. | Confirm green `npm ci` step in GitHub Actions CI. | `npm ci` reproducible. | No |
| `ARR-018` | `LOW` | `package.json:10`, `src/index.css` | No `vitest`/`eslint`; no legal Peyda font files. | No automated TS tests; blocked final Persian font requirement. | Add `vitest`/lint in Phase 1; owner supplies legal Peyda `.woff2` before Phase 6. | `npm test` green; licensed font verified. | Yes (Peyda license) |
| `ARR-019` | `MEDIUM` | `src/components/EmergencyMachine.tsx` | Static visual model only — no real state machine, guards, MT5 hooks, or audit trail. | Must never be mistaken for an operational controller. | Label explicitly `فقط نمایشی` in Workbench (Phase 1); build real engine in Phase 4. | Clear visual label + real Phase 4 tests. | No |
| `ARR-020` | `LOW` | `README.md` (historical 3-line stub) | Originally contained only `# AFTS`. | Poor onboarding and missing environment boundary warning. | Updated in this baseline reconciliation (`README.md`). | Accurate current-state guide. | No |

---

## 2. Exact Workbench (`src/`) Inaccuracies Documented (Not Modified in Phase 0)
- `src/App.tsx:99`: States `"specification docs only"` — outdated (Workbench source files exist).
- `src/App.tsx:145`: Hardcodes `"Imported Files: 3"` — outdated (now 25+ repo files incl. `docs/`, `src/`, configs, attachments).
- `src/App.tsx:176`: `"contained zero application source files"` — accurate only as past-tense pre-import history, must clarify current state.
- `src/App.tsx:212-221` / `src/data/aftsSpec.ts:494-510`: `BLOCKING_OWNER_DECISIONS` still asks to approve Phase 0 (`OWN-001`) and bundles Windows MT5 with Phase 0/1 (`OWN-002`).
- `src/data/aftsSpec.ts:483-492`: `RELEASE_GATES` still uses old `Gate E = Phase 8` and `Gate F = Phase 4–6` and `Gate G = Phase 9`.
- `src/data/aftsSpec.ts:434-481`: Marks 42 unimplemented tests as `NOT EXECUTED` instead of `NOT IMPLEMENTED`.
- `src/components/RiskCalculator.tsx`: Verified defects listed in `ARR-011`.
- `src/components/EmergencyMachine.tsx`: Policy visualizer only — lacks explicit `SIMULATED / DISPLAY ONLY` banner.

---

## 3. Reviewed Owner Decisions (`OWN-001`–`OWN-004` — Obsolete Items Cleaned)

| ID | Status | Decision Needed | Why Owner Input Is Genuinely Required | Blocks |
|---|---|---|---|---|
| `OWN-001` | **SUPERSEDED (Obsolete phrasing removed)** | Do **not** re-ask to approve the Phase 0 audit itself (completed). Replace with: **Authorize start of Phase 1 Foundation implementation** after reviewing this reconciled baseline. | Governs transition from documentation-only to code creation. | Phase 1 start |
| `OWN-002` | **SCOPED TO PHASE 2 (Not Phase 1!)** | Confirm **Windows host + IFC Markets Demo** account availability & access for read-only MT5 integration. | External hardware/broker requirement — **does NOT block Phase 1**. | Phase 2 start |
| `OWN-003` | **DECIDED FOR DEMO (Re-confirm only for Live)** | Demo mandate already fixed (`$2,000`, Normal, fixed Demo lot, `0.20%/0.35%/1.00%`, DD `3/4.5/6/7%`). Owner approval required again only before **Live** or changing risk appetite/capital/withdrawal policy. | Material financial/risk mandate. | `Gate H` (Live) |
| `OWN-004` | **OPEN (Non-blocking until Phase 6)** | Confirm legal license & supply `.woff2` files for **Peyda (پیدا)** font. | Legal/licensing requirement; cannot be sourced from untrusted mirrors. | Phase 6 UI |
| `OWN-005` | **OPEN (External Repo Hygiene)** | Verify GitHub repository `mvahedimerc/AFTS` is set to **Private** and apply these docs on a feature branch (not directly on `main`). | Container has no GitHub visibility/write access. | Repo governance |
