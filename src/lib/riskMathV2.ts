/**
 * AFTS Schema v2.0.0 Deterministic TypeScript Mirror (MIRROR ONLY — NEVER AUTHORIZE).
 *
 * Authoritative runtime risk decisions belong strictly to Python P7 (Single-Worker Batch 1).
 * This module enforces exact BigInt scaled-integer parity with core/risk/engine.py:
 * - Zero IEEE-754 floating-point arithmetic in financial math.
 * - Runtime-validated branded MoneyV2 (private Symbol brand).
 * - Pinned SIX ISO-4217 registries (list-one-2026-09-17.xml, 178 unique codes).
 * - Exact DIRECT (amount * ask) and single-step INVERSE (amount / bid) FX conversion, ROUND_CEILING 1e-8.
 * - Exact pure-BigInt floor volume ladder originating strictly at volume_min > 0.
 * - Strict RFC-3339 trailing-'Z' UTC validation (max 6 fractional digits).
 * - Synchronous pure-TS FIPS 180-4 SHA-256 + deepFreeze + absorbing 3-state PolicyGuard latch.
 * - Exact 43-code RiskRejectionCode enum, P01..P29 priority, mandatory cause, 5-field parity tuple.
 */

import {
  ISO4217_ACTIVE_FIAT_CODES,
  ISO4217_ACTIVE_FUND_CODES,
  ISO4217_MINOR_UNITS,
  ISO4217_NON_CURRENCY_SENTINELS,
  ISO4217_PRECIOUS_METAL_UNITS,
  ISO4217_SUPRANATIONAL_AND_BOND_UNITS,
} from './_iso4217Generated';

export const SCHEMA_VERSION_V2 = '2.0.0' as const;
export const MAX_DECIMAL_TOTAL_DIGITS = 64;
export const MAX_DECIMAL_FRACTIONAL_DIGITS = 36;
export const FX_CONVERTED_OUT_SCALE = 8;

export const EXACT_DECIMAL_RE = /^[+-]?\d+(\.\d+)?$/;
export const ASCII_CURRENCY_RE = /^[A-Za-z]{3}$/;
export const QUOTE_ID_RE = /^[A-Za-z0-9._:-]{1,128}$/;
export const STRICT_UTC_STR_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?Z$/;
const SHA256_HEX_RE = /^[0-9a-f]{64}$/;

const ACTIVE_FIAT_SET = new Set<string>(ISO4217_ACTIVE_FIAT_CODES);
const ACTIVE_FUND_SET = new Set<string>(ISO4217_ACTIVE_FUND_CODES);
const PRECIOUS_METAL_SET = new Set<string>(ISO4217_PRECIOUS_METAL_UNITS);
const SUPRA_BOND_SET = new Set<string>(ISO4217_SUPRANATIONAL_AND_BOND_UNITS);
const SENTINEL_SET = new Set<string>(ISO4217_NON_CURRENCY_SENTINELS);

export class InternalRiskInvariantError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'InternalRiskInvariantError';
  }
}

export class PolicyIntegrityError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'PolicyIntegrityError';
  }
}

// ===========================================================================
// Canonical Enums (1-to-1 mirror of core/domain/models.py)
// ===========================================================================

export type RiskProfileV2 = 'CAPITAL_PRESERVATION' | 'NORMAL' | 'CONTROLLED_GROWTH';
export type PriceBasisV2 = 'EXECUTABLE_PRICE_BASIS' | 'MID_OR_SIGNAL_PRICE_BASIS';
export type ProfitCalcModeV2 = 'FOREX' | 'CFD' | 'CFD_LEVERAGE' | 'FUTURES' | 'EXCHANGE_STOCKS' | 'UNKNOWN';
export type MarginCalcModeV2 = 'FOREX' | 'CFD' | 'CFD_LEVERAGE' | 'UNKNOWN';
export type MarginCalculationSourceV2 =
  | 'MT5_ORDER_CALC_MARGIN'
  | 'BROKER_MARGIN_FORMULA'
  | 'ENGINEERING_FIXTURE'
  | 'UNKNOWN';
export type FxQuoteOrientationV2 = 'DIRECT' | 'INVERSE';
export type LossCalculationSourceV2 =
  | 'TICK_VALUE_FORMULA'
  | 'MT5_ORDER_CALC_PROFIT'
  | 'MT5_TRADE_TICK_VALUE_ACCT'
  | 'UNKNOWN';
export type SpreadCostSourceV2 =
  | 'BROKER_QUOTE_SNAPSHOT'
  | 'ZERO_CONFIRMED_SPREAD'
  | 'EXECUTABLE_BASIS_ZERO'
  | 'GOVERNED_CONSERVATIVE_ESTIMATE'
  | 'UNKNOWN';
export type CommissionSourceV2 =
  | 'BROKER_FEE_SCHEDULE'
  | 'MT5_ORDER_FEE_SPEC'
  | 'ZERO_CONFIRMED_NO_COMMISSION'
  | 'UNKNOWN';
export type CommissionScheduleModeV2 = 'PER_LOT_ONLY' | 'FIXED_ONLY' | 'PER_LOT_PLUS_TOPUP';
export type SwapSourceV2 = 'BROKER_SWAP_TABLE' | 'ZERO_CONFIRMED_INTRADAY_OR_SWAP_FREE' | 'UNKNOWN';
export type ExecUncertaintySourceV2 =
  | 'GOVERNED_POLICY_DEFAULT'
  | 'EMPIRICAL_EXECUTION_VARIANCE'
  | 'BROKER_SLIPPAGE_SURCHARGE'
  | 'ZERO_WAIVED_BY_POLICY'
  | 'UNKNOWN';
export type FixedOrderCostCategoryV2 =
  | 'TICKET_MIN_COMMISSION_TOPUP'
  | 'TICKET_FLAT_BROKER_FEE'
  | 'REGULATORY_STAMP_FEE'
  | 'CLEARING_FLAT_FEE'
  | 'NONE_CONFIRMED_ZERO';
export type FixedCostSourceV2 =
  | 'BROKER_FEE_SCHEDULE'
  | 'MT5_ORDER_FEE_SPEC'
  | 'ZERO_CONFIRMED_NO_FIXED_FEE'
  | 'UNKNOWN';
export type SlippageSourceV2 = 'EMPIRICAL_DEMO' | 'ENGINEERING DEFAULT' | 'INSUFFICIENT_DATA' | 'UNKNOWN';
export type RejectionCategoryV2 =
  | 'POLICY_CLOCK'
  | 'INVALID_INPUT'
  | 'BROKER_CONSTRAINT'
  | 'RISK_LIMIT'
  | 'MARGIN_CONSTRAINT'
  | 'AUTH';

/** Exact 43-member official AFTS rejection code list (36 REJECT_* + 7 ERR_*). */
export const RISK_REJECTION_CODES_V2 = Object.freeze([
  'REJECT_POLICY_INTEGRITY_FAILED',
  'REJECT_SCHEMA_VERSION_MISMATCH',
  'REJECT_CLOCK_UNAVAILABLE',
  'REJECT_CLOCK_SKEW',
  'REJECT_INVALID_TIMESTAMP',
  'REJECT_INVALID_BROKER_SPEC',
  'REJECT_UNSUPPORTED_MARGIN_MODE',
  'REJECT_INVALID_CURRENCY',
  'REJECT_NON_MONETARY_UNIT',
  'REJECT_UNSUPPORTED_CURRENCY',
  'REJECT_CURRENCY_MISMATCH',
  'REJECT_INVALID_SPEC',
  'REJECT_FUTURE_TIMESTAMP',
  'REJECT_STALE_BROKER_SPEC',
  'REJECT_STALE_FX_QUOTE',
  'REJECT_STALE_COST_PROVENANCE',
  'REJECT_STALE_DATA',
  'REJECT_UNKNOWN_COST',
  'REJECT_DUPLICATE_COST_COMPONENT',
  'REJECT_SPREAD_DOUBLE_COUNT',
  'REJECT_UNVERIFIED_ZERO_SPREAD',
  'REJECT_DUPLICATE_FX_QUOTE',
  'REJECT_CONFLICTING_FX_QUOTE',
  'REJECT_FX_BROKER_BINDING_MISMATCH',
  'REJECT_AMBIGUOUS_FX_QUOTE',
  'REJECT_INVALID_FX_QUOTE',
  'REJECT_PORTFOLIO_CAP',
  'REJECT_FIXED_LOT_REQUIRED',
  'REJECT_FIXED_LOT_BELOW_MIN',
  'REJECT_FIXED_LOT_ABOVE_LIMIT',
  'REJECT_FIXED_LOT_OFF_LADDER',
  'REJECT_LOT_001',
  'REJECT_FIXED_LOT_OVER_BUDGET',
  'REJECT_MARGIN',
  'REJECT_SLIPPAGE_INSUFFICIENT_DATA',
  'REJECT_SLIPPAGE_TOLERANCE',
  // 7 ERR_* reserved for P7/P8 auth layer (P29 — out of Batch 1)
  'ERR_MISSING_RISK_AUTH',
  'ERR_AUTH_EXPIRED',
  'ERR_AUTH_REPLAY',
  'ERR_AUTH_STALE_BROKER_SPEC',
  'ERR_AUTH_STALE_MANDATE',
  'ERR_AUTH_STALE_DATA',
  'ERR_AUTH_PARAM_MISMATCH',
] as const);

export type RiskRejectionCodeV2 = (typeof RISK_REJECTION_CODES_V2)[number];

export type RejectionCauseV2 =
  | 'POLICY_INTEGRITY_COMPROMISED'
  | 'SCHEMA_VERSION_MISMATCH'
  | 'CLOCK_UNAVAILABLE'
  | 'CLOCK_SKEW_EXCEEDED'
  | 'INVALID_UTC_TIMESTAMP'
  | 'BROKER_SPEC_INVALID'
  | 'MARGIN_MODE_UNSUPPORTED'
  | 'CURRENCY_INVALID_OR_WITHDRAWN'
  | 'NON_MONETARY_UNIT_FORBIDDEN'
  | 'CURRENCY_NOT_ALLOWED_BY_POLICY'
  | 'CURRENCY_DENOMINATION_MISMATCH'
  | 'INVALID_FINANCIAL_VALUE_TYPE'
  | 'NON_FINITE_OR_MALFORMED_DECIMAL'
  | 'SIGN_CONSTRAINT_VIOLATION'
  | 'FIXED_COST_SUMMARY_OR_ITEM_INVALID'
  | 'FIXED_DEMO_LOT_INVALID_VALUE'
  | 'TIMESTAMP_IN_FUTURE'
  | 'BROKER_SPEC_STALE'
  | 'FX_QUOTE_STALE'
  | 'COST_PROVENANCE_STALE'
  | 'DATA_STALE'
  | 'COST_SOURCE_UNKNOWN'
  | 'COST_COMPONENT_DUPLICATED'
  | 'SPREAD_DOUBLE_COUNTED'
  | 'ZERO_SPREAD_UNVERIFIED'
  | 'FX_QUOTE_ID_DUPLICATED'
  | 'FX_QUOTE_CONFLICT'
  | 'FX_BROKER_BINDING_MISMATCH'
  | 'FX_QUOTE_AMBIGUOUS_TIE'
  | 'FX_QUOTE_INVALID_OR_MISSING'
  | 'EFFECTIVE_MAX_RISK_NOT_ABOVE_FIXED_COSTS'
  | 'FIXED_DEMO_LOT_MISSING'
  | 'FIXED_DEMO_LOT_BELOW_VOLUME_MIN'
  | 'FIXED_DEMO_LOT_ABOVE_LIMIT'
  | 'FIXED_DEMO_LOT_OFF_LADDER'
  | 'BROKER_CAP_BELOW_VOLUME_MIN'
  | 'TARGET_RISK_NOT_ABOVE_FIXED_COSTS'
  | 'TARGET_VOLUME_BELOW_VOLUME_MIN'
  | 'RISK_VOLUME_BELOW_VOLUME_MIN'
  | 'FIXED_DEMO_LOT_RISK_EXCEEDS_BUDGET'
  | 'MARGIN_INSUFFICIENT'
  | 'SLIPPAGE_SAMPLES_INSUFFICIENT'
  | 'SLIPPAGE_EXCEEDS_TOLERANCE';

export interface RejectionDetailV2 {
  readonly priorityRank: number;
  readonly code: RiskRejectionCodeV2;
  readonly category: RejectionCategoryV2;
  readonly cause: RejectionCauseV2;
  readonly fieldName: string;
  readonly message: string;
}

export function rejectionParityTuple(d: RejectionDetailV2): readonly [number, string, string, string, string] {
  return [d.priorityRank, d.code, d.category, d.cause, d.fieldName] as const;
}

function compareAscii(a: string, b: string): number {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function sortRejectionDetails(details: RejectionDetailV2[]): ReadonlyArray<RejectionDetailV2> {
  return Object.freeze(
    [...details].sort((a, b) => {
      if (a.priorityRank !== b.priorityRank) return a.priorityRank - b.priorityRank;
      const c1 = compareAscii(a.code, b.code);
      if (c1 !== 0) return c1;
      const c2 = compareAscii(a.cause, b.cause);
      if (c2 !== 0) return c2;
      return compareAscii(a.fieldName, b.fieldName);
    })
  );
}

// ===========================================================================
// ScaledInt exact BigInt arithmetic (matches core/financial/decimal_math.py)
// ===========================================================================

export interface ScaledIntV2 {
  readonly coeff: bigint;
  readonly scale: number;
}

export class FinancialMathErrorV2 extends Error {
  readonly code: RiskRejectionCodeV2;
  readonly causeTag: RejectionCauseV2;
  readonly fieldName: string;

  constructor(code: RiskRejectionCodeV2, message: string, causeTag: RejectionCauseV2, fieldName: string) {
    super(message);
    this.name = 'FinancialMathErrorV2';
    this.code = code;
    this.causeTag = causeTag;
    this.fieldName = fieldName;
  }
}

function pow10(exp: number): bigint {
  return 10n ** BigInt(exp);
}

export function parseScaledInt(value: unknown, fieldName = 'value'): ScaledIntV2 {
  if (typeof value !== 'string') {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_SPEC',
      `${fieldName}: expected exact decimal string (got ${value === null ? 'null' : typeof value}).`,
      'INVALID_FINANCIAL_VALUE_TYPE',
      fieldName
    );
  }
  if (!EXACT_DECIMAL_RE.test(value)) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_SPEC',
      `${fieldName}: malformed decimal string "${value}".`,
      'NON_FINITE_OR_MALFORMED_DECIMAL',
      fieldName
    );
  }
  const neg = value.startsWith('-');
  const body = value[0] === '+' || value[0] === '-' ? value.slice(1) : value;
  const dotIdx = body.indexOf('.');
  let totalDigits: number;
  let scale: number;
  let digits: string;
  if (dotIdx >= 0) {
    const intPart = body.slice(0, dotIdx);
    const fracPart = body.slice(dotIdx + 1);
    totalDigits = intPart.length + fracPart.length;
    scale = fracPart.length;
    digits = intPart + fracPart;
  } else {
    totalDigits = body.length;
    scale = 0;
    digits = body;
  }
  if (totalDigits > MAX_DECIMAL_TOTAL_DIGITS) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_SPEC',
      `${fieldName}: exceeds max ${MAX_DECIMAL_TOTAL_DIGITS} total digits.`,
      'NON_FINITE_OR_MALFORMED_DECIMAL',
      fieldName
    );
  }
  if (scale > MAX_DECIMAL_FRACTIONAL_DIGITS) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_SPEC',
      `${fieldName}: exceeds max ${MAX_DECIMAL_FRACTIONAL_DIGITS} fractional digits.`,
      'NON_FINITE_OR_MALFORMED_DECIMAL',
      fieldName
    );
  }
  const coeff = BigInt(digits);
  if (coeff === 0n) return { coeff: 0n, scale: 0 };
  return { coeff: neg ? -coeff : coeff, scale };
}

