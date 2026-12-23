# Phases 5–7 — هوش بازار، استراتژی، رابط نهایی فارسی و صلاحیت‌سنجی Demo/Live

**وضعیت:** نقشه راه مرجع — اجرا پس از عبور از `Gate D` و `Gate E`.

---

## 1. Phase 5 — هوش بازار، استراتژی، پرتفوی و هوش مصنوعی (`P1–P6`)

- **`P1` Market Data & Quality:** دریافت Tick/Bar از MT5، نرمال‌سازی، کنترل Clock/Timestamp، تشخیص Gap/Stale/Duplicate؛ داده نامعتبر → `NO_TRADE`.
- **`P2` Multi-Layer Market Intelligence:** Trend، Momentum، Volatility، Market Structure، Liquidity Proxy، Multi-Timeframe، Correlation، Event Risk و Market Regime با `Feature Version` و عدم قطعیت.
- **`P3` Alpha & Predictive Intelligence:** خروجی دارای `Model ID/Version`, `Data Version`, `Feature Version`, `Horizon`, `Calibration Status` و `Uncertainty`. **Raw Confidence هرگز مجوز افزایش لات نیست.**
- **`P4` Multi-Strategy Engine:** فقط تولید `StrategySignal` (`IFC-04`)؛ **ممنوعیت مطلق دسترسی مستقیم به MT5.**
- **`P5` Portfolio Construction:** پیشنهاد تخصیص ریسک، همبستگی، تمرکز ارز و Stress Test؛ اختیار تأیید/رد نهایی با `P7`.
- **`P6` FTAI (۸ نقش مشورتی):** Investment, Quant Portfolio, Trading Strategy, Execution, Performance, Risk/Stress, **Independent Challenge**, Unified Assessment. کاملاً مشورتی بدون اختیار سفارش.

**معیار خروج (`Gate F`):** شواهد Out-of-Sample، Walk-Forward، Purged/Embargo، Monte Carlo، Cost Sensitivity و ثبات رژیم‌ها؛ عدم وجود مسیر Bypass از استراتژی/AI به `P7/P8`.

---

## 2. Phase 6 — حاکمیت، پایداری (`P10–P14`) و رابط نهایی فارسی/RTL (`P15`)

### الزامات Backend (`P10–P14`)
- **`P10` Profitability & Performance:** `EV_net = P_win × AvgWin - P_loss × AvgLoss - AllCosts` قابل ردیابی به `P9`.
- **`P11` Research Lab:** کاملاً ایزوله از محیط Live؛ هیچ نتیجه تحقیقی خودکار Live نمی‌شود.
- **`P12` Model Governance:** Registry، Drift Monitoring، Promotion/Demotion، Rollback و Lineage.
- **`P13` Security & Audit:** DPAPI، RBAC، Local Auth، Replay Protection، Secret Scan و Audit Trail کامل.
- **`P14` Monitoring & DR:** Watchdog، Heartbeat، Crash Recovery، Backup/Restore رمزگذاری‌شده و Runbookهای ۱۴گانه (Spec Sec.17).

