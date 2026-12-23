import React, { useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import { MARGIN_THRESHOLDS, OPERATIONAL_TARGETS, RISK_PROFILES, type RiskProfile } from '../data/aftsSpec';

function floorToStep(value: number, step: number): number {
  if (step <= 0 || !Number.isFinite(value)) return 0;
  const factor = Math.round(1 / step);
  return Math.floor(value * factor + 1e-9) / factor;
}

export const RiskCalculator: React.FC = () => {
  const [profileId, setProfileId] = useState<RiskProfile['id']>('normal');
  const [equity, setEquity] = useState<number>(2000);
  const [openRiskUsd, setOpenRiskUsd] = useState<number>(0);

  // User-supplied broker specs (explicitly labeled as hypothetical inputs, NOT IFC Markets live specs)
  const [volumeMin, setVolumeMin] = useState<number>(0.01);
  const [volumeStep, setVolumeStep] = useState<number>(0.01);
  const [lossPerUnitAtSl, setLossPerUnitAtSl] = useState<number>(250);
  const [commissionPerLot, setCommissionPerLot] = useState<number>(6);
  const [spreadCostPerLot, setSpreadCostPerLot] = useState<number>(10);
  const [swapAllowancePerLot, setSwapAllowancePerLot] = useState<number>(0);
  const [slippageBufferPerLot, setSlippageBufferPerLot] = useState<number>(5);
  const [execUncertaintyPerLot, setExecUncertaintyPerLot] = useState<number>(4);

  const profile = useMemo(
    () => RISK_PROFILES.find((p) => p.id === profileId) ?? RISK_PROFILES[1],
    [profileId]
  );

  const result = useMemo(() => {
    const safeEquity = Math.max(0, equity);
    const targetBudget = (safeEquity * profile.targetPerTradePct) / 100;
    const maxBudget = (safeEquity * profile.maxPerTradePct) / 100;
    const portfolioCap = (safeEquity * profile.openPortfolioCapPct) / 100;
    const remainingPortfolioBudget = Math.max(0, portfolioCap - Math.max(0, openRiskUsd));
    const effectiveMaxAllowed = Math.min(maxBudget, remainingPortfolioBudget);

    const perLotRisk =
      Math.max(0, lossPerUnitAtSl) +
      Math.max(0, commissionPerLot) +
      Math.max(0, spreadCostPerLot) +
      Math.max(0, swapAllowancePerLot) +
      Math.max(0, slippageBufferPerLot) +
      Math.max(0, execUncertaintyPerLot);

    const minLotRisk = perLotRisk * Math.max(0, volumeMin);
    const rawTargetVolume = perLotRisk > 0 ? targetBudget / perLotRisk : 0;
    const flooredVolume = floorToStep(rawTargetVolume, volumeStep);

    const candidateVolume =
      profile.id === 'capital_preservation'
        ? volumeMin
        : Math.max(0, Math.min(flooredVolume, volumeStep > 0 ? floorToStep(effectiveMaxAllowed / perLotRisk, volumeStep) : 0));

    const actualRisk = candidateVolume * perLotRisk;
    const minLotExceedsCap = minLotRisk > effectiveMaxAllowed;
    const rejectedByZeroVol = candidateVolume < volumeMin;

    let decision: 'ALLOW_CANDIDATE' | 'REJECT_LOT_001' | 'REJECT_PORTFOLIO_CAP' = 'ALLOW_CANDIDATE';
    let reason = 'Candidate volume satisfies per-trade and open portfolio risk caps.';

    if (remainingPortfolioBudget <= 0) {
      decision = 'REJECT_PORTFOLIO_CAP';
      reason = 'Open portfolio risk cap exhausted. Fail closed — no new entry permitted.';
    } else if (minLotExceedsCap) {
      decision = 'REJECT_LOT_001';
      reason = `LOT-001 REJECT: Minimum broker lot (${volumeMin}) risks $${minLotRisk.toFixed(
        2
      )}, exceeding effective allowed cap ($${effectiveMaxAllowed.toFixed(
        2
      )}). Never round volume upward.`;
    } else if (rejectedByZeroVol) {
      decision = 'REJECT_LOT_001';
      reason = `Target budget ($${targetBudget.toFixed(
        2
      )}) is below minimum valid lot risk ($${minLotRisk.toFixed(
        2
      )}). Trade must be rejected or require explicit sizing policy review.`;
    }

    return {
      targetBudget,
      maxBudget,
      portfolioCap,
      remainingPortfolioBudget,
      effectiveMaxAllowed,
      perLotRisk,
      minLotRisk,
      candidateVolume,
      actualRisk,
      decision,
      reason,
    };
  }, [
    equity,
    openRiskUsd,
    profile,
    volumeMin,
    volumeStep,
    lossPerUnitAtSl,
    commissionPerLot,
    spreadCostPerLot,
    swapAllowancePerLot,
    slippageBufferPerLot,
    execUncertaintyPerLot,
  ]);

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <span className="font-semibold">Engineering defaults only — not live broker parameters.</span>{' '}
            Inputs below are illustrative sandboxes for validating the AFTS P7 formula and LOT-001 rule. Real
            contract size, tick value, min lot, and fees must be extracted from MT5 via P1.5 before Demo/Live use.
          </div>
        </div>
      </div>

      {/* Three Profiles Comparison Table */}
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">
            Mandate Risk Profiles (Spec P7 / Section 7.3 — Engineering Defaults)
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Dollar equivalents shown for current Equity input: <span className="font-mono tabular-nums">${equity.toLocaleString()}</span> USD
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
                ['Target Risk / Trade', (p: RiskProfile) => `${p.targetPerTradePct.toFixed(2)}% ($${((equity * p.targetPerTradePct) / 100).toFixed(2)})`],
                ['Max Risk / Trade', (p: RiskProfile) => `${p.maxPerTradePct.toFixed(2)}% ($${((equity * p.maxPerTradePct) / 100).toFixed(2)})`],
                ['Open Portfolio Cap', (p: RiskProfile) => `${p.openPortfolioCapPct.toFixed(2)}% ($${((equity * p.openPortfolioCapPct) / 100).toFixed(2)})`],
                ['DD Warning (E1)', (p: RiskProfile) => `${p.ddWarningPct.toFixed(1)}% ($${((equity * p.ddWarningPct) / 100).toFixed(2)})`],
                ['DD Risk Reduction', (p: RiskProfile) => `${p.ddRiskReductionPct.toFixed(1)}% ($${((equity * p.ddRiskReductionPct) / 100).toFixed(2)})`],
                ['DD Entry Freeze (E2)', (p: RiskProfile) => `${p.ddEntryFreezePct.toFixed(1)}% ($${((equity * p.ddEntryFreezePct) / 100).toFixed(2)})`],
                ['DD Hard Stop (E3)', (p: RiskProfile) => `${p.ddHardStopPct.toFixed(1)}% ($${((equity * p.ddHardStopPct) / 100).toFixed(2)})`],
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

      {/* Interactive Formula Sandbox */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-7">
          <h3 className="text-sm font-semibold text-slate-900">P7 Trade Risk Formula Calculator</h3>
          <p className="mt-1 rounded bg-slate-100 px-2.5 py-1.5 font-mono text-[11px] text-slate-700">
            R_trade = Volume × LossPerVolumeAtSL + Commission + SpreadCost + SwapAllowance + SlippageBuffer + ExecutionUncertaintyBuffer
          </p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Account Equity (USD)</span>
              <input
                type="number"
                min={0}
                step={100}
                value={equity}
                onChange={(e) => setEquity(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Existing Open Risk (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={openRiskUsd}
                onChange={(e) => setOpenRiskUsd(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Broker Min Volume (lots)</span>
              <input
                type="number"
                min={0.001}
                step={0.01}
                value={volumeMin}
                onChange={(e) => setVolumeMin(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Broker Volume Step (lots)</span>
              <input
                type="number"
                min={0.001}
                step={0.01}
                value={volumeStep}
                onChange={(e) => setVolumeStep(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Loss per 1.00 lot at SL (USD)</span>
              <input
                type="number"
                min={0}
                step={10}
                value={lossPerUnitAtSl}
                onChange={(e) => setLossPerUnitAtSl(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Commission / 1.00 lot (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={commissionPerLot}
                onChange={(e) => setCommissionPerLot(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Spread Cost / 1.00 lot (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={spreadCostPerLot}
                onChange={(e) => setSpreadCostPerLot(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Swap Allowance / 1.00 lot (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={swapAllowancePerLot}
                onChange={(e) => setSwapAllowancePerLot(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Slippage Buffer / 1.00 lot (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={slippageBufferPerLot}
                onChange={(e) => setSlippageBufferPerLot(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-slate-700">Exec Uncertainty Buffer / 1.00 lot (USD)</span>
              <input
                type="number"
                min={0}
                step={1}
                value={execUncertaintyPerLot}
                onChange={(e) => setExecUncertaintyPerLot(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-sm tabular-nums focus:border-slate-900 focus:outline-none"
              />
            </label>
          </div>
        </div>

        {/* Decision Output */}
        <div className="flex flex-col gap-4 lg:col-span-5">
          <div
            className={`rounded-lg border p-5 ${
              result.decision === 'ALLOW_CANDIDATE'
                ? 'border-emerald-200 bg-emerald-50/70'
                : 'border-red-200 bg-red-50/70'
            }`}
          >
            <div className="flex items-center gap-2">
              {result.decision === 'ALLOW_CANDIDATE' ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-700" />
              ) : (
                <XCircle className="h-5 w-5 text-red-700" />
              )}
              <span className="font-mono text-xs font-semibold uppercase tracking-wide text-slate-800">
                {result.decision === 'ALLOW_CANDIDATE' ? 'WITHIN RISK CAP (SIMULATED CHECK)' : result.decision}
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-700">{result.reason}</p>

            <dl className="mt-4 divide-y divide-slate-200/80 border-t border-slate-200/80 text-xs">
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Target / Max Per Trade</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  ${result.targetBudget.toFixed(2)} / ${result.maxBudget.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Remaining Portfolio Budget</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  ${result.remainingPortfolioBudget.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Total Cost + SL Risk / 1.00 lot</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  ${result.perLotRisk.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Risk at Min Lot ({volumeMin})</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  ${result.minLotRisk.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Candidate Floored Volume</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.decision === 'ALLOW_CANDIDATE' ? `${result.candidateVolume.toFixed(2)} lots` : '0.00 (REJECTED)'}
                </dd>
              </div>
              <div className="flex justify-between py-2">
                <dt className="text-slate-600">Estimated R_trade</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-900">
                  {result.decision === 'ALLOW_CANDIDATE' ? `$${result.actualRisk.toFixed(2)}` : '—'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Spread & Slippage Calibration Rules
            </h4>
            <div className="mt-2 space-y-2 text-xs text-slate-700">
              <div>
                <div className="font-medium text-slate-900">Dynamic Spread Gate (Sec. 7.8)</div>
                <code className="mt-0.5 block rounded bg-slate-100 px-2 py-1 text-[11px]">
                  SpreadLimit = min(StrategyCostLimit, MedianSpread + 3 × MAD)
                </code>
              </div>
              <div>
                <div className="font-medium text-slate-900">Slippage Budget (Sec. 7.9)</div>
                <code className="mt-0.5 block rounded bg-slate-100 px-2 py-1 text-[11px]">
                  SlippageBudget = min(0.10 × ATR_14, 0.25 × StopDistance, StrategyLimit)
                </code>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Margin & Operational Defaults */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Internal Margin Level Thresholds (Sec. 7.7)</h3>
          <p className="mt-0.5 text-xs text-slate-500">Margin Level = Equity / Used Margin × 100 (engineering defaults)</p>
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
          <h3 className="text-sm font-semibold text-slate-900">Operational Targets (Sec. 7.10 & 7.11)</h3>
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