export function formatScaledInt(val: ScaledIntV2, minDecimals = 0): string {
  const neg = val.coeff < 0n;
  const absCoeff = neg ? -val.coeff : val.coeff;
  let digits = absCoeff.toString();
  let scale = val.scale;
  if (scale < minDecimals) {
    digits += '0'.repeat(minDecimals - scale);
    scale = minDecimals;
  }
  if (scale === 0) return `${neg ? '-' : ''}${digits}`;
  const padded = digits.padStart(scale + 1, '0');
  return `${neg ? '-' : ''}${padded.slice(0, padded.length - scale)}.${padded.slice(padded.length - scale)}`;
}

export function ceilDivNonNeg(num: bigint, den: bigint): bigint {
  if (den <= 0n) throw new InternalRiskInvariantError(`ceilDivNonNeg requires den > 0, got ${den}.`);
  if (num < 0n) throw new InternalRiskInvariantError(`ceilDivNonNeg requires num >= 0, got ${num}.`);
  const q = num / den;
  const r = num % den;
  return r > 0n ? q + 1n : q;
}

export function scaledAdd(a: ScaledIntV2, b: ScaledIntV2): ScaledIntV2 {
  const sc = Math.max(a.scale, b.scale);
  return { coeff: a.coeff * pow10(sc - a.scale) + b.coeff * pow10(sc - b.scale), scale: sc };
}

export function scaledSub(a: ScaledIntV2, b: ScaledIntV2): ScaledIntV2 {
  const sc = Math.max(a.scale, b.scale);
  return { coeff: a.coeff * pow10(sc - a.scale) - b.coeff * pow10(sc - b.scale), scale: sc };
}

export function scaledMul(a: ScaledIntV2, b: ScaledIntV2): ScaledIntV2 {
  if (a.coeff === 0n || b.coeff === 0n) return { coeff: 0n, scale: 0 };
  return { coeff: a.coeff * b.coeff, scale: a.scale + b.scale };
}

export function scaledCmp(a: ScaledIntV2, b: ScaledIntV2): -1 | 0 | 1 {
  const sc = Math.max(a.scale, b.scale);
  const ac = a.coeff * pow10(sc - a.scale);
  const bc = b.coeff * pow10(sc - b.scale);
  if (ac < bc) return -1;
  if (ac > bc) return 1;
  return 0;
}

export function scaledMax(a: ScaledIntV2, b: ScaledIntV2): ScaledIntV2 {
  return scaledCmp(a, b) >= 0 ? a : b;
}

export function scaledMin(a: ScaledIntV2, b: ScaledIntV2): ScaledIntV2 {
  return scaledCmp(a, b) <= 0 ? a : b;
}

export function scaledCeilToScale(val: ScaledIntV2, outScale: number): ScaledIntV2 {
  if (val.coeff < 0n) throw new InternalRiskInvariantError('scaledCeilToScale requires non-negative value.');
  if (val.coeff === 0n) return { coeff: 0n, scale: outScale };
  if (val.scale <= outScale) {
    return { coeff: val.coeff * pow10(outScale - val.scale), scale: outScale };
  }
  return { coeff: ceilDivNonNeg(val.coeff, pow10(val.scale - outScale)), scale: outScale };
}

export function fxConvertDirectCeil(
  amount: unknown,
  askRate: unknown,
  outScale = FX_CONVERTED_OUT_SCALE,
  fieldName = 'amount'
): ScaledIntV2 {
  const a = parseScaledInt(amount, fieldName);
  const r = parseScaledInt(askRate, 'ask');
  if (a.coeff < 0n) {
    throw new FinancialMathErrorV2('REJECT_INVALID_SPEC', `${fieldName}: must be >= 0.`, 'SIGN_CONSTRAINT_VIOLATION', fieldName);
  }
  if (r.coeff <= 0n) {
    throw new FinancialMathErrorV2('REJECT_INVALID_FX_QUOTE', 'FX ask rate must be > 0.', 'FX_QUOTE_INVALID_OR_MISSING', 'ask');
  }
  if (a.coeff === 0n) return { coeff: 0n, scale: outScale };
  const prod = a.coeff * r.coeff;
  const pScale = a.scale + r.scale;
  if (pScale <= outScale) return { coeff: prod * pow10(outScale - pScale), scale: outScale };
  return { coeff: ceilDivNonNeg(prod, pow10(pScale - outScale)), scale: outScale };
}

export function fxConvertInverseCeil(
  amount: unknown,
  bidRate: unknown,
  outScale = FX_CONVERTED_OUT_SCALE,
  fieldName = 'amount'
): ScaledIntV2 {
  const a = parseScaledInt(amount, fieldName);
  const b = parseScaledInt(bidRate, 'bid');
  if (a.coeff < 0n) {
    throw new FinancialMathErrorV2('REJECT_INVALID_SPEC', `${fieldName}: must be >= 0.`, 'SIGN_CONSTRAINT_VIOLATION', fieldName);
  }
  if (b.coeff <= 0n) {
    throw new FinancialMathErrorV2('REJECT_INVALID_FX_QUOTE', 'FX bid rate must be > 0.', 'FX_QUOTE_INVALID_OR_MISSING', 'bid');
  }
  if (a.coeff === 0n) return { coeff: 0n, scale: outScale };
  const numExp = b.scale + outScale;
  const denExp = a.scale;
  const num = numExp >= denExp ? a.coeff * pow10(numExp - denExp) : a.coeff;
  const den = numExp >= denExp ? b.coeff : b.coeff * pow10(denExp - numExp);
  return { coeff: ceilDivNonNeg(num, den), scale: outScale };
}

export function convertCurrencyCeiling(
  amount: unknown,
  rate: unknown,
  orientation: FxQuoteOrientationV2,
  outScale = FX_CONVERTED_OUT_SCALE,
  fieldName = 'amount'
): ScaledIntV2 {
  if (orientation === 'DIRECT') return fxConvertDirectCeil(amount, rate, outScale, fieldName);
  if (orientation === 'INVERSE') return fxConvertInverseCeil(amount, rate, outScale, fieldName);
  throw new FinancialMathErrorV2(
    'REJECT_INVALID_FX_QUOTE',
    `Unsupported FX quote orientation: ${String(orientation)}`,
    'FX_QUOTE_INVALID_OR_MISSING',
    'orientation'
  );
}

/** Exact floor(((numerator / denominator) - volumeMin) / volumeStep). Returns -1n when < volumeMin. */
export function exactFloorLadderSteps(
  numerator: ScaledIntV2,
  denominator: ScaledIntV2,
  volumeMin: ScaledIntV2,
  volumeStep: ScaledIntV2
): bigint {
  if (denominator.coeff <= 0n) throw new InternalRiskInvariantError('exactFloorLadderSteps requires denominator > 0.');
  if (volumeMin.coeff <= 0n) throw new InternalRiskInvariantError('exactFloorLadderSteps requires volumeMin > 0.');
  if (volumeStep.coeff <= 0n) throw new InternalRiskInvariantError('exactFloorLadderSteps requires volumeStep > 0.');
  const top =
    numerator.coeff * pow10(denominator.scale + volumeMin.scale + volumeStep.scale) -
    volumeMin.coeff * denominator.coeff * pow10(numerator.scale + volumeStep.scale);
  const bot = volumeStep.coeff * denominator.coeff * pow10(numerator.scale + volumeMin.scale);
  if (top < 0n) return -1n;
  return top / bot;
}

export function scaledIsOnVolumeLadder(volume: ScaledIntV2, volumeMin: ScaledIntV2, volumeStep: ScaledIntV2): boolean {
  if (volumeMin.coeff <= 0n || volumeStep.coeff <= 0n) return false;
  if (scaledCmp(volume, volumeMin) < 0) return false;
  const diff = scaledSub(volume, volumeMin);
  const sc = Math.max(diff.scale, volumeStep.scale);
  return (diff.coeff * pow10(sc - diff.scale)) % (volumeStep.coeff * pow10(sc - volumeStep.scale)) === 0n;
}

// ===========================================================================
// Branded runtime-validated MoneyV2 (private Symbol brand)
// ===========================================================================

const MONEY_BRAND: unique symbol = Symbol('AFTS_MoneyV2');

export interface MoneyV2 {
  readonly [MONEY_BRAND]: true;
  readonly amount: string;
  readonly currency: string;
}

export function createMoney(rawAmount: unknown, rawCurrency: unknown): MoneyV2 {
  parseScaledInt(rawAmount, 'amount');
  if (typeof rawCurrency !== 'string' || !ASCII_CURRENCY_RE.test(rawCurrency)) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_CURRENCY',
      `Invalid ISO currency code format: ${String(rawCurrency)}`,
      'CURRENCY_INVALID_OR_WITHDRAWN',
      'currency'
    );
  }
  return Object.freeze({
    [MONEY_BRAND]: true as const,
    amount: rawAmount as string,
    currency: rawCurrency.toUpperCase(),
  });
}

export function isValidMoney(val: unknown): val is MoneyV2 {
  if (typeof val !== 'object' || val === null) return false;
  if (!(MONEY_BRAND in val) || (val as Record<symbol, unknown>)[MONEY_BRAND] !== true) return false;
  const m = val as MoneyV2;
  if (typeof m.amount !== 'string' || typeof m.currency !== 'string') return false;
  if (!ASCII_CURRENCY_RE.test(m.currency)) return false;
  try {
    parseScaledInt(m.amount, 'amount');
  } catch {
    return false;
  }
  return true;
}

// ===========================================================================
// ISO-4217 classification & strict UTC validation
// ===========================================================================

export function validateCurrencyClassification(
  rawCurrency: unknown,
  supportedMonetaryCurrencies: ReadonlySet<string>,
  fieldName: string,
  allowActiveExtensionCodes: ReadonlySet<string> = new Set()
): string {
  if (typeof rawCurrency !== 'string' || !ASCII_CURRENCY_RE.test(rawCurrency)) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_CURRENCY',
      `${fieldName}: invalid currency code format ${String(rawCurrency)}.`,
      'CURRENCY_INVALID_OR_WITHDRAWN',
      fieldName
    );
  }
  const code = rawCurrency.toUpperCase();
  if (PRECIOUS_METAL_SET.has(code) || SUPRA_BOND_SET.has(code) || SENTINEL_SET.has(code)) {
    throw new FinancialMathErrorV2(
      'REJECT_NON_MONETARY_UNIT',
      `${fieldName}: ${code} is a non-monetary unit and forbidden in monetary fields.`,
      'NON_MONETARY_UNIT_FORBIDDEN',
      fieldName
    );
  }
  if (allowActiveExtensionCodes.has(code)) return code;
  if (!ACTIVE_FIAT_SET.has(code) && !ACTIVE_FUND_SET.has(code)) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_CURRENCY',
      `${fieldName}: ${code} is not an active ISO-4217 currency or authorized extension.`,
      'CURRENCY_INVALID_OR_WITHDRAWN',
      fieldName
    );
  }
  if (!supportedMonetaryCurrencies.has(code)) {
    throw new FinancialMathErrorV2(
      'REJECT_UNSUPPORTED_CURRENCY',
      `${fieldName}: ${code} is ISO-valid but not enabled by governance policy.`,
      'CURRENCY_NOT_ALLOWED_BY_POLICY',
      fieldName
    );
  }
  return code;
}

function isLeapYear(year: number): boolean {
  return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
}

function daysInMonth(year: number, month: number): number {
  if (month === 2) return isLeapYear(year) ? 29 : 28;
  if (month === 4 || month === 6 || month === 9 || month === 11) return 30;
  return 31;
}

export function parseStrictUtcTimestamp(raw: unknown, fieldName: string): { epochMicros: bigint; canonical: string } {
  if (typeof raw !== 'string') {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_TIMESTAMP',
      `${fieldName}: expected strict UTC string (got ${raw === null ? 'null' : typeof raw}).`,
      'INVALID_UTC_TIMESTAMP',
      fieldName
    );
  }
  const m = STRICT_UTC_STR_RE.exec(raw);
  if (!m) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_TIMESTAMP',
      `${fieldName}: invalid strict UTC format "${raw}" (trailing 'Z', max 6 frac digits).`,
      'INVALID_UTC_TIMESTAMP',
      fieldName
    );
  }
  const year = Number.parseInt(m[1], 10);
  const month = Number.parseInt(m[2], 10);
  const day = Number.parseInt(m[3], 10);
  const hour = Number.parseInt(m[4], 10);
  const minute = Number.parseInt(m[5], 10);
  const second = Number.parseInt(m[6], 10);
  const fracRaw = m[7] ?? '';
  if (
    year < 1 ||
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > daysInMonth(year, month) ||
    hour > 23 ||
    minute > 59 ||
    second > 59
  ) {
    throw new FinancialMathErrorV2(
      'REJECT_INVALID_TIMESTAMP',
      `${fieldName}: calendar-invalid UTC timestamp "${raw}".`,
      'INVALID_UTC_TIMESTAMP',
      fieldName
    );
  }
  const micros = BigInt((fracRaw + '000000').slice(0, 6));
  const ms = Date.UTC(year, month - 1, day, hour, minute, second, 0);
  // Adjust for Date.UTC year 0..99 mapping to 1900..1999
  const dt = new Date(ms);
  dt.setUTCFullYear(year);
  const epochSeconds = BigInt(Math.floor(dt.getTime() / 1000));
  const epochMicros = epochSeconds * 1_000_000n + micros;
  const trimmedFrac = fracRaw.replace(/0+$/, '');
  const base = `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:${m[6]}`;
  const canonical = trimmedFrac.length > 0 ? `${base}.${trimmedFrac}Z` : `${base}Z`;
  return { epochMicros, canonical };
}

// ===========================================================================
// Pure-TS synchronous FIPS 180-4 SHA-256 (zero async / zero WebCrypto needed)
// ===========================================================================

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function rotr(x: number, n: number): number {
  return (x >>> n) | (x << (32 - n));
}

