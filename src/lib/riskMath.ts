/**
 * Exact BigInt-backed Decimal fixed-point risk math mirror (DEMONSTRATION ONLY).
 * Authoritative runtime calculations belong strictly to Python P7 and MQL5 EA Local Guard.
 *
 * Enforces:
 * - Zero IEEE-754 floating-point arithmetic in risk/volume calculations.
 * - Volume ladder originates strictly at volume_min: V = volume_min + n * volume_step.
 * - Volumes ALWAYS round downward (floor); never round upward to meet volume_min.
 * - Costs & risk ALWAYS round upward (ceiling).
 * - Spread counted exactly once (EXECUTABLE_PRICE_BASIS forbids extra spread adjustments).
 */

export type PriceBasis = 'EXECUTABLE_PRICE_BASIS' | 'MID_OR_SIGNAL_PRICE_BASIS';
export type RiskProfileId = 'CAPITAL_PRESERVATION' | 'NORMAL' | 'CONTROLLED_GROWTH';
export type ProfitCalcMode = 'FOREX' | 'CFD' | 'CFD_LEVERAGE' | 'FUTURES' | 'EXCHANGE_STOCKS' | 'UNKNOWN';

export interface ExactDecimal {
  readonly coeff: bigint;
  readonly scale: number; // digits after decimal point (>= 0)
}

const ZERO: ExactDecimal = { coeff: 0n, scale: 0 };

function pow10(exp: number): bigint {
  return 10n ** BigInt(exp);
}

function normalize(d: ExactDecimal): ExactDecimal {
  if (d.coeff === 0n) return ZERO;
  let c = d.coeff;
  let s = d.scale;
  while (s > 0 && c % 10n === 0n) {
    c /= 10n;
    s -= 1;
  }
  return { coeff: c, scale: s };
}

export function parseDecimal(raw: string): ExactDecimal {
  if (typeof raw !== 'string') {
    throw new TypeError(
      `Implicit non-string/binary-float financial input (${typeof raw}) is forbidden; pass a decimal string.`
    );
  }
  const trimmed = raw.trim();
  if (!/^[+-]?\d+(\.\d+)?$/.test(trimmed)) {
    throw new Error(`Invalid decimal string: "${raw}"`);
  }
  const neg = trimmed.startsWith('-');
  const clean = trimmed.replace(/^[+-]/, '');
  const parts = clean.split('.');
  const intPart = parts[0];
  const fracPart = parts[1] ?? '';
  const coeff = BigInt(intPart + fracPart) * (neg ? -1n : 1n);
  return normalize({ coeff, scale: fracPart.length });
}

function align(a: ExactDecimal, b: ExactDecimal): [bigint, bigint, number] {
  const scale = Math.max(a.scale, b.scale);
  return [a.coeff * pow10(scale - a.scale), b.coeff * pow10(scale - b.scale), scale];
}

export function addDec(a: ExactDecimal, b: ExactDecimal): ExactDecimal {
  const [ac, bc, scale] = align(a, b);
  return normalize({ coeff: ac + bc, scale });
}

export function subDec(a: ExactDecimal, b: ExactDecimal): ExactDecimal {
  const [ac, bc, scale] = align(a, b);
  return normalize({ coeff: ac - bc, scale });
}

export function mulDec(a: ExactDecimal, b: ExactDecimal): ExactDecimal {
  return normalize({ coeff: a.coeff * b.coeff, scale: a.scale + b.scale });
}

export function cmpDec(a: ExactDecimal, b: ExactDecimal): -1 | 0 | 1 {
  const [ac, bc] = align(a, b);
  if (ac < bc) return -1;
  if (ac > bc) return 1;
  return 0;
}

export function minDec(...vals: ExactDecimal[]): ExactDecimal {
  return vals.reduce((acc, cur) => (cmpDec(cur, acc) < 0 ? cur : acc));
}

export function maxDec(...vals: ExactDecimal[]): ExactDecimal {
  return vals.reduce((acc, cur) => (cmpDec(cur, acc) > 0 ? cur : acc));
}

