# Phase 0 — مشخصات اصلاح‌شده محاسبات ریسک، مدل هزینه بدون Double-Counting و `RiskCalculator`

**نسخه سند:** 1.1 (بازبینی‌شده پس از Review مالک — `ADR-0002`)
**وضعیت:** سند مرجع معماری — کد `src/components/RiskCalculator.tsx` هنوز تغییر داده نشده است.
**حکم مرجعیت:** محاسبات Frontend صرفاً نمایشی/آموزشی هستند؛ مرجع قطعی و الزام‌آور محاسبات فقط **Backend Python (`P7`)** و **`EA Local Guard` (`MQL5`)** است.

---

## 1. مدل هزینه استاندارد — جلوگیری مطلق از Double-Counting (`Sec 2.1`)

### قانون مبنای قیمت (Price Basis Rule)
- **BUY:** ورود روی `Ask` و فعال‌سازی Stop Loss روی `Bid`.
- **SELL:** ورود روی `Bid` و فعال‌سازی Stop Loss روی `Ask`.

### جدول اجزای هزینه (هر جزء دقیقاً یک‌بار محاسبه می‌شود)

| جزء هزینه | حالت A: `EXECUTABLE_PRICE_BASIS` (ترجیحی) | حالت B: `MID_OR_SIGNAL_PRICE_BASIS` | نکته حسابداری / تبدیل ارز |
|---|---|---|---|
| **Spread ورود (Entry-side)** | **در قیمت `Entry_executable` لحاظ شده (`0.00` اضافه شود)** | اضافه شود: `0.5 × Spread_entry` (یا محافظه‌کارانه `1.0 × Spread` با سهم خروج `0`) | منع مطلق جمع‌کردن دوباره |
| **Spread خروج (Exit-side)** | در SL واقعی (`Bid` برای BUY / `Ask` برای SELL) لحاظ شده؛ **فقط** در صورت نبود قیمت اجرایی طرف مقابل (یا widening buffer) اضافه شود | اضافه شود: `0.5 × Spread_exit` | در ارز حساب با نرخ معتبر |
| **Loss at SL (`loss_per_lot_at_sl`)** | محاسبه‌شده توسط `OrderCalcProfit` / مشخصات واقعی `P1.5` | محاسبه‌شده از فاصله قیمت مرجع تا SL | **هرگز از فرمول ثابت `pip_value` برای همه نمادها استفاده نشود** |
| **Commission (متغیر هر لات)** | همیشه جداگانه اضافه شود (`round-trip` = ورود + خروج) | همیشه جداگانه اضافه شود (`round-trip`) | تفکیک `entry_comm` و `exit_comm` |
| **Fixed Minimum Commission** | همیشه **خارج از ترم خطی هر لات** به `fixed_costs` اضافه شود | مشابه حالت A | مثال: حداقل `$2` به ازای هر سفارش/بلیت |
| **Swap Allowance** | اضافه شود بر اساس `holding_days × swap_rate` (با لحاظ روز triple-swap) | مشابه حالت A | تبدیل به ارز حساب |
| **Slippage Buffer** | اضافه شود جداگانه برای `normal_entry` و `exit`؛ بدون ضرایب ثابت ساختگی (`ATR/StopDistance`)؛ مبتنی بر داده واقعی Demo (`method/sample/percentile`) یا `ENGINEERING DEFAULT`/Reject | مشابه حالت A | هرگز برآورد ریسک را کوچک نمی‌کند؛ در خروج اضطراری مانع دائمی نمی‌شود |
| **Execution Uncertainty Buffer** | بافر تأخیر/Requote/Gap اضافه شود | مشابه حالت A | `ROUND_CEILING` |
| **تبدیل ارز حساب (`FX Conversion`)** | نرخ تبدیل واقعی از ارز سود به `account_currency` با سمت محافظه‌کارانه (`Bid`/`Ask` به ضرر معامله) | مشابه حالت A | ثبت `fx_rate`, `fx_symbol`, `fx_timestamp_utc` |
| **Profit Calculation Mode** | خوانده‌شده از `P1.5` (`Forex`, `CFD`, `CFD Leverage`, `Futures`, `Exchange Stocks`, ...) | مشابه حالت A | اگر `UNKNOWN` → **رد قطعی معامله** |

