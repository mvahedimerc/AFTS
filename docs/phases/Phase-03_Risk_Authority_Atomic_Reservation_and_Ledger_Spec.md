# Phase 3 — مشخصات `P0 Mandate`، `P7 Risk Authority`، `Atomic Reservation` و `P9 Canonical Ledger`

**وضعیت:** سند طراحی مرجع — اجرا نشده.
**پیش‌نیاز:** عبور از `Gate B` (داده واقعی `P1.5`).
**هدف:** تضمین استقلال کامل ریسک و حسابداری پیش از اجازه به اجرای هر سفارش (`Gate C`).

---

## 1. سه حوزه مستقل اما هماهنگ
- **Trading Engine (`P4/P5/P8`):** پیشنهاد سیگنال و اجرای مجاز.
- **Independent Risk Authority (`P7`):** تنها مرجع صدور/رد ریسک و مجوز ورود.
- **Canonical Portfolio Ledger (`P9`):** تنها مرجع حسابداری داخلی (تطبیق‌شده با حقیقت بروکر).

هیچ Strategy یا LLM/FTAI حق ارسال مستقیم سفارش یا دورزدن `P7` را ندارد.

---

## 2. طراحی `Atomic Risk Reservation` در سطح PostgreSQL (`ARR-005`)

**چرا `asyncio.Lock` کافی نیست؟** در اجرای چند Worker/Process یا Watchdog، قفل درون‌حافظه Python شکسته می‌شود و دو درخواست هم‌زمان می‌توانند سقف ریسک باز پرتفوی (0.50% / 1.00% / 1.50%) را بشکنند.

### جداول پایه
```sql
account_risk_state (
  account_id         UUID PRIMARY KEY,
  mandate_version    INTEGER NOT NULL,
  open_risk_amount   NUMERIC(28, 8) NOT NULL CHECK (open_risk_amount >= 0),
  portfolio_cap      NUMERIC(28, 8) NOT NULL CHECK (portfolio_cap >= 0),
  emergency_state    VARCHAR(16) NOT NULL, -- E0..E4, R
  updated_at         TIMESTAMPTZ NOT NULL
);

risk_reservations (
  reservation_id     UUID PRIMARY KEY,
  account_id         UUID NOT NULL REFERENCES account_risk_state(account_id),
  idempotency_key    VARCHAR(128) NOT NULL UNIQUE,
  symbol             VARCHAR(32) NOT NULL,
  strategy_id        VARCHAR(64) NOT NULL,
  strategy_version   VARCHAR(32) NOT NULL,
  mandate_version    INTEGER NOT NULL,
  broker_spec_ver    VARCHAR(64) NOT NULL,
  reserved_amount    NUMERIC(28, 8) NOT NULL CHECK (reserved_amount > 0),
  status             VARCHAR(16) NOT NULL, -- RESERVED | CONSUMED | RELEASED | EXPIRED
  expires_at         TIMESTAMPTZ NOT NULL,
  created_at         TIMESTAMPTZ NOT NULL
);
```

### تراکنش اتمیک صدور رزرو
1. `BEGIN`
2. بررسی وجود `idempotency_key` (در صورت وجود، همان نتیجه قبلی بازگردانده می‌شود).
3. `SELECT ... FROM account_risk_state WHERE account_id = :id FOR UPDATE` (قفل سطری تراکنشی).
4. بررسی `emergency_state IN ('E0', 'E1')`؛ در غیر این صورت Fail Closed.
5. محاسبه `active_reserved = SUM(reserved_amount)` برای سطرهای `status = 'RESERVED' AND expires_at > NOW()`.
6. بررسی `open_risk_amount + active_reserved + new_risk <= portfolio_cap`.
7. در صورت تأیید: `INSERT` در `risk_reservations` و صدور `RiskAuthorization` مقید (Bound) به:
   - `account_id`, `symbol`, `strategy_id/version`, `mandate_version`, `broker_spec_version`, `data_version`, `entry`, `sl`, `volume`, `risk_amount`, `reservation_id`, `issued_at`, `expires_at`, `authorization_id`.
