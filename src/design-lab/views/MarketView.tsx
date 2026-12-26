import { useState } from 'react';
import { SAMPLE_CANDLES_BY_TF, SAMPLE_MARKET_ROWS } from '../syntheticData';
import { CandlestickChart } from '../components/Charts';
import { ChartCard, DataFreshnessIndicator, GlassCard } from '../components/Primitives';

type TfId = 'M15' | 'H1' | 'H4' | 'D1';

export function MarketView() {
  const [timeframe, setTimeframe] = useState<TfId>('H1');
  const [selectedSymbol, setSelectedSymbol] = useState('EUR/USD');

  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          بازار و نمادها (Market Intelligence)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          قیمت‌های زیر کاملاً ساختگی هستند و هیچ اتصال زنده‌ای به بروکر وجود ندارد (UNAVAILABLE برای XAU/USD، STALE برای GBP/USD)
        </p>
      </div>

      {/* Pair Cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {SAMPLE_MARKET_ROWS.map((row) => {
          const active = selectedSymbol === row.symbol;
          return (
            <button
              key={row.symbol}
              type="button"
              onClick={() => setSelectedSymbol(row.symbol)}
              aria-pressed={active}
              className="dl-glass dl-card-hover rounded-xl p-3.5 text-start"
              style={{
                borderColor: active ? 'var(--dl-accent)' : 'var(--dl-border)',
                boxShadow: active ? '0 0 0 2px var(--dl-accent)' : undefined,
              }}
            >
              <div className="flex items-center justify-between gap-2">
                <bdi dir="ltr" className="font-mono text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                  {row.symbol}
                </bdi>
                <span className="font-mono text-[10px]" style={{ color: 'var(--dl-text-muted)' }}>
                  {row.marketStatus}
                </span>
              </div>
              <bdi dir="ltr" className="mt-2 block font-mono text-lg font-semibold tabular-nums" style={{ color: 'var(--dl-text-primary)' }}>
                {row.bid}
              </bdi>
              <div className="mt-1 flex items-center justify-between text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                <span>اسپرد: <bdi dir="ltr" className="font-mono">{row.spread}</bdi></span>
                <span>{row.volatility}</span>
              </div>
              <div className="mt-2 border-t pt-2" style={{ borderColor: 'var(--dl-border)' }}>
                <DataFreshnessIndicator status={row.freshness} />
              </div>
            </button>
          );
        })}
      </div>

      {/* Candlestick Chart */}
      <ChartCard
        titleFa={`نمودار کندل‌استیک نمونه — ${selectedSymbol}`}
        subtitleFa="چیدمان چندتایم‌فریم (غیرزنده)"
        unit="Price (Sample)"
        timeRange={timeframe}
        controls={
          <div className="inline-flex gap-1 rounded-lg border p-0.5" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
            {(['M15', 'H1', 'H4', 'D1'] as TfId[]).map((tf) => (
              <button
                key={tf}
                type="button"
                onClick={() => setTimeframe(tf)}
                aria-pressed={timeframe === tf}
                className="rounded-md px-2.5 py-1 font-mono text-[11px] font-medium"
                style={{
                  backgroundColor: timeframe === tf ? 'var(--dl-accent)' : 'transparent',
                  color: timeframe === tf ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
                }}
              >
                {tf}
              </button>
            ))}
          </div>
        }
      >
        <CandlestickChart candles={SAMPLE_CANDLES_BY_TF[timeframe]} />
      </ChartCard>

      {/* Session & News Placeholder */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <GlassCard solid>
          <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
            سشن‌های معاملاتی و کیفیت نقدینگی
          </h3>
          <div className="mt-3 divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
            <div className="flex justify-between py-2">
              <span style={{ color: 'var(--dl-text-secondary)' }}>سشن لندن (نمونه)</span>
              <span style={{ color: 'var(--dl-text-muted)' }}>نقدینگی نرمال · داده غیرزنده</span>
            </div>
            <div className="flex justify-between py-2">
              <span style={{ color: 'var(--dl-text-secondary)' }}>سشن نیویورک (نمونه)</span>
              <span style={{ color: 'var(--dl-text-muted)' }}>نقدینگی بالا · داده غیرزنده</span>
            </div>
          </div>
        </GlassCard>

        <GlassCard solid>
          <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
            تقویم اقتصادی و رویدادها
          </h3>
          <p className="mt-2 text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
            هنوز پیاده‌سازی نشده (بسته 5A). در نسخه نهایی هیچ رویداد خبری ساختگی یا تایمر جعلی نمایش داده نمی‌شود.
          </p>
        </GlassCard>
      </div>
    </div>
  );
}
