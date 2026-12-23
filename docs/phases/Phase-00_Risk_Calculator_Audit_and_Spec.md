# Phase 0 — کالبدشکافی دقیق RiskCalculator و مشخصات ریاضی محاسبه حجم و ریسک

**وضعیت:** سند مرجع طراحی — کد `src/components/RiskCalculator.tsx` هنوز اصلاح نشده است.
**وابستگی:** زیرسامانه `P7 (Independent Portfolio Risk Authority)` و `P1.5 (Broker Capability Profile)`.
**اولویت:** بحرانی (`CRITICAL` — یافته `ARR-011`).

---

## 1. باگ‌های اثبات‌شده در `src/components/RiskCalculator.tsx` فعلی

### باگ 1 — نقض نردبان حجم بروکر (`floorToStep`, خطوط 5–9)
کد فعلی:
```ts
function floorToStep(value: number, step: number): number {
  if (step <= 0 || !Number.isFinite(value)) return 0;
  const factor = Math.round(1 / step);
  return Math.floor(value * factor + 1e-9) / factor;
}
```
- این تابع به `volumeMin` لنگر نمی‌زند.
- **مثال نقض واقعی:** با `volumeMin = 0.10` و `volumeStep = 0.25` حجم‌های معتبر بروکر `0.10, 0.35, 0.60, 0.85, ...` هستند. برای `value = 0.30` تابع فعلی عدد **نامعتبر `0.25`** برمی‌گرداند.

### باگ 2 — خطای فاحش `Math.round(1 / step)` روی گام‌های غیریکانی
- برای `step = 0.03`: مقدار `1 / 0.03 = 33.3333...` به `33` گرد می‌شود.
- خروجی `floorToStep(0.06, 0.03)` برابر `Math.floor(1.98 + 1e-9) / 33 = 0.03030303...` خواهد بود که کاملاً غلط است.
- خطای مشابه برای گام‌های `0.07`, `0.15`, `0.30` و امثال آن رخ می‌دهد.

### باگ 3 — اتکا به Floating Point (IEEE-754) و `+ 1e-9`
- استفاده از `number` باینری همراه با `+ 1e-9` می‌تواند در نقاط مرزی عدد را به‌سمت بالا هل دهد و سقف ریسک را نقض کند.
- تمام محاسبات مالی و حجمی در Backend باید با `decimal.Decimal` (و در آینه Frontend با `Fixed-Point / BigInt` یا کتابخانه `Decimal` معتبر) انجام شوند.

### باگ 4 — تقسیم بر صفر و `NaN` (خط 54)
- اگر `perLotRisk === 0` شود، `effectiveMaxAllowed / perLotRisk` برابر `Infinity` و خروجی `actualRisk` برابر `NaN` می‌شود.

### باگ 5 — اسکیل خودکار در `Normal Mode` (برخلاف `LOT-003`)
- طبق سند Spec P7، در حالت `Normal Mode` طی Demo باید از حجم ثابت محافظه‌کارانه برای هر `Symbol + Strategy + Timeframe` استفاده شود و رشد Equity نباید لات را خودکار زیاد کند.
- کد فعلی در خطوط 51–54 حجم `Normal Mode` را بر اساس `equity * 0.20%` محاسبه و با رشد سرمایه بزرگ می‌کند.

### باگ 6 — فیلدهای حیاتی غایب
در نسخه فعلی موارد زیر مدل‌سازی نشده‌اند:
- `volume_max` و `symbol_volume_limit`
- `free_margin` و `margin_per_lot`
- `contract_size`، `tick_size`، `tick_value` و `profit_calculation_mode`
- تبدیل ارز سود/زیان به ارز حساب (`account_currency`)
- تفکیک کمیسیون ثابت/یک‌طرفه/رفت‌وبرگشت و مدت‌زمان نگهداری Swap

