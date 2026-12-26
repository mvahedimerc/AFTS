import {
  SAMPLE_CORRELATION,
  SAMPLE_COST_BREAKDOWN,
  SAMPLE_CURRENCY_EXPOSURE,
  SAMPLE_REJECTIONS,
  SAMPLE_RISK_BUDGETS,
} from '../syntheticData';
import type { RejectionEventSample } from '../types';
import {
  CorrelationMatrix,
  HorizontalBarChart,
  StackedCostChart,
} from '../components/Charts';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import {
  ChartCard,
  CopyableTechnicalValue,
  GlassCard,
} from '../components/Primitives';

const REJECTION_COLS: DataTableColumn<RejectionEventSample>[] = [
  {
    id: 'code',
    headerFa: 'کد رد',
    sortable: true,
    sortValue: (r) => r.code,
    render: (r) => <bdi dir="ltr" className="font-mono font-semibold">{r.code}</bdi>,
  },
  {
    id: 'symbol',
    headerFa: 'نماد',
    sortable: true,
    sortValue: (r) => r.symbol,
    render: (r) => <bdi dir="ltr" className="font-mono">{r.symbol}</bdi>,
  },
  {
    id: 'severity',
    headerFa: 'شدت',
    sortable: true,
    sortValue: (r) => r.severity,
    render: (r) => (
      <span
        className="font-mono text-[11px] font-semibold"
        style={{
          color:
            r.severity === 'HIGH'
              ? 'var(--dl-error)'
              : r.severity === 'MEDIUM'
                ? 'var(--dl-warn)'
                : 'var(--dl-info)',
        }}
      >
        {r.severity}
      </span>
    ),
  },
  {
    id: 'reason',
    headerFa: 'شرح فارسی',
    render: (r) => <span>{r.explanationFa}</span>,
  },
  {
    id: 'digest',
    headerFa: 'Evaluation Digest',
    render: (r) => <CopyableTechnicalValue value={r.digestSha256} label="digest" />,
  },
  {
    id: 'time',
    headerFa: 'زمان (UTC)',
    align: 'end',
    sortable: true,
    sortValue: (r) => r.timestampUtc,
    render: (r) => <bdi dir="ltr" className="font-mono text-[11px]">{r.timestampUtc}</bdi>,
  },
];

export function RiskView() {
  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          مدیریت ریسک و بودجه سرمایه (Risk Authority Preview)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          هیچ‌یک از آستانه‌های زیر سیاست واقعی نیستند · رزرو اتمی و P7 متصل به دیتابیس در فاز ۳ اجرا می‌شود
        </p>
      </div>

      {/* Bullet bars */}
      <GlassCard solid>
        <h3 className="border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          مصرف بودجه ریسک و نواحی آستانه (نمونه نمایشی)
        </h3>
        <div className="mt-4 grid grid-cols-1 gap-5 md:grid-cols-2">
          {SAMPLE_RISK_BUDGETS.map((rb) => (
            <div key={rb.id} className="space-y-1.5">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-medium" style={{ color: 'var(--dl-text-primary)' }}>
                  {rb.labelFa}
                </span>
                <bdi dir="ltr" className="font-mono tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
                  {rb.displayValue}
                </bdi>
              </div>
              <div className="relative h-2.5 w-full overflow-hidden rounded-full" style={{ backgroundColor: 'var(--dl-surface-inset)' }}>
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${rb.usedPct}%`,
                    backgroundColor: rb.usedPct >= rb.thresholdPct ? 'var(--dl-warn)' : 'var(--dl-accent)',
                  }}
                />
                <div
                  aria-hidden="true"
                  className="absolute top-0 h-full w-0.5"
                  style={{ insetInlineStart: `${rb.thresholdPct}%`, backgroundColor: 'var(--dl-error)' }}
                />
              </div>
              <div className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                {rb.noteFa}
              </div>
            </div>
          ))}
        </div>
      </GlassCard>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard titleFa="مواجهه ارزی (Currency Exposure)" unit="USD (نمونه)">
          <HorizontalBarChart
            items={SAMPLE_CURRENCY_EXPOSURE.map((c) => ({
              label: c.currency,
              pct: c.pct,
              valueLabel: c.valueLabel,
            }))}
          />
        </ChartCard>

        <ChartCard titleFa="ماتریس همبستگی نمونه (Correlation Matrix)">
          <CorrelationMatrix
            symbols={SAMPLE_CORRELATION.symbols}
            matrix={SAMPLE_CORRELATION.matrix}
          />
        </ChartCard>
      </div>

      <ChartCard titleFa="تفکیک ۸ مؤلفه هزینه نمونه (Zero Double-Count Preview)" unit="USD / Lot (نمونه)">
        <StackedCostChart items={SAMPLE_COST_BREAKDOWN} />
      </ChartCard>

      <GlassCard>
        <div className="mb-3">
          <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
            تاریخچه نمونه دلایل رد ریسک (Rejection Explorer)
          </h3>
          <p className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
            قابل جستجو، مرتب‌سازی، انتخاب ستون و کپی SHA-256
          </p>
        </div>
        <DataTable
          rows={SAMPLE_REJECTIONS}
          columns={REJECTION_COLS}
          searchPlaceholder="جستجوی کد رد، نماد یا شرح..."
          searchText={(r) => `${r.code} ${r.symbol} ${r.explanationFa} ${r.category}`}
          pageSize={4}
        />
      </GlassCard>
    </div>
  );
}
