# AFTS Phase 2 — Consolidated Gate B Qualification Matrix

**Authoritative Baseline:** GitHub `main` commit `963a0e4a5aca05c761fc794bd9b611a0a2b351fd` · CI **Run #24 (`ID 52072501640`, `SUCCESS`, owner-confirmed)**  
**Authoritative Real Broker:** **`IFC Markets`** (`broker_id=ifc_markets`, server **`IFCMarkets-Demo`**, account type **`DEMO`**, terminal `C:\Program Files\IFC Markets MT5\terminal64.exe`). Historical `Forexer` draft notes are superseded. Raw login, currency, leverage, and secrets are **never** hardcoded in the repository.  
**Gate B Decision:** **`BLOCKED`** (real read-only MT5 connectivity, 612 symbols, EURUSD 27-field spec, capability profile, account-terminal binding, DPAPI round-trip, MetaEditor compile of both MQL5 artifacts, and MQL5 parity `pass=38 fail=0` are owner-verified on Windows 10; Gate B remains blocked on open-market quote freshness `WARN`/`STALE`, Windows preflight/ACL/API lifecycle/`w32tm` sync verification, `GB-F06` read-only non-mutation proof in final report, and sealed consolidated report passing `validate_qualification_report.py`).  
**Status Taxonomy:** `PASS` | `FAIL` | `WARN` | `NOT_VERIFIED` | `BLOCKED` | `NOT_APPLICABLE`  
**Immutable Safety Invariants:** `TRADING_AUTHORIZED = false` · `EXECUTION_ENABLED = false` · `PHASE_4_EXECUTION = NOT_AUTHORIZED` · `DEMO_ORDER_PERMISSION = false` · `LIVE_ORDER_PERMISSION = false` · `EXECUTION_MODE = READ_ONLY`.

---

## 1. Code-Level Verification (Local & Repository Source)

