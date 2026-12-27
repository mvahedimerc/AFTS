import { useState } from 'react';
import { OFFLINE_GATE_B_MATRIX } from '../../data/gateBMatrix';
import { GATE_B_STATUS_LABELS } from '../../lib/formatters';
import type { DashboardSnapshot, GateBStatus } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface GateBSectionProps {
  snapshot: DashboardSnapshot | null;
}

const FILTER_OPTIONS: ('ALL' | GateBStatus)[] = [
  'ALL',
  'PASS',
  'FAIL',
  'WARN',
  'NOT_VERIFIED',
  'BLOCKED',
  'NOT_APPLICABLE',
];

export function GateBSection({ snapshot }: GateBSectionProps) {
  const [statusFilter, setStatusFilter] = useState<'ALL' | GateBStatus>('ALL');

  const liveMatrix =
    snapshot?.gateB.kind === 'ok' && snapshot.gateB.data.matrix
      ? snapshot.gateB.data.matrix
      : null;
  const matrix = liveMatrix ?? OFFLINE_GATE_B_MATRIX;
  const decisionMeta = GATE_B_STATUS_LABELS[matrix.overall_decision];

  return (
    <div className="space-y-6">
      {/* Header summary without misleading completion percentage */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">ماتریس رسمی صلاحیت Gate B (۵ لایه مجزا)</h2>
            <p className="mt-1 text-xs text-slate-500">
              {liveMatrix
                ? 'منبع زنده: API محلی (GET /v1/qualification/gate-b)'
                : 'منبع نمایش فعلی: آینه مرجع سند محلی (API در دسترس نیست — به‌عنوان تأیید زنده محسوب نمی‌شود)'}
            </p>
          </div>
          <StatusLabel
            label={`تصمیم فعلی: ${decisionMeta.fa}`}
            tone={decisionMeta.tone}
          />
        </div>

        {/* Exact counts (zero fake % progress bar) */}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {(['PASS', 'FAIL', 'WARN', 'NOT_VERIFIED', 'BLOCKED', 'NOT_APPLICABLE'] as const).map((st) => (
            <div key={st} className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2.5">
              <div dir="ltr" className="font-mono text-[11px] font-medium text-slate-500">
                {st}
              </div>
              <div dir="ltr" className="mt-1 font-mono text-xl font-bold text-slate-900 tabular-nums">
                {matrix.counts[st]}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
          <div>
            بروکر هدف: <span dir="ltr" className="font-mono font-semibold text-slate-900">{matrix.intended_broker}</span>{' '}
            · وضعیت پیکربندی:{' '}
            <span dir="ltr" className="font-mono text-slate-800">{matrix.broker_configuration_state}</span>{' '}
            · پایه CI:{' '}
            <span dir="ltr" className="font-mono text-slate-800">
              {matrix.baseline_commit.slice(0, 8)} / Run #{matrix.baseline_ci_run}
            </span>
          </div>

          <div className="flex flex-wrap gap-1" role="group" aria-label="فیلتر وضعیت موارد Gate B">
            {FILTER_OPTIONS.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => setStatusFilter(opt)}
                dir="ltr"
                className={`rounded-md border px-2 py-1 font-mono text-[11px] transition ${
                  statusFilter === opt
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 5 Separated Layers */}
      <div className="space-y-4">
        {matrix.sections.map((section) => {
          const visibleItems =
            statusFilter === 'ALL'
              ? section.items
              : section.items.filter((i) => i.status === statusFilter);
          if (visibleItems.length === 0) return null;

          return (
            <section
              key={section.title}
              className="rounded-lg border border-slate-200 bg-white"
            >
              <div className="border-b border-slate-200 bg-slate-50 px-4 py-3">
                <h3 dir="ltr" className="text-right font-mono text-xs font-semibold text-slate-900 sm:text-left">
                  {section.title}
                </h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-right text-xs">
                  <thead className="border-b border-slate-100 text-slate-500">
                    <tr>
                      <th className="w-24 px-4 py-2 font-medium">شناسه</th>
                      <th className="px-4 py-2 font-medium">الزام</th>
                      <th className="px-4 py-2 font-medium">شواهد / نقطه ورود</th>
                      <th className="w-44 px-4 py-2 font-medium">وضعیت</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visibleItems.map((item) => {
                      const meta = GATE_B_STATUS_LABELS[item.status];
                      return (
                        <tr key={item.id} className="hover:bg-slate-50/70">
                          <td dir="ltr" className="px-4 py-2.5 font-mono font-semibold text-slate-900">
                            {item.id}
                          </td>
                          <td dir="ltr" className="px-4 py-2.5 text-left leading-relaxed text-slate-800">
                            {item.requirement}
                          </td>
                          <td dir="ltr" className="px-4 py-2.5 text-left font-mono text-[11px] text-slate-600">
                            {item.evidence || '—'}
                          </td>
                          <td className="px-4 py-2.5">
                            <StatusLabel label={meta.fa} tone={meta.tone} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
