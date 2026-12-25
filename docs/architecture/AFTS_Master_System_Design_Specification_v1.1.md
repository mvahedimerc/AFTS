> **اعلامیه هم‌ترازی معماری (Document Hierarchy Notice — v1.2):** این سند به‌عنوان مرجع اصلی چشم‌انداز و الزامات `v1.1` حفظ شده است. در هرگونه تعارض درباره شماره‌گذاری فازها، فرمول دقیق `Decimal`/جلوگیری از Double-Counting، چرخه عمر `Atomic Risk Reservation`، دو معیار Drawdown، ماتریس ۱۳ وضعیت `P8`، و مدل تهدید `IFC-07`، اسناد رسمی `docs/governance/AFTS_ADR_Log.md` (`ADR-0001`–`ADR-0008`)، `docs/architecture/AFTS_System_Architecture_Baseline.md` و `docs/development/AFTS_Implementation_Roadmap.md` **حاکم** هستند. شماره‌گذاری فازها (`Phase 0–7`) از شماره‌گذاری زیرسامانه‌ها (`P0–P15` و `P1.5`) جداست.

# AFTS Master System Design Specification

## Autonomous Investment, Profitability & Trading Intelligence Platform

### نسخه 1.1 --- سند مرجع معماری و الزامات مهندسی

**وضعیت سند:** مرجع معماری برای توسعه و اعتبارسنجی\
**پلتفرم معاملاتی اولیه:** MetaTrader 5\
**بروکر هدف مورد نظر (تأییدنشده):** **`Forexer`** *(ارجاع تاریخی به `IFC Markets Demo` منسوخ است؛ هیچ اتصال خودکاری مجاز نیست و تمام مشخصات سرور، شماره حساب، ارز، اهرم و نمادها تا تأیید روی ترمینال واقعی Windows به‌صورت **`NOT_CONFIGURED`** باقی می‌مانند)*\
**سرمایه مبنای طراحی حساب واقعی:** 2,000 USD\
**محیط توسعه و اجرای اولیه:** Windows\
**هسته تصمیم‌گیری:** Python Modular Monolith\
**درگاه اجرای محلی:** MQL5 Expert Advisor\
**مالک محصول:** کاربر\
**مرجع معماری و کنترل کیفیت:** ChatGPT\
**تولید کد و آزمون مستقل:** Gemini / Google AI Studio\
**مخزن کد:** GitHub Private Repository

------------------------------------------------------------------------

# 0. وضعیت، دامنه و قواعد تفسیر سند

این سند مشخصات مرجع طراحی AFTS است. هر الزام باید در یکی از وضعیت‌های زیر
طبقه‌بندی شود:

-   **قطعی (MANDATORY):** الزام معماری یا ایمنی که توسعه‌دهنده حق حذف یا
    تضعیف آن را ندارد.
-   **پیش‌فرض مهندسی (ENGINEERING DEFAULT):** انتخاب فنی اولیه که باید
    پیاده‌سازی، نسخه‌بندی و آزمون شود.
-   **نیازمند اعتبارسنجی (VALIDATION REQUIRED):** موردی که مقدار نهایی
    آن به مشخصات واقعی حساب، بروکر، داده یا نتایج آزمون وابسته است.
-   **نیازمند تصویب مالک (OWNER APPROVAL):** تغییر در Investment
    Mandate، ریسک‌پذیری، سقف سرمایه، سیاست برداشت، فعال‌سازی Live یا تغییر
    اساسی محصول.

هیچ ادعای عملکرد، امنیت، صحت اجرای سفارش یا سودآوری نباید بدون آزمون و
شواهد ثبت شود. ادعای بروکر درباره شرایط حساب، مجوز، اجرا یا برداشت، تا
زمان راستی‌آزمایی مستقل صرفاً «ادعای بروکر» محسوب می‌شود.

این سند جایگزین آزمون Demo، ممیزی بروکر، بررسی قرارداد، تست برداشت و
ارزیابی زنده نیست.

# 1. چشم‌انداز و هدف محصول

AFTS یک سکوی خودکار مدیریت سرمایه و معامله الگوریتمی است؛ نه یک ربات
سیگنال‌دهی ساده. سامانه باید داده بازار را دریافت و اعتبارسنجی کند، وضعیت
بازار را تحلیل کند، استراتژی‌ها را اجرا کند، فرصت‌ها را رتبه‌بندی کند،
بودجه ریسک را تخصیص دهد، مجوز ریسک صادر کند، سفارش را از طریق MT5 اجرا
کند، پوزیشن را مدیریت کند، حسابداری را با بروکر تطبیق دهد و عملکرد خالص
را پس از هزینه‌ها اندازه‌گیری کند.

هدف بهینه‌سازی **سودآوری خالص تعدیل‌شده با ریسک** است. هدف، معامله دائمی
یا تحمیل بازده ماهانه ثابت نیست. عدم معامله در نبود فرصت معتبر، هزینه
نامناسب، داده نامعتبر یا شرایط پرخطر، یک تصمیم صحیح سیستم محسوب می‌شود.

## 1.1 اهداف کلیدی

1.  عملیات خودکار بدون تأیید لحظه‌ای برای معاملات عادیِ مجاز.
2.  مدیریت کامل و قابل مشاهده ترمینال MT5 از طریق برنامه محلی.
3.  حفظ کنترل ریسک مستقل از AI و استراتژی.
4.  مدیریت پوزیشن و سفارش در تمام چرخه عمر.
5.  حسابداری دقیق مبتنی بر داده بروکر.
6.  محاسبه عملکرد خالص پس از Spread، Commission، Swap، Slippage و سایر
    هزینه‌ها.
7.  بازیابی امن پس از قطع اتصال، Crash یا Restart.
8.  قابلیت توسعه چندبروکری با شروع از MT5.
9.  امکان تحقیق، Backtest، Walk-forward و ارتقای کنترل‌شده استراتژی و
    مدل.
10. قابلیت ممیزی کامل هر تصمیم از سیگنال تا P&L.

