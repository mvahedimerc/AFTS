# AFTS — Test Strategy, Traceability Matrix & Release Gates

**Status:** ACTIVE — Unit & `SIMULATED` contract tests exist for Phase 1/`B2.0`/Phase 2 read-only; **real Windows/MT5/MQL5 compiler/PG16 tests remain `NOT VERIFIED` / `BLOCKED`**.
**Last Verified Reality Check:** All `42` E2E acceptance test IDs in Section 3 remain **`NOT IMPLEMENTED`** against real Windows/MT5/PG16 runtimes. Never report `SIMULATED` test doubles as real MT5 verification.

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
| `Gate B` | Phase 2 — MT5 Read-Only & `P1.5` | Windows MT5 read-only integration, `P1.5` extraction, and `IFC-07` cross-lang contract tests verified | **`BLOCKED`** (software implemented & unit-tested w/ `SIMULATED` doubles; awaiting Windows, real MT5, broker identity reconciliation, MetaEditor MQL5 compile & CI) |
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

---

## 4. Phase 1 Decimal, Volume Ladder & Cost Boundary Matrix (`TST-VOL-01`..`11`) — `A3`

*Shared fixture path:* `contracts/fixtures/risk_calculation_vectors.json` (executed against both Python `core/risk/` via `python3 -m unittest` and TypeScript `src/lib/riskMath.ts` via `vitest run`).

| Test ID | Objective | Input / Scenario | Expected Result | Python Status | TS Mirror Status | MQL5 Status |
|---|---|---|---|---|---|---|
| `TST-VOL-01` | Non-zero ladder origin floor | `min=0.10, step=0.25, upper=0.30` | `0.10` (never invalid `0.25`) | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |
| `TST-VOL-02` | Exact non-zero ladder hit | `min=0.10, step=0.25, upper=0.60` | `0.60` | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |
| `TST-VOL-03` | Non-unit fractional step | `min=0.03, step=0.03, upper=0.06` | `0.06` (never `0.030303...`) | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |
| `TST-VOL-04` | Conservative floor boundary | `min=0.05, step=0.05, upper=0.149999999999999999` | `0.10` (never round up to `0.15`) | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |
| `TST-VOL-05` | Below `volume_min` rejection | `min=0.01, step=0.01, upper=0.0099` | `REJECT_LOT_001` | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |
| `TST-VOL-06` | Zero/negative/invalid risk | `loss_per_lot_at_sl=0` or `float`/`NaN`/`Inf` | `REJECT_INVALID_SPEC` / `TypeError` | `PASS` (`unittest`) | `PASS` (`vitest` zero SL) | `BLOCKED` (Phase 2) |
| `TST-VOL-07` | Normal Mode equity invariance | `fixed_demo_lot=0.01`, equity `2000 → 5000` | Always `0.01` (`LOT-003`) | `PASS` (`unittest`) | `PASS` (`VEC-01`) | `BLOCKED` (Phase 2) |
| `TST-VOL-08` | Max & symbol volume cap | `volume_max=0.20, symbol_volume_limit=0.15` | Capped at `0.15` | `PASS` (`VEC-02`) | `PASS` (`VEC-02`) | `BLOCKED` (Phase 2) |
| `TST-VOL-09` | Margin cap enforcement | `free_margin_after_buffer` limits volume below risk cap | Capped or rejected by margin | `PASS` (`VEC-04`) | `PASS` (`VEC-04`) | `BLOCKED` (Phase 2) |
| `TST-VOL-10` | Zero spread double-count | Compare `EXECUTABLE_PRICE_BASIS` vs `MID_OR_SIGNAL_PRICE_BASIS` | Spread counted **exactly once**; fixed cost outside `V × (...)` | `PASS` (`unittest` + `VEC-03`) | `PASS` (`vitest` + `VEC-03`) | `BLOCKED` (Phase 2) |
| `TST-VOL-11` | `UNKNOWN` / stale broker spec | Any required spec field missing, `UNKNOWN`, or stale | `REJECT_INVALID_BROKER_SPEC` (fail closed) | `PASS` (`unittest`) | `PASS` (`vitest`) | `BLOCKED` (Phase 2) |

*(Validation Parity `VAL-01..18` in `contracts/fixtures/risk_calculation_vectors.json` verified identically in Python `23/23 unittest` and TypeScript `30/30 vitest` — covering negative costs/exposure/margin, zero equity/SL/margin, `NaN`/`Infinity`, unknown commission, invalid broker specs, and runtime binary `float` rejection.)*