export function sha256HexSync(input: string): string {
  const bytes = new TextEncoder().encode(input);
  const bitLen = BigInt(bytes.length) * 8n;
  const paddedLen = Math.ceil((bytes.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(bytes);
  padded[bytes.length] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(paddedLen - 8, Number((bitLen >> 32n) & 0xffffffffn), false);
  view.setUint32(paddedLen - 4, Number(bitLen & 0xffffffffn), false);

  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      w[i] = view.getUint32(offset + i * 4, false);
    }
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }

  return [h0, h1, h2, h3, h4, h5, h6, h7].map((x) => x.toString(16).padStart(8, '0')).join('');
}

function canonicalStringify(val: unknown): string {
  if (val === null || typeof val === 'boolean' || typeof val === 'number' || typeof val === 'string') {
    return JSON.stringify(val);
  }
  if (Array.isArray(val)) {
    return `[${val.map(canonicalStringify).join(',')}]`;
  }
  if (typeof val === 'object') {
    const rec = val as Record<string, unknown>;
    const keys = Object.keys(rec).sort(compareAscii);
    return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalStringify(rec[k])}`).join(',')}}`;
  }
  throw new PolicyIntegrityError(`Unsupported type in canonical JSON: ${typeof val}`);
}

export function deepFreeze<T>(value: T): T {
  if (value === null || typeof value !== 'object') return value;
  if (value instanceof Map) {
    const obj: Record<string, unknown> = Object.create(null);
    for (const [k, v] of value.entries()) {
      obj[String(k)] = deepFreeze(v);
    }
    return Object.freeze(obj) as unknown as T;
  }
  if (value instanceof Set) {
    const arr = Array.from(value.values(), (v) => deepFreeze(v));
    return Object.freeze(arr) as unknown as T;
  }
  if (Array.isArray(value)) {
    for (const item of value) deepFreeze(item);
    return Object.freeze(value);
  }
  const rec = value as Record<string, unknown>;
  for (const key of Object.keys(rec)) {
    deepFreeze(rec[key]);
  }
  return Object.freeze(value);
}

function constantTimeHexEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

// ===========================================================================
// Governance Policy V2, TrustAnchor, and Absorbing 3-State PolicyGuard Mirror
// ===========================================================================

export interface ProfileLimitsV2 {
  readonly targetRiskPct: string;
  readonly maxRiskPct: string;
  readonly openPortfolioCapPct: string;
  readonly ddWarnPct: string;
  readonly ddReducePct: string;
  readonly ddFreezePct: string;
  readonly ddHardStopPct: string;
}

export interface BrokerCurrencyExtensionV2 {
  readonly extensionCode: string;
  readonly brokerId: string;
  readonly settlementCurrency: string;
  readonly governanceRef: string;
  readonly effectiveFromUtc: string;
  readonly expiresAtUtc: string;
}

export interface BrokerSymbolMappingV2 {
  readonly brokerId: string;
  readonly mappingRef: string;
  readonly brokerSymbol: string;
  readonly baseCurrency: string;
  readonly counterCurrency: string;
  readonly authorizedQuoteSources: ReadonlyArray<string>;
}

export interface TrustAnchorV2 {
  readonly expectedVersion: string;
  readonly expectedSha256: string;
  readonly sourceTag: string;
}

export interface RiskGovernancePolicyV2 {
  readonly schemaVersion: string;
  readonly policyVersion: string;
  readonly policySha256: string;
  readonly supportedMonetaryCurrencies: ReadonlyArray<string>;
  readonly currencyExtensions: ReadonlyArray<BrokerCurrencyExtensionV2>;
  readonly symbolMappings: ReadonlyArray<BrokerSymbolMappingV2>;
  readonly authorizedFxQuoteSources: ReadonlyArray<string>;
  readonly fxSourcePriority: ReadonlyArray<string>;
  readonly authorizedZeroSpreadSources: ReadonlyArray<string>;
  readonly supportedMarginModes: ReadonlyArray<MarginCalcModeV2>;
  readonly parityCurrencyPairs: ReadonlyArray<readonly [string, string]>;
  readonly maxBrokerSpecAgeSeconds: number;
  readonly maxFxQuoteAgeSeconds: number;
  readonly maxSpreadAgeSeconds: number;
  readonly maxCostAgeSeconds: number;
  readonly maxClockDriftSeconds: number;
  readonly minExecUncertaintySamples: number;
  readonly maxApprovedDemoLot: string | null;
  readonly profileLimits: Readonly<Record<RiskProfileV2, ProfileLimitsV2>>;
}

function canonicalSortStringSet(items: ReadonlyArray<string>): string[] {
  return [...new Set(items)].sort(compareAscii);
}

function canonicalSortPairs(pairs: ReadonlyArray<readonly [string, string]>): [string, string][] {
  const uniq = new Map<string, [string, string]>();
  for (const [a, b] of pairs) {
    const key = canonicalStringify([a, b]);
    uniq.set(key, [a, b]);
  }
  return [...uniq.entries()].sort((a, b) => compareAscii(a[0], b[0])).map(([, pair]) => pair);
}

export function computePolicyContentSha256(policy: RiskGovernancePolicyV2): string {
  const payload = {
    authorized_fx_quote_sources: canonicalSortStringSet(policy.authorizedFxQuoteSources),
    authorized_zero_spread_sources: canonicalSortStringSet(policy.authorizedZeroSpreadSources),
    currency_extensions: policy.currencyExtensions.map((e) => ({
      broker_id: e.brokerId,
      effective_from_utc: parseStrictUtcTimestamp(e.effectiveFromUtc, 'effective_from_utc').canonical,
      expires_at_utc: parseStrictUtcTimestamp(e.expiresAtUtc, 'expires_at_utc').canonical,
      extension_code: e.extensionCode,
      governance_ref: e.governanceRef,
      settlement_currency: e.settlementCurrency,
    })),
    fx_source_priority: [...policy.fxSourcePriority],
    max_approved_demo_lot: policy.maxApprovedDemoLot,
    max_broker_spec_age_seconds: policy.maxBrokerSpecAgeSeconds,
    max_clock_drift_seconds: policy.maxClockDriftSeconds,
    max_cost_age_seconds: policy.maxCostAgeSeconds,
    max_fx_quote_age_seconds: policy.maxFxQuoteAgeSeconds,
    max_spread_age_seconds: policy.maxSpreadAgeSeconds,
    min_exec_uncertainty_samples: policy.minExecUncertaintySamples,
    parity_currency_pairs: canonicalSortPairs(policy.parityCurrencyPairs),
    policy_version: policy.policyVersion,
    profile_limits: {
      CAPITAL_PRESERVATION: {
        dd_freeze_pct: policy.profileLimits.CAPITAL_PRESERVATION.ddFreezePct,
        dd_hard_stop_pct: policy.profileLimits.CAPITAL_PRESERVATION.ddHardStopPct,
        dd_reduce_pct: policy.profileLimits.CAPITAL_PRESERVATION.ddReducePct,
        dd_warn_pct: policy.profileLimits.CAPITAL_PRESERVATION.ddWarnPct,
        max_risk_pct: policy.profileLimits.CAPITAL_PRESERVATION.maxRiskPct,
        open_portfolio_cap_pct: policy.profileLimits.CAPITAL_PRESERVATION.openPortfolioCapPct,
        target_risk_pct: policy.profileLimits.CAPITAL_PRESERVATION.targetRiskPct,
      },
      CONTROLLED_GROWTH: {
        dd_freeze_pct: policy.profileLimits.CONTROLLED_GROWTH.ddFreezePct,
        dd_hard_stop_pct: policy.profileLimits.CONTROLLED_GROWTH.ddHardStopPct,
        dd_reduce_pct: policy.profileLimits.CONTROLLED_GROWTH.ddReducePct,
        dd_warn_pct: policy.profileLimits.CONTROLLED_GROWTH.ddWarnPct,
        max_risk_pct: policy.profileLimits.CONTROLLED_GROWTH.maxRiskPct,
        open_portfolio_cap_pct: policy.profileLimits.CONTROLLED_GROWTH.openPortfolioCapPct,
        target_risk_pct: policy.profileLimits.CONTROLLED_GROWTH.targetRiskPct,
      },
      NORMAL: {
        dd_freeze_pct: policy.profileLimits.NORMAL.ddFreezePct,
        dd_hard_stop_pct: policy.profileLimits.NORMAL.ddHardStopPct,
        dd_reduce_pct: policy.profileLimits.NORMAL.ddReducePct,
        dd_warn_pct: policy.profileLimits.NORMAL.ddWarnPct,
        max_risk_pct: policy.profileLimits.NORMAL.maxRiskPct,
        open_portfolio_cap_pct: policy.profileLimits.NORMAL.openPortfolioCapPct,
        target_risk_pct: policy.profileLimits.NORMAL.targetRiskPct,
      },
    },
    schema_version: policy.schemaVersion,
    supported_margin_modes: canonicalSortStringSet(policy.supportedMarginModes),
    supported_monetary_currencies: canonicalSortStringSet(policy.supportedMonetaryCurrencies),
    symbol_mappings: policy.symbolMappings.map((m) => ({
      authorized_quote_sources: canonicalSortStringSet(m.authorizedQuoteSources),
      base_currency: m.baseCurrency,
      broker_id: m.brokerId,
      broker_symbol: m.brokerSymbol,
      counter_currency: m.counterCurrency,
      mapping_ref: m.mappingRef,
    })),
  };
  return sha256HexSync(canonicalStringify(payload));
}

function cloneAndFreezePolicy(policy: RiskGovernancePolicyV2): RiskGovernancePolicyV2 {
  return deepFreeze({
    schemaVersion: policy.schemaVersion,
    policyVersion: policy.policyVersion,
    policySha256: policy.policySha256,
    supportedMonetaryCurrencies: [...policy.supportedMonetaryCurrencies],
    currencyExtensions: policy.currencyExtensions.map((e) => ({ ...e })),
    symbolMappings: policy.symbolMappings.map((m) => ({
      ...m,
      authorizedQuoteSources: [...m.authorizedQuoteSources],
    })),
    authorizedFxQuoteSources: [...policy.authorizedFxQuoteSources],
    fxSourcePriority: [...policy.fxSourcePriority],
    authorizedZeroSpreadSources: [...policy.authorizedZeroSpreadSources],
    supportedMarginModes: [...policy.supportedMarginModes],
    parityCurrencyPairs: policy.parityCurrencyPairs.map(([a, b]) => [a, b] as const),
    maxBrokerSpecAgeSeconds: policy.maxBrokerSpecAgeSeconds,
    maxFxQuoteAgeSeconds: policy.maxFxQuoteAgeSeconds,
    maxSpreadAgeSeconds: policy.maxSpreadAgeSeconds,
    maxCostAgeSeconds: policy.maxCostAgeSeconds,
    maxClockDriftSeconds: policy.maxClockDriftSeconds,
    minExecUncertaintySamples: policy.minExecUncertaintySamples,
    maxApprovedDemoLot: policy.maxApprovedDemoLot,
    profileLimits: {
      CAPITAL_PRESERVATION: { ...policy.profileLimits.CAPITAL_PRESERVATION },
      NORMAL: { ...policy.profileLimits.NORMAL },
      CONTROLLED_GROWTH: { ...policy.profileLimits.CONTROLLED_GROWTH },
    },
  });
}

function validatePolicySemantics(policy: RiskGovernancePolicyV2): void {
  if (policy.schemaVersion !== SCHEMA_VERSION_V2) {
    throw new PolicyIntegrityError(`Unsupported policy schema_version: ${policy.schemaVersion}`);
  }
  if (!policy.policyVersion.trim()) {
    throw new PolicyIntegrityError('policyVersion must be non-empty.');
  }
  for (const ccy of policy.supportedMonetaryCurrencies) {
    if (!ACTIVE_FIAT_SET.has(ccy)) {
      throw new PolicyIntegrityError(`supportedMonetaryCurrencies contains non-fiat/invalid code: ${ccy}`);
    }
  }
  if (new Set(policy.fxSourcePriority).size !== policy.fxSourcePriority.length) {
    throw new PolicyIntegrityError('fxSourcePriority contains duplicates.');
  }
  const prioSet = new Set(policy.fxSourcePriority);
  const authSet = new Set(policy.authorizedFxQuoteSources);
  if (prioSet.size !== authSet.size || [...prioSet].some((s) => !authSet.has(s))) {
    throw new PolicyIntegrityError('fxSourcePriority must match authorizedFxQuoteSources.');
  }
  for (const ext of policy.currencyExtensions) {
    const start = parseStrictUtcTimestamp(ext.effectiveFromUtc, 'effectiveFromUtc').epochMicros;
    const end = parseStrictUtcTimestamp(ext.expiresAtUtc, 'expiresAtUtc').epochMicros;
    if (end <= start) throw new PolicyIntegrityError('currencyExtension expiresAtUtc <= effectiveFromUtc.');
  }
  for (const [k, v] of [
    ['maxBrokerSpecAgeSeconds', policy.maxBrokerSpecAgeSeconds],
    ['maxFxQuoteAgeSeconds', policy.maxFxQuoteAgeSeconds],
    ['maxSpreadAgeSeconds', policy.maxSpreadAgeSeconds],
    ['maxCostAgeSeconds', policy.maxCostAgeSeconds],
    ['maxClockDriftSeconds', policy.maxClockDriftSeconds],
  ] as const) {
    if (!Number.isInteger(v) || v <= 0) throw new PolicyIntegrityError(`${k} must be positive integer.`);
  }
  if (!Number.isInteger(policy.minExecUncertaintySamples) || policy.minExecUncertaintySamples < 1) {
    throw new PolicyIntegrityError('minExecUncertaintySamples must be integer >= 1.');
  }
  if (policy.maxApprovedDemoLot !== null) {
    const lot = parseScaledInt(policy.maxApprovedDemoLot, 'maxApprovedDemoLot');
    if (lot.coeff <= 0n) throw new PolicyIntegrityError('maxApprovedDemoLot must be > 0.');
  }
}

export type PolicyStateV2 = 'UNINITIALIZED' | 'VERIFIED' | 'COMPROMISED';

export class PolicyGuardMirror {
  private state: PolicyStateV2 = 'UNINITIALIZED';
  private anchor: TrustAnchorV2 | null = null;
  private policy: RiskGovernancePolicyV2 | null = null;

  getState(): PolicyStateV2 {
    return this.state;
  }

  private tripLatch(): void {
    this.state = 'COMPROMISED';
    this.policy = null;
  }