## 1.2 اهداف غیرقابل تضمین

AFTS نباید سود، نرخ برد، بازده ماهانه، حداکثر Drawdown یا عدم وقوع خطا
را تضمین کند. Stop Loss نیز در Gap، قطع بازار، Slippage یا شکست بروکر
تضمین قیمت خروج نیست. سقف ریسک برنامه‌ریزی‌شده ممکن است در شرایط واقعی به
دلیل Gap، لغزش، عدم نقدشوندگی یا خرابی زیرساخت نقض شود.

# 2. مبانی محصول و قیود سرمایه

-   سرمایه مبنای حساب واقعی در برنامه پایه: **2,000 USD**.
-   افزایش سرمایه بیرونی در سناریوی پایه فرض نمی‌شود.
-   سودها در مرحله اولیه برداشت نمی‌شوند، مگر سیاست برداشت بعداً تصویب
    شود.
-   محیط اول Windows Desktop؛ در صورت نیاز Windows VPS پس از اعتبارسنجی.
-   توسعه اولیه با Python و MQL5.
-   معماری شروع: Python Modular Monolith و EA مستقل MQL5؛ نه
    Microservices افراطی.
-   دوره Demo اولیه: 90 روز فعالیت خودکار، اما ورود Live فقط پس از عبور
    از دروازه‌های کمی، فنی، عملیاتی و بروکر.
-   اگر شواهد کافی نباشد، Demo تمدید می‌شود.
-   فعالیت 24 ساعته به معنی پایش در زمان باز بودن بازار است، نه الزام به
    معامله.
-   در تعطیلی بازار، داده Stale، Spread نامناسب یا نقدشوندگی ضعیف،
    سامانه باید No Trade کند.

# 3. اصول معماری غیرقابل مذاکره

1.  **Fail Closed:** در نبود داده معتبر، مجوز معتبر، مشخصات بروکر یا
    وضعیت روشن سفارش، معامله جدید ممنوع است.
2.  **Risk Authority مستقل:** هیچ استراتژی یا مدل AI نمی‌تواند مستقیماً
    سفارش ارسال کند.
3.  **Python--MQL5 separation:** Python مسئول هوش، پرتفوی، سیاست و مجوز؛
    EA مسئول اجرای محلی و Guard مستقل.
4.  **Broker is execution truth:** وضعیت Fill، Deal، Position و سفارش
    نهایی از بروکر/MT5 اخذ می‌شود؛ Ledger داخلی باید تطبیق یابد.
5.  **No blind retry:** سفارش با وضعیت UNKNOWN قبل از Reconciliation
    دوباره ارسال نمی‌شود.
6.  **Idempotency:** هر دستور اجرایی شناسه یکتا و کنترل تکرار دارد.
7.  **Server-side protection:** SL/TP سمت بروکر برای پوزیشن‌های باز، تا
    حد امکان و مطابق قابلیت حساب، ضروری است.
8.  **Versioned governance:** Mandate، Risk Policy، Strategy، Model،
    Broker Profile و قراردادها نسخه‌بندی می‌شوند.
9.  **Auditable decisions:** هر اقدام از Signal تا Deal و P&L قابل
    ردیابی است.
10. **AI is advisory:** LLM و مدل پیش‌بینی اختیار تغییر Mandate، افزایش
    ریسک یا دور زدن Guard را ندارند.
11. **No fabricated evidence:** تست اجرا نشده PASS گزارش نمی‌شود.
12. **No public MT5 control port:** کنترل محلی MT5 از طریق Loopback
    انجام می‌شود؛ پورت عمومی باز نمی‌شود.

# 4. معماری سطح بالا

## 4.1 لایه‌ها

### A. Local Trading Runtime (Windows)

-   AFTS Desktop / Local Control Service
-   Python Core
-   Local API
-   Async TCP Server
-   Database
-   Monitoring and Watchdog
-   MT5 Terminal
-   AFTS MQL5 Execution Gateway

### B. Intelligence and Research

-   Market Data Quality
-   Feature Engineering
-   Market Regime
-   Strategy Engine
-   Prediction Services
-   Portfolio Construction
-   FTAI Advisory
-   Research Lab
-   Model Governance

### C. Safety and Financial Control

-   Investment Mandate
-   Portfolio Risk Authority
-   Risk Reservation
-   Risk Authorization
-   Local Execution Guard
-   Emergency Controller
-   Canonical Ledger
-   Reconciliation

### D. User Interface

-   Investment Management Cockpit
-   Risk Center
-   Broker/MT5 Center
-   Strategy and Model Governance
-   Performance and Accounting
-   Audit and System Health

## 4.2 معماری چندبروکری

از روز اول طراحی باید چندبروکری باشد، ولی اجرای هم‌زمان چند حساب تا زمانی
که Multi-Account Accounting و Aggregated Risk تکمیل و آزمون نشده‌اند،
غیرفعال می‌ماند.

اجزای لازم:

-   Broker Abstraction Layer
-   MT5 Adapter مشترک
-   Broker Capability Profile
-   Account Context مستقل
-   Broker Specification Versioning
-   Broker Reconciliation Adapter

اولین Adapter خواندنی MT5 به‌صورت broker-neutral طراحی شده است (بروکر هدف مورد نظر: **`Forexer`**؛ مرجع تاریخی `IFC Markets` منسوخ و غیرفعال برای اتصال خودکار). بروکر دوم پس از تثبیت Demo و عبور از تست‌های اجرایی اضافه می‌شود.

# 5. زیرسامانه‌های P0 تا P15

## P0 -- Investment Mandate & Capital Governance

### اجزا

-   P0.1 Capital Registry
-   P0.2 Investment Objectives
-   P0.3 Risk Policy
-   P0.4 Trading Mandate
-   P0.5 Position Sizing Policy
-   P0.6 Mandate Versioning
-   P0.7 Capital Governance

### الزامات

تفکیک دقیق مفاهیم زیر: - Target Return - Required Return - Risk
Capacity - Risk Appetite - Balance - Equity - High Water Mark - Deposit
/ Withdrawal

