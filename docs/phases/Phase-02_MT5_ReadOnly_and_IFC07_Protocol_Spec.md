# Phase 2 — مشخصات کامل اتصال Read-Only به MT5، مدل تهدید `IFC-07` و `P1.5`

**نسخه سند:** 1.1 (بازبینی‌شده — `ADR-0004`)
**وضعیت:** سند طراحی مرجع — اجرا نشده (نیازمند **Windows + MT5 Demo** پس از عبور از Phase 1).
**قانون مطلق:** در این فاز **هیچ سفارش واقعی یا آزمایشی ارسال نمی‌شود.**

> **هشدار امنیتی:** `HMAC-SHA256` به‌تنهایی معماری امنیت کامل نیست. ادعای امنیت رمزنگاری فقط پس از تکمیل Threat Model زیر **و** عبور از Cross-Language Contract Tests بین Python و MQL5 مجاز است.

---

## 1. مشخصات کامل امنیت و Threat Model پروتکل `IFC-07` (`Sec 2.4`)

| مؤلفه امنیتی | الزام قطعی معماری |
|---|---|
| **1. Secret Provisioning** | تولید کلید با CSPRNG (حداقل 256 بیت) خارج از مخزن کد و حین استقرار محلی؛ ممنوعیت مطلق ذخیره در Git، Frontend، `.env` کامیت‌شده یا Log. |
| **2. Windows DPAPI Protection** | رمزنگاری کلید با `CryptProtectData` در حساب کاربری اختصاصی سرویس Windows (کمترین سطح دسترسی) با ACL محدود روی فایل ذخیره‌شده. |
| **3. EA-Side Peer Authentication** | احراز هویت **متقابل (Mutual Challenge-Response)**: هم Python و هم MQL5 EA باید دانش کلید مشترک را روی Nonce تصادفی طرف مقابل اثبات کنند. بدون موفقیت دوطرفه، هیچ فرمانی پذیرفته نمی‌شود. |
| **4. Session Creation & Invalidation** | Handshake صریح (`HELLO → CHALLENGE → AUTH → AUTH_OK`) با TTL محدود نشست؛ ابطال فوری با `CLOSE`، خطای MAC، گسست `seq`، قطع TCP یا تغییر کلید. |
| **5. Nonce Lifecycle** | Nonce 128-بیتی CSPRNG یک‌بارمصرف برای هر Handshake و هر پیام حساس؛ نگهداری کش محدود (bounded) تا پایان نشست و رد فوری تکراری‌ها. |
| **6. Sequence Persistence** | شمارنده دوگانه **`session_epoch` + `sequence`** به‌صورت پایدار (durable) روی دیسک/DB؛ Restart نباید شمارنده را به صفر/بازه قبلی برگرداند. |
| **7. Replay Prevention Across Restarts** | `session_epoch` اکیداً صعودی است؛ پیام‌های متعلق به `epoch` قدیمی یا `seq <= last_accepted_seq` حتی پس از Crash/Restart بلافاصله رد می‌شوند. |
| **8. Timestamp & Clock-Skew Policy** | تمام زمان‌ها `UTC ISO-8601`؛ پنجره پذیرش پیش‌فرض `±30 ثانیه` (قابل تنظیم). پرش ساعت یا اختلاف بیشتر از آستانه → **Fail Closed** و ثبت هشدار `P14`. |
| **9. Request Correlation** | فیلدهای اجباری `message_id`، `correlation_id`، `causation_id` و (برای فرمان‌های تغییر وضعیت) `idempotency_key`. |
| **10. Timeouts** | Handshake: `5s` · Heartbeat/ACK: `2s` · Read-only Query: `5s` · Initial Execution Response (فاز ۴): `10s`. |
| **11. Error Codes استاندارد** | `ERR_AUTH_FAILED`, `ERR_REPLAY`, `ERR_STALE_EPOCH`, `ERR_SEQ_GAP`, `ERR_CLOCK_SKEW`, `ERR_FRAME_TOO_LARGE`, `ERR_SCHEMA_INVALID`, `ERR_READ_ONLY_MODE`, `ERR_UNAUTHORIZED_ACCOUNT`, `ERR_SESSION_EXPIRED`, `ERR_DUPLICATE_IDEMPOTENCY`, `ERR_INTERNAL`. |
| **12. Key Rotation** | چرخش کنترل‌شده با پنجره کوتاه دوکلیدی فقط هنگام چرخش برنامه‌ریزی‌شده (با Audit Event)؛ در ظن به افشا → ابطال فوری تک‌مرحله‌ای و قفل سیستم تا تأیید مالک. |
| **13. Multi-Terminal / Account Isolation** | هر ترمینال MT5 و حساب دارای **پورت محلی، کلید DPAPI، `session_epoch` و نگاشت اجباری `account_login + broker_server`** مجزا است؛ EA هر پیامی را که با `ACCOUNT_LOGIN`/`ACCOUNT_SERVER` خودش نخواند با `ERR_UNAUTHORIZED_ACCOUNT` رد می‌کند. |
| **14. Localhost-Only Binding** | Bind انحصاری روی `127.0.0.1`؛ ممنوعیت `0.0.0.0`؛ راستی‌آزمایی آدرس همتا (peer IP) در هر دو سمت و تأیید قانون Firewall. |
| **15. Sensitive Data Confidentiality** | رمزنگاری at-rest با DPAPI. **محدودیت آشکار:** TCP Loopback ساده در برابر Malware یا کاربر Administrator روی همان میزبان Windows محرمانگی کامل ندارد؛ بنابراین جداسازی حساب کاربری OS، DACL سخت‌گیرانه و (در صورت نیاز) ارتقا به Named Pipe ACL یا mTLS محلی در نقشه راه امنیت ثبت می‌شود. |
| **16. Auth Failure Behavior** | Fail Closed و قطع فوری اتصال؛ Backoff نمایی و محدودیت نرخ (Lockout موقت) پس از N شکست پیاپی؛ صدور هشدار بحرانی `P13/P14`. در رخدادهای مکرر یا ظن دست‌کاری → **قفل سیستم تا تأیید صریح مالک.** |
| **17. Cross-Language Contract Tests** | مجموعه بردارهای تست مشترک (canonical UTF-8 JSON، `4-byte uint32 BE`، سقف `1 MiB`، سریال‌سازی ارقام مالی به‌صورت `string`، HMAC، Nonce/Epoch/Replay و کدهای خطا) باید **هم در Python و هم در MQL5** اجرا و تطبیق داده شوند. |

