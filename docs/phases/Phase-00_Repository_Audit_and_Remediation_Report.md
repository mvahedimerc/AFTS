# Phase 0 — گزارش جامع ممیزی مخزن و اصلاحات معماری (AFTS)

**نسخه سند:** 1.0 (مبتنی بر دستور اصلاح و توسعه نسخه 1.2)
**وضعیت:** فقط تحلیل و مستندسازی — هیچ تغییری در موتور معاملاتی، RiskCalculator یا کدهای v1.1 اعمال نشده است.
**تاریخ ثبت:** 2026-12-23
**هدف:** مبنای تصمیم‌گیری مالک برای صدور مجوز ورود به Phase 1 (Foundation).

---

## 1. ساختار واقعی Repository و محدودیت محیط

```text
.
├── README.md                                                     (3 خط — فقط "# AFTS")
├── bun.lock                                                      (Lockfile نامتجانس با npm)
├── index.html                                                    (lang="en"، بدون dir="rtl")
├── metadata.json
├── package.json                                                  (React 18.3, Vite 6, TS 5.7, Tailwind 4)
├── tsconfig.json                                                 (strict: true)
├── vite.config.ts                                                (host 0.0.0.0, port 3000, allowedHosts: true)
├── docs/
│   ├── architecture/AFTS_Master_System_Design_Specification_v1.1.md  (1006 خط)
│   └── development/AFTS_Master_Software_Development_Prompt_v1.1.md   (525 خط)
├── public/assets/aistudio/
│   └── Paste_December_23__2026_-_8_21PM_769e4d71                 (29,796 بایت — در مسیر عمومی public!)
└── src/
    ├── App.tsx                                                   (520 خط — Workbench انگلیسی)
    ├── index.css                                                 (Tailwind v4، بدون فونت Peyda)
    ├── main.tsx
    ├── vite-env.d.ts
    ├── data/aftsSpec.ts                                          (511 خط)
    └── components/
        ├── RiskCalculator.tsx                                    (432 خط — دارای نقص ریاضی)
        ├── EmergencyMachine.tsx                                  (152 خط — فقط Policy Visualizer)
        └── DocViewer.tsx                                         (83 خط — نمایشگر اسناد)
```

### وضعیت Git و فایل‌های غایب
- **Git:** خروجی واقعی `git status -sb`: `fatal: not a git repository (or any of the parent directories): .git`. در کانتینر فعلی AI Studio مخزن Git متصل نیست؛ بنابراین ساخت Feature Branch، ثبت Commit و تولید `git diff` روی این کانتینر ممکن نیست و باید روی مخزن GitHub یا ماشین Windows مالک مدیریت شود.
- **مفقودهای کامل:** `core/`، `apps/api/`، `adapters/mt5/`، `mt5/` (MQL5 EA)، `contracts/`، `database/` (Alembic/PostgreSQL)، `tests/`، `.github/workflows/`، `pyproject.toml`، `.gitignore`، `.env.example` و `package-lock.json`.
- **حکم واقعی وضعیت فعلی:** پروژه فعلی صرفاً یک **React/Vite Architecture Readiness Workbench** (نمایشی/انگلیسی) است و **هیچ موتور معاملاتی، Backend، دیتابیس، اتصال MT5 یا Risk Authority عملیاتی ندارد.**

---

## 2. تعارض‌های سه‌جانبه بین اسناد و کد موجود

