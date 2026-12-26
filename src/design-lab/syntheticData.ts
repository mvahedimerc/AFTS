import type {
  AuditEventSample,
  CandlePoint,
  EquityPoint,
  KpiCardSample,
  MarketRowSample,
  RejectionEventSample,
  RiskBudgetSample,
  SafetyFlagDescriptor,
  SubsystemHealthSample,
} from './types';

export const SYNTHETIC_WATERMARK_LABEL = 'پیش‌نمایش طراحی — داده‌های نمونه و غیرواقعی';

/** Static immutable safety descriptors — never connected to execution controls. */
export const DESIGN_LAB_SAFETY_FLAGS: SafetyFlagDescriptor[] = [
  {
    flagName: 'TRADING_AUTHORIZED',
    displayValue: 'false',
    expectedValue: 'false',
    noteFa: 'مجوز معاملاتی غیرفعال است',
  },
  {
    flagName: 'EXECUTION_ENABLED',
    displayValue: 'false',
    expectedValue: 'false',
    noteFa: 'موتور اجرای سفارش غیرفعال است',
  },
  {
    flagName: 'PHASE_4_EXECUTION',
    displayValue: 'NOT_AUTHORIZED',
    expectedValue: 'NOT_AUTHORIZED',
    noteFa: 'فاز ۴ هنوز مجوز اجرا ندارد',
  },
  {
    flagName: 'DEMO_ORDER_PERMISSION',
    displayValue: 'false',
    expectedValue: 'false',
    noteFa: 'ارسال سفارش دمو مسدود است',
  },
  {
    flagName: 'LIVE_ORDER_PERMISSION',
    displayValue: 'false',
    expectedValue: 'false',
    noteFa: 'ارسال سفارش واقعی مسدود است',
  },
];

export const SAMPLE_KPI_CARDS: KpiCardSample[] = [
  {
    id: 'equity',
    titleFa: 'اکوئیتی (Equity)',
    value: '2,048.60',
    currency: 'USD',
    delta: '+2.43%',
    deltaPositive: true,
    subtitleFa: 'مقایسه نمونه نسبت به سرمایه پایه',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'مقدار کاملاً نمایشی برای بررسی چیدمان کارت مالی — هیچ ارتباطی با حساب واقعی ندارد.',
    sparkline: [2000, 2008, 2002, 2015, 2021, 2018, 2032, 2041, 2037, 2048.6],
  },
  {
    id: 'balance',
    titleFa: 'موجودی (Balance)',
    value: '2,036.15',
    currency: 'USD',
    delta: '+1.81%',
    deltaPositive: true,
    subtitleFa: 'سرمایه پایه طراحی: 2,000.00 USD',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'صرفاً داده ساختگی برای آزمون تراز عمودی ارقام هم‌عرض (tabular-nums).',
    sparkline: [2000, 2000, 2006, 2010, 2010, 2019, 2024, 2029, 2036.15, 2036.15],
  },
  {
    id: 'free_margin',
    titleFa: 'مارجین آزاد (Free Margin)',
    value: '1,912.40',
    currency: 'USD',
    delta: '93.4%',
    deltaPositive: true,
    subtitleFa: 'پس از کسر بافر نمونه',
    freshness: 'DEMO_ONLY',
    tooltipFa: 'نشان‌دهنده نحوه نمایش ظرفیت آزاد در حالت طراحی — غیرمرجع.',
    sparkline: [2000, 1960, 1940, 1980, 1955, 1920, 1945, 1930, 1905, 1912.4],
  },
  {
    id: 'exposure',
    titleFa: 'مواجهه فعلی (Exposure)',
    value: '0.03',
    currency: 'LOT',
    delta: '2 نماد',
    deltaPositive: true,
    subtitleFa: 'مواجهه نمونه و غیرواقعی',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'آزمون نمایش دقیق اعداد اعشاری کوچک (0.03) بدون معکوس‌شدن در RTL.',
    sparkline: [0.0, 0.01, 0.02, 0.02, 0.01, 0.03, 0.02, 0.04, 0.03, 0.03],
  },
  {
    id: 'open_risk',
    titleFa: 'ریسک پوزیشن باز',
    value: '-12.40',
    currency: 'USD',
    delta: '-0.61%',
    deltaPositive: false,
    subtitleFa: 'مقدار منفی نمونه جهت آزمون BiDi',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'بررسی قرارگیری صحیح علامت منفی در سمت چپ عدد در بستر فارسی RTL.',
    sparkline: [0, -4, -8, -6, -15, -11, -18, -14, -10, -12.4],
  },
  {
    id: 'daily_pnl',
    titleFa: 'سود/زیان روزانه',
    value: '+8.25',
    currency: 'USD',
    delta: '+0.40%',
    deltaPositive: true,
    subtitleFa: 'بازه نمونه 24 ساعت اخیر',
    freshness: 'STALE',
    tooltipFa: 'نمونه نمایش برچسب داده کهنه (STALE) در کنار رقم مالی.',
    sparkline: [0, 2.1, -1.5, 0.8, 3.4, 2.9, 5.1, 6.2, 7.0, 8.25],
  },
  {
    id: 'weekly_pnl',
    titleFa: 'سود/زیان هفتگی',
    value: '-6.80',
    currency: 'USD',
    delta: '-0.33%',
    deltaPositive: false,
    subtitleFa: 'نمونه سناریوی منفی (بدون پنهان‌سازی)',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'اصل ایمنی بصری: عملکرد منفی نباید پنهان یا کم‌رنگ شود.',
    sparkline: [12, 8, 5, 3, 1, -2, -4, -9, -5, -6.8],
  },
  {
    id: 'monthly_pnl',
    titleFa: 'سود/زیان ماهانه',
    value: '+36.15',
    currency: 'USD',
    delta: '+1.81%',
    deltaPositive: true,
    subtitleFa: 'تأییدکننده عدم تضمین سودآوری آینده',
    freshness: 'MIRROR_ONLY',
    tooltipFa: 'منحنی و رقم نمونه، صرفاً برای بازبینی زیبایی‌شناسی داشبورد عملکرد.',
    sparkline: [0, 5, 11, 7, 16, 19, 14, 25, 31, 36.15],
  },
];

