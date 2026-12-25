# AFTS Phase 2 — Windows Read-Only Deployment, Verification & MetaEditor Guide

**Safety Invariants:** `TRADING_AUTHORIZED = false` · `EXECUTION_ENABLED = false` · `PHASE_4_EXECUTION = NOT_AUTHORIZED` · `DEMO_ORDER_PERMISSION = false` · `LIVE_ORDER_PERMISSION = false`.  
**Execution Status in This Repo:** Windows scripts and harness were **NOT executed on Windows** inside the Linux build container.

---

## 1. Installation Instructions (Windows x64)

1. Install **Python 3.11+ (64-bit)** matching your 64-bit MetaTrader 5 terminal architecture.
2. Clone the repository on your feature branch and create an isolated virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -e ".[dev,mt5-windows]"
   ```
3. Copy `deploy\windows\config.env.template` to a local protected path outside Git (for example `%LOCALAPPDATA%\AFTS\readonly.env`). **Do not** add passwords or API secrets to this file.
4. Keep **Broker/Server/Account** fields as `NOT_CONFIGURED` until confirmed directly from your real MT5 terminal (**intended target per owner directive: `Forexer`**; historical docs referenced `IFC Markets Demo`, do **not** connect automatically to IFC Markets).
5. Open your MT5 terminal manually, verify **Algo Trading / AutoTrading is OFF**, and run:
   ```powershell
   .\deploy\windows\check_prerequisites.ps1 -TerminalPath "C:\Path\To\terminal64.exe"
   ```

---

## 2. Running the Local Read-Only API (`127.0.0.1`, `workers=1`)

```powershell
# Start strictly on loopback 127.0.0.1 with 1 worker
.\deploy\windows\start_readonly_api.ps1 -EnvFile "$env:LOCALAPPDATA\AFTS\readonly.env"

# Verify health and read-only safety invariants
.\deploy\windows\health_check.ps1

# Graceful shutdown (never touches MT5 terminal)
.\deploy\windows\stop_readonly_api.ps1
```

*Hard guard:* Both `Settings` validation and `start_readonly_api.ps1` reject non-loopback hosts (`0.0.0.0`, `::`, LAN IPs) and reject `AFTS_TRADING_ENABLED=true` / `AFTS_ALLOW_LIVE_MODE=true`.

---

## 3. Guided Real MT5 Read-Only Verification & Unified Gate B Qualification

Run the single unified qualification entry point while MT5 is open and manually signed into your confirmed Demo account (`Algo Trading` **OFF**):
```powershell
.\deploy\windows\verify_readonly_integration.ps1 `
  -TerminalPath "C:\Path\To\terminal64.exe" `
  -BrokerId "Forexer" `
  -ExpectedServer "<CONFIRMED_SERVER_NAME>" `
  -ExpectedLogin "<CONFIRMED_DEMO_LOGIN>" `
  -TerminalId "WIN-TERM-01" `
  -Symbol "EURUSD" `
  -VerifyApi
```
This runs preflight checks, executes the 15-check strict READ-ONLY MT5 harness, verifies loopback API safety invariants (starting and cleanly stopping a temporary `127.0.0.1` instance), and writes a consolidated machine-readable report matching `deploy/windows/qualification_report_schema.json` to `%LOCALAPPDATA%\AFTS\reports\qualification_report_<timestamp>.json` (account login masked to last 3 digits; zero passwords/keys).

For the Persian operational and troubleshooting manual, see `deploy/windows/FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md`.

---

## 4. MetaEditor MQL5 Compilation & Contract Checklist (`NOT VERIFIED` on Linux)

1. Open MT5 → `File → Open Data Folder`.
2. Copy files preserving relative structure:
   - `mql5\Include\AFTS_IFC07_ReadOnly.mqh` → `<DataFolder>\MQL5\Include\AFTS_IFC07_ReadOnly.mqh`
   - `mql5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5` → `<DataFolder>\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5`
