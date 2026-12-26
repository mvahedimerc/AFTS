# AFTS Phase 2 — Windows Deployment & Read-Only Implementation Report

**Status:** `IMPLEMENTED (STRICT READ-ONLY)` — **CI Run #16 (`51865979531`, `e063bbda`): `PASS`** · **Real Windows / `Forexer` MT5 / MQL5 Compiler: `NOT_VERIFIED`**  
**Gate B Status:** **`BLOCKED`** — Single consolidated status matrix: `docs/phases/Phase-02_Gate_B_Qualification_Matrix.md`  
**Windows Qualification Bundle:** `deploy/windows/verify_readonly_integration.ps1` (unified entry point), `deploy/windows/qualification_report_schema.json`, `deploy/windows/FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md`.  
**Non-Negotiable Safety Invariants:** `TRADING_AUTHORIZED = false`, `EXECUTION_ENABLED = false`, `PHASE_4_EXECUTION = NOT_AUTHORIZED`, `DEMO_ORDER_PERMISSION = false`, `LIVE_ORDER_PERMISSION = false`.

---

## 1. Delivered Phase 2 Scope (`P2-A` through `P2-H`)

| Workstream | Delivered Artifacts | Status |
|---|---|---|
| `P2-A` Baseline | Preserved Batch 1 & `B2.0`; reconciled `B2.0` docs with reported Run #11 (`51853306564`, `627c6878b53b1ecc49571f1d4e176d674832a4b7`); relocated prompt asset (`ARR-014`) | Local complete (`Git`/`CI` `NOT VERIFIED`) |
| `P2-B` Discovery | `infrastructure/mt5/discovery.py` — OS/arch, Python/arch, explicit `terminal_path`, data dir, process probe hook, lazy `MetaTrader5` package probe, terminal/account/server/build status, zero hardcoded paths or passwords | Implemented & simulated unit-tested |
| `P2-C` MT5 Adapter | `infrastructure/mt5/adapter.py` — implements `MT5ReadOnlyPort`, frozen 15-call `ALLOWED_MT5_READ_OPERATIONS` allowlist, zero execution methods, zero generic `getattr` dispatcher, lazy `importlib.import_module("MetaTrader5")`, exact `Decimal` parsing, `SIMULATED` provenance tag for test doubles | Implemented & simulated unit-tested |
| `P2-D` `P1.5` Profile | `core/broker/models.py` — 27-field `SymbolSpecDTO`, `MT5_TO_AFTS_SYMBOL_FIELD_MAP`, `BrokerCapabilityProfile`, deterministic SHA-256 JSON serialization, `compare_broker_profiles`, `validate_profile_binding`, `UNKNOWN`/`None` preservation | Implemented & unit-tested |
| `P2-E` `IFC-07` | `core/broker/ifc07.py` + `infrastructure/security/dpapi.py` — `uint32 BE` framing (1 MiB max pre-alloc check), 17-message allowlist, canonical JSON, decimal-string enforcement, HMAC-SHA256, mutual challenge-response, monotonic epoch/seq/nonce replay defense, clock skew `±30s`, idle/TTL timeouts, lockout after 5 failures, fail-closed Windows DPAPI wrapper | Implemented & unit-tested |
| `P2-F` MQL5 Parity | `contracts/fixtures/ifc07_protocol_vectors.json`, `mql5/Include/AFTS_IFC07_ReadOnly.mqh`, `mql5/Experts/AFTS_ReadOnly_Telemetry_EA.mq5` (`OnTimer()` only, zero `OnTick()` waits, zero trade execution APIs) | Implemented; Python parity tested; **MetaEditor compile `NOT VERIFIED`** |
| `P2-G` Safety Tests | `tests/unit/test_phase2_mt5_and_discovery.py`, `tests/unit/test_phase2_ifc07_and_parity.py`, `tests/unit/test_phase2_security_guards.py`, extended `tests/unit/test_arch_boundaries.py` | Executed locally in Linux container |
| `P2-H` Read-Only API & Docs | `apps/application/read_only_mt5_service.py` (with `***<last3>` account login redaction), `apps/api/mt5_routes.py` (`GET`-only, 10 routes), `apps/application/read_only_qualification_service.py`, `apps/api/qualification_routes.py` (`GET`-only, 3 routes: `/v1/qualification/latest`, `/latest/download`, `/gate-b`), mounted in `apps/api/main.py` defaulting to `NOT_CONFIGURED` | Implemented; unit-tested; FastAPI runtime `NOT VERIFIED` in container |
| `P2-I` Operational Dashboard | Persian RTL read-only dashboard (`src/components/dashboard/`, `src/types/aftsApi.ts`, `src/lib/aftsApiClient.ts`, `src/lib/formatters.ts`, `src/data/gateBMatrix.ts`) connected to actual `GET` endpoints (zero mock data, zero execution controls; Phase 1 Workbench preserved). Distinct from final Phase 6 UI. | Implemented; Vitest SSR + client tested |

