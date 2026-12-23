# AFTS — Test Strategy, Traceability Matrix & Release Gates

**Status:** DOCUMENTATION BASELINE — Zero automated code tests exist yet.
**Last Verified Reality Check:** All `42` acceptance test IDs are **`NOT IMPLEMENTED`**. No `PASS` results are claimed.

## 1. Standard Five-Value Status Taxonomy
- `NOT IMPLEMENTED` — No automated or scripted test case exists yet.
- `NOT EXECUTED` — Test case exists but has not been run against the target version.
- `PASS` — Actually executed with real captured output/evidence matching expected result.
- `FAIL` — Executed and deviated from expected result.
- `BLOCKED` — External environment/dependency prevents execution (e.g., Windows/MT5/PG missing).

Every executed report must record: `Test ID`, `Objective`, `Preconditions`, `Input`, `Expected`, `Actual`, `Status`, `Evidence`, `Timestamp (UTC)`, `Software Version`.

## 2. Official Release Gates (Mapped to Official 7-Phase Roadmap)

| Gate | Official Phase | Exit Criterion | Status |
|---|---|---|---|
| `Gate A` | Phase 0 — Baseline | Architecture baseline reconciled, documented, and accepted for Phase 1 authorization | `BLOCKED` |
| `Gate B` | Phase 2 — MT5 Read-Only & `P1.5` | Windows MT5 read-only integration, `P1.5` extraction, and `IFC-07` cross-lang contract tests verified | `BLOCKED` (awaiting Phase 1–2 & Windows) |
| `Gate C` | Phase 3 — Mandate, Risk & Ledger | `P0`, `P7` Decimal/cost model, PG atomic reservation, `P9` ledger & dual DD independently qualified | `NOT IMPLEMENTED` |
| `Gate D` | Phase 4 — Execution | 13-state Order State Machine, `EA Local Guard`, idempotency & partial fills verified on Demo | `NOT IMPLEMENTED` |
| `Gate E` | Phase 4 — Emergency & Recovery | `E0–E4/R`, position classes, `EXIT_PENDING`, crash/restart reconciliation verified | `NOT IMPLEMENTED` |
| `Gate F` | Phase 5 — Strategy, Portfolio & AI | `5A–5G` evidence packs (OOS, WF, purged/embargo, Monte Carlo, cost stress) & zero P7 bypass proven | `NOT IMPLEMENTED` |
| `Gate G` | Phase 7 — 90-Day Demo & Broker Qual | Full E2E, failure injection, security audit, broker qualification & **≥ 90 days Demo** evidence | `NOT IMPLEMENTED` |
| `Gate H` | Live Activation | **Explicit written Owner Approval** after `Gate G` | `BLOCKED` |

*(No order submission is permitted before `Gate C`. No autonomous Demo execution before `Gate D` & `Gate E`. 90 elapsed days alone never satisfies `Gate G`.)*

## 3. Acceptance Test Traceability Matrix (`42` IDs — All `NOT IMPLEMENTED`)