### شرط Fail-Closed روی مشخصات بروکر
اگر هر یک از فیلدهای ضروری (`volume_min`, `volume_max`, `volume_step`, `contract_size`, `tick_size`, `tick_value`, `profit_calculation_mode`, `account_currency_fx_rate`, `stops_level`) **`UNKNOWN`، منقضی (stale) یا نامعتبر** باشد → صدور `REJECT_INVALID_BROKER_SPEC`.

---

## 2. Mandate مصوب `Normal Mode` (حجم ثابت Demo)

- سرمایه مبنا: `2,000 USD` | ریسک هدف: `0.20%` (`$4.00`) | سقف ریسک معامله: `0.35%` (`$7.00`) | سقف باز پرتفوی: `1.00%` (`$20.00`).
- در `Normal Mode` حجم معامله **`fixed_demo_lot` صریحاً پیکربندی‌شده** است و **با رشد Equity هرگز به‌صورت خودکار افزایش نمی‌یابد.**
- قبل از **هر مجوز**، این حجم ثابت مستقل در برابر موارد زیر چک می‌شود:
  1. قرارداشتن دقیق روی نردبان `Volume = volume_min + n × volume_step` (`n ∈ ℤ≥0`).
  2. `volume_min <= fixed_demo_lot <= min(volume_max, symbol_volume_limit)`.
  3. `R_trade(fixed_demo_lot) <= min(max_risk_per_trade, remaining_portfolio_budget)`.
  4. `margin_required(fixed_demo_lot) <= free_margin_after_buffer`.
- در صورت نقض هر یک از شروط → **رد قطعی معامله.** جایگزینی بی‌صدای حجم بالاتر یا تغییر خودکار پروفایل **اکیداً ممنوع است.**

---

## 3. الگوریتم رسمی `Decimal` (جایگزین `floorToStep` معیوب در Phase 1/3)

### باگ‌های شناسایی‌شده در `src/components/RiskCalculator.tsx` فعلی
1. عدم لنگرزدن به `volumeMin`: با `Min=0.10, Step=0.25` خروجی نامعتبر `0.25` می‌دهد (حجم‌های معتبر: `0.10, 0.35, 0.60, 0.85, ...`).
2. `Math.round(1 / step)` برای گام `0.03` عدد `33` می‌شود و خروجی `0.030303...` می‌دهد.
3. IEEE-754 float همراه با `+ 1e-9` احتمال گردکردن به بالا روی مرز ریسک دارد.
4. تقسیم بر صفر وقتی `perLotRisk = 0` → `Infinity` / `NaN`.
5. اسکیل خودکار در `Normal Mode` (نقض `LOT-003`).
6. نبود `volume_max`, `symbol_volume_limit`, `margin`, `fixed_costs`, `profit_calc_mode` و احتمال Double-Counting در Spread.
7. سخت‌کدبودن `.toFixed(2)` روی خط 357.