---

## 2. پیام‌های مجاز Read-Only و کشف قابلیت بروکر (`P1.5`)

- پیام‌های مجاز: `HEARTBEAT`, `GET_ACCOUNT_INFO`, `GET_SYMBOLS`, `GET_SYMBOL_INFO`, `GET_TICK`, `GET_POSITIONS`, `GET_ORDERS`, `GET_HISTORY`.
- تمام پیام‌های اجرایی (`SEND_ORDER`, `MODIFY_POSITION`, `CLOSE_POSITION`, ...) با `ERR_READ_ONLY_MODE` رد می‌شوند.
- `P1.5` مشخصات واقعی حساب و نمادها را مستقیم از MT5 می‌گیرد (`account_currency`, `leverage`, `margin_mode`, `stop_out`, `contract_size`, `tick_size`, `tick_value`, `profit_calculation_mode`, `volume_min/max/step/limit`, `spread`, `execution_mode`, `filling_modes`, `stops/freeze level`, `swap`, `commission`, `sessions`).
- هر فیلد ناموجود **`UNKNOWN`** می‌ماند؛ هر تغییر نسخه باعث ابطال مجوزهای وابسته (`RSK-004`) می‌شود.
- **زمان‌بندی MQL5:** ارتباط کاملاً Non-blocking درون `OnTimer`؛ هیچ انتظاری درون `OnTick`.

---

## 3. معیارهای خروج (`Gate B` — روی Windows واقعی)
- پاس‌شدن تست‌های `CON-001` تا `CON-006` و `RSK-004`.
- پاس‌شدن بردارهای تست مشترک `IFC-07` در هر دو سمت Python و MQL5.
- اثبات مسدودبودن کامل ارسال سفارش در حالت Read-Only.
- اثبات استخراج واقعی `P1.5` از حساب **Demo تأییدشده توسط مالک** *(بروکر هدف مورد نظر: **`Forexer`**؛ مرجع تاریخی `IFC Markets Demo` منسوخ و غیرفعال برای اتصال خودکار — سرور/لاگین/ارز/اهرم/مشخصات نمادها تا تأیید روی Windows همگی `NOT_CONFIGURED` هستند)* بدون فرض مقادیر ثابت.
