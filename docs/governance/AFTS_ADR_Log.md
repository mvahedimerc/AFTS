# AFTS — Architecture Decision Records (`ADR-0001` through `ADR-0008`)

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