| ID | Requirement | Artifact / Evidence | Status |
|---|---|---|---|
| `GB-C01` | Broker-neutral DTOs, 27-field `SymbolSpecDTO`, `BrokerCapabilityProfile`, deterministic SHA-256, `validate_profile_binding` | `core/broker/models.py`, `test_phase2_mt5_and_discovery.py` | `PASS` |
| `GB-C02` | Exact `Decimal` MT5 parsing (rejects `bool`, `NaN`, `Inf`, empty/non-numeric strings) | `core/broker/models.py`, `test_phase2_mt5_and_discovery.py` | `PASS` |
| `GB-C03` | Frozen 15-call read-only MT5 allowlist, lazy SDK import, zero dynamic `getattr` dispatcher, `SIMULATED` provenance tag, login redaction in `discovery.py:to_dict()` | `infrastructure/mt5/adapter.py`, `discovery.py`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C04` | `IFC-07` `uint32 BE` framing, 1 MiB pre-alloc cap, 17-message allowlist, canonical JSON, decimal-string check, HMAC-SHA256 | `core/broker/ifc07.py`, `contracts/fixtures/ifc07_protocol_vectors.json` | `PASS` |
| `GB-C05` | Replay, `session_epoch`, sequence gap, nonce reuse, clock skew (`±30s`), idle timeout, session TTL (`ERR_SESSION_EXPIRED`), bad challenge (`ERR_AUTH_FAILED`), lockout | `tests/unit/test_phase2_ifc07_and_parity.py` | `PASS` |
| `GB-C06` | Read-only application service & 10 strict `GET`-only FastAPI routes (fail-closed `503`/`400`) | `apps/application/read_only_mt5_service.py`, `apps/api/mt5_routes.py`, `apps/api/main.py` | `PASS` |
| `GB-C07` | Non-Windows DPAPI fail-closed behavior (zero plaintext fallback, min 32-byte key check) | `infrastructure/security/dpapi.py`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C08` | Windows deployment scripts (`check_prerequisites.ps1`, `start_readonly_api.ps1`, `stop_readonly_api.ps1`, `health_check.ps1`, `verify_readonly_integration.ps1`) PS 5.1 static safety, `IFC Markets MT5` & MetaEditor discovery, fail-closed Gate B status | `deploy/windows/*.ps1`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C09` | 15-check harness covers `PASS`, `STALE` (weekend market-closure explanatory note, threshold unchanged), `INVALID` (fail-closed steps 8 & 14), `symbol_spec` capture, redacted `profile_summary`, binding mismatch `FAIL`, missing account `FAIL`, incomplete spec `WARN`, login redaction (`***<last3>`) | `deploy/windows/verify_mt5_readonly.py`, `test_phase2_verify_harness.py` | `PASS` |
| `GB-C10` | MQL5 static zero-execution scan & contract constant/allowlist/error-code parity + standalone MT5 on-terminal parity script (`AFTS_IFC07_Parity_Test.mq5`, uncompiled on Linux) | `mql5/`, `test_phase2_ifc07_and_parity.py` | `PASS` |
| `GB-C11` | Unified qualification JSON schema (6-status taxonomy + Windows check fields), offline report validator (`validate_qualification_report.py`), single-line PS 5.1 runbook, + Persian operational guide | `deploy/windows/qualification_report_schema.json`, `validate_qualification_report.py`, `README.md`, `FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md` | `PASS` |
| `GB-C12` | Architecture import-boundary AST guards & cycle detection (`D.5` / `ADR-0009`) | `tests/unit/test_arch_boundaries.py` | `PASS` |

---

## 2. Automated CI Verification (GitHub Actions Run #24 — `963a0e4a`)

| ID | Check | Evidence | Status |
|---|---|---|---|
| `GB-CI01` | Ruff (`core database apps infrastructure deploy tests`) | Run #24 *(new edits in this cycle await next CI run)* | `PASS` |
| `GB-CI02` | Mypy strict (`core database apps infrastructure deploy`) | Run #24 *(new edits in this cycle await next CI run)* | `PASS` |
| `GB-CI03` | PostgreSQL 16 + Alembic `upgrade / downgrade / upgrade` | Run #24 | `PASS` |
| `GB-CI04` | Pytest suite (incl. FastAPI `TestClient` HTTP tests) | Run #24 | `PASS` |
| `GB-CI05` | `unittest` normal & optimized (`-O`) | Run #24 + local container execution | `PASS` |
| `GB-CI06` | `pip-audit` dependency security audit | Run #24 | `PASS` |
| `GB-CI07` | Frontend (`tsc`, Vitest, `vite build`, `npm audit`, asset guard) | Run #24 + local container execution | `PASS` |
| `GB-CI08` | Secret scan (`gitleaks`) | Run #24 | `PASS` |

*Note:* New edits created after Run #24 must trigger a subsequent GitHub Actions run to confirm continued green CI before Gate B closure. Canonical Gate B counts: `30 PASS / 0 FAIL / 1 WARN / 4 NOT_VERIFIED / 1 BLOCKED / 2 NOT_APPLICABLE` (`Gate B = BLOCKED`).

---

## 3. Windows Host Verification (Windows 10 x64 — `D:\WRK\AFTS`)

| ID | Requirement | Entry Point | Status |
|---|---|---|---|
| `GB-W01` | PowerShell 5.1 runtime parse & execution of preflight (`check_prerequisites.ps1`) | Runbook Step 1 | `NOT_VERIFIED` |
| `GB-W02` | Windows 10 x64 + Python `3.13.2` x64 + `%LOCALAPPDATA%\AFTS\venv` + `MetaTrader5 5.0.6231` | Owner-confirmed environment | `PASS` |
| `GB-W03` | Windows DPAPI `CryptProtectData` / `CryptUnprotectData` round-trip under service account (`DPAPI_ROUNDTRIP_PASS`) | Owner-verified; sealed artifact generated via `qualification_evidence dpapi-check` | `PASS` |
| `GB-W04` | Windows `start_readonly_api.ps1` (`127.0.0.1`, `workers=1`, ACLs on `logs/run/reports/evidence`), `health_check.ps1` (incl. HTTP `405` GET-only probes), `stop_readonly_api.ps1` (PID ownership) | Runbook Step 3 (`-VerifyApi`) | `NOT_VERIFIED` |
| `GB-W05` | Windows Time sync (`w32tm /query /status`: real NTP source, stratum, offset `<= ±30s`; service previously stopped) | Runbook Step 1 | `NOT_VERIFIED` |
| `GB-W06` | MetaEditor compilation of `AFTS_ReadOnly_Telemetry_EA.mq5` & `AFTS_IFC07_Parity_Test.mq5` (`0 errors, 0 warnings`) | Owner-verified; sealed artifact generated via `qualification_evidence compile-check` | `PASS` |
| `GB-W07` | MQL5 on-terminal parity run (`AFTS_IFC07_PARITY_SUMMARY pass=38 fail=0 trading_authorized=false execution_enabled=false`) | Owner-verified; sealed artifact generated via `qualification_evidence parity-check` | `PASS` |

---

## 4. Real `IFC Markets` MT5 Verification (`IFCMarkets-Demo` / `DEMO`)

| ID | Requirement | Status |
|---|---|---|
| `GB-F01` | Real `IFC Markets` terminal discovery (`C:\Program Files\IFC Markets MT5\terminal64.exe`) — owner-verified | `PASS` |
| `GB-F02` | Confirmed `broker_id=ifc_markets`, server `IFCMarkets-Demo`, account type `DEMO` (login/currency/leverage NOT hardcoded in repo) — owner-verified | `PASS` |
| `GB-F03` | Real 612 symbols read, EURUSD 27-field spec complete, `BrokerCapabilityProfile` complete — owner-verified | `PASS` |
| `GB-F04` | Live quote freshness (`FRESH`), spread/validity check — **genuine `STALE`**: last EURUSD tick `2026-12-24 18:59:59 UTC`, checked Sunday `2026-12-27` (threshold NOT weakened; re-verify during open market) | `WARN` |
| `GB-F05` | Exact account/server/terminal binding match with zero `PROFILE_BINDING_MISMATCH` — owner-verified | `PASS` |
| `GB-F06` | Verification that zero orders/positions can be mutated in read-only mode (`Algo Trading OFF`) recorded in final Windows qualification report | `NOT_VERIFIED` |

---

## 5. Operational / Security Qualification

| ID | Requirement | Status |
|---|---|---|
| `GB-O01` | Zero secrets/credentials in repo, `.env.template`, logs, `discovery.py:to_dict()`, or verification JSON (`***<last3>` redaction) | `PASS` |
| `GB-O02` | All 5 immutable safety invariants enforced across Python, API, IFC-07, MQL5, and PowerShell | `PASS` |
| `GB-O03` | Consolidated redacted `qualification_report_<timestamp>.json` passing offline validator (`READY_FOR_GATE_B_SIGN_OFF`) with open-market `FRESH` quote, DPAPI, API lifecycle, MetaEditor compile, and MQL5 parity evidence | `BLOCKED` |
| `GB-O04` | Order execution / Demo trading / Live trading / Phase 3–4 subsystems | `NOT_APPLICABLE` *(strictly out of scope / `NOT_AUTHORIZED`)* |
| `GB-O05` | Repository visibility (`PUBLIC` until final project completion per owner directive) | `NOT_APPLICABLE` *(not a Gate B defect; branch protection tracked separately in `ARR-010`/`OWN-005`)* |
