import React, { useMemo, useState } from 'react';
import {
  AlertOctagon,
  BookOpen,
  Calculator,
  ClipboardCheck,
  FileWarning,
  Layers,
  Shield,
} from 'lucide-react';
import {
  ACCEPTANCE_TESTS,
  BLOCKING_OWNER_DECISIONS,
  CONTRACTS,
  ORDER_STATES,
  READINESS_FINDINGS,
  RELEASE_GATES,
  SUBSYSTEMS,
  type AcceptanceTest,
  type Severity,
} from '../data/aftsSpec';
import { RiskCalculator } from './RiskCalculator';
import { EmergencyMachine } from './EmergencyMachine';
import { DocViewer } from './DocViewer';

type TabId =
  | 'overview'
  | 'readiness'
  | 'risk'
  | 'emergency'
  | 'architecture'
  | 'tests'
  | 'docs';

const TABS: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview', icon: Shield },
  { id: 'readiness', label: 'Readiness Review', icon: FileWarning },
  { id: 'risk', label: 'Risk & Sizing', icon: Calculator },
  { id: 'emergency', label: 'Emergency Policy', icon: AlertOctagon },
  { id: 'architecture', label: 'Architecture & IFC', icon: Layers },
  { id: 'tests', label: 'Tests & Gates', icon: ClipboardCheck },
  { id: 'docs', label: 'Phase Reports & Docs', icon: BookOpen },
];

const SEVERITY_STYLES: Record<Severity, string> = {
  CRITICAL: 'border-red-200 bg-red-50 text-red-800',
  HIGH: 'border-orange-200 bg-orange-50 text-orange-800',
  MEDIUM: 'border-amber-200 bg-amber-50 text-amber-800',
  LOW: 'border-slate-200 bg-slate-100 text-slate-700',
};

/**
 * Preserved Phase 1 Architecture & Readiness Workbench (isolated LTR sub-view).
 */
