# راهنمای عملیاتی و عیب‌یابی Phase 2 (Windows — فقط خواندنی)

**وضعیت مجوز:** `READ_ONLY` مطلق  
**Invariantهای تغییرناپذیر:**
- `TRADING_AUTHORIZED = false`
- `EXECUTION_ENABLED = false`
- `PHASE_4_EXECUTION = NOT_AUTHORIZED`
- `DEMO_ORDER_PERMISSION = false`
- `LIVE_ORDER_PERMISSION = false`

**بروکر عملیاتی تأییدشده روی Windows:** `IFC Markets` (`broker_id=ifc_markets`، سرور `IFCMarkets-Demo`، حساب `DEMO`، مسیر ترمینال `C:\Program Files\IFC Markets MT5\terminal64.exe`). هیچ رمز عبوری در مخزن یا فایل `.env` ذخیره نمی‌شود.

---

## ۱. حداقل کارهای دستی مورد نیاز مالک (فقط ۳ گام)

1. **ترمینال MetaTrader 5** را روی Windows x64 باز کنید، به حساب Demo بروکر **IFC Markets** (`IFCMarkets-Demo`) به‌صورت دستی وارد شوید و مطمئن شوید گزینه **Algo Trading / AutoTrading خاموش (OFF)** است. *(هیچ رمز عبوری در کد، چت یا فایل `.env` قرار ندهید.)*
2. **یک فرمان واحد ارزیابی (Qualification Entry Point)** را در PowerShell 5.1 داخل `D:\WRK\AFTS` اجرا کنید *(تک‌خطی)*:
   ```powershell
   .\deploy\windows\verify_readonly_integration.ps1 -TerminalPath "C:\Program Files\IFC Markets MT5\terminal64.exe" -BrokerId "ifc_markets" -ExpectedServer "IFCMarkets-Demo" -BindingFile "$env:LOCALAPPDATA\AFTS\evidence\account_binding.sha256" -TerminalId "WIN-TERM-01" -Symbol "EURUSD" -PythonExe "$env:LOCALAPPDATA\AFTS\venv\Scripts\python.exe" -VerifyApi
   ```
3. فایل گزارش خروجی ذخیره‌شده در مسیر زیر را بررسی کنید (شماره حساب به‌صورت `***<last3>` سانسور شده و هیچ رمزی ذخیره نمی‌شود):
   ```text
   %LOCALAPPDATA%\AFTS\reports\qualification_report_<timestamp>.json
   ```

*(این اسکریپت به‌صورت خودکار Preflight، آزمون ۱۵مرحله‌ای خواندن MT5، اجرای موقت و ایمن API فقط روی `127.0.0.1`، کنترل ۵ ثابت ایمنی، و توقف خودکار API موقت را انجام می‌دهد.)*

---

## ۲. کامپایل MQL5 در MetaEditor (برای تکمیل Gate B)

1. در MT5 مسیر `File → Open Data Folder` را باز کنید.
2. دو فایل زیر را با حفظ ساختار پوشه کپی کنید:
   - `mql5\Include\AFTS_IFC07_ReadOnly.mqh` → `<DataFolder>\MQL5\Include\AFTS_IFC07_ReadOnly.mqh`
   - `mql5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5` → `<DataFolder>\MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5`
3. در MetaEditor کامپایل کنید و مطمئن شوید نتیجه **۰ خطا و ۰ هشدار** است. لاگ کامپایل را در `%LOCALAPPDATA%\AFTS\logs\metaeditor_compile.log` نگه دارید.

---

## ۳. راهنمای عیب‌یابی سریع (Troubleshooting)

| نشانه / خطا | علت محتمل | راه‌حل |
|---|---|---|
| `os_windows_x64 FAIL` | اجرا روی سیستم غیر Windows یا ۳۲بیتی | اسکریپت را فقط روی Windows 10/11 یا Server 64-bit اجرا کنید. |
| `python_x64_311_plus FAIL` | Python قدیمی‌تر از 3.11 یا 32-bit | Python 3.11+ ۶۴بیتی نصب کرده و `.venv` را بازسازی کنید. |
| `python_mt5_package WARN` | پکیج `MetaTrader5` نصب نیست | در محیط مجازی Windows دستور `pip install -e ".[mt5-windows]"` را اجرا کنید. |
| `readonly_safety_invariants FAIL` | متغیر محیطی سیستم مقدار ناامن دارد | متغیرهای `AFTS_TRADING_ENABLED` و `AFTS_ALLOW_LIVE_MODE` را روی `false` و `AFTS_API_HOST` را روی `127.0.0.1` بگذارید. |
| `PID_OWNERSHIP_MISMATCH` | فایل PID به یک فرایند غیر-AFTS اشاره دارد | `stop_readonly_api.ps1` عمداً فرایند را نمی‌بندد. فایل `%LOCALAPPDATA%\AFTS\run\afts_readonly_api.pid` را بررسی کنید. |
| `PID_OWNERSHIP_UNVERIFIED` | دسترسی به `Win32_Process` مسدود است | اسکریپت را با کاربر دارنده فرایند API اجرا کنید. |
| `PROFILE_BINDING_MISMATCH` | سرور یا شماره حساب ترمینال با مقدار ورودی همخوان نیست | سرور و لاگین دقیق حساب Demo داخل MT5 را بررسی کنید؛ هرگز این کنترل را دور نزنید. |
| `HTTP 503 NOT_CONFIGURED` | رفتار پیش‌فرض Fail-Closed بدون اتصال واقعی MT5 | در حالت استارت بدون تنظیمات طبیعی است. |
| `HTTP 503 DATA_STALE` | آخرین تیک قدیمی‌تر از `AFTS_QUOTE_MAX_AGE_SECONDS` است | بازار بسته است، نماد در Market Watch فعال نیست، یا ساعت سیستم اختلاف دارد. |
| `windows_clock_sync WARN` | سرویس زمان Windows همگام نیست | در Settings → Time & Language گزینه Sync now را بزنید (پنجره `IFC-07` برابر `±30s` است). |
| `DPAPI_UNAVAILABLE` | اجرا روی لینوکس/غیرویندوز | رفتار مورد انتظار Fail-Closed است؛ هیچ ذخیره ساده (plaintext) وجود ندارد. |
| `LOOPBACK_ONLY_VIOLATION` | مقدار `Host` روی `0.0.0.0` یا IP شبکه تنظیم شده | فقط `127.0.0.1`، `localhost` یا `::1` مجاز است. |
| خطای `#include` در MetaEditor | فایل هدر در پوشه اشتباه قرار گرفته | هدر باید دقیقاً در `<DataFolder>\MQL5\Include\` باشد. |

---

## ۴. مسیر لاگ‌ها و گزارش‌ها

- **گزارش تجمیعی Gate B:** `%LOCALAPPDATA%\AFTS\reports\qualification_report_*.json`
- **گزارش Preflight:** `%LOCALAPPDATA%\AFTS\reports\prereq_*.json`
- **گزارش ۱۵گانه MT5:** `%LOCALAPPDATA%\AFTS\reports\mt5_readonly_verification_*.json`
- **لاگ‌های API:** `%LOCALAPPDATA%\AFTS\logs\afts_api_stdout.log` و `afts_api_stderr.log`
- **فایل PID:** `%LOCALAPPDATA%\AFTS\run\afts_readonly_api.pid`
