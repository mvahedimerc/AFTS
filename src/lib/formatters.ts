import type {
  DataSourceStatus,
  DataValidityStatus,
  FreshnessStatus,
  GateBStatus,
  ReadinessState,
  SymbolSpecDTO,
} from '../types/aftsApi';

export type SemanticTone = 'ok' | 'warn' | 'error' | 'muted';

export const READINESS_LABELS: Record<ReadinessState, { fa: string; tone: SemanticTone }> = {
  READ_ONLY_CONNECTED: { fa: 'متصل (فقط‌خواندنی)', tone: 'ok' },
  NOT_CONFIGURED: { fa: 'پیکربندی نشده', tone: 'muted' },
  TERMINAL_NOT_FOUND: { fa: 'ترمینال MT5 یافت نشد', tone: 'error' },
  TERMINAL_DISCONNECTED: { fa: 'ترمینال قطع است', tone: 'error' },
  ACCOUNT_UNAVAILABLE: { fa: 'حساب در دسترس نیست', tone: 'error' },
  DATA_STALE: { fa: 'داده کهنه (Stale)', tone: 'warn' },
  BROKER_PROFILE_INCOMPLETE: { fa: 'پروفایل بروکر ناقص', tone: 'warn' },
  POLICY_COMPROMISED: { fa: 'خطای یکپارچگی سیاست (fail-closed)', tone: 'error' },
  STORAGE_UNAVAILABLE: { fa: 'ذخیره‌سازی در دسترس نیست', tone: 'error' },
  ERROR: { fa: 'خطا', tone: 'error' },
};

export const DATA_SOURCE_LABELS: Record<DataSourceStatus, { fa: string; tone: SemanticTone }> = {
  LIVE_MT5_READ_ONLY: { fa: 'MT5 واقعی (فقط‌خواندنی)', tone: 'ok' },
  SIMULATED: { fa: 'شبیه‌سازی‌شده (SIMULATED)', tone: 'warn' },
  NOT_AVAILABLE: { fa: 'ناموجود', tone: 'muted' },
  UNKNOWN: { fa: 'نامشخص', tone: 'muted' },
};

export const FRESHNESS_LABELS: Record<FreshnessStatus, { fa: string; tone: SemanticTone }> = {
  FRESH: { fa: 'تازه (FRESH)', tone: 'ok' },
  STALE: { fa: 'کهنه (STALE)', tone: 'warn' },
  INVALID: { fa: 'نامعتبر (INVALID)', tone: 'error' },
  UNKNOWN: { fa: 'نامشخص (UNKNOWN)', tone: 'muted' },
};

export const VALIDITY_LABELS: Record<DataValidityStatus, { fa: string; tone: SemanticTone }> = {
  VALID: { fa: 'معتبر', tone: 'ok' },
  INCOMPLETE: { fa: 'ناقص', tone: 'warn' },
  INVALID: { fa: 'نامعتبر', tone: 'error' },
  DISCONNECTED: { fa: 'قطع', tone: 'error' },
  NOT_AVAILABLE: { fa: 'ناموجود', tone: 'muted' },
  IDENTITY_MISMATCH: { fa: 'عدم تطابق هویت حساب/بروکر', tone: 'error' },
};

export const GATE_B_STATUS_LABELS: Record<GateBStatus, { fa: string; tone: SemanticTone }> = {
  PASS: { fa: 'قبول (PASS)', tone: 'ok' },
  FAIL: { fa: 'مردود (FAIL)', tone: 'error' },
  WARN: { fa: 'هشدار (WARN)', tone: 'warn' },
  BLOCKED: { fa: 'مسدود (BLOCKED)', tone: 'error' },
  NOT_VERIFIED: { fa: 'تأییدنشده (NOT_VERIFIED)', tone: 'warn' },
  NOT_APPLICABLE: { fa: 'خارج از دامنه (N/A)', tone: 'muted' },
};

export function getReadinessLabel(state: string | null | undefined): {
  fa: string;
  tone: SemanticTone;
} {
  if (!state) return { fa: 'نامشخص', tone: 'muted' };
  if (state in READINESS_LABELS) {
    return READINESS_LABELS[state as ReadinessState];
  }
  return { fa: state, tone: 'warn' };
}

export function formatPersianDateTime(isoUtc: string | null | undefined): string {
  if (!isoUtc) return 'ثبت نشده';
  const parsed = new Date(isoUtc);
  if (Number.isNaN(parsed.getTime())) return isoUtc;
  try {
    return new Intl.DateTimeFormat('fa-IR', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
      timeZone: 'UTC',
    }).format(parsed) + ' UTC';
  } catch {
    return isoUtc;
  }
}

