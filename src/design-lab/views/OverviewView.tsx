import { useMemo, useState } from 'react';
import {
  SAMPLE_EQUITY_SERIES,
  SAMPLE_KPI_CARDS,
  SAMPLE_MARKET_ROWS,
  SAMPLE_RISK_BUDGETS,
  SAMPLE_SUBSYSTEMS,
} from '../syntheticData';
import type { DesignLabDensity, TimeRangeId, ViewDemoState } from '../types';
import { EquityDrawdownChart } from '../components/Charts';
import {
  ChartCard,
  DataFreshnessIndicator,
  EmptyState,
  ErrorState,
  GlassCard,
  KPIStatCard,
  LoadingSkeleton,
  StatusBadge,
} from '../components/Primitives';

const RANGE_SLICE: Record<TimeRangeId, number> = {
  '7D': 4,
  '30D': 7,
  '90D': 11,
  YTD: 14,
};

export function OverviewView({
  density,
  onNavigate,
}: {
  density: DesignLabDensity;
  onNavigate: (view: 'risk' | 'market' | 'system' | 'performance') => void;
}) {
  const [range, setRange] = useState<TimeRangeId>('YTD');
  const [demoState, setDemoState] = useState<ViewDemoState>('populated');

  const chartData = useMemo(() => {
    const count = RANGE_SLICE[range];
    return SAMPLE_EQUITY_SERIES.slice(-count);
  }, [range]);

  const compact = density === 'compact';

  return (
    <div className="dl-view-enter space-y-6">
      {/* Subtle view toolbar: interactive state switcher (no dead controls) */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
            مرکز فرماندهی مالی (نمای کلی)
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            پیش‌نمایش تعاملی معماری رابط کاربری با داده‌های نمونه و غیرواقعی
          </p>
        </div>

        <div
          role="group"
          aria-label="حالت نمایشی داده‌های کارت‌ها"
          className="inline-flex items-center gap-1 rounded-lg border p-1"
          style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}
        >
          {(
            [
              { id: 'populated', label: 'داده نمونه' },
              { id: 'loading', label: 'بارگذاری' },
              { id: 'empty', label: 'خالی' },
              { id: 'error', label: 'خطا' },
            ] as const
          ).map((st) => {
            const active = demoState === st.id;
            return (
              <button
                key={st.id}
                type="button"
                onClick={() => setDemoState(st.id)}
                aria-pressed={active}
                className="rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors"
                style={{
                  backgroundColor: active ? 'var(--dl-accent)' : 'transparent',
                  color: active ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
                }}
              >
                {st.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* 8 Executive Summary KPI Cards */}
      {demoState === 'loading' ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <GlassCard key={i}>
              <LoadingSkeleton rows={2} />
            </GlassCard>
          ))}
        </div>
      ) : demoState === 'empty' ? (
        <GlassCard>
          <EmptyState
            titleFa="هیچ شاخص مالی برای نمایش انتخاب نشده است"
            descriptionFa="این حالت خالی برای آزمون تجربه کاربری در غیاب داده حساب طراحی شده است."
            actionLabel="بازگرداندن داده‌های نمونه"
            onAction={() => setDemoState('populated')}
          />
        </GlassCard>
      ) : demoState === 'error' ? (
        <ErrorState
          titleFa="خطای نمایشی در دریافت خلاصه حساب"
          detailFa="در وضعیت واقعی، هنگام خطای بک‌اند یا PolicyGuard هیچ مقدار فرضی جایگزین نمی‌شود."
          onRetry={() => setDemoState('populated')}
        />
      ) : (
        <div className={`grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 ${compact ? 'gap-3' : 'gap-4'}`}>
          {SAMPLE_KPI_CARDS.map((card) => (
            <KPIStatCard key={card.id} item={card} compact={compact} />
          ))}
        </div>
      )}

      {/* Performance Curve + Risk Overview */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <ChartCard
            titleFa="منحنی عملکرد نمونه و افت سرمایه (Equity / Balance / Drawdown)"
            subtitleFa="بدون ادعای سودآوری تاریخی یا آینده"
            unit="USD"
            timeRange={range}
            controls={
              <div className="inline-flex items-center gap-1 rounded-lg border p-0.5" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
                {(['7D', '30D', '90D', 'YTD'] as TimeRangeId[]).map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setRange(r)}
                    aria-pressed={range === r}
                    className="rounded-md px-2.5 py-1 font-mono text-[11px] font-medium transition-colors"
                    style={{
                      backgroundColor: range === r ? 'var(--dl-accent)' : 'transparent',
                      color: range === r ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
                    }}
                  >
                    {r}
                  </button>
                ))}
              </div>
            }
          >
            <EquityDrawdownChart data={chartData} />
            <div className="mt-3 flex justify-end">
              <button
                type="button"
                onClick={() => onNavigate('performance')}
                className="text-xs font-medium underline-offset-4 hover:underline"
                style={{ color: 'var(--dl-accent)' }}
              >
                باز کردن داشبورد کامل عملکرد
              </button>
            </div>
          </ChartCard>
        </div>

        <div className="xl:col-span-4">
          <GlassCard solid className="flex h-full flex-col justify-between">
            <div>
              <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--dl-border)' }}>
                <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                  نمای کلی ریسک (نمونه)
                </h3>
                <span className="text-[11px]" style={{ color: 'var(--dl-warn)' }}>
                  آستانه‌ها فرضی هستند
                </span>
              </div>

              <div className="mt-4 space-y-4">
                {SAMPLE_RISK_BUDGETS.slice(0, 5).map((rb) => {
                  const toneColor =
                    rb.usedPct >= rb.thresholdPct ? 'var(--dl-warn)' : 'var(--dl-accent)';
                  return (
                    <div key={rb.id} className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span style={{ color: 'var(--dl-text-secondary)' }}>{rb.labelFa}</span>
                        <bdi dir="ltr" className="font-mono text-[11px] tabular-nums" style={{ color: 'var(--dl-text-primary)' }}>
                          {rb.displayValue}
                        </bdi>
                      </div>
                      <div className="relative h-2 w-full overflow-hidden rounded-full" style={{ backgroundColor: 'var(--dl-surface-inset)' }}>
                        <div
                          className="h-full rounded-full"
                          style={{ width: `${rb.usedPct}%`, backgroundColor: toneColor }}
                        />
                        <div
                          aria-hidden="true"
                          className="absolute top-0 h-full w-0.5 opacity-80"
                          style={{ insetInlineStart: `${rb.thresholdPct}%`, backgroundColor: 'var(--dl-error)' }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              onClick={() => onNavigate('risk')}
              className="mt-5 self-end text-xs font-medium underline-offset-4 hover:underline"
              style={{ color: 'var(--dl-accent)' }}
            >
              باز کردن مرکز مدیریت ریسک
            </button>
          </GlassCard>
        </div>
      </div>

      {/* Market Snapshot + Independent System Health */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-6">
          <GlassCard solid>
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--dl-border)' }}>
              <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                وضعیت نمونه بازار (غیرزنده)
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('market')}
                className="text-xs font-medium hover:underline"
                style={{ color: 'var(--dl-accent)' }}
              >
                مشاهده جزئیات
              </button>
            </div>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="border-b" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-muted)' }}>
                  <tr>
                    <th className="py-2 text-start font-medium">نماد</th>
                    <th className="py-2 text-end font-medium">Bid</th>
                    <th className="py-2 text-end font-medium">Ask</th>
                    <th className="py-2 text-end font-medium">اسپرد</th>
                    <th className="py-2 text-end font-medium">تازگی</th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ borderColor: 'var(--dl-border)' }}>
                  {SAMPLE_MARKET_ROWS.map((row) => (
                    <tr key={row.symbol}>
                      <td className="py-2.5 text-start font-mono font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                        <bdi dir="ltr">{row.symbol}</bdi>
                      </td>
                      <td className="py-2.5 text-end font-mono tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
                        <bdi dir="ltr">{row.bid}</bdi>
                      </td>
                      <td className="py-2.5 text-end font-mono tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
                        <bdi dir="ltr">{row.ask}</bdi>
                      </td>
                      <td className="py-2.5 text-end font-mono tabular-nums" style={{ color: 'var(--dl-text-primary)' }}>
                        <bdi dir="ltr">{row.spread}</bdi>
                      </td>
                      <td className="py-2.5 text-end">
                        <DataFreshnessIndicator status={row.freshness} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </GlassCard>
        </div>

        <div className="xl:col-span-6">
          <GlassCard solid>
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--dl-border)' }}>
              <div>
                <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                  سلامت مستقل زیرسیستم‌ها
                </h3>
                <p className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                  هرگز اتصال API به معنای سلامت کل سیستم یا مجوز معامله نیست
                </p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('system')}
                className="text-xs font-medium hover:underline"
                style={{ color: 'var(--dl-accent)' }}
              >
                عملیات سیستم
              </button>
            </div>
            <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {SAMPLE_SUBSYSTEMS.map((sub) => (
                <div
                  key={sub.id}
                  className="flex flex-col gap-1 border-b pb-2.5"
                  style={{ borderColor: 'var(--dl-border)' }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium" style={{ color: 'var(--dl-text-primary)' }}>
                      {sub.nameFa}
                    </span>
                    <StatusBadge code={sub.status} showCode={false} />
                  </div>
                  <div className="flex items-center justify-between gap-2 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                    <bdi dir="ltr" className="font-mono">{sub.technicalName}</bdi>
                    <span className="truncate">{sub.noteFa}</span>
                  </div>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