export const SAMPLE_EQUITY_SERIES: EquityPoint[] = [
  { dateIso: '2026-09-28', label: '09/28', equity: 2000.0, balance: 2000.0, drawdownPct: 0.0, strategyA: 100.0, strategyB: 100.0 },
  { dateIso: '2026-10-05', label: '10/05', equity: 2006.4, balance: 2004.1, drawdownPct: -0.15, strategyA: 100.4, strategyB: 100.1 },
  { dateIso: '2026-10-12', label: '10/12', equity: 1994.2, balance: 1998.0, drawdownPct: -0.61, strategyA: 99.6, strategyB: 100.2 },
  { dateIso: '2026-10-19', label: '10/19', equity: 1986.8, balance: 1991.5, drawdownPct: -0.98, strategyA: 99.3, strategyB: 99.8 },
  { dateIso: '2026-10-26', label: '10/26', equity: 2009.5, balance: 2003.2, drawdownPct: -0.12, strategyA: 100.6, strategyB: 100.0 },
  { dateIso: '2026-11-02', label: '11/02', equity: 2018.2, balance: 2012.7, drawdownPct: 0.0, strategyA: 101.0, strategyB: 100.3 },
  { dateIso: '2026-11-09', label: '11/09', equity: 2011.6, balance: 2012.7, drawdownPct: -0.33, strategyA: 100.5, strategyB: 100.6 },
  { dateIso: '2026-11-16', label: '11/16', equity: 2024.9, balance: 2019.0, drawdownPct: 0.0, strategyA: 101.3, strategyB: 100.5 },
  { dateIso: '2026-11-23', label: '11/23', equity: 2019.3, balance: 2021.8, drawdownPct: -0.28, strategyA: 101.1, strategyB: 100.9 },
  { dateIso: '2026-11-30', label: '11/30', equity: 2033.7, balance: 2026.4, drawdownPct: 0.0, strategyA: 101.8, strategyB: 101.1 },
  { dateIso: '2026-12-07', label: '12/07', equity: 2027.1, balance: 2029.8, drawdownPct: -0.32, strategyA: 101.4, strategyB: 101.2 },
  { dateIso: '2026-12-14', label: '12/14', equity: 2041.8, balance: 2033.5, drawdownPct: 0.0, strategyA: 102.2, strategyB: 101.4 },
  { dateIso: '2026-12-21', label: '12/21', equity: 2039.2, balance: 2036.15, drawdownPct: -0.13, strategyA: 102.0, strategyB: 101.5 },
  { dateIso: '2026-12-25', label: '12/25', equity: 2048.6, balance: 2036.15, drawdownPct: 0.0, strategyA: 102.5, strategyB: 101.6 },
];

