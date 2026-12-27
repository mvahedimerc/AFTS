import { AlertTriangle, RefreshCw } from 'lucide-react';
import { OFFLINE_GATE_B_MATRIX } from '../../data/gateBMatrix';
import {
  DATA_SOURCE_LABELS,
  formatPersianDateTime,
  GATE_B_STATUS_LABELS,
  getReadinessLabel,
} from '../../lib/formatters';
import type { DashboardSnapshot } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface OverviewSectionProps {
  snapshot: DashboardSnapshot | null;
  loading: boolean;
  onRefresh: () => void;
  onNavigate: (section: string) => void;
}

export function OverviewSection({
  snapshot,
  loading,
  onRefresh,
  onNavigate,
}: OverviewSectionProps) {
  const apiReachable = snapshot?.health.kind === 'ok';
  const readyState =
    snapshot?.ready.kind === 'ok'
      ? { label: 'آماده', tone: 'ok' as const, detail: '200 OK' }
      : snapshot?.ready.kind === 'fail_closed'
        ? { label: 'Fail-Closed (غیرآماده)', tone: 'warn' as const, detail: '503' }
        : snapshot?.ready.kind === 'unavailable'
          ? { label: 'API در دسترس نیست', tone: 'error' as const, detail: snapshot.ready.code }
          : { label: 'نامشخص', tone: 'muted' as const, detail: undefined };

  const mt5Data =
    snapshot?.mt5Status.kind === 'ok' || snapshot?.mt5Status.kind === 'fail_closed'
      ? snapshot.mt5Status.data
      : null;
  const mt5Readiness = getReadinessLabel(mt5Data?.readiness_state);
  const sourceLabel = mt5Data?.source_status
    ? DATA_SOURCE_LABELS[mt5Data.source_status]
    : { fa: 'نامشخص', tone: 'muted' as const };

  const brokerProfileData =
    snapshot?.brokerProfile.kind === 'ok' || snapshot?.brokerProfile.kind === 'fail_closed'
      ? snapshot.brokerProfile.data?.profile
      : undefined;

  const liveGateB =
    snapshot?.gateB.kind === 'ok' && snapshot.gateB.data.matrix
      ? snapshot.gateB.data.matrix
      : null;
  const gateB = liveGateB ?? OFFLINE_GATE_B_MATRIX;
  const gateBDecisionMeta = GATE_B_STATUS_LABELS[gateB.overall_decision];

  const isSimulated = mt5Data?.source_status === 'SIMULATED';

  const qualData =
    snapshot?.qualification.kind === 'ok' && snapshot.qualification.data.report
      ? snapshot.qualification.data.report
      : null;

  return (
    <div className="space-y-6">
      {/* Honest API availability banner when backend is unreachable */}
      {!apiReachable && (
        <div
          role="status"
          className="flex flex-col gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="text-xs leading-relaxed text-amber-950">
              <div className="font-semibold">
                API بک‌اند در دسترس نیست ({snapshot?.baseUrl ?? 'http://127.0.0.1:8000'})
              </div>
              <p className="mt-0.5 text-amber-900">
                هیچ داده ساختگی یا قیمت شبیه‌سازی‌شده‌ای نمایش داده نمی‌شود. برای مشاهده وضعیت واقعی، سرور محلی فقط‌خواندنی FastAPI را روی ویندوز اجرا کنید و دکمه «بازخوانی» را بزنید.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-950 hover:bg-amber-100 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>تلاش مجدد</span>
          </button>
        </div>
      )}

      {/* Primary KPI row (flat single-elevation hairline cards, zero fake percentages) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">سلامت API محلی</div>
          <div className="mt-2">
            <StatusLabel
              label={readyState.label}
              tone={readyState.tone}
              monoDetail={readyState.detail}
            />
          </div>
          <div className="mt-2 text-[11px] text-slate-500">
            آخرین بررسی:{' '}
            <span dir="ltr" className="font-mono tabular-nums">
              {formatPersianDateTime(snapshot?.lastRefreshUtc)}
            </span>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">اتصال فقط‌خواندنی MT5</div>
          <div className="mt-2">
            <StatusLabel
              label={apiReachable ? mt5Readiness.fa : 'API در دسترس نیست'}
              tone={apiReachable ? mt5Readiness.tone : 'error'}
              monoDetail={apiReachable ? mt5Data?.readiness_state : undefined}
            />
          </div>
          <div className="mt-2 text-[11px] text-slate-500">
            منبع داده: <span className="font-medium text-slate-700">{apiReachable ? sourceLabel.fa : 'ناموجود'}</span>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">بروکر هدف / وضعیت پروفایل</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span dir="ltr" className="font-mono text-base font-bold text-slate-900">
              {brokerProfileData?.broker_company ?? 'IFC Markets'}
            </span>
            <span className="text-[11px] text-slate-500">
              {brokerProfileData
                ? brokerProfileData.is_complete
                  ? 'کامل'
                  : 'ناقص'
                : 'NOT_CONFIGURED'}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-slate-500">
            اتصال واقعی IFC Markets:{' '}
            <span className="font-medium text-slate-700">
              {brokerProfileData && !isSimulated && mt5Data?.mt5_real_runtime_verified
                ? 'تأیید شده'
                : 'تأیید نشده'}
            </span>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">تصمیم فعلی Gate B</div>
          <div className="mt-2">
            <StatusLabel
              label={gateBDecisionMeta.fa}
              tone={gateBDecisionMeta.tone}
            />
          </div>
          <div className="mt-2 text-[11px] text-slate-500">
            <span dir="ltr" className="font-mono tabular-nums">
              {gateB.counts.PASS} PASS · {gateB.counts.WARN} WARN · {gateB.counts.NOT_VERIFIED} NOT_VERIFIED ·{' '}
              {gateB.counts.BLOCKED} BLOCKED
            </span>
          </div>
        </div>
      </div>

      {/* Middle 2-column summary */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-7">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">خلاصه وضعیت زیرساخت فاز ۲</h2>
            <span dir="ltr" className="font-mono text-[11px] text-slate-500">
              Phase 2 Operational · NOT Phase 6
            </span>
          </div>

          <dl className="mt-4 divide-y divide-slate-100 text-xs">
            <div className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-slate-600">فاز فعال پروژه</dt>
              <dd className="font-medium text-slate-900">فاز ۲ (یکپارچه‌سازی فقط‌خواندنی MT5)</dd>
            </div>
            <div className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-slate-600">سلامت پایه (`GET /health`)</dt>
              <dd>
                <StatusLabel
                  label={snapshot?.health.kind === 'ok' ? 'فعال' : 'ناموفق / ناموجود'}
                  tone={snapshot?.health.kind === 'ok' ? 'ok' : 'error'}
                  monoDetail={
                    snapshot?.health.kind === 'ok'
                      ? snapshot.health.data.service
                      : snapshot?.health.code
                  }
                />
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-slate-600">وضعیت پایگاه داده (`GET /ready`)</dt>
              <dd dir="ltr" className="font-mono text-slate-800">
                {snapshot?.ready.kind === 'ok' || snapshot?.ready.kind === 'fail_closed'
                  ? snapshot.ready.data?.database ?? 'نامشخص'
                  : 'ناموجود'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-slate-600">تأیید واقعی Runtime روی ویندوز</dt>
              <dd>
                <StatusLabel
                  label={
                    mt5Data?.mt5_real_runtime_verified
                      ? 'تأیید شده'
                      : 'تأیید نشده (نیازمند سیستم ویندوز مالک)'
                  }
                  tone={mt5Data?.mt5_real_runtime_verified ? 'ok' : 'warn'}
                />
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-slate-600">آخرین گزارش ارزیابی (`qualification_report`)</dt>
              <dd>
                {qualData ? (
                  <span dir="ltr" className="font-mono text-slate-900">
                    {String(qualData.overall_status ?? 'ثبت شده')} ·{' '}
                    {snapshot?.qualification.kind === 'ok'
                      ? snapshot.qualification.data.report_filename
                      : ''}
                  </span>
                ) : (
                  <StatusLabel label="گزارشی موجود نیست" tone="muted" monoDetail="503" />
                )}
              </dd>
            </div>
          </dl>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 lg:col-span-5">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">موانع باقی‌مانده تا Gate B</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              {liveGateB
                ? 'دریافت‌شده از API محلی (GET /v1/qualification/gate-b)'
                : 'منبع نمایش فعلی: سند مرجع محلی (API در دسترس نیست)'}
            </p>
          </div>
          <ul className="mt-3 space-y-2.5 text-xs text-slate-700">
            <li className="flex items-start gap-2">
              <span dir="ltr" className="font-mono text-[11px] font-semibold text-amber-700">
                GB-W01..05
              </span>
              <span>اجرای واقعی اسکریپت‌های PowerShell 5.1، بررسی DPAPI و همگام‌سازی زمان روی ویندوز.</span>
            </li>
            <li className="flex items-start gap-2">
              <span dir="ltr" className="font-mono text-[11px] font-semibold text-amber-700">
                GB-W06..07
              </span>
              <span>کامپایل MQL5 در MetaEditor و آزمون زنده TCP/HMAC برای پروتکل <span dir="ltr" className="font-mono">IFC-07</span>.</span>
            </li>
            <li className="flex items-start gap-2">
              <span dir="ltr" className="font-mono text-[11px] font-semibold text-red-700">
                GB-F01..06
              </span>
              <span>بررسی تازگی مظنه بازار باز در حساب دمو <span dir="ltr" className="font-mono">IFC Markets</span> (<span dir="ltr" className="font-mono">IFCMarkets-Demo</span>) — آخرین وضعیت <span dir="ltr" className="font-mono">STALE</span>.</span>
            </li>
            <li className="flex items-start gap-2">
              <span dir="ltr" className="font-mono text-[11px] font-semibold text-red-700">
                GB-O03
              </span>
              <span>تولید و بررسی گزارش نهایی <span dir="ltr" className="font-mono">qualification_report_*.json</span> (ماسک‌شده).</span>
            </li>
          </ul>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onNavigate('gate-b')}
              className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              مشاهده ماتریس کامل Gate B
            </button>
            <button
              type="button"
              onClick={() => onNavigate('qualification')}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
            >
              گزارش ارزیابی
            </button>
          </div>
        </div>
      </div>

      {/* Explicit scope note */}
      <div className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
        این رابط کاربری، <strong className="font-semibold text-slate-900">داشبورد عملیاتی فاز ۲</strong> برای پایش فقط‌خواندنی و بررسی آمادگی Gate B است و جایگزین رابط کاربری نهایی فاز ۶ یا موتور معاملاتی نیست. ابزارهای طراحی فاز ۱ همچنان از بخش «ابزار طراحی فاز ۱» در منوی کناری در دسترس هستند.
      </div>
    </div>
  );
}
