import { useState } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { createAftsApiClient } from '../../lib/aftsApiClient';
import {
  computeExactDecimalDiff,
  DATA_SOURCE_LABELS,
  formatDecimalText,
  formatPersianDateTime,
  FRESHNESS_LABELS,
  getReadinessLabel,
  VALIDITY_LABELS,
} from '../../lib/formatters';
import type { ApiResult, DashboardSnapshot, QuoteResponse } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface MarketDataSectionProps {
  baseUrl: string;
  snapshot: DashboardSnapshot | null;
  initialQuote?: ApiResult<QuoteResponse> | null;
}

export function MarketDataSection({
  baseUrl,
  snapshot,
  initialQuote = null,
}: MarketDataSectionProps) {
  const symbolsList =
    snapshot?.symbols.kind === 'ok' && snapshot.symbols.data.symbols
      ? snapshot.symbols.data.symbols
      : [];

  const [symbolInput, setSymbolInput] = useState<string>(symbolsList[0]?.symbol ?? '');
  const [quoteResult, setQuoteResult] = useState<ApiResult<QuoteResponse> | null>(initialQuote);
  const [fetching, setFetching] = useState(false);

  const handleFetchQuote = async (targetSymbol?: string) => {
    const clean = (targetSymbol ?? symbolInput).trim();
    if (!clean) return;
    setFetching(true);
    try {
      const client = createAftsApiClient(baseUrl);
      const res = await client.getQuote(clean);
      setQuoteResult(res);
    } finally {
      setFetching(false);
    }
  };

  const quoteData =
    quoteResult?.kind === 'ok' || quoteResult?.kind === 'fail_closed'
      ? quoteResult.data?.data
      : undefined;

  const spreadInfo = quoteData
    ? computeExactDecimalDiff(quoteData.ask, quoteData.bid)
    : null;

  const isStale =
    quoteResult?.kind === 'fail_closed' && quoteResult.readinessState === 'DATA_STALE';
  const isInvalidFreshness = quoteData?.envelope.freshness === 'INVALID';
  const isInverted = Boolean(spreadInfo?.isInverted);

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-sm font-semibold text-slate-900">نمادها و مظنه بازار (فقط‌خواندنی)</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            منبع: <span dir="ltr" className="font-mono">GET /v1/mt5/quotes/&#123;symbol&#125;</span> — بدون هیچ قیمت مصنوعی یا داده کش‌شده جعلی
          </p>
        </div>

        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label htmlFor="quote-symbol-input" className="block text-xs font-medium text-slate-700">
              نام نماد
            </label>
            <input
              id="quote-symbol-input"
              type="text"
              dir="ltr"
              value={symbolInput}
              onChange={(e) => setSymbolInput(e.target.value)}
              placeholder="مثال: EURUSD یا XAUUSD"
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 font-mono text-xs text-slate-900 placeholder:text-slate-400"
            />
          </div>
          <button
            type="button"
            onClick={() => void handleFetchQuote()}
            disabled={fetching || !symbolInput.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${fetching ? 'animate-spin' : ''}`} />
            <span>دریافت مظنه فقط‌خواندنی</span>
          </button>
        </div>

        {symbolsList.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {symbolsList.map((s) => (
              <button
                key={s.symbol}
                type="button"
                dir="ltr"
                onClick={() => {
                  setSymbolInput(s.symbol);
                  void handleFetchQuote(s.symbol);
                }}
                className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                  symbolInput === s.symbol
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                }`}
              >
                {s.symbol}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Quote output */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <h3 className="text-sm font-semibold text-slate-900">وضعیت آخرین مظنه</h3>
          {quoteResult ? (
            quoteResult.kind === 'ok' ? (
              <StatusLabel label="دریافت موفق" tone="ok" monoDetail="200 OK" />
            ) : quoteResult.kind === 'fail_closed' ? (
              <StatusLabel
                label={getReadinessLabel(quoteResult.readinessState).fa}
                tone={getReadinessLabel(quoteResult.readinessState).tone}
                monoDetail={quoteResult.code}
              />
            ) : (
              <StatusLabel label="در دسترس نیست" tone="error" monoDetail={quoteResult.code} />
            )
          ) : (
            <StatusLabel label="هنوز درخواستی ارسال نشده" tone="muted" />
          )}
        </div>

        {(isStale || isInvalidFreshness || isInverted) && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-900"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
            <div className="space-y-1">
              {isStale && <p><strong>هشدار داده کهنه (DATA_STALE):</strong> زمان این مظنه از آستانه تازگی عبور کرده است و برای تصمیم‌گیری معتبر نیست.</p>}
              {isInvalidFreshness && <p><strong>هشدار برچسب زمان نامعتبر (INVALID):</strong> برچسب زمان مظنه خارج از محدوده انحراف مجاز است.</p>}
              {isInverted && <p><strong>هشدار مظنه معکوس:</strong> مقدار Ask کمتر از Bid است (اسپرد منفی) — نامعتبر و Fail-Closed.</p>}
            </div>
          </div>
        )}

        {!quoteData ? (
          <p className="mt-4 text-xs text-slate-600">
            {quoteResult?.kind === 'fail_closed' || quoteResult?.kind === 'unavailable' || quoteResult?.kind === 'http_error'
              ? quoteResult.message
              : 'یک نماد را انتخاب یا وارد کنید و دکمه «دریافت مظنه فقط‌خواندنی» را بزنید. در صورت آفلاین بودن بک‌اند یا نبود اتصال واقعی MT5، هیچ قیمت نمایشی نشان داده نمی‌شود.'}
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
                <div className="text-xs text-slate-500">Bid (فروش)</div>
                <div dir="ltr" className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
                  {formatDecimalText(quoteData.bid, '—')}
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
                <div className="text-xs text-slate-500">Ask (خرید)</div>
                <div dir="ltr" className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
                  {formatDecimalText(quoteData.ask, '—')}
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
                <div className="text-xs text-slate-500">Spread دقیق (Ask − Bid)</div>
                <div
                  dir="ltr"
                  className={`mt-1 font-mono text-2xl font-bold tabular-nums ${
                    isInverted ? 'text-red-700' : 'text-slate-900'
                  }`}
                >
                  {spreadInfo ? spreadInfo.diffText : 'نامشخص'}
                </div>
              </div>
            </div>

            <dl className="grid grid-cols-1 gap-x-6 gap-y-2 border-t border-slate-100 pt-3 text-xs md:grid-cols-3">
              <div>
                <dt className="text-slate-500">منبع داده</dt>
                <dd className="mt-0.5">
                  <StatusLabel
                    label={DATA_SOURCE_LABELS[quoteData.envelope.source_status].fa}
                    tone={DATA_SOURCE_LABELS[quoteData.envelope.source_status].tone}
                  />
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">وضعیت تازگی و اعتبار</dt>
                <dd className="mt-0.5 flex flex-wrap gap-x-3 gap-y-1">
                  <StatusLabel
                    label={FRESHNESS_LABELS[quoteData.envelope.freshness].fa}
                    tone={FRESHNESS_LABELS[quoteData.envelope.freshness].tone}
                  />
                  <StatusLabel
                    label={VALIDITY_LABELS[quoteData.envelope.validity].fa}
                    tone={VALIDITY_LABELS[quoteData.envelope.validity].tone}
                  />
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">زمان منبع (UTC)</dt>
                <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                  {formatPersianDateTime(quoteData.envelope.source_timestamp_utc)}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </div>
    </div>
  );
}
