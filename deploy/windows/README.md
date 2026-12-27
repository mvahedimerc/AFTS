# AFTS Phase 2 — Windows Read-Only Deployment, Qualification Runbook & MetaEditor Guide

**Safety Invariants (Immutable):** `TRADING_AUTHORIZED = false` · `EXECUTION_ENABLED = false` · `PHASE_4_EXECUTION = NOT_AUTHORIZED` · `DEMO_ORDER_PERMISSION = false` · `LIVE_ORDER_PERMISSION = false`.  
**Authoritative Operational Environment (Owner-Confirmed):**
- **OS / Shell:** Windows 10 x64, PowerShell 5.1, Repo: `D:\WRK\AFTS`
- **Python / Venv:** Python `3.13.2` x64 at `%LOCALAPPDATA%\AFTS\venv\Scripts\python.exe`, `MetaTrader5` `5.0.6231`
- **Broker / Server / Type:** `IFC Markets` (`broker_id=ifc_markets`), `IFCMarkets-Demo`, `DEMO`
- **Terminal:** `C:\Program Files\IFC Markets MT5\terminal64.exe`
- **Verified So Far:** Real read-only MT5 connection OK, 612 symbols read, EURUSD 27-field spec complete, broker capability profile complete, account-terminal binding validated.
- **Current Blocker on Quote Check:** Genuine `STALE` quote (last EURUSD tick `2026-12-24 18:59:59 UTC`, checked Sunday `2026-12-27`). **Do NOT relax freshness thresholds.**

---

## 1. Authoritative Ordered Windows Runbook (PowerShell 5.1 Single-Line Commands Only)

Run each line individually inside `D:\WRK\AFTS` with MT5 open, manually signed into `IFCMarkets-Demo`, and **Algo Trading / AutoTrading OFF**. Replace `<YOUR_DEMO_LOGIN>` locally; never paste credentials into chat or commit them.

1. **Environment Preflight (OS, Python, deps, ACLs, clock sync, terminal & MetaEditor discovery):**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\check_prerequisites.ps1 -TerminalPath "C:\Program Files\IFC Markets MT5\terminal64.exe" -PythonExe "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe"
   ```
2. **Read-Only MT5 Verification (15 checks, exports redacted JSON; re-run during open market to clear `STALE`):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.verify_mt5_readonly --terminal-path "C:\Program Files\IFC Markets MT5\terminal64.exe" --broker-id ifc_markets --expected-server IFCMarkets-Demo --expected-login <YOUR_DEMO_LOGIN> --terminal-id WIN-TERM-01 --symbol EURUSD --output "$env:LOCALAPPDATA\AFTS\reports\mt5_readonly_verification_latest.json"
   ```
3. **Unified Qualification + Loopback API Check (`127.0.0.1`, `workers=1`, auto-stops temp API):**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\verify_readonly_integration.ps1 -TerminalPath "C:\Program Files\IFC Markets MT5\terminal64.exe" -BrokerId ifc_markets -ExpectedServer IFCMarkets-Demo -ExpectedLogin <YOUR_DEMO_LOGIN> -TerminalId WIN-TERM-01 -Symbol EURUSD -PythonExe "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -VerifyApi
   ```
4. **Offline Redacted Qualification Report Validation (6-status Gate B check, verifies zero login leak):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.validate_qualification_report --qual-report (Get-ChildItem "$env:LOCALAPPDATA\AFTS\reports\qualification_report_*.json" | Sort-Object Name -Descending | Select-Object -First 1).FullName --mt5-report "$env:LOCALAPPDATA\AFTS\reports\mt5_readonly_verification_latest.json" --forbidden-login <YOUR_DEMO_LOGIN>
   ```