واریز و برداشت نباید به‌عنوان سود و زیان معاملاتی محسوب شوند. TWR و MWR
باید بر اساس Cashflow واقعی محاسبه شوند. Drawdown باید با تعدیل جریان
سرمایه محاسبه شود.

تغییر Mandate باید نسخه جدید بسازد، دلیل و تأیید مالک داشته باشد و به
مجوزهای قبلی اثر مشخص داشته باشد. تغییر پروفایل در حضور پوزیشن باز باید
با ارزیابی مجدد ریسک انجام شود.

## P1 -- Market Data Acquisition & Quality

### اجزا

-   Market Data Connectors
-   Tick/Bar Ingestion
-   Historical Data Store
-   Data Normalization
-   Timestamp and Clock Validation
-   Data Quality Rules
-   Staleness Detection
-   Gap and Duplicate Detection

هر رکورد باید منبع، زمان، نماد، نوع داده و نسخه Normalization داشته
باشد. داده Stale، ناقص، خارج از ترتیب یا نامعتبر نباید برای صدور مجوز
ورود استفاده شود.

### P1.5 -- Broker Intelligence & Capability Discovery

هنگام اتصال به MT5، مشخصات واقعی حساب و نمادها استخراج شود: - Account
currency, leverage, margin mode - Stop-out / margin call properties
where exposed - Symbol list and trading permissions - Contract size -
Tick size / tick value / profit calculation mode - Volume
min/max/step/limit - Spread and execution mode - Filling modes - Stops
level / freeze level - Swap long/short and calculation mode - Commission
where available or measured - Trading sessions and trade mode

خروجی باید Broker Capability Profile نسخه‌بندی‌شده باشد. اگر مشخصات تغییر
کرد، مجوزهای وابسته به نسخه قبلی دوباره اعتبارسنجی شوند. اطلاعاتی که MT5
ارائه نمی‌کند باید به‌عنوان Unknown باقی بماند، نه اینکه حدس زده شود.

## P2 -- Multi-Layer Market Intelligence

-   Trend
-   Momentum
-   Volatility
-   Market Structure
-   Liquidity Proxy
-   Multi-Timeframe Context
-   Correlation
-   Event Risk
-   Market Regime

خروجی تحلیل باید شامل زمان، داده مرجع، Feature Version و سطح عدم قطعیت
باشد.

## P3 -- Alpha Generation & Predictive Intelligence

مدل‌ها می‌توانند احتمال، رتبه‌بندی فرصت، رژیم و پیش‌بینی تولید کنند. خروجی
باید Model ID، Version، Data Version، Feature Version، Horizon،
Prediction، Calibration Status و Uncertainty داشته باشد.

Confidence خام مدل، احتمال کالیبره‌شده تلقی نمی‌شود مگر آزمون Calibration
انجام شده باشد. Confidence به‌تنهایی مجوز افزایش حجم نیست.

## P4 -- Multi-Strategy Engine

هر استراتژی باید ID، Version، Parameters، Symbol/Timeframe Eligibility،
Market Regime، Entry/Exit Logic، SL/TP Rules، Cost Model، Risk Class،
Performance Evidence و Deployment State داشته باشد.

استراتژی فقط Signal تولید می‌کند. هیچ استراتژی مجاز به ارسال مستقیم سفارش
به MT5 نیست.

## P5 -- Portfolio Construction & Capital Allocation

-   Portfolio Risk Budget Manager
-   Strategy Allocation
-   Correlation and Covariance
-   Currency Concentration
-   Exposure Limits
-   Stress Scenarios
-   Concurrent Position Limits
-   Risk Competition Control

P5 پیشنهاد تخصیص می‌دهد؛ اختیار نهایی تأیید یا رد ریسک با P7 است. ریسک
پرتفوی نباید صرفاً جمع ساده ریسک معاملات مستقل فرض شود.

## P6 -- Financial & Trading Advisory Intelligence (FTAI)

هشت نقش مشورتی: 1. Investment Strategy Advisor 2. Quantitative Portfolio
Advisor 3. Trading Strategy Advisor 4. Execution Advisor 5. Financial
Performance Advisor 6. Risk & Stress Advisor 7. Independent Challenge
Advisor 8. Unified Assessment Advisor

هر گزارش باید داده، فرض، شواهد، ریسک، گزینه‌ها، توصیه و محدودیت را نشان
دهد. FTAI حق صدور سفارش یا تغییر Risk Policy ندارد.

## P7 -- Independent Portfolio Risk Authority

اجزا: - P7.1 Account Risk Monitor - P7.2 Trade Risk Calculator - P7.3
Portfolio Exposure Engine - P7.4 Lot Qualification / Position Sizing
Validator - P7.5 Margin & Liquidity Guard - P7.6 Drawdown Protection -
P7.7 Risk Authorization Service - P7.8 Local Execution Risk Guard
(MQL5) - P7.9 Emergency Risk Controller - P7.10 Risk Audit & Evidence -
P7.11 Emergency State Machine - P7.12 Position Emergency Assessment
Engine

P7 باید مستقل از Strategy و LLM باشد. محاسبات باید بر مبنای مشخصات واقعی
بروکر و حساب انجام شوند.

### Risk Formula

`R_trade = Volume × LossPerVolumeAtSL + Commission + SpreadCost + SwapAllowance + SlippageBuffer + ExecutionUncertaintyBuffer`

محاسبه باید در ارز حساب انجام شود و تبدیل ارز سود/زیان به ارز حساب با
نرخ معتبر و ثبت‌شده صورت گیرد. Tick Value ممکن است در طول زمان یا با قیمت
تغییر کند؛ نباید یک مقدار ثابت فرض شود.

### سه پروفایل ریسک