export const SAMPLE_MONTHLY_HEATMAP: { month: string; pct: number | null }[] = [
  { month: 'ژانویه', pct: 0.8 },
  { month: 'فوریه', pct: -0.4 },
  { month: 'مارس', pct: 1.2 },
  { month: 'آوریل', pct: 0.3 },
  { month: 'مه', pct: -0.9 },
  { month: 'ژوئن', pct: 0.6 },
  { month: 'ژوئیه', pct: 1.1 },
  { month: 'اوت', pct: -0.2 },
  { month: 'سپتامبر', pct: 0.5 },
  { month: 'اکتبر', pct: -0.6 },
  { month: 'نوامبر', pct: 1.4 },
  { month: 'دسامبر', pct: 0.9 },
];

export const SAMPLE_MARKET_ROWS: MarketRowSample[] = [
  {
    symbol: 'EUR/USD',
    bid: '1.08420',
    ask: '1.08432',
    spread: '1.2',
    digits: 5,
    marketStatus: 'OPEN',
    freshness: 'MIRROR_ONLY',
    volatility: 'NORMAL',
    quality: 'HIGH',
    updatedAtUtc: '2026-12-25T12:00:00Z',
  },
  {
    symbol: 'EUR/GBP',
    bid: '0.83145',
    ask: '0.83163',
    spread: '1.8',
    digits: 5,
    marketStatus: 'OPEN',
    freshness: 'MIRROR_ONLY',
    volatility: 'LOW',
    quality: 'HIGH',
    updatedAtUtc: '2026-12-25T12:00:00Z',
  },
  {
    symbol: 'GBP/USD',
    bid: '1.30410',
    ask: '1.30431',
    spread: '2.1',
    digits: 5,
    marketStatus: 'QUIET',
    freshness: 'STALE',
    volatility: 'NORMAL',
    quality: 'MEDIUM',
    updatedAtUtc: '2026-12-25T11:57:10Z',
  },
  {
    symbol: 'USD/JPY',
    bid: '154.215',
    ask: '154.239',
    spread: '2.4',
    digits: 3,
    marketStatus: 'OPEN',
    freshness: 'MIRROR_ONLY',
    volatility: 'ELEVATED',
    quality: 'HIGH',
    updatedAtUtc: '2026-12-25T12:00:00Z',
  },
  {
    symbol: 'XAU/USD',
    bid: '—',
    ask: '—',
    spread: '—',
    digits: 2,
    marketStatus: 'CLOSED',
    freshness: 'UNAVAILABLE',
    volatility: 'NORMAL',
    quality: 'UNAVAILABLE',
    updatedAtUtc: '2026-12-24T22:00:00Z',
  },
];