5. **Windows DPAPI Protection & Recovery Round-Trip (ephemeral non-secret test bytes only):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -c "import os; from infrastructure.security.dpapi import is_dpapi_available, dpapi_protect, dpapi_unprotect; assert is_dpapi_available(); raw=os.urandom(32); ct=dpapi_protect(raw); assert dpapi_unprotect(ct)==raw; print('DPAPI_ROUNDTRIP_PASS')"
   ```
6. **MetaEditor Discovery (checks broker-branded and standard folders without guessing):**
   ```powershell
   Get-ChildItem -Path $env:ProgramFiles, ${env:ProgramFiles(x86)}, (Join-Path $env:LOCALAPPDATA "Programs") -Filter "metaeditor64.exe" -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName
   ```
7. **Copy & Compile MQL5 Read-Only EA + IFC-07 Parity Script (replace `<DATA_DIR>` from MT5 `File -> Open Data Folder`):**
   ```powershell
   Copy-Item -Path .\mql5\Include\AFTS_IFC07_ReadOnly.mqh -Destination "<DATA_DIR>\MQL5\Include\AFTS_IFC07_ReadOnly.mqh" -Force; Copy-Item -Path .\mql5\Scripts\AFTS_IFC07_Parity_Test.mq5 -Destination "<DATA_DIR>\MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5" -Force; Copy-Item -Path .\mql5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5 -Destination "<DATA_DIR>\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5" -Force
   ```
   ```powershell
   & "C:\Program Files\IFC Markets MT5\metaeditor64.exe" /compile:"<DATA_DIR>\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5" /log:"$env:LOCALAPPDATA\AFTS\logs\metaeditor_ea_compile.log"
   ```
   ```powershell
   & "C:\Program Files\IFC Markets MT5\metaeditor64.exe" /compile:"<DATA_DIR>\MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5" /log:"$env:LOCALAPPDATA\AFTS\logs\metaeditor_parity_compile.log"
   ```
   ```powershell
   Get-Content -Path "$env:LOCALAPPDATA\AFTS\logs\metaeditor_ea_compile.log", "$env:LOCALAPPDATA\AFTS\logs\metaeditor_parity_compile.log" -Tail 20
   ```
8. **EA & Parity Runtime Check (manual in MT5 UI with `Algo Trading OFF`):**
   - Attach `AFTS_IFC07_Parity_Test` to any chart; inspect the MT5 **Experts** tab and confirm `fail=0`.
   - Confirm `AFTS_ReadOnly_Telemetry_EA` compiles with **0 errors, 0 warnings** and contains zero trade APIs.
9. **Gate B Final Evaluation:** Re-run Steps 2, 3, and 4 during **open FX market hours** so step 14 reports `FRESH` (`PASS`). Gate B remains `BLOCKED` until all Windows, DPAPI, time sync, MetaEditor, MQL5 parity, and open-market quote checks produce real `PASS` evidence.

---

## 2. Running the Local Read-Only API Manually (`127.0.0.1`, `workers=1`)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\start_readonly_api.ps1 -EnvFile "$env:LOCALAPPDATA\AFTS\readonly.env" -PythonExe "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe"
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\health_check.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\stop_readonly_api.ps1
```

*Hard guard:* Both `Settings` validation and `start_readonly_api.ps1` reject non-loopback hosts (`0.0.0.0`, `::`, LAN IPs) and reject `AFTS_TRADING_ENABLED=true` / `AFTS_ALLOW_LIVE_MODE=true`.

---

## 3. MetaEditor MQL5 Acceptance Checklist (`NOT_VERIFIED` Until Run on Windows)

- [ ] `#include <AFTS_IFC07_ReadOnly.mqh>` resolves cleanly.
- [ ] `OnInit` fails closed when `InpExpectedAccountLogin` / `InpExpectedBrokerServer` are empty or mismatched.
- [ ] `OnDeinit` calls `EventKillTimer()`.
- [ ] `OnTimer` performs non-blocking health/binding checks only; `OnTick` is empty (zero waits).
- [ ] `AftsEncodeFrameHeader` / `AftsDecodeFrameHeader` enforce 4-byte `uint32 BE` and `1,048,576`-byte cap prior to allocation.
- [ ] `AftsConstantTimeEquals` performs full-length XOR comparison.
- [ ] `AftsIsAllowedReadOnlyMessageType` allows **only** the exact 17 read-only message types.
- [ ] `AftsVerifyAccountServerBinding` validates `ACCOUNT_LOGIN` + `ACCOUNT_SERVER`.
- [ ] Zero trade APIs (`OrderSend`, `OrderCheck`, `CTrade`, `PositionClose`, `PositionModify`, `OrderDelete`).
- [ ] Live TCP socket loop + HMAC-SHA256 + `sequence`/`epoch` replay validation against `contracts/fixtures/ifc07_protocol_vectors.json` remain `NOT_VERIFIED` until run on Windows.

---

## 4. Log Location, Redaction & Troubleshooting

- **Logs:** `%LOCALAPPDATA%\AFTS\logs\afts_api_stdout.log`, `afts_api_stderr.log`, `metaeditor_*.log`.
- **Reports:** `%LOCALAPPDATA%\AFTS\reports\*.json`.
- **PID File:** `%LOCALAPPDATA%\AFTS\run\afts_readonly_api.pid`.
- **Redaction Rules:** Never log passwords, investor passwords, DPAPI ciphertext/keys, HMAC keys, full account logins, or auth tokens. `verify_mt5_readonly.py`, `discovery.py:to_dict()`, and `read_only_qualification_service.py` mask account logins to `***<last3>`.

| Symptom | Cause | Action |
|---|---|---|
| `data_freshness_validated WARN` (`STALE`) | Market closed (e.g., weekend UTC) or unsubscribed symbol | Re-verify during open FX market; **never** relax `AFTS_QUOTE_MAX_AGE_SECONDS`. |
| `data_freshness_validated FAIL` (`INVALID`) | Inverted or malformed quote (`ask < bid` or `<= 0`) | Fail-closed; inspect broker feed integrity before continuing. |
| `metaeditor_binary WARN` (`NOT_VERIFIED`) | `metaeditor64.exe` not in probed folder | Run Step 6 discovery command and pass confirmed path. |
| `PROFILE_BINDING_MISMATCH` | Terminal account/server != expected binding | Confirm `IFCMarkets-Demo` and exact Demo login; never override blindly. |
| `HTTP 503 NOT_CONFIGURED` | Default safe startup (no MT5 bound) | Expected until read-only verification/adapter wiring is run on Windows. |
| `DPAPI_UNAVAILABLE` | Running on Linux or non-Windows host | DPAPI runs only on Windows; no plaintext fallback exists by design. |