| کد تعارض | شرح دقیق | منابع متعارض | تصمیم مهندسی پیشنهادی |
|---|---|---|---|
| `CNF-001` | سه‌گانگی شماره‌گذاری فازها (`0..9` در Spec v1.1، `0..7` در Directive v1.2، `0..9` با ترتیب متفاوت در پیوست) | Spec Sec.14 / Directive Sec.18 / Attachment Part 9 | ثبت `ADR-0001` و قفل‌کردن نقشه راه واحد ۷ فازی منطبق با ترتیب ایمن‌تر مالک |
| `CNF-002` | ادعای کهنه «فقط مستندات بدون کد» در UI و داده | `src/data/aftsSpec.ts` (خطوط 76–78)، `src/App.tsx` (خطوط 99، 145، 176) | تفکیک دقیق «وجود Frontend Workbench اجرایی» از «نبود Trading Runtime / Backend / MQL5 / DB» |
| `CNF-003` | حذف سرفصل `P1.5` در ساختار پیوست | Spec v1.1 Sec.5 دارای `P1.5` است؛ Attachment Part 3 سرفصل جدا ندارد | حفظ قطعی `P1.5 Broker Intelligence & Capability Discovery` به‌عنوان پیش‌نیاز `P7` و `P8` |
| `CNF-004` | ناهماهنگی وضعیت ۴۲ تست (`NOT EXECUTED` به‌جای `NOT IMPLEMENTED`) | `aftsSpec.ts` خط 62 vs Attachment Part 8 (5 وضعیت استاندارد) | تغییر وضعیت تست‌های فاقد کد به `NOT IMPLEMENTED` |
| `CNF-005` | ناسازگاری `Normal Mode` در `RiskCalculator.tsx` با `LOT-003` | Spec P7 (حجم ثابت محافظه‌کارانه در Demo) vs خطوط 51–54 `RiskCalculator.tsx` | پشتیبانی صریح از `Fixed Demo Lot` بدون اسکیل خودکار با رشد Equity |
| `CNF-006` | زبان انگلیسی/LTR و نبود فونت Peyda در Workbench فعلی | `index.html` (`lang="en"`) و `src/index.css` vs الزام فارسی/RTL/Peyda | حفظ وضعیت فعلی تا فاز نهایی UI پس از پایداری APIهای Backend |

---

## 3. ثبت اصلاح‌شده یافته‌های آمادگی (`ARR-001` تا `ARR-018`)

### الف) اصلاح یافته‌های قبلی (`ARR-001` تا `ARR-010`)

#### ARR-001 — `CRITICAL` — عدم وجود Trading Runtime (فقط Frontend Workbench موجود است)
- **Evidence:** وجود `src/`، `package.json` و `vite.config.ts`؛ نبود کامل `core/`، Python API، MQL5 EA، PostgreSQL/Alembic و pytest.
- **Impact:** UI موجود نباید با موتور معاملاتی اشتباه گرفته شود؛ هیچ سفارش یا کنترل ریسک واقعی وجود ندارد.
- **Root Cause:** ساخت سریع Workbench نمایشی پس از Import مخزن docs-only و به‌روزنکردن متن `ARR-001`.
- **Resolution:** اصلاح برچسب‌ها و مستندات برای تفکیک شفاف `فقط نمایشی` از `عملیاتی`، سپس شروع Phase 1 Foundation واقعی.
- **Test Required:** راه‌اندازی CI، تست DB Health، اجرای pytest و Secret Scan.
- **Acceptance Criteria:** وجود اسکلت Backend + Migration + Health Endpoint + مستندسازی دقیق وضعیت.
- **Owner Approval Required:** بله.

#### ARR-002 — `CRITICAL` — محدودیت محیط Google AI Studio برای اجرای Windows/MT5/MQL5
- **Evidence:** کانتینر Linux/Node بدون MT5 Terminal و بدون `.git` است (Spec Sec.10, Prompt Sec.25).
- **Impact:** امکان تست واقعی اتصال TCP محلی، `P1.5` و EA Local Guard در این کانتینر وجود ندارد.
- **Root Cause:** تفاوت محیط کمک‌توسعه با میزبان اجرایی Windows.
- **Resolution:** تفکیک کامل تست‌های واحد/قرارداد/DB از تست‌های Windows/MT5 Demo و ارائه اسکریپت اجرای محلی.
- **Test Required:** `CON-001` تا `CON-006` روی ماشین Windows واقعی.
- **Acceptance Criteria:** ثبت جداگانه شواهد AI Studio در برابر Windows MT5 Demo بدون ادعای تست اجرا نشده.
- **Owner Approval Required:** خیر.

#### ARR-003 — `HIGH` — استخراج‌نشدن مشخصات واقعی حساب و نمادهای بروکر (IFC Markets Demo)
- **Evidence:** هیچ Snapshot واقعی از `min/max/step`، `tick_value`، `contract_size`، `stops/freeze level`، `stop-out`، `commission` و `swap` وجود ندارد.
- **Impact:** روی حساب $2,000 (ریسک هدف $2–$7)، احتمال رد معامله به‌خاطر `LOT-001` یا خطای محاسبه سود/زیان بالا است.
- **Root Cause:** پیاده‌سازی‌نشدن Phase 2 (`P1.5` Read-only Discovery).
- **Resolution:** استخراج مستقیم از MT5 واقعی و ذخیره `BrokerCapabilityProfile` نسخه‌دار؛ فیلدهای ناموجود باید `UNKNOWN` باقی بمانند.
- **Test Required:** `RSK-004`, `LOT-001`, `CFG-001`.
- **Acceptance Criteria:** صفر مقدار فرضی هاردکدشده؛ ابطال خودکار مجوزهای وابسته با تغییر نسخه مشخصات بروکر.
- **Owner Approval Required:** بله.