export const SAMPLE_CANDLES_BY_TF: Record<'M15' | 'H1' | 'H4' | 'D1', CandlePoint[]> = {
  M15: [
    { label: '09:00', open: 1.0828, high: 1.0835, low: 1.0824, close: 1.0833 },
    { label: '09:15', open: 1.0833, high: 1.0838, low: 1.0830, close: 1.0831 },
    { label: '09:30', open: 1.0831, high: 1.0836, low: 1.0827, close: 1.0829 },
    { label: '09:45', open: 1.0829, high: 1.0839, low: 1.0828, close: 1.0837 },
    { label: '10:00', open: 1.0837, high: 1.0844, low: 1.0835, close: 1.0841 },
    { label: '10:15', open: 1.0841, high: 1.0845, low: 1.0836, close: 1.0838 },
    { label: '10:30', open: 1.0838, high: 1.0841, low: 1.0833, close: 1.0835 },
    { label: '10:45', open: 1.0835, high: 1.0843, low: 1.0834, close: 1.0842 },
    { label: '11:00', open: 1.0842, high: 1.0848, low: 1.0839, close: 1.0846 },
    { label: '11:15', open: 1.0846, high: 1.0849, low: 1.0840, close: 1.0842 },
  ],
  H1: [
    { label: '02:00', open: 1.0812, high: 1.0821, low: 1.0808, close: 1.0819 },
    { label: '03:00', open: 1.0819, high: 1.0824, low: 1.0811, close: 1.0814 },
    { label: '04:00', open: 1.0814, high: 1.0826, low: 1.0812, close: 1.0823 },
    { label: '05:00', open: 1.0823, high: 1.0830, low: 1.0819, close: 1.0828 },
    { label: '06:00', open: 1.0828, high: 1.0831, low: 1.0820, close: 1.0822 },
    { label: '07:00', open: 1.0822, high: 1.0836, low: 1.0821, close: 1.0834 },
    { label: '08:00', open: 1.0834, high: 1.0841, low: 1.0830, close: 1.0839 },
    { label: '09:00', open: 1.0839, high: 1.0842, low: 1.0829, close: 1.0833 },
    { label: '10:00', open: 1.0833, high: 1.0847, low: 1.0832, close: 1.0845 },
    { label: '11:00', open: 1.0845, high: 1.0849, low: 1.0838, close: 1.0842 },
  ],
  H4: [
    { label: '12/19', open: 1.0772, high: 1.0798, low: 1.0764, close: 1.0791 },
    { label: '12/20', open: 1.0791, high: 1.0810, low: 1.0785, close: 1.0804 },
    { label: '12/21', open: 1.0804, high: 1.0809, low: 1.0782, close: 1.0789 },
    { label: '12/22', open: 1.0789, high: 1.0822, low: 1.0786, close: 1.0818 },
    { label: '12/23', open: 1.0818, high: 1.0835, low: 1.0812, close: 1.0829 },
    { label: '12/24', open: 1.0829, high: 1.0839, low: 1.0815, close: 1.0821 },
    { label: '12/25', open: 1.0821, high: 1.0849, low: 1.0819, close: 1.0842 },
  ],
  D1: [
    { label: '12/16', open: 1.0740, high: 1.0782, low: 1.0729, close: 1.0771 },
    { label: '12/17', open: 1.0771, high: 1.0790, low: 1.0754, close: 1.0762 },
    { label: '12/18', open: 1.0762, high: 1.0804, low: 1.0758, close: 1.0796 },
    { label: '12/19', open: 1.0796, high: 1.0819, low: 1.0781, close: 1.0808 },
    { label: '12/22', open: 1.0808, high: 1.0825, low: 1.0793, close: 1.0820 },
    { label: '12/23', open: 1.0820, high: 1.0839, low: 1.0809, close: 1.0832 },
    { label: '12/24', open: 1.0832, high: 1.0841, low: 1.0814, close: 1.0826 },
    { label: '12/25', open: 1.0826, high: 1.0849, low: 1.0820, close: 1.0842 },
  ],
};

export const SAMPLE_SUBSYSTEMS: SubsystemHealthSample[] = [
  { id: 'py', nameFa: 'هسته محاسباتی پایتون', technicalName: 'Python P7/Core', status: 'MIRROR_ONLY', noteFa: 'در پیش‌نمایش متصل نیست', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'api', nameFa: 'سرویس FastAPI محلی', technicalName: '127.0.0.1:8000', status: 'UNAVAILABLE', noteFa: 'ایزوله از شبکه در Design Lab', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'mt5', nameFa: 'اتصال ترمینال MT5', technicalName: 'Forexer Terminal', status: 'DISCONNECTED', noteFa: 'نیازمند تأیید روی ویندوز', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'db', nameFa: 'پایگاه داده PostgreSQL', technicalName: 'PG16 Ledger', status: 'NOT_VERIFIED', noteFa: 'مهاجرت فاز ۳ آغاز نشده', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'policy', nameFa: 'نگهبان سیاست (PolicyGuard)', technicalName: 'Policy Latch', status: 'VERIFIED', noteFa: 'نمونه وضعیت ایمن (غیرعملیاتی)', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'ifc07', nameFa: 'پروتکل امنیتی IFC-07', technicalName: 'HMAC-SHA256', status: 'NOT_VERIFIED', noteFa: 'تست زنده MQL5 باقی‌مانده', checkedAtUtc: '2026-12-25T12:00:00Z' },
  { id: 'feed', nameFa: 'فید داده بازار', technicalName: 'Quote Stream', status: 'STALE', noteFa: 'داده نمایشی نمونه است', checkedAtUtc: '2026-12-25T11:57:10Z' },
  { id: 'exec', nameFa: 'مجوز اجرای سفارش', technicalName: 'Order Router', status: 'NOT_AUTHORIZED', noteFa: 'قفل دائمی در فاز ۲', checkedAtUtc: '2026-12-25T12:00:00Z' },
];

