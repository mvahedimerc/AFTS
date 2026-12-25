import { describe, expect, it } from 'vitest';
import fixtureV2 from '../../../contracts/fixtures/risk_calculation_vectors_v2.json';
import {
  ISO4217_ACTIVE_FIAT_CODES,
  ISO4217_ACTIVE_FUND_CODES,
  ISO4217_ARTIFACT_SHA256,
  ISO4217_NON_CURRENCY_SENTINELS,
  ISO4217_PRECIOUS_METAL_UNITS,
  ISO4217_SUPRANATIONAL_AND_BOND_UNITS,
  ISO4217_TOTAL_UNIQUE_CODES,
} from '../_iso4217Generated';
import {
  PolicyGuardMirror,
  RISK_REJECTION_CODES_V2,
  SCHEMA_VERSION_V2,
  computePolicyContentSha256,
  convertCurrencyCeiling,
  createMoney,
  deepFreeze,
  evaluateTradeRiskMirrorV2,
  evaluateTradeRiskMirrorV2ForTest,
  exactFloorLadderSteps,
  formatScaledInt,
  isValidMoney,
  parseScaledInt,
  parseStrictUtcTimestamp,
  sha256HexSync,
  validateCurrencyClassification,
  type RiskEvaluationRequestV2,
  type RiskGovernancePolicyV2,
} from '../riskMathV2';

const EVAL_NOW = '2026-12-24T12:00:00Z';
const FRESH_TS = '2026-12-24T11:59:50Z';

function buildTestPolicy(
  overrides: Partial<RiskGovernancePolicyV2> = {}
): RiskGovernancePolicyV2 {
  const base: RiskGovernancePolicyV2 = {
    schemaVersion: SCHEMA_VERSION_V2,
    policyVersion: 'test-policy-v2.0.0',
    policySha256: '0'.repeat(64),
    supportedMonetaryCurrencies: ['USD', 'EUR', 'GBP', 'JPY', 'CHF', 'AUD', 'NZD', 'CAD'],
    currencyExtensions: [],
    symbolMappings: [
      {
        brokerId: 'demo-broker',
        mappingRef: 'map-gbpusd',
        brokerSymbol: 'GBPUSD',
        baseCurrency: 'GBP',
        counterCurrency: 'USD',
        authorizedQuoteSources: ['MT5_TERMINAL_TICK', 'BROKER_FIX_FEED'],
      },
    ],
    authorizedFxQuoteSources: ['MT5_TERMINAL_TICK', 'BROKER_FIX_FEED'],
    fxSourcePriority: ['MT5_TERMINAL_TICK', 'BROKER_FIX_FEED'],
    authorizedZeroSpreadSources: ['MT5_TICK_SNAPSHOT'],
    supportedMarginModes: ['FOREX', 'CFD', 'CFD_LEVERAGE'],
    parityCurrencyPairs: [],
    maxBrokerSpecAgeSeconds: 300,
    maxFxQuoteAgeSeconds: 60,
    maxSpreadAgeSeconds: 60,
    maxCostAgeSeconds: 3600,
    maxClockDriftSeconds: 5,
    minExecUncertaintySamples: 30,
    maxApprovedDemoLot: '1.00',
    profileLimits: {
      CAPITAL_PRESERVATION: {
        targetRiskPct: '0.0010',
        maxRiskPct: '0.0020',
        openPortfolioCapPct: '0.0050',
        ddWarnPct: '0.020',
        ddReducePct: '0.030',
        ddFreezePct: '0.040',
        ddHardStopPct: '0.050',
      },
      NORMAL: {
        targetRiskPct: '0.0020',
        maxRiskPct: '0.0035',
        openPortfolioCapPct: '0.0100',
        ddWarnPct: '0.030',
        ddReducePct: '0.045',
        ddFreezePct: '0.060',
        ddHardStopPct: '0.070',
      },
      CONTROLLED_GROWTH: {
        targetRiskPct: '0.0035',
        maxRiskPct: '0.0050',
        openPortfolioCapPct: '0.0150',
        ddWarnPct: '0.040',
        ddReducePct: '0.060',
        ddFreezePct: '0.080',
        ddHardStopPct: '0.100',
      },
    },
    ...overrides,
  };
  return deepFreeze({ ...base, policySha256: computePolicyContentSha256(base) });
}