8. `COMMIT` (یا `ROLLBACK` در هر خطا).

**تفکیک مجوز:** `RiskAuthorization` به‌تنهایی `ExecutionAuthorization` نهایی نیست؛ `P8` و `EA Local Guard` مجدداً انقضا، نسخه Mandate/Broker و سقف را بررسی می‌کنند.

---

## 3. دفتر کل رویدادمحور (`P9 — Canonical Portfolio Ledger`)

### رویدادهای اجباری (Append-Only — بدون حذف/بازنویسی)
`ORDER_CREATED`, `ORDER_SUBMITTED`, `ORDER_ACKNOWLEDGED`, `PARTIAL_FILL`, `FULL_FILL`, `POSITION_OPENED`, `POSITION_MODIFIED`, `POSITION_REDUCED`, `POSITION_CLOSED`, `COMMISSION`, `SWAP`, `FEE`, `DEPOSIT`, `WITHDRAWAL`, `BALANCE_ADJUSTMENT`, `RECONCILIATION_DIFFERENCE`.

- هر مبلغ با `NUMERIC(28, 8)` / `Decimal` در ارز حساب ذخیره می‌شود.
- هر زمان `UTC` و هر شناسه `UUID` است.
- زنجیره ردیابی کامل:
  `Signal → Decision → RiskAuthorization → Order → Deal → Position → Costs → Realized P&L`
- هر مغایرت بین Ledger داخلی و Broker/MT5 باید `RECONCILIATION_DIFFERENCE` ایجاد و تا رفع آن ورود جدید را محدود/متوقف کند (`RSK-012`).

---

## 4. فرمول دقیق `Unitized NAV`، `TWR`، `MWR` و `Cashflow-Adjusted Drawdown` (`ARR-006`)

### قوانین ریاضی (مصون از تحریف واریز/برداشت)
- در زمان شروع `t = 0` با سرمایه اولیه `E_0 > 0`:
  `NAV_0 = 1.00000000` و `Units_0 = E_0 / NAV_0 = E_0`.
- در زمان ارزیابی `t` قبل از اعمال جریان نقدی خارجی `CF_t` (`Deposit > 0`, `Withdrawal < 0`):
  `NAV_pre = Equity_pre / Units_prev`
  *(کارمزد، کمیسیون و سواپ معاملاتی بخشی از `Equity_pre` هستند، نه `CF_t`!)*
- هنگام ثبت جریان نقدی خارجی `CF_t`:
  ```text
  ΔUnits = CF_t / NAV_pre
  Units_new = Units_prev + ΔUnits
  Equity_post = Equity_pre + CF_t
  NAV_post = Equity_post / Units_new  ==  NAV_pre  (تغییر صفر!)
  ```
- **بازده وزنی زمانی (`TWR`):** `TWR_t = (NAV_t / NAV_0) - 1`.
- **بالاترین سطح تاریخی (`HWM`):** `HWM_t = max(NAV_0, ..., NAV_t)`.
- **Drawdown تعدیل‌شده با جریان نقدی:** `DD_t = (HWM_t - NAV_t) / HWM_t`.
- **بازده وزنی پولی (`MWR`):** محاسبه جداگانه با روش `XIRR` روی سری `Cashflow`ها و `Ending Equity`.

---

## 5. تست‌های پذیرش (`Gate C`)
- `RSK-001` (رد لات پرریسک)، `RSK-002` (رزرو هم‌زمان چندکانکشن روی PostgreSQL)، `RSK-003` (مجوز منقضی)، `RSK-009` (عبور از DD واقعی، نه کاذب)، `RSK-010` (تغییر غیرمجاز Mandate)، `RSK-011` (Replay مجوز)، `RSK-012` (مغایرت Ledger و Broker).
- `CFG-001/002` و `LOT-001..004`.
- تست Deposit/Withdrawal سنگین و اثبات صفر بودن اثر روی `TWR` و `DD`.
