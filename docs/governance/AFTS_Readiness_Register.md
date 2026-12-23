# AFTS — Readiness Register (`ARR-001`–`ARR-020`), Workbench Audit & Owner Decisions

**Last Verified:** 2026-12-23 (documentation-only stage-2 reconciliation; no `src/` code modified).

---

## 1. Readiness Findings Register (`ARR-001`–`ARR-020`)

| ID | Sev | Exact File / Location | Evidence & Root Cause | Consequence | Required Correction | Acceptance Criteria | Owner Approval |
|---|---|---|---|---|---|---|---|
| `ARR-001` | `CRITICAL` | Whole repo / `src/data/aftsSpec.ts:76-78`, `src/App.tsx:99,145,176` | React/Vite Workbench exists; zero Python/PostgreSQL/MQL5/MT5/CI/pytest runtime exists. Outdated text says "specs only / zero source files". | False understanding of repo state; zero trading/risk enforcement exists. | Update Workbench text in Phase 1; build real Phase 1 foundation. | Backend skeleton + accurate UI description. | No (baseline accepted) |
| `ARR-002` | `CRITICAL` | Container runtime / `Spec Sec.10` | Linux preview container lacks Windows, MT5 terminal, and `.git`. | Cannot test MT5 TCP/DPAPI/EA locally in AI Studio. | Separate AI Studio vs PG vs Windows/MT5 test evidence. | Real Windows Demo logs for `Gate B`. | No |
| `ARR-003` | `HIGH` | `P1.5` (not implemented) | Zero real **IFC Markets Demo** symbol/account specs extracted yet. | Sizing on `$2,000` may hit `LOT-001` rejections if min lot > `$7`. | Extract real specs in Phase 2; `UNKNOWN` fails closed. | Versioned `BrokerCapabilityProfile` saved. | Yes (Demo account access) |
| `ARR-004` | `HIGH` | `AFTS_Security_and_Threat_Model.md` | Spec v1.1 lacked full 20-point threat model, DPAPI, epoch persistence, confidentiality caveat. | Replay/account-mismatch/local-eavesdropping risks. | Completed in docs; implement & cross-lang test in Phase 2. | Python + MQL5 test vectors pass. | No |
| `ARR-005` | `HIGH` | `AFTS_Ledger_and_Accounting_Specification.md` | Spec v1.1 omitted multi-process locking & full fill/timeout/restart reservation lifecycle. | Risk budget race condition or under/double-counting. | Completed in docs; implement PG `SELECT ... FOR UPDATE` in Phase 3. | `RSK-002` multi-conn PG stress pass. | No |
| `ARR-006` | `HIGH` | `AFTS_Ledger_and_Accounting_Specification.md` | One generic DD term conflated investor cashflow TWR with real equity stress. | False `E2/E3` on withdrawals or hidden dollar loss. | Separated into `DD_perf` (`Unitized NAV`) & `DD_equity` (`E_ref`). | Deposit/withdrawal invariance tests pass. | No |
| `ARR-007` | `MEDIUM` | `src/components/RiskCalculator.tsx` | Client-side math inside UI workbench. | Risk of diverging from backend `P7`. | Enforce `ADR-0006` (backend authoritative, UI display-only). | Zero trading logic dependency on `src/`. | No |
| `ARR-008` | `MEDIUM` | `AFTS_Order_State_Machine.md` | Spec v1.1 listed 13 states without transition guards or terminal delay rules. | Risk of blind `UNKNOWN → SUBMITTED` retry. | Full matrix documented; enforce in Phase 4. | `RSK-007`, `EMG-010` property tests pass. | No |
| `ARR-009` | `MEDIUM` | `AFTS_Risk_Engine_Specification.md` | Spec Sec.7.8 omitted `N_min`, `MAD=0` fallback, cold-start handling. | Silent permanent `NO_TRADE` or uncalibrated spread pass. | Configurable `spread_min_samples` + `COLD_START`/`LOW_VARIANCE_FALLBACK`. | Cold-start & outlier unit tests pass. | No |
| `ARR-010` | `LOW` | Repo root | Missing `.gitignore`, `.env.example`, CI workflow, secret/dep scans, Python lockfile. | Risk of accidental credential commits & drift. | Create in Phase 1 foundation. | Clean CI + secret scan. | No |
| `ARR-011` | `CRITICAL` | `src/components/RiskCalculator.tsx:5-9, 51-54, 357` | `floorToStep` ignores `volume_min` offset (`0.10/0.25 → 0.25`); `Math.round(1/0.03)=33` yields `0.030303...`; float `+1e-9`; div-by-zero; `Normal` scales with equity (`LOT-003` bug); hardcoded `.toFixed(2)`; missing cost-basis tag. | Invalid broker lots, risk-cap breaches, double-counted spread. | Implement exact `Decimal` algorithm (`AFTS_Risk_Engine_Specification.md`) in Phase 1 mirror + Phase 3 `P7`. | Boundary tests `TST-VOL-01..11` pass. | No |
| `ARR-012` | `HIGH` | Environment (`git status`) | `fatal: not a git repository` — no `.git`, commit SHA, branch, or GitHub remote visibility metadata inside AI Studio container. | Cannot branch, diff, commit, or verify repo privacy from container. | Owner applies docs to private GitHub repo on a feature branch. | Verified branch/PR diff on GitHub. | Yes (repo host/privacy) |
| `ARR-013` | `HIGH` | `v1.1` docs & `src/data/aftsSpec.ts:483-492` | Conflicting 3-way phase numbering across docs and Workbench `RELEASE_GATES`. | Ambiguous gate ordering. | Docs reconciled to official 7-phase roadmap (`ADR-0001`); update `src/data/aftsSpec.ts` in Phase 1. | Single consistent roadmap everywhere. | No (approved) |
| `ARR-014` | `MEDIUM` | `public/assets/aistudio/Paste_December_23__2026_-_8_21PM_769e4d71` (`29,796B`, 1,122 lines) & `..._8_49PM_3686e151` (`27,925B`, 1,121 lines) | Verified: **0 credentials/secrets/emails/URLs**; both contain internal architecture/review prompts placed inside `public/`. | Copied into Vite `dist/` public output if deployed. | Preserve now; relocate to `docs/archive/` in Phase 1 & inspect `dist/`. | Zero internal prompts in `dist/`. | No |
| `ARR-015` | `MEDIUM` | `src/data/aftsSpec.ts:62, 434-481` | All 42 tests labeled `NOT EXECUTED` (should be `NOT IMPLEMENTED` until code exists); `ReadinessFinding` lacks `rootCause`/`acceptanceCriteria`. | Overstates test readiness inside Workbench. | Update `src/data/aftsSpec.ts` in Phase 1 (docs already fixed). | Exact 5-value status alignment. | No |
| `ARR-016` | `MEDIUM` | `vite.config.ts:10, 15` | `allowedHosts: true` required for AI Studio preview proxy, unsafe for local Windows prod exposure. | Potential Host-header / DNS rebinding risk in local prod. | Keep preview config separate; serve prod build on `127.0.0.1` w/ strict host check in Phase 6. | Prod binding verified loopback-only. | No |
| `ARR-017` | `LOW` | `bun.lock` (no `package-lock.json`) | Mixed package-manager artifact alongside `npm` scripts. | Non-deterministic installs. | Standardize on `npm` + `package-lock.json`; remove `bun.lock` in Phase 1. | `npm ci` reproducible. | No |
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