| Test ID | Requirement / Title | Component | Contract | Phase | Acceptance Criterion | Gate | Status |
|---|---|---|---|---|---|---|---|
| `RSK-001` | Over-risk lot reject | `P7` | `IFC-06, 14` | Phase 3 | Rejects any volume where `R_trade > max_allowed` | `Gate C` | `NOT IMPLEMENTED` |
| `RSK-002` | Simultaneous risk reservation | `P7 + PG` | `IFC-15` | Phase 3 | Concurrent multi-conn requests never breach portfolio cap | `Gate C` | `NOT IMPLEMENTED` |
| `RSK-003` | Expired authorization | `P7, P8` | `IFC-06, 15` | Phase 3/4 | Expired unsubmitted auth rejected & safely expired | `Gate C` | `NOT IMPLEMENTED` |
| `RSK-004` | Broker contract change | `P1.5, P7` | `IFC-08, 13` | Phase 2/3 | Spec version bump invalidates dependent authorizations | `Gate B/C` | `NOT IMPLEMENTED` |
| `RSK-005` | Python disconnect | `EA Guard` | `IFC-07` | Phase 2/4 | New entries blocked; server SL/TP preserved | `Gate B/D` | `NOT IMPLEMENTED` |
| `RSK-006` | Internet/broker disconnect | `P8, EA` | `IFC-07, 08` | Phase 4 | Orders become `UNKNOWN`; zero blind retry | `Gate D` | `NOT IMPLEMENTED` |
| `RSK-007` | Unknown order state | `P8` | `IFC-08, 15` | Phase 4 | `UNKNOWN` transitions only to `RECONCILING`; holds reserve | `Gate D` | `NOT IMPLEMENTED` |
| `RSK-008` | Partial fill | `P8, P7, P9` | `IFC-08, 10, 15` | Phase 3/4 | Exact atomic `reserved → open_risk` per unique deal | `Gate C/D` | `NOT IMPLEMENTED` |
| `RSK-009` | Drawdown breach | `P7, P9` | `IFC-10, 16` | Phase 3/4 | Dual DD triggers correct `E1–E3`; cashflows don't spoof `DD_perf` | `Gate C/E` | `NOT IMPLEMENTED` |
| `RSK-010` | Unauthorized mandate change | `P0, P13` | `IFC-12, 13` | Phase 3 | Non-owner edit rejected & audited | `Gate C` | `NOT IMPLEMENTED` |
| `RSK-011` | Authorization replay | `P7, P8, EA` | `IFC-06, 07, 15` | Phase 3/4 | Replayed auth ID/nonce rejected | `Gate C/D` | `NOT IMPLEMENTED` |
| `RSK-012` | Ledger-broker mismatch | `P9` | `IFC-10` | Phase 3 | Emits `RECONCILIATION_DIFFERENCE` & freezes new entries | `Gate C` | `NOT IMPLEMENTED` |
| `CFG-001` | Three profiles in setup | `P0` | `IFC-13` | Phase 3 | Pres/Normal/Growth load versioned defaults accurately | `Gate C` | `NOT IMPLEMENTED` |
| `CFG-002` | Profile change w/ open positions | `P0, P7` | `IFC-13, 14` | Phase 3 | Reassesses open risk & emits new Mandate version | `Gate C` | `NOT IMPLEMENTED` |
| `LOT-001` | Min lot exceeds risk | `P7` | `IFC-14` | Phase 1/3 | Rejects trade; never rounds up past risk/margin cap | `Gate C` | `NOT IMPLEMENTED` |
| `LOT-002` | Different lot per strategy | `P0, P4, P7` | `IFC-04, 13, 14` | Phase 3/5C | Distinct `Symbol+Strategy+TF` sizing respected | `Gate C/F` | `NOT IMPLEMENTED` |
| `LOT-003` | Equity growth in Normal Mode | `P0, P7` | `IFC-13, 14` | Phase 1/3 | Fixed Demo lot stays unchanged as equity grows | `Gate C` | `NOT IMPLEMENTED` |
| `LOT-004` | Controlled Growth dynamic sizing | `P7` | `IFC-14` | Phase 1/3 | Floored strictly on `min + n×step` within all caps | `Gate C` | `NOT IMPLEMENTED` |
| `CON-001` | Python–EA disconnect | `P14, EA` | `IFC-07` | Phase 2 | Detected within timeout; fail-closed | `Gate B` | `NOT IMPLEMENTED` |
| `CON-002` | MT5–broker disconnect | `P14, EA` | `IFC-07, 08` | Phase 2 | No new orders; state flagged disconnected | `Gate B` | `NOT IMPLEMENTED` |
| `CON-003` | Reconnect & state recovery | `P8, P14, EA` | `IFC-07, 10` | Phase 2/4 | Epoch increments; full reconciliation before `E0` | `Gate B/E` | `NOT IMPLEMENTED` |
| `CON-004` | Duplicate/replay message | `Python, EA` | `IFC-07` | Phase 2 | Rejected with `ERR_REPLAY` / zero duplicate action | `Gate B` | `NOT IMPLEMENTED` |
| `CON-005` | Expired auth over IPC | `EA Guard` | `IFC-06, 07` | Phase 2/4 | Rejected locally by EA even with valid MAC | `Gate B/D` | `NOT IMPLEMENTED` |
| `CON-006` | EA local guard w/ Python down | `EA Guard` | `IFC-07` | Phase 2/4 | Blocks new entries; preserves SL/TP | `Gate B/D` | `NOT IMPLEMENTED` |
| `EMG-001` | Warning trigger (`E1`) | `P7` | `IFC-16` | Phase 4 | Enters `E1`; tighter monitoring/filters | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-002` | Entry freeze (`E2`) | `P7, P8` | `IFC-16` | Phase 4 | Halts entries & cancels risk-increasing pendings | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-003` | Hard DD conditional exit (`E3`) | `P7, P8` | `IFC-09, 16` | Phase 4 | Evaluates every position independently; no blind Close All | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-004` | Healthy position retention | `P7` | `IFC-09, 16` | Phase 4 | `P-GREEN` retained during controlled reduction | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-005` | Invalid / missing SL | `P8, EA` | `IFC-09, 16` | Phase 4 | Max 3 repair attempts (~2s), else `P-BLACK` exit | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-006` | Margin crisis (`E4`) | `P7, P8` | `IFC-16` | Phase 4 | Threshold checks (500/300/200/150%) vs stop-out | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-007` | Partial close | `P8, P9` | `IFC-09, 10` | Phase 4 | Ladder-valid `CloseVolume`; re-reads MT5 after close | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-008` | Full close authorization | `P7, P8` | `IFC-06, 09` | Phase 4 | Unique auth & idempotency bound to close | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-009` | Exit failure | `P8` | `IFC-09, 16` | Phase 4 | Stays `EXIT_PENDING` w/ alert; never assumed closed | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-010` | Unknown exit order | `P8` | `IFC-08, 09` | Phase 4 | Transitions only to `RECONCILING`; no blind retry | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-011` | Python disconnect in crisis | `EA Guard` | `IFC-07, 16` | Phase 4 | Safe fail-closed behavior preserved | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-012` | Recovery reconciliation | `P8, P9, P14` | `IFC-10, 16` | Phase 4 | Reconciles + 30 min stability post-`E3` before `E0` | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-013` | No blind Close All | `P7, P8` | `IFC-16` | Phase 4 | Hard DD never blindly liquidates healthy positions | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-014` | No risk expansion | `P7, P8` | `IFC-16` | Phase 4 | `E1–E4/R` reject volume increases & wider SLs | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-015` | Unauthorized position | `P7, P8` | `IFC-09, 16` | Phase 4 | Classified priority #1 `P-BLACK` | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-016` | Emergency audit | `P13` | `IFC-12, 16` | Phase 4 | Every state change & command durably logged | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-017` | Re-arm control | `P7, P13` | `IFC-16` | Phase 4 | Security/Mandate breach locked until owner approval | `Gate E` | `NOT IMPLEMENTED` |
| `EMG-018` | Duplicate emergency action | `P8` | `IFC-09, 16` | Phase 4 | Idempotency key prevents double close | `Gate E` | `NOT IMPLEMENTED` |

*(Additional Phase 1 Decimal/Cost boundary tests `TST-VOL-01`..`11` and Phase 2 `IFC-07` cross-language vectors will be tracked in this file once implemented.)*
