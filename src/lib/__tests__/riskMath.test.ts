import { describe, expect, it } from 'vitest';
import fixture from '../../../contracts/fixtures/risk_calculation_vectors.json';
import {
  evaluateTradeRiskMirror,
  floorToVolumeLadder,
  parseDecimal,
  type MirrorRiskInput,
  type PriceBasis,
  type ProfitCalcMode,
  type RiskProfileId,
} from '../riskMath';

const FIELD_MAP: Record<string, keyof MirrorRiskInput> = {
  equity: 'equity',
  open_position_risk: 'openPositionRisk',
  active_reserved_risk: 'activeReservedRisk',
  free_margin_after_buffer: 'freeMarginAfterBuffer',
  volume_min: 'volumeMin',
  volume_max: 'volumeMax',
  loss_per_lot_at_sl_quote_ccy: 'lossPerLotAtSlQuoteCcy',
  entry_spread_adj_per_lot: 'entrySpreadAdjPerLot',
  exit_spread_adj_per_lot: 'exitSpreadAdjPerLot',
  commission_entry_per_lot: 'commissionEntryPerLot',
  commission_exit_per_lot: 'commissionExitPerLot',
  swap_allowance_per_lot: 'swapAllowancePerLot',
  slippage_buffer_per_lot: 'slippageBufferPerLot',
  exec_uncertainty_buffer_per_lot: 'execUncertaintyBufferPerLot',
  fixed_order_costs: 'fixedOrderCosts',
  margin_per_lot: 'marginPerLot',
  commission_is_known: 'commissionIsKnown',
};

const BASE_INPUT: MirrorRiskInput = {
  profile: 'NORMAL',
  equity: '2000.00',
  openPositionRisk: '0',
  activeReservedRisk: '0',
  freeMarginAfterBuffer: '1800.00',
  fixedDemoLot: '0.01',
  priceBasis: 'EXECUTABLE_PRICE_BASIS',
  profitCalcMode: 'FOREX',
  isSpecFresh: true,
  volumeMin: '0.01',
  volumeMax: '10.00',
  volumeStep: '0.01',
  symbolVolumeLimit: '5.00',
  fxRateToAccount: '1.00',
  lossPerLotAtSlQuoteCcy: '200.00',
  entrySpreadAdjPerLot: '0.00',
  exitSpreadAdjPerLot: '0.00',
  commissionEntryPerLot: '3.50',
  commissionExitPerLot: '3.50',
  swapAllowancePerLot: '0.00',
  slippageBufferPerLot: '5.00',
  execUncertaintyBufferPerLot: '2.00',
  fixedOrderCosts: '0.50',
  marginPerLot: '1000.00',
  commissionIsKnown: true,
};

describe('Exact Decimal Volume Ladder (TST-VOL-01..05)', () => {
  for (const vec of fixture.ladder_vectors) {
    it(`${vec.id}: ${vec.description}`, () => {
      const res = floorToVolumeLadder(vec.upper_bound, vec.volume_min, vec.volume_step);
      if (vec.expected_error) {
        expect(res.ok).toBe(false);
        if (!res.ok) expect(res.code).toBe(vec.expected_error);
      } else {
        expect(res.ok).toBe(true);
        if (res.ok) expect(res.formatted).toBe(vec.expected_volume);
      }
    });
  }
});

describe('Cross-Language Shared Risk Vectors (VEC-01..04)', () => {
  for (const vec of fixture.risk_vectors) {
    it(`${vec.id}: ${vec.description}`, () => {
      const res = evaluateTradeRiskMirror({
        profile: vec.profile as RiskProfileId,
        equity: vec.equity,
        openPositionRisk: vec.open_position_risk,
        activeReservedRisk: vec.active_reserved_risk,
        freeMarginAfterBuffer: vec.free_margin_after_buffer,
        fixedDemoLot: vec.fixed_demo_lot,
        priceBasis: vec.price_basis as PriceBasis,
        profitCalcMode: vec.broker_spec.profit_calc_mode as ProfitCalcMode,
        isSpecFresh: vec.broker_spec.is_fresh,
        volumeMin: vec.broker_spec.volume_min,
        volumeMax: vec.broker_spec.volume_max,
        volumeStep: vec.broker_spec.volume_step,
        symbolVolumeLimit: vec.broker_spec.symbol_volume_limit,
        fxRateToAccount: vec.broker_spec.fx_rate_to_account,
        lossPerLotAtSlQuoteCcy: vec.costs.loss_per_lot_at_sl_quote_ccy,
        entrySpreadAdjPerLot: vec.costs.entry_spread_adj_per_lot,
        exitSpreadAdjPerLot: vec.costs.exit_spread_adj_per_lot,
        commissionEntryPerLot: vec.costs.commission_entry_per_lot,
        commissionExitPerLot: vec.costs.commission_exit_per_lot,
        swapAllowancePerLot: vec.costs.swap_allowance_per_lot,
        slippageBufferPerLot: vec.costs.slippage_buffer_per_lot,
        execUncertaintyBufferPerLot: vec.costs.exec_uncertainty_buffer_per_lot,
        fixedOrderCosts: vec.costs.fixed_order_costs,
        marginPerLot: vec.costs.margin_per_lot,
      });

      expect(res.approved).toBe(vec.expected_approved);
      if (vec.expected_approved) {
        expect(res.approvedVolume).toBe(vec.expected_volume);
        expect(res.totalRiskAccountCcy).toBe(vec.expected_total_risk);
      } else {
        expect(res.rejectionCode).toBe(vec.expected_error);
      }
    });
  }
});

describe('Cross-Language Shared Validation Vectors (VAL-01..18)', () => {
  for (const vec of fixture.validation_vectors) {
    it(`${vec.id}: ${vec.field}=${String(vec.value)} -> ${vec.expected_error}`, () => {
      const key = FIELD_MAP[vec.field];
      expect(key).toBeDefined();
      const input: MirrorRiskInput = {
        ...BASE_INPUT,
        [key]: vec.value,
      };
      const res = evaluateTradeRiskMirror(input);
      expect(res.approved).toBe(false);
      expect(res.rejectionCode).toBe(vec.expected_error);
    });
  }
});

describe('Fail-Closed Guards (Float, Spread Double-Count, Unknown Broker Spec)', () => {
  it('rejects implicit binary float at runtime', () => {
    expect(() => parseDecimal(0.1 as unknown as string)).toThrow(TypeError);
    const res = evaluateTradeRiskMirror({
      ...BASE_INPUT,
      equity: 2000 as unknown as string,
    });
    expect(res.approved).toBe(false);
    expect(res.rejectionCode).toBe('REJECT_INVALID_SPEC');
  });

  it('TST-VOL-10 rejects spread adjustment on EXECUTABLE_PRICE_BASIS', () => {
    const res = evaluateTradeRiskMirror({ ...BASE_INPUT, entrySpreadAdjPerLot: '4.00' });
    expect(res.approved).toBe(false);
    expect(res.rejectionCode).toBe('REJECT_SPREAD_DOUBLE_COUNT');
  });

  it('TST-VOL-11 rejects UNKNOWN profit_calc_mode and stale broker spec', () => {
    expect(evaluateTradeRiskMirror({ ...BASE_INPUT, profitCalcMode: 'UNKNOWN' }).rejectionCode).toBe(
      'REJECT_INVALID_BROKER_SPEC'
    );
    expect(evaluateTradeRiskMirror({ ...BASE_INPUT, isSpecFresh: false }).rejectionCode).toBe(
      'REJECT_INVALID_BROKER_SPEC'
    );
  });
});