---

## 2. Authoritative 27-Field MT5 → AFTS `SymbolSpecDTO` Mapping

All numeric values convert via `parse_exact_mt5_decimal`; missing/unavailable values remain `None` (`UNKNOWN`) and cause `BrokerCapabilityProfile.is_complete() == False`.

| MT5 `SymbolInfo` Field | AFTS `SymbolSpecDTO` Field |
|---|---|
| `name` | `symbol` |
| `currency_base` / `currency_quote` / `currency_profit` / `currency_margin` | `base_currency` / `quote_currency` / `profit_currency` / `margin_currency` |
| `digits` / `point` | `digits` / `point` |
| `trade_tick_size` / `trade_tick_value` / `trade_contract_size` | `trade_tick_size` / `trade_tick_value` / `contract_size` |
| `volume_min` / `volume_max` / `volume_step` / `volume_limit` | `volume_min` / `volume_max` / `volume_step` / `volume_limit` |
| `trade_stops_level` / `trade_freeze_level` | `stops_level` / `freeze_level` |
| `trade_mode` / `trade_calc_mode` / `trade_exemode` | `trade_mode` / `calculation_mode` / `execution_mode` |
| `filling_mode` / `expiration_mode` | `filling_mode` / `expiration_mode` |
| `swap_mode` / `swap_long` / `swap_short` | `swap_mode` / `swap_long` / `swap_short` |
| `margin_initial` / `margin_maintenance` | `margin_initial` / `margin_maintenance` |
| `order_mode` | `allowed_order_types` |

---

## 3. Reconciled Broker Identity Status (`NOT_CONFIGURED` Live Fields)

- **Intended target broker (per owner directive):** **`Forexer`** (unverified — do **not** fabricate specs or assume connectivity).
- **Superseded historical reference:** Older specification docs (`v1.1`, Phase 0 audit) mentioned **`IFC Markets Demo`**. **Do NOT connect to IFC Markets** based on historical docs.
- **Live fields currently `NOT_CONFIGURED`:** `broker_server`, `account_login`, `account_currency`, `leverage`, symbol specifications, and contract sizes. All remain strictly `NOT_CONFIGURED` / `UNKNOWN` until read from the owner's real Windows MT5 terminal via `deploy/windows/verify_mt5_readonly.py`.
- **Adapter design:** Remains strictly **broker-neutral** so any authorized broker can be configured through environment/config without code changes.

---

## 4. Windows Read-Only Deployment Procedure (No Trading Execution)

1. **Host & Python:** Windows 10/11 or Windows Server x64 with 64-bit Python `3.11+` matching MT5 64-bit architecture. Install `MetaTrader5` ONLY on the Windows host (`pip install MetaTrader5`).
2. **Loopback Binding (`D.7`):** Bind FastAPI strictly to **`127.0.0.1`** with **single worker (`workers=1`)** and explicit `Host` / CORS allowlist. Never bind `0.0.0.0` and never expose port externally.
3. **DPAPI Secret Provisioning:** Generate a `>= 32`-byte CSPRNG shared key and protect it using `infrastructure.security.dpapi.dpapi_protect()` under the dedicated Windows service user. Never commit keys, never store plaintext fallbacks.
4. **Security Axiom (`ADR-0004`):** `HMAC-SHA256` provides **integrity and authentication ONLY — NOT confidentiality**. Plaintext loopback TCP (`127.0.0.1`) does not defend against same-host malware or privileged local processes; Named Pipe ACL / local mTLS upgrade path remains documented in `AFTS_Security_and_Threat_Model.md`.
5. **MQL5 Verification:** Copy `mql5/Include/AFTS_IFC07_ReadOnly.mqh` and `mql5/Experts/AFTS_ReadOnly_Telemetry_EA.mq5` into the MT5 data directory, compile with **MetaEditor** (zero warnings/errors required), verify zero trade permissions, and run exclusively on the confirmed Demo account. Keep **AutoTrading / Algo Trading disabled** during Phase 2 read-only testing.
6. **Discovery & Capture:** Run `discover_mt5_runtime(terminal_path=...)` and capture the real `BrokerCapabilityProfile` in read-only mode. Store the redacted snapshot (without secrets) and compare against `BrokerIdentity` bindings.

---

## 5. Known Limitations & Out-of-Scope Items

- Linux AI Studio container lacks `.git`, `gh`, `ruff`, `mypy`, `pytest`, `alembic`, `pip-audit`, `gitleaks`, `psql`, `fastapi`, `pydantic`, Windows, MT5 terminal, and MetaEditor (`MQL5` compiler).
- `B2.1` DB migration (`0002`), `B2.2–B2.7`, Phase 3 (`P0/P7/P9`), Phase 4 order execution, strategies/AI/backtesting, and Demo/Live trading remain strictly **out of scope / NOT AUTHORIZED**.
