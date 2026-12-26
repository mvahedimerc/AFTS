import { AlertTriangle } from 'lucide-react';
import { isLoopbackUrl } from '../../lib/aftsApiClient';
import type { DashboardSnapshot } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface SecuritySectionProps {
  baseUrl: string;
  snapshot: DashboardSnapshot | null;
}

export function SecuritySection({ baseUrl, snapshot }: SecuritySectionProps) {
  const loopback = isLoopbackUrl(baseUrl);

  const mt5Data =
    snapshot?.mt5Status.kind === 'ok' || snapshot?.mt5Status.kind === 'fail_closed'
      ? snapshot.mt5Status.data
      : null;
  const profileRes = snapshot?.brokerProfile;
  const isBindingMismatch =
    profileRes?.kind === 'fail_closed' && profileRes.code === 'PROFILE_BINDING_MISMATCH';

  const safetyRows = [
    {
      flagName: 'TRADING_AUTHORIZED',
      expectedValue: 'false',
      observedValue: String(mt5Data?.trading_authorized ?? false),
      isCompliant: mt5Data?.trading_authorized !== true,
    },
    {
      flagName: 'EXECUTION_ENABLED',
      expectedValue: 'false',
      observedValue: String(mt5Data?.execution_enabled ?? false),
      isCompliant: mt5Data?.execution_enabled !== true,
    },
    {
      flagName: 'PHASE_4_EXECUTION',
      expectedValue: 'NOT_AUTHORIZED',
      observedValue: mt5Data?.phase_4_execution ?? 'NOT_AUTHORIZED',
      isCompliant: !mt5Data?.phase_4_execution || mt5Data.phase_4_execution === 'NOT_AUTHORIZED',
    },
    {
      flagName: 'DEMO_ORDER_PERMISSION',
      expectedValue: 'false',
      observedValue: String(mt5Data?.demo_order_permission ?? false),
      isCompliant: mt5Data?.demo_order_permission !== true,
    },
    {
      flagName: 'LIVE_ORDER_PERMISSION',
      expectedValue: 'false',
      observedValue: String(mt5Data?.live_order_permission ?? false),
      isCompliant: mt5Data?.live_order_permission !== true,
    },
  ];

  return (
    <div className="space-y-6">
      {!loopback && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <p>
            <strong>هشدار امنیتی Loopback:</strong> آدرس پایه API روی آدرس غیرمحلی (
            <span dir="ltr" className="font-mono">{baseUrl}</span>) تنظیم شده است. API فقط‌خواندنی فاز ۲ باید صرفاً روی{' '}
            <span dir="ltr" className="font-mono">127.0.0.1</span> اجرا شود.
          </p>
        </div>
      )}

      {/* Safety Invariants Table */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-sm font-semibold text-slate-900">قیود ایمنی و مجوزهای اجرا (Immutable)</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            هیچ دکمه یا مسیر HTTP برای ارسال، تغییر، لغو یا بستن سفارش در داشبورد و API وجود ندارد.
          </p>
        </div>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-right text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2 font-semibold">پرچم امنیتی</th>
                <th className="px-3 py-2 font-semibold">مقدار مجاز</th>
                <th className="px-3 py-2 font-semibold">مقدار مشاهده‌شده</th>
                <th className="px-3 py-2 font-semibold">وضعیت</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {safetyRows.map((row) => (
                <tr key={row.flagName}>
                  <td dir="ltr" className="px-3 py-2.5 font-mono font-medium text-slate-900">
                    {row.flagName}
                  </td>
                  <td dir="ltr" className="px-3 py-2.5 font-mono text-slate-600">
                    {row.expectedValue}
                  </td>
                  <td dir="ltr" className="px-3 py-2.5 font-mono text-slate-900">
                    {row.observedValue}
                  </td>
                  <td className="px-3 py-2.5">
                    <StatusLabel
                      label={row.isCompliant ? 'ایمن (منطبق)' : 'نقض سیاست!'}
                      tone={row.isCompliant ? 'ok' : 'error'}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Honest IFC-07 & Runtime Security Posture */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-sm font-semibold text-slate-900">وضعیت پروتکل IFC-07، احراز هویت و Binding</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            تمایز صریح میان تأیید کد/قرارداد و اجرای زنده روی ماشین ویندوز
          </p>
        </div>

        <dl className="mt-4 divide-y divide-slate-100 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">اتصال فقط‌خواندنی Loopback (`127.0.0.1`)</dt>
            <dd>
              <StatusLabel
                label={loopback ? 'آدرس روی Loopback است' : 'خارج از Loopback!'}
                tone={loopback ? 'ok' : 'warn'}
                monoDetail={baseUrl}
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">پروتکل <span dir="ltr" className="font-mono">IFC-07</span> (کد و قرارداد Python/MQL5)</dt>
            <dd>
              <StatusLabel label="در سطح کد و تست واحد تأیید شده" tone="ok" monoDetail="GB-C04/C05/C10" />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">نشست زنده <span dir="ltr" className="font-mono">IFC-07</span> / HMAC / Replay روی MT5</dt>
            <dd>
              <StatusLabel
                label="تأییدنشده (نیازمند MetaEditor و ویندوز)"
                tone="warn"
                monoDetail="NOT_VERIFIED"
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">وضعیت Binding حساب / سرور / ترمینال</dt>
            <dd>
              <StatusLabel
                label={
                  isBindingMismatch
                    ? 'عدم تطابق Binding!'
                    : profileRes?.kind === 'ok'
                      ? 'منطبق'
                      : 'تأییدنشده / NOT_CONFIGURED'
                }
                tone={
                  isBindingMismatch
                    ? 'error'
                    : profileRes?.kind === 'ok'
                      ? 'ok'
                      : 'muted'
                }
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">حفاظت اسرار و DPAPI روی ویندوز</dt>
            <dd>
              <StatusLabel
                label="تست fail-closed در کد قبول · تست واقعی ویندوز تأییدنشده"
                tone="warn"
                monoDetail="GB-W03"
              />
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <dt className="text-slate-700">مسیرهای HTTP این داشبورد</dt>
            <dd>
              <StatusLabel label="صرفاً GET فقط‌خواندنی" tone="ok" monoDetail="Zero Mutations" />
            </dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
