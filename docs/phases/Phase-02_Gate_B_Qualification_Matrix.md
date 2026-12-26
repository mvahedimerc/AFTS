# AFTS Phase 2 — Consolidated Gate B Qualification Matrix

**Authoritative Baseline:** GitHub `main` commit `701fd3d488a363d80869d1e84d6e3961503411be` · CI **Run #22 (`ALL PASS`, owner-confirmed)**  
**Intended Target Broker:** **`Forexer`** (unverified; historical `IFC Markets Demo` reference superseded — do **not** auto-connect; actual server/login/currency/leverage/symbol specs remain **`NOT_CONFIGURED`** until verified on the real Windows terminal).  
**Gate B Decision:** **`BLOCKED`** (all software and CI layers pass; external Windows host, MetaEditor compile, MQL5 runtime parity, and real `Forexer` MT5 evidence remain outstanding).  
**Status Taxonomy:** `PASS` | `FAIL` | `NOT_VERIFIED` | `BLOCKED` | `NOT_APPLICABLE`  
**Immutable Safety Invariants:** `TRADING_AUTHORIZED = false` · `EXECUTION_ENABLED = false` · `PHASE_4_EXECUTION = NOT_AUTHORIZED` · `DEMO_ORDER_PERMISSION = false` · `LIVE_ORDER_PERMISSION = false` · `EXECUTION_MODE = READ_ONLY`.

---

## 1. Code-Level Verification (Local & Repository Source)

| ID | Requirement | Artifact / Evidence | Status |
|---|---|---|---|
| `GB-C01` | Broker-neutral DTOs, 27-field `SymbolSpecDTO`, `BrokerCapabilityProfile`, deterministic SHA-256, `validate_profile_binding` | `core/broker/models.py`, `test_phase2_mt5_and_discovery.py` | `PASS` |
| `GB-C02` | Exact `Decimal` MT5 parsing (rejects `bool`, `NaN`, `Inf`, empty/non-numeric strings) | `core/broker/models.py`, `test_phase2_mt5_and_discovery.py` | `PASS` |
| `GB-C03` | Frozen 15-call read-only MT5 allowlist, lazy SDK import, zero dynamic `getattr` dispatcher, `SIMULATED` provenance tag | `infrastructure/mt5/adapter.py`, `discovery.py`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C04` | `IFC-07` `uint32 BE` framing, 1 MiB pre-alloc cap, 17-message allowlist, canonical JSON, decimal-string check, HMAC-SHA256 | `core/broker/ifc07.py`, `contracts/fixtures/ifc07_protocol_vectors.json` | `PASS` |
| `GB-C05` | Replay, `session_epoch`, sequence gap, nonce reuse, clock skew (`±30s`), idle timeout, session TTL (`ERR_SESSION_EXPIRED`), bad challenge (`ERR_AUTH_FAILED`), lockout | `tests/unit/test_phase2_ifc07_and_parity.py` | `PASS` |
| `GB-C06` | Read-only application service & 10 strict `GET`-only FastAPI routes (fail-closed `503`/`400`) | `apps/application/read_only_mt5_service.py`, `apps/api/mt5_routes.py`, `apps/api/main.py` | `PASS` |
| `GB-C07` | Non-Windows DPAPI fail-closed behavior (zero plaintext fallback, min 32-byte key check) | `infrastructure/security/dpapi.py`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C08` | Windows deployment scripts (`check_prerequisites.ps1`, `start_readonly_api.ps1`, `stop_readonly_api.ps1`, `health_check.ps1`, `verify_readonly_integration.ps1`) PS 5.1 static safety, PID ownership, ACL, fail-closed env, invariant check | `deploy/windows/*.ps1`, `test_phase2_security_guards.py` | `PASS` |
| `GB-C09` | 15-check harness covers `PASS`, `STALE`, `INVALID` (fail-closed step 8), `symbol_spec` capture, redacted `profile_summary`, binding mismatch `FAIL`, missing account `FAIL`, incomplete spec `WARN`, login redaction (`***<last3>`) | `deploy/windows/verify_mt5_readonly.py`, `test_phase2_verify_harness.py` | `PASS` |
| `GB-C10` | MQL5 static zero-execution scan & contract constant/allowlist/error-code parity + standalone MT5 on-terminal parity script (`AFTS_IFC07_Parity_Test.mq5`, uncompiled on Linux) | `mql5/`, `test_phase2_ifc07_and_parity.py` | `PASS` |
| `GB-C11` | Unified qualification JSON schema, offline report validator (`validate_qualification_report.py`), + Persian operational & troubleshooting guide | `deploy/windows/qualification_report_schema.json`, `deploy/windows/validate_qualification_report.py`, `FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md` | `PASS` |
| `GB-C12` | Architecture import-boundary AST guards & cycle detection (`D.5` / `ADR-0009`) | `tests/unit/test_arch_boundaries.py` | `PASS` |

---

## 2. Automated CI Verification (GitHub Actions Run #16 — `e063bbda`)

