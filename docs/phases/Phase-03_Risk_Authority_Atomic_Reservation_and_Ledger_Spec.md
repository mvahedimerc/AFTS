# Phase 3 — مشخصات `P0 Mandate`، `P7 Risk Authority`، چرخه عمر کامل `Atomic Reservation` و `P9 Ledger`

**نسخه سند:** 1.1 (بازبینی‌شده — `ADR-0003` و `ADR-0005`)
**وضعیت:** سند طراحی مرجع — اجرا نشده (`Gate C`).
**پیش‌نیاز:** عبور از `Gate B` (داده واقعی `P1.5`).

---

## 1. چرخه عمر کامل `Atomic Risk Reservation` در PostgreSQL (`Sec 2.2`)

### اصل غیرقابل‌مذاکره (Zero Undercount / Zero Double-Count)
در **هر لحظه و مرز هر `COMMIT`** باید معادله زیر برقرار باشد:
```text
TotalCommittedRisk = Σ(open_position_risk) + Σ(active_unfilled_reserved_risk)
TotalCommittedRisk <= portfolio_cap
```
هرگاه بخشی از یک سفارش پر شود، کسر از `remaining_reserved_amount` و افزایش `open_position_risk` **باید در همان تراکنش واحد PostgreSQL** انجام شود تا هیچ بازه زمانی کم‌شماری یا دوگانه‌شماری ایجاد نشود.

### وضعیت‌ها و گذارهای تراکنشی رزرو

| مرحله | تغییر در `risk_reservations` | تغییر در `account_risk_state` | قفل / شرط تراکنشی |
|---|---|---|---|
| **1. Request** | بررسی `idempotency_key` | — | اگر قبلاً ثبت شده، نتیجه قبلی بازگردد |
| **2. Reserve (`RESERVED`)** | `INSERT` با `remaining_reserved = initial_risk`, `consumed_amount = 0`, `expires_at` | `open_risk + active_reserved + new_risk <= portfolio_cap` | `BEGIN` → `SELECT ... FOR UPDATE` روی `account_risk_state` → `COMMIT` |
| **3. Authorization Issued** | پیوند به `authorization_id`, `mandate_version`, `broker_spec_ver`, `data_version`, `entry`, `sl`, `volume` | بدون تغییر مبلغ (همچنان در `active_reserved`) | Atomic با ثبت `risk_authorizations` |
| **4. Authorization Expiration (`EXPIRED`)** | فقط اگر **هرگز `SUBMITTED` نشده باشد**: `status = EXPIRED`, `remaining_reserved = 0` | کاهش مؤثر `active_reserved` | قفل سطری + بررسی نبود `order` ارسال‌شده |
| **5. Order Submission (`SUBMITTED_LINKED`)** | پیوند قطعی به `order_id` و `client_order_id` (دیگر توسط TTL خالی آزاد نمی‌شود!) | بدون تغییر مبلغ | قفل سطری قبل از ارسال به EA |
| **6. Acknowledgement** | ثبت `broker_order_ticket` و حفظ `SUBMITTED_LINKED` | بدون تغییر مبلغ | Idempotent بر اساس `(order_id, event_id)` |
| **7. Timeout / `UNKNOWN`** | **رزرو اکیداً نگه‌داری می‌شود (`HOLD`) — آزادسازی مطلقاً ممنوع!** | همچنان در `active_reserved` شمرده می‌شود | تنها از مسیر `Reconciliation` قابل تغییر |
| **8. Partial Fill** | در **همان تراکنش**: ثبت `deal_id` یکتا، `consumed_amount += fill_risk`، `remaining_reserved -= fill_risk`، وضعیت `PARTIALLY_CONSUMED` | در **همان تراکنش**: `open_risk_amount += fill_risk` | `SELECT ... FOR UPDATE` + `UNIQUE(broker_deal_id)` (Idempotent) |
| **9. Full Fill (`CONSUMED`)** | `consumed_amount += last_fill_risk`، `remaining_reserved = 0`، وضعیت `CONSUMED` | `open_risk_amount += last_fill_risk` (+ آزادسازی هر مازاد گردکردن پس از تأیید واقعی Fill و SL) | همان تراکنش اتمیک بالا |
| **10. Unfilled Release** | فقط پس از تأیید نهایی بروکر برای حجم پرنشده: `remaining_reserved = 0`، وضعیت `RELEASED` | کاهش مؤثر `active_reserved` | منع مطلق آزادسازی قبل از `CANCELLED`/`EXPIRED`/`REJECTED` قطعی |
| **11. Cancellation** | با `CANCEL_PENDING` رزرو حفظ می‌شود؛ پس از تأیید `CANCELLED` بروکر، صرفاً بخش `remaining_reserved` آزاد می‌شود | بخش پرشده قبلی در `open_risk_amount` می‌ماند | بررسی نهایی Fillهای هم‌زمان (`race-free`) |
| **12. Rejection** | فقط پس از Reject قطعی بروکر (`0` Fill): `status = REJECTED_RELEASED`, `remaining_reserved = 0` | بدون افزایش `open_risk_amount` | `SELECT ... FOR UPDATE` |
| **13. Restart Reconciliation** | بازیابی کل `open_risk_amount` از پوزیشن‌های واقعی MT5؛ حفظ کامل تمام رزروهای متصل به سفارش‌های `SUBMITTED/ACKNOWLEDGED/PARTIALLY_FILLED/UNKNOWN` | هم‌ترازی کامل با حقیقت بروکر + ثبت `RECONCILIATION_RUN` | تا پایان Reconciliation، **ورود جدید قفل است** |

