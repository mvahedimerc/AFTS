# Phase 1 — برنامه اجرایی Foundation و حاکمیت معماری

**وضعیت:** برنامه آماده تصویب — اجرا نشده (`Gate A: BLOCKED`).
**پیش‌نیاز:** تأیید مالک بر گزارش‌های `Phase-00` و تعیین روش مدیریت Git (`ARR-012`).

---

## 1. تصمیم‌های معماری قفل‌شده (ADR Log پیشنهادی)

| کد | موضوع | تصمیم مهندسی |
|---|---|---|
| `ADR-0001` | نقشه راه واحد (رفع `CNF-001`) | ترتیب رسمی ۷ فاز: `0 Audit` → `1 Foundation` → `2 MT5 Read-only` → `3 Risk & Ledger` → `4 Execution & Emergency` → `5 Strategy/Portfolio/AI` → `6 Governance + Persian UI` → `7 90-day Demo`. |
| `ADR-0002` | محاسبات مالی و حجم | `decimal.Decimal` با `ROUND_FLOOR` برای حجم و `ROUND_CEILING` برای ریسک/هزینه؛ نردبان `MinVolume + n × VolumeStep`. |
| `ADR-0003` | همزمانی Atomic Risk Reservation | تراکنش PostgreSQL با `SELECT ... FOR UPDATE` روی `account_risk_state` + `idempotency_key UNIQUE`؛ ممنوعیت اتکای تنها به `asyncio.Lock`. |
| `ADR-0004` | پروتکل `Python–MQL5` (`IFC-07`) | Loopback `127.0.0.1` + `4-byte uint32 BE` + UTF-8 JSON (max 1 MiB) + `HMAC-SHA256` + Rotating Nonce + Windows DPAPI. |
| `ADR-0005` | حسابداری Cashflow-Adjusted | `Unitized NAV` + `TWR` برای Drawdown و `MWR (XIRR)` جداگانه؛ Append-only `ledger_events`. |

---

## 2. ساختار هدف مخزن در Phase 1 (Python Modular Monolith)

```text
AFTS/
├── pyproject.toml                (Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, pytest, ruff, mypy)
├── .gitignore                    (حفاظت از .env, DB, logs, keys, MT5 data)
├── .env.example                  (بدون هیچ Secret)
├── .github/workflows/ci.yml      (ruff, mypy, pytest, tsc, vitest, secret scan)
├── apps/
│   └── api/                      (FastAPI app: /health, /ready, Correlation ID middleware, error handlers)
├── core/
│   ├── config/                   (Pydantic Settings validation, fail-closed startup)
│   ├── logging/                  (Structured JSON logging + secret redaction + correlation_id)
│   ├── domain/                   (Typed Decimal value objects, UTC timestamps, UUIDs)
│   └── risk/                     (Decimal volume ladder + trade risk formula pure functions)
├── database/
│   ├── models/                   (SQLAlchemy 2 ORM baseline)
│   └── migrations/               (Alembic environment & initial schema)
├── contracts/
│   └── schemas/                  (JSON Schema baselines for IFC-01..16)
├── tests/
│   ├── unit/                     (Risk Decimal ladder, config validation, logging redaction)
│   └── integration/              (DB health, Alembic upgrade/downgrade)
├── src/                          (Workbench فعلی — فقط اصلاح ARR-001/RiskCalculator + افزودن vitest)
└── docs/                         (اسناد مرجع v1.1 + Phase Reports + ADR)
```

---

## 3. تغییرات تنظیمی و بهداشت مخزن در Phase 1
- اصلاح متن‌های قدیمی در `src/data/aftsSpec.ts` (`ARR-001`، فیلدهای `Root Cause` و `Acceptance Criteria`، وضعیت `NOT IMPLEMENTED`) و `src/App.tsx` (خطوط 99، 145، 176).
- اصلاح دقیق `src/components/RiskCalculator.tsx` بر اساس سند `Phase-00_Risk_Calculator_Audit_and_Spec.md` و افزودن `vitest` برای تست‌های مرزی.
- پاک‌سازی فایل پیوست از مسیر عمومی `public/assets/aistudio/`.
- یکپارچه‌سازی `npm` (`package-lock.json`) و حذف `bun.lock`.
- بازنویسی `README.md` واقعی با تفکیک دقیق وضعیت فعلی، محیط AI Studio و محیط Windows MT5.

---

## 4. معیارهای خروج (`Phase 1 Exit Criteria`)
1. `ruff`, `mypy`, `pytest` و `tsc`/`vitest` همگی با خروجی واقعی سبز باشند.
2. FastAPI بالا بیاید، `/health` و `/ready` (اتصال واقعی PostgreSQL) پاسخ معتبر بدهند.
3. Migrationهای Alembic از صفر (`upgrade head`) و بازگشت (`downgrade base`) بدون خطا اجرا شوند.
4. Secret Scan عبور کند و هیچ Secret یا رمز MT5 در مخزن نباشد.
5. لاگ ساختاریافته Correlation ID داشته باشد و اطلاعات حساس را Redact کند.
6. تمام تست‌های مرزی حجم (`TST-VOL-01` تا `TST-VOL-09`) در Python و TypeScript پاس شوند.

### تفکیک محیط اجرا در Phase 1
- **قابل اجرا در AI Studio:** تنظیمات فایل‌ها، `tsc`/`vitest`، و (در صورت نصب Python) `pytest`/`ruff`/`mypy` واحد.
- **نیازمند PostgreSQL (محلی یا CI):** تست واقعی Migrationهای Alembic و `/ready`.
- **نیازمند Windows:** هیچ‌کدام در Phase 1 اجباری نیست (از Phase 2 شروع می‌شود).