| ID | Check | Evidence | Status |
|---|---|---|---|
| `GB-CI01` | Ruff (`core database apps infrastructure deploy tests`) | Run #16 `51865979531` *(new edits in this cycle await next CI run)* | `PASS` |
| `GB-CI02` | Mypy strict (`core database apps infrastructure deploy`) | Run #16 `51865979531` *(new edits in this cycle await next CI run)* | `PASS` |
| `GB-CI03` | PostgreSQL 16 + Alembic `upgrade / downgrade / upgrade` | Run #16 `51865979531` | `PASS` |
| `GB-CI04` | Pytest suite (incl. FastAPI `TestClient` HTTP tests) | Run #16 `51865979531` | `PASS` |
| `GB-CI05` | `unittest` normal & optimized (`-O`) | Run #16 + local container execution (`PASS` — latest run reported in cycle summary) | `PASS` |
| `GB-CI06` | `pip-audit` dependency security audit | Run #16 `51865979531` | `PASS` |
| `GB-CI07` | Frontend (`tsc`, Vitest `85/85`, `vite build`, `npm audit`, asset guard) | Run #16 + local container execution | `PASS` |
| `GB-CI08` | Secret scan (`gitleaks`) | Run #16 `51865979531` | `PASS` |

*Note:* New edits created after Run #16 (`deploy/windows/` hardening, read-only `/v1/qualification/*` endpoints, login masking in `read_only_mt5_service.py`, Persian RTL Phase 2 Operational Dashboard, tests, docs) must trigger a subsequent GitHub Actions run to confirm continued green CI before Gate B closure. Canonical Gate B counts remain `22 PASS / 0 FAIL / 7 NOT_VERIFIED / 7 BLOCKED / 2 NOT_APPLICABLE` (`Gate B = BLOCKED`).

---

## 3. Windows Host Verification (Requires Owner Windows x64 Machine)

| ID | Requirement | Entry Point | Status |
|---|---|---|---|
| `GB-W01` | PowerShell 5.1 runtime parse & execution of preflight (`check_prerequisites.ps1`) | `verify_readonly_integration.ps1 -VerifyApi` | `NOT_VERIFIED` |
| `GB-W02` | Windows x64 + Python 3.11+ 64-bit + `MetaTrader5` package installation | `check_prerequisites.ps1` | `NOT_VERIFIED` |
| `GB-W03` | Windows DPAPI `CryptProtectData` / `CryptUnprotectData` round-trip under service account | Windows host Python check | `NOT_VERIFIED` |
| `GB-W04` | Windows `start_readonly_api.ps1` (`127.0.0.1`, `workers=1`, ACLs), `health_check.ps1`, `stop_readonly_api.ps1` (PID ownership) | `verify_readonly_integration.ps1 -VerifyApi` | `NOT_VERIFIED` |
| `GB-W05` | Windows Time sync (`w32tm /query /status`) within `IFC-07` `±30s` clock-skew window | `check_prerequisites.ps1` | `NOT_VERIFIED` |
| `GB-W06` | MetaEditor compilation of `AFTS_ReadOnly_Telemetry_EA.mq5` & `AFTS_IFC07_ReadOnly.mqh` (0 errors, 0 warnings) | Windows MetaEditor CLI/GUI | `NOT_VERIFIED` |
| `GB-W07` | MQL5 live TCP loopback socket loop + HMAC-SHA256 + `epoch`/`sequence` replay parity against `ifc07_protocol_vectors.json` | Windows MT5 + Python peer test | `NOT_VERIFIED` |

---

## 4. Real `Forexer` MT5 Verification (External Broker Dependency)

| ID | Requirement | Status |
|---|---|---|
| `GB-F01` | Real `Forexer` terminal discovery (`terminal64.exe` & data folder) | `BLOCKED` |
| `GB-F02` | Confirmed `broker_server`, redacted `account_login`, `account_currency`, `leverage`, account type (`DEMO`) | `BLOCKED` |
| `GB-F03` | Complete real 27-field `BrokerCapabilityProfile` (`contract_size`, `tick_size`, `tick_value`, `volume_min/max/step`, `calculation_mode`, costs) | `BLOCKED` |
| `GB-F04` | Live quote freshness (`FRESH`), spread/validity check, deterministic `content_sha256` reproducibility | `BLOCKED` |
| `GB-F05` | Exact account/server/terminal binding match with zero `PROFILE_BINDING_MISMATCH` | `BLOCKED` |
| `GB-F06` | Verification that zero orders/positions can be mutated in read-only mode (`Algo Trading OFF`) | `BLOCKED` |

---

## 5. Operational / Security Qualification

| ID | Requirement | Status |
|---|---|---|
| `GB-O01` | Zero secrets/credentials in repo, `.env.template`, logs, or verification JSON (`***<last3>` redaction) | `PASS` |
| `GB-O02` | All 5 immutable safety invariants enforced across Python, API, IFC-07, MQL5, and PowerShell | `PASS` |
| `GB-O03` | Consolidated redacted `qualification_report_<timestamp>.json` produced on real Windows host & reviewed | `BLOCKED` |
| `GB-O04` | Order execution / Demo trading / Live trading / Phase 3–4 subsystems | `NOT_APPLICABLE` *(strictly out of scope / `NOT_AUTHORIZED`)* |
| `GB-O05` | Repository visibility (`PUBLIC` until final project completion per owner directive) | `NOT_APPLICABLE` *(not a Gate B defect; branch protection tracked separately in `ARR-010`/`OWN-005`)* |