اعداد زیر پیش‌فرض اولیه مهندسی‌اند، نه پارامتر Live مصوب:

  پارامتر                حفاظت سرمایه    عادی   رشد کنترل‌شده
  -------------------- -------------- ------- --------------
  ریسک هدف هر معامله            0.10%   0.20%          0.35%
  سقف هر معامله                 0.20%   0.35%          0.50%
  ریسک باز سبد                  0.50%   1.00%          1.50%
  هشدار DD                         2%      3%             4%
  کاهش ریسک                        3%    4.5%             6%
  توقف ورود جدید                   4%      6%             8%
  توقف سخت                         5%      7%            10%

در حساب 2,000 دلاری: - 0.10% = 2 USD - 0.20% = 4 USD - 0.35% = 7 USD -
0.50% = 10 USD

Normal Mode: حجم ثابت حداقلی برای هر Symbol + Strategy + Timeframe در
Demo؛ افزایش Equity نباید خودکار لات را افزایش دهد.

Capital Preservation: کمترین حجم معتبر، به شرط رعایت سقف ریسک.

Controlled Growth: حجم پویا بر اساس SL، Volatility، Risk Budget،
Portfolio Exposure، Liquidity، Costs و شواهد کیفیت.

اگر حداقل حجم بروکر از ریسک مجاز بیشتر باشد، معامله رد شود. حجم هرگز
برای رسیدن به حداقل بروکر به بالا گرد نشود.

### Risk Reservation

رزرو ریسک باید اتمیک باشد تا درخواست‌های هم‌زمان بیش از بودجه صادر نکنند.
Reservation دارای شناسه، زمان انقضا، حساب، نماد، استراتژی و Mandate
Version است. Reservation منقضی یا لغوشده باید طبق وضعیت واقعی سفارش آزاد
یا اصلاح شود.

### Risk Authorization

مجوز باید به این موارد Bind شود: - Account - Symbol - Strategy and
Strategy Version - Mandate Version - Risk Policy Version - Broker
Specification Version - Data/Feature Version - Entry constraints -
SL/TP - Volume - Risk amount - Reservation ID - Issued/Expiry
timestamps - Unique authorization ID

P8 در زمان اجرا اعتبار مجوز را دوباره بررسی می‌کند. Risk Authorization
به‌تنهایی Execution Authorization نهایی نیست.

## P8 -- Execution & Position Management

اجزا: - Formal Order State Machine - Order Router - Execution Adapter -
Position Manager - SL/TP Manager - Partial Close Manager - Emergency
Position Manager - Controlled Liquidation Engine

وضعیت سفارش‌ها باید شامل CREATED، VALIDATED، AUTHORIZED، SUBMITTED،
ACKNOWLEDGED، PARTIALLY_FILLED، FILLED، REJECTED، CANCEL_PENDING،
CANCELLED، EXPIRED، UNKNOWN و RECONCILING باشد.

UNKNOWN نباید با ارسال مجدد کورکورانه حل شود. ابتدا Broker
Reconciliation لازم است.

اجزای جدید: - P8.1 Emergency Position Manager - P8.2 Controlled
Liquidation Engine

## P9 -- Canonical Portfolio Ledger & Accounting

مرجع داخلی حسابداری باید رویدادمحور باشد و موارد زیر را ثبت کند: -
Orders - Deals - Positions - Cashflows - Commission - Swap - Fees -
Realized P&L - Unrealized P&L - Balance - Equity - Margin -
Reconciliation Events

زنجیره Trace: Signal → Decision → Risk Authorization → Order → Deal →
Position → Costs → Realized P&L

Broker/MT5 مرجع وضعیت اجرای واقعی است. Ledger داخلی باید به‌طور مستمر
تطبیق داده شود.

## P10 -- Profitability & Performance Intelligence

شاخص‌ها: - Net Return - TWR - MWR - Profit Factor - Expectancy - Average
Win/Loss - Drawdown - Recovery Factor - Sharpe/Sortino where
statistically appropriate - Exposure - Cost Attribution - Slippage -
Strategy and Regime Performance

`EV_net = P_win × AvgWin - P_loss × AvgLoss - AllCosts`

هزینه‌ها باید شامل Spread، Commission، Swap، Slippage، Requotes، Partial
Fill و هزینه‌های قابل اندازه‌گیری دیگر باشند. Win Rate به‌تنهایی معیار
پذیرش نیست.

## P11 -- Research, Learning & Optimization Lab

-   Historical Data
-   Backtesting
-   Out-of-Sample
-   Walk-forward
-   Purged/Embargo Validation
-   Monte Carlo
-   Cost Sensitivity
-   Parameter Stability
-   Regime Analysis
-   Shadow Mode
-   Demo Validation

از Look-ahead Bias، Data Leakage، Overfitting و فرض‌های غیرواقعی Fill
جلوگیری شود. RL فقط در Research/Simulation تا زمان تصویب و اثبات
جداگانه.

## P12 -- Model Governance

-   Model Registry
-   Versioning
-   Evaluation
-   Calibration
-   Drift Monitoring
-   Promotion/Demotion
-   Rollback
-   Lineage

هیچ مدل جدیدی بدون شواهد OOS و Approval وارد Production Trading نمی‌شود.

## P13 -- Security, Audit & Governance

-   Secret Management
-   Role-Based Access
-   Local Authentication
-   Message Authentication
-   Replay Protection
-   Audit Trail
-   Configuration Integrity
-   Dependency Scanning
-   Secure Backup
-   Update Integrity

رمز MT5، API Key، Token و Secret نباید در Git، Frontend یا Log ذخیره
شود.

## P14 -- Monitoring, Reliability & Disaster Recovery

-   Process Watchdog
-   Heartbeat
-   Connection Manager
-   Crash Recovery
-   Database Backup/Restore
-   Clock Validation
-   Disk Monitoring
-   Alerting
-   Reconciliation on Restart
-   Operational Runbooks

## P15 -- Investment Management Cockpit & Notifications

صفحات: 1. Overview 2. Account 3. Market Monitor 4. Strategies 5.
Portfolio 6. Risk Center 7. Orders 8. Positions 9. Performance 10.
Accounting 11. Research 12. Model Governance 13. Broker & MT5 14. System
Health 15. Audit 16. Settings 17. Emergency Center