  initialize(policy: RiskGovernancePolicyV2, anchor: TrustAnchorV2): void {
    if (this.state === 'COMPROMISED') {
      throw new PolicyIntegrityError('COMPROMISED_LATCH_ACTIVE: reload/restart required.');
    }
    if (this.state === 'VERIFIED') {
      throw new PolicyIntegrityError('POLICY_ALREADY_VERIFIED: runtime reload forbidden.');
    }
    try {
      if (!anchor.expectedVersion.trim() || !SHA256_HEX_RE.test(anchor.expectedSha256)) {
        throw new PolicyIntegrityError('Invalid TrustAnchor.');
      }
      this.anchor = Object.freeze({ ...anchor });
      const detached = cloneAndFreezePolicy(policy);
      validatePolicySemantics(detached);
      const computed = computePolicyContentSha256(detached);
      if (!constantTimeHexEqual(computed, this.anchor.expectedSha256)) {
        throw new PolicyIntegrityError(`Policy SHA-256 mismatch (${computed} != ${this.anchor.expectedSha256}).`);
      }
      if (detached.policyVersion !== this.anchor.expectedVersion) {
        throw new PolicyIntegrityError('Policy version mismatch.');
      }
      this.policy = detached;
      this.state = 'VERIFIED';
    } catch (err) {
      this.tripLatch();
      throw err instanceof PolicyIntegrityError ? err : new PolicyIntegrityError(String(err));
    }
  }

  acquireVerifiedSnapshot(): { snapshot: RiskGovernancePolicyV2; contentSha256: string } | null {
    if (this.state !== 'VERIFIED' || !this.policy || !this.anchor) {
      if (this.state === 'UNINITIALIZED') this.tripLatch();
      return null;
    }
    try {
      validatePolicySemantics(this.policy);
      const computed = computePolicyContentSha256(this.policy);
      if (!constantTimeHexEqual(computed, this.anchor.expectedSha256)) {
        this.tripLatch();
        return null;
      }
      if (this.policy.policyVersion !== this.anchor.expectedVersion) {
        this.tripLatch();
        return null;
      }
      const snapshot = cloneAndFreezePolicy(this.policy);
      const snapSha = computePolicyContentSha256(snapshot);
      if (!constantTimeHexEqual(snapSha, this.anchor.expectedSha256)) {
        this.tripLatch();
        return null;
      }
      return { snapshot, contentSha256: snapSha };
    } catch {
      this.tripLatch();
      return null;
    }
  }
}

const PRODUCTION_MIRROR_GUARD = new PolicyGuardMirror();

// ===========================================================================
// Risk Evaluation Request / Result v2.0.0
// ===========================================================================

export interface FxConversionQuoteV2 {
  readonly quoteId: string;
  readonly brokerId: string;
  readonly brokerSymbol: string;
  readonly baseCurrency: string;
  readonly counterCurrency: string;
  readonly mappingRef: string;
  readonly orientation: FxQuoteOrientationV2;
  readonly bid: string;
  readonly ask: string;
  readonly source: string;
  readonly capturedAtUtc: string;
}

export interface SelectedFxQuoteAuditV2 {
  readonly quoteId: string;
  readonly sourceCurrency: string;
  readonly accountCurrency: string;
  readonly brokerId: string;
  readonly brokerSymbol: string;
  readonly mappingRef: string;
  readonly orientation: FxQuoteOrientationV2;
  readonly selectedSide: 'ASK' | 'BID';
  readonly selectedRate: string;
  readonly bid: string;
  readonly ask: string;
  readonly source: string;
  readonly priorityRank: number;
  readonly capturedAtUtc: string;
  readonly convertedItemsCount: number;
}

export interface SpreadZeroConfirmationV2 {
  readonly symbol: string;
  readonly brokerId: string;
  readonly source: string;
  readonly referenceId: string;
  readonly confirmedAtUtc: string;
}

export interface SpreadAdjustmentProvenanceV2 {
  readonly source: SpreadCostSourceV2;
  readonly sourceRef: string;
  readonly brokerId: string;
  readonly symbol: string;
  readonly capturedAtUtc: string;
  readonly zeroConfirmation?: SpreadZeroConfirmationV2 | null;
}

export interface CommissionProvenanceV2 {
  readonly source: CommissionSourceV2;
  readonly sourceRef: string;
  readonly brokerId: string;
  readonly symbol: string;
  readonly capturedAtUtc: string;
}

export interface SwapProvenanceV2 {
  readonly source: SwapSourceV2;
  readonly sourceRef: string;
  readonly brokerId: string;
  readonly symbol: string;
  readonly capturedAtUtc: string;
}

export interface SlippageProvenanceV2 {
  readonly source: SlippageSourceV2;
  readonly sourceRef: string;
  readonly sampleCount: number | null;
  readonly capturedAtUtc: string;
}

export interface ExecUncertaintyProvenanceV2 {
  readonly source: ExecUncertaintySourceV2;
  readonly sourceRef: string;
  readonly policyVersion: string;
  readonly capturedAtUtc: string;
  readonly sampleCount?: number | null;
}

export interface FixedOrderCostItemV2 {
  readonly itemId: string;
  readonly category: FixedOrderCostCategoryV2;
  readonly amount: MoneyV2;
  readonly source: FixedCostSourceV2;
  readonly sourceRef: string;
  readonly brokerId: string;
  readonly symbol: string;
  readonly capturedAtUtc: string;
  readonly perLotOverlapKey?: string | null;
  readonly topupExcludesPerLotBase?: boolean;
}

export interface BrokerSpecSnapshotV2 {
  readonly brokerId: string;
  readonly symbol: string;
  readonly baseAsset: string;
  readonly quoteCurrency: string;
  readonly accountCurrency: string;
  readonly profitCurrency: string;
  readonly marginCurrency: string;
  readonly volumeMin: string | null;
  readonly volumeMax: string | null;
  readonly volumeStep: string | null;
  readonly symbolVolumeLimit: string | null;
  readonly contractSize: string | null;
  readonly tickSize: string | null;
  readonly tickValue: string | null;
  readonly profitCalcMode: ProfitCalcModeV2;
  readonly marginCalcMode: MarginCalcModeV2;
  readonly stopsLevel: string | null;
  readonly capturedAtUtc: string;
  readonly specVersion: string;
}

export interface TradeCostInputsV2 {
  readonly lossPerLotAtSl: MoneyV2;
  readonly lossSource: LossCalculationSourceV2;
  readonly entrySpreadAdjPerLot: MoneyV2;
  readonly entrySpreadProvenance: SpreadAdjustmentProvenanceV2;
  readonly exitSpreadAdjPerLot: MoneyV2;
  readonly exitSpreadProvenance: SpreadAdjustmentProvenanceV2;
  readonly commissionScheduleMode: CommissionScheduleModeV2;
  readonly commissionEntryPerLot: MoneyV2;
  readonly commissionEntryProvenance: CommissionProvenanceV2;
  readonly commissionExitPerLot: MoneyV2;
  readonly commissionExitProvenance: CommissionProvenanceV2;
  readonly swapAllowancePerLot: MoneyV2;
  readonly swapProvenance: SwapProvenanceV2;
  readonly slippageBufferPerLot: MoneyV2;
  readonly slippageProvenance: SlippageProvenanceV2;
  readonly execUncertaintyBufferPerLot: MoneyV2;
  readonly execUncertaintyProvenance: ExecUncertaintyProvenanceV2;
  readonly fixedOrderCostItems: ReadonlyArray<FixedOrderCostItemV2>;
  readonly marginPerLot: MoneyV2;
  readonly marginSource: MarginCalculationSourceV2;
}

export interface RiskEvaluationRequestV2 {
  readonly schemaVersion: string;
  readonly evalNowUtc: string;
  readonly profile: RiskProfileV2;
  readonly equity: MoneyV2;
  readonly openPositionRisk: MoneyV2;
  readonly activeReservedRisk: MoneyV2;
  readonly freeMarginAfterBuffer: MoneyV2;
  readonly priceBasis: PriceBasisV2;
  readonly brokerSpec: BrokerSpecSnapshotV2;
  readonly costs: TradeCostInputsV2;
  readonly fxQuotes: ReadonlyArray<FxConversionQuoteV2>;
  readonly fixedDemoLot?: string | null;
}

export interface RiskEvaluationResultV2 {
  readonly approved: boolean;
  readonly schemaVersion: string;
  readonly authorityTag: 'TS_MIRROR_WORKBENCH_ONLY_NEVER_AUTHORIZE' | 'TEST_POLICY_MIRROR_ONLY_NEVER_AUTHORIZE';
  readonly policyVersion: string | null;
  readonly policyContentSha256: string | null;
  readonly evaluationDigestSha256: string | null;
  readonly profile: RiskProfileV2;
  readonly priceBasis: PriceBasisV2;
  readonly accountCurrency: string;
  readonly minorUnits: number | null;
  readonly approvedVolume: string | null;
  readonly riskPerLotAccountCcy: string | null;
  readonly fixedOrderCostsAccountCcy: string | null;
  readonly totalRiskAccountCcy: string | null;
  readonly exactTotalRiskAccountCcy: string | null;
  readonly requiredMarginAccountCcy: string | null;
  readonly targetRiskAccountCcy: string | null;
  readonly maxRiskPerTradeAccountCcy: string | null;
  readonly remainingPortfolioBudgetAccountCcy: string | null;
  readonly effectiveMaxRiskAccountCcy: string | null;
  readonly selectedFxQuotes: ReadonlyArray<SelectedFxQuoteAuditV2>;
  readonly rejectionCode: RiskRejectionCodeV2 | null;
  readonly primaryCause: RejectionCauseV2 | null;
  readonly rejectionDetails: ReadonlyArray<RejectionDetailV2>;
}

const PER_LOT_OVERLAP_KEYS = new Set([
  'PER_LOT_ENTRY_COMMISSION',
  'PER_LOT_EXIT_COMMISSION',
  'SPREAD_COST',
  'SWAP_COST',
  'SLIPPAGE_COST',
  'EXEC_UNCERTAINTY_COST',
]);

function mkDetail(
  priorityRank: number,
  code: RiskRejectionCodeV2,
  category: RejectionCategoryV2,
  cause: RejectionCauseV2,
  fieldName: string,
  message: string
): RejectionDetailV2 {
  return { priorityRank, code, category, cause, fieldName, message };
}

function rejectV2(
  req: RiskEvaluationRequestV2,
  details: RejectionDetailV2[],
  authorityTag: RiskEvaluationResultV2['authorityTag'],
  policyVersion: string | null = null,
  policyContentSha256: string | null = null,
  minorUnits: number | null = null,
  selectedFxQuotes: ReadonlyArray<SelectedFxQuoteAuditV2> = []
): RiskEvaluationResultV2 {
  if (details.length === 0) {
    throw new InternalRiskInvariantError('rejectV2 called with empty rejection details.');
  }
  const ordered = sortRejectionDetails(details);
  const primary = ordered[0];
  return {
    approved: false,
    schemaVersion: SCHEMA_VERSION_V2,
    authorityTag,
    policyVersion,
    policyContentSha256,
    evaluationDigestSha256: null,
    profile: req.profile,
    priceBasis: req.priceBasis,
    accountCurrency: typeof req.brokerSpec.accountCurrency === 'string' ? req.brokerSpec.accountCurrency : 'UNKNOWN',
    minorUnits,
    approvedVolume: null,
    riskPerLotAccountCcy: null,
    fixedOrderCostsAccountCcy: null,
    totalRiskAccountCcy: null,
    exactTotalRiskAccountCcy: null,
    requiredMarginAccountCcy: null,
    targetRiskAccountCcy: null,
    maxRiskPerTradeAccountCcy: null,
    remainingPortfolioBudgetAccountCcy: null,
    effectiveMaxRiskAccountCcy: null,
    selectedFxQuotes,
    rejectionCode: primary.code,
    primaryCause: primary.cause,
    rejectionDetails: ordered,
  };
}

function checkFreshness(
  rawTs: unknown,
  evalNowUs: bigint,
  maxAgeSeconds: number,
  fieldName: string,
  staleCode: RiskRejectionCodeV2,
  staleCause: RejectionCauseV2,
  staleRank: number
): { tsUs: bigint | null; err: RejectionDetailV2 | null } {
  let parsed: { epochMicros: bigint; canonical: string };
  try {
    parsed = parseStrictUtcTimestamp(rawTs, fieldName);
  } catch (e) {
    const msg = e instanceof Error ? e.message : 'Invalid UTC timestamp.';
    return {
      tsUs: null,
      err: mkDetail(50, 'REJECT_INVALID_TIMESTAMP', 'INVALID_INPUT', 'INVALID_UTC_TIMESTAMP', fieldName, msg),
    };
  }
  if (parsed.epochMicros > evalNowUs) {
    return {
      tsUs: parsed.epochMicros,
      err: mkDetail(
        130,
        'REJECT_FUTURE_TIMESTAMP',
        'INVALID_INPUT',
        'TIMESTAMP_IN_FUTURE',
        fieldName,
        `${fieldName} is in the future relative to eval_now_utc.`
      ),
    };
  }
  if (evalNowUs - parsed.epochMicros > BigInt(maxAgeSeconds) * 1_000_000n) {
    return {
      tsUs: parsed.epochMicros,
      err: mkDetail(
        staleRank,
        staleCode,
        'INVALID_INPUT',
        staleCause,
        fieldName,
        `${fieldName} exceeded freshness TTL of ${maxAgeSeconds}s.`
      ),
    };
  }
  return { tsUs: parsed.epochMicros, err: null };
}

function validateMoneyField(
  val: unknown,
  fieldName: string,
  positive: boolean,
  supportedSet: ReadonlySet<string>,
  activeExt: ReadonlySet<string>,
  expectedCurrency: string | null = null
): { amount: ScaledIntV2 | null; currency: string | null; errors: RejectionDetailV2[] } {
  const errors: RejectionDetailV2[] = [];
  if (!isValidMoney(val)) {
    errors.push(
      mkDetail(
        120,
        'REJECT_INVALID_SPEC',
        'INVALID_INPUT',
        'INVALID_FINANCIAL_VALUE_TYPE',
        fieldName,
        `${fieldName}: must be runtime-validated MoneyV2 instance.`
      )
    );
    return { amount: null, currency: null, errors };
  }
  let ccy: string | null = null;
  try {
    ccy = validateCurrencyClassification(val.currency, supportedSet, `${fieldName}.currency`, activeExt);
  } catch (e) {
    if (e instanceof FinancialMathErrorV2) {
      const rank = e.code === 'REJECT_NON_MONETARY_UNIT' ? 90 : e.code === 'REJECT_UNSUPPORTED_CURRENCY' ? 100 : 80;
      errors.push(mkDetail(rank, e.code, 'INVALID_INPUT', e.causeTag, `${fieldName}.currency`, e.message));
    }
  }
  if (ccy !== null && expectedCurrency !== null && ccy !== expectedCurrency) {
    errors.push(
      mkDetail(
        110,
        'REJECT_CURRENCY_MISMATCH',
        'INVALID_INPUT',
        'CURRENCY_DENOMINATION_MISMATCH',
        `${fieldName}.currency`,
        `${fieldName} currency ${ccy} != required ${expectedCurrency}.`
      )
    );
  }
  let amt: ScaledIntV2;
  try {
    amt = parseScaledInt(val.amount, fieldName);
  } catch (e) {
    const fme = e as FinancialMathErrorV2;
    errors.push(mkDetail(120, 'REJECT_INVALID_SPEC', 'INVALID_INPUT', fme.causeTag, fieldName, fme.message));
    return { amount: null, currency: ccy, errors };
  }
  if ((positive && amt.coeff <= 0n) || (!positive && amt.coeff < 0n)) {
    errors.push(
      mkDetail(
        120,
        'REJECT_INVALID_SPEC',
        'INVALID_INPUT',
        'SIGN_CONSTRAINT_VIOLATION',
        fieldName,
        `${fieldName}: must be ${positive ? '> 0' : '>= 0'}.`
      )
    );
    return { amount: null, currency: ccy, errors };
  }
  return { amount: amt, currency: ccy, errors };
}