function buildEurGbpReq(): RiskEvaluationRequestV2 {
  return {
    schemaVersion: SCHEMA_VERSION_V2,
    evalNowUtc: EVAL_NOW,
    profile: 'CONTROLLED_GROWTH',
    equity: createMoney('2000.00', 'USD'),
    openPositionRisk: createMoney('0.00', 'USD'),
    activeReservedRisk: createMoney('0.00', 'USD'),
    freeMarginAfterBuffer: createMoney('1800.00', 'USD'),
    priceBasis: 'MID_OR_SIGNAL_PRICE_BASIS',
    brokerSpec: {
      brokerId: 'demo-broker',
      symbol: 'EURGBP',
      baseAsset: 'EUR',
      quoteCurrency: 'GBP',
      accountCurrency: 'USD',
      profitCurrency: 'GBP',
      marginCurrency: 'USD',
      volumeMin: '0.01',
      volumeMax: '10.00',
      volumeStep: '0.01',
      symbolVolumeLimit: '5.00',
      contractSize: '100000',
      tickSize: '0.00001',
      tickValue: '1.00',
      profitCalcMode: 'FOREX',
      marginCalcMode: 'FOREX',
      stopsLevel: '10',
      capturedAtUtc: FRESH_TS,
      specVersion: 'spec-v2.0',
    },
    costs: {
      lossPerLotAtSl: createMoney('100.00', 'GBP'),
      lossSource: 'TICK_VALUE_FORMULA',
      entrySpreadAdjPerLot: createMoney('6.00', 'USD'),
      entrySpreadProvenance: {
        source: 'BROKER_QUOTE_SNAPSHOT',
        sourceRef: 'spr-in',
        brokerId: 'demo-broker',
        symbol: 'EURGBP',
        capturedAtUtc: FRESH_TS,
      },
      exitSpreadAdjPerLot: createMoney('6.00', 'USD'),
      exitSpreadProvenance: {
        source: 'BROKER_QUOTE_SNAPSHOT',
        sourceRef: 'spr-out',
        brokerId: 'demo-broker',
        symbol: 'EURGBP',
        capturedAtUtc: FRESH_TS,
      },
      commissionScheduleMode: 'PER_LOT_ONLY',
      commissionEntryPerLot: createMoney('3.00', 'USD'),
      commissionEntryProvenance: {
        source: 'BROKER_FEE_SCHEDULE',
        sourceRef: 'fee-in-1',
        brokerId: 'demo-broker',
        symbol: 'EURGBP',
        capturedAtUtc: FRESH_TS,
      },
      commissionExitPerLot: createMoney('3.00', 'USD'),
      commissionExitProvenance: {
        source: 'BROKER_FEE_SCHEDULE',
        sourceRef: 'fee-out-1',
        brokerId: 'demo-broker',
        symbol: 'EURGBP',
        capturedAtUtc: FRESH_TS,
      },
      swapAllowancePerLot: createMoney('0.00', 'USD'),
      swapProvenance: {
        source: 'BROKER_SWAP_TABLE',
        sourceRef: 'swap-1',
        brokerId: 'demo-broker',
        symbol: 'EURGBP',
        capturedAtUtc: FRESH_TS,
      },
      slippageBufferPerLot: createMoney('5.00', 'USD'),
      slippageProvenance: {
        source: 'ENGINEERING DEFAULT',
        sourceRef: 'slip-def',
        sampleCount: 0,
        capturedAtUtc: FRESH_TS,
      },
      execUncertaintyBufferPerLot: createMoney('2.00', 'USD'),
      execUncertaintyProvenance: {
        source: 'GOVERNED_POLICY_DEFAULT',
        sourceRef: 'exec-unc-def',
        policyVersion: 'test-policy-v2.0.0',
        capturedAtUtc: FRESH_TS,
      },
      fixedOrderCostItems: [
        {
          itemId: 'fx-0',
          category: 'TICKET_FLAT_BROKER_FEE',
          amount: createMoney('2.00', 'USD'),
          source: 'BROKER_FEE_SCHEDULE',
          sourceRef: 'flat-1',
          brokerId: 'demo-broker',
          symbol: 'EURGBP',
          capturedAtUtc: FRESH_TS,
        },
      ],
      marginPerLot: createMoney('1200.00', 'USD'),
      marginSource: 'ENGINEERING_FIXTURE',
    },
    fxQuotes: [
      {
        quoteId: 'fx-gbpusd-1',
        brokerId: 'demo-broker',
        brokerSymbol: 'GBPUSD',
        baseCurrency: 'GBP',
        counterCurrency: 'USD',
        mappingRef: 'map-gbpusd',
        orientation: 'DIRECT',
        bid: '1.2690',
        ask: '1.2700',
        source: 'MT5_TERMINAL_TICK',
        capturedAtUtc: FRESH_TS,
      },
    ],
  };
}

