import React, { useState } from 'react';
import { ShieldAlert, ShieldCheck, ShieldOff } from 'lucide-react';
import {
  EMERGENCY_STATES,
  POSITION_CLASSES,
  RISK_REDUCTION_PRIORITY,
  type EmergencyState,
} from '../data/aftsSpec';

const toneClasses: Record<EmergencyState['tone'], string> = {
  emerald: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  amber: 'border-amber-300 bg-amber-50 text-amber-900',
  orange: 'border-orange-300 bg-orange-50 text-orange-900',
  red: 'border-red-300 bg-red-50 text-red-900',
  sky: 'border-sky-300 bg-sky-50 text-sky-900',
};

const inactiveClasses = 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50';

export const EmergencyMachine: React.FC = () => {
  const [selectedCode, setSelectedCode] = useState<EmergencyState['code']>('E3');
  const active = EMERGENCY_STATES.find((s) => s.code === selectedCode) ?? EMERGENCY_STATES[0];

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
        <span className="font-semibold">REFERENCE POLICY VISUALIZER ONLY — NOT AN OPERATIONAL CONTROLLER.</span>{' '}
        This interface illustrates the target Phase 4 <code className="font-mono">E0–E4/R</code> policy specification.
        No live MT5 connection, emergency stop execution, or audit database is wired to this view.
      </div>
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-col gap-1 border-b border-slate-100 pb-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Emergency State Machine Policy (Phase 4 Specification)
          </h3>
          <p className="text-xs text-slate-600">
            Governing rule: <span className="font-semibold text-slate-900">Emergency Stop is NOT automatic Close All.</span>{' '}
            Halt new risk first, then evaluate each open position independently.
          </p>
        </div>

        {/* State Selector Strip */}
        <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
          {EMERGENCY_STATES.map((st) => {
            const isActive = st.code === selectedCode;
            return (
              <button
                key={st.code}
                type="button"
                onClick={() => setSelectedCode(st.code)}
                className={`rounded-md border px-3 py-2.5 text-left transition ${
                  isActive ? `${toneClasses[st.tone]} ring-1 ring-slate-900/15` : inactiveClasses
                }`}
              >
                <div className="font-mono text-sm font-bold">{st.code}</div>
                <div className="mt-0.5 line-clamp-1 text-[11px] font-medium opacity-90">{st.name}</div>
              </button>
            );
          })}
        </div>

        {/* Selected State Detail */}
        <div className={`mt-5 rounded-lg border p-5 ${toneClasses[active.tone]}`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              {active.allowedEntries ? (
                <ShieldCheck className="h-5 w-5" />
              ) : active.code === 'E3' || active.code === 'E4' ? (
                <ShieldAlert className="h-5 w-5" />
              ) : (
                <ShieldOff className="h-5 w-5" />
              )}
              <h4 className="font-mono text-base font-bold">
                {active.code} — {active.name}
              </h4>
            </div>
            <span className="rounded border border-current/25 bg-white/70 px-2.5 py-1 font-mono text-[11px] font-semibold">
              {active.allowedEntries ? 'NEW ENTRIES: ALLOWED (WITH AUTH)' : 'NEW ENTRIES: FROZEN'}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide opacity-75">Trigger Conditions</div>
              <p className="mt-1 text-xs leading-relaxed">{active.trigger}</p>
              <div className="mt-4 text-[11px] font-semibold uppercase tracking-wide opacity-75">Recovery Rule</div>
              <p className="mt-1 text-xs leading-relaxed">{active.recoveryRule}</p>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide opacity-75">Required System Actions</div>
              <ul className="mt-1.5 space-y-1.5 text-xs leading-relaxed">
                {active.actions.map((a) => (
                  <li key={a} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-current opacity-70" />
                    <span>{a}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>

      {/* Position Classification + Reduction Priority */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Position Classification (Sec. 7.4 & 7.6)</h3>
          <div className="mt-3 space-y-2.5">
            {POSITION_CLASSES.map((pc) => (
              <div
                key={pc.code}
                className="rounded-md border border-slate-200 bg-slate-50/70 p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-slate-900">{pc.code}</span>
                  <span
                    className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                      pc.tone === 'emerald'
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                        : pc.tone === 'amber'
                        ? 'border-amber-200 bg-amber-50 text-amber-800'
                        : pc.tone === 'orange'
                        ? 'border-orange-200 bg-orange-50 text-orange-800'
                        : 'border-red-200 bg-red-50 text-red-800'
                    }`}
                  >
                    {pc.action}
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{pc.criteria}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Risk Reduction Priority Order (Sec. 7.5)</h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Combined with real execution feasibility, spread, slippage, volume step, and broker constraints.
          </p>
          <ol className="mt-3 divide-y divide-slate-100 text-xs">
            {RISK_REDUCTION_PRIORITY.map((item) => (
              <li key={item} className="py-2.5 leading-relaxed text-slate-700">
                {item}
              </li>
            ))}
          </ol>
          <div className="mt-3 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
            <span className="font-semibold text-slate-800">Partial liquidation formula (Sec. 7.12):</span>{' '}
            <code className="font-mono">CloseVolume = CurrentVolume - RequiredRemainingVolume</code>
          </div>
        </div>
      </div>
    </div>
  );
};