#### ARR-004 — `HIGH` — ناقص‌بودن قرارداد سیم‌پیچی و امنیت پروتکل `Python–MQL5` (`IFC-07`)
- **Evidence:** Spec Sec.6.1 کلیات (TCP `127.0.0.1`، length-prefix JSON، nonce، replay، auth) را گفته ولی Threat Model، Key Rotation، Session Lifecycle و Error Codes را نهایی نکرده است.
- **Impact:** ناهمخوانی Python/MQL5، ریسک Replay Attack یا مسدودشدن `OnTick`.
- **Root Cause:** نبود سند رسمی `IFC-07` پیش از کدنویسی.
- **Resolution:** قفل‌کردن Framing (`4-byte uint32 Big-Endian`, max `1 MiB`, UTF-8 JSON)، `HMAC-SHA256`، کلید در Windows DPAPI، Nonce چرخشی، `seq` صعودی، ACK timeout (2s) و غیرمسدودبودن `OnTimer`.
- **Test Required:** تست‌های قرارداد `IFC-07`، `CON-004`، auth failure و replay.
- **Acceptance Criteria:** عبور fixtureهای معتبر/نامعتبر در هر دو سمت و رد کامل پیام تکراری یا غیرمحلی.
- **Owner Approval Required:** خیر.

#### ARR-005 — `HIGH` — نامشخص‌بودن مرز همزمانی `Atomic Risk Reservation`
- **Evidence:** Spec P7 رزرو اتمیک می‌خواهد ولی تنها به AsyncIO اشاره شده است.
- **Impact:** `asyncio.Lock` در اجرای چند Worker/Process شکسته می‌شود و می‌تواند سقف ریسک باز پرتفوی (0.5%/1.0%/1.5%) را نقض کند.
- **Root Cause:** طراحی‌نشدن قفل تراکنشی در سطح PostgreSQL.
- **Resolution:** استفاده از تراکنش PostgreSQL با `SELECT ... FOR UPDATE` روی `account_risk_state` + `idempotency_key UNIQUE` + `expires_at`.
- **Test Required:** `RSK-002` (تست همزمانی چندکانکشن واقعی روی PostgreSQL).
- **Acceptance Criteria:** در N درخواست هم‌زمان، مجموع ریسک باز + رزروشده هرگز از سقف پرتفوی عبور نکند.
- **Owner Approval Required:** خیر.

#### ARR-006 — `HIGH` — نبود فرمول دقیق `Cashflow-Adjusted Drawdown`, `Unitized NAV` و HWM
- **Evidence:** Spec P0 تفکیک Deposit/Withdrawal و محاسبه TWR/MWR را می‌خواهد، ولی الگوریتم Unit Mint/Redeem و کارمزدها مستند نشده است.
- **Impact:** واریز/برداشت می‌تواند `E2/E3` کاذب ایجاد کند یا Drawdown واقعی را بپوشاند.
- **Root Cause:** نبود `Ledger & Accounting Specification`.
- **Resolution:** پیاده‌سازی `Unitized NAV` (واحدگذاری روی جریان نقدی خارجی با `NAV_pre`)؛ تفکیک کامل کارمزد/سواپ/کمیسیون از Cashflow.
- **Test Required:** `RSK-009` و تست‌های Deposit/Withdrawal/Fee/Reversal.
- **Acceptance Criteria:** جریان نقدی خارجی تغییر صفر در TWR و DD ایجاد کند.
- **Owner Approval Required:** خیر.

