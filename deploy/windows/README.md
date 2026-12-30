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

Run each line individually inside `D:\WRK\AFTS` with MT5 open, manually signed into `IFCMarkets-Demo`, and **Algo Trading / AutoTrading OFF**. **Never** pass your raw account login on the command line or paste credentials into chat.

1. **Create Optional Hash-Only Account Binding File (hidden prompt, zero raw login stored or passed on CLI):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.qualification_evidence hash-login --broker-id ifc_markets --expected-server IFCMarkets-Demo --output "$env:LOCALAPPDATA\AFTS\evidence\account_binding.sha256"
   ```
2. **Generate Sealed Windows DPAPI Round-Trip Evidence (ephemeral random bytes only):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.qualification_evidence dpapi-check --output "$env:LOCALAPPDATA\AFTS\evidence\dpapi_roundtrip_latest.json"
   ```
3. **Generate Sealed MetaEditor Compile Evidence (requires real compile logs and `.ex5` outputs):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.qualification_evidence compile-check --ea-source "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5" --ea-log "$env:LOCALAPPDATA\AFTS\logs\metaeditor_ea_compile.log" --ea-ex5 "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.ex5" --parity-source "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623\MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5" --parity-log "$env:LOCALAPPDATA\AFTS\logs\metaeditor_parity_compile.log" --parity-ex5 "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623\MQL5\Scripts\AFTS_IFC07_Parity_Test.ex5" --output "$env:LOCALAPPDATA\AFTS\evidence\metaeditor_compile_latest.json"
   ```
4. **Ingest Real MQL5 Parity Log from MT5 Experts Tab (`<LATEST_EXPERTS_LOG>`):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.qualification_evidence parity-check --log "<LATEST_EXPERTS_LOG>" --source "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623\MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5" --output "$env:LOCALAPPDATA\AFTS\evidence\mql5_parity_latest.json"
   ```
5. **Verify Windows Time Sync Status (elevated PowerShell if service is stopped):**
   ```powershell
   w32tm /query /status
   ```
6. **Unified Qualification Run + Loopback API Lifecycle (`127.0.0.1`, `workers=1`, HTTP `405` GET-only probes, auto-stops temp API, zero raw login on CLI):**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\windows\verify_readonly_integration.ps1 -TerminalPath "C:\Program Files\IFC Markets MT5\terminal64.exe" -DataDir "C:\Users\Administrator\AppData\Roaming\MetaQuotes\Terminal\03EFA09D725A1F639868556764D11623" -BrokerId ifc_markets -ExpectedServer IFCMarkets-Demo -BindingFile "$env:LOCALAPPDATA\AFTS\evidence\account_binding.sha256" -TerminalId WIN-TERM-01 -Symbol EURUSD -PythonExe "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -DpapiEvidencePath "$env:LOCALAPPDATA\AFTS\evidence\dpapi_roundtrip_latest.json" -CompileEvidencePath "$env:LOCALAPPDATA\AFTS\evidence\metaeditor_compile_latest.json" -ParityEvidencePath "$env:LOCALAPPDATA\AFTS\evidence\mql5_parity_latest.json" -VerifyApi
   ```
7. **Offline Redacted Qualification Report Validation (6-status Gate B check; optional env var `AFTS_FORBIDDEN_LOGIN` checked without CLI arg):**
   ```powershell
   & "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -m deploy.windows.validate_qualification_report --qual-report (Get-ChildItem "$env:LOCALAPPDATA\AFTS\reports\qualification_report_*.json" | Sort-Object Name -Descending | Select-Object -First 1).FullName --mt5-report (Get-ChildItem "$env:LOCALAPPDATA\AFTS\reports\mt5_readonly_verification_*.json" | Sort-Object Name -Descending | Select-Object -First 1).FullName
   ```
8. **Gate B Final Evaluation:** Re-run Steps 6 and 7 during **open FX market hours** so step 14 reports `FRESH` (`PASS`). Gate B remains `BLOCKED` until all Windows, ACL, time sync, DPAPI, MetaEditor, MQL5 parity, API lifecycle, and open-market quote checks produce real validated `PASS` evidence.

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
