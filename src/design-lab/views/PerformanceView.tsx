import { useState } from 'react';
import {
  SAMPLE_EQUITY_SERIES,
  SAMPLE_MONTHLY_HEATMAP,
  SAMPLE_RETURN_DISTRIBUTION,
} from '../syntheticData';
import {
  EquityDrawdownChart,
  HistogramChart,
  MonthlyHeatmapChart,
} from '../components/Charts';
import { ChartCard, GlassCard } from '../components/Primitives';

export function PerformanceView() {
  const [chartMode, setChartMode] = useState<'equity' | 'strategies'>('equity');

  const sampleMetrics = [
    { label: 'بازده نمونه دوره', value: '+2.43%', note: 'غیرواقعی · صرفاً مثال بصری' },
    { label: 'حداکثر افت نمونه', value: '-0.98%', note: 'حفظ شفافیت افت سرمایه' },
    { label: 'نسبت بازده به ریسک (نمونه)', value: '1.42', note: 'بدون پشتوانه واقعی' },
    { label: 'نسبت برد نمونه', value: '54.0%', note: 'فاز ۵ هنوز آغاز نشده' },
  ];

  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          داشبورد هوش عملکرد (Performance Intelligence)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          در حال طراحی (فاز ۶ / P10) — تمامی ارقام و منحنی‌ها نمونه و غیرواقعی هستند
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {sampleMetrics.map((m) => (
          <GlassCard key={m.label} hover>
            <div className="text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
              {m.label}
            </div>
            <bdi
              dir="ltr"
              className="mt-2 block font-mono text-2xl font-semibold tabular-nums"
              style={{ color: 'var(--dl-text-primary)' }}
            >
              {m.value}
            </bdi>
            <div className="mt-1 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
              {m.note}
            </div>
          </GlassCard>
        ))}
      </div>

      <ChartCard
        titleFa={
          chartMode === 'equity'
            ? 'منحنی اکوئیتی، موجودی و افت سرمایه (Equity & Drawdown)'
            : 'مقایسه چندسری استراتژی‌های نمونه (مقیاس شاخص 100)'
        }
        unit={chartMode === 'equity' ? 'USD' : 'INDEX'}
        timeRange="90D (نمونه)"
        controls={
          <div className="inline-flex gap-1 rounded-lg border p-0.5" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
            <button
              type="button"
              onClick={() => setChartMode('equity')}
              aria-pressed={chartMode === 'equity'}
              className="rounded-md px-3 py-1 text-xs font-medium"
              style={{
                backgroundColor: chartMode === 'equity' ? 'var(--dl-accent)' : 'transparent',
                color: chartMode === 'equity' ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
              }}
            >
              منحنی حساب
            </button>
            <button
              type="button"
              onClick={() => setChartMode('strategies')}
              aria-pressed={chartMode === 'strategies'}
              className="rounded-md px-3 py-1 text-xs font-medium"
              style={{
                backgroundColor: chartMode === 'strategies' ? 'var(--dl-accent)' : 'transparent',
                color: chartMode === 'strategies' ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
              }}
            >
              مقایسه استراتژی
            </button>
          </div>
        }
      >
        <EquityDrawdownChart data={SAMPLE_EQUITY_SERIES} showStrategies={chartMode === 'strategies'} />
      </ChartCard>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard titleFa="نقشه حرارتی عملکرد ماهانه (Calendar Heatmap)" unit="%">
          <MonthlyHeatmapChart months={SAMPLE_MONTHLY_HEATMAP} />
        </ChartCard>

        <ChartCard titleFa="توزیع بازده‌های نمونه (Return Distribution)" unit="Trades (نمونه)">
          <HistogramChart buckets={SAMPLE_RETURN_DISTRIBUTION} />
        </ChartCard>
      </div>
    </div>
  );
}