فرمان‌های Pause New Entries، Resume، Emergency Stop و خروج اضطراری باید
مجوز، Audit و رفتار دقیق داشته باشند. Emergency Stop به‌صورت پیش‌فرض Close
All نیست.

# 6. ارتباط Python و MQL5

## 6.1 انتخاب معماری

-   Python Async Server
-   MQL5 EA Client
-   TCP Loopback 127.0.0.1
-   Versioned JSON
-   Length-Prefix Framing
-   Message ID
-   Correlation ID
-   Sequence Number
-   Heartbeat
-   ACK
-   Timeout
-   Reconnect with Backoff
-   Idempotency
-   Authentication
-   Nonce / Replay Protection

EA از ارتباط غیرمسدودکننده و OnTimer استفاده می‌کند. OnTick نباید برای
پاسخ Python منتظر بماند.

## 6.2 پیام‌های اولیه

Read-only: - HEARTBEAT - GET_ACCOUNT_INFO - GET_SYMBOLS -
GET_SYMBOL_INFO - GET_TICK - GET_POSITIONS - GET_ORDERS - GET_HISTORY

پس از موفقیت تست‌های Read-only، فرمان‌های اجرایی فعال می‌شوند.

## 6.3 قطع ارتباط

Python Down: - ورود جدید ممنوع. - Authorization منقضی رد شود. - Local
Guard فعال بماند. - SL/TP سمت سرور حفظ شود. - EA استراتژی جدید تولید
نکند. - پس از اتصال Reconciliation کامل انجام شود.

Internet/Broker Down: - سفارش جدید ممنوع. - وضعیت سفارش ارسال‌شده UNKNOWN
تا زمان تعیین تکلیف. - Retry کورکورانه ممنوع. - پس از بازیابی، وضعیت
Broker مبنا قرار گیرد.

# 7. سیاست Emergency Risk & Position Exit

## 7.1 اصل حاکم

خروج اضطراری بر اساس شدت بحران و وضعیت هر پوزیشن، تحت قواعد از پیش
تصویب‌شده انجام می‌شود. بستن همگانی و خودکار همه پوزیشن‌ها رفتار پیش‌فرض
نیست.

بحران ابتدا باید افزایش ریسک را متوقف کند؛ سپس پوزیشن‌ها مستقل ارزیابی
شوند.

## 7.2 Emergency State Machine

### E0 -- NORMAL

عملیات عادی، ورودهای مجاز و مدیریت پوزیشن.

### E1 -- CAUTION

هشدار DD، Spread/Slippage غیرعادی، افت کیفیت داده، افزایش تمرکز یا کاهش
Margin Buffer. پایش بیشتر و محدودسازی ریسک.

### E2 -- ENTRY FREEZE

توقف تمام ورودهای جدید، لغو سفارش‌های افزایش‌دهنده Exposure، حفظ SL/TP و
ارزیابی تمام پوزیشن‌ها.

### E3 -- CONTROLLED RISK REDUCTION

کاهش یا بستن انتخابی پوزیشن‌های پرریسک، مرحله‌ای و با Reassessment بعد از
هر اقدام.

### E4 -- CRITICAL PROTECTION

خطر فوری Stop Out، پوزیشن غیرقابل کنترل، فقدان حفاظت بحرانی یا از دست
رفتن کنترل عملیاتی. تلاش برای خروج مجاز و ثبت وضعیت واقعی.

### R -- RECOVERY / RECONCILIATION

تطبیق کامل حساب، سفارش‌ها، پوزیشن‌ها، SL/TP، Ledger و سلامت اتصال پیش از
بازگشت.

## 7.3 نگاشت Drawdown

  رویداد             حفاظت سرمایه   عادی   رشد کنترل‌شده
  ---------------- -------------- ------ --------------
  هشدار DD                     2%     3%             4%
  کاهش ریسک                    3%   4.5%             6%
  توقف ورود جدید               4%     6%             8%
  توقف سخت                     5%     7%            10%

این‌ها Default مهندسی هستند و قبل از Live باید اعتبارسنجی شوند. Hard DD
موجب E3 و ارزیابی اجباری تمام پوزیشن‌ها می‌شود، نه Close All خودکار.

## 7.4 ارزیابی هر پوزیشن

معیارها: - Authorization Integrity - SL Integrity - Remaining Risk -
Floating Loss - Exit Cost - Slippage Estimate - Margin Contribution -
Portfolio Exposure - Correlation - Market Session - Quote Freshness -
Strategy Validity - Liquidity Proxy

### طبقه‌بندی

-   P-GREEN: حفظ و مدیریت عادی.
-   P-AMBER: حفاظت بیشتر، عدم افزایش حجم، بررسی کاهش ریسک.
-   P-RED: کاهش یا خروج انتخابی.
-   P-BLACK: خروج بحرانی در اولین فرصت اجرایی مجاز.

## 7.5 اولویت کاهش ریسک

1.  پوزیشن غیرمجاز.
2.  پوزیشن فاقد SL معتبر.
3.  پوزیشن با خطر فوری Margin.
4.  پوزیشن با ریسک بیش از Authorization.
5.  پوزیشن با سهم بالای Stress/Exposure.
6.  پوزیشن با نقض قطعی شرایط استراتژی.
7.  سایر پوزیشن‌هایی که کاهش آن‌ها برای بازگشت به بودجه لازم است.

این اولویت باید با امکان اجرای واقعی، Spread، Slippage، حجم و محدودیت
بروکر ترکیب شود.

## 7.6 رفتار پوزیشن

HOLD: فقط در صورت حفاظت معتبر، ریسک کنترل‌شده، Margin کافی و سازگاری با
Mandate.

REDUCE: وقتی کاهش حجم برای بازگشت به حدود ریسک یا Margin لازم است.

TIGHTEN SL: فقط اگر استراتژی اجازه دهد و ریسک را افزایش ندهد.

