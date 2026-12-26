import { Download } from 'lucide-react';
import { triggerJsonDownload } from '../../lib/aftsApiClient';
import { formatPersianDateTime, getReadinessLabel } from '../../lib/formatters';
import type { DashboardSnapshot, QualificationCheck } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface QualificationReportSectionProps {
  snapshot: DashboardSnapshot | null;
}

export function QualificationReportSection({ snapshot }: QualificationReportSectionProps) {
  const res = snapshot?.qualification;
  const report = res?.kind === 'ok' ? res.data.report : null;
  const filename = res?.kind === 'ok' ? res.data.report_filename ?? 'afts_qualification_report_redacted.json' : null;
  const checks: QualificationCheck[] = Array.isArray(report?.checks) ? report.checks : [];

  const failedChecks = checks.filter(
    (c) => String(c.status ?? '').toUpperCase() === 'FAIL'
  );
  const warningChecks = checks.filter((c) => {
    const s = String(c.status ?? '').toUpperCase();
    return s === 'WARN' || s === 'WARNING' || s === 'STALE' || s === 'BLOCKED' || s === 'NOT_VERIFIED';
  });

  const handleDownload = () => {
    if (!report) return;
    triggerJsonDownload(filename ?? 'afts_qualification_report_redacted.json', report);
  };

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">گزارش ارزیابی صلاحیت (Qualification Report)</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              منبع: <span dir="ltr" className="font-mono">GET /v1/qualification/latest</span> — نسخه ماسک‌شده بدون اسرار و لاگین کامل
            </p>
          </div>
          {report && (
            <button
              type="button"
              onClick={handleDownload}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              <span>دانلود JSON ماسک‌شده</span>
            </button>
          )}
        </div>

        {!report ? (
          <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-700">
            <StatusLabel
              label={
                res?.kind === 'fail_closed'
                  ? getReadinessLabel(res.readinessState).fa
                  : res?.kind === 'unavailable'
                    ? 'API در دسترس نیست'
                    : 'گزارشی موجود نیست'
              }
              tone={res?.kind === 'fail_closed' && res.readinessState === 'POLICY_COMPROMISED' ? 'error' : 'muted'}
              monoDetail={res?.kind === 'fail_closed' || res?.kind === 'unavailable' ? res.code : '503'}
            />
            <p className="mt-2 text-slate-600">
              {res?.kind === 'fail_closed'
                ? res.message
                : res?.kind === 'unavailable'
                  ? res.message
                  : 'هنوز هیچ فایل qualification_report_*.json روی میزبان ویندوز تولید و بارگذاری نشده است.'}
            </p>
            <p className="mt-2 text-slate-500">
              پس از اجرای <span dir="ltr" className="font-mono">verify_readonly_integration.ps1 -VerifyApi</span> روی ویندوز و تنظیم مسیر{' '}
              <span dir="ltr" className="font-mono">AFTS_QUALIFICATION_REPORT_PATH</span>، گزارش واقعی اینجا نمایش داده می‌شود.
            </p>
          </div>
        ) : (
          <div className="mt-4 space-y-5">
            <dl className="grid grid-cols-1 gap-x-6 gap-y-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div className="border-b border-slate-100 pb-2">
                <dt className="text-slate-500">فایل گزارش</dt>
                <dd dir="ltr" className="mt-0.5 break-all font-mono text-slate-900">
                  {filename}
                </dd>
              </div>
              <div className="border-b border-slate-100 pb-2">
                <dt className="text-slate-500">وضعیت کلی گزارش</dt>
                <dd dir="ltr" className="mt-0.5 font-mono font-semibold text-slate-900">
                  {String(report.overall_status ?? report.gate_b_decision ?? 'نامشخص')}
                </dd>
              </div>
              <div className="border-b border-slate-100 pb-2">
                <dt className="text-slate-500">زمان تولید (UTC)</dt>
                <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                  {formatPersianDateTime(report.generated_at_utc ?? report.timestamp_utc)}
                </dd>
              </div>
              <div className="border-b border-slate-100 pb-2">
                <dt className="text-slate-500">خلاصه بررسی‌ها</dt>
                <dd dir="ltr" className="mt-0.5 font-mono text-slate-900 tabular-nums">
                  {checks.length} total · {failedChecks.length} FAIL · {warningChecks.length} WARN/BLOCK
                </dd>
              </div>
            </dl>

            {checks.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-right text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                    <tr>
                      <th className="px-3 py-2 font-semibold">شناسه</th>
                      <th className="px-3 py-2 font-semibold">عنوان بررسی</th>
                      <th className="px-3 py-2 font-semibold">وضعیت</th>
                      <th className="px-3 py-2 font-semibold">جزئیات</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {checks.map((chk, idx) => {
                      const st = String(chk.status ?? 'UNKNOWN').toUpperCase();
                      const tone =
                        st === 'PASS'
                          ? 'ok'
                          : st === 'FAIL' || st === 'ERROR'
                            ? 'error'
                            : st === 'WARN' || st === 'WARNING' || st === 'STALE' || st === 'BLOCKED' || st === 'NOT_VERIFIED'
                              ? 'warn'
                              : 'muted';
                      return (
                        <tr key={chk.id ?? chk.name ?? idx}>
                          <td dir="ltr" className="px-3 py-2 font-mono text-slate-900">
                            {chk.id ?? `CHK-${idx + 1}`}
                          </td>
                          <td className="px-3 py-2 text-slate-800">{chk.name ?? '—'}</td>
                          <td className="px-3 py-2">
                            <StatusLabel label={st} tone={tone} />
                          </td>
                          <td className="px-3 py-2 text-slate-600">
                            {chk.detail ?? chk.message ?? '—'}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