3. Compile via MetaEditor GUI or CLI:
   ```powershell
   & "C:\Path\To\metaeditor64.exe" `
     /compile:"<DataFolder>\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5" `
     /log:"%LOCALAPPDATA%\AFTS\logs\metaeditor_compile.log"
   Get-Content "$env:LOCALAPPDATA\AFTS\logs\metaeditor_compile.log" -Tail 30
   ```
4. **Acceptance Checklist (0 errors, 0 warnings required):**
   - [ ] `#include <AFTS_IFC07_ReadOnly.mqh>` resolves cleanly.
   - [ ] `OnInit` fails closed when `InpExpectedAccountLogin` / `InpExpectedBrokerServer` are empty or mismatched.
   - [ ] `OnDeinit` calls `EventKillTimer()`.
   - [ ] `OnTimer` performs non-blocking health/binding checks only; `OnTick` is empty (zero waits).
   - [ ] `AftsEncodeFrameHeader` / `AftsDecodeFrameHeader` enforce 4-byte `uint32 BE` and `1,048,576`-byte cap prior to allocation.
   - [ ] `AftsConstantTimeEquals` performs full-length XOR comparison.
   - [ ] `AftsIsAllowedReadOnlyMessageType` allows **only** the exact 17 read-only message types.
   - [ ] `AftsVerifyAccountServerBinding` validates `ACCOUNT_LOGIN` + `ACCOUNT_SERVER`.
   - [ ] Zero trade APIs (`OrderSend`, `OrderCheck`, `CTrade`, `PositionClose`, `PositionModify`, `OrderDelete`).
   - [ ] Note: MQL5 header currently defines the framing/allowlist/binding/error contract constants and helper functions; full live TCP socket loop + HMAC-SHA256 execution + `sequence`/`epoch` replay validation against `contracts/fixtures/ifc07_protocol_vectors.json` remain **`NOT VERIFIED`** until implemented and compiled on Windows.

---

## 5. Log Location & Redaction Rules

- **Logs:** `%LOCALAPPDATA%\AFTS\logs\afts_api_stdout.log` and `afts_api_stderr.log`.
- **Reports:** `%LOCALAPPDATA%\AFTS\reports\*.json`.
- **PID File:** `%LOCALAPPDATA%\AFTS\run\afts_readonly_api.pid`.
- **Redaction Rules:** Never log passwords, investor passwords, DPAPI ciphertext/keys, HMAC keys, full account logins, or auth tokens. Structured logs use `core/logging/structured.py` redaction rules. Verification reports mask logins to `***<last3>`.

---

## 6. Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| `python_x64_311_plus FAIL` | 32-bit or `<3.11` Python | Install 64-bit Python 3.11+ and recreate `.venv`. |
| `python_mt5_package WARN` | Windows extra not installed | Run `pip install -e ".[mt5-windows]"`. |
| `HTTP 503 NOT_CONFIGURED` on `/v1/mt5/*` | Default safe startup (no MT5 bound) | Expected until read-only verification/adapter wiring is run on Windows. |
| `HTTP 503 DATA_STALE` | Quote older than `AFTS_QUOTE_MAX_AGE_SECONDS` | Market closed, symbol not subscribed in Market Watch, or stale terminal clock. |
| `PROFILE_BINDING_MISMATCH` | Terminal account/server ≠ expected binding | Confirm exact Demo login/server; never override blindly. |
| `LOOPBACK_ONLY_VIOLATION` | Host set to `0.0.0.0` or LAN IP | Set `AFTS_API_HOST=127.0.0.1`. |
| `DPAPI_UNAVAILABLE` | Running on Linux or non-Windows host | DPAPI runs only on Windows; no plaintext fallback exists by design. |
| MetaEditor include not found | Header copied to wrong folder | Place in `<DataFolder>\MQL5\Include\AFTS_IFC07_ReadOnly.mqh`. |
