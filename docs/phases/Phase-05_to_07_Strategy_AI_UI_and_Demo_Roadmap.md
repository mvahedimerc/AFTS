# Phases 5–7 — بسته‌های اجرایی `5A–5G`، حاکمیت عملیاتی، UI فارسی و صلاحیت‌سنجی Demo

> **منبع مرجع واحد (Single Source of Truth):** جزئیات کامل این خلاصه در `docs/development/AFTS_Implementation_Roadmap.md` و `docs/testing/AFTS_Test_Strategy_and_Results.md` ثبت شده‌اند (`ADR-0001`).

## 1. Phase 5 — بسته‌های کاری مستقل (`5A` تا `5G`)
- **`5A` Data Quality & Historical (`P1`):** دریافت Tick/Bar، کنترل Clock/Gap/Stale/Duplicate و Cold Start `Spread/MAD`.
- **`5B` Market Intel & Features (`P2`):** روند، مومنتوم، نوسان، ساختار، نقدشوندگی، MTF، همبستگی و رژیم بدون Look-ahead.
- **`5C` Strategy Framework (`P4`):** هویت/نسخه، حاکمیت پارامتر، Entry/Exit/SL/TP، هزینه، بازنشستگی/Rollback. فقط تولید `StrategySignal`؛ صفر دسترسی مستقیم MT5.
- **`5D` Portfolio Construction (`P5`):** تخصیص بودجه، همبستگی، تمرکز ارز و Stress Test؛ اختیار رد/تأیید نهایی با `P7`.
- **`5E` Predictive Intelligence (`P3`):** اختیاری (روش قطعی در صورت برتری مقدم است)؛ کالیبراسیون و عدم قطعیت الزامی؛ Raw Confidence هرگز حجم را افزایش نمی‌دهد.
- **`5F` FTAI Advisory (`P6`):** هشت نقش مشورتی شامل `Independent Challenge`؛ ممنوعیت تغییر Mandate/Risk/Order/Live (`ADR-0008`).
- **`5G` Research & Validation (`P11`):** محیط ایزوله Backtest، OOS، Walk-Forward، Purged/Embargo، Monte Carlo، Parameter Sensitivity، Cost Stress و کنترل Survivorship/Overfitting. (`Gate F`.)

## 2. Phase 6 — عملیات کامل، عملکرد، حاکمیت و رابط فارسی (`P10–P15`)
- **`P10–P14`:** تکمیل `EV_net`/Performance (`TWR`/`DD_perf`/`MWR`)، حاکمیت تحقیق و مدل، امنیت/Audit و Watchdog/Encrypted Backup/14 Runbooks (پایه‌های Logging/Health/Recovery از Phase 1 فعال بوده‌اند).
- **`P15` Persian Cockpit:** فقط پس از پایداری APIهای Backend؛ `lang="fa"`، `dir="rtl"` واقعی، Sidebar راست، فونت قانونی **پیدا (Peyda)** (`OWN-004`)، نمایش `LTR`/`tabular-nums` برای اعداد مالی، تم روشن/تیره، برچسب منبع داده (`LIVE/DEMO/SIMULATED/HISTORICAL/UNAVAILABLE`) و کنترل واقعی MT5.

## 3. Phase 7 — صلاحیت‌سنجی نهایی، Demo حداقل ۹۰ روزه و Release Gates (`G`/`H`)
- آزمون E2E، Failure Injection، Security Testing، Recovery Drills، Strategy Qualification و **Broker Qualification** کامل (Spec Sec.15 از جمله تست واقعی برداشت).
- حداقل **90 روز عملیات خودکار Demo**؛ در صورت کمبود شواهد تمدید می‌شود.
- **`Gate H` (Live):** غیرفعال باقی می‌ماند تا تصویب صریح و کتبی مالک صادر شود.
