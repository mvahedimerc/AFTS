# Phase 0 — گزارش اصلاح‌شده ممیزی مخزن و Baseline معماری (AFTS)

**نسخه سند:** 1.1 (بازبینی‌شده پس از Review مالک — Baseline نهایی Phase 0)
**وضعیت:** فقط مستندات Baseline — هیچ سرویس Python، دیتابیس، MQL5 EA یا بازطراحی UI ساخته نشده است.
**وضعیت فایل‌های اصلی:** تمام فایل‌های `src/`، `package.json`، `tsconfig.json`، `vite.config.ts`، `index.html` و اسناد تاریخی `v1.1` **کاملاً حفظ و بدون تغییر** باقی مانده‌اند.
**وضعیت Git:** این محیط فاقد دایرکتوری `.git` است (`fatal: not a git repository`). هیچ Branch یا Commit ساخته نشده است.

---

## 1. نقشه راه رسمی و واحد (تصویب‌شده توسط مالک — رفع `CNF-001`)

| فاز | عنوان رسمی | دامنه اصلی |
|---|---|---|
| **Phase 0** | Audit and Architecture Baseline | ممیزی، اصلاح یافته‌ها، ADRها، قفل‌کردن قراردادهای `P7/P8/P9/IFC-07` و Baseline مستندات |
| **Phase 1** | Engineering Foundation | Python Modular Monolith، Config، **پایه‌های Observability، Structured Logging، Health Checks و Recovery**، PostgreSQL/Alembic، CI، تست‌ها و اصلاح `RiskCalculator` |
| **Phase 2** | MT5 Read-only Integration & Broker Intelligence (`P1.5`) | اتصال Read-only واقعی روی Windows، پروتکل `IFC-07` کامل، کشف مشخصات واقعی بروکر (`P1.5`) بدون ارسال هیچ سفارش |
| **Phase 3** | Mandate, Risk Authority & Canonical Ledger (`P0`, `P7`, `P9`) | سه پروفایل ریسک، محاسبات `Decimal` بدون Double-Counting، `Atomic Risk Reservation` با چرخه عمر کامل، Ledger و دو معیار Drawdown |
| **Phase 4** | Execution, Emergency Control & Recovery (`P8` + `P14`) | Order State Machine 13-وضعیتی، `EA Local Guard`، Partial Fill، Reconciliation، کنترلر اضطراری `E0–E4/R` روی **Demo** |
| **Phase 5** | Market Intelligence, Alpha, Portfolio, Strategies & FTAI (`P1–P6`) | داده پاک، Feature/Regime، Prediction کالیبره‌شده، استراتژی‌ها، پرتفوی و FTAI مشورتی بدون مسیر مستقیم به MT5 |
| **Phase 6** | Complete Operations, Performance, Governance & Persian UI | تکمیل `P10–P14` و طراحی نهایی رابط فارسی/RTL با فونت قانونی Peyda **فقط پس از پایداری APIها و قراردادهای داده** |
| **Phase 7** | E2E Qualification, Broker Qualification & 90-Day Demo | آزمون جامع، Failure Injection، صلاحیت‌سنجی بروکر و حداقل **90 روز ارزیابی خودکار Demo** قبل از بررسی Live |

> یادآوری: `P1.5` صریحاً حفظ شده است. پایه‌های observability/logging/health/recovery از Phase 1 شروع می‌شوند و به Phase 6 موکول نمی‌شوند.

---

## 2. Mandate مصوب مالک برای شروع Demo (`Normal Mode`)