#### ARR-007 — `MEDIUM` — تداخل مفهومی Workbench نمایشی با Trading Runtime
- **Evidence:** Prompt Sec.28 فقط Readiness Review می‌خواست؛ Workbench به‌منظور Boot در AI Studio ساخته شد.
- **Impact:** خطر اتکا به محاسبات UI یا فرض عملیاتی‌بودن دکمه‌ها توسط کاربر.
- **Root Cause:** ترکیب ابزار ارزیابی اولیه با ساختار پروژه نهایی.
- **Resolution:** استقلال کامل `src/` (فقط نمایش/ابزار) از `core/`؛ تمام تصمیم‌های ریسک/مجوز در Backend Python و EA اجرا شوند.
- **Test Required:** بازبینی معماری و مرز وابستگی‌ها.
- **Acceptance Criteria:** صفر وابستگی منطق معاملاتی به کد Frontend.
- **Owner Approval Required:** بله.

#### ARR-008 — `MEDIUM` — نبود Transition Matrix رسمی برای ۱۳ وضعیت Order State Machine
- **Evidence:** Spec P8 فقط نام ۱۳ وضعیت را فهرست کرده و لبه‌های مجاز/ممنوع و Guardها را نداده است.
- **Impact:** خطر انتقال غیرمجاز `UNKNOWN → SUBMITTED` (Retry کور و سفارش تکراری).
- **Root Cause:** نبود سند `AFTS_Order_State_Machine.md`.
- **Resolution:** تعریف کامل ماتریس ۱۳ وضعیت (مستندشده در فایل Phase 04) با ممنوعیت مطلق Retry از `UNKNOWN` بدون عبور از `RECONCILING`.
- **Test Required:** `RSK-007`, `RSK-008`, `EMG-010` و تست‌های Property-based.
- **Acceptance Criteria:** هر انتقال خارج از ماتریس استثنا و Audit Event تولید کند.
- **Owner Approval Required:** خیر.

#### ARR-009 — `MEDIUM` — ابهام Cold Start، حداقل نمونه و Outlier در Spread / MAD
- **Evidence:** Spec Sec.7.8 فرمول `min(StrategyCostLimit, MedianSpread + 3×MAD)` را بدون `N_min` و مدیریت `MAD = 0` آورده است.
- **Impact:** احتمال `NO_TRADE` دائمی یا پذیرش Spread نامناسب در شروع Demo.
- **Root Cause:** نبود پارامترهای کالیبراسیون و سیاست Cold Start.
- **Resolution:** تعریف `spread_min_samples` قابل تنظیم (پیش‌فرض مهندسی مثلاً ۱۰۰ Quote معتبر به تفکیک Symbol/Session)، مدیریت `MAD = 0` با fallback محافظه‌کارانه، برچسب `COLD_START` و عدم مسدودکردن خروج اضطراری.
- **Test Required:** تست‌های Cold Start، Outlier، `MAD = 0` و Emergency Exit.
- **Acceptance Criteria:** صفر threshold ساختگی و گزارش صریح کمبود داده در وضعیت سیستم.
- **Owner Approval Required:** خیر.

#### ARR-010 — `LOW` — نبود `.gitignore`، `.env.example`، ADR Template، CI و Secret Scan
- **Evidence:** هیچ‌کدام در درخت فایل‌ها نیستند و `bun.lock` همراه npm باقی مانده است.
- **Impact:** ریسک نشت Secret یا فایل‌های دیتابیس محلی در Commitهای آینده.
- **Root Cause:** ایجادنشدن زیرساخت پایه مخزن.
- **Resolution:** افزودن `.gitignore`، `.env.example`، `AFTS_ADR_Log.md` و CI pipeline در Phase 1.
- **Test Required:** اجرای CI و Secret Scan.
- **Acceptance Criteria:** عبور سبز CI و صفر Secret در مخزن.
- **Owner Approval Required:** خیر.

### ب) یافته‌های جدید کشف‌شده (`ARR-011` تا `ARR-018`)