FULL CLOSE: در پوزیشن غیرمجاز، خطر فوری Margin، ریسک غیرقابل کنترل یا
شرط خروج مصوب.

EXIT_PENDING: اگر بازار/ارتباط/بروکر اجازه خروج ندهد. هرگز بسته فرض
نشود.

## 7.7 Margin Threshold Defaults

آستانه‌های اولیه داخلی: - Warning: 500% - Risk Reduction: 300% -
Critical: 200% - Immediate Critical: 150%

این مقادیر با Stop Out واقعی بروکر مقایسه شوند و آستانه امن‌تر انتخاب
شود. Margin Level = Equity / Used Margin × 100. این آستانه‌ها باید در
Demo اعتبارسنجی شوند و تضمین عدم Stop Out نیستند.

## 7.8 Spread Policy

Spread را بروکر/بازار تعیین می‌کند؛ AFTS حد پذیرش را تعیین می‌کند.

برای هر نماد/Session/Regime: - Current Spread - Rolling Median -
Percentiles - MAD - Strategy Cost Limit

قاعده اولیه ورود:
`SpreadLimit = min(StrategyCostLimit, MedianSpread + 3 × MAD)`

فقط با داده کافی و معتبر. اگر داده آماری کافی نیست، از معامله خودداری
شود یا از حد محافظه‌کارانه معتبر و قابل پیکربندی استفاده شود؛ مقدار
ساختگی تولید نشود.

Spread بالا نباید خروج اضطراری ضروری را برای مدت نامحدود متوقف کند.

## 7.9 Slippage Policy

> **اصلاحیه رسمی (`A4` / `AFTS_Risk_Engine_Specification.md`):** ضرایب اولیه `0.10 × ATR_14` و `0.25 × StopDistance` به‌عنوان مقادیر اثبات‌شده تجربی تلقی نمی‌شوند. مرجع معتبر، مدل محافظه‌کارانه قابل پیکربندی بر مبنای داده واقعی اجراهای Demo (`sample_count`, `method`, `percentile`)، سقف تحمل استراتژی (`max_slippage_tolerance`) و حالت Fallback/Reject صریح با برچسب `ENGINEERING DEFAULT` است.

مقدار تاریخی v1.1 (منسوخ‌شده — صرفاً برای سابقه):
~~`SlippageBudget = min(0.10 × ATR_14, 0.25 × StopDistance, StrategyLimit)`~~

تمام مقادیر باید به واحد قیمت/Point و سپس ارز حساب تبدیل شوند. برای Entry، عبور از
حد تحمل موجب Reject می‌شود. برای Emergency Exit، هزینه در تصمیم لحاظ
می‌شود اما نباید به وتوی دائمی خروج ضروری تبدیل شود.

## 7.10 Missing SL

-   تشخیص حداکثر در چرخه پایش بعدی.
-   تلاش کنترل‌شده برای اصلاح.
-   حداکثر سه تلاش اولیه.
-   هدف تعیین تکلیف حدود 2 ثانیه، مشروط به پاسخ بروکر.
-   اگر اصلاح نشد، طبقه‌بندی بحرانی و تلاش برای خروج مجاز.
-   اگر خروج ممکن نبود، EXIT_PENDING و Alert.
-   موفقیت SL Modification باید از Broker State تأیید شود.

## 7.11 Order Timeout

-   Protocol ACK Target: 2 seconds.
-   Initial Execution Response Target: 10 seconds.
-   Timeout → UNKNOWN و Reconciliation.
-   ارسال مجدد فقط پس از تعیین وضعیت واقعی.

Timeout به معنی عدم اجرا نیست.

## 7.12 Partial Liquidation

حجم خروج بر اساس ریسک لازم برای بازگشت به محدوده مجاز محاسبه شود، نه
درصد ثابت دلخواه.

`CloseVolume = CurrentVolume - RequiredRemainingVolume`

رعایت Minimum/Maximum/Step و گرد کردن محافظه‌کارانه الزامی است. پس از هر
Partial Close، حجم واقعی، ریسک، Margin و Exposure مجدداً از MT5 خوانده
شود.

## 7.13 Recovery

-   E1: خودکار پس از رفع علت.
-   E2: خودکار پس از رفع علت و Reconciliation.
-   E3: خودکار فقط پس از رفع علت، Reconciliation، ارزیابی ریسک و حداقل
    دوره آرامش اولیه 30 دقیقه.
-   E4 مالی: خودکار فقط پس از بازگشت همه شرایط بحرانی به محدوده امن و
    تکمیل Recovery Checklist.
-   نقض امنیت، دستکاری حساب یا Mandate: قفل تا تأیید مالک.

بازگشت به E0 به معنی اجازه فوری معامله نیست؛ Re-entry باید مرحله‌ای باشد.

# 8. قراردادهای بین‌ماژولی (IFC)

-   IFC-01 Market Data Contract
-   IFC-02 Feature Contract
-   IFC-03 Prediction Contract
-   IFC-04 Strategy Signal Contract
-   IFC-05 Portfolio Allocation Contract
-   IFC-06 Risk Authorization Contract
-   IFC-07 Python--MQL5 Protocol
-   IFC-08 Broker Execution Contract
-   IFC-09 Position Management Contract
-   IFC-10 Accounting Contract
-   IFC-11 Model Governance Contract
-   IFC-12 Audit & Event Contract
-   IFC-13 Investment Mandate Contract
-   IFC-14 Risk Assessment Contract
-   IFC-15 Risk Reservation & Authorization Contract
-   IFC-16 Risk State & Emergency Event Contract

تمام قراردادها باید JSON Schema یا مدل Pydantic/MQL5 متناظر، نسخه، نمونه
معتبر، نمونه نامعتبر و Contract Test داشته باشند.

# 9. داده و مدل داده پایه