- **سرمایه مبنا:** `2,000 USD` (بدون فرض تزریق سرمایه خارجی)
- **پروفایل شروع:** `Normal`
- **ریسک هدف هر معامله:** `0.20%` (`$4.00`)
- **سقف ریسک هر معامله:** `0.35%` (`$7.00`)
- **سقف ریسک باز پرتفوی:** `1.00%` (`$20.00`)
- **آستانه‌های Drawdown:** هشدار `3%` | کاهش ریسک `4.5%` | توقف ورود جدید `6%` | حفاظت سخت `7%`
- **قانون حجم ثابت در `Normal Mode`:** استفاده از حجم ثابت و صریحاً پیکربندی‌شده برای Demo؛ **رشد Equity نباید حجم را خودکار افزایش دهد.** قبل از هر مجوز، این حجم به‌طور مستقل در برابر مشخصات واقعی بروکر و سقف ریسک چک می‌شود؛ اگر نامعتبر شد یا از سقف گذشت، معامله **رد** می‌شود (جایگزینی خودکار با حجم بالاتر یا تغییر پروفایل ممنوع است).
- تمام مقادیر فوق `Demo Engineering Defaults` هستند و پیش از Live نیازمند اعتبارسنجی و تأیید مجدد مالک‌اند.

---

## 3. وضعیت استاندارد تست‌ها (۵ برچسب مجزا)

تمام ۴۲ شناسه آزمون پذیرش (`RSK-001..012`, `CFG-001..002`, `LOT-001..004`, `CON-001..006`, `EMG-001..018`) در وضعیت واقعی زیر قرار دارند:
- **`NOT IMPLEMENTED`: 42 / 42**
- `NOT EXECUTED`: 0
- `PASS`: 0
- `FAIL`: 0
- `BLOCKED`: 0

*(تعریف پنج وضعیت: `NOT IMPLEMENTED` = کد تست وجود ندارد؛ `NOT EXECUTED` = کد تست موجود است اما اجرا نشده؛ `PASS` = اجرا شده و خروجی واقعی موفق ثبت شده؛ `FAIL` = اجرا شده و ناموفق؛ `BLOCKED` = وابستگی/محیط مانع اجراست.)*

---

## 4. بررسی دقیق `ARR-014` (`public/assets/aistudio/...`)

- **مسیر و نام واقعی فایل:** `public/assets/aistudio/Paste_December_23__2026_-_8_21PM_769e4d71`
- **حجم و طول دقیق:** `29,796 bytes` / `1,122 lines`
- **محتوای واقعی:** متن انگلیسی `AFTS — MASTER ENGINEERING RECONSTRUCTION & IMPLEMENTATION PROMPT` (سند داخلی مهندسی و معماری).
- **نتیجه اسکن اطلاعات حساس (`grep` واقعی):** `0` رمز عبور، `0` API Key، `0` Token، `0` ایمیل، `0` URL. تنها ۵ تطابق شامل کلمات عمومی سیاست امنیت (خطوط `507`, `518`, `617`, `621`, `1025`).
- **طبقه ریسک:** **نشت Credential نیست**؛ اما **مستند داخلی معماری است که به‌خاطر قرارگرفتن در `public/`، توسط Vite درون `dist/` عمومی سرو می‌شود.**
- **اقدام در این مرحله:** **حفظ‌شده بدون تغییر و بدون حذف** (مطابق دستور مالک). جابه‌جایی یا حذف آن همراه با بررسی خروجی `dist/` در ابتدای Phase 1 انجام خواهد شد.

---

## 5. ثبت اصلاح‌شده و کامل `ARR-001` تا `ARR-018`