/** Exact integer floor(a / b) for a >= 0, b > 0. */
export function floorDivInt(a: ExactDecimal, b: ExactDecimal): bigint {
  if (b.coeff <= 0n) throw new Error('Division by non-positive decimal.');
  if (a.coeff < 0n) throw new Error('floorDivInt requires non-negative dividend.');
  const [ac, bc] = align(a, b);
  return ac / bc;
}

/** Exact ceiling division scaled to `outScale` decimal places for a >= 0, b > 0. */
export function ceilDivScaled(a: ExactDecimal, b: ExactDecimal, outScale: number): ExactDecimal {
  if (b.coeff <= 0n) throw new Error('Division by non-positive decimal.');
  const [ac, bc] = align(a, b);
  const scaledNum = ac * pow10(outScale);
  const q = scaledNum / bc;
  const r = scaledNum % bc;
  const rounded = r > 0n ? q + 1n : q;
  return normalize({ coeff: rounded, scale: outScale });
}

export function ceilToScale(d: ExactDecimal, outScale: number): ExactDecimal {
  if (d.scale <= outScale) {
    return { coeff: d.coeff * pow10(outScale - d.scale), scale: outScale };
  }
  const factor = pow10(d.scale - outScale);
  const q = d.coeff / factor;
  const r = d.coeff % factor;
  const coeff = d.coeff >= 0n && r > 0n ? q + 1n : q;
  return { coeff, scale: outScale };
}

export function formatExact(d: ExactDecimal, minDecimals = 0): string {
  const n = normalize(d);
  const neg = n.coeff < 0n;
  const absStr = (neg ? -n.coeff : n.coeff).toString();
  const scale = Math.max(n.scale, minDecimals);
  if (scale === 0) return `${neg ? '-' : ''}${absStr}`;
  const padded = absStr.padStart(n.scale + 1, '0');
  const intPart = padded.slice(0, padded.length - n.scale);
  const fracPart = padded.slice(padded.length - n.scale).padEnd(scale, '0');
  return `${neg ? '-' : ''}${intPart}.${fracPart}`;
}

export function isOnVolumeLadder(volume: ExactDecimal, volumeMin: ExactDecimal, volumeStep: ExactDecimal): boolean {
  if (cmpDec(volumeStep, ZERO) <= 0 || cmpDec(volumeMin, ZERO) < 0) return false;
  if (cmpDec(volume, volumeMin) < 0) return false;
  const diff = subDec(volume, volumeMin);
  const [dc, sc] = align(diff, volumeStep);
  return dc % sc === 0n;
}

export function floorToVolumeLadder(
  upperBoundRaw: string | ExactDecimal,
  volumeMinRaw: string | ExactDecimal,
  volumeStepRaw: string | ExactDecimal
): { ok: true; volume: ExactDecimal; formatted: string } | { ok: false; code: 'REJECT_LOT_001' | 'REJECT_INVALID_SPEC'; reason: string } {
  const ub = typeof upperBoundRaw === 'string' ? parseDecimal(upperBoundRaw) : upperBoundRaw;
  const vmin = typeof volumeMinRaw === 'string' ? parseDecimal(volumeMinRaw) : volumeMinRaw;
  const step = typeof volumeStepRaw === 'string' ? parseDecimal(volumeStepRaw) : volumeStepRaw;

  if (cmpDec(step, ZERO) <= 0 || cmpDec(vmin, ZERO) < 0) {
    return { ok: false, code: 'REJECT_INVALID_SPEC', reason: 'volume_step must be > 0 and volume_min >= 0.' };
  }
  if (cmpDec(ub, vmin) < 0) {
    return {
      ok: false,
      code: 'REJECT_LOT_001',
      reason: `Upper bound ${formatExact(ub)} < volume_min ${formatExact(vmin)}; upward rounding is forbidden.`,
    };
  }
  const n = floorDivInt(subDec(ub, vmin), step);
  const candidate = addDec(vmin, mulDec({ coeff: n, scale: 0 }, step));
  const displayScale = Math.max(vmin.scale, step.scale);
  return { ok: true, volume: candidate, formatted: formatExact(candidate, displayScale) };
}