describe('Schema v2.0.0 ISO-4217 & Exact 43-Code Parity', () => {
  it('matches pinned SIX XML artifact metadata and 178 unique codes', () => {
    expect(ISO4217_ARTIFACT_SHA256).toBe(fixtureV2.iso4217_artifact.sha256);
    expect(ISO4217_TOTAL_UNIQUE_CODES).toBe(178);
    const all = new Set([
      ...ISO4217_ACTIVE_FIAT_CODES,
      ...ISO4217_ACTIVE_FUND_CODES,
      ...ISO4217_SUPRANATIONAL_AND_BOND_UNITS,
      ...ISO4217_PRECIOUS_METAL_UNITS,
      ...ISO4217_NON_CURRENCY_SENTINELS,
    ]);
    expect(all.size).toBe(178);
    expect(all.has('CNH')).toBe(false);
  });

  it('matches exact 43 official rejection codes (36 REJECT_* + 7 ERR_*)', () => {
    expect(RISK_REJECTION_CODES_V2.length).toBe(43);
    expect([...RISK_REJECTION_CODES_V2]).toEqual(fixtureV2.official_rejection_codes_43);
  });

  for (const vec of fixtureV2.currency_vectors) {
    it(`${vec.id}: currency classification for ${vec.currency}`, () => {
      const supported = new Set(vec.supported);
      if (vec.expected_error) {
        expect(() => validateCurrencyClassification(vec.currency, supported, 'ccy')).toThrow();
      } else {
        expect(validateCurrencyClassification(vec.currency, supported, 'ccy')).toBe(vec.expected);
      }
    });
  }
});

describe('Schema v2.0.0 Exact FX-ADV-01..20 & PARITY-36DIG', () => {
  for (const vec of fixtureV2.fx_adversarial_vectors) {
    it(`${vec.id}: ${vec.orientation} ${vec.amount} @ ${vec.rate} -> ${vec.expected}`, () => {
      const res = convertCurrencyCeiling(
        vec.amount,
        vec.rate,
        vec.orientation as 'DIRECT' | 'INVERSE'
      );
      expect(formatScaledInt(res, 8)).toBe(vec.expected);
    });
  }

  for (const vec of fixtureV2.exact_ladder_vectors) {
    it(`${vec.id}: exact floor ladder steps -> ${vec.expected_steps}`, () => {
      const steps = exactFloorLadderSteps(
        parseScaledInt(vec.numerator),
        parseScaledInt(vec.denominator),
        parseScaledInt(vec.volume_min),
        parseScaledInt(vec.volume_step)
      );
      expect(steps.toString()).toBe(vec.expected_steps);
    });
  }
});