export const SAMPLE_RISK_BUDGETS: RiskBudgetSample[] = [
  { id: 'daily_dd', labelFa: 'افت روزانه (نمونه نمایشی)', usedPct: 24, thresholdPct: 75, displayValue: '0.48% / 2.00%', noteFa: 'آستانه صرفاً نمایشی است و سیاست مصوب نیست' },
  { id: 'max_dd', labelFa: 'حداکثر افت دوره (نمونه)', usedPct: 32, thresholdPct: 70, displayValue: '0.98% / 3.00%', noteFa: 'نمایش نوار آستانه در رابط ریسک' },
  { id: 'exposure', labelFa: 'مصرف بودجه مواجهه', usedPct: 45, thresholdPct: 80, displayValue: '0.03 / 0.06 LOT', noteFa: 'سقف نمونه برای آزمون نمودار گلوله‌ای' },
  { id: 'margin', labelFa: 'نرخ استفاده از مارجین', usedPct: 18, thresholdPct: 65, displayValue: '6.6% Free Buffer', noteFa: 'نمونه فقط‌خواندنی' },
  { id: 'reserved', labelFa: 'ریسک رزروشده (Atomic)', usedPct: 0, thresholdPct: 80, displayValue: '0.00 USD', noteFa: 'رزرو اتمی در فاز ۳ پیاده‌سازی می‌شود' },
  { id: 'corr', labelFa: 'مواجهه همبستگی ارزی', usedPct: 58, thresholdPct: 70, displayValue: 'EUR Cluster 0.58', noteFa: 'مثال بصری ناحیه هشدار' },
];

export const SAMPLE_CURRENCY_EXPOSURE = [
  { currency: 'USD', pct: 46, valueLabel: '-940 USD (نمونه)' },
  { currency: 'EUR', pct: 34, valueLabel: '+695 USD (نمونه)' },
  { currency: 'GBP', pct: 12, valueLabel: '+245 USD (نمونه)' },
  { currency: 'JPY', pct: 8, valueLabel: '+162 USD (نمونه)' },
];

export const SAMPLE_CORRELATION = {
  symbols: ['EUR/USD', 'GBP/USD', 'EUR/GBP', 'USD/JPY'],
  matrix: [
    [1.0, 0.78, 0.42, -0.64],
    [0.78, 1.0, -0.21, -0.52],
    [0.42, -0.21, 1.0, -0.18],
    [-0.64, -0.52, -0.18, 1.0],
  ],
};

export const SAMPLE_COST_BREAKDOWN = [
  { label: 'اسپرد', value: 1.2 },
  { label: 'کمیسیون', value: 0.7 },
  { label: 'لغزش (Slippage)', value: 0.4 },
  { label: 'سواپ شبانه', value: 0.3 },
  { label: 'هزینه تبدیل FX', value: 0.18 },
  { label: 'بافر عدم قطعیت', value: 0.22 },
  { label: 'کارمزد ثابت سفارش', value: 0.15 },
  { label: 'مارک‌آپ بروکر', value: 0.1 },
];

export const SAMPLE_RETURN_DISTRIBUTION = [
  { bucket: '-1.2%', count: 1, negative: true },
  { bucket: '-0.8%', count: 3, negative: true },
  { bucket: '-0.4%', count: 6, negative: true },
  { bucket: '0.0%', count: 11, negative: false },
  { bucket: '+0.4%', count: 14, negative: false },
  { bucket: '+0.8%', count: 8, negative: false },
  { bucket: '+1.2%', count: 4, negative: false },
  { bucket: '+1.6%', count: 2, negative: false },
];