export interface MirrorRiskInput {
  profile: RiskProfileId;
  equity: string;
  openPositionRisk: string;
  activeReservedRisk: string;
  freeMarginAfterBuffer: string;
  fixedDemoLot?: string | null;
  priceBasis: PriceBasis;
  profitCalcMode: ProfitCalcMode;
  isSpecFresh: boolean;
  volumeMin: string;
  volumeMax: string;
  volumeStep: string;
  symbolVolumeLimit: string;
  fxRateToAccount: string;
  lossPerLotAtSlQuoteCcy: string;
  entrySpreadAdjPerLot: string;
  exitSpreadAdjPerLot: string;
  commissionEntryPerLot: string;
  commissionExitPerLot: string;
  swapAllowancePerLot: string;
  slippageBufferPerLot: string;
  execUncertaintyBufferPerLot: string;
  fixedOrderCosts: string;
  marginPerLot: string;
  commissionIsKnown?: boolean;
}

export interface MirrorRiskResult {
  approved: boolean;
  rejectionCode: string | null;
  reason: string;
  approvedVolume: string | null;
  totalRiskAccountCcy: string | null;
  riskPerLotAccountCcy: string | null;
  requiredMargin: string | null;
  targetBudget: string | null;
  maxBudget: string | null;
  remainingPortfolioBudget: string | null;
  effectiveMaxRisk: string | null;
}

const PROFILE_PCT: Record<RiskProfileId, { target: string; max: string; cap: string }> = {
  CAPITAL_PRESERVATION: { target: '0.0010', max: '0.0020', cap: '0.0050' },
  NORMAL: { target: '0.0020', max: '0.0035', cap: '0.0100' },
  CONTROLLED_GROWTH: { target: '0.0035', max: '0.0050', cap: '0.0150' },
};

function reject(code: string, reason: string, partial: Partial<MirrorRiskResult> = {}): MirrorRiskResult {
  return {
    approved: false,
    rejectionCode: code,
    reason,
    approvedVolume: null,
    totalRiskAccountCcy: null,
    riskPerLotAccountCcy: null,
    requiredMargin: null,
    targetBudget: null,
    maxBudget: null,
    remainingPortfolioBudget: null,
    effectiveMaxRisk: null,
    ...partial,
  };
}

