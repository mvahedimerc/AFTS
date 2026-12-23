# AFTS — Canonical Emergency Protection & Recovery Specification

**Status:** AUTHORITATIVE SPECIFICATION — Current `src/components/EmergencyMachine.tsx` is a static **Policy Visualizer only** (not an operational controller). Operational implementation scheduled for Phase 4 (`Gate E`).

---

## 1. Governing Principle
**Emergency Stop is NOT automatic `Close All`.** First halt incremental risk, then classify and manage every open position independently using broker-verified state.

---

## 2. Emergency State Machine (`E0–E4`, `R`)

| State | Entries | Primary Actions | Trigger & Recovery |
|---|---|---|---|
| **`E0` NORMAL** | Allowed (via `P7`) | Standard operations & SL/TP checks | Baseline; staged re-entry after returning from higher states |
| **`E1` CAUTION** | Allowed (stricter filters) | Heightened monitoring, cost filtering | `DD_warning`, abnormal spread/slippage, degraded data; auto-clears when cause resolves |
| **`E2` ENTRY FREEZE** | **FROZEN** | Cancel exposure-increasing pending orders; preserve SL/TP; reassess all positions | `DD_entry_freeze`, disconnect, critical stale data; auto-recovers after cause clears **AND** full reconciliation |
| **`E3` CONTROLLED RISK REDUCTION** | **FROZEN** | Mandatory independent assessment of all positions (`P-GREEN`..`P-BLACK`); selective staged reduction; re-read MT5 after each partial close | `DD_hard` (NOT Close All) or Margin Risk Reduction; auto-recovers only after cause clears + reconciliation + risk pass + **`>= 30 min` stability window** |
| **`E4` CRITICAL PROTECTION** | **FROZEN** | Authorized immediate exit attempts without indefinite spread/slippage veto; mark unexecuted exits **`EXIT_PENDING`** | Imminent stop-out / uncontrollable position / unrepairable missing SL / security breach. Financial: Recovery Checklist; **Security/Mandate tamper: LOCKED until Owner Approval** |
| **`R` RECOVERY / RECONCILIATION** | **FROZEN** | Reconcile account, orders, deals, positions, SL/TP, ledger; resolve every `UNKNOWN` order | Post-incident or restart; advance to `E0` staged only after reconciliation succeeds |

---

## 3. Position Classes, Priority & Volume Formula
- **`P-GREEN` (`HOLD`):** Valid auth, intact SL, risk & margin within limits.
- **`P-AMBER` (`HOLD / TIGHTEN SL`):** No volume expansion; tighten SL only if strategy permits & risk does not increase.
- **`P-RED` (`REDUCE / SELECTIVE CLOSE`):** Compute `CloseVolume = CurrentVolume − RequiredRemainingVolume`, floored conservatively onto the exact broker ladder `volume_min + n × volume_step` (respecting `volume_min` remaining-position rules from `P1.5`).
- **`P-BLACK` (`FULL CLOSE / EXIT_PENDING`):** Unauthorized, unrepairable missing SL, or imminent margin danger. **Never assume closed until broker confirms.**

**Reduction Priority Order:** (1) Unauthorized position → (2) Missing/invalid SL → (3) Immediate margin danger → (4) Remaining risk > authorization → (5) Highest stress/exposure contribution → (6) Strategy invalidation → (7) Other positions needed to restore budget.

---

## 4. Operational Safety Guarantees
- **Command Authentication & Idempotency:** Every emergency command (`PAUSE`, `RESUME`, `EMERGENCY_STOP`, `PARTIAL_CLOSE`, `FULL_CLOSE`) requires unique `idempotency_key`, backend authorization, and durable `IFC-12` audit record. Command transmission ≠ confirmed exit!
- **Spread/Slippage Override for Critical Exits:** High spread/slippage is estimated and recorded, **never** allowed to veto a critical exit indefinitely.
- **Missing SL Policy:** Detect next monitoring cycle; max `3` initial repair attempts (~`2s` target subject to broker); if unresolved → classify `P-BLACK` and attempt authorized exit (`EXIT_PENDING` if market closed/disconnected).
- **Margin Defaults (validate vs broker stop-out):** Warning `500%` · Risk Reduction `300%` · Critical `200%` · Immediate Critical `150%`.
- **Re-entry Restriction:** Returning to `E0` never implies instant full-size trading; re-entry is staged and subject to `P7` validation.