export const SAMPLE_REJECTIONS: RejectionEventSample[] = [
  {
    id: 'REJ-2026-001',
    timestampUtc: '2026-12-25T11:52:10Z',
    code: 'REJECT_DATA_STALE',
    category: 'DATA_QUALITY',
    symbol: 'GBP/USD',
    severity: 'HIGH',
    digestSha256: '4a9c8f12e7b03d551109c6f82a44b790e21d6f89c3b4a107e8d2c5f9b0134e62',
    explanationFa: 'زمان مظنه از آستانه تازگی نمونه عبور کرده است (fail-closed).',
    policyVersion: 'v2.0.0-sample',
  },
  {
    id: 'REJ-2026-002',
    timestampUtc: '2026-12-25T10:34:00Z',
    code: 'REJECT_EXECUTION_NOT_AUTHORIZED',
    category: 'SAFETY_POLICY',
    symbol: 'EUR/USD',
    severity: 'HIGH',
    digestSha256: '9f3b21c8a74e5502d6c1b9e8407a32f5d1e0c8a4b2f6973e51c0d8b2a4f7e319',
    explanationFa: 'مجوز اجرای سفارش در فاز ۲ به صورت تغییرناپذیر مسدود است.',
    policyVersion: 'v2.0.0-sample',
  },
  {
    id: 'REJ-2026-003',
    timestampUtc: '2026-12-24T19:12:45Z',
    code: 'REJECT_PROFILE_INCOMPLETE',
    category: 'BROKER_SPEC',
    symbol: 'XAU/USD',
    severity: 'MEDIUM',
    digestSha256: '71c4d8e2b5a903f14c6e82d0b7a519f3e4c2d6a8b0917e3f5d2a4c6b8e0f1a23',
    explanationFa: 'فیلدهای ضروری مشخصات نماد (tick_value / contract_size) هنوز ثبت نشده‌اند.',
    policyVersion: 'v2.0.0-sample',
  },
  {
    id: 'REJ-2026-004',
    timestampUtc: '2026-12-24T15:08:22Z',
    code: 'REJECT_LOT_STEP_ROUNDING',
    category: 'SIZING',
    symbol: 'EUR/GBP',
    severity: 'INFO',
    digestSha256: '2d8a4f6c0e1b9375a2c4e6f8d0b1a3c5e7f902468ace1357bdf0246813579ace',
    explanationFa: 'حجم پیشنهادی کمتر از حداقل گام مجاز بروکر (0.01) بوده و به صفر گرد شد.',
    policyVersion: 'v2.0.0-sample',
  },
  {
    id: 'REJ-2026-005',
    timestampUtc: '2026-12-24T12:00:00Z',
    code: 'REJECT_IDENTITY_MISMATCH',
    category: 'BINDING',
    symbol: 'USD/JPY',
    severity: 'HIGH',
    digestSha256: 'c6e4a2f0d8b69472503816f4d2b0a8e6c4a2f0d8b69472503816f4d2b0a8e6c4',
    explanationFa: 'سرور مشاهده‌شده با هویت منتظره Forexer مطابقت نداشت (مثال آموزشی).',
    policyVersion: 'v2.0.0-sample',
  },
];

export const SAMPLE_AUDIT_EVENTS: AuditEventSample[] = [
  {
    id: 'EVT-901',
    timestampUtc: '2026-12-25T12:00:00Z',
    actor: 'DesignLab',
    type: 'SECURITY',
    summaryFa: 'تأیید نمایش دائمی ۵ قید ایمنی تغییرناپذیر در حالت فقط‌خواندنی.',
    digestSha256: 'a8f5f167f44f4964e6c998dee827110c4b2a9d3e1f7c8a5b2e4d6f8a0c1b3d5e',
    status: 'VERIFIED',
  },
  {
    id: 'EVT-902',
    timestampUtc: '2026-12-25T11:55:12Z',
    actor: 'GateB-Monitor',
    type: 'QUALIFICATION',
    summaryFa: 'وضعیت Gate B به دلیل نبود تست واقعی ویندوز و Forexer مسدود باقی ماند.',
    digestSha256: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    status: 'BLOCKED',
  },
  {
    id: 'EVT-903',
    timestampUtc: '2026-12-25T10:12:40Z',
    actor: 'PolicyGuard',
    type: 'POLICY',
    summaryFa: 'سیاست نمونه با شناسه هش ثابت بارگذاری شد (فقط جهت نمایش UI).',
    digestSha256: '2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae',
    status: 'MIRROR_ONLY',
  },
  {
    id: 'EVT-904',
    timestampUtc: '2026-12-24T22:00:00Z',
    actor: 'MT5-Adapter',
    type: 'BINDING',
    summaryFa: 'اتصال ترمینال MT5 واقعی روی این محیط آزمایشی غیرفعال است.',
    digestSha256: '4e07408562bedb8b60ce05c1decfe3ad16b72230967de01f640b7e4729b49fce',
    status: 'DISCONNECTED',
  },
  {
    id: 'EVT-905',
    timestampUtc: '2026-12-24T18:30:10Z',
    actor: 'RiskAuthority',
    type: 'REJECTION',
    summaryFa: 'درخواست نمونه به‌دلیل داده کهنه (STALE) به‌صورت fail-closed رد شد.',
    digestSha256: '6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b',
    status: 'STALE',
  },
];