### باگ 7 — اعتبارسنجی ورودی و نمایش رقم اعشار
- ورودی خالی یا `NaN` به‌صورت خاموش به `0` تبدیل می‌شود.
- نمایش خط 357 با `.toFixed(2)` سخت‌کد شده و دقت‌های 3 رقمی (مثل `0.001`) را مخفی می‌کند.

### باگ 8 — ریسک واگرایی Frontend از Backend
- `RiskCalculator.tsx` نباید مرجع تصمیم نهایی باشد؛ مرجع قطعی محاسبه ریسک در `P7` (Python) و کنترل محلی `EA` (MQL5) قرار می‌گیرد.

---

## 2. الگوریتم رسمی و قطعی محاسبه حجم و ریسک (`Decimal`)

### فرمول پایه ریسک (Spec P7)
```text
R_trade = Volume × LossPerVolumeAtSL
        + Commission (round-trip)
        + SpreadCost
        + SwapAllowance
        + SlippageBuffer
        + ExecutionUncertaintyBuffer
        + FixedCosts
```

### مراحل اجباری الگوریتم (Fail-Closed)
1. **اعتبارسنجی ورودی‌ها:** تمام مقادیر باید متناهی (`finite`) و نامنفی باشند؛ همچنین `volume_step > 0`، `volume_max >= volume_min >= 0`، `symbol_volume_limit >= volume_min` و `loss_per_lot_at_sl > 0`. در غیر این صورت رد قطعی: `REJECT_INVALID_SPEC`.
2. **محاسبه بودجه مجاز مؤثر:**
   ```text
   remaining_portfolio_budget = max(0, open_portfolio_cap - open_portfolio_risk)
   effective_max_risk = min(max_risk_per_trade, remaining_portfolio_budget)
   ```
   اگر `effective_max_risk <= fixed_costs` → `REJECT_PORTFOLIO_CAP`.
3. **محاسبه ریسک و مارجین به ازای هر 1.00 لات:**
   `risk_per_lot = loss_per_lot_at_sl + commission_rt + spread_cost + swap_allowance + slippage_buf + exec_uncert_buf`
   *(گردکردن هزینه‌ها و ریسک همیشه به سمت بالا: `ROUND_CEILING`)*
4. **مرز بالای مجاز حجم:**
   ```text
   max_vol_risk   = (effective_max_risk - fixed_costs) / risk_per_lot
   max_vol_margin = free_margin_after_buffer / margin_per_lot   (if margin_per_lot > 0)
   upper_bound    = min(volume_max, symbol_volume_limit, max_vol_risk, max_vol_margin)
   ```
5. **کنترل `LOT-001`:** اگر `upper_bound < volume_min` → **رد قطعی (`REJECT_LOT_001`)**. حجم هرگز برای رسیدن به حداقل بروکر به سمت بالا گرد نمی‌شود.
6. **انتخاب حجم بر اساس پروفایل:**
   - **Normal Mode (در Demo با `fixed_demo_lot`):** باید `fixed_demo_lot` دقیقاً روی نردبان `volume_min + n × volume_step` باشد و `fixed_demo_lot <= upper_bound`؛ در غیر این صورت رد می‌شود (`LOT-003` تضمین می‌شود).
   - **Capital Preservation:** `candidate = volume_min` (چون در گام 5 با `upper_bound` چک شده است).
   - **Controlled Growth:**
     ```text
     target_bound = min(upper_bound, (target_risk_per_trade - fixed_costs) / risk_per_lot)
     if target_bound < volume_min: REJECT_LOT_001
     n = floor((target_bound - volume_min) / volume_step)   // تقسیم صحیح Decimal
     candidate = volume_min + n × volume_step
     ```
7. **Invariants نهایی (Assertions قبل از صدور مجوز):**
   - `R_trade(candidate) <= effective_max_risk`
   - `margin(candidate) <= free_margin_after_buffer`
   - `volume_min <= candidate <= min(volume_max, symbol_volume_limit)`
   - `(candidate - volume_min) % volume_step == 0` (باقی‌مانده دقیق `Decimal('0')`)