describe('Schema v2.0.0 Strict UTC, MoneyV2 Brand & SHA-256', () => {
  for (const vec of fixtureV2.utc_wire_vectors) {
    it(`${vec.id}: UTC wire "${vec.value}" valid=${vec.valid}`, () => {
      if (vec.valid) {
        expect(parseStrictUtcTimestamp(vec.value, 'ts').canonical).toBe(vec.canonical);
      } else {
        expect(() => parseStrictUtcTimestamp(vec.value, 'ts')).toThrow();
      }
    });
  }

  it('rejects forged plain objects pretending to be MoneyV2', () => {
    const valid = createMoney('100.00', 'usd');
    expect(isValidMoney(valid)).toBe(true);
    expect(valid.currency).toBe('USD');
    expect(isValidMoney({ amount: '100.00', currency: 'USD' })).toBe(false);
    expect(() => createMoney(100, 'USD')).toThrow();
    expect(() => createMoney('1e2', 'USD')).toThrow();
    expect(() => createMoney(' 1.00', 'USD')).toThrow();
  });

  it('computes exact FIPS 180-4 SHA-256 synchronously', () => {
    expect(sha256HexSync('')).toBe('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
    expect(sha256HexSync('abc')).toBe('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  });
});

describe('Schema v2.0.0 End-to-End Parity & PolicyGuard Latch', () => {
  it('matches Python VEC-03 EURGBP DIRECT conversion & digest binding', () => {
    const policy = buildTestPolicy();
    const res = evaluateTradeRiskMirrorV2ForTest(buildEurGbpReq(), policy);
    expect(res.approved).toBe(true);
    expect(res.authorityTag).toBe('TEST_POLICY_MIRROR_ONLY_NEVER_AUTHORIZE');
    expect(res.approvedVolume).toBe('0.03');
    expect(res.totalRiskAccountCcy).toBe('6.56');
    expect(res.selectedFxQuotes[0].selectedSide).toBe('ASK');
    expect(res.evaluationDigestSha256).toMatch(/^[0-9a-f]{64}$/);
  });

  it('production mirror fails closed when uninitialized', () => {
    const res = evaluateTradeRiskMirrorV2(buildEurGbpReq());
    expect(res.approved).toBe(false);
    expect(res.rejectionCode).toBe('REJECT_POLICY_INTEGRITY_FAILED');
    expect(res.authorityTag).toBe('TS_MIRROR_WORKBENCH_ONLY_NEVER_AUTHORIZE');
  });

  it('PolicyGuardMirror enforces absorbing 3-state latch', () => {
    const policy = buildTestPolicy();
    const guard = new PolicyGuardMirror();
    expect(guard.getState()).toBe('UNINITIALIZED');
    expect(() =>
      guard.initialize(policy, {
        expectedVersion: policy.policyVersion,
        expectedSha256: '0'.repeat(64),
        sourceTag: 'BAD',
      })
    ).toThrow();
    expect(guard.getState()).toBe('COMPROMISED');
    expect(guard.acquireVerifiedSnapshot()).toBeNull();
  });

  it('AUD-02: evaluation digest changes when equity, openRisk, reservedRisk, costs, provenance, or brokerSpec change', () => {
    const policy = buildTestPolicy();
    const baseReq = buildEurGbpReq();
    const baseRes = evaluateTradeRiskMirrorV2ForTest(baseReq, policy);
    expect(baseRes.approved).toBe(true);
    const baseDigest = baseRes.evaluationDigestSha256;

    const eqChanged = evaluateTradeRiskMirrorV2ForTest(
      { ...baseReq, equity: createMoney('2500.00', 'USD') },
      policy
    );
    expect(eqChanged.evaluationDigestSha256).not.toBe(baseDigest);

    const openChanged = evaluateTradeRiskMirrorV2ForTest(
      { ...baseReq, openPositionRisk: createMoney('0.10', 'USD') },
      policy
    );
    expect(openChanged.evaluationDigestSha256).not.toBe(baseDigest);

    const resChanged = evaluateTradeRiskMirrorV2ForTest(
      { ...baseReq, activeReservedRisk: createMoney('0.10', 'USD') },
      policy
    );
    expect(resChanged.evaluationDigestSha256).not.toBe(baseDigest);

    const provChanged = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        costs: {
          ...baseReq.costs,
          commissionEntryProvenance: {
            ...baseReq.costs.commissionEntryProvenance,
            sourceRef: 'fee-in-tampered',
          },
        },
      },
      policy
    );
    expect(provChanged.evaluationDigestSha256).not.toBe(baseDigest);

    const specChanged = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        brokerSpec: {
          ...baseReq.brokerSpec,
          volumeMax: '12.00',
        },
      },
      policy
    );
    expect(specChanged.evaluationDigestSha256).not.toBe(baseDigest);
  });

  it('AUD-04: rejects mismatched brokerId/symbol and blank provenance sourceRef/policyVersion', () => {
    const policy = buildTestPolicy();
    const baseReq = buildEurGbpReq();

    const badBroker = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        costs: {
          ...baseReq.costs,
          commissionEntryProvenance: {
            ...baseReq.costs.commissionEntryProvenance,
            brokerId: 'other-broker',
          },
        },
      },
      policy
    );
    expect(badBroker.approved).toBe(false);
    expect(badBroker.rejectionCode).toBe('REJECT_INVALID_BROKER_SPEC');
    expect(badBroker.rejectionDetails[0].priorityRank).toBe(60);

    const badSymbol = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        costs: {
          ...baseReq.costs,
          swapProvenance: {
            ...baseReq.costs.swapProvenance,
            symbol: 'EURUSD',
          },
        },
      },
      policy
    );
    expect(badSymbol.approved).toBe(false);
    expect(badSymbol.rejectionCode).toBe('REJECT_INVALID_BROKER_SPEC');

    const blankRef = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        costs: {
          ...baseReq.costs,
          fixedOrderCostItems: [
            {
              ...baseReq.costs.fixedOrderCostItems[0],
              sourceRef: '   ',
            },
          ],
        },
      },
      policy
    );
    expect(blankRef.approved).toBe(false);
    expect(blankRef.rejectionCode).toBe('REJECT_UNKNOWN_COST');
    expect(blankRef.rejectionDetails[0].priorityRank).toBe(151);

    const blankPolicyVer = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        costs: {
          ...baseReq.costs,
          execUncertaintyProvenance: {
            ...baseReq.costs.execUncertaintyProvenance,
            policyVersion: '',
          },
        },
      },
      policy
    );
    expect(blankPolicyVer.approved).toBe(false);
    expect(blankPolicyVer.rejectionCode).toBe('REJECT_UNKNOWN_COST');
    expect(blankPolicyVer.rejectionDetails[0].priorityRank).toBe(151);
  });

  it('AUD-06: enforces maxApprovedDemoLot consistently across all three profiles', () => {
    const cappedPolicy = buildTestPolicy({ maxApprovedDemoLot: '0.05' });
    const baseReq = buildEurGbpReq();

    const cgRes = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        profile: 'CONTROLLED_GROWTH',
        equity: createMoney('10000.00', 'USD'),
        freeMarginAfterBuffer: createMoney('9000.00', 'USD'),
      },
      cappedPolicy
    );
    expect(cgRes.approved).toBe(true);
    expect(cgRes.approvedVolume).toBe('0.05');

    const cpRej = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        profile: 'CAPITAL_PRESERVATION',
        equity: createMoney('50000.00', 'USD'),
        freeMarginAfterBuffer: createMoney('45000.00', 'USD'),
        brokerSpec: {
          ...baseReq.brokerSpec,
          volumeMin: '0.10',
        },
      },
      cappedPolicy
    );
    expect(cpRej.approved).toBe(false);
    expect(cpRej.rejectionCode).toBe('REJECT_LOT_001');
    expect(cpRej.rejectionDetails[0].fieldName).toBe('max_approved_demo_lot');

    const cpOk = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        profile: 'CAPITAL_PRESERVATION',
        equity: createMoney('50000.00', 'USD'),
        freeMarginAfterBuffer: createMoney('45000.00', 'USD'),
      },
      cappedPolicy
    );
    expect(cpOk.approved).toBe(true);
    expect(cpOk.approvedVolume).toBe('0.01');

    const normRej = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        profile: 'NORMAL',
        fixedDemoLot: '0.06',
        equity: createMoney('50000.00', 'USD'),
        freeMarginAfterBuffer: createMoney('45000.00', 'USD'),
      },
      cappedPolicy
    );
    expect(normRej.approved).toBe(false);
    expect(normRej.rejectionCode).toBe('REJECT_FIXED_LOT_ABOVE_LIMIT');
  });

  it('B2.0 parity: trailing-zero FX quotes produce AMBIGUOUS/DUPLICATE (matching Python Decimal)', () => {
    const policy = buildTestPolicy();
    const baseReq = buildEurGbpReq();
    const q1 = baseReq.fxQuotes[0];

    const tiedRes = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        fxQuotes: [
          q1,
          { ...q1, quoteId: 'fx-gbpusd-2', bid: '1.269', ask: '1.27', capturedAtUtc: '2026-12-24T11:59:50Z' },
        ],
      },
      policy
    );
    expect(tiedRes.approved).toBe(false);
    expect(tiedRes.rejectionCode).toBe('REJECT_AMBIGUOUS_FX_QUOTE');

    const dupRes = evaluateTradeRiskMirrorV2ForTest(
      {
        ...baseReq,
        fxQuotes: [
          q1,
          { ...q1, bid: '+01.269', ask: '001.27000', capturedAtUtc: '2026-12-24T11:59:50.000000Z' },
        ],
      },
      policy
    );
    expect(dupRes.approved).toBe(false);
    expect(dupRes.rejectionCode).toBe('REJECT_DUPLICATE_FX_QUOTE');
  });

  it('B2.0 parity: FX digest canonicalizes leading +/zeros and rejects scientific notation', () => {
    const policy = buildTestPolicy();
    const baseReq = buildEurGbpReq();
    const baseRes = evaluateTradeRiskMirrorV2ForTest(baseReq, policy);
    expect(baseRes.approved).toBe(true);

    const q = baseReq.fxQuotes[0];
    const normReq: RiskEvaluationRequestV2 = {
      ...baseReq,
      fxQuotes: [{ ...q, bid: '+001.2690', ask: '01.2700' }],
    };
    const normRes = evaluateTradeRiskMirrorV2ForTest(normReq, policy);
    expect(normRes.approved).toBe(true);
    expect(normRes.evaluationDigestSha256).toBe(baseRes.evaluationDigestSha256);

    const sciReq: RiskEvaluationRequestV2 = {
      ...baseReq,
      fxQuotes: [{ ...q, ask: '1.27e0' }],
    };
    expect(() =>
      evaluateTradeRiskMirrorV2ForTest(sciReq, policy)
    ).not.toThrow();
    const sciEval = evaluateTradeRiskMirrorV2ForTest(sciReq, policy);
    expect(sciEval.approved).toBe(false);
    expect(sciEval.rejectionCode).toBe('REJECT_INVALID_FX_QUOTE');
  });
});