export const SAMPLE_CALIBRATION_POINTS = [
  { predicted: 0.1, observed: 0.14 },
  { predicted: 0.25, observed: 0.22 },
  { predicted: 0.4, observed: 0.37 },
  { predicted: 0.55, observed: 0.51 },
  { predicted: 0.7, observed: 0.61 },
  { predicted: 0.85, observed: 0.73 },
];

export const SAMPLE_AI_EVIDENCE_GROUPS = [
  {
    category: 'داده مشاهده‌شده (Observed)',
    status: 'MIRROR_ONLY' as const,
    textFa: 'نوسان تحقق‌یافته نمونه در ۵ روز اخیر بالاتر از میانه نمونه بوده است.',
    uncertaintyFa: 'منبع: داده ساختگی پیش‌نمایش',
  },
  {
    category: 'خروجی مدل (Model Output)',
    status: 'NOT_VERIFIED' as const,
    textFa: 'برآورد رژیم بازار: نوسان متوسط به بالا (بازه عدم قطعیت: 0.42–0.68).',
    uncertaintyFa: 'برآورد احتمالی — نه قطعیت و نه مجوز معامله',
  },
  {
    category: 'سیاست مصوب انسانی (Policy)',
    status: 'VERIFIED' as const,
    textFa: 'هیچ مدل هوش مصنوعی حق تغییر ریسک یا ارسال سفارش مستقیم ندارد.',
    uncertaintyFa: 'ثابت در معماری P7 / ADR-0006',
  },
  {
    category: 'فرضیه پژوهشی (Hypothesis)',
    status: 'DEMO_ONLY' as const,
    textFa: 'افزایش فیلتر اسپرد در ساعات کم‌نقدینگی ممکن است افت نمونه را کاهش دهد.',
    uncertaintyFa: 'نیازمند آزمایش مستقل در فاز 5G',
  },
  {
    category: 'شواهد تاریخی (Historical)',
    status: 'UNAVAILABLE' as const,
    textFa: 'هنوز هیچ بک‌تست رسمی تاییدشده روی داده واقعی Forexer اجرا نشده است.',
    uncertaintyFa: 'فاز ۵ هنوز آغاز نشده است',
  },
];

export const ALL_SAFETY_VOCABULARY: {
  code:
    | 'CONNECTED'
    | 'DISCONNECTED'
    | 'STALE'
    | 'INVALID'
    | 'VERIFIED'
    | 'NOT_VERIFIED'
    | 'BLOCKED'
    | 'NOT_AUTHORIZED'
    | 'POLICY_COMPROMISED'
    | 'MIRROR_ONLY'
    | 'DEMO_ONLY'
    | 'UNAVAILABLE';
  meaningFa: string;
}[] = [
  { code: 'CONNECTED', meaningFa: 'فقط وضعیت فنی اتصال (هرگز به معنای مجوز معامله نیست)' },
  { code: 'DISCONNECTED', meaningFa: 'ارتباط با ترمینال یا سرویس برقرار نیست' },
  { code: 'STALE', meaningFa: 'داده از آستانه تازگی عبور کرده است' },
  { code: 'INVALID', meaningFa: 'ساختار، امضا یا برچسب زمان نامعتبر است' },
  { code: 'VERIFIED', meaningFa: 'شواهد فنی یا سیاستی تأیید شده است' },
  { code: 'NOT_VERIFIED', meaningFa: 'هنوز روی محیط واقعی آزمایش نشده است' },
  { code: 'BLOCKED', meaningFa: 'به‌دلیل وابستگی بیرونی یا نقص متوقف است' },
  { code: 'NOT_AUTHORIZED', meaningFa: 'مجوز اجرا صادر نشده است' },
  { code: 'POLICY_COMPROMISED', meaningFa: 'خطای یکپارچگی سیاست — توقف کامل fail-closed' },
  { code: 'MIRROR_ONLY', meaningFa: 'پیش‌نمایش کلاینت بدون مرجعیت تصمیم' },
  { code: 'DEMO_ONLY', meaningFa: 'صرفاً در بستر آزمایشی دمو مجاز است' },
  { code: 'UNAVAILABLE', meaningFa: 'سرویس یا داده در دسترس نیست' },
];
