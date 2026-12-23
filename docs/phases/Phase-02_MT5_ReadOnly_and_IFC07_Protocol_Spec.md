# Phase 2 — مشخصات اتصال Read-Only به MT5، پروتکل `IFC-07` و کشف قابلیت بروکر (`P1.5`)

**وضعیت:** سند طراحی مرجع — اجرا نشده (نیازمند عبور از `Phase 1` و دسترسی به ماشین **Windows + MT5 Demo**).
**قانون مطلق:** در این فاز **هیچ سفارش واقعی یا آزمایشی ارسال نمی‌شود.**

---

## 1. پروتکل محلی `Python–MQL5` (`IFC-07`)

### لایه انتقال و Framing
- **آدرس:** فقط `127.0.0.1` (Loopback). بازکردن پورت عمومی یا Bind روی `0.0.0.0` مطلقاً ممنوع است.
- **Framing:** پیشوند طول **4 بایت `uint32` Big-Endian** + بدنه **UTF-8 JSON**.
- **سقف طول فریم:** `1 MiB` (`1,048,576` بایت). هر فریم بزرگ‌تر فوراً رد و نشست قطع می‌شود.
- **زمان‌بندی MQL5:** تمام خواندن/نوشتن Socket باید **Non-blocking** و درون `OnTimer` انجام شود. مسدودکردن `OnTick` ممنوع است.

### فیلدهای اجباری Envelope
```json
{
  "protocol_version": "1.0",
  "message_id": "uuid-v4",
  "correlation_id": "uuid-v4",
  "session_id": "uuid-v4",
  "sequence": 42,
  "timestamp_utc": "2026-12-23T12:00:00.000Z",
  "nonce": "hex-32-chars",
  "message_type": "GET_ACCOUNT_INFO",
  "payload": {},
  "mac": "hmac-sha256-hex"
}
```

### امنیت، Threat Model و Session Lifecycle
- **نگهداری Secret:** کلید اشتراکی در **Windows DPAPI** (یا Secret Store محلی معادل) ذخیره می‌شود؛ قرارگرفتن در Git، `.env` کامیت‌شده، Frontend یا Log ممنوع است.
- **احراز هویت Handshake:** تبادل `HELLO` → `CHALLENGE (server_nonce)` → `AUTH (HMAC-SHA256)` → `AUTH_OK`. بدون اتمام Handshake هیچ پیامی پردازش نمی‌شود.
- **Replay Protection:** ترکیب `nonce` یک‌بارمصرف + `sequence` اکیداً صعودی + پنجره زمانی معتبر (`±30s` قابل تنظیم). پیام تکراری با کد `ERR_DUPLICATE_OR_REPLAY` رد و لاگ می‌شود.
- **Key Rotation:** امکان چرخش کلید با دوره نگهداری دو کلید موقت فقط هنگام بازنشست‌سازی نشست و با Audit Event.
- **مدیریت خطا و Disconnect:**
  - ACK Timeout: `2 ثانیه` (هدف مهندسی).
  - قطع Python → `EA Local Guard` بلافاصله ورود جدید را ممنوع، مجوزهای منقضی را رد، و SL/TP سمت سرور را حفظ می‌کند.
  - Reconnect با Exponential Backoff + Jitter و **Reconciliation کامل پیش از بازگشت به وضعیت عادی**.

---

## 2. پیام‌های مجاز Read-Only در Phase 2
1. `HEARTBEAT`
2. `GET_ACCOUNT_INFO`
3. `GET_SYMBOLS`
4. `GET_SYMBOL_INFO`
5. `GET_TICK`
6. `GET_POSITIONS`
7. `GET_ORDERS`
8. `GET_HISTORY`

هر پیام اجرایی (`SEND_ORDER`, `MODIFY_POSITION`, `CLOSE_POSITION`, ...) در Phase 2 باید به‌صورت سخت‌افزاری/نرم‌افزاری با `ERR_READ_ONLY_MODE` رد شود.

---

## 3. کشف قابلیت‌های واقعی بروکر (`P1.5 — Broker Capability Profile`)

هنگام اتصال به MT5 (هدف اولیه: **IFC Markets Demo**)، موارد زیر مستقیماً از ترمینال استخراج و نسخه‌بندی می‌شوند:
- ارز حساب، اهرم (`leverage`)، حالت مارجین (`hedging/netting`)، `margin_call` و `stop_out` (در صورت ارائه).
- فهرست نمادها و مجوزهای معامله (`trade_mode`).
- `contract_size`، `tick_size`، `tick_value` و `profit_calculation_mode`.
- `volume_min`، `volume_max`، `volume_step`، `volume_limit`.
- `spread`، `execution_mode`، `filling_modes`، `stops_level`، `freeze_level`.
- `swap_long`، `swap_short` و نحوه محاسبه؛ `commission` (در صورت ارائه یا اندازه‌گیری).
- ساعات معاملاتی (`sessions`).

**قاعده طلایی:** هر ویژگی که MT5 ارائه نمی‌کند باید **`UNKNOWN`** باقی بماند — هیچ عددی حدس زده نمی‌شود. اگر نسخه `BrokerCapabilityProfile` تغییر کند، تمام مجوزهای ریسک وابسته به نسخه قبلی باطل و مجدداً ارزیابی می‌شوند (`RSK-004`).

---

## 4. تست‌های پذیرش (`Gate B` — روی Windows واقعی)
- `CON-001` تا `CON-006`: قطع/وصل Python، قطع/وصل MT5–Broker، بازیابی، پیام تکراری، مجوز منقضی، رفتار `EA Local Guard`.
- `RSK-004`: تغییر ساختگی/واقعی مشخصات نماد و ابطال مجوز قبلی.
- اثبات اینکه هیچ سفارشی در حالت Read-Only قابل ارسال نیست.
- اثبات عدم مسدودشدن ترمینال MT5 (`OnTick` بدون وقفه).