| ID | شدت | عنوان اصلاح‌شده | شواهد واقعی | ریشه علت | راهکار نهایی | تست لازم | تأیید مالک |
|---|---|---|---|---|---|---|---|
| `ARR-001` | `CRITICAL` | نبود Trading Runtime (فقط React/Vite Workbench موجود است) | `src/`, `package.json`, `vite.config.ts` موجودند؛ Python/MQL5/DB/pytest غایب‌اند | ساخت Workbench اولیه بدون به‌روزرسانی متن `ARR-001` | تفکیک شفاف `فقط نمایشی` از `عملیاتی` و پیاده‌سازی Phase 1 Foundation | CI, DB health, `pytest` | بله |
| `ARR-002` | `CRITICAL` | محدودیت AI Studio در اجرای Windows/MT5/MQL5 | کانتینر Linux بدون MT5 و بدون `.git` | تفاوت محیط توسعه با میزبان Windows | جداسازی کامل شواهد تست AI Studio از Windows/Demo | `CON-001..006` روی Windows | خیر |
| `ARR-003` | `HIGH` | نبود مشخصات واقعی بروکر (`P1.5` IFC Markets Demo) | هیچ Snapshot واقعی از `min/max/step/tick/contract/stop-out/fees` نیست | انجام‌نشدن Phase 2 | استخراج مستقیم از MT5؛ فیلد ناموجود = `UNKNOWN` و Fail-Closed | `RSK-004`, `LOT-001` | بله |
| `ARR-004` | `HIGH` | نقص Threat Model و پروتکل `IFC-07` | Spec v1.1 فاقد provisioning، mutual auth، epoch persistence، key rotation، isolation و محرمانگی است | نبود سند قرارداد امنیتی کامل | تکمیل کامل `IFC-07` در `Phase-02` + `ADR-0004` | Cross-language vectors, `CON-004` | خیر |
| `ARR-005` | `HIGH` | نبود چرخه عمر تراکنشی کامل `Atomic Risk Reservation` | Spec فقط به رزرو اتمیک اشاره کرده؛ partial fill / timeout / restart پوشش داده نشده | طراحی‌نشدن تراکنش PostgreSQL | طراحی کامل `SELECT ... FOR UPDATE` و چرخه عمر در `Phase-03` + `ADR-0003` | `RSK-002` (multi-conn PG) | خیر |
| `ARR-006` | `HIGH` | نیاز به تفکیک `Performance DD` و `Account Equity DD` | Spec یک مفهوم DD عمومی دارد بدون قاعده دوگانه عملیاتی و بازده | نبود `Ledger & Accounting Spec` | تعریف رسمی دو معیار مستقل (`Unitized NAV` + `Equity Operational Ref`) در `Phase-03` + `ADR-0005` | `RSK-009`, cashflow/fee tests | خیر |
| `ARR-007` | `MEDIUM` | استقلال Workbench نمایشی از Backend مرجع | وجود محاسبه‌گر در `src/` | ترکیب ابزار ارزیابی اولیه با پروژه | مرجعیت انحصاری Python/EA (`ADR-0006`) | بازبینی مرز وابستگی‌ها | بله |
| `ARR-008` | `MEDIUM` | نبود Transition Matrix رسمی ۱۳ وضعیت `P8` | Spec فقط نام ۱۳ وضعیت را آورده | نبود سند `Order State Machine` | ماتریس کامل مجاز/ممنوع + ممنوعیت Retry از `UNKNOWN` (`Phase-04`) | `RSK-007/008`, `EMG-010` | خیر |
| `ARR-009` | `MEDIUM` | ابهام Cold Start و `MAD = 0` در فیلتر Spread | Spec Sec.7.8 `N_min` را تعریف نکرده | نبود سیاست Cold Start | پارامتر قابل تنظیم `spread_min_samples` (پیش‌فرض ۱۰۰، نه حقیقت عمومی) + وضعیت `COLD_START`/`NO_TRADE` + مستثنی‌بودن خروج اضطراری | تست Cold Start/Outlier/`MAD=0` | خیر |
| `ARR-010` | `LOW` | نبود `.gitignore`, `.env.example`, ADR Log, CI و Secret Scan | درخت فایل‌های فعلی فاقد این موارد است | نبود Phase 1 Foundation | ایجاد در Phase 1 همراه `AFTS_ADR_Log.md` (ایجادشده در Phase 0) | CI + Secret Scan | خیر |
| `ARR-011` | `CRITICAL` | باگ ریاضی `floorToStep`، تقسیم بر صفر، `LOT-003` و ریسک Double-Counting Spread | `src/components/RiskCalculator.tsx` خطوط 5–9، 51–54، 357 | منطق نمایشی floating-point | الگوریتم دقیق `Decimal` + `MinVolume + n×Step` + Cost Model بدون Double-Counting (`Phase-00_Risk_Calculator_Audit_and_Spec.md`) | `TST-VOL-01..10`, `LOT-001..004` | خیر |
| `ARR-012` | `HIGH` | نبود `.git` در کانتینر AI Studio | `fatal: not a git repository` | نحوه Import کانتینر | عدم ادعای Branch/Commit در این محیط؛ همگام‌سازی کنترل‌شده با GitHub مالک | `git status` روی مخزن واقعی | بله |
| `ARR-013` | `HIGH` | تعارض سه‌گانه شماره‌گذاری فازها (`CNF-001`) | سه سند با ۳ نقشه راه متفاوت | نبود ADR واحد | تصویب `ADR-0001` (نقشه راه ۷ فازی رسمی در تمام اسناد فعال) | بازبینی اسناد فعال | بله |
| `ARR-014` | `MEDIUM` | قرارگرفتن متن پرامپت داخلی در `public/assets/aistudio/` | `29,796B` بررسی شد: **0 Secret**؛ فقط متن داخلی | آپلود در `public/` | حفظ موقت تا Phase 1؛ затем جابه‌جایی به `docs/` و بررسی `dist/` | بررسی محتوای `dist/` | خیر |
| `ARR-015` | `MEDIUM` | ناقص‌بودن فیلدهای `ReadinessFinding` و برچسب تست‌ها در `src/data/aftsSpec.ts` | `status: 'NOT EXECUTED'` به‌جای ۵ وضعیت استاندارد | نسخه اولیه Workbench | همگام‌سازی در Phase 1 هنگام به‌روزرسانی کدهای Workbench | `tsc --noEmit` | خیر |
| `ARR-016` | `MEDIUM` | `allowedHosts: true` در `vite.config.ts` | خطوط 10 و 15 | نیاز Preview Proxy در AI Studio | محدودسازی استقرار تولید به `127.0.0.1` + حذف `allowedHosts: true` | بازبینی استقرار | خیر |
| `ARR-017` | `LOW` | تضاد Lockfile (`bun.lock` بدون `package-lock.json`) | ریشه مخزن | باقی‌مانده نصب محیط | تثبیت `npm` + `package-lock.json` و حذف `bun.lock` در Phase 1 | `npm ci` | خیر |
| `ARR-018` | `LOW` | نبود `vitest`/`eslint` و نبود فایل قانونی فونت Peyda | `package.json`, `src/index.css` | نسخه اولیه Workbench | افزودن ابزار تست در Phase 1؛ تأمین قانونی Peyda پیش از Phase 6 | `npm test`, `npm run lint` | بله (لایسنس Peyda) |

---

## 6. ریسک‌های باز باقی‌مانده (Open Risks)
1. **عدم دسترسی فعلی به مشخصات واقعی IFC Markets Demo (`ARR-003`)** — تا اجرای Phase 2، امکان تأیید قابلیت معامله با `0.01` لات روی سرمایه `$2,000` وجود ندارد.
2. **نبود `.git` در محیط کانتینر (`ARR-012`)** — کنترل تاریخچه/Branch/Merge باید سمت GitHub مالک انجام شود.
3. **ریسک محرمانگی TCP Loopback روی ویندوز مشترک (`ARR-004`)** — حتی با `HMAC-SHA256` و `DPAPI`، پروسه هم‌سطح Administrator روی همان سیستم Windows تهدید باقی می‌ماند؛ نیازمند جداسازی حساب سرویس Windows و DACL سخت‌گیرانه است.
4. **ناهماهنگی اسناد آرشیوی `v1.1` با نقشه راه جدید** — برای حفظ اصالت فایل‌های اصلی، ویرایش نشده‌اند؛ `ADR-0001` مرجع رسمی فعلی است.
5. **لایسنس قانونی فونت «پیدا (Peyda)» (`ARR-018`)** — نباید از منبع نامطمئن اضافه شود.