function canonDigestDecimalStr(raw: string, fieldName: string): string {
  // Validates grammar & 64/36 bounds (rejects scientific notation/NaN/Infinity),
  // then mirrors Python format(Decimal(s), "f"): strips leading '+' and redundant
  // leading integer zeros while preserving sign and fractional trailing zeros.
  parseScaledInt(raw, fieldName);
  const neg = raw.startsWith('-');
  const body = raw[0] === '+' || raw[0] === '-' ? raw.slice(1) : raw;
  const dotIdx = body.indexOf('.');
  const rawInt = dotIdx >= 0 ? body.slice(0, dotIdx) : body;
  const fracPart = dotIdx >= 0 ? body.slice(dotIdx + 1) : '';
  const normInt = rawInt.replace(/^0+(?=\d)/, '');
  const prefix = neg ? '-' : '';
  return dotIdx >= 0 ? `${prefix}${normInt}.${fracPart}` : `${prefix}${normInt}`;
}

function decimalStringsEqual(a: string, b: string): boolean {
  try {
    return scaledCmp(parseScaledInt(a, 'fx_rate'), parseScaledInt(b, 'fx_rate')) === 0;
  } catch {
    return a === b;
  }
}

function utcTimestampsEqual(a: string, b: string): boolean {
  try {
    return (
      parseStrictUtcTimestamp(a, 'captured_at_utc').epochMicros ===
      parseStrictUtcTimestamp(b, 'captured_at_utc').epochMicros
    );
  } catch {
    return a === b;
  }
}

function canonMoneyObj(val: unknown): { amount: string; currency: string } | string {
  if (isValidMoney(val)) {
    return { amount: val.amount, currency: val.currency };
  }
  return String(val);
}

function canonSpreadProv(prov: SpreadAdjustmentProvenanceV2) {
  const conf = prov.zeroConfirmation ?? null;
  return {
    broker_id: prov.brokerId,
    captured_at_utc: parseStrictUtcTimestamp(prov.capturedAtUtc, 'captured_at_utc').canonical,
    source: prov.source,
    source_ref: prov.sourceRef,
    symbol: prov.symbol,
    zero_confirmation: conf
      ? {
          broker_id: conf.brokerId,
          confirmed_at_utc: parseStrictUtcTimestamp(conf.confirmedAtUtc, 'confirmed_at_utc').canonical,
          reference_id: conf.referenceId,
          source: conf.source,
          symbol: conf.symbol,
        }
      : null,
  };
}

function canonCommProv(prov: CommissionProvenanceV2) {
  return {
    broker_id: prov.brokerId,
    captured_at_utc: parseStrictUtcTimestamp(prov.capturedAtUtc, 'captured_at_utc').canonical,
    source: prov.source,
    source_ref: prov.sourceRef,
    symbol: prov.symbol,
  };
}

export function computeEvaluationDigestSha256(
  req: RiskEvaluationRequestV2,
  result: RiskEvaluationResultV2,
  policyContentSha256: string
): string {
  const bs = req.brokerSpec;
  const c = req.costs;
  const suppliedFx = [...req.fxQuotes]
    .sort((a, b) => compareAscii(a.quoteId, b.quoteId))
    .map((q) => ({
      ask: canonDigestDecimalStr(q.ask, 'fx_quotes.ask'),
      base_currency: q.baseCurrency,
      bid: canonDigestDecimalStr(q.bid, 'fx_quotes.bid'),
      broker_id: q.brokerId,
      broker_symbol: q.brokerSymbol,
      captured_at_utc: parseStrictUtcTimestamp(q.capturedAtUtc, 'captured_at_utc').canonical,
      counter_currency: q.counterCurrency,
      mapping_ref: q.mappingRef,
      orientation: q.orientation,
      quote_id: q.quoteId,
      source: q.source,
    }));
  const payload = {
    active_reserved_risk: canonMoneyObj(req.activeReservedRisk),
    approved: result.approved,
    approved_volume: result.approvedVolume,
    broker_spec: {
      account_currency: bs.accountCurrency,
      base_asset: bs.baseAsset,
      broker_id: bs.brokerId,
      captured_at_utc: parseStrictUtcTimestamp(bs.capturedAtUtc, 'captured_at_utc').canonical,
      contract_size: bs.contractSize,
      margin_calc_mode: bs.marginCalcMode,
      margin_currency: bs.marginCurrency,
      profit_calc_mode: bs.profitCalcMode,
      profit_currency: bs.profitCurrency,
      quote_currency: bs.quoteCurrency,
      spec_version: bs.specVersion,
      stops_level: bs.stopsLevel,
      symbol: bs.symbol,
      symbol_volume_limit: bs.symbolVolumeLimit,
      tick_size: bs.tickSize,
      tick_value: bs.tickValue,
      volume_max: bs.volumeMax,
      volume_min: bs.volumeMin,
      volume_step: bs.volumeStep,
    },
    costs: {
      commission_entry_per_lot: canonMoneyObj(c.commissionEntryPerLot),
      commission_entry_provenance: canonCommProv(c.commissionEntryProvenance),
      commission_exit_per_lot: canonMoneyObj(c.commissionExitPerLot),
      commission_exit_provenance: canonCommProv(c.commissionExitProvenance),
      commission_schedule_mode: c.commissionScheduleMode,
      entry_spread_adj_per_lot: canonMoneyObj(c.entrySpreadAdjPerLot),
      entry_spread_provenance: canonSpreadProv(c.entrySpreadProvenance),
      exec_uncertainty_buffer_per_lot: canonMoneyObj(c.execUncertaintyBufferPerLot),
      exec_uncertainty_provenance: {
        captured_at_utc: parseStrictUtcTimestamp(
          c.execUncertaintyProvenance.capturedAtUtc,
          'captured_at_utc'
        ).canonical,
        policy_version: c.execUncertaintyProvenance.policyVersion,
        sample_count: c.execUncertaintyProvenance.sampleCount ?? null,
        source: c.execUncertaintyProvenance.source,
        source_ref: c.execUncertaintyProvenance.sourceRef,
      },
      exit_spread_adj_per_lot: canonMoneyObj(c.exitSpreadAdjPerLot),
      exit_spread_provenance: canonSpreadProv(c.exitSpreadProvenance),
      fixed_order_cost_items: c.fixedOrderCostItems.map((item) => ({
        amount: canonMoneyObj(item.amount),
        broker_id: item.brokerId,
        captured_at_utc: parseStrictUtcTimestamp(item.capturedAtUtc, 'captured_at_utc').canonical,
        category: item.category,
        item_id: item.itemId,
        per_lot_overlap_key: item.perLotOverlapKey ?? null,
        source: item.source,
        source_ref: item.sourceRef,
        symbol: item.symbol,
        topup_excludes_per_lot_base: item.topupExcludesPerLotBase ?? false,
      })),
      loss_per_lot_at_sl: canonMoneyObj(c.lossPerLotAtSl),
      loss_source: c.lossSource,
      margin_per_lot: canonMoneyObj(c.marginPerLot),
      margin_source: c.marginSource,
      slippage_buffer_per_lot: canonMoneyObj(c.slippageBufferPerLot),
      slippage_provenance: {
        captured_at_utc: parseStrictUtcTimestamp(
          c.slippageProvenance.capturedAtUtc,
          'captured_at_utc'
        ).canonical,
        sample_count: c.slippageProvenance.sampleCount,
        source: c.slippageProvenance.source,
        source_ref: c.slippageProvenance.sourceRef,
      },
      swap_allowance_per_lot: canonMoneyObj(c.swapAllowancePerLot),
      swap_provenance: {
        broker_id: c.swapProvenance.brokerId,
        captured_at_utc: parseStrictUtcTimestamp(
          c.swapProvenance.capturedAtUtc,
          'captured_at_utc'
        ).canonical,
        source: c.swapProvenance.source,
        source_ref: c.swapProvenance.sourceRef,
        symbol: c.swapProvenance.symbol,
      },
    },
    equity: canonMoneyObj(req.equity),
    eval_now_utc: parseStrictUtcTimestamp(req.evalNowUtc, 'eval_now_utc').canonical,
    exact_total_risk_account_ccy: result.exactTotalRiskAccountCcy,
    fixed_demo_lot: req.fixedDemoLot ?? null,
    free_margin_after_buffer: canonMoneyObj(req.freeMarginAfterBuffer),
    fx_quotes: suppliedFx,
    open_position_risk: canonMoneyObj(req.openPositionRisk),
    policy_content_sha256: policyContentSha256,
    policy_version: result.policyVersion,
    price_basis: req.priceBasis,
    profile: req.profile,
    required_margin_account_ccy: result.requiredMarginAccountCcy,
    schema_version: SCHEMA_VERSION_V2,
    selected_fx_quotes: result.selectedFxQuotes.map((q) => ({
      account_currency: q.accountCurrency,
      ask: canonDigestDecimalStr(q.ask, 'selected_fx_quotes.ask'),
      bid: canonDigestDecimalStr(q.bid, 'selected_fx_quotes.bid'),
      broker_id: q.brokerId,
      broker_symbol: q.brokerSymbol,
      captured_at_utc: q.capturedAtUtc,
      converted_items_count: q.convertedItemsCount,
      mapping_ref: q.mappingRef,
      orientation: q.orientation,
      priority_rank: q.priorityRank,
      quote_id: q.quoteId,
      selected_rate: canonDigestDecimalStr(q.selectedRate, 'selected_fx_quotes.selected_rate'),
      selected_side: q.selectedSide,
      source: q.source,
      source_currency: q.sourceCurrency,
    })),
  };
  return sha256HexSync(canonicalStringify(payload));
}

function quotesEqual(a: FxConversionQuoteV2, b: FxConversionQuoteV2): boolean {
  return (
    a.quoteId === b.quoteId &&
    a.brokerId === b.brokerId &&
    a.brokerSymbol === b.brokerSymbol &&
    a.baseCurrency === b.baseCurrency &&
    a.counterCurrency === b.counterCurrency &&
    a.mappingRef === b.mappingRef &&
    a.orientation === b.orientation &&
    decimalStringsEqual(a.bid, b.bid) &&
    decimalStringsEqual(a.ask, b.ask) &&
    a.source === b.source &&
    utcTimestampsEqual(a.capturedAtUtc, b.capturedAtUtc)
  );
}