*(Static check verified `0` violations across `25` Python files for `E501`, `W291–W293`, `UP007/017/035/042`, and `S603/S404`. `npm audit --audit-level=high` reported `0` vulnerabilities against `package-lock.json`. However, `ruff`, `mypy`, `pytest`, `pip-audit`, FastAPI TestClient, and PostgreSQL/Alembic `upgrade/downgrade/upgrade` are NOT installed in this container and remain **`BLOCKED`** here until executed in GitHub Actions CI or a provisioned dev environment.)*

---

## 5. Cross-Language Parity & Authorization Separation Tests (`A3`)

- **Authorization Separation Rule:** `RiskAuthorization` (issued by `P7` Risk Authority upon atomic risk reservation) and `ExecutionAuthorization` (issued by `P8` Execution Coordinator referencing a valid, unexpired `RiskAuthorization` and bound to exact order parameters) are **strictly distinct entities** with separate IDs, schemas, and validation gates.
- **Cross-Language Vectors (`VEC-01`..`04`, `TST-VOL-01`..`05`, `VAL-01`..`18`):** Stored in `contracts/fixtures/risk_calculation_vectors.json`. Python (`23/23 unittest PASS`) and TypeScript (`30/30 vitest PASS`) passed identically; MQL5 EA execution parity is `BLOCKED` until Phase 2 (Windows/MT5).

| Test ID | Objective | Expected Result | Status |
|---|---|---|---|
| `AUTH-BIND-01` | Post-auth broker spec version change | Authorization invalidated (`ERR_AUTH_STALE_BROKER_SPEC`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-02` | Post-auth mandate version change | Authorization invalidated (`ERR_AUTH_STALE_MANDATE`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-03` | Post-auth market data version change | Authorization invalidated (`ERR_AUTH_STALE_DATA`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-04` | Post-auth entry price / SL / volume tamper | Authorization invalidated (`ERR_AUTH_PARAM_MISMATCH`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-05` | Expired authorization | Rejected (`ERR_AUTH_EXPIRED`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-06` | Replayed authorization ID / nonce | Rejected (`ERR_AUTH_REPLAY`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |
| `AUTH-BIND-07` | Duplicate idempotency key | Returns original record; zero duplicate reservation/action | `NOT IMPLEMENTED` (requires Phase 3 PostgreSQL tx) |
| `AUTH-SEP-01` | ExecutionAuth without valid RiskAuth | Rejected (`ERR_MISSING_RISK_AUTH`) | `PASS` (`unittest` unit guard; Phase 3/4 E2E `NOT IMPLEMENTED`) |

*(All 42 Phase 2–7 E2E IDs in Section 3 remain strictly `NOT IMPLEMENTED` against real Windows/MT5/PG16.)*

---

## 6. Phase 2 Read-Only Verification Matrix (`2026-12-26` — Simulated vs Real)

| Area | Local Container (`SIMULATED` / Static AST) | Real Windows / MT5 / MetaEditor / CI |
|---|---|---|
| `P2-B` Runtime discovery (`tests/unit/test_phase2_mt5_and_discovery.py`) | Executed via `unittest` (mocked loader) | `NOT VERIFIED` (Linux host, no MT5) |
| `P2-C` Read-only MT5 adapter (`tests/unit/test_phase2_mt5_and_discovery.py`) | Executed via `unittest` (`DataSourceStatus.SIMULATED`) | `NOT VERIFIED` (no real terminal/broker) |
| `P2-D` `P1.5 BrokerCapabilityProfile` (27 fields, diff, invalidation) | Executed via `unittest` (`SIMULATED` / synthetic specs) | `BLOCKED` (intended broker `Forexer`; live server/account/specs `NOT_CONFIGURED`) |
| `P2-E` `IFC-07` framing, JSON, HMAC, replay, epoch, lockout | Executed via `unittest` (`ifc07_protocol_vectors.json`) | `NOT VERIFIED` (no Windows TCP / DPAPI runtime) |
| `P2-F` MQL5 header parity & EA (`mql5/`) | Static constant/allowlist/no-exec-token check via `unittest` | `NOT VERIFIED` (no MetaEditor MQL5 compiler) |
| `P2-G` Execution prohibition, `GET`-only routes, DPAPI fail-closed | Static AST & service fault tests + 15-check harness (`SIMULATED`) via `unittest` | `ruff`/`mypy`/`pytest`/`pip-audit`/`gitleaks` `NOT VERIFIED` locally |
| `P2-H` FastAPI HTTP endpoints (`apps/api/mt5_routes.py`, `tests/integration/test_phase2_fastapi_routes.py`) | AST `GET`-only check + pure service tests | `NOT VERIFIED` (`fastapi`/`pydantic`/`pip` absent in container) |


