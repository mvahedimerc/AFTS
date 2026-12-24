import React, { useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import { MARGIN_THRESHOLDS, OPERATIONAL_TARGETS, RISK_PROFILES, type RiskProfile } from '../data/aftsSpec';
import {
  evaluateTradeRiskMirror,
  type PriceBasis,
  type ProfitCalcMode,
  type RiskProfileId,
} from '../lib/riskMath';

const PROFILE_MAP: Record<RiskProfile['id'], RiskProfileId> = {
  capital_preservation: 'CAPITAL_PRESERVATION',
  normal: 'NORMAL',
  controlled_growth: 'CONTROLLED_GROWTH',
};

export const RiskCalculator: React.FC = () => {
  const [profileId, setProfileId] = useState<RiskProfile['id']>('normal');
  const [equity, setEquity] = useState<string>('2000.00');
  const [openRiskUsd, setOpenRiskUsd] = useState<string>('0.00');
  const [reservedRiskUsd, setReservedRiskUsd] = useState<string>('0.00');
  const [freeMarginAfterBuffer, setFreeMarginAfterBuffer] = useState<string>('1800.00');

  // Hypothetical sandbox inputs (NOT live broker specs from MT5/P1.5)
  const [priceBasis, setPriceBasis] = useState<PriceBasis>('EXECUTABLE_PRICE_BASIS');
  const [profitCalcMode, setProfitCalcMode] = useState<ProfitCalcMode>('FOREX');
  const [fixedDemoLot, setFixedDemoLot] = useState<string>('0.01');
  const [volumeMin, setVolumeMin] = useState<string>('0.01');
  const [volumeMax, setVolumeMax] = useState<string>('10.00');
  const [volumeStep, setVolumeStep] = useState<string>('0.01');
  const [symbolVolumeLimit, setSymbolVolumeLimit] = useState<string>('5.00');
  const [fxRateToAccount, setFxRateToAccount] = useState<string>('1.00');
  const [lossPerUnitAtSl, setLossPerUnitAtSl] = useState<string>('250.00');
  const [entrySpreadAdj, setEntrySpreadAdj] = useState<string>('0.00');
  const [exitSpreadAdj, setExitSpreadAdj] = useState<string>('0.00');
  const [commissionEntry, setCommissionEntry] = useState<string>('3.50');
  const [commissionExit, setCommissionExit] = useState<string>('3.50');
  const [swapAllowance, setSwapAllowance] = useState<string>('0.00');
  const [slippageBuffer, setSlippageBuffer] = useState<string>('5.00');
  const [execUncertainty, setExecUncertainty] = useState<string>('4.00');
  const [fixedOrderCosts, setFixedOrderCosts] = useState<string>('0.50');
  const [marginPerLot, setMarginPerLot] = useState<string>('1000.00');

  const profile = useMemo(
    () => RISK_PROFILES.find((p) => p.id === profileId) ?? RISK_PROFILES[1],
    [profileId]
  );

  const equityNum = Number.isFinite(Number(equity)) && Number(equity) >= 0 ? Number(equity) : 0;

  const result = useMemo(
    () =>
      evaluateTradeRiskMirror({
        profile: PROFILE_MAP[profileId],
        equity,
        openPositionRisk: openRiskUsd,
        activeReservedRisk: reservedRiskUsd,
        freeMarginAfterBuffer,
        fixedDemoLot: profileId === 'normal' ? fixedDemoLot : null,
        priceBasis,
        profitCalcMode,
        isSpecFresh: true,
        volumeMin,
        volumeMax,
        volumeStep,
        symbolVolumeLimit,
        fxRateToAccount,
        lossPerLotAtSlQuoteCcy: lossPerUnitAtSl,
        entrySpreadAdjPerLot: entrySpreadAdj,
        exitSpreadAdjPerLot: exitSpreadAdj,
        commissionEntryPerLot: commissionEntry,
        commissionExitPerLot: commissionExit,
        swapAllowancePerLot: swapAllowance,
        slippageBufferPerLot: slippageBuffer,
        execUncertaintyBufferPerLot: execUncertainty,
        fixedOrderCosts,
        marginPerLot,
      }),
    [
      profileId,
      equity,
      openRiskUsd,
      reservedRiskUsd,
      freeMarginAfterBuffer,
      fixedDemoLot,
      priceBasis,
      profitCalcMode,
      volumeMin,
      volumeMax,
      volumeStep,
      symbolVolumeLimit,
      fxRateToAccount,
      lossPerUnitAtSl,
      entrySpreadAdj,
      exitSpreadAdj,
      commissionEntry,
      commissionExit,
      swapAllowance,
      slippageBuffer,
      execUncertainty,
      fixedOrderCosts,
      marginPerLot,
    ]
  );

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <span className="font-semibold">DEMO / REFERENCE V1 PREVIEW ONLY — NOT AUTHORITATIVE.</span>{' '}
            Uses the Phase 1 v1 BigInt mirror (<code className="font-mono text-xs">src/lib/riskMath.ts</code>) — not the full Schema v2.0.0 contract (<code className="font-mono text-xs">src/lib/riskMathV2.ts</code>).
            Comparison-table percentages are display-only previews. Authoritative risk decisions execute exclusively in Python <code className="font-mono text-xs">P7</code> and
            the MQL5 EA Local Guard once Phase 2–4 are built. All broker inputs below are hypothetical — not live IFC Markets specs.
          </div>
        </div>
      </div>

      {/* Three Profiles Comparison Table */}
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">
            Mandate Risk Profiles (ADR-0007 — ENGINEERING DEFAULTS)
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Dollar equivalents shown for current Equity input: <span className="font-mono tabular-nums">${equityNum.toLocaleString()}</span> USD
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Parameter</th>
                {RISK_PROFILES.map((p) => (
                  <th
                    key={p.id}
                    className={`px-4 py-2.5 ${p.id === profileId ? 'bg-slate-100 text-slate-900' : ''}`}
                  >
                    <button
                      type="button"
                      onClick={() => setProfileId(p.id)}
                      className="flex flex-col text-left"
                    >
                      <span>{p.name}</span>
                      <span className="text-[11px] font-normal text-slate-500" dir="rtl">
                        {p.persianName}
                      </span>
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs font-mono tabular-nums">
              {[
                ['Target Risk / Trade', (p: RiskProfile) => `${p.targetPerTradePct.toFixed(2)}% ($${((equityNum * p.targetPerTradePct) / 100).toFixed(2)})`],
                ['Max Risk / Trade', (p: RiskProfile) => `${p.maxPerTradePct.toFixed(2)}% ($${((equityNum * p.maxPerTradePct) / 100).toFixed(2)})`],
                ['Open Portfolio Cap', (p: RiskProfile) => `${p.openPortfolioCapPct.toFixed(2)}% ($${((equityNum * p.openPortfolioCapPct) / 100).toFixed(2)})`],
                ['DD Warning (E1)', (p: RiskProfile) => `${p.ddWarningPct.toFixed(1)}% ($${((equityNum * p.ddWarningPct) / 100).toFixed(2)})`],
                ['DD Risk Reduction', (p: RiskProfile) => `${p.ddRiskReductionPct.toFixed(1)}% ($${((equityNum * p.ddRiskReductionPct) / 100).toFixed(2)})`],
                ['DD Entry Freeze (E2)', (p: RiskProfile) => `${p.ddEntryFreezePct.toFixed(1)}% ($${((equityNum * p.ddEntryFreezePct) / 100).toFixed(2)})`],
                ['DD Hard Stop (E3)', (p: RiskProfile) => `${p.ddHardStopPct.toFixed(1)}% ($${((equityNum * p.ddHardStopPct) / 100).toFixed(2)})`],
              ].map(([label, getter]) => (
                <tr key={label as string}>
                  <td className="px-4 py-2.5 font-sans font-medium text-slate-700">{label as string}</td>
                  {RISK_PROFILES.map((p) => (
                    <td
                      key={p.id}
                      className={`px-4 py-2.5 ${p.id === profileId ? 'bg-slate-50 font-semibold text-slate-900' : 'text-slate-600'}`}
                    >
                      {(getter as (prof: RiskProfile) => string)(p)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="border-t border-slate-200 bg-slate-50 px-5 py-2.5 text-xs text-slate-600">
          <span className="font-semibold text-slate-800">{profile.name} sizing policy:</span> {profile.sizingRule}
        </div>
      </div>

      {/* Exact Decimal Sandbox */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-7">
          <h3 className="text-sm font-semibold text-slate-900">Canonical P7 Risk Formula Sandbox (Exact Decimal)</h3>
          <p className="mt-1 rounded bg-slate-100 px-2.5 py-1.5 font-mono text-[11px] text-slate-700">
            R_trade(V) = fixed_order_costs + V × (loss_sl_acct + entry_spread_adj + exit_spread_adj + comm_entry + comm_exit + swap + slippage + exec_uncertainty)
          </p>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Price Basis (Zero Double-Count)</span>
              <select
                value={priceBasis}
                onChange={(e) => setPriceBasis(e.target.value as PriceBasis)}
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs focus:border-slate-900 focus:outline-none"
              >
                <option value="EXECUTABLE_PRICE_BASIS">EXECUTABLE_PRICE_BASIS</option>
                <option value="MID_OR_SIGNAL_PRICE_BASIS">MID_OR_SIGNAL_PRICE_BASIS</option>
              </select>
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Profit Calc Mode (P1.5)</span>
              <select
                value={profitCalcMode}
                onChange={(e) => setProfitCalcMode(e.target.value as ProfitCalcMode)}
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs focus:border-slate-900 focus:outline-none"
              >
                <option value="FOREX">FOREX</option>
                <option value="CFD">CFD</option>
                <option value="CFD_LEVERAGE">CFD_LEVERAGE</option>
                <option value="UNKNOWN">UNKNOWN (Must Reject)</option>
              </select>
            </label>

            {[
              ['Account Equity (USD)', equity, setEquity],
              ['Open Position Risk (USD)', openRiskUsd, setOpenRiskUsd],
              ['Active Reserved Risk (USD)', reservedRiskUsd, setReservedRiskUsd],
              ['Free Margin After Buffer (USD)', freeMarginAfterBuffer, setFreeMarginAfterBuffer],
              ...(profileId === 'normal' ? [['Fixed Demo Lot (LOT-003)', fixedDemoLot, setFixedDemoLot] as const] : []),
              ['Volume Min (ladder origin)', volumeMin, setVolumeMin],
              ['Volume Step', volumeStep, setVolumeStep],
              ['Volume Max (broker)', volumeMax, setVolumeMax],
              ['Symbol Volume Limit', symbolVolumeLimit, setSymbolVolumeLimit],
              ['FX Rate to Account Ccy', fxRateToAccount, setFxRateToAccount],
              ['Loss / lot at SL (quote ccy)', lossPerUnitAtSl, setLossPerUnitAtSl],
              ['Margin / lot (USD)', marginPerLot, setMarginPerLot],
              ['Entry Spread Adj / lot', entrySpreadAdj, setEntrySpreadAdj],
              ['Exit Spread Adj / lot', exitSpreadAdj, setExitSpreadAdj],
              ['Commission Entry / lot', commissionEntry, setCommissionEntry],
              ['Commission Exit / lot', commissionExit, setCommissionExit],
              ['Swap Allowance / lot', swapAllowance, setSwapAllowance],
              ['Slippage Buffer / lot', slippageBuffer, setSlippageBuffer],
              ['Exec Uncertainty / lot', execUncertainty, setExecUncertainty],
              ['Fixed Order Costs (ticket)', fixedOrderCosts, setFixedOrderCosts],
            ].map(([label, val, setter]) => (
              <label key={label as string} className="block text-xs">
                <span className="font-medium text-slate-700">{label as string}</span>
                <input
                  type="text"
                  inputMode="decimal"
                  value={val as string}
                  onChange={(e) => (setter as React.Dispatch<React.SetStateAction<string>>)(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
                />
              </label>
            ))}
          </div>
        </div>

        {/* Decision Output */}
        <div className="flex flex-col gap-4 lg:col-span-5">
          <div
            className={`rounded-lg border p-5 ${
              result.approved ? 'border-emerald-200 bg-emerald-50/70' : 'border-red-200 bg-red-50/70'
            }`}
          >
            <div className="flex items-center gap-2">
              {result.approved ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-700" />
              ) : (
                <XCircle className="h-5 w-5 text-red-700" />
              )}
              <span className="font-mono text-xs font-semibold uppercase tracking-wide text-slate-800">
                {result.approved ? 'SIMULATED ALLOW (MIRROR ONLY)' : result.rejectionCode}
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-700">{result.reason}</p>

            <dl className="mt-4 divide-y divide-slate-200/80 border-t border-slate-200/80 text-xs">
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Target / Max Per Trade</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.targetBudget ? `$${result.targetBudget} / $${result.maxBudget}` : '—'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Remaining Portfolio Budget</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.remainingPortfolioBudget ? `$${result.remainingPortfolioBudget}` : '—'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Variable Risk / 1.00 lot</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.riskPerLotAccountCcy ? `$${result.riskPerLotAccountCcy}` : '—'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Approved Ladder Volume</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.approved && result.approvedVolume ? `${result.approvedVolume} lots` : 'REJECTED'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Required Margin</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.approved && result.requiredMargin ? `$${result.requiredMargin}` : '—'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Estimated R_trade (Ceiling)</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.approved && result.totalRiskAccountCcy ? `$${result.totalRiskAccountCcy}` : '—'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Spread & Slippage Calibration Policy (A4 Updated)
            </h4>
            <div className="mt-2 space-y-2 text-xs text-slate-700">
              <div>
                <div className="font-medium text-slate-900">Dynamic Spread Gate</div>
                <code className="mt-0.5 block rounded bg-slate-100 px-2 py-1 text-[11px]">
                  SpreadLimit = min(StrategyCostLimit, MedianSpread + 3 × MAD) · COLD_START if n &lt; N_min
                </code>
              </div>
              <div>
                <div className="font-medium text-slate-900">Slippage Buffer Policy</div>
                <p className="mt-0.5 rounded bg-slate-100 px-2 py-1.5 text-[11px] leading-relaxed text-slate-700">
                  Empirical adverse slippage percentile from real Demo executions (recording method, sample count, percentile) capped by strategy tolerance; otherwise explicit <span className="font-mono font-semibold">ENGINEERING DEFAULT</span> fallback or reject. Arbitrary ATR/StopDistance ratios are retired.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Margin & Operational Defaults */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Internal Margin Level Thresholds (ENGINEERING DEFAULTS)</h3>
          <p className="mt-0.5 text-xs text-slate-500">Margin Level = Equity / Used Margin × 100</p>
          <div className="mt-3 divide-y divide-slate-100 text-xs">
            {MARGIN_THRESHOLDS.map((m) => (
              <div key={m.label} className="flex items-start justify-between gap-4 py-2.5">
                <div>
                  <div className="font-medium text-slate-900">{m.label}</div>
                  <div className="text-slate-500">{m.note}</div>
                </div>
                <span className="shrink-0 font-mono text-sm font-semibold tabular-nums text-slate-900">
                  {m.levelPct}%
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Operational Targets</h3>
          <p className="mt-0.5 text-xs text-slate-500">Timeout is never proof of order failure — always reconcile first.</p>
          <div className="mt-3 divide-y divide-slate-100 text-xs">
            {OPERATIONAL_TARGETS.map((t) => (
              <div key={t.label} className="flex items-start justify-between gap-4 py-2.5">
                <div>
                  <div className="font-medium text-slate-900">{t.label}</div>
                  <div className="text-slate-500">{t.note}</div>
                </div>
                <span className="shrink-0 font-mono text-xs font-semibold tabular-nums text-slate-900">
                  {t.value}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