function evaluateTradeRiskV2Core(
  req: RiskEvaluationRequestV2,
  policy: RiskGovernancePolicyV2,
  policyContentSha256: string,
  authorityTag: RiskEvaluationResultV2['authorityTag']
): RiskEvaluationResultV2 {
  // P02 — Schema version gate
  if (req.schemaVersion !== SCHEMA_VERSION_V2) {
    return rejectV2(
      req,
      [
        mkDetail(
          20,
          'REJECT_SCHEMA_VERSION_MISMATCH',
          'INVALID_INPUT',
          'SCHEMA_VERSION_MISMATCH',
          'schema_version',
          `Unsupported schema_version "${req.schemaVersion}" (expected "${SCHEMA_VERSION_V2}").`
        ),
      ],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  // P05 — Strict UTC validation on eval_now_utc
  let evalNowUs: bigint;
  try {
    evalNowUs = parseStrictUtcTimestamp(req.evalNowUtc, 'eval_now_utc').epochMicros;
  } catch (e) {
    return rejectV2(
      req,
      [
        mkDetail(
          50,
          'REJECT_INVALID_TIMESTAMP',
          'INVALID_INPUT',
          'INVALID_UTC_TIMESTAMP',
          'eval_now_utc',
          e instanceof Error ? e.message : 'Invalid eval_now_utc.'
        ),
      ],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  // P06 — Broker specification structural validation
  const bs = req.brokerSpec;
  if (
    !bs.brokerId.trim() ||
    !bs.symbol.trim() ||
    !bs.baseAsset.trim() ||
    !bs.specVersion.trim() ||
    bs.profitCalcMode === 'UNKNOWN'
  ) {
    return rejectV2(
      req,
      [
        mkDetail(
          60,
          'REJECT_INVALID_BROKER_SPEC',
          'BROKER_CONSTRAINT',
          'BROKER_SPEC_INVALID',
          'broker_spec',
          'Missing/UNKNOWN broker specification identity or profit_calc_mode.'
        ),
      ],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  let vmin: ScaledIntV2;
  let vmax: ScaledIntV2;
  let step: ScaledIntV2;
  let symLimit: ScaledIntV2;
  let cSize: ScaledIntV2;
  let tSize: ScaledIntV2;
  let tVal: ScaledIntV2;
  let stops: ScaledIntV2;
  try {
    vmin = parseScaledInt(bs.volumeMin, 'volume_min');
    vmax = parseScaledInt(bs.volumeMax, 'volume_max');
    step = parseScaledInt(bs.volumeStep, 'volume_step');
    symLimit = parseScaledInt(bs.symbolVolumeLimit, 'symbol_volume_limit');
    cSize = parseScaledInt(bs.contractSize, 'contract_size');
    tSize = parseScaledInt(bs.tickSize, 'tick_size');
    tVal = parseScaledInt(bs.tickValue, 'tick_value');
    stops = parseScaledInt(bs.stopsLevel, 'stops_level');
  } catch (e) {
    const fme = e as FinancialMathErrorV2;
    return rejectV2(
      req,
      [mkDetail(60, 'REJECT_INVALID_BROKER_SPEC', 'BROKER_CONSTRAINT', 'BROKER_SPEC_INVALID', fme.fieldName, fme.message)],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  if (
    vmin.coeff <= 0n ||
    vmax.coeff <= 0n ||
    step.coeff <= 0n ||
    symLimit.coeff <= 0n ||
    cSize.coeff <= 0n ||
    tSize.coeff <= 0n ||
    tVal.coeff <= 0n ||
    stops.coeff < 0n ||
    scaledCmp(vmax, vmin) < 0
  ) {
    return rejectV2(
      req,
      [
        mkDetail(
          60,
          'REJECT_INVALID_BROKER_SPEC',
          'BROKER_CONSTRAINT',
          'BROKER_SPEC_INVALID',
          'broker_spec',
          'Broker spec volume/contract/tick/stops bounds invalid (volume_min > 0 required).'
        ),
      ],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  // P07 — Margin mode supported
  if (bs.marginCalcMode === 'UNKNOWN' || !policy.supportedMarginModes.includes(bs.marginCalcMode)) {
    return rejectV2(
      req,
      [
        mkDetail(
          70,
          'REJECT_UNSUPPORTED_MARGIN_MODE',
          'BROKER_CONSTRAINT',
          'MARGIN_MODE_UNSUPPORTED',
          'margin_calc_mode',
          `Margin calc mode "${bs.marginCalcMode}" is not supported by policy.`
        ),
      ],
      authorityTag,
      policy.policyVersion,
      policyContentSha256
    );
  }

  // P08..P12 — Currency classification & Money validation
  const supportedSet = new Set(policy.supportedMonetaryCurrencies);
  const activeExt = new Set<string>();
  for (const ext of policy.currencyExtensions) {
    if (ext.brokerId !== bs.brokerId) continue;
    const startUs = parseStrictUtcTimestamp(ext.effectiveFromUtc, 'effective_from_utc').epochMicros;
    const endUs = parseStrictUtcTimestamp(ext.expiresAtUtc, 'expires_at_utc').epochMicros;
    if (startUs <= evalNowUs && evalNowUs < endUs) activeExt.add(ext.extensionCode.toUpperCase());
  }

  const p08to12: RejectionDetailV2[] = [];
  const validatedCcys: Record<string, string> = {};
  for (const [snakeName, rawCcy] of [
    ['account_currency', bs.accountCurrency],
    ['quote_currency', bs.quoteCurrency],
    ['profit_currency', bs.profitCurrency],
    ['margin_currency', bs.marginCurrency],
  ] as const) {
    try {
      validatedCcys[snakeName] = validateCurrencyClassification(rawCcy, supportedSet, snakeName, activeExt);
    } catch (e) {
      if (e instanceof FinancialMathErrorV2) {
        const rank = e.code === 'REJECT_NON_MONETARY_UNIT' ? 90 : e.code === 'REJECT_UNSUPPORTED_CURRENCY' ? 100 : 80;
        p08to12.push(mkDetail(rank, e.code, 'INVALID_INPUT', e.causeTag, snakeName, e.message));
      }
    }
  }

  const acctCcy = validatedCcys.account_currency ?? null;
  const profitCcy = validatedCcys.profit_currency ?? null;

  const eq = validateMoneyField(req.equity, 'equity', true, supportedSet, activeExt, acctCcy);
  const open = validateMoneyField(req.openPositionRisk, 'open_position_risk', false, supportedSet, activeExt, acctCcy);
  const res = validateMoneyField(req.activeReservedRisk, 'active_reserved_risk', false, supportedSet, activeExt, acctCcy);
  const fm = validateMoneyField(req.freeMarginAfterBuffer, 'free_margin_after_buffer', false, supportedSet, activeExt, acctCcy);
  p08to12.push(...eq.errors, ...open.errors, ...res.errors, ...fm.errors);

  const c = req.costs;
  let expectedLossCcy: string | null = null;
  if (c.lossSource === 'TICK_VALUE_FORMULA') expectedLossCcy = profitCcy;
  else if (c.lossSource === 'MT5_ORDER_CALC_PROFIT' || c.lossSource === 'MT5_TRADE_TICK_VALUE_ACCT') {
    expectedLossCcy = acctCcy;
  }

  const loss = validateMoneyField(c.lossPerLotAtSl, 'loss_per_lot_at_sl', true, supportedSet, activeExt, expectedLossCcy);
  const sprIn = validateMoneyField(c.entrySpreadAdjPerLot, 'entry_spread_adj_per_lot', false, supportedSet, activeExt);
  const sprOut = validateMoneyField(c.exitSpreadAdjPerLot, 'exit_spread_adj_per_lot', false, supportedSet, activeExt);
  const commIn = validateMoneyField(c.commissionEntryPerLot, 'commission_entry_per_lot', false, supportedSet, activeExt);
  const commOut = validateMoneyField(c.commissionExitPerLot, 'commission_exit_per_lot', false, supportedSet, activeExt);
  const swap = validateMoneyField(c.swapAllowancePerLot, 'swap_allowance_per_lot', false, supportedSet, activeExt);
  const slip = validateMoneyField(c.slippageBufferPerLot, 'slippage_buffer_per_lot', false, supportedSet, activeExt);
  const execU = validateMoneyField(c.execUncertaintyBufferPerLot, 'exec_uncertainty_buffer_per_lot', false, supportedSet, activeExt);
  const mrg = validateMoneyField(c.marginPerLot, 'margin_per_lot', true, supportedSet, activeExt);
  p08to12.push(
    ...loss.errors,
    ...sprIn.errors,
    ...sprOut.errors,
    ...commIn.errors,
    ...commOut.errors,
    ...swap.errors,
    ...slip.errors,
    ...execU.errors,
    ...mrg.errors
  );

  const fixedValidated: { item: FixedOrderCostItemV2; amt: ScaledIntV2; ccy: string }[] = [];
  let hasNoneZero = false;
  c.fixedOrderCostItems.forEach((item, idx) => {
    const fi = validateMoneyField(item.amount, `fixed_order_cost_items[${idx}].amount`, false, supportedSet, activeExt);
    p08to12.push(...fi.errors);
    if (item.category === 'NONE_CONFIRMED_ZERO') {
      hasNoneZero = true;
      if (fi.amount !== null && fi.amount.coeff !== 0n) {
        p08to12.push(
          mkDetail(
            120,
            'REJECT_INVALID_SPEC',
            'INVALID_INPUT',
            'FIXED_COST_SUMMARY_OR_ITEM_INVALID',
            'fixed_order_cost_items',
            'NONE_CONFIRMED_ZERO fixed cost item must have amount 0.'
          )
        );
      }
    }
    if (fi.amount !== null && fi.currency !== null) {
      fixedValidated.push({ item, amt: fi.amount, ccy: fi.currency });
    }
  });
  if (hasNoneZero && c.fixedOrderCostItems.length > 1) {
    p08to12.push(
      mkDetail(
        120,
        'REJECT_INVALID_SPEC',
        'INVALID_INPUT',
        'FIXED_COST_SUMMARY_OR_ITEM_INVALID',
        'fixed_order_cost_items',
        'NONE_CONFIRMED_ZERO cannot be combined with other fixed cost items.'
      )
    );
  }
  if (p08to12.length > 0) {
    return rejectV2(req, p08to12, authorityTag, policy.policyVersion, policyContentSha256);
  }

  if (
    !acctCcy ||
    !eq.amount ||
    !open.amount ||
    !res.amount ||
    !fm.amount ||
    !loss.amount ||
    !loss.currency ||
    !sprIn.amount ||
    !sprIn.currency ||
    !sprOut.amount ||
    !sprOut.currency ||
    !commIn.amount ||
    !commIn.currency ||
    !commOut.amount ||
    !commOut.currency ||
    !swap.amount ||
    !swap.currency ||
    !slip.amount ||
    !slip.currency ||
    !execU.amount ||
    !execU.currency ||
    !mrg.amount ||
    !mrg.currency
  ) {
    throw new InternalRiskInvariantError('Validated money fields unexpectedly null.');
  }

  const minorUnits = ISO4217_MINOR_UNITS[acctCcy] ?? 2;

  // P13 & P14 — Freshness checks
  const p13p14: RejectionDetailV2[] = [];
  const bsTs = checkFreshness(
    bs.capturedAtUtc,
    evalNowUs,
    policy.maxBrokerSpecAgeSeconds,
    'broker_spec.captured_at_utc',
    'REJECT_STALE_BROKER_SPEC',
    'BROKER_SPEC_STALE',
    141
  );
  if (bsTs.err) p13p14.push(bsTs.err);

  for (const [fName, ts, maxAge] of [
    ['entry_spread_provenance.captured_at_utc', c.entrySpreadProvenance.capturedAtUtc, policy.maxSpreadAgeSeconds],
    ['exit_spread_provenance.captured_at_utc', c.exitSpreadProvenance.capturedAtUtc, policy.maxSpreadAgeSeconds],
    ['commission_entry_provenance.captured_at_utc', c.commissionEntryProvenance.capturedAtUtc, policy.maxCostAgeSeconds],
    ['commission_exit_provenance.captured_at_utc', c.commissionExitProvenance.capturedAtUtc, policy.maxCostAgeSeconds],
    ['swap_provenance.captured_at_utc', c.swapProvenance.capturedAtUtc, policy.maxCostAgeSeconds],
    ['slippage_provenance.captured_at_utc', c.slippageProvenance.capturedAtUtc, policy.maxCostAgeSeconds],
    ['exec_uncertainty_provenance.captured_at_utc', c.execUncertaintyProvenance.capturedAtUtc, policy.maxCostAgeSeconds],
  ] as const) {
    const chk = checkFreshness(ts, evalNowUs, maxAge, fName, 'REJECT_STALE_COST_PROVENANCE', 'COST_PROVENANCE_STALE', 143);
    if (chk.err) p13p14.push(chk.err);
  }
  fixedValidated.forEach(({ item }, idx) => {
    const chk = checkFreshness(
      item.capturedAtUtc,
      evalNowUs,
      policy.maxCostAgeSeconds,
      `fixed_order_cost_items[${idx}].captured_at_utc`,
      'REJECT_STALE_COST_PROVENANCE',
      'COST_PROVENANCE_STALE',
      143
    );
    if (chk.err) p13p14.push(chk.err);
  });
  if (p13p14.length > 0) {
    return rejectV2(req, p13p14, authorityTag, policy.policyVersion, policyContentSha256, minorUnits);
  }

  // P15 — Provenance, anti-duplication, spread double-count & zero-spread confirmation
  const p15: RejectionDetailV2[] = [];
  if (c.lossSource === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'loss_source', 'loss_source is UNKNOWN.'));
  }
  if (c.marginSource === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'margin_source', 'margin_source is UNKNOWN.'));
  }
  if (c.entrySpreadProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'entry_spread_provenance', 'entry spread source is UNKNOWN.'));
  }
  if (c.exitSpreadProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'exit_spread_provenance', 'exit spread source is UNKNOWN.'));
  }
  if (c.commissionEntryProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'commission_entry_provenance', 'entry commission source is UNKNOWN.'));
  }
  if (c.commissionExitProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'commission_exit_provenance', 'exit commission source is UNKNOWN.'));
  }
  if (c.swapProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'swap_provenance', 'swap source is UNKNOWN.'));
  }
  if (c.slippageProvenance.source === 'UNKNOWN' || c.slippageProvenance.source === 'INSUFFICIENT_DATA') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'slippage_provenance', 'slippage source is UNKNOWN/INSUFFICIENT_DATA.'));
  }
  if (c.execUncertaintyProvenance.source === 'UNKNOWN') {
    p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', 'exec_uncertainty_provenance', 'exec uncertainty source is UNKNOWN.'));
  }
  // AUD-04: Validate broker_id / symbol binding on ALL broker-scoped provenance records
  for (const [provLabel, provObj] of [
    ['entry_spread_provenance', c.entrySpreadProvenance],
    ['exit_spread_provenance', c.exitSpreadProvenance],
    ['commission_entry_provenance', c.commissionEntryProvenance],
    ['commission_exit_provenance', c.commissionExitProvenance],
    ['swap_provenance', c.swapProvenance],
  ] as const) {
    if (provObj.brokerId !== bs.brokerId || provObj.symbol !== bs.symbol) {
      p15.push(
        mkDetail(
          60,
          'REJECT_INVALID_BROKER_SPEC',
          'BROKER_CONSTRAINT',
          'BROKER_SPEC_INVALID',
          provLabel,
          `${provLabel} broker_id/symbol mismatch.`
        )
      );
    }
  }

  // AUD-04: Require non-empty source_ref across ALL provenance records
  for (const [provLabel, provRef] of [
    ['entry_spread_provenance.source_ref', c.entrySpreadProvenance.sourceRef],
    ['exit_spread_provenance.source_ref', c.exitSpreadProvenance.sourceRef],
    ['commission_entry_provenance.source_ref', c.commissionEntryProvenance.sourceRef],
    ['commission_exit_provenance.source_ref', c.commissionExitProvenance.sourceRef],
    ['swap_provenance.source_ref', c.swapProvenance.sourceRef],
    ['slippage_provenance.source_ref', c.slippageProvenance.sourceRef],
    ['exec_uncertainty_provenance.source_ref', c.execUncertaintyProvenance.sourceRef],
  ] as const) {
    if (typeof provRef !== 'string' || !provRef.trim()) {
      p15.push(
        mkDetail(
          151,
          'REJECT_UNKNOWN_COST',
          'INVALID_INPUT',
          'COST_SOURCE_UNKNOWN',
          provLabel,
          `${provLabel} must be a non-empty provenance reference.`
        )
      );
    }
  }

  if (
    typeof c.execUncertaintyProvenance.policyVersion !== 'string' ||
    !c.execUncertaintyProvenance.policyVersion.trim()
  ) {
    p15.push(
      mkDetail(
        151,
        'REJECT_UNKNOWN_COST',
        'INVALID_INPUT',
        'COST_SOURCE_UNKNOWN',
        'exec_uncertainty_provenance.policy_version',
        'exec uncertainty policy_version must be non-empty.'
      )
    );
  }

  if (
    c.execUncertaintyProvenance.source === 'EMPIRICAL_EXECUTION_VARIANCE' &&
    (!Number.isInteger(c.execUncertaintyProvenance.sampleCount) ||
      (c.execUncertaintyProvenance.sampleCount ?? 0) < policy.minExecUncertaintySamples)
  ) {
    p15.push(
      mkDetail(
        151,
        'REJECT_UNKNOWN_COST',
        'INVALID_INPUT',
        'COST_SOURCE_UNKNOWN',
        'exec_uncertainty_provenance.sample_count',
        'Insufficient exec uncertainty empirical samples.'
      )
    );
  }

  if (c.commissionScheduleMode === 'FIXED_ONLY' && (commIn.amount.coeff > 0n || commOut.amount.coeff > 0n)) {
    p15.push(
      mkDetail(
        152,
        'REJECT_DUPLICATE_COST_COMPONENT',
        'INVALID_INPUT',
        'COST_COMPONENT_DUPLICATED',
        'commission_schedule_mode',
        'FIXED_ONLY forbids non-zero per-lot commission.'
      )
    );
  }

  const seenFixedKeys = new Set<string>();
  fixedValidated.forEach(({ item }, idx) => {
    if (item.source === 'UNKNOWN') {
      p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', `fixed_order_cost_items[${idx}].source`, 'Fixed order cost item source is UNKNOWN.'));
    }
    if (typeof item.sourceRef !== 'string' || !item.sourceRef.trim()) {
      p15.push(mkDetail(151, 'REJECT_UNKNOWN_COST', 'INVALID_INPUT', 'COST_SOURCE_UNKNOWN', `fixed_order_cost_items[${idx}].source_ref`, 'Fixed order cost item source_ref must be non-empty.'));
    }
    if (item.brokerId !== bs.brokerId || item.symbol !== bs.symbol) {
      p15.push(mkDetail(60, 'REJECT_INVALID_BROKER_SPEC', 'BROKER_CONSTRAINT', 'BROKER_SPEC_INVALID', `fixed_order_cost_items[${idx}]`, 'Fixed order cost item broker_id/symbol mismatch.'));
    }
    const dedupKey = `${item.category}::${item.sourceRef}`;
    if (seenFixedKeys.has(dedupKey)) {
      p15.push(mkDetail(152, 'REJECT_DUPLICATE_COST_COMPONENT', 'INVALID_INPUT', 'COST_COMPONENT_DUPLICATED', `fixed_order_cost_items[${idx}]`, 'Duplicate fixed order cost (category, source_ref).'));
    }
    seenFixedKeys.add(dedupKey);
    if (item.perLotOverlapKey && PER_LOT_OVERLAP_KEYS.has(item.perLotOverlapKey)) {
      p15.push(mkDetail(152, 'REJECT_DUPLICATE_COST_COMPONENT', 'INVALID_INPUT', 'COST_COMPONENT_DUPLICATED', `fixed_order_cost_items[${idx}].per_lot_overlap_key`, 'Fixed cost overlaps per-lot component.'));
    }
    if (item.category === 'TICKET_MIN_COMMISSION_TOPUP') {
      if (c.commissionScheduleMode === 'PER_LOT_ONLY') {
        p15.push(mkDetail(152, 'REJECT_DUPLICATE_COST_COMPONENT', 'INVALID_INPUT', 'COST_COMPONENT_DUPLICATED', `fixed_order_cost_items[${idx}]`, 'TICKET_MIN_COMMISSION_TOPUP forbidden under PER_LOT_ONLY.'));
      } else if (c.commissionScheduleMode === 'PER_LOT_PLUS_TOPUP' && !item.topupExcludesPerLotBase) {
        p15.push(mkDetail(152, 'REJECT_DUPLICATE_COST_COMPONENT', 'INVALID_INPUT', 'COST_COMPONENT_DUPLICATED', `fixed_order_cost_items[${idx}].topup_excludes_per_lot_base`, 'Top-up must attest topup_excludes_per_lot_base=true.'));
      }
    }
  });

  if (req.priceBasis === 'EXECUTABLE_PRICE_BASIS' && (sprIn.amount.coeff > 0n || sprOut.amount.coeff > 0n)) {
    p15.push(
      mkDetail(153, 'REJECT_SPREAD_DOUBLE_COUNT', 'INVALID_INPUT', 'SPREAD_DOUBLE_COUNTED', 'price_basis', 'EXECUTABLE_PRICE_BASIS forbids non-zero spread adjustments.')
    );
  }
  if (req.priceBasis === 'MID_OR_SIGNAL_PRICE_BASIS') {
    for (const [sideName, sideAmt, prov] of [
      ['entry_spread_adj_per_lot', sprIn.amount, c.entrySpreadProvenance],
      ['exit_spread_adj_per_lot', sprOut.amount, c.exitSpreadProvenance],
    ] as const) {
      if (sideAmt.coeff === 0n) {
        const conf = prov.zeroConfirmation;
        if (!conf) {
          p15.push(mkDetail(154, 'REJECT_UNVERIFIED_ZERO_SPREAD', 'INVALID_INPUT', 'ZERO_SPREAD_UNVERIFIED', sideName, `${sideName}=0 under MID_OR_SIGNAL_PRICE_BASIS requires SpreadZeroConfirmation.`));
        } else if (
          conf.brokerId !== bs.brokerId ||
          conf.symbol !== bs.symbol ||
          !policy.authorizedZeroSpreadSources.includes(conf.source) ||
          !conf.referenceId.trim()
        ) {
          p15.push(mkDetail(154, 'REJECT_UNVERIFIED_ZERO_SPREAD', 'INVALID_INPUT', 'ZERO_SPREAD_UNVERIFIED', sideName, `${sideName} SpreadZeroConfirmation binding/source invalid.`));
        } else {
          const chk = checkFreshness(
            conf.confirmedAtUtc,
            evalNowUs,
            policy.maxSpreadAgeSeconds,
            `${sideName}.zero_confirmation.confirmed_at_utc`,
            'REJECT_UNVERIFIED_ZERO_SPREAD',
            'ZERO_SPREAD_UNVERIFIED',
            154
          );
          if (chk.err) p15.push(chk.err);
        }
      }
    }
  }
  if (p15.length > 0) {
    return rejectV2(req, p15, authorityTag, policy.policyVersion, policyContentSha256, minorUnits);
  }

  // P16 — FX quote uniqueness, 7-way broker binding, selection & exact conversion
  const p16: RejectionDetailV2[] = [];
  const seenQuotes = new Map<string, FxConversionQuoteV2>();
  for (const q of req.fxQuotes) {
    if (typeof q.quoteId !== 'string' || !QUOTE_ID_RE.test(q.quoteId)) {
      p16.push(mkDetail(165, 'REJECT_INVALID_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_INVALID_OR_MISSING', 'fx_quotes.quote_id', `Invalid FX quote_id: ${String(q.quoteId)}.`));
      continue;
    }
    const prev = seenQuotes.get(q.quoteId);
    if (prev) {
      if (quotesEqual(prev, q)) {
        p16.push(mkDetail(161, 'REJECT_DUPLICATE_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_ID_DUPLICATED', `fx_quotes.${q.quoteId}`, `Duplicate byte-identical FX quote_id "${q.quoteId}".`));
      } else {
        p16.push(mkDetail(162, 'REJECT_CONFLICTING_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_CONFLICT', `fx_quotes.${q.quoteId}`, `Conflicting FX quotes share quote_id "${q.quoteId}".`));
      }
    } else {
      seenQuotes.set(q.quoteId, q);
    }
  }
  if (p16.length > 0) {
    return rejectV2(req, p16, authorityTag, policy.policyVersion, policyContentSha256, minorUnits);
  }

  const mappingsByKey = new Map<string, BrokerSymbolMappingV2>();
  for (const m of policy.symbolMappings) mappingsByKey.set(`${m.brokerId}::${m.mappingRef}`, m);

  const neededCcys = [
    loss.currency,
    sprIn.currency,
    sprOut.currency,
    commIn.currency,
    commOut.currency,
    swap.currency,
    slip.currency,
    execU.currency,
    mrg.currency,
    ...fixedValidated.map((x) => x.ccy),
  ];
  const uniqueForeign = [...new Set(neededCcys.filter((ccy) => ccy !== acctCcy))].sort(compareAscii);
  const selectedMap = new Map<string, { q: FxConversionQuoteV2; prio: number }>();

  for (const srcCcy of uniqueForeign) {
    const candidates: { prio: number; tsUs: bigint; q: FxConversionQuoteV2 }[] = [];
    let sawIssue = false;
    for (const q of req.fxQuotes) {
      const matchesDirect = q.baseCurrency === srcCcy && q.counterCurrency === acctCcy;
      const matchesInverse = q.baseCurrency === acctCcy && q.counterCurrency === srcCcy;
      if (!matchesDirect && !matchesInverse) continue;

      const mapping = mappingsByKey.get(`${q.brokerId}::${q.mappingRef}`);
      if (
        q.brokerId !== bs.brokerId ||
        !mapping ||
        mapping.brokerSymbol !== q.brokerSymbol ||
        mapping.baseCurrency !== q.baseCurrency ||
        mapping.counterCurrency !== q.counterCurrency ||
        !policy.authorizedFxQuoteSources.includes(q.source) ||
        !mapping.authorizedQuoteSources.includes(q.source)
      ) {
        sawIssue = true;
        p16.push(mkDetail(163, 'REJECT_FX_BROKER_BINDING_MISMATCH', 'INVALID_INPUT', 'FX_BROKER_BINDING_MISMATCH', `fx_quotes.${q.quoteId}`, `FX quote ${q.quoteId} failed 7-way broker/mapping/source binding.`));
        continue;
      }

      const expectedOrient: FxQuoteOrientationV2 = matchesDirect ? 'DIRECT' : 'INVERSE';
      if (q.orientation !== expectedOrient) {
        sawIssue = true;
        p16.push(mkDetail(165, 'REJECT_INVALID_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_INVALID_OR_MISSING', `fx_quotes.${q.quoteId}.orientation`, `FX quote ${q.quoteId} orientation mismatch.`));
        continue;
      }

      let bidS: ScaledIntV2;
      let askS: ScaledIntV2;
      try {
        bidS = parseScaledInt(q.bid, `fx_quotes.${q.quoteId}.bid`);
        askS = parseScaledInt(q.ask, `fx_quotes.${q.quoteId}.ask`);
      } catch (e) {
        sawIssue = true;
        p16.push(mkDetail(165, 'REJECT_INVALID_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_INVALID_OR_MISSING', `fx_quotes.${q.quoteId}`, e instanceof Error ? e.message : 'Invalid FX rate.'));
        continue;
      }
      if (bidS.coeff <= 0n || askS.coeff <= 0n || scaledCmp(askS, bidS) < 0) {
        sawIssue = true;
        p16.push(mkDetail(165, 'REJECT_INVALID_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_INVALID_OR_MISSING', `fx_quotes.${q.quoteId}`, `FX quote ${q.quoteId} has non-positive or inverted bid/ask.`));
        continue;
      }

      const tsChk = checkFreshness(q.capturedAtUtc, evalNowUs, policy.maxFxQuoteAgeSeconds, `fx_quotes.${q.quoteId}.captured_at_utc`, 'REJECT_STALE_FX_QUOTE', 'FX_QUOTE_STALE', 142);
      if (tsChk.err) {
        sawIssue = true;
        p16.push(tsChk.err);
        continue;
      }
      if (tsChk.tsUs === null) throw new InternalRiskInvariantError('Validated FX timestamp unexpectedly null.');
      candidates.push({ prio: policy.fxSourcePriority.indexOf(q.source), tsUs: tsChk.tsUs, q });
    }

    if (candidates.length === 0) {
      if (!sawIssue) {
        p16.push(mkDetail(165, 'REJECT_INVALID_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_INVALID_OR_MISSING', `fx_quotes.${srcCcy}_${acctCcy}`, `Missing direct/inverse FX quote for ${srcCcy}->${acctCcy} (triangulation forbidden).`));
      }
      continue;
    }

    const bestPrio = Math.min(...candidates.map((x) => x.prio));
    const topPrio = candidates.filter((x) => x.prio === bestPrio);
    const bestTs = topPrio.reduce((acc, cur) => (cur.tsUs > acc ? cur.tsUs : acc), topPrio[0].tsUs);
    const tied = topPrio.filter((x) => x.tsUs === bestTs).map((x) => x.q);

    if (tied.length > 1) {
      const ref = tied[0];
      const conflicting = tied.slice(1).some(
        (q) =>
          !decimalStringsEqual(q.bid, ref.bid) ||
          !decimalStringsEqual(q.ask, ref.ask) ||
          q.orientation !== ref.orientation ||
          q.brokerSymbol !== ref.brokerSymbol ||
          q.mappingRef !== ref.mappingRef
      );
      if (conflicting) {
        p16.push(mkDetail(162, 'REJECT_CONFLICTING_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_CONFLICT', `fx_quotes.${srcCcy}_${acctCcy}`, `Conflicting FX quotes tied on priority=${bestPrio} and timestamp.`));
      } else {
        p16.push(mkDetail(164, 'REJECT_AMBIGUOUS_FX_QUOTE', 'INVALID_INPUT', 'FX_QUOTE_AMBIGUOUS_TIE', `fx_quotes.${srcCcy}_${acctCcy}`, `Ambiguous duplicate-tier FX quotes tied on priority=${bestPrio} and timestamp.`));
      }
      continue;
    }
    selectedMap.set(srcCcy, { q: tied[0], prio: bestPrio });
  }

  if (p16.length > 0) {
    return rejectV2(req, p16, authorityTag, policy.policyVersion, policyContentSha256, minorUnits);
  }

  const convCounts = new Map<string, number>();
  for (const ccy of uniqueForeign) convCounts.set(ccy, 0);

  const conv = (amount: ScaledIntV2, srcCcy: string, fieldName: string): ScaledIntV2 => {
    if (srcCcy === acctCcy) return amount;
    const entry = selectedMap.get(srcCcy);
    if (!entry) throw new InternalRiskInvariantError(`Missing selected FX quote for ${srcCcy}.`);
    convCounts.set(srcCcy, (convCounts.get(srcCcy) ?? 0) + 1);
    const rate = entry.q.orientation === 'DIRECT' ? entry.q.ask : entry.q.bid;
    return convertCurrencyCeiling(amount.coeff !== 0n ? formatScaledInt(amount) : '0', rate, entry.q.orientation, FX_CONVERTED_OUT_SCALE, fieldName);
  };

  const cSl = conv(loss.amount, loss.currency, 'loss_per_lot_at_sl');
  const cSprIn = conv(sprIn.amount, sprIn.currency, 'entry_spread_adj_per_lot');
  const cSprOut = conv(sprOut.amount, sprOut.currency, 'exit_spread_adj_per_lot');
  const cCommIn = conv(commIn.amount, commIn.currency, 'commission_entry_per_lot');
  const cCommOut = conv(commOut.amount, commOut.currency, 'commission_exit_per_lot');
  const cSwap = conv(swap.amount, swap.currency, 'swap_allowance_per_lot');
  const cSlip = conv(slip.amount, slip.currency, 'slippage_buffer_per_lot');
  const cExecU = conv(execU.amount, execU.currency, 'exec_uncertainty_buffer_per_lot');
  const mAcct = conv(mrg.amount, mrg.currency, 'margin_per_lot');

  let fAcct: ScaledIntV2 = { coeff: 0n, scale: 0 };
  fixedValidated.forEach(({ amt, ccy }, idx) => {
    fAcct = scaledAdd(fAcct, conv(amt, ccy, `fixed_order_cost_items[${idx}]`));
  });

  const selectedAudit: SelectedFxQuoteAuditV2[] = uniqueForeign.map((srcCcy) => {
    const { q, prio } = selectedMap.get(srcCcy)!;
    const isDir = q.orientation === 'DIRECT';
    return {
      quoteId: q.quoteId,
      sourceCurrency: srcCcy,
      accountCurrency: acctCcy,
      brokerId: q.brokerId,
      brokerSymbol: q.brokerSymbol,
      mappingRef: q.mappingRef,
      orientation: q.orientation,
      selectedSide: isDir ? 'ASK' : 'BID',
      selectedRate: canonDigestDecimalStr(isDir ? q.ask : q.bid, 'selected_fx_quotes.selected_rate'),
      bid: canonDigestDecimalStr(q.bid, 'selected_fx_quotes.bid'),
      ask: canonDigestDecimalStr(q.ask, 'selected_fx_quotes.ask'),
      source: q.source,
      priorityRank: prio,
      capturedAtUtc: parseStrictUtcTimestamp(q.capturedAtUtc, 'captured_at_utc').canonical,
      convertedItemsCount: convCounts.get(srcCcy) ?? 0,
    };
  });

  // Exact 8-component risk per lot (F-025)
  let riskPerLotAcct: ScaledIntV2 = { coeff: 0n, scale: 0 };
  for (const comp of [cSl, cSprIn, cSprOut, cCommIn, cCommOut, cSwap, cSlip, cExecU]) {
    riskPerLotAcct = scaledAdd(riskPerLotAcct, comp);
  }

  const limits = policy.profileLimits[req.profile];
  const targetRisk = scaledMul(eq.amount, parseScaledInt(limits.targetRiskPct, 'target_risk_pct'));
  const maxRiskPerTrade = scaledMul(eq.amount, parseScaledInt(limits.maxRiskPct, 'max_risk_pct'));
  const openPortfolioCap = scaledMul(eq.amount, parseScaledInt(limits.openPortfolioCapPct, 'open_portfolio_cap_pct'));
  const exposure = scaledAdd(open.amount, res.amount);
  const remainingPortfolioBudget = scaledMax({ coeff: 0n, scale: 0 }, scaledSub(openPortfolioCap, exposure));
  const effectiveMaxRisk = scaledMin(maxRiskPerTrade, remainingPortfolioBudget);

  const brokerVolumeCap = scaledMin(vmax, symLimit);
  const policyLotCap =
    policy.maxApprovedDemoLot !== null
      ? parseScaledInt(policy.maxApprovedDemoLot, 'max_approved_demo_lot')
      : null;
  // AUD-06: Global max_approved_demo_lot enforced across ALL three profiles.
  const effectiveVolumeCap =
    policyLotCap !== null ? scaledMin(brokerVolumeCap, policyLotCap) : brokerVolumeCap;
  const oneScaled: ScaledIntV2 = { coeff: 1n, scale: 0 };

  // P17..P27 — Collect ALL applicable independent rejection details WITHOUT short-circuiting
  const details: RejectionDetailV2[] = [];
  if (scaledCmp(effectiveMaxRisk, fAcct) <= 0) {
    details.push(mkDetail(170, 'REJECT_PORTFOLIO_CAP', 'RISK_LIMIT', 'EFFECTIVE_MAX_RISK_NOT_ABOVE_FIXED_COSTS', 'effective_max_risk', 'effective_max_risk does not exceed fixed order costs.'));
  }

  const kBrokerCap = exactFloorLadderSteps(brokerVolumeCap, oneScaled, vmin, step);
  const kCap = exactFloorLadderSteps(effectiveVolumeCap, oneScaled, vmin, step);
  const kMargin = exactFloorLadderSteps(fm.amount, mAcct, vmin, step);
  const kRisk =
    scaledCmp(effectiveMaxRisk, fAcct) > 0
      ? exactFloorLadderSteps(scaledSub(effectiveMaxRisk, fAcct), riskPerLotAcct, vmin, step)
      : -1n;

  let candidate: ScaledIntV2 | null = null;
  if (req.profile === 'NORMAL') {
    if (req.fixedDemoLot === undefined || req.fixedDemoLot === null) {
      details.push(mkDetail(180, 'REJECT_FIXED_LOT_REQUIRED', 'BROKER_CONSTRAINT', 'FIXED_DEMO_LOT_MISSING', 'fixed_demo_lot', 'NORMAL mode requires explicit fixed_demo_lot.'));
    } else {
      let fixedS: ScaledIntV2 | null = null;
      try {
        const parsed = parseScaledInt(req.fixedDemoLot, 'fixed_demo_lot');
        if (parsed.coeff > 0n) fixedS = parsed;
      } catch {
        fixedS = null;
      }
      if (!fixedS) {
        details.push(mkDetail(190, 'REJECT_INVALID_SPEC', 'INVALID_INPUT', 'FIXED_DEMO_LOT_INVALID_VALUE', 'fixed_demo_lot', 'fixed_demo_lot must be an exact finite Decimal > 0.'));
      } else {
        if (scaledCmp(fixedS, vmin) < 0) {
          details.push(mkDetail(200, 'REJECT_FIXED_LOT_BELOW_MIN', 'BROKER_CONSTRAINT', 'FIXED_DEMO_LOT_BELOW_VOLUME_MIN', 'fixed_demo_lot', 'fixed_demo_lot is strictly below volume_min.'));
        }
        const aboveBroker = scaledCmp(fixedS, brokerVolumeCap) > 0;
        const abovePolicy = policyLotCap !== null && scaledCmp(fixedS, policyLotCap) > 0;
        if (aboveBroker || abovePolicy) {
          details.push(mkDetail(210, 'REJECT_FIXED_LOT_ABOVE_LIMIT', 'BROKER_CONSTRAINT', 'FIXED_DEMO_LOT_ABOVE_LIMIT', 'fixed_demo_lot', 'fixed_demo_lot exceeds broker_volume_cap or max_approved_demo_lot.'));
        }
        if (scaledCmp(fixedS, vmin) >= 0 && !scaledIsOnVolumeLadder(fixedS, vmin, step)) {
          details.push(mkDetail(220, 'REJECT_FIXED_LOT_OFF_LADDER', 'BROKER_CONSTRAINT', 'FIXED_DEMO_LOT_OFF_LADDER', 'fixed_demo_lot', 'fixed_demo_lot is not aligned to volume_min + k * volume_step.'));
        }
        const totalRiskCand = scaledAdd(fAcct, scaledMul(fixedS, riskPerLotAcct));
        const reqMarginCand = scaledMul(fixedS, mAcct);
        if (scaledCmp(totalRiskCand, effectiveMaxRisk) > 0) {
          details.push(mkDetail(250, 'REJECT_FIXED_LOT_OVER_BUDGET', 'RISK_LIMIT', 'FIXED_DEMO_LOT_RISK_EXCEEDS_BUDGET', 'total_risk_exact', 'fixed_demo_lot total risk exceeds effective_max_risk.'));
        }
        if (scaledCmp(reqMarginCand, fm.amount) > 0) {
          details.push(mkDetail(270, 'REJECT_MARGIN', 'MARGIN_CONSTRAINT', 'MARGIN_INSUFFICIENT', 'required_margin_exact', 'Required margin exceeds free_margin_after_buffer.'));
        }
        candidate = fixedS;
      }
    }
    if (kBrokerCap < 0n) {
      details.push(mkDetail(230, 'REJECT_LOT_001', 'BROKER_CONSTRAINT', 'BROKER_CAP_BELOW_VOLUME_MIN', 'broker_volume_cap', 'broker_volume_cap is below volume_min.'));
    }
  } else if (req.profile === 'CAPITAL_PRESERVATION') {
    if (kCap < 0n) {
      const capField = kBrokerCap < 0n ? 'broker_volume_cap' : 'max_approved_demo_lot';
      const capMsg =
        kBrokerCap < 0n
          ? 'broker_volume_cap is below volume_min.'
          : 'max_approved_demo_lot is below volume_min; upward rounding forbidden.';
      details.push(mkDetail(230, 'REJECT_LOT_001', 'BROKER_CONSTRAINT', 'BROKER_CAP_BELOW_VOLUME_MIN', capField, capMsg));
    }
    if (scaledCmp(effectiveMaxRisk, fAcct) > 0 && kRisk < 0n) {
      details.push(mkDetail(260, 'REJECT_LOT_001', 'RISK_LIMIT', 'RISK_VOLUME_BELOW_VOLUME_MIN', 'max_volume_risk', 'Risk-constrained volume is below volume_min; upward rounding forbidden.'));
    }
    if (kMargin < 0n) {
      details.push(mkDetail(270, 'REJECT_MARGIN', 'MARGIN_CONSTRAINT', 'MARGIN_INSUFFICIENT', 'max_volume_margin', 'Margin-constrained volume is below volume_min.'));
    }
    if (details.length === 0) candidate = vmin;
  } else {
    if (kCap < 0n) {
      const capField = kBrokerCap < 0n ? 'broker_volume_cap' : 'max_approved_demo_lot';
      const capMsg =
        kBrokerCap < 0n
          ? 'broker_volume_cap is below volume_min.'
          : 'max_approved_demo_lot is below volume_min; upward rounding forbidden.';
      details.push(mkDetail(230, 'REJECT_LOT_001', 'BROKER_CONSTRAINT', 'BROKER_CAP_BELOW_VOLUME_MIN', capField, capMsg));
    }
    let kTarget = -1n;
    if (scaledCmp(targetRisk, fAcct) <= 0) {
      details.push(mkDetail(240, 'REJECT_LOT_001', 'RISK_LIMIT', 'TARGET_RISK_NOT_ABOVE_FIXED_COSTS', 'target_risk', 'target_risk does not exceed fixed order costs.'));
    } else {
      kTarget = exactFloorLadderSteps(scaledSub(targetRisk, fAcct), riskPerLotAcct, vmin, step);
      if (kTarget < 0n) {
        details.push(mkDetail(240, 'REJECT_LOT_001', 'RISK_LIMIT', 'TARGET_VOLUME_BELOW_VOLUME_MIN', 'target_volume', 'Target-risk volume is below volume_min; upward rounding forbidden.'));
      }
    }
    if (scaledCmp(effectiveMaxRisk, fAcct) > 0 && kRisk < 0n) {
      details.push(mkDetail(260, 'REJECT_LOT_001', 'RISK_LIMIT', 'RISK_VOLUME_BELOW_VOLUME_MIN', 'max_volume_risk', 'Risk-constrained volume is below volume_min; upward rounding forbidden.'));
    }
    if (kMargin < 0n) {
      details.push(mkDetail(270, 'REJECT_MARGIN', 'MARGIN_CONSTRAINT', 'MARGIN_INSUFFICIENT', 'max_volume_margin', 'Margin-constrained volume is below volume_min.'));
    }
    if (details.length === 0) {
      let kFinal = kCap;
      if (kRisk < kFinal) kFinal = kRisk;
      if (kMargin < kFinal) kFinal = kMargin;
      if (kTarget < kFinal) kFinal = kTarget;
      candidate = scaledAdd(vmin, scaledMul({ coeff: kFinal, scale: 0 }, step));
    }
  }

  if (details.length > 0) {
    return rejectV2(req, details, authorityTag, policy.policyVersion, policyContentSha256, minorUnits, selectedAudit);
  }
  if (!candidate) throw new InternalRiskInvariantError('INV-FATAL: approved branch left candidate null.');

  const totalRiskExact = scaledAdd(fAcct, scaledMul(candidate, riskPerLotAcct));
  const requiredMarginExact = scaledMul(candidate, mAcct);

  if (scaledCmp(totalRiskExact, effectiveMaxRisk) > 0) {
    throw new InternalRiskInvariantError('INV-FATAL: total_risk_exact > effective_max_risk.');
  }
  if (scaledCmp(requiredMarginExact, fm.amount) > 0) {
    throw new InternalRiskInvariantError('INV-FATAL: required_margin_exact > free_margin_after_buffer.');
  }
  if (scaledCmp(candidate, vmin) < 0 || scaledCmp(candidate, effectiveVolumeCap) > 0) {
    throw new InternalRiskInvariantError('INV-FATAL: candidate outside [volume_min, effective_volume_cap].');
  }
  if (!scaledIsOnVolumeLadder(candidate, vmin, step)) {
    throw new InternalRiskInvariantError('INV-FATAL: candidate off broker volume ladder.');
  }
  if (scaledCmp(scaledSub(totalRiskExact, scaledMul(candidate, riskPerLotAcct)), fAcct) !== 0) {
    throw new InternalRiskInvariantError('INV-FATAL: fixed_order_costs exactly-once check failed.');
  }

  const volScale = Math.max(vmin.scale, step.scale, candidate.scale);
  const prelim: RiskEvaluationResultV2 = {
    approved: true,
    schemaVersion: SCHEMA_VERSION_V2,
    authorityTag,
    policyVersion: policy.policyVersion,
    policyContentSha256,
    evaluationDigestSha256: null,
    profile: req.profile,
    priceBasis: req.priceBasis,
    accountCurrency: acctCcy,
    minorUnits,
    approvedVolume: formatScaledInt(candidate, volScale),
    riskPerLotAccountCcy: formatScaledInt(scaledCeilToScale(riskPerLotAcct, minorUnits), minorUnits),
    fixedOrderCostsAccountCcy: formatScaledInt(scaledCeilToScale(fAcct, minorUnits), minorUnits),
    totalRiskAccountCcy: formatScaledInt(scaledCeilToScale(totalRiskExact, minorUnits), minorUnits),
    exactTotalRiskAccountCcy: formatScaledInt(totalRiskExact),
    requiredMarginAccountCcy: formatScaledInt(scaledCeilToScale(requiredMarginExact, minorUnits), minorUnits),
    targetRiskAccountCcy: formatScaledInt(scaledCeilToScale(targetRisk, minorUnits), minorUnits),
    maxRiskPerTradeAccountCcy: formatScaledInt(scaledCeilToScale(maxRiskPerTrade, minorUnits), minorUnits),
    remainingPortfolioBudgetAccountCcy: formatScaledInt(scaledCeilToScale(remainingPortfolioBudget, minorUnits), minorUnits),
    effectiveMaxRiskAccountCcy: formatScaledInt(scaledCeilToScale(effectiveMaxRisk, minorUnits), minorUnits),
    selectedFxQuotes: Object.freeze(selectedAudit),
    rejectionCode: null,
    primaryCause: null,
    rejectionDetails: Object.freeze([]),
  };
  const digest = computeEvaluationDigestSha256(req, prelim, policyContentSha256);
  return Object.freeze({ ...prelim, evaluationDigestSha256: digest });
}

