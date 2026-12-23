# Phase 4 — ماتریس ۱۳ وضعیت `Order State Machine` (`P8`) و `Emergency Controller`

**وضعیت:** سند طراحی مرجع — اجرا نشده (فقط روی **Demo** پس از عبور از `Gate C`).
**پیش‌نیاز:** `P7` و `P9` کامل و آزمون‌شده.

---

## 1. ماتریس رسمی انتقال‌های ۱۳ وضعیت Order State Machine (`ARR-008`)

وضعیت‌ها: `CREATED`, `VALIDATED`, `AUTHORIZED`, `SUBMITTED`, `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `UNKNOWN`, `RECONCILING`.

| وضعیت فعلی | انتقال‌های مجاز | Guard / شرط | رویداد محرک |
|---|---|---|---|
| `CREATED` | `VALIDATED`, `REJECTED` | اعتبارسنجی قرارداد و idempotency | `ORDER_VALIDATE` |
| `VALIDATED` | `AUTHORIZED`, `REJECTED`, `EXPIRED` | صدور `RiskAuthorization` و `Reservation` معتبر | `RISK_DECISION` |
| `AUTHORIZED` | `SUBMITTED`, `EXPIRED`, `CANCELLED`, `REJECTED` | بازبینی مجدد انقضا و `EA Local Guard` | `EXEC_DISPATCH` |
| `SUBMITTED` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | پاسخ واقعی بروکر یا Timeout (`10s`) | `BROKER_ACK` / `TIMEOUT` |
| `ACKNOWLEDGED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `REJECTED`, `UNKNOWN` | رویداد واقعی Fill/Cancel یا قطع ارتباط | `BROKER_EVENT` / `DISCONNECT` |
| `PARTIALLY_FILLED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `UNKNOWN` | به‌روزرسانی حجم واقعی از MT5 | `DEAL_FILL` / `CANCEL_REQ` |
| `CANCEL_PENDING` | `CANCELLED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | تأیید بروکر یا Timeout | `CANCEL_RESULT` / `TIMEOUT` |
| `UNKNOWN` | **`RECONCILING` (فقط!)** | **ممنوعیت مطلق Retry یا ارسال مجدد** | `START_RECONCILE` |
| `RECONCILING` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `CANCELLED`, `REJECTED`, `EXPIRED`, `UNKNOWN` | تطبیق قطعی با MT5 (`Orders` + `Deals` + `Positions`) | `RECONCILE_RESULT` |
| `FILLED` | *(وضعیت پایانی — Terminal)* | — | — |
| `REJECTED` | *(وضعیت پایانی — Terminal)* | آزادسازی اتمیک `RiskReservation` | — |
| `CANCELLED` | *(وضعیت پایانی — Terminal)* | آزادسازی باقی‌مانده `RiskReservation` | — |
| `EXPIRED` | *(وضعیت پایانی — Terminal)* | آزادسازی `RiskReservation` | — |

### انتقال‌های اکیداً ممنوع (Fail Closed + Audit Event)
- `UNKNOWN → SUBMITTED` (نقض اصل No Blind Retry!)
- `UNKNOWN → CREATED` / `AUTHORIZED`
- هرگونه بازگشت از وضعیت‌های پایانی (`FILLED`, `CANCELLED`, `REJECTED`, `EXPIRED`) به وضعیت فعال.

---

## 2. `Emergency Controller` واقعی (فراتر از Policy Visualizer نمایشی)

### اصل حاکم
**Emergency Stop به‌صورت پیش‌فرض `Close All` نیست.** ابتدا افزایش ریسک متوقف می‌شود، سپس هر پوزیشن مستقل ارزیابی می‌گردد.

### حالت‌های شش‌گانه
| کد | نام | ورود جدید | رفتار اصلی | شرط بازیابی |
|---|---|---|---|---|
| `E0` | `NORMAL` | مجاز (با مجوز `P7`) | عملیات و پایش عادی | حالت پایه |
| `E1` | `CAUTION` | مجاز با فیلتر سخت‌تر | پایش فشرده در هشدار DD / Spread غیرعادی / افت کیفیت داده | بازگشت خودکار پس از رفع علت |
| `E2` | `ENTRY FREEZE` | **ممنوع** | لغو سفارش‌های افزایش‌دهنده Exposure، حفظ SL/TP، ارزیابی تمام پوزیشن‌ها | رفع علت + Reconciliation کامل |
| `E3` | `CONTROLLED RISK REDUCTION` | **ممنوع** | در Hard DD: ارزیابی تمام پوزیشن‌ها و کاهش/خروج انتخابی مرحله‌ای با بازخوانی MT5 پس از هر اقدام | رفع علت + Reconciliation + ارزیابی ریسک + **حداقل 30 دقیقه آرامش** |
| `E4` | `CRITICAL PROTECTION` | **ممنوع** | خطر فوری Stop Out / پوزیشن بی‌دفاع: خروج مجاز بدون وتوی دائمی Spread؛ در صورت عدم امکان: `EXIT_PENDING` | مالی: Recovery Checklist کامل · امنیتی/Mandate: **قفل تا تأیید مالک** |
| `R` | `RECOVERY / RECONCILIATION` | **ممنوع** | تطبیق کامل حساب، سفارش‌ها، پوزیشن‌ها، SL/TP و Ledger با MT5 و حل تمام `UNKNOWN`ها | بازگشت مرحله‌ای به `E0` |

### طبقه‌بندی پوزیشن‌ها و اولویت کاهش ریسک
- **`P-GREEN`:** `HOLD` (مجوز معتبر، SL سالم، ریسک و مارجین کنترل‌شده).
- **`P-AMBER`:** `HOLD / TIGHTEN SL` (حفاظت بیشتر بدون افزایش ریسک).
- **`P-RED`:** `REDUCE / SELECTIVE CLOSE` با فرمول `CloseVolume = CurrentVolume - RequiredRemainingVolume` و رعایت دقیق نردبان `Volume = MinVolume + n × VolumeStep`.
- **`P-BLACK`:** `FULL CLOSE / EXIT_PENDING` (هرگز بدون تأیید بروکر بسته فرض نشود).

**ترتیب اولویت:** (1) پوزیشن غیرمجاز ← (2) بدون SL معتبر ← (3) خطر فوری Margin ← (4) ریسک بیش از Authorization ← (5) سهم بالای Stress/Exposure ← (6) نقض شرط استراتژی ← (7) سایر پوزیشن‌ها.

### Missing SL و Margin Defaults
- تشخیص حداکثر در چرخه پایش بعدی؛ حداکثر `3` تلاش اولیه اصلاح SL (~`2s`)؛ اگر حل نشد → طبقه‌بندی بحرانی و تلاش خروج مجاز.
- آستانه‌های داخلی Margin Level (قابل اعتبارسنجی با Stop Out واقعی بروکر): Warning `500%`، Risk Reduction `300%`، Critical `200%`، Immediate Critical `150%`.

---

## 3. تست‌های پذیرش (`Gate D` & `Gate E`)
- `RSK-007` (UNKNOWN)، `RSK-008` (Partial Fill)، `CON-001..006`.
- `EMG-001` تا `EMG-018` (به‌ویژه `EMG-013 No Blind Close All` و `EMG-018 Duplicate Emergency Action`).