> **نکته کلیدی درباره Residual / Overfill:** اگر در Partial/Full Fill به‌خاطر Slippage یا تغییر قیمت، ریسک واقعی پوزیشن باز بیشتر از `initial_risk` شد، مقدار **واقعی** در `open_risk_amount` ثبت می‌شود تا سقف ریسک هرگز کم‌شماری نگردد، و رویداد هشدار `P7` صادر می‌شود.

---

## 2. تفکیک دقیق دو معیار Drawdown و `Unitized NAV` (`Sec 2.3` / `ADR-0005`)

| ویژگی | معیار 1: **Performance Drawdown (`DD_perf`)** | معیار 2: **Account Equity Drawdown (`DD_equity`)** |
|---|---|---|
| **مبنای محاسبه** | `Unitized NAV` تعدیل‌شده با جریان نقدی (`TWR`) | `Equity` واقعی بروکر در برابر `Operational Reference Equity (E_ref)` |
| **فرمول** | `DD_perf = max(0, (HWM_nav - NAV_t) / HWM_nav)` | `DD_equity = max(0, (E_ref - Equity_actual) / E_ref)` |
| **اثر Deposit / Withdrawal** | `ΔU = CF / NAV_pre` → **تغییر صفر** در `NAV_t` و `TWR` | `E_ref` طبق سیاست مصوب تغییر سرمایه به‌روز می‌شود (نه ریست روزانه خاموش) |
| **اثر Commission / Swap / Fees** | مستقیماً `Equity_pre` و در نتیجه `NAV_t` را کاهش می‌دهند | مستقیماً `Equity_actual` را کاهش می‌دهند |
| **کاربرد اصلی** | گزارش عملکرد (`TWR`), ارزیابی استراتژی/پرتفوی، تشخیص افت مزیت معاملاتی | حفاظت عملیاتی سرمایه: هشدار (`E1`), توقف ورود (`E2`), کاهش ریسک (`E3`), حفاظت سخت (`E4`) |

### قواعد استفاده در گیت‌های محافظتی
- **Performance Reporting (`P10`):** همیشه از `DD_perf` و `TWR` (و `MWR/XIRR` جداگانه) استفاده می‌کند.
- **Risk Warnings (`E1`) / Entry Freeze (`E2`) / Risk Reduction (`E3`) / Emergency Protection (`E4`):** با `max(DD_equity, DD_perf)` یا آستانه مجزای سخت‌گیرانه‌تر (مطابق تنظیمات مصوب Mandate) ارزیابی می‌شوند تا نه برداشت وجه باعث توقف کاذب شود و نه افت واقعی سرمایه پشت `NAV` پنهان گردد.
- **زمان‌بندی Cashflow و Unit Mint/Redeem:**
  - هر جریان نقدی خارجی با `broker_deal_time_utc` + `ingestion_sequence` ثبت می‌شود.
  - قبل از Mint/Redeem، تمام رویدادهای معاملاتیِ پیش از آن زمان باید ثبت و Snapshot `Equity_pre` گرفته شود.
  - `HWM_nav` فقط در مرزهای Snapshot معتبر پس از Reconciliation به‌روزرسانی می‌شود.
  - در Crash/Restart، سری `NAV` و `HWM_nav` از روی `ledger_events` (Append-only) به‌صورت قطعی بازسازی و با MT5 تطبیق داده می‌شوند.

---

## 3. Canonical Portfolio Ledger (`P9`)
رویدادهای اجباری (Append-only): `ORDER_CREATED`, `ORDER_SUBMITTED`, `ORDER_ACKNOWLEDGED`, `PARTIAL_FILL`, `FULL_FILL`, `POSITION_OPENED`, `POSITION_MODIFIED`, `POSITION_REDUCED`, `POSITION_CLOSED`, `COMMISSION`, `SWAP`, `FEE`, `DEPOSIT`, `WITHDRAWAL`, `BALANCE_ADJUSTMENT`, `RECONCILIATION_DIFFERENCE`.
- دقت عددی: `NUMERIC(28, 8)` / `Decimal` در ارز حساب.
- تمام زمان‌ها `UTC` و تمام شناسه‌ها `UUID`.
- زنجیره Trace کامل: `Signal → Decision → RiskAuthorization → Order → Deal → Position → Costs → Realized P&L`.

---

## 4. معیارهای پذیرش (`Gate C` — وضعیت فعلی همه: `NOT IMPLEMENTED`)
- `RSK-001..003`, `RSK-009..012`, `CFG-001..002`, `LOT-001..004`.
- تست همزمانی واقعی چندکانکشن PostgreSQL (`RSK-002`) شامل `PARTIAL_FILL` + `CANCEL` + `TIMEOUT/UNKNOWN` + `RESTART`.
- تست اثبات تغییر صفر `NAV`/`TWR`/`DD_perf` هنگام Deposit و Withdrawal بزرگ.