export function evaluateTradeRiskMirror(input: MirrorRiskInput): MirrorRiskResult {
  if (!input.isSpecFresh) {
    return reject('REJECT_INVALID_BROKER_SPEC', 'Broker specification snapshot is stale.');
  }
  if (input.profitCalcMode === 'UNKNOWN') {
    return reject('REJECT_INVALID_BROKER_SPEC', 'profit_calc_mode is UNKNOWN; fail closed.');
  }

  let equity: ExactDecimal;
  let openRisk: ExactDecimal;
  let reservedRisk: ExactDecimal;
  let freeMargin: ExactDecimal;
  let vmin: ExactDecimal;
  let vmax: ExactDecimal;
  let step: ExactDecimal;
  let symLimit: ExactDecimal;
  let fxRate: ExactDecimal;
  let lossSlQuote: ExactDecimal;
  let entrySpread: ExactDecimal;
  let exitSpread: ExactDecimal;
  let commEntry: ExactDecimal;
  let commExit: ExactDecimal;
  let swapAdj: ExactDecimal;
  let slipAdj: ExactDecimal;
  let execUnc: ExactDecimal;
  let fixedCosts: ExactDecimal;
  let marginPerLot: ExactDecimal;

  try {
    vmin = parseDecimal(input.volumeMin);
    vmax = parseDecimal(input.volumeMax);
    step = parseDecimal(input.volumeStep);
    symLimit = parseDecimal(input.symbolVolumeLimit);
    fxRate = parseDecimal(input.fxRateToAccount);
  } catch (err) {
    return reject('REJECT_INVALID_BROKER_SPEC', err instanceof Error ? err.message : 'Invalid broker spec.');
  }

  if (
    cmpDec(vmin, ZERO) < 0 ||
    cmpDec(vmax, ZERO) <= 0 ||
    cmpDec(vmax, vmin) < 0 ||
    cmpDec(step, ZERO) <= 0 ||
    cmpDec(symLimit, ZERO) <= 0 ||
    cmpDec(fxRate, ZERO) <= 0
  ) {
    return reject('REJECT_INVALID_BROKER_SPEC', 'Invalid broker volume/FX specification.');
  }

  if (input.commissionIsKnown === false) {
    return reject('REJECT_UNKNOWN_COST', 'Broker commission is UNKNOWN; fail closed.');
  }

  try {
    equity = parseDecimal(input.equity);
    openRisk = parseDecimal(input.openPositionRisk);
    reservedRisk = parseDecimal(input.activeReservedRisk);
    freeMargin = parseDecimal(input.freeMarginAfterBuffer);
    lossSlQuote = parseDecimal(input.lossPerLotAtSlQuoteCcy);
    entrySpread = parseDecimal(input.entrySpreadAdjPerLot);
    exitSpread = parseDecimal(input.exitSpreadAdjPerLot);
    commEntry = parseDecimal(input.commissionEntryPerLot);
    commExit = parseDecimal(input.commissionExitPerLot);
    swapAdj = parseDecimal(input.swapAllowancePerLot);
    slipAdj = parseDecimal(input.slippageBufferPerLot);
    execUnc = parseDecimal(input.execUncertaintyBufferPerLot);
    fixedCosts = parseDecimal(input.fixedOrderCosts);
    marginPerLot = parseDecimal(input.marginPerLot);
  } catch (err) {
    return reject('REJECT_INVALID_SPEC', err instanceof Error ? err.message : 'Invalid numeric input.');
  }

  if (cmpDec(equity, ZERO) <= 0 || cmpDec(lossSlQuote, ZERO) <= 0 || cmpDec(marginPerLot, ZERO) <= 0) {
    return reject('REJECT_INVALID_SPEC', 'equity, lossPerLotAtSL, and marginPerLot must be > 0.');
  }
  const nonNegativeFields: [string, ExactDecimal][] = [
    ['openPositionRisk', openRisk],
    ['activeReservedRisk', reservedRisk],
    ['freeMarginAfterBuffer', freeMargin],
    ['entrySpreadAdjPerLot', entrySpread],
    ['exitSpreadAdjPerLot', exitSpread],
    ['commissionEntryPerLot', commEntry],
    ['commissionExitPerLot', commExit],
    ['swapAllowancePerLot', swapAdj],
    ['slippageBufferPerLot', slipAdj],
    ['execUncertaintyBufferPerLot', execUnc],
    ['fixedOrderCosts', fixedCosts],
  ];
  for (const [name, value] of nonNegativeFields) {
    if (cmpDec(value, ZERO) < 0) {
      return reject('REJECT_INVALID_SPEC', `${name}: must be >= 0 (got ${formatExact(value)}).`);
    }
  }
  if (input.priceBasis === 'EXECUTABLE_PRICE_BASIS' && (cmpDec(entrySpread, ZERO) > 0 || cmpDec(exitSpread, ZERO) > 0)) {
    return reject('REJECT_SPREAD_DOUBLE_COUNT', 'EXECUTABLE_PRICE_BASIS already embeds quote spread; adjustments must be 0.');
  }

  const pct = PROFILE_PCT[input.profile];
  const targetBudget = mulDec(equity, parseDecimal(pct.target));
  const maxBudget = mulDec(equity, parseDecimal(pct.max));
  const portfolioCap = mulDec(equity, parseDecimal(pct.cap));
  const remainingBudget = maxDec(ZERO, subDec(portfolioCap, addDec(openRisk, reservedRisk)));
  const effectiveMaxRisk = minDec(maxBudget, remainingBudget);

  const lossSlAcct = ceilToScale(mulDec(lossSlQuote, fxRate), 8);
  const riskPerLot = [lossSlAcct, entrySpread, exitSpread, commEntry, commExit, swapAdj, slipAdj, execUnc].reduce(addDec, ZERO);

  const baseMeta = {
    targetBudget: formatExact(ceilToScale(targetBudget, 2), 2),
    maxBudget: formatExact(ceilToScale(maxBudget, 2), 2),
    remainingPortfolioBudget: formatExact(ceilToScale(remainingBudget, 2), 2),
    effectiveMaxRisk: formatExact(ceilToScale(effectiveMaxRisk, 2), 2),
    riskPerLotAccountCcy: formatExact(ceilToScale(riskPerLot, 2), 2),
  };

  if (cmpDec(effectiveMaxRisk, fixedCosts) <= 0) {
    return reject('REJECT_PORTFOLIO_CAP', 'Remaining risk budget does not cover fixed order costs.', baseMeta);
  }

  // Conservative floor division via 12-decimal precision
  const toUpperVol = (num: ExactDecimal, den: ExactDecimal): ExactDecimal => {
    const [nc, dc] = align(num, den);
    const scale = 12;
    return normalize({ coeff: (nc * pow10(scale)) / dc, scale });
  };

  const maxVolRisk = toUpperVol(subDec(effectiveMaxRisk, fixedCosts), riskPerLot);
  const maxVolMargin = toUpperVol(freeMargin, marginPerLot);
  const brokerCap = minDec(vmax, symLimit);
  const upperBound = minDec(brokerCap, maxVolRisk, maxVolMargin);

  let candidate: ExactDecimal;
  let volumeDisplayScale = Math.max(vmin.scale, step.scale);

  if (input.profile === 'NORMAL') {
    if (!input.fixedDemoLot || !input.fixedDemoLot.trim()) {
      return reject('REJECT_FIXED_LOT_REQUIRED', 'NORMAL mode requires explicit fixed_demo_lot per Symbol+Strategy+Timeframe.', baseMeta);
    }
    try {
      candidate = parseDecimal(input.fixedDemoLot);
    } catch {
      return reject('REJECT_INVALID_SPEC', 'Invalid fixed_demo_lot value.', baseMeta);
    }
    if (!isOnVolumeLadder(candidate, vmin, step) || cmpDec(candidate, brokerCap) > 0) {
      return reject('REJECT_FIXED_LOT_OFF_LADDER', `fixed_demo_lot ${formatExact(candidate)} is off broker ladder.`, baseMeta);
    }
    const totalRisk = addDec(fixedCosts, mulDec(candidate, riskPerLot));
    const reqMargin = mulDec(candidate, marginPerLot);
    if (cmpDec(totalRisk, effectiveMaxRisk) > 0) {
      return reject('REJECT_FIXED_LOT_OVER_BUDGET', `fixed_demo_lot risk $${formatExact(ceilToScale(totalRisk, 2), 2)} exceeds effective max $${formatExact(ceilToScale(effectiveMaxRisk, 2), 2)}.`, baseMeta);
    }
    if (cmpDec(reqMargin, freeMargin) > 0) {
      return reject('REJECT_MARGIN', `Required margin exceeds free margin after buffer.`, baseMeta);
    }
    volumeDisplayScale = Math.max(volumeDisplayScale, candidate.scale);
  } else if (cmpDec(upperBound, vmin) < 0) {
    const code = cmpDec(maxVolMargin, vmin) < 0 && cmpDec(maxVolRisk, vmin) >= 0 ? 'REJECT_MARGIN' : 'REJECT_LOT_001';
    return reject(code, `Max allowed volume ${formatExact(upperBound)} is below volume_min ${formatExact(vmin)}; upward rounding forbidden.`, baseMeta);
  } else if (input.profile === 'CAPITAL_PRESERVATION') {
    candidate = vmin;
  } else {
    if (cmpDec(targetBudget, fixedCosts) <= 0) {
      return reject('REJECT_LOT_001', 'Target risk budget does not cover fixed order costs.', baseMeta);
    }
    const targetBound = minDec(upperBound, toUpperVol(subDec(targetBudget, fixedCosts), riskPerLot));
    const floored = floorToVolumeLadder(targetBound, vmin, step);
    if (!floored.ok) {
      return reject(floored.code, floored.reason, baseMeta);
    }
    candidate = floored.volume;
  }

  const totalRisk = addDec(fixedCosts, mulDec(candidate, riskPerLot));
  const reqMargin = mulDec(candidate, marginPerLot);

  return {
    approved: true,
    rejectionCode: null,
    reason: 'Candidate volume satisfies exact ladder, margin, zero-double-count, and risk caps (mirror simulation only).',
    approvedVolume: formatExact(candidate, volumeDisplayScale),
    totalRiskAccountCcy: formatExact(ceilToScale(totalRisk, 2), 2),
    requiredMargin: formatExact(ceilToScale(reqMargin, 2), 2),
    ...baseMeta,
  };
}
