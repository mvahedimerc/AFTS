import { ShieldAlert, ShieldCheck } from 'lucide-react';
import type { DashboardSnapshot } from '../../types/aftsApi';

interface SafetyBarProps {
  snapshot: DashboardSnapshot | null;
}

interface SafetyFlagItem {
  flagName: string;
  displayValue: string;
  violated: boolean;
}

export function SafetyBar({ snapshot }: SafetyBarProps) {
  const violations: string[] = [];
  if (snapshot) {
    for (const result of [
      snapshot.mt5Status,
      snapshot.terminal,
      snapshot.account,
      snapshot.symbols,
      snapshot.brokerProfile,
      snapshot.positions,
      snapshot.orders,
      snapshot.qualification,
      snapshot.gateB,
    ]) {
      if ((result.kind === 'ok' || result.kind === 'fail_closed') && result.safetyViolation) {
        violations.push(result.safetyViolation);
      }
    }
  }

  const hasViolation = violations.length > 0;
  const mt5Data =
    snapshot?.mt5Status.kind === 'ok' || snapshot?.mt5Status.kind === 'fail_closed'
      ? snapshot.mt5Status.data
      : null;

  const flags: SafetyFlagItem[] = [
    {
      flagName: 'TRADING_AUTHORIZED',
      displayValue: String(mt5Data?.trading_authorized ?? false),
      violated: mt5Data?.trading_authorized === true,
    },
    {
      flagName: 'EXECUTION_ENABLED',
      displayValue: String(mt5Data?.execution_enabled ?? false),
      violated: mt5Data?.execution_enabled === true,
    },
    {
      flagName: 'PHASE_4_EXECUTION',
      displayValue: mt5Data?.phase_4_execution ?? 'NOT_AUTHORIZED',
      violated:
        mt5Data?.phase_4_execution !== undefined &&
        mt5Data.phase_4_execution !== 'NOT_AUTHORIZED',
    },
    {
      flagName: 'DEMO_ORDER_PERMISSION',
      displayValue: String(mt5Data?.demo_order_permission ?? false),
      violated: mt5Data?.demo_order_permission === true,
    },
    {
      flagName: 'LIVE_ORDER_PERMISSION',
      displayValue: String(mt5Data?.live_order_permission ?? false),
      violated: mt5Data?.live_order_permission === true,
    },
  ];

  return (
    <section
      aria-label="قیود ایمنی تغییرناپذیر فاز ۲"
      className={`border-b px-4 py-2.5 sm:px-6 ${
        hasViolation
          ? 'border-red-300 bg-red-50 text-red-900'
          : 'border-slate-200 bg-white text-slate-800'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex items-center gap-2 text-xs font-semibold">
          {hasViolation ? (
            <ShieldAlert className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
          ) : (
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          )}
          <span>
            {hasViolation
              ? 'هشدار حیاتی: نقض قید ایمنی شناسایی شد — عملیات متوقف است'
              : 'حالت فقط‌خواندنی (READ_ONLY) · بدون مجوز ارسال، ویرایش یا بستن سفارش'}
          </span>
        </div>

        <div
          dir="ltr"
          className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] tabular-nums"
        >
          {flags.map((f, idx) => (
            <span key={f.flagName} className="inline-flex items-center gap-1">
              <span className="text-slate-500">{f.flagName}=</span>
              <span
                className={
                  f.violated ? 'font-bold text-red-700' : 'font-semibold text-slate-900'
                }
              >
                {f.displayValue}
              </span>
              {idx < flags.length - 1 && (
                <span className="ms-2 text-slate-300" aria-hidden="true">
                  ·
                </span>
              )}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
