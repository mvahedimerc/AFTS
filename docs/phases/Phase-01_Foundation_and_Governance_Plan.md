# Phase 1 — برنامه اجرایی Engineering Foundation (منطبق با نقشه راه رسمی ۷ فازی)

**وضعیت (`2026-12-25`):** پیاده‌سازی پایه Phase 1 و بستن بهداشت محلی (`ARR-014`، `ARR-015`) و `B2.0` در فضای کاری تکمیل شده‌اند. مورد **`ARR-010`** (وضعیت Private/Branch Protection در GitHub) همچنان **`OPEN / BLOCKED`** است. ابزارهای غایب در کانتینر (`ruff`, `mypy`, `pytest`, `alembic`, `gitleaks`, `pip-audit`, `psql`, Git/GitHub CI) **`NOT VERIFIED`** باقی می‌مانند؛ بنابراین ادعای سبز بودن کامل تمام Gateهای Phase 1 مجاز نیست.
**پیش‌نیاز:** تصویب Baseline Phase 0 (`Gate A`) و تأیید مالک بر روی GitHub (`ARR-010` / `ARR-012`). Phase 2 و MT5 همچنان **`NOT AUTHORIZED`** هستند.

---

## 1. دامنه دقیق Phase 1 (شامل پایه‌های Observability و Recovery)

طبق دستور رسمی معماری، **پایه‌های Observability، Structured Logging، Health Checks و Recovery از همین فاز شروع می‌شوند** و به Phase 6 موکول نمی‌شوند.

### چه چیزهایی در Phase 1 ساخته می‌شوند:
1. **پاک‌سازی و بهداشت مخزن:**
   - ایجاد `.gitignore` سخت‌گیرانه (حفاظت از `.env`، دیتابیس محلی، لاگ‌ها، کلیدها و داده‌های MT5).
   - ایجاد `.env.example` بدون هیچ Secret.
   - تثبیت `npm` (`package-lock.json`) و حذف `bun.lock` (`ARR-017`).
   - جابه‌جایی `public/assets/aistudio/Paste_December_23__2026_-_8_21PM_769e4d71` از مسیر عمومی `public/` به `docs/archive/` (همراه با بررسی عدم حضور در `dist/` — رفع `ARR-014`).
   - بازنویسی واقعی `README.md` (وضعیت واقعی، تفکیک AI Studio / Windows MT5).
2. **پایه Python Modular Monolith (`pyproject.toml`):**
   - `core/config/` — اعتبارسنجی تنظیمات با Pydantic v2 و رفتار Fail-Closed در خطای پیکربندی.
   - `core/logging/` — لاگ ساختاریافته JSON با `correlation_id`, `utc_timestamp` و Redaction خودکار کلیدها/رمزها.
   - `core/domain/` — انواع `Decimal`, `UTC`, `UUID` و قرارداد وضعیت تست‌ها (5 وضعیت).
   - `apps/api/` — FastAPI skeleton با `/health` (liveness)، `/ready` (readiness شامل DB ping)، middleware `correlation_id` و مدیریت متمرکز خطا.
   - `core/monitoring/` — پایه‌های Watchdog/heartbeat hook و Graceful Shutdown (hook برای Restart Reconciliation در فازهای بعد).
3. **زیرساخت Database Foundation (اسکلت بدون پیاده‌سازی کامل منطق Phase 3):**
   - SQLAlchemy 2 Async engine + اتصال PostgreSQL.
   - Alembic config + migration اولیه کنترل سلامت.
4. **پایه CI و تست خودکار:**
   - `.github/workflows/ci.yml` شامل `ruff`، `mypy`، `pytest`، `tsc --noEmit`، `vitest` و Secret Scan.
   - افزودن `vitest` به `package.json`.
   - اصلاح محدود و دقیق `src/components/RiskCalculator.tsx` (منطبق با `ADR-0002` و `TST-VOL-01..11`) و به‌روزرسانی متن `ARR-001` در `src/data/aftsSpec.ts` و `src/App.tsx` (بدون بازطراحی UI فارسی).

### چه چیزهایی در Phase 1 ساخته **نمی‌شوند**:
- اتصال MT5 و MQL5 EA (متعلق به Phase 2).
- پیاده‌سازی کامل `P7 Risk Authority`، `Atomic Risk Reservation` و `P9 Ledger` (متعلق به Phase 3).
- `Order State Machine` اجرایی و `Emergency Controller` واقعی (متعلق به Phase 4).
- استراتژی‌ها، مدل‌های هوش مصنوعی و FTAI (متعلق به Phase 5).
- بازطراحی نهایی UI فارسی/RTL با فونت Peyda (متعلق به Phase 6).

---

## 2. تصمیم‌های ADR مرتبط
ارجاع کامل به `/docs/governance/AFTS_ADR_Log.md`:
- `ADR-0001`: نقشه راه رسمی ۷ فازی (`ACCEPTED` — `AFTS_Implementation_Roadmap.md`)
- `ADR-0002`: `Decimal` و مدل هزینه بدون Double-Counting
- `ADR-0003`: تراکنش PostgreSQL و چرخه عمر کامل `Atomic Risk Reservation`
- `ADR-0004`: پروتکل محلی `IFC-07` و مدل تهدید چندلایه ۲۰‌گانه
- `ADR-0005`: دو معیار مستقل `Performance Drawdown` و `Account Equity Drawdown`
- `ADR-0006`: استقلال Backend مرجع از Frontend نمایشی
- `ADR-0007`: Mandate مصوب `Normal Mode` با حجم ثابت Demo
- `ADR-0008`: مرز مشورتی AI/FTAI و عدم وابستگی اجباری به AI

---

## 3. معیارهای پذیرش Phase 1 (`Acceptance Criteria`)
1. `ruff check` و `mypy` روی کد Python بدون خطا عبور کنند.
2. `pytest` اجرا شود و تست‌های Config Fail-Closed، Logging Redaction و Correlation ID سبز شوند.
3. FastAPI بالا بیاید و `/health` (200) و `/ready` (200 با DB متصل، 503 هنگام قطع DB) پاسخ واقعی دهند.
4. Alembic `upgrade head` و `downgrade base` روی PostgreSQL واقعی اجرا و ثبت شوند.
5. `tsc --noEmit` و `vitest` (شامل `TST-VOL-01..11`) سبز شوند.
6. Secret Scan عبور کند و خروجی `dist/` هیچ مستند داخلی از `public/assets/aistudio/` نداشته باشد.
7. Graceful Shutdown بدون خطا و بدون رهاکردن اتصال DB انجام شود.
8. تمام گزارش‌های اجرای تست با یکی از ۵ وضعیت استاندارد (`NOT IMPLEMENTED`, `NOT EXECUTED`, `PASS`, `FAIL`, `BLOCKED`) و همراه با خروجی واقعی ثبت شوند.

### تفکیک محیط تست در Phase 1
- **قابل اجرا در AI Studio:** `tsc`, `vitest`, `vite build`, بررسی `dist/`, و تست‌های واحد Python (در صورت نصب Python 3.12+ در کانتینر).
- **نیازمند PostgreSQL (محلی یا CI):** تست واقعی `/ready` و Migrationهای Alembic.
- **نیازمند Windows + MT5:** در Phase 1 الزامی نیست (شروع از Phase 2).