/** Production mirror entrypoint (NO caller policy override allowed). */
export function evaluateTradeRiskMirrorV2(req: RiskEvaluationRequestV2): RiskEvaluationResultV2 {
  const acquired = PRODUCTION_MIRROR_GUARD.acquireVerifiedSnapshot();
  if (!acquired) {
    return rejectV2(
      req,
      [
        mkDetail(
          10,
          'REJECT_POLICY_INTEGRITY_FAILED',
          'POLICY_CLOCK',
          'POLICY_INTEGRITY_COMPROMISED',
          'policy_integrity',
          'Governance policy mirror is unverified or compromised latch is active.'
        ),
      ],
      'TS_MIRROR_WORKBENCH_ONLY_NEVER_AUTHORIZE'
    );
  }
  return evaluateTradeRiskV2Core(
    req,
    acquired.snapshot,
    acquired.contentSha256,
    'TS_MIRROR_WORKBENCH_ONLY_NEVER_AUTHORIZE'
  );
}

/** Test-only mirror entrypoint; permanently stamped TEST_POLICY_MIRROR_ONLY_NEVER_AUTHORIZE. */
export function evaluateTradeRiskMirrorV2ForTest(
  req: RiskEvaluationRequestV2,
  policy: RiskGovernancePolicyV2
): RiskEvaluationResultV2 {
  const snapshot = cloneAndFreezePolicy(policy);
  const contentSha = computePolicyContentSha256(snapshot);
  return evaluateTradeRiskV2Core(req, snapshot, contentSha, 'TEST_POLICY_MIRROR_ONLY_NEVER_AUTHORIZE');
}