| ID | شدت | عنوان | شواهد | اثر | ریشه علت | راهکار | تست لازم | معیار پذیرش | تأیید مالک |
|---|---|---|---|---|---|---|---|---|---|
| `ARR-011` | `CRITICAL` | نقص ریاضی `floorToStep` و عدم رعایت `MinVolume + n×Step` در `RiskCalculator.tsx` | خطوط 5–9، 51–54 و 357 فایل `RiskCalculator.tsx` | تولید حجم نامعتبر (مثل `0.25` وقتی `Min=0.10, Step=0.25`)، خطای `0.030303` برای گام `0.03`، تقسیم بر صفر، نقض `LOT-003` | پیاده‌سازی نمایشی با Floating Point | بازنویسی دقیق با `Decimal` (مستندشده در فایل `Phase-00_Risk_Calculator_Audit_and_Spec.md`) | تست مرزی گام‌های `0.01/0.03/0.05/0.10/0.25` و `LOT-001..004` | صفر حجم نامعتبر و صفر نقض سقف ریسک | خیر |
| `ARR-012` | `HIGH` | نبود `.git` در کانتینر AI Studio | `fatal: not a git repository` | ناتوانی در ساخت Branch و `git diff` داخل کانتینر | Import اسنپ‌شات بدون `.git` | کار روی Branch مستقل در مخزن GitHub یا ماشین Windows مالک | بررسی `git status`/`git diff` | صفر تغییر مستقیم روی `main` | بله |
| `ARR-013` | `HIGH` | تعارض سه‌گانه شماره‌گذاری فازها | `CNF-001` | ابهام در Gateها | سه نسخه سند بدون ADR واحد | تصویب `ADR-0001` | بازبینی سند | یک Roadmap رسمی | بله |
| `ARR-014` | `MEDIUM` | فایل پرامپت پیوست در مسیر عمومی `public/` | `public/assets/aistudio/Paste_...` | سروشدن مستند داخلی در `dist/` عمومی | آپلود خودکار در `public/` | جابه‌جایی/حذف در Phase 1 | بررسی خروجی `dist/` | نبود اسناد داخلی در build عمومی | خیر |
| `ARR-015` | `MEDIUM` | ناقص‌بودن فیلدهای `ReadinessFinding` و برچسب وضعیت تست‌ها | `aftsSpec.ts` (نبود `Root Cause`/`Acceptance Criteria` و استفاده از `NOT EXECUTED`) | دقت پایین گزارش‌دهی | نسخه اولیه Workbench | همگام‌سازی مدل با ۵ وضعیت استاندارد | `tsc --noEmit` | انطباق کامل با دستور 1.2 | خیر |
| `ARR-016` | `MEDIUM` | `allowedHosts: true` در `vite.config.ts` | خطوط 10 و 15 | ریسک DNS Rebinding در استقرار محلی | نیاز Preview Proxy در AI Studio | جداسازی تنظیمات توسعه از تولید و bind به `127.0.0.1` | بررسی امنیتی استقرار | غیرفعال در تولید | خیر |
| `ARR-017` | `LOW` | تضاد Lockfile (`bun.lock` بدون `package-lock.json`) | ریشه مخزن | ناهمگونی نصب وابستگی‌ها | باقی‌مانده نصب اولیه | تثبیت `npm` + `package-lock.json` و حذف `bun.lock` | `npm ci` | نصب تکرارپذیر | خیر |
| `ARR-018` | `LOW` | نبود `vitest`/`eslint` در `package.json` و نبود فونت Peyda | `package.json` خط 10 و `src/index.css` | نبود تست خودکار TS و نبود فونت مجاز برای Phase 6 | نسخه اولیه Workbench | افزودن ابزار تست/لینت در Phase 1 و تأمین قانونی فونت پیش از Phase 6 | `npm test`, `npm run lint` | اجرای خودکار در CI | بله (لایسنس Peyda) |

---

## 4. تصمیم‌های مسدودکننده مالک (برای ورود به Phase 1)

1. **تأیید گزارش‌های Phase 0 و نقشه راه ۷ فازی یکپارچه (`ADR-0001` / رفع `Gate A`).**
2. **روش مدیریت Git:** مشخص‌کردن نحوه همگام‌سازی تغییرات با Branch مستقل در GitHub (`mvahedimerc/AFTS`) با توجه به نبود `.git` در کانتینر.
3. **تأیید پیش‌فرض‌های اولیه Investment Mandate برای Demo:** سرمایه مبنا `2,000 USD`، پروفایل شروع `Normal Mode` (`0.20%` هدف / `0.35%` سقف / `1.00%` ریسک باز / `7%` Hard DD) و در دسترس‌بودن ماشین **Windows + حساب IFC Markets Demo**.
4. **تأمین قانونی فونت «پیدا (Peyda)»** (مورد نیاز در فاز نهایی UI، نه اکنون).