### الگوریتم قطعی (`decimal.Decimal`, `ROUND_FLOOR` برای حجم، `ROUND_CEILING` برای ریسک)
```text
1. Validate all inputs finite, non-negative; step > 0, max >= min >= 0, loss_per_lot_at_sl > 0.
   Verify broker spec fields are known & fresh (not UNKNOWN/stale).
2. Enforce Cost Model Mode tag (EXECUTABLE_PRICE_BASIS vs MID_OR_SIGNAL_PRICE_BASIS)
   so spread is counted EXACTLY ONCE.
3. remaining_portfolio_budget = max(0, open_portfolio_cap - (open_pos_risk + active_reserved_risk))
   effective_max_risk = min(max_risk_per_trade, remaining_portfolio_budget)
   If effective_max_risk <= fixed_costs: REJECT_PORTFOLIO_CAP.
4. max_vol_risk   = (effective_max_risk - fixed_costs) / risk_per_lot
   max_vol_margin = free_margin_after_buffer / margin_per_lot
   upper_bound    = min(volume_max, symbol_volume_limit, max_vol_risk, max_vol_margin)
5. If upper_bound < volume_min: REJECT_LOT_001 (never round up!).
6. Profile selection:
   - NORMAL (with fixed_demo_lot): verify on ladder AND <= upper_bound; else REJECT (no silent change).
   - CAPITAL_PRESERVATION: candidate = volume_min (already <= upper_bound).
   - CONTROLLED_GROWTH:
       target_bound = min(upper_bound, (target_risk_per_trade - fixed_costs) / risk_per_lot)
       if target_bound < volume_min: REJECT_LOT_001
       n = floor((target_bound - volume_min) / volume_step)   // exact Decimal integer floor
       candidate = volume_min + n * volume_step
7. Assert final invariants:
   R_trade(candidate) <= effective_max_risk
   margin(candidate) <= free_margin_after_buffer
   volume_min <= candidate <= min(volume_max, symbol_volume_limit)
   (candidate - volume_min) % volume_step == 0
```

---

## 4. پروفایل‌های سه‌گانه ریسک (Engineering Defaults روی حساب $2,000)

| پارامتر | حفاظت سرمایه | عادی (`Normal` — پیش‌فرض مصوب Demo) | رشد کنترل‌شده |
|---|---:|---:|---:|
| ریسک هدف هر معامله | `0.10%` ($2.00) | `0.20%` ($4.00) | `0.35%` ($7.00) |
| سقف ریسک هر معامله | `0.20%` ($4.00) | `0.35%` ($7.00) | `0.50%` ($10.00) |
| سقف ریسک باز پرتفوی | `0.50%` ($10.00) | `1.00%` ($20.00) | `1.50%` ($30.00) |
| هشدار Drawdown (`E1`) | `2.0%` | `3.0%` | `4.0%` |
| کاهش ریسک | `3.0%` | `4.5%` | `6.0%` |
| توقف ورود جدید (`E2`) | `4.0%` | `6.0%` | `8.0%` |
| حفاظت سخت (`E3`) | `5.0%` | `7.0%` | `10.0%` |

---

## 5. ماتریس تست‌های مرزی (وضعیت فعلی همه: `NOT IMPLEMENTED`)
- `TST-VOL-01`: `min=0.10, step=0.25, upper=0.30` → `0.10` (نه `0.25`)
- `TST-VOL-02`: `min=0.10, step=0.25, upper=0.60` → `0.60`
- `TST-VOL-03`: `min=0.03, step=0.03, upper=0.06` → `0.06` (نه `0.030303`)
- `TST-VOL-04`: `min=0.05, step=0.05, upper=0.149` → `0.10`
- `TST-VOL-05`: `min=0.01, step=0.01, upper=0.0099` → `REJECT_LOT_001`
- `TST-VOL-06`: `risk_per_lot = 0` → `REJECT_INVALID_SPEC`
- `TST-VOL-07`: `Normal Mode`, `fixed_demo_lot=0.01`, `equity: 2000 → 5000` → ثابت `0.01` (`LOT-003`)
- `TST-VOL-08`: `max_vol=0.20, symbol_limit=0.15` → محدود به `0.15`
- `TST-VOL-09`: `free_margin` ناکافی → محدود/رد بر اساس مارجین
- `TST-VOL-10`: مقایسه حالت `EXECUTABLE_PRICE_BASIS` در برابر `MID_OR_SIGNAL_PRICE_BASIS` → اثبات عدم Double-Counting Spread
- `TST-VOL-11`: وجود فیلد `UNKNOWN` در `BrokerCapabilityProfile` → رد قطعی معامله
