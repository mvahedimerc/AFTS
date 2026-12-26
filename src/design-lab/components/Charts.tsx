import React, { useState } from 'react';
import type { CandlePoint, EquityPoint } from '../types';

/** Interactive Equity & Balance line chart with Drawdown area below zero, crosshair & hover tooltip. */
export function EquityDrawdownChart({
  data,
  showStrategies = false,
}: {
  data: EquityPoint[];
  showStrategies?: boolean;
}) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  if (data.length < 2) {
    return (
      <div className="py-8 text-center text-xs" style={{ color: 'var(--dl-text-muted)' }}>
        داده کافی برای رسم نمودار موجود نیست.
      </div>
    );
  }

  const w = 720;
  const hMain = 220;
  const hDd = 76;
  const padL = 54;
  const padR = 16;
  const padT = 16;
  const padB = 18;

  const values = showStrategies
    ? data.flatMap((d) => [d.strategyA, d.strategyB])
    : data.flatMap((d) => [d.equity, d.balance]);
  const minV = Math.min(...values);
  const maxV = Math.max(...values);
  const span = maxV - minV || 1;
  const yMin = minV - span * 0.12;
  const yMax = maxV + span * 0.12;
  const plotW = w - padL - padR;

  const xOf = (i: number) => padL + (i / (data.length - 1)) * plotW;
  const yOf = (v: number) => padT + ((yMax - v) / (yMax - yMin)) * (hMain - padT - padB);

  const linePath = (getter: (d: EquityPoint) => number) =>
    data.map((d, i) => `${i === 0 ? 'M' : 'L'} ${xOf(i).toFixed(1)} ${yOf(getter(d)).toFixed(1)}`).join(' ');

  const minDd = Math.min(-0.5, ...data.map((d) => d.drawdownPct));
  const yDdOf = (v: number) => 10 + ((0 - v) / (0 - minDd)) * (hDd - 26);
  const ddAreaPath = [
    `M ${xOf(0).toFixed(1)} ${yDdOf(0).toFixed(1)}`,
    ...data.map((d, i) => `L ${xOf(i).toFixed(1)} ${yDdOf(d.drawdownPct).toFixed(1)}`),
    `L ${xOf(data.length - 1).toFixed(1)} ${yDdOf(0).toFixed(1)}`,
    'Z',
  ].join(' ');

  const active = hoverIdx !== null ? data[hoverIdx] : null;
  const yTicks = [yMin, (yMin + yMax) / 2, yMax];

  const handleMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * w;
    const clamped = Math.max(padL, Math.min(w - padR, relX));
    const idx = Math.round(((clamped - padL) / plotW) * (data.length - 1));
    setHoverIdx(idx);
  };

  return (
    <div className="space-y-2">
      {/* Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5" style={{ color: 'var(--dl-text-secondary)' }}>
            <span className="h-0.5 w-4" style={{ backgroundColor: 'var(--dl-chart-equity)' }} />
            <span>{showStrategies ? 'استراتژی نمونه A (شاخص 100)' : 'اکوئیتی (Equity)'}</span>
          </span>
          <span className="inline-flex items-center gap-1.5" style={{ color: 'var(--dl-text-secondary)' }}>
            <span
              className="h-0.5 w-4 border-t border-dashed"
              style={{ borderColor: 'var(--dl-chart-balance)' }}
            />
            <span>{showStrategies ? 'استراتژی نمونه B (شاخص 100)' : 'موجودی (Balance)'}</span>
          </span>
          {!showStrategies && (
            <span className="inline-flex items-center gap-1.5" style={{ color: 'var(--dl-text-secondary)' }}>
              <span className="h-2.5 w-3 rounded-sm opacity-60" style={{ backgroundColor: 'var(--dl-chart-drawdown)' }} />
              <span>افت سرمایه (Drawdown %)</span>
            </span>
          )}
        </div>

        {active && (
          <div dir="ltr" className="font-mono text-[11px] tabular-nums" style={{ color: 'var(--dl-text-primary)' }}>
            {active.dateIso} ·{' '}
            {showStrategies ? (
              <>A: {active.strategyA.toFixed(2)} · B: {active.strategyB.toFixed(2)}</>
            ) : (
              <>Eq: {active.equity.toFixed(2)} · Bal: {active.balance.toFixed(2)} · DD: {active.drawdownPct.toFixed(2)}%</>
            )}
          </div>
        )}
      </div>

      <div className="w-full overflow-x-auto">
        <svg
          viewBox={`0 0 ${w} ${showStrategies ? hMain : hMain + hDd}`}
          className="h-auto w-full min-w-[460px] select-none"
          role="img"
          aria-label={showStrategies ? 'نمودار مقایسه استراتژی‌های نمونه' : 'نمودار منحنی اکوئیتی، موجودی و افت سرمایه نمونه'}
          onMouseMove={handleMove}
          onMouseLeave={() => setHoverIdx(null)}
        >
          {/* Horizontal gridlines + Y labels */}
          {yTicks.map((val, i) => (
            <g key={i}>
              <line
                x1={padL}
                x2={w - padR}
                y1={yOf(val)}
                y2={yOf(val)}
                stroke="var(--dl-grid-line)"
                strokeDasharray="3 4"
              />
              <text
                x={padL - 8}
                y={yOf(val) + 4}
                textAnchor="end"
                fill="var(--dl-text-muted)"
                fontSize="10"
                fontFamily="var(--dl-font-mono)"
              >
                {val.toFixed(showStrategies ? 1 : 0)}
              </text>
            </g>
          ))}

          {/* Series lines */}
          <path
            d={linePath((d) => (showStrategies ? d.strategyB : d.balance))}
            fill="none"
            stroke="var(--dl-chart-balance)"
            strokeWidth="1.75"
            strokeDasharray="4 4"
          />
          <path
            d={linePath((d) => (showStrategies ? d.strategyA : d.equity))}
            fill="none"
            stroke="var(--dl-chart-equity)"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* X-axis ticks */}
          {data.map((d, i) =>
            i % Math.max(1, Math.floor(data.length / 6)) === 0 || i === data.length - 1 ? (
              <text
                key={d.dateIso}
                x={xOf(i)}
                y={hMain - 3}
                textAnchor="middle"
                fill="var(--dl-text-muted)"
                fontSize="10"
                fontFamily="var(--dl-font-mono)"
              >
                {d.label}
              </text>
            ) : null
          )}

          {/* Drawdown sub-panel */}
          {!showStrategies && (
            <g transform={`translate(0, ${hMain})`}>
              <line x1={padL} x2={w - padR} y1={10} y2={10} stroke="var(--dl-grid-line)" />
              <path d={ddAreaPath} fill="var(--dl-error-soft)" stroke="var(--dl-chart-drawdown)" strokeWidth="1.4" />
              <text
                x={padL - 8}
                y={13}
                textAnchor="end"
                fill="var(--dl-text-muted)"
                fontSize="9"
                fontFamily="var(--dl-font-mono)"
              >
                0%
              </text>
              <text
                x={padL - 8}
                y={hDd - 14}
                textAnchor="end"
                fill="var(--dl-chart-drawdown)"
                fontSize="9"
                fontFamily="var(--dl-font-mono)"
              >
                {minDd.toFixed(2)}%
              </text>
            </g>
          )}

          {/* Crosshair */}
          {hoverIdx !== null && active && (
            <g>
              <line
                x1={xOf(hoverIdx)}
                x2={xOf(hoverIdx)}
                y1={padT}
                y2={showStrategies ? hMain - padB : hMain + hDd - 12}
                stroke="var(--dl-border-strong)"
                strokeDasharray="3 3"
              />
              <circle
                cx={xOf(hoverIdx)}
                cy={yOf(showStrategies ? active.strategyA : active.equity)}
                r="4.5"
                fill="var(--dl-chart-equity)"
                stroke="var(--dl-surface-solid)"
                strokeWidth="2"
              />
              <circle
                cx={xOf(hoverIdx)}
                cy={yOf(showStrategies ? active.strategyB : active.balance)}
                r="3.5"
                fill="var(--dl-chart-balance)"
                stroke="var(--dl-surface-solid)"
                strokeWidth="1.5"
              />
            </g>
          )}
        </svg>
      </div>
    </div>
  );
}