---

## 3. پروفایل‌های سه‌گانه ریسک (Engineering Defaults — مبنای حساب 2,000 USD)

| پارامتر | حفاظت سرمایه (`Capital Preservation`) | عادی (`Normal`) | رشد کنترل‌شده (`Controlled Growth`) |
|---|---:|---:|---:|
| ریسک هدف هر معامله | `0.10%` ($2.00) | `0.20%` ($4.00) | `0.35%` ($7.00) |
| سقف ریسک هر معامله | `0.20%` ($4.00) | `0.35%` ($7.00) | `0.50%` ($10.00) |
| سقف ریسک باز پرتفوی | `0.50%` ($10.00) | `1.00%` ($20.00) | `1.50%` ($30.00) |
| هشدار DD (`E1`) | `2.0%` ($40.00) | `3.0%` ($60.00) | `4.0%` ($80.00) |
| کاهش ریسک | `3.0%` ($60.00) | `4.5%` ($90.00) | `6.0%` ($120.00) |
| توقف ورود جدید (`E2`) | `4.0%` ($80.00) | `6.0%` ($120.00) | `8.0%` ($160.00) |
| توقف سخت (`E3`) | `5.0%` ($100.00) | `7.0%` ($140.00) | `10.0%` ($200.00) |

> این مقادیر پیش‌فرض‌های مهندسی هستند و هیچ سقف ریسکی تضمین نمی‌کند که در Gap، Slippage یا خرابی زیرساخت زیان واقعی از آن عبور نکند.

---

## 4. ماتریس تست‌های مرزی الزامی (`LOT` / `RSK` Regression Suite)

| شناسه | ورودی آزمون | خروجی مورد انتظار |
|---|---|---|
| `TST-VOL-01` | `min=0.10, step=0.25, upper=0.30` | `0.10` (هرگز `0.25` تولید نشود) |
| `TST-VOL-02` | `min=0.10, step=0.25, upper=0.60` | `0.60` (نردبان: `0.10, 0.35, 0.60`) |
| `TST-VOL-03` | `min=0.03, step=0.03, upper=0.06` | `0.06` (نه `0.030303`) |
| `TST-VOL-04` | `min=0.05, step=0.05, upper=0.149` | `0.10` (عدم گردکردن به بالا به `0.15`) |
| `TST-VOL-05` | `min=0.01, step=0.01, upper=0.0099` | `REJECT_LOT_001` |
| `TST-VOL-06` | `min=0.01, step=0.01, risk_per_lot=0` | `REJECT_INVALID_SPEC` (بدون `Infinity`/`NaN`) |
| `TST-VOL-07` | `Normal Mode`, `fixed_demo_lot=0.01`, `equity` از `2000` به `5000` | حجم ثابت `0.01` بماند (`LOT-003`) |
| `TST-VOL-08` | `max_vol=0.20, symbol_limit=0.15, upper_risk=1.00` | محدود به `0.15` |
| `TST-VOL-09` | `free_margin` ناکافی با وجود بودجه ریسک کافی | محدود/رد بر اساس مارجین |

---

## 5. قاعده Spread/MAD و Cold Start (`ARR-009`)
- `SpreadLimit = min(StrategyCostLimit, MedianSpread + 3 × MAD)`
- پارامتر قابل تنظیم `spread_min_samples` (پیش‌فرض مهندسی: `100` Quote معتبر به تفکیک Symbol و Session — نه حقیقت جهانی).
- اگر `sample_count < spread_min_samples`: وضعیت صریح `COLD_START` و اعمال `NO_TRADE` (یا حد محافظه‌کارانه مصوب و ثبت‌شده).
- اگر `MAD == 0`: استفاده از `StrategyCostLimit` با برچسب `LOW_VARIANCE_FALLBACK`.
- **استثنا:** Spread بالا نباید خروج اضطراری ضروری (`E3/E4`) را به‌طور نامحدود متوقف کند.
