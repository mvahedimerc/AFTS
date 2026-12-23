# Phase 4 — ماتریس ۱۳ وضعیت `Order State Machine` (`P8`) و `Emergency Controller`

**نسخه سند:** 1.1 (منطبق با نقشه راه رسمی ۷ فازی — `Gate D` و `Gate E`)
**وضعیت:** سند طراحی مرجع — اجرا نشده (فقط روی **Demo** پس از عبور از `Gate C`).
**پیش‌نیاز:** تکمیل و قبولی `P0`, `P7`, `P9` (`Gate C`) و پایه‌های Monitoring/Recovery ایجادشده در Phase 1.

---

## 1. ماتریس رسمی انتقال‌های ۱۳ وضعیت Order State Machine (`ARR-008`)

وضعیت‌ها: `CREATED`, `VALIDATED`, `AUTHORIZED`, `SUBMITTED`, `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `UNKNOWN`, `RECONCILING`.

| وضعیت فعلی | انتقال‌های مجاز | Guard / اثر روی `RiskReservation` | رویداد محرک |
|---|---|---|---|
| `CREATED` | `VALIDATED`, `REJECTED` | اعتبارسنجی قرارداد و `idempotency_key` | `ORDER_VALIDATE` |
| `VALIDATED` | `AUTHORIZED`, `REJECTED`, `EXPIRED` | رزرو اتمیک و صدور `RiskAuthorization` | `RISK_DECISION` |
| `AUTHORIZED` | `SUBMITTED`, `EXPIRED`, `CANCELLED`, `REJECTED` | بازبینی مجدد انقضا و `EA Local Guard`؛ پیوند به `order_id` | `EXEC_DISPATCH` |
| `SUBMITTED` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | پاسخ واقعی بروکر یا Timeout (`10s`)؛ **حفظ رزرو در `UNKNOWN`** | `BROKER_ACK` / `TIMEOUT` |
| `ACKNOWLEDGED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`, `REJECTED`, `UNKNOWN` | رویداد Fill/Cancel یا قطع ارتباط | `BROKER_EVENT` / `DISCONNECT` |
| `PARTIALLY_FILLED` | `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `UNKNOWN` | تبدیل اتمیک بخش Fillشده از `reserved` به `open_risk` | `DEAL_FILL` / `CANCEL_REQ` |
| `CANCEL_PENDING` | `CANCELLED`, `PARTIALLY_FILLED`, `FILLED`, `REJECTED`, `UNKNOWN` | تأیید بروکر یا Timeout؛ حفظ رزرو باقی‌مانده تا پاسخ قطعی | `CANCEL_RESULT` / `TIMEOUT` |
| `UNKNOWN` | **`RECONCILING` (فقط!)** | **ممنوعیت مطلق Retry، ارسال مجدد یا آزادسازی رزرو** | `START_RECONCILE` |
| `RECONCILING` | `ACKNOWLEDGED`, `PARTIALLY_FILLED`, `FILLED`, `CANCELLED`, `REJECTED`, `EXPIRED`, `UNKNOWN` | تطبیق قطعی با MT5 (`Orders` + `Deals` + `Positions`) | `RECONCILE_RESULT` |
| `FILLED` | *(وضعیت پایانی — Terminal)* | `CONSUMED` + ثبت کامل در `open_risk` و `P9 Ledger` | — |
| `REJECTED` | *(وضعیت پایانی — Terminal)* | آزادسازی اتمیک `remaining_reserved` (صفر Fill) | — |
| `CANCELLED` | *(وضعیت پایانی — Terminal)* | آزادسازی فقط بخش پرنشده پس از تأیید بروکر | — |
| `EXPIRED` | *(وضعیت پایانی — Terminal)* | آزادسازی `remaining_reserved` پس از تأیید عدم اجرا | — |

### انتقال‌های اکیداً ممنوع
- `UNKNOWN → SUBMITTED` (نقض اصل No Blind Retry)
- `UNKNOWN → CREATED` / `AUTHORIZED`
- هرگونه خروج از وضعیت‌های پایانی (`FILLED`, `CANCELLED`, `REJECTED`, `EXPIRED`).

---

## 2. `Emergency Controller` واقعی (فراتر از Policy Visualizer فعلی)

- **اصل حاکم:** `Emergency Stop` به‌صورت پیش‌فرض `Close All` نیست؛ ابتدا ورود جدید قفل و سپس هر پوزیشن مستقل ارزیابی می‌شود.
- **حالت‌ها:** `E0 NORMAL` · `E1 CAUTION` · `E2 ENTRY FREEZE` · `E3 CONTROLLED RISK REDUCTION` (پس از Hard DD + حداقل **30 دقیقه** آرامش پس از Reconciliation) · `E4 CRITICAL PROTECTION` (مالی: Recovery Checklist؛ امنیتی/Mandate: **قفل تا تأیید مالک**) · `R RECOVERY / RECONCILIATION`.
- **معیار فعال‌سازی DD:** تطبیق با سند `Phase-03` (`ADR-0005`: پایش `DD_equity` و `DD_perf` — معیار سخت‌گیرانه‌تر برای حفاظت).
- **طبقه‌بندی پوزیشن‌ها:** `P-GREEN (HOLD)`، `P-AMBER (HOLD / TIGHTEN SL)`، `P-RED (REDUCE / SELECTIVE CLOSE)` با فرمول `CloseVolume = CurrentVolume - RequiredRemainingVolume` روی نردبان معتبر `Volume = MinVolume + n × VolumeStep`، `P-BLACK (FULL CLOSE / EXIT_PENDING)`.
- **اولویت کاهش ریسک:** (1) غیرمجاز ← (2) بدون SL معتبر ← (3) خطر فوری Margin ← (4) ریسک بیش از مجوز ← (5) Stress/Exposure بالا ← (6) نقض شرط استراتژی ← (7) سایر.
- **Missing SL:** تشخیص در چرخه پایش بعدی؛ حداکثر `3` تلاش اولیه (~`2s`)؛ در صورت عدم اصلاح → خروج مجاز یا `EXIT_PENDING`.
- **Margin Defaults (قابل اعتبارسنجی با Stop Out واقعی بروکر):** Warning `500%` · Risk Reduction `300%` · Critical `200%` · Immediate Critical `150%`.

---

## 3. معیارهای پذیرش (`Gate D` و `Gate E` — وضعیت فعلی همه: `NOT IMPLEMENTED`)
- `RSK-007`, `RSK-008`, `CON-001..006`, `EMG-001..018` (به‌ویژه `EMG-013 No Blind Close All` و `EMG-018 Duplicate Emergency Action`).