export function Phase1Workbench() {
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [severityFilter, setSeverityFilter] = useState<'ALL' | Severity>('ALL');
  const [testGroupFilter, setTestGroupFilter] = useState<'ALL' | AcceptanceTest['group']>('ALL');

  const counts = useMemo(
    () =>
      READINESS_FINDINGS.reduce(
        (acc, f) => {
          acc[f.severity] += 1;
          return acc;
        },
        { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 }
      ),
    []
  );

  const filteredFindings = useMemo(
    () =>
      severityFilter === 'ALL'
        ? READINESS_FINDINGS
        : READINESS_FINDINGS.filter((f) => f.severity === severityFilter),
    [severityFilter]
  );

  const filteredTests = useMemo(
    () =>
      testGroupFilter === 'ALL'
        ? ACCEPTANCE_TESTS
        : ACCEPTANCE_TESTS.filter((t) => t.group === testGroupFilter),
    [testGroupFilter]
  );

  return (
    <div dir="ltr" className="space-y-4 text-left">
      <div className="rounded-lg border border-slate-200 bg-white px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Phase 1 Architecture &amp; Readiness Workbench (Preserved)
            </h2>
            <p className="text-xs text-slate-500">
              Original reference workbench tools (Risk Calculator, Emergency Policy, Findings, IFC, Docs).
            </p>
          </div>
          <span className="font-mono text-[11px] text-slate-500">
            TRADING: DISABLED · READ-ONLY REFERENCE
          </span>
        </div>

        <nav className="mt-3 flex gap-1 overflow-x-auto pb-1" aria-label="Phase 1 Workbench Tabs">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`flex shrink-0 items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-transparent bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Official Roadmap</div>
              <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
                Phase 0–7
              </div>
              <div className="mt-1 text-[11px] text-slate-500">Gates A–H</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Demo Mandate Capital</div>
              <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
                $2,000
              </div>
              <div className="mt-1 text-[11px] text-slate-500">USD · ADR-0007</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Readiness Findings</div>
              <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
                {READINESS_FINDINGS.length}
              </div>
              <div className="mt-1 text-[11px] text-slate-600">
                {counts.CRITICAL} Critical · {counts.HIGH} High · {counts.MEDIUM} Med · {counts.LOW} Low
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">E2E Acceptance Matrix</div>
              <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
                0 / {ACCEPTANCE_TESTS.length}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">Phase 2–7 IDs</div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-7">
              <h3 className="text-sm font-semibold text-slate-900">Non-Bypassable Execution Path</h3>
              <div className="mt-3 flex flex-wrap items-center gap-2 font-mono text-[11px]">
                {[
                  'P0 Mandate',
                  'P4 Strategy Signal',
                  'P5 Portfolio Proposal',
                  'P7 Risk Authority',
                  'Atomic Reservation',
                  'Risk Authorization',
                  'P8 Order State Machine',
                  'EA Local Guard (MQL5)',
                  'Broker (MT5)',
                  'P9 Ledger Reconcile',
                ].map((step, i, arr) => (
                  <React.Fragment key={step}>
                    <span className="rounded border border-slate-300 bg-slate-50 px-2.5 py-1.5 font-medium text-slate-800">
                      {step}
                    </span>
                    {i < arr.length - 1 && <span className="text-slate-400">→</span>}
                  </React.Fragment>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-5">
              <h3 className="text-sm font-semibold text-slate-900">Open Owner Actions</h3>
              <div className="mt-3 space-y-2.5">
                {BLOCKING_OWNER_DECISIONS.map((d) => (
                  <div key={d.id} className="rounded border border-slate-200 bg-slate-50 p-3">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] font-bold text-amber-800">{d.id}</span>
                      <span className="text-xs font-semibold text-slate-900">{d.title}</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-slate-600">{d.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'readiness' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Architecture Readiness Findings ({READINESS_FINDINGS.length})
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {(['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const).map((sev) => (
                <button
                  key={sev}
                  type="button"
                  onClick={() => setSeverityFilter(sev)}
                  className={`rounded border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                    severityFilter === sev
                      ? 'border-slate-900 bg-slate-900 text-white'
                      : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {sev}
                  {sev !== 'ALL' ? ` (${counts[sev]})` : ` (${READINESS_FINDINGS.length})`}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-3">
            {filteredFindings.map((f) => (
              <article key={f.id} className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-900">{f.id}</span>
                    <span className={`rounded border px-2 py-0.5 font-mono text-[10px] font-bold ${SEVERITY_STYLES[f.severity]}`}>
                      {f.severity}
                    </span>
                    <h4 className="text-sm font-semibold text-slate-900">{f.title}</h4>
                  </div>
                </div>
                <dl className="mt-3 grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
                  <div className="rounded border border-slate-100 bg-slate-50 p-3">
                    <dt className="font-semibold text-slate-700">Evidence</dt>
                    <dd className="mt-1 text-slate-600">{f.evidence}</dd>
                  </div>
                  <div className="rounded border border-slate-100 bg-slate-50 p-3">
                    <dt className="font-semibold text-slate-700">Proposed Resolution</dt>
                    <dd className="mt-1 text-slate-600">{f.resolution}</dd>
                  </div>
                </dl>
              </article>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'risk' && <RiskCalculator />}
      {activeTab === 'emergency' && <EmergencyMachine />}

      {activeTab === 'architecture' && (
        <div className="space-y-6">
          <div className="rounded-lg border border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-5 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Subsystems P0–P15</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-2">ID</th>
                    <th className="px-4 py-2">Subsystem</th>
                    <th className="px-4 py-2">Layer</th>
                    <th className="px-4 py-2">Responsibility</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {SUBSYSTEMS.map((s) => (
                    <tr key={s.id}>
                      <td className="px-4 py-2 font-mono font-bold text-slate-900">{s.id}</td>
                      <td className="px-4 py-2 font-medium text-slate-900">{s.name}</td>
                      <td className="px-4 py-2 font-mono text-[11px] text-slate-600">{s.layer}</td>
                      <td className="px-4 py-2 text-slate-600">{s.summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">IFC-01 to IFC-16</h3>
              <div className="mt-3 divide-y divide-slate-100 text-xs">
                {CONTRACTS.map((c) => (
                  <div key={c.id} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-mono font-bold text-slate-900">{c.id}</span>
                      <span className="ml-2 text-slate-700">{c.name}</span>
                    </div>
                    <span className="font-mono text-[10px] text-amber-800">{c.schemaStatus}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">Order State Machine (13 States)</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {ORDER_STATES.map((st) => (
                  <span
                    key={st}
                    className="rounded border border-slate-200 bg-slate-50 px-2 py-1 font-mono text-[11px] font-semibold text-slate-800"
                  >
                    {st}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'tests' && (
        <div className="space-y-6">
          <div className="rounded-lg border border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-5 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Release Gates A–H</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-2">Gate</th>
                    <th className="px-4 py-2">Phase</th>
                    <th className="px-4 py-2">Exit Criterion</th>
                    <th className="px-4 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {RELEASE_GATES.map((g) => (
                    <tr key={g.id}>
                      <td className="px-4 py-2 font-mono font-bold text-slate-900">{g.id}</td>
                      <td className="px-4 py-2 text-slate-800">{g.phase}</td>
                      <td className="px-4 py-2 text-slate-600">{g.criterion}</td>
                      <td className="px-4 py-2 font-mono text-[11px] font-semibold text-slate-700">
                        {g.status}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
              <h3 className="text-sm font-semibold text-slate-900">
                Acceptance Matrix ({ACCEPTANCE_TESTS.length} IDs)
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {(['ALL', 'RSK', 'CFG', 'LOT', 'CON', 'EMG'] as const).map((grp) => (
                  <button
                    key={grp}
                    type="button"
                    onClick={() => setTestGroupFilter(grp)}
                    className={`rounded border px-2 py-0.5 font-mono text-[11px] font-semibold ${
                      testGroupFilter === grp
                        ? 'border-slate-900 bg-slate-900 text-white'
                        : 'border-slate-200 bg-slate-50 text-slate-700'
                    }`}
                  >
                    {grp}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-1 divide-y divide-slate-100 sm:grid-cols-2 lg:grid-cols-3">
              {filteredTests.map((t) => (
                <div key={t.id} className="flex items-center justify-between gap-2 px-4 py-2 text-xs">
                  <div className="min-w-0">
                    <span className="font-mono font-bold text-slate-900">{t.id}</span>
                    <span className="ml-2 truncate text-slate-600">{t.title}</span>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-500">{t.status}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'docs' && <DocViewer />}
    </div>
  );
}