/** Monthly calendar performance heatmap with accessible hover/focus readout. */
export function MonthlyHeatmapChart({
  months,
}: {
  months: { month: string; pct: number | null }[];
}) {
  const [selected, setSelected] = useState<{ month: string; pct: number | null } | null>(null);
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-4 md:grid-cols-6">
        {months.map((m) => {
          const isNeg = m.pct !== null && m.pct < 0;
          const intensity = m.pct === null ? 0 : Math.min(1, Math.abs(m.pct) / 1.5);
          const bg =
            m.pct === null
              ? 'var(--dl-surface-inset)'
              : isNeg
                ? `rgba(248, 113, 113, ${(0.06 + intensity * 0.12).toFixed(2)})`
                : `rgba(52, 211, 153, ${(0.06 + intensity * 0.12).toFixed(2)})`;
          return (
            <button
              key={m.month}
              type="button"
              onMouseEnter={() => setSelected(m)}
              onFocus={() => setSelected(m)}
              className="rounded-lg border px-2 py-2.5 text-center transition-colors"
              style={{ borderColor: 'var(--dl-border)', backgroundColor: bg }}
            >
              <div className="text-[11px]" style={{ color: 'var(--dl-text-secondary)' }}>
                {m.month}
              </div>
              <bdi
                dir="ltr"
                className="mt-1 block font-mono text-xs font-semibold tabular-nums"
                style={{
                  color:
                    m.pct === null
                      ? 'var(--dl-text-muted)'
                      : isNeg
                        ? 'var(--dl-error)'
                        : 'var(--dl-ok)',
                }}
              >
                {m.pct === null ? '—' : `${m.pct > 0 ? '+' : ''}${m.pct.toFixed(1)}%`}
              </bdi>
            </button>
          );
        })}
      </div>
      <div className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
        {selected
          ? `${selected.month}: ${selected.pct === null ? 'ناموجود' : `${selected.pct > 0 ? '+' : ''}${selected.pct.toFixed(1)}%`} (صرفاً داده نمونه و غیرواقعی)`
          : 'برای مشاهده جزئیات روی هر ماه حرکت کنید.'}
      </div>
    </div>
  );
}