### الزامات قطعی UI/UX نهایی (`P15`)
1. **زبان پیش‌فرض:** فارسی (`lang="fa"`).
2. **جهت واقعی:** `dir="rtl"` در کل پوسته، Sidebar در سمت راست، فرم‌ها و جداول راست‌چین.
3. **اعداد و شناسه‌های فنی:** نمایش موضعی `LTR` با `tabular-nums` برای قیمت‌ها، درصدها، Ticket و UUIDها.
4. **فونت پیش‌فرض:** «پیدا (Peyda)» از منبع قانونی و مجاز (عدم جعل یا بارگذاری از منبع نامطمئن).
5. **تم:** روشن و تیره (`Light / Dark Design System`) با انیمیشن‌های ظریف و سریع.
6. **منوی اصلی فارسی (۱۵ بخش):** داشبورد، مرکز معاملات، حساب‌ها و بروکرها، مدیریت MT5، بازار و تحلیل، استراتژی‌ها، پرتفوی و تخصیص سرمایه، مرکز مدیریت ریسک، سفارش‌ها و پوزیشن‌ها، حسابداری و عملکرد، آزمایشگاه تحقیق و بهینه‌سازی، مدیریت مدل‌های هوش مصنوعی، مرکز هشدارها، امنیت و ممیزی، تنظیمات سیستم.
7. **برچسب شفاف وضعیت واقعی هر ماژول:** `عملیاتی`، `متصل اما غیرفعال`، `در حال اجرا`، `نیازمند بررسی`، `قطع ارتباط`، `پیاده‌سازی نشده`، `فقط نمایشی`، `تست‌نشده`.
8. **تفکیک منبع داده در داشبورد:** `LIVE`، `DEMO`، `SIMULATED`، `HISTORICAL`، `UNAVAILABLE` (بدون نمایش هیچ داده Mock به‌عنوان واقعی).
9. **مدیریت MT5 از داخل AFTS:** فقط زمانی فعال شود که Backend و مجوزهای واقعی پیاده‌سازی شده‌اند (وضعیت ترمینال، شروع/توقف، حساب فعال، نمادها، مشخصات واقعی بروکر، سفارش‌ها/پوزیشن‌ها، وضعیت EA و ارتباط Python).

---

## 3. Phase 7 — آزمون جامع، صلاحیت‌سنجی Demo (۹۰ روز) و Release Gates

### نقشه Release Gates (`A` تا `H`)
| Gate | فاز مرتبط | شرط عبور | وضعیت فعلی |
|---|---|---|---|
| `Gate A` | Phase 0 Audit & Contracts | تصویب گزارش آمادگی و قراردادها توسط مالک | `BLOCKED` |
| `Gate B` | Phase 2 MT5 Read-only | تأیید اتصال واقعی Read-only روی Windows و `P1.5` | `PENDING` |
| `Gate C` | Phase 3 Risk & Ledger | پاس‌شدن `RSK`, `LOT`, `CFG`, `RSK-002`, `RSK-012` | `PENDING` |
| `Gate D` | Phase 4 Execution | تأیید `Order State Machine` و `EA Local Guard` روی Demo | `PENDING` |
| `Gate E` | Phase 4 Emergency & Recovery | پاس‌شدن `EMG-001..018` و بازیابی پس از Crash/Restart | `PENDING` |
| `Gate F` | Phase 5 Strategy & AI | شواهد OOS/Walk-Forward/Cost Sensitivity کافی | `PENDING` |
| `Gate G` | Phase 7 Demo & Broker Qual | حداقل **90 روز Demo واقعی** + Broker Qualification کامل (Spec Sec.15) | `PENDING` |
| `Gate H` | Live Activation | **تأیید صریح کتبی مالک** برای سرمایه واقعی | `PENDING` |

### نکته حیاتی
عبور زمان به‌تنهایی `Gate G` را پاس نمی‌کند؛ اگر شواهد ناقص باشد، دوره Demo تمدید می‌شود. همچنین هیچ سودآوری، نرخ برد یا حداکثر Drawdown از پیش تضمین نمی‌شود.

---

## 4. نقشه وابستگی کلان (Dependency Graph)

```text
Phase 0 (Audit & Phase Reports)
   └─▶ Phase 1 (Python Monolith + PostgreSQL/Alembic + CI + Decimal Fix + ADR)
         └─▶ Phase 2 (MT5 Read-only + P1.5 + IFC-07 TCP/HMAC/DPAPI on Windows) [Gate B]
               └─▶ Phase 3 (P0 + P7 Atomic DB Reservation + P9 Unitized NAV Ledger) [Gate C]
                     └─▶ Phase 4 (P8 Order SM + EA Guard + Emergency E0-E4/R) [Gate D & E]
                           └─▶ Phase 5 (P1-P6 Intel, Strategy, Portfolio, FTAI) [Gate F]
                                 └─▶ Phase 6 (P10-P14 Gov/DR + Persian RTL/Peyda UI)
                                       └─▶ Phase 7 (E2E + 90-day Demo + Broker Qual) [Gate G -> Gate H]
```
