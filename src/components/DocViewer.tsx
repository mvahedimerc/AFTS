import React, { useState } from 'react';
import { Check, Copy, Download, FileText } from 'lucide-react';
import readmeRaw from '../../README.md?raw';
import specRaw from '../../docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md?raw';
import promptRaw from '../../docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md?raw';
import phase0AuditRaw from '../../docs/phases/Phase-00_Repository_Audit_and_Remediation_Report.md?raw';
import phase0RiskRaw from '../../docs/phases/Phase-00_Risk_Calculator_Audit_and_Spec.md?raw';
import phase1Raw from '../../docs/phases/Phase-01_Foundation_and_Governance_Plan.md?raw';
import phase2Raw from '../../docs/phases/Phase-02_MT5_ReadOnly_and_IFC07_Protocol_Spec.md?raw';
import phase3Raw from '../../docs/phases/Phase-03_Risk_Authority_Atomic_Reservation_and_Ledger_Spec.md?raw';
import phase4Raw from '../../docs/phases/Phase-04_Order_State_Machine_and_Emergency_Spec.md?raw';
import phase5to7Raw from '../../docs/phases/Phase-05_to_07_Strategy_AI_UI_and_Demo_Roadmap.md?raw';

interface DocEntry {
  id: string;
  group: 'phase' | 'baseline';
  badge: string;
  label: string;
  filename: string;
  path: string;
  rtl: boolean;
  content: string;
}

const DOCS: DocEntry[] = [
  {
    id: 'phase-00-audit',
    group: 'phase',
    badge: 'Phase 0',
    label: 'Repository Audit & Remediation (ARR-001..018)',
    filename: 'Phase-00_Repository_Audit_and_Remediation_Report.md',
    path: 'docs/phases/Phase-00_Repository_Audit_and_Remediation_Report.md',
    rtl: true,
    content: phase0AuditRaw,
  },
  {
    id: 'phase-00-risk',
    group: 'phase',
    badge: 'Phase 0',
    label: 'RiskCalculator Audit & Decimal Spec',
    filename: 'Phase-00_Risk_Calculator_Audit_and_Spec.md',
    path: 'docs/phases/Phase-00_Risk_Calculator_Audit_and_Spec.md',
    rtl: true,
    content: phase0RiskRaw,
  },
  {
    id: 'phase-01',
    group: 'phase',
    badge: 'Phase 1',
    label: 'Foundation & Governance Plan (ADR-0001..0005)',
    filename: 'Phase-01_Foundation_and_Governance_Plan.md',
    path: 'docs/phases/Phase-01_Foundation_and_Governance_Plan.md',
    rtl: true,
    content: phase1Raw,
  },
  {
    id: 'phase-02',
    group: 'phase',
    badge: 'Phase 2',
    label: 'MT5 Read-Only & IFC-07 Protocol Spec',
    filename: 'Phase-02_MT5_ReadOnly_and_IFC07_Protocol_Spec.md',
    path: 'docs/phases/Phase-02_MT5_ReadOnly_and_IFC07_Protocol_Spec.md',
    rtl: true,
    content: phase2Raw,
  },
  {
    id: 'phase-03',
    group: 'phase',
    badge: 'Phase 3',
    label: 'Risk Authority, Atomic Reservation & Ledger Spec',
    filename: 'Phase-03_Risk_Authority_Atomic_Reservation_and_Ledger_Spec.md',
    path: 'docs/phases/Phase-03_Risk_Authority_Atomic_Reservation_and_Ledger_Spec.md',
    rtl: true,
    content: phase3Raw,
  },
  {
    id: 'phase-04',
    group: 'phase',
    badge: 'Phase 4',
    label: 'Order State Machine & Emergency Controller Spec',
    filename: 'Phase-04_Order_State_Machine_and_Emergency_Spec.md',
    path: 'docs/phases/Phase-04_Order_State_Machine_and_Emergency_Spec.md',
    rtl: true,
    content: phase4Raw,
  },
  {
    id: 'phase-05-07',
    group: 'phase',
    badge: 'Phase 5–7',
    label: 'Strategy, AI, Persian UI & 90-Day Demo Roadmap',
    filename: 'Phase-05_to_07_Strategy_AI_UI_and_Demo_Roadmap.md',
    path: 'docs/phases/Phase-05_to_07_Strategy_AI_UI_and_Demo_Roadmap.md',
    rtl: true,
    content: phase5to7Raw,
  },
  {
    id: 'spec',
    group: 'baseline',
    badge: 'v1.1 Spec',
    label: 'System Design Specification v1.1',
    filename: 'AFTS_Master_System_Design_Specification_v1.1.md',
    path: 'docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md',
    rtl: true,
    content: specRaw,
  },
  {
    id: 'prompt',
    group: 'baseline',
    badge: 'v1.1 Prompt',
    label: 'Software Development Prompt v1.1',
    filename: 'AFTS_Master_Software_Development_Prompt_v1.1.md',
    path: 'docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md',
    rtl: true,
    content: promptRaw,
  },
  {
    id: 'readme',
    group: 'baseline',
    badge: 'Root',
    label: 'README.md',
    filename: 'README.md',
    path: 'README.md',
    rtl: false,
    content: readmeRaw,
  },
];