export function formatDecimalText(
  value: string | number | null | undefined,
  fallback = 'نامشخص'
): string {
  if (value === null || value === undefined || value === '') return fallback;
  return String(value);
}

/**
 * Exact decimal difference (ask - bid) without floating-point rounding drift.
 * Returns null if either value is missing or non-decimal.
 */
export function computeExactDecimalDiff(
  ask: string | null | undefined,
  bid: string | null | undefined
): { diffText: string; isInverted: boolean } | null {
  if (!ask || !bid) return null;
  const decRe = /^-?\d+(\.\d+)?$/;
  const askClean = ask.trim();
  const bidClean = bid.trim();
  if (!decRe.test(askClean) || !decRe.test(bidClean)) return null;

  const parseScaled = (text: string): { negative: boolean; digits: string; scale: number } => {
    const negative = text.startsWith('-');
    const body = negative ? text.slice(1) : text;
    const [intPart, fracPart = ''] = body.split('.');
    return { negative, digits: intPart + fracPart, scale: fracPart.length };
  };

  const a = parseScaled(askClean);
  const b = parseScaled(bidClean);
  const maxScale = Math.max(a.scale, b.scale);
  const aBig =
    (a.negative ? -1n : 1n) * BigInt(a.digits + '0'.repeat(maxScale - a.scale));
  const bBig =
    (b.negative ? -1n : 1n) * BigInt(b.digits + '0'.repeat(maxScale - b.scale));
  const diff = aBig - bBig;
  const isInverted = diff < 0n;
  const absStr = (diff < 0n ? -diff : diff).toString().padStart(maxScale + 1, '0');
  const rawFormatted =
    maxScale === 0
      ? absStr
      : `${absStr.slice(0, absStr.length - maxScale)}.${absStr.slice(absStr.length - maxScale)}`;
  const trimmed = maxScale === 0 ? rawFormatted : rawFormatted.replace(/(\.\d*?[1-9])0+$/, '$1').replace(/\.0+$/, '');
  return { diffText: `${isInverted ? '-' : ''}${trimmed}`, isInverted };
}

export interface SymbolFieldMeta {
  key: keyof SymbolSpecDTO;
  labelFa: string;
  essential: boolean;
}

/** Canonical list of all 27 P1.5 SymbolSpecDTO fields matching core/broker/models.py. */
export const SYMBOL_SPEC_FIELDS: SymbolFieldMeta[] = [
  { key: 'symbol', labelFa: 'نام نماد', essential: true },
  { key: 'base_currency', labelFa: 'ارز پایه', essential: false },
  { key: 'quote_currency', labelFa: 'ارز مظنه', essential: false },
  { key: 'profit_currency', labelFa: 'ارز سود/زیان', essential: true },
  { key: 'margin_currency', labelFa: 'ارز مارجین', essential: true },
  { key: 'digits', labelFa: 'تعداد ارقام اعشار', essential: false },
  { key: 'point', labelFa: 'اندازه Point', essential: false },
  { key: 'trade_tick_size', labelFa: 'اندازه Tick', essential: true },
  { key: 'trade_tick_value', labelFa: 'ارزش Tick', essential: true },
  { key: 'contract_size', labelFa: 'اندازه قرارداد', essential: true },
  { key: 'volume_min', labelFa: 'حداقل حجم', essential: true },
  { key: 'volume_max', labelFa: 'حداکثر حجم', essential: true },
  { key: 'volume_step', labelFa: 'گام حجم', essential: true },
  { key: 'volume_limit', labelFa: 'سقف حجم', essential: false },
  { key: 'stops_level', labelFa: 'سطح Stops', essential: false },
  { key: 'freeze_level', labelFa: 'سطح Freeze', essential: false },
  { key: 'trade_mode', labelFa: 'حالت معامله', essential: false },
  { key: 'calculation_mode', labelFa: 'حالت محاسبه', essential: true },
  { key: 'execution_mode', labelFa: 'حالت اجرا', essential: false },
  { key: 'filling_mode', labelFa: 'حالت Filling', essential: false },
  { key: 'expiration_mode', labelFa: 'حالت انقضا', essential: false },
  { key: 'swap_mode', labelFa: 'حالت Swap', essential: false },
  { key: 'swap_long', labelFa: 'Swap خرید', essential: false },
  { key: 'swap_short', labelFa: 'Swap فروش', essential: false },
  { key: 'margin_initial', labelFa: 'مارجین اولیه', essential: false },
  { key: 'margin_maintenance', labelFa: 'مارجین نگهداری', essential: false },
  { key: 'allowed_order_types', labelFa: 'انواع سفارش مجاز', essential: false },
];
