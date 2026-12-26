import {
  DATA_SOURCE_LABELS,
  formatPersianDateTime,
  FRESHNESS_LABELS,
  getReadinessLabel,
  VALIDITY_LABELS,
} from '../../lib/formatters';
import type { DashboardSnapshot } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface Mt5ConnectionSectionProps {
  snapshot: DashboardSnapshot | null;
}

export function Mt5ConnectionSection({ snapshot }: Mt5ConnectionSectionProps) {
  const statusRes = snapshot?.mt5Status;
  const termRes = snapshot?.terminal;
  const terminal = termRes?.kind === 'ok' ? termRes.data.data ?? null : null;
  const env = terminal?.envelope;

  const statusData =
    statusRes?.kind === 'ok' || statusRes?.kind === 'fail_closed' ? statusRes.data : null;
  const readiness = getReadinessLabel(statusData?.readiness_state);
  const srcMeta = statusData?.source_status
    ? DATA_SOURCE_LABELS[statusData.source_status]
    : { fa: 'نامشخص', tone: 'muted' as const };

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">وضعیت اتصال فقط‌خواندنی MT5</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              منبع: <span dir="ltr" className="font-mono">GET /v1/mt5/status</span> و{' '}
              <span dir="ltr" className="font-mono">GET /v1/mt5/terminal</span>
            </p>
          </div>
          {statusRes?.kind === 'unavailable' ? (
            <StatusLabel label="API در دسترس نیست" tone="error" monoDetail={statusRes.code} />
          ) : (
            <StatusLabel
              label={readiness.fa}
              tone={readiness.tone}
              monoDetail={statusData?.readiness_state}
            />
          )}
        </div>

        <dl className="mt-4 divide-y divide-slate-100 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-600">منبع داده (Provenance)</dt>
            <dd>
              <StatusLabel
                label={srcMeta.fa}
                tone={srcMeta.tone}
                monoDetail={statusData?.source_status}
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-600">تأیید واقعی Runtime روی Windows</dt>
            <dd>
              <StatusLabel
                label={statusData?.mt5_real_runtime_verified ? 'تأیید شده' : 'تأیید نشده'}
                tone={statusData?.mt5_real_runtime_verified ? 'ok' : 'warn'}
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-600">جزئیات وضعیت (Fail-Closed)</dt>
            <dd className="text-slate-800">
              {statusRes?.kind === 'unavailable'
                ? statusRes.message
                : statusData?.detail ?? 'جزئیات اضافی گزارش نشده است.'}
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-600">تعداد پوزیشن‌ها / سفارش‌های فعال (فقط‌خواندنی)</dt>
            <dd dir="ltr" className="font-mono text-slate-900">
              {snapshot?.positions.kind === 'ok'
                ? `${snapshot.positions.data.count ?? 0} positions`
                : 'ناموجود'}{' '}
              ·{' '}
              {snapshot?.orders.kind === 'ok'
                ? `${snapshot.orders.data.count ?? 0} orders`
                : 'ناموجود'}
            </dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <h3 className="border-b border-slate-100 pb-3 text-sm font-semibold text-slate-900">
          مشخصات ترمینال MetaTrader 5
        </h3>

        {!terminal ? (
          <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
            {termRes?.kind === 'fail_closed' ? (
              <div className="space-y-1">
                <StatusLabel
                  label={getReadinessLabel(termRes.readinessState).fa}
                  tone={getReadinessLabel(termRes.readinessState).tone}
                  monoDetail={termRes.code}
                />
                <p className="text-slate-600">{termRes.message}</p>
              </div>
            ) : termRes?.kind === 'unavailable' ? (
              <p>{termRes.message}</p>
            ) : (
              <p>داده ترمینال هنوز از بک‌اند دریافت نشده است.</p>
            )}
          </div>
        ) : (
          <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-3 text-xs md:grid-cols-2">
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">شناسه ترمینال</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {env?.terminal_id ?? 'نامشخص'}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">شرکت / سرور</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {terminal.company ?? 'نامشخص'} · {env?.broker_server ?? 'نامشخص'}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">نسخه / Build</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {terminal.version_text ?? 'نامشخص'} ({terminal.build ?? '—'})
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">وضعیت اتصال و تازگی داده</dt>
              <dd className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
                <StatusLabel
                  label={terminal.connected ? 'متصل' : 'قطع'}
                  tone={terminal.connected ? 'ok' : 'error'}
                />
                {env?.freshness && (
                  <StatusLabel
                    label={FRESHNESS_LABELS[env.freshness].fa}
                    tone={FRESHNESS_LABELS[env.freshness].tone}
                  />
                )}
                {env?.validity && (
                  <StatusLabel
                    label={VALIDITY_LABELS[env.validity].fa}
                    tone={VALIDITY_LABELS[env.validity].tone}
                  />
                )}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Algo Trading در ترمینال (مشاهده‌شده)</dt>
              <dd className="mt-1">
                <StatusLabel
                  label={
                    terminal.trade_allowed_flag_observed === false
                      ? 'خاموش (ایمن)'
                      : terminal.trade_allowed_flag_observed === true
                        ? 'روشن — توصیه می‌شود خاموش شود'
                        : 'نامشخص'
                  }
                  tone={
                    terminal.trade_allowed_flag_observed === false
                      ? 'ok'
                      : terminal.trade_allowed_flag_observed === true
                        ? 'warn'
                        : 'muted'
                  }
                />
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">زمان واکشی (UTC)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {formatPersianDateTime(env?.retrieved_at_utc)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2 md:col-span-2">
              <dt className="text-slate-500">مسیر نصب و پوشه داده</dt>
              <dd dir="ltr" className="mt-0.5 break-all font-mono text-[11px] text-slate-700">
                {terminal.terminal_path ?? 'NOT_CONFIGURED'} · {terminal.data_path ?? 'NOT_CONFIGURED'}
              </dd>
            </div>
          </dl>
        )}
      </div>
    </div>
  );
}