/** Synthetic OHLC candlestick chart (non-live visual preview). */
export function CandlestickChart({ candles }: { candles: CandlePoint[] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const w = 680;
  const h = 230;
  const padL = 56;
  const padR = 16;
  const padT = 16;
  const padB = 24;

  const lows = candles.map((c) => c.low);
  const highs = candles.map((c) => c.high);
  const minP = Math.min(...lows);
  const maxP = Math.max(...highs);
  const span = maxP - minP || 0.001;
  const yMin = minP - span * 0.1;
  const yMax = maxP + span * 0.1;
  const plotW = w - padL - padR;
  const step = plotW / candles.length;
  const yOf = (v: number) => padT + ((yMax - v) / (yMax - yMin)) * (h - padT - padB);
  const active = hoverIdx !== null ? candles[hoverIdx] : candles[candles.length - 1];

  return (
    <div className="space-y-2">
      <div
        dir="ltr"
        className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[11px] tabular-nums"
        style={{ color: 'var(--dl-text-secondary)' }}
      >
        <span>{active.label}</span>
        <span>O: {active.open.toFixed(5)}</span>
        <span>H: {active.high.toFixed(5)}</span>
        <span>L: {active.low.toFixed(5)}</span>
        <span>C: {active.close.toFixed(5)}</span>
      </div>
      <div className="w-full overflow-x-auto">
        <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full min-w-[440px]" role="img" aria-label="نمودار کندل‌استیک نمونه">
          {[yMin, (yMin + yMax) / 2, yMax].map((val, i) => (
            <g key={i}>
              <line x1={padL} x2={w - padR} y1={yOf(val)} y2={yOf(val)} stroke="var(--dl-grid-line)" strokeDasharray="3 4" />
              <text x={padL - 8} y={yOf(val) + 4} textAnchor="end" fill="var(--dl-text-muted)" fontSize="10" fontFamily="var(--dl-font-mono)">
                {val.toFixed(4)}
              </text>
            </g>
          ))}
          {candles.map((c, i) => {
            const cx = padL + i * step + step / 2;
            const bull = c.close >= c.open;
            const color = bull ? 'var(--dl-ok)' : 'var(--dl-error)';
            const top = yOf(Math.max(c.open, c.close));
            const bot = yOf(Math.min(c.open, c.close));
            const bodyH = Math.max(2, bot - top);
            return (
              <g
                key={c.label}
                onMouseEnter={() => setHoverIdx(i)}
                onMouseLeave={() => setHoverIdx(null)}
                className="cursor-pointer"
              >
                <rect x={cx - step / 2} y={padT} width={step} height={h - padT - padB} fill={hoverIdx === i ? 'var(--dl-accent-soft)' : 'transparent'} />
                <line x1={cx} x2={cx} y1={yOf(c.high)} y2={yOf(c.low)} stroke={color} strokeWidth="1.5" />
                <rect x={cx - Math.min(12, step * 0.3)} y={top} width={Math.min(24, step * 0.6)} height={bodyH} fill={color} rx="1.5" />
                <text x={cx} y={h - 6} textAnchor="middle" fill="var(--dl-text-muted)" fontSize="9.5" fontFamily="var(--dl-font-mono)">
                  {c.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}

/** Horizontal bar chart for currency exposure or cost composition. */
export function HorizontalBarChart({
  items,
}: {
  items: { label: string; pct: number; valueLabel: string; colorVar?: string }[];
}) {
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <div key={item.label} className="space-y-1.5">
          <div className="flex items-center justify-between gap-2 text-xs">
            <bdi dir="ltr" className="font-mono font-medium" style={{ color: 'var(--dl-text-primary)' }}>
              {item.label}
            </bdi>
            <span className="tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
              {item.valueLabel}
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full" style={{ backgroundColor: 'var(--dl-surface-inset)' }}>
            <div
              className="h-full rounded-full transition-all"
              style={{
                width: `${Math.max(2, Math.min(100, item.pct))}%`,
                backgroundColor: item.colorVar ?? 'var(--dl-accent)',
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

/** Interactive correlation matrix heatmap. */
export function CorrelationMatrix({
  symbols,
  matrix,
}: {
  symbols: string[];
  matrix: number[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[340px] border-separate border-spacing-1.5 text-center font-mono text-xs">
        <thead>
          <tr>
            <th className="p-1" />
            {symbols.map((sym) => (
              <th key={sym} dir="ltr" className="p-1 text-[11px] font-medium" style={{ color: 'var(--dl-text-muted)' }}>
                {sym}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, r) => (
            <tr key={symbols[r]}>
              <th dir="ltr" className="pe-2 text-start text-[11px] font-medium" style={{ color: 'var(--dl-text-muted)' }}>
                {symbols[r]}
              </th>
              {row.map((val, c) => {
                const bg =
                  r === c
                    ? 'var(--dl-accent-soft)'
                    : val >= 0
                      ? `rgba(75, 141, 255, ${(0.08 + val * 0.34).toFixed(2)})`
                      : `rgba(248, 113, 113, ${(0.08 + Math.abs(val) * 0.34).toFixed(2)})`;
                return (
                  <td
                    key={symbols[c]}
                    dir="ltr"
                    className="rounded-md border px-2 py-2.5 tabular-nums"
                    style={{ borderColor: 'var(--dl-border)', backgroundColor: bg, color: 'var(--dl-text-primary)' }}
                  >
                    {val.toFixed(2)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Stacked horizontal bar for the 8-component cost breakdown preview. */
export function StackedCostChart({
  items,
}: {
  items: { label: string; value: number }[];
}) {
  const palette = ['#4b8dff', '#48d7e8', '#8c83ff', '#34d399', '#fbbf24', '#f87171', '#94a3b8', '#60a5fa'];
  const total = items.reduce((acc, i) => acc + i.value, 0) || 1;
  return (
    <div className="space-y-4">
      <div className="flex h-4 w-full overflow-hidden rounded-full" style={{ backgroundColor: 'var(--dl-surface-inset)' }}>
        {items.map((item, idx) => (
          <div
            key={item.label}
            title={`${item.label}: ${item.value.toFixed(2)}`}
            style={{ width: `${(item.value / total) * 100}%`, backgroundColor: palette[idx % palette.length] }}
          />
        ))}
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs sm:grid-cols-4">
        {items.map((item, idx) => (
          <div key={item.label} className="flex items-center justify-between gap-2">
            <span className="inline-flex min-w-0 items-center gap-1.5" style={{ color: 'var(--dl-text-secondary)' }}>
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ backgroundColor: palette[idx % palette.length] }} />
              <span className="truncate">{item.label}</span>
            </span>
            <bdi dir="ltr" className="font-mono tabular-nums" style={{ color: 'var(--dl-text-primary)' }}>
              {item.value.toFixed(2)}
            </bdi>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Return distribution histogram (negative vs positive buckets visibly preserved). */
export function HistogramChart({
  buckets,
}: {
  buckets: { bucket: string; count: number; negative: boolean }[];
}) {
  const maxC = Math.max(...buckets.map((b) => b.count), 1);
  return (
    <div className="w-full overflow-x-auto">
      <div className="grid min-w-[380px] grid-cols-8 items-end gap-2 pt-4" style={{ minHeight: 168 }}>
        {buckets.map((b) => (
          <div key={b.bucket} className="flex flex-col items-center gap-1.5">
            <bdi dir="ltr" className="font-mono text-[10px] tabular-nums" style={{ color: 'var(--dl-text-muted)' }}>
              {b.count}
            </bdi>
            <div
              className="w-full rounded-t-md transition-all"
              style={{
                height: `${Math.max(10, (b.count / maxC) * 116)}px`,
                backgroundColor: b.negative ? 'var(--dl-error)' : 'var(--dl-chart-equity)',
                opacity: b.negative ? 0.85 : 0.9,
              }}
            />
            <bdi dir="ltr" className="font-mono text-[10px] tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
              {b.bucket}
            </bdi>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Reliability / calibration curve for AI Research Center preview. */
export function CalibrationChart({
  points,
}: {
  points: { predicted: number; observed: number }[];
}) {
  const w = 360;
  const h = 210;
  const pad = 34;
  const xOf = (v: number) => pad + v * (w - pad * 2);
  const yOf = (v: number) => h - pad - v * (h - pad * 2);
  const path = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xOf(p.predicted).toFixed(1)} ${yOf(p.observed).toFixed(1)}`).join(' ');
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full max-w-md" role="img" aria-label="نمودار کالیبراسیون احتمالی نمونه">
      <line x1={xOf(0)} y1={yOf(0)} x2={xOf(1)} y2={yOf(1)} stroke="var(--dl-grid-line)" strokeDasharray="4 4" strokeWidth="1.5" />
      <path d={path} fill="none" stroke="var(--dl-accent-violet)" strokeWidth="2.2" />
      {points.map((p) => (
        <circle key={p.predicted} cx={xOf(p.predicted)} cy={yOf(p.observed)} r="4" fill="var(--dl-accent-violet)" stroke="var(--dl-surface-solid)" strokeWidth="1.5" />
      ))}
      <text x={w / 2} y={h - 8} textAnchor="middle" fill="var(--dl-text-muted)" fontSize="10">
        احتمال پیش‌بینی‌شده مدل (نمونه)
      </text>
      <text x={14} y={h / 2} textAnchor="middle" fill="var(--dl-text-muted)" fontSize="10" transform={`rotate(-90 14 ${h / 2})`}>
        رخداد واقعی
      </text>
    </svg>
  );
}