export const DocViewer: React.FC = () => {
  const [selectedId, setSelectedId] = useState<string>('phase-00-audit');
  const [query, setQuery] = useState('');
  const [copied, setCopied] = useState(false);

  const activeDoc = DOCS.find((d) => d.id === selectedId) ?? DOCS[0];
  const lines = activeDoc.content.split('\n');
  const filteredLines = query.trim()
    ? lines.filter((line) => line.toLowerCase().includes(query.trim().toLowerCase()))
    : lines;

  const phaseDocs = DOCS.filter((d) => d.group === 'phase');
  const baselineDocs = DOCS.filter((d) => d.group === 'baseline');

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(activeDoc.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const handleDownload = () => {
    const blob = new Blob([activeDoc.content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = activeDoc.filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Document Sidebar */}
      <aside className="rounded-lg border border-slate-200 bg-white p-3 lg:col-span-4">
        <div className="mb-2 px-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          Phase Reference Reports ({phaseDocs.length})
        </div>
        <div className="space-y-1.5">
          {phaseDocs.map((doc) => {
            const active = doc.id === selectedId;
            return (
              <button
                key={doc.id}
                type="button"
                onClick={() => {
                  setSelectedId(doc.id);
                  setQuery('');
                }}
                className={`w-full rounded-md border px-3 py-2 text-left transition ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                      active ? 'bg-white/20 text-white' : 'bg-white text-slate-700 border border-slate-200'
                    }`}
                  >
                    {doc.badge}
                  </span>
                  <FileText className={`h-3.5 w-3.5 shrink-0 ${active ? 'text-white/80' : 'text-slate-400'}`} />
                </div>
                <div className="mt-1 text-xs font-medium leading-snug">{doc.label}</div>
              </button>
            );
          })}
        </div>

        <div className="mb-2 mt-5 px-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          Original Repository Specs ({baselineDocs.length})
        </div>
        <div className="space-y-1.5">
          {baselineDocs.map((doc) => {
            const active = doc.id === selectedId;
            return (
              <button
                key={doc.id}
                type="button"
                onClick={() => {
                  setSelectedId(doc.id);
                  setQuery('');
                }}
                className={`w-full rounded-md border px-3 py-2 text-left transition ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                      active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {doc.badge}
                  </span>
                  <span className="truncate text-xs font-medium">{doc.label}</span>
                </div>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Active Document Reader */}
      <div className="flex flex-col rounded-lg border border-slate-200 bg-white lg:col-span-8">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                {activeDoc.badge}
              </span>
              <h3 className="truncate text-sm font-semibold text-slate-900">{activeDoc.label}</h3>
            </div>
            <div className="mt-1 truncate font-mono text-[11px] text-slate-500">{activeDoc.path}</div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5" />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
            <button
              type="button"
              onClick={handleDownload}
              className="inline-flex items-center gap-1.5 rounded bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Download .md</span>
            </button>
          </div>
        </div>

        <div className="flex flex-col gap-2 border-b border-slate-100 bg-slate-50 px-4 py-2 sm:flex-row sm:items-center sm:justify-between">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter lines..."
            className="w-full rounded border border-slate-300 bg-white px-3 py-1 text-xs focus:border-slate-900 focus:outline-none sm:w-64"
          />
          <span className="font-mono text-[11px] tabular-nums text-slate-500">
            {filteredLines.length} / {lines.length} lines
          </span>
        </div>

        <div className="max-h-[70vh] overflow-auto p-5" dir={activeDoc.rtl ? 'rtl' : 'ltr'}>
          <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-7 text-slate-800">
            {filteredLines.length > 0 ? filteredLines.join('\n') : 'No matching lines.'}
          </pre>
        </div>
      </div>
    </div>
  );
};
