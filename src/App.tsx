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
} from './data/aftsSpec';
import { RiskCalculator } from './components/RiskCalculator';
import { EmergencyMachine } from './components/EmergencyMachine';
import { DocViewer } from './components/DocViewer';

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

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [severityFilter, setSeverityFilter] = useState<'ALL' | Severity>('ALL');
  const [testGroupFilter, setTestGroupFilter] = useState<'ALL' | AcceptanceTest['group']>('ALL');

  const counts = useMemo(() => {
    return READINESS_FINDINGS.reduce(
      (acc, f) => {
        acc[f.severity] += 1;
        return acc;
      },
      { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 }
    );
  }, []);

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
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded bg-slate-900 font-mono text-xs font-bold text-white">
                  AF
                </span>
                <h1 className="text-lg font-bold tracking-tight text-slate-900">
                  AFTS v1.1 — Architecture Readiness Workbench
                </h1>
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Imported from <span className="font-mono text-slate-800">mvahedimerc/AFTS</span> (specification docs only — no live MT5, no fabricated test results).
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
              <span className="rounded border border-amber-200 bg-amber-50 px-2.5 py-1 font-semibold text-amber-900">
                STATUS: READINESS REVIEW
              </span>
              <span className="rounded border border-slate-200 bg-slate-100 px-2.5 py-1 text-slate-700">
                GATE A: BLOCKED
              </span>
            </div>
          </div>

          {/* Navigation */}
          <nav className="mt-4 flex gap-1 overflow-x-auto pb-1" aria-label="Sections">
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
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {activeTab === 'overview' && (
          <div className="space-y-6">
            {/* Truthful Repository Snapshot */}
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="text-xs font-medium text-slate-500">Imported Files</div>
                <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">3</div>
                <div className="mt-1 text-[11px] text-slate-500">README + 2 v1.1 Markdown specs</div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="text-xs font-medium text-slate-500">Base Capital Design</div>
                <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">$2,000</div>
                <div className="mt-1 text-[11px] text-slate-500">USD · 90-day Demo target</div>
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
                <div className="text-xs font-medium text-slate-500">Acceptance Tests Executed</div>
                <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
                  0 / {ACCEPTANCE_TESTS.length}
                </div>
                <div className="mt-1 text-[11px] text-slate-500">All marked NOT EXECUTED</div>
              </div>
            </div>

            {/* Scope Notice + Target Stack */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-7">
                <h2 className="text-sm font-semibold text-slate-900">Why this workbench exists</h2>
                <p className="mt-2 text-xs leading-relaxed text-slate-700">
                  The imported repository <span className="font-mono">mvahedimerc/AFTS</span> contained zero
                  application source files — only the v1.1 Master System Design Specification and Software
                  Development Prompt. Section 28 of the development prompt explicitly instructs starting with an{' '}
                  <span className="font-semibold text-slate-900">Architecture Readiness Review</span> rather
                  than fabricating a complete trading engine or fake execution results.
                </p>
                <p className="mt-2 text-xs leading-relaxed text-slate-700">
                  This web app faithfully presents the audited readiness findings, an interactive P7 Risk Sizing
                  formula calculator, the E0–E4/R Emergency State Machine, subsystem and contract maps, the 42
                  acceptance test definitions, and a read-only viewer for the original imported specification
                  documents.
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => setActiveTab('readiness')}
                    className="rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                  >
                    Review Findings ({READINESS_FINDINGS.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab('risk')}
                    className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
                  >
                    Open P7 Risk Calculator
                  </button>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-5">
                <h2 className="text-sm font-semibold text-slate-900">Blocking Owner Decisions</h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Required before beginning Phase 0/1 coding on Windows
                </p>
                <div className="mt-3 space-y-3">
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

            {/* Mandatory Execution Path */}
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">
                Mandatory Non-Bypassable Execution Path (Spec Sec. 3 & Prompt Sec. 4)
              </h2>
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
              <p className="mt-3 text-xs text-slate-600">
                No Strategy, Prediction Model, or LLM/FTAI advisor may place an order directly or bypass P7.
                Target runtime: Windows local host · Python 3.12+ / FastAPI / SQLAlchemy 2 / PostgreSQL · MQL5 EA over loopback <code className="font-mono">127.0.0.1</code>.
              </p>
            </div>
          </div>
        )}

        {activeTab === 'readiness' && (
          <div className="space-y-4">
            <div className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">
                  Architecture Readiness Findings (Prompt Sec. 28)
                </h2>
                <p className="text-xs text-slate-500">
                  Classified by severity with evidence, impact, proposed resolution, required test, and owner approval flag.
                </p>
              </div>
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
                <article key={f.id} className="rounded-lg border border-slate-200 bg-white p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-slate-900">{f.id}</span>
                      <span className={`rounded border px-2 py-0.5 font-mono text-[10px] font-bold ${SEVERITY_STYLES[f.severity]}`}>
                        {f.severity}
                      </span>
                      <h3 className="text-sm font-semibold text-slate-900">{f.title}</h3>
                    </div>
                    <span
                      className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                        f.ownerApprovalRequired
                          ? 'border-amber-200 bg-amber-50 text-amber-800'
                          : 'border-slate-200 bg-slate-50 text-slate-600'
                      }`}
                    >
                      {f.ownerApprovalRequired ? 'OWNER APPROVAL REQUIRED' : 'ENGINEERING DEFAULT'}
                    </span>
                  </div>

                  <dl className="mt-4 grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <dt className="font-semibold text-slate-700">Evidence</dt>
                      <dd className="mt-1 leading-relaxed text-slate-600">{f.evidence}</dd>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <dt className="font-semibold text-slate-700">Impact</dt>
                      <dd className="mt-1 leading-relaxed text-slate-600">{f.impact}</dd>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <dt className="font-semibold text-slate-700">Proposed Resolution</dt>
                      <dd className="mt-1 leading-relaxed text-slate-600">{f.resolution}</dd>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <dt className="font-semibold text-slate-700">Test Required</dt>
                      <dd className="mt-1 font-mono text-[11px] leading-relaxed text-slate-700">{f.testRequired}</dd>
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
            {/* Subsystems P0-P15 */}
            <div className="rounded-lg border border-slate-200 bg-white">
              <div className="border-b border-slate-200 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-slate-900">Subsystems P0–P15 (Spec Sec. 5)</h2>
                <p className="text-xs text-slate-500">All modules currently at specification stage — zero backend code committed yet.</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
                    <tr>
                      <th className="px-4 py-2.5">ID</th>
                      <th className="px-4 py-2.5">Subsystem</th>
                      <th className="px-4 py-2.5">Layer</th>
                      <th className="px-4 py-2.5">Responsibility</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {SUBSYSTEMS.map((s) => (
                      <tr key={s.id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-2.5 font-mono font-bold text-slate-900">{s.id}</td>
                        <td className="px-4 py-2.5 font-medium text-slate-900">{s.name}</td>
                        <td className="px-4 py-2.5">
                          <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                            {s.layer}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 text-slate-600">{s.summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Order State Machine & IFC Contracts */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-sm font-semibold text-slate-900">Inter-Module Contracts (IFC-01 to IFC-16)</h3>
                <p className="mt-0.5 text-xs text-slate-500">Each contract requires versioned JSON Schema / Pydantic / MQL5 struct + valid/invalid test fixtures.</p>
                <div className="mt-3 divide-y divide-slate-100 text-xs">
                  {CONTRACTS.map((c) => (
                    <div key={c.id} className="flex items-center justify-between py-2">
                      <div>
                        <span className="font-mono font-bold text-slate-900">{c.id}</span>
                        <span className="ml-2 text-slate-700">{c.name}</span>
                      </div>
                      <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-800">
                        {c.schemaStatus}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-sm font-semibold text-slate-900">Formal Order State Machine (P8 — 13 States)</h3>
                <p className="mt-0.5 text-xs text-slate-500">
                  Critical rule: <code className="font-mono">UNKNOWN</code> must transition through <code className="font-mono">RECONCILING</code> before any retry.
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {ORDER_STATES.map((st) => (
                    <span
                      key={st}
                      className={`rounded border px-2.5 py-1.5 font-mono text-[11px] font-semibold ${
                        st === 'UNKNOWN' || st === 'RECONCILING'
                          ? 'border-red-200 bg-red-50 text-red-800'
                          : st === 'FILLED' || st === 'AUTHORIZED'
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                          : 'border-slate-200 bg-slate-50 text-slate-800'
                      }`}
                    >
                      {st}
                    </span>
                  ))}
                </div>
                <div className="mt-5 rounded border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
                  <div className="font-semibold text-slate-900">Disconnected Fail-Closed Semantics (Sec. 6.3)</div>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600">
                    <li><strong>Python Down:</strong> No new entries; expired auth rejected; EA Local Guard active; server SL/TP preserved; full reconciliation on reconnect.</li>
                    <li><strong>Internet / Broker Down:</strong> No new orders; submitted orders become UNKNOWN; no blind retry; broker state is authoritative on recovery.</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'tests' && (
          <div className="space-y-6">
            {/* Release Gates */}
            <div className="rounded-lg border border-slate-200 bg-white">
              <div className="border-b border-slate-200 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-slate-900">Release Gates A–H (Spec Sec. 14)</h2>
                <p className="text-xs text-slate-500">Elapsed time alone never passes a Gate; actual test evidence is mandatory.</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
                    <tr>
                      <th className="px-4 py-2.5">Gate</th>
                      <th className="px-4 py-2.5">Phase</th>
                      <th className="px-4 py-2.5">Exit Criterion</th>
                      <th className="px-4 py-2.5">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {RELEASE_GATES.map((g) => (
                      <tr key={g.id}>
                        <td className="px-4 py-2.5 font-mono font-bold text-slate-900">{g.id}</td>
                        <td className="px-4 py-2.5 font-medium text-slate-800">{g.phase}</td>
                        <td className="px-4 py-2.5 text-slate-600">{g.criterion}</td>
                        <td className="px-4 py-2.5">
                          <span
                            className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                              g.status === 'BLOCKED'
                                ? 'border-red-200 bg-red-50 text-red-800'
                                : 'border-slate-200 bg-slate-100 text-slate-600'
                            }`}
                          >
                            {g.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Acceptance Test Matrix */}
            <div className="rounded-lg border border-slate-200 bg-white">
              <div className="flex flex-col gap-3 border-b border-slate-200 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    Acceptance Test Matrix (Spec Sec. 13 — {ACCEPTANCE_TESTS.length} Tests)
                  </h2>
                  <p className="text-xs text-slate-500">
                    Per Section 3.11, unexecuted tests are strictly reported as NOT EXECUTED.
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(['ALL', 'RSK', 'CFG', 'LOT', 'CON', 'EMG'] as const).map((grp) => (
                    <button
                      key={grp}
                      type="button"
                      onClick={() => setTestGroupFilter(grp)}
                      className={`rounded border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                        testGroupFilter === grp
                          ? 'border-slate-900 bg-slate-900 text-white'
                          : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      {grp}
                    </button>
                  ))}
                </div>
              </div>
              <div className="grid grid-cols-1 divide-y divide-slate-100 sm:grid-cols-2 lg:grid-cols-3">
                {filteredTests.map((t) => (
                  <div key={t.id} className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs">
                    <div className="min-w-0">
                      <span className="font-mono font-bold text-slate-900">{t.id}</span>
                      <span className="ml-2 truncate text-slate-600">{t.title}</span>
                    </div>
                    <span className="shrink-0 rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-slate-600">
                      {t.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'docs' && <DocViewer />}
      </main>
    </div>
  );
}