موجودیت‌های اصلی: - Account - Broker - BrokerCapabilityProfile -
SymbolSpecification - Mandate - RiskProfile - Strategy -
StrategyVersion - Model - ModelVersion - MarketData - FeatureSnapshot -
Prediction - Signal - PortfolioAllocation - RiskAssessment -
RiskReservation - RiskAuthorization - EmergencyEvent -
EmergencyActionAuthorization - Order - Deal - Position - Cashflow -
Cost - LedgerEntry - ReconciliationRun - AuditEvent - SystemHealthEvent

شناسه‌های داخلی UUID، زمان‌ها UTC و مبالغ با Decimal/دقت مالی مناسب ذخیره
شوند. مقادیر قیمت/حجم نیز با دقت نماد و بروکر مدیریت شوند.

# 10. Technology Baseline

-   Python 3.12+ compatible stable release
-   FastAPI
-   Pydantic v2
-   SQLAlchemy 2
-   Alembic
-   PostgreSQL
-   AsyncIO
-   pytest
-   Type checking and linting
-   React + TypeScript + Vite for dashboard
-   MQL5 for EA
-   GitHub Private
-   CI pipeline
-   Windows local runtime

نسخه دقیق کتابخانه‌ها در lock file تثبیت شود. قبل از انتخاب نسخه نهایی،
سازگاری Python، MT5، Windows و وابستگی‌ها بررسی شود.

AI Studio نباید به‌عنوان Runtime محلی MT5 فرض شود. کد تولیدشده باید در
Windows واقعی اجرا و آزمون شود.

# 11. ساختار پیشنهادی Repository

``` text
AFTS/
  apps/
    desktop/
    dashboard/
    api/
  core/
    mandate/
    market_data/
    data_quality/
    intelligence/
    features/
    prediction/
    strategies/
    portfolio/
    advisory/
    risk/
    execution/
    position_management/
    accounting/
    performance/
    research/
    model_governance/
    audit/
    monitoring/
  adapters/
    broker/
      base/
      mt5/
    messaging/
  mt5/
    Experts/
    Include/
    Protocol/
    Tests/
  contracts/
    schemas/
    examples/
    versioning/
  database/
    migrations/
    seeds/
  tests/
    unit/
    integration/
    contract/
    risk/
    execution/
    recovery/
    end_to_end/
  docs/
    architecture/
    decisions/
    contracts/
    testing/
    operations/
    security/
  scripts/
  deployment/
  .github/
  .env.example
  README.md
```

ساختار می‌تواند با ADR اصلاح شود؛ اما مسئولیت ماژول‌ها نباید مبهم شود.

# 12. امنیت

-   Secretها خارج از Git.
-   استفاده از Windows DPAPI یا Secret Store معتبر برای Credential محلی.
-   عدم ذخیره Master Password در Log.
-   جداسازی Trading Password و Investor Password.
-   Local API Authentication.
-   محدودسازی Loopback.
-   Message Authentication و Replay Protection.
-   RBAC برای عملیات مدیریتی.
-   Audit تغییر Mandate و Risk Policy.
-   Backup رمزگذاری‌شده.
-   Dependency scanning.
-   Secure update و امضای نسخه در صورت امکان.

# 13. آزمون‌های پذیرش

## Risk

-   RSK-001 over-risk lot reject
-   RSK-002 simultaneous risk reservation
-   RSK-003 expired authorization
-   RSK-004 broker contract change
-   RSK-005 Python disconnect
-   RSK-006 internet disconnect
-   RSK-007 unknown order state
-   RSK-008 partial fill
-   RSK-009 DD breach
-   RSK-010 unauthorized mandate change
-   RSK-011 authorization replay
-   RSK-012 ledger-broker mismatch

## Configuration and Sizing

-   CFG-001 three profiles in setup
-   CFG-002 profile change with open positions
-   LOT-001 min lot exceeds risk
-   LOT-002 different lot per strategy
-   LOT-003 equity increase must not auto-increase lot in Normal
-   LOT-004 dynamic sizing in Controlled Growth obeys risk caps

## Connectivity

-   CON-001 Python-EA disconnect
-   CON-002 MT5-broker disconnect
-   CON-003 reconnect and state recovery
-   CON-004 duplicate message
-   CON-005 expired authorization
-   CON-006 EA local guard while Python down

## Emergency

-   EMG-001 Warning Trigger
-   EMG-002 Entry Freeze
-   EMG-003 Hard DD Conditional Exit
-   EMG-004 Healthy Position Retention
-   EMG-005 Invalid SL
-   EMG-006 Margin Crisis
-   EMG-007 Partial Close
-   EMG-008 Full Close Authorization
-   EMG-009 Exit Failure
-   EMG-010 Unknown Exit Order
-   EMG-011 Python Disconnect
-   EMG-012 Recovery Reconciliation
-   EMG-013 No Blind Close All
-   EMG-014 No Risk Expansion
-   EMG-015 Unauthorized Position
-   EMG-016 Emergency Audit
-   EMG-017 Re-Arm Control
-   EMG-018 Duplicate Emergency Action

هر تست باید Objective، Preconditions، Input، Expected، Actual، Evidence
و Status داشته باشد. PASS فقط پس از اجرای واقعی ثبت می‌شود.

# 14. برنامه توسعه رسمی (۷ فاز — `ADR-0001`) و Release Gates

> شماره‌گذاری قدیمی ۱۰‌فازی با نقشه راه رسمی ۷ فازی (`docs/development/AFTS_Implementation_Roadmap.md`) جایگزین شده است تا هیچ تعارضی در مخزن باقی نماند:

-   **Phase 0 -- Repository Audit & Architecture Baseline:** ممیزی مخزن، ADRها، قراردادها، Dependency Graph و ماتریس پذیرش (`Gate A`).
-   **Phase 1 -- Engineering Foundation & Governance Infrastructure:** Python Modular Monolith، PostgreSQL/Alembic، Configuration، Structured Logging، Correlation IDs، Health Checks، پایه‌های امنیت/CI/Recovery، اصول `Decimal` و آینه اصلاح‌شده `RiskCalculator`.
-   **Phase 2 -- MT5 Read-only Integration & Broker Intelligence (`P1.5`):** اتصال Read-only واقعی روی Windows، کشف قابلیت بروکر (`P1.5`)، پروتکل `IFC-07` و تست‌های Cross-Language (`Gate B` — ارسال سفارش ممنوع).
-   **Phase 3 -- Investment Mandate, Risk Authority & Canonical Ledger (`P0`, `P7`, `P9`):** پروفایل‌های سه‌گانه (`Normal` با حجم ثابت Demo)، محاسبات `Decimal` بدون Double-Counting، `Atomic Risk Reservation` در PostgreSQL، `Unitized NAV` و دو معیار Drawdown (`Gate C` — پیش‌نیاز اجباری هر سفارش).
-   **Phase 4 -- Execution, Emergency Protection & Recovery (`P8` + `P14`):** `Order State Machine` 13-وضعیتی، `EA Local Guard`، Partial Fill، Reconciliation، کنترلر اضطراری `E0–E4/R` و بازیابی Crash/Restart (فقط **Demo** — `Gate D` و `Gate E`).
-   **Phase 5 -- Market Intelligence, Strategies, Portfolio & AI (`5A`–`5G` / `P1–P6`):** `5A` Data Quality (`P1`)، `5B` Market Intel (`P2`)، `5C` Strategies (`P4`)، `5D` Portfolio (`P5`)، `5E` Predictive/Model (`P3`)، `5F` FTAI مشورتی (`P6`)، `5G` Research/Backtest/WF/Monte Carlo (`P11`) (`Gate F`).
-   **Phase 6 -- Operational Governance, Reliability & Persian UI (`P10–P15`):** تکمیل `P10–P14` و طراحی رابط نهایی فارسی/RTL با فونت قانونی Peyda **فقط پس از پایداری APIهای Backend**.
-   **Phase 7 -- Qualification, 90-Day Demo & Release Governance:** E2E، Failure Injection، Security Testing، Broker Qualification و حداقل **90 روز Demo خودکار** (`Gate G` → تأیید صریح مالک → `Gate H`).

### Release Gates

-   `Gate A`: Baseline اصلاح‌شده Phase 0 و ADRها بررسی و Phase 1 مجاز شده باشد.
-   `Gate B`: اتصال واقعی Read-only MT5 روی Windows، `P1.5` و بردارهای `IFC-07` تأیید شده باشند (Phase 2).
-   `Gate C`: `P0`, `P7` و `P9` (شامل `RSK-002` و دو معیار DD) مستقل اعتبارسنجی شده باشند (Phase 3).
-   `Gate D`: ماشین حالت ۱۳ وضعیتی و `EA Local Guard` روی Demo تأیید شده باشند (Phase 4).
-   `Gate E`: `Emergency E0–E4/R` و بازیابی Crash/Restart تأیید شده باشند (Phase 4).
-   `Gate F`: شواهد `5A–5G` (OOS، WF، Purged/Embargo، Cost Stress) کافی و عدم Bypass از `P7` اثبات شده باشد (Phase 5).
-   `Gate G`: شواهد حداقل 90 روز Demo واقعی و Broker Qualification کامل شده باشند (Phase 7).
-   `Gate H`: تصویب صریح و کتبی مالک برای فعال‌سازی Live.

عبور زمان به‌تنهایی Gate را پاس نمی‌کند.

# 15. Broker Qualification Policy

پیش از Live: - هویت حقوقی طرف قرارداد - مجوز و مرجع ناظر و اعتبار آن -
پذیرش قانونی و عملی KYC با مدارک واقعی کاربر - قرارداد و شرایط EA/API -
روش Deposit و Withdrawal - آزمون واقعی برداشت - MT5 compatibility -
Symbol specs - Min lot/volume step - Stop/freeze level -
Spread/commission/swap - Execution mode - Slippage/latency - Trading
hours - Negative balance policy - Complaints and dispute process -
تغییرات قرارداد و شرایط برداشت

اطلاعات تبلیغاتی بروکر به‌تنهایی تأیید محسوب نمی‌شود. Demo مشابه Live است
اما تضمین نمی‌کند که Liquidity، Routing، Slippage و Fill واقعی یکسان
باشند.

# 16. معیارهای سودآوری و ارتقای استراتژی

-   Net Return پس از همه هزینه‌ها.
-   OOS و Walk-forward.
-   Stability across regimes.
-   Cost sensitivity.
-   Monte Carlo.
-   Sample size adequacy.
-   Confidence intervals.
-   Multiple-testing control.
-   Baseline comparison.
-   Drawdown and tail risk.
-   Live-like Demo execution.

Win Rate یا Profit Factor به‌تنهایی کافی نیست. یک استراتژی باید مزیت
خالص، پایداری و قابلیت اجرا را نشان دهد. هدف بازده ماهانه ثابت از پیش
تحمیل نشود.

# 17. عملیات و Runbook

Runbookهای اجباری: - MT5 disconnected - Broker disconnected - Python
process crash - EA crash - Database unavailable - Order UNKNOWN -
Partial fill - Missing SL - Margin crisis - Emergency E3/E4 - Ledger
mismatch - Credential compromise - Backup restore - Software
upgrade/rollback

هر Runbook باید تشخیص، اقدام خودکار، اقدام ممنوع، شرایط توقف و شواهد
مورد نیاز را مشخص کند.

# 18. تعریف تکمیل محصول

AFTS زمانی آماده Live ارزیابی می‌شود که: - MT5 واقعی و EA Gateway قابل
اتکا باشند. - Risk Authority و Local Guard کار کنند. - هیچ استراتژی مسیر
مستقیم به سفارش نداشته باشد. - Order State Machine کامل باشد. -
Accounting با Broker تطبیق یابد. - Emergency و Recovery تست شوند. -
تست‌های بحرانی PASS باشند. - هزینه‌های واقعی در Performance منظور شوند. -
Demo شواهد کافی ارائه دهد. - Broker Qualification کامل باشد. - Owner
Live را صریحاً تصویب کند.

**پایان سند معماری AFTS v1.1**
