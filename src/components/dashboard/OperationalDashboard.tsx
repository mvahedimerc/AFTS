import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Building2,
  ClipboardCheck,
  FileCheck2,
  FolderKanban,
  Menu,
  RefreshCw,
  Server,
  Settings,
  ShieldCheck,
  TrendingUp,
  X,
} from 'lucide-react';
import {
  createAftsApiClient,
  DEFAULT_AFTS_API_BASE_URL,
  getInitialApiBaseUrl,
  isLoopbackUrl,
  normalizeBaseUrl,
  saveApiBaseUrl,
} from '../../lib/aftsApiClient';
import type { ApiResult, DashboardSnapshot, QuoteResponse } from '../../types/aftsApi';
import { Phase1Workbench } from '../Phase1Workbench';
import { AccountBrokerSection } from './AccountBrokerSection';
import { GateBSection } from './GateBSection';
import { MarketDataSection } from './MarketDataSection';
import { Mt5ConnectionSection } from './Mt5ConnectionSection';
import { OverviewSection } from './OverviewSection';
import { QualificationReportSection } from './QualificationReportSection';
import { SafetyBar } from './SafetyBar';
import { SecuritySection } from './SecuritySection';

export type DashboardSectionId =
  | 'overview'
  | 'mt5'
  | 'account'
  | 'market'
  | 'security'
  | 'qualification'
  | 'gate-b'
  | 'phase1';

interface NavItem {
  id: DashboardSectionId;
  label: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: 'overview', label: 'نمای کلی', subtitle: 'وضعیت سرویس و موانع', icon: Activity },
  { id: 'mt5', label: 'اتصال MT5', subtitle: 'ترمینال و تازگی داده', icon: Server },
  { id: 'account', label: 'حساب و بروکر', subtitle: 'IFC Markets و ۲۷ فیلد نماد', icon: Building2 },
  { id: 'market', label: 'نمادها و بازار', subtitle: 'مظنه زنده فقط‌خواندنی', icon: TrendingUp },
  { id: 'security', label: 'امنیت و مجوزها', subtitle: 'قیود ایمنی و IFC-07', icon: ShieldCheck },
  { id: 'qualification', label: 'گزارش ارزیابی', subtitle: 'دانلود JSON ماسک‌شده', icon: FileCheck2 },
  { id: 'gate-b', label: 'وضعیت Gate B', subtitle: 'ماتریس ۵ لایه صلاحیت', icon: ClipboardCheck },
  { id: 'phase1', label: 'ابزار طراحی فاز ۱', subtitle: 'آرشیو و ماشین‌حساب', icon: FolderKanban },
];

type PollIntervalSec = 0 | 15 | 30;

export interface OperationalDashboardProps {
  initialSection?: DashboardSectionId;
  initialSnapshot?: DashboardSnapshot | null;
  initialBaseUrl?: string;
  initialQuote?: ApiResult<QuoteResponse> | null;
  disableAutoFetch?: boolean;
}

export function OperationalDashboard({
  initialSection = 'overview',
  initialSnapshot = null,
  initialBaseUrl,
  initialQuote = null,
  disableAutoFetch = false,
}: OperationalDashboardProps) {
  const [section, setSection] = useState<DashboardSectionId>(initialSection);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [baseUrl, setBaseUrl] = useState<string>(
    () => initialBaseUrl ?? getInitialApiBaseUrl()
  );
  const [apiInput, setApiInput] = useState<string>(
    () => initialBaseUrl ?? getInitialApiBaseUrl()
  );
  const [apiError, setApiError] = useState<string | null>(null);
  const [showApiConfig, setShowApiConfig] = useState(false);
  const [pollSec, setPollSec] = useState<PollIntervalSec>(0);
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(initialSnapshot);
  const [loading, setLoading] = useState(false);

  const refreshAll = useCallback(
    async (targetUrl?: string) => {
      const urlToUse = targetUrl ?? baseUrl;
      setLoading(true);
      try {
        const client = createAftsApiClient(urlToUse);
        const next = await client.fetchSnapshot();
        setSnapshot(next);
      } finally {
        setLoading(false);
      }
    },
    [baseUrl]
  );

  useEffect(() => {
    if (disableAutoFetch) return;
    void refreshAll(baseUrl);
  }, [baseUrl, disableAutoFetch, refreshAll]);

  useEffect(() => {
    if (disableAutoFetch || pollSec === 0) return;
    const id = window.setInterval(() => {
      void refreshAll(baseUrl);
    }, pollSec * 1000);
    return () => window.clearInterval(id);
  }, [baseUrl, disableAutoFetch, pollSec, refreshAll]);

  const handleSaveApiUrl = (e: React.FormEvent) => {
    e.preventDefault();
    const normalized = normalizeBaseUrl(apiInput);
    if (!normalized) {
      setApiError('آدرس نامعتبر است. مثال: http://127.0.0.1:8000');
      return;
    }
    setApiError(null);
    const saved = saveApiBaseUrl(normalized) ?? normalized;
    setBaseUrl(saved);
    setApiInput(saved);
    setShowApiConfig(false);
  };

  const handleNavigate = (nextId: string) => {
    if (NAV_ITEMS.some((i) => i.id === nextId)) {
      setSection(nextId as DashboardSectionId);
      setMobileMenuOpen(false);
    }
  };

  const currentNav = NAV_ITEMS.find((n) => n.id === section) ?? NAV_ITEMS[0];
  const loopback = isLoopbackUrl(baseUrl);

  return (
    <div dir="rtl" className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top persistent immutable safety bar */}
      <SafetyBar snapshot={snapshot} />

      <div className="mx-auto flex max-w-[1600px]">
        {/* Desktop right-side sidebar (RTL) */}
        <aside className="hidden w-64 shrink-0 border-l border-slate-200 bg-white lg:flex lg:flex-col">
          <div className="border-b border-slate-200 px-5 py-4">
            <div className="flex items-center gap-2.5">
              <span
                dir="ltr"
                className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-slate-900 font-mono text-xs font-bold text-white"
              >
                AF
              </span>
              <div className="min-w-0">
                <div className="text-sm font-bold text-slate-900">AFTS فاز ۲</div>
                <div className="text-[11px] text-slate-500">داشبورد عملیاتی فقط‌خواندنی</div>
              </div>
            </div>
          </div>

          <nav className="flex-1 space-y-1 p-3" aria-label="منوی اصلی داشبورد">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = section === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleNavigate(item.id)}
                  className={`flex w-full items-start gap-2.5 rounded-md px-3 py-2.5 text-right transition ${
                    active
                      ? 'bg-slate-900 text-white'
                      : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div className="min-w-0">
                    <div className="text-xs font-semibold">{item.label}</div>
                    <div
                      className={`mt-0.5 text-[10px] ${
                        active ? 'text-slate-300' : 'text-slate-500'
                      }`}
                    >
                      {item.subtitle}
                    </div>
                  </div>
                </button>
              );
            })}
          </nav>

          <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500">
            <div>
              بروکر هدف:{' '}
              <span dir="ltr" className="font-mono font-semibold text-slate-800">
                IFC Markets
              </span>
            </div>
            <div className="mt-1">
              آدرس API:{' '}
              <span dir="ltr" className="block break-all font-mono text-slate-700">
                {baseUrl}
              </span>
            </div>
            {!loopback && (
              <div className="mt-1.5 font-medium text-amber-700">
                هشدار: آدرس خارج از Loopback است
              </div>
            )}
          </div>
        </aside>

        {/* Mobile sidebar drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-900/40"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-white shadow-xl">
              <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3.5">
                <div className="text-sm font-bold text-slate-900">AFTS فاز ۲</div>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="بستن منو"
                  className="rounded-md p-1 text-slate-600 hover:bg-slate-100"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="flex-1 space-y-1 overflow-y-auto p-3" aria-label="منوی موبایل">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const active = section === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleNavigate(item.id)}
                      className={`flex w-full items-center gap-2.5 rounded-md px-3 py-2.5 text-right text-xs font-semibold ${
                        active ? 'bg-slate-900 text-white' : 'text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </nav>
            </aside>
          </div>
        )}

        {/* Main workspace area */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(true)}
                  aria-label="باز کردن منو"
                  className="rounded-md border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-100 lg:hidden"
                >
                  <Menu className="h-4 w-4" />
                </button>
                <div>
                  <h1 className="text-base font-bold text-slate-900">{currentNav.label}</h1>
                  <p className="text-xs text-slate-500">{currentNav.subtitle}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                  <span>پایش خودکار:</span>
                  <select
                    aria-label="بازه بازخوانی خودکار"
                    value={pollSec}
                    onChange={(e) => setPollSec(Number(e.target.value) as PollIntervalSec)}
                    className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900"
                  >
                    <option value={0}>خاموش</option>
                    <option value={15}>۱۵ ثانیه</option>
                    <option value={30}>۳۰ ثانیه</option>
                  </select>
                </label>

                <button
                  type="button"
                  onClick={() => setShowApiConfig((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
                >
                  <Settings className="h-3.5 w-3.5" aria-hidden="true" />
                  <span className="hidden sm:inline">آدرس API</span>
                </button>

                <button
                  type="button"
                  onClick={() => void refreshAll()}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
                  <span>بازخوانی</span>
                </button>
              </div>
            </div>

            {showApiConfig && (
              <form
                onSubmit={handleSaveApiUrl}
                className="mt-3 flex flex-col gap-2 rounded-md border border-slate-200 bg-slate-50 p-3 sm:flex-row sm:items-end"
              >
                <div className="flex-1">
                  <label htmlFor="api-base-url-input" className="block text-xs font-medium text-slate-700">
                    آدرس پایه FastAPI (پیش‌فرض Loopback محلی)
                  </label>
                  <input
                    id="api-base-url-input"
                    type="text"
                    dir="ltr"
                    value={apiInput}
                    onChange={(e) => setApiInput(e.target.value)}
                    placeholder={DEFAULT_AFTS_API_BASE_URL}
                    className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs text-slate-900"
                  />
                  {apiError && <p className="mt-1 text-[11px] text-red-700">{apiError}</p>}
                </div>
                <div className="flex gap-2">
                  <button
                    type="submit"
                    className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                  >
                    ذخیره و اتصال
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setApiInput(DEFAULT_AFTS_API_BASE_URL);
                      setApiError(null);
                    }}
                    className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    بازنشانی
                  </button>
                </div>
              </form>
            )}
          </header>

          <main className="flex-1 p-4 sm:p-6">
            {section === 'overview' && (
              <OverviewSection
                snapshot={snapshot}
                loading={loading}
                onRefresh={() => void refreshAll()}
                onNavigate={handleNavigate}
              />
            )}
            {section === 'mt5' && <Mt5ConnectionSection snapshot={snapshot} />}
            {section === 'account' && <AccountBrokerSection snapshot={snapshot} />}
            {section === 'market' && (
              <MarketDataSection
                baseUrl={baseUrl}
                snapshot={snapshot}
                initialQuote={initialQuote}
              />
            )}
            {section === 'security' && (
              <SecuritySection baseUrl={baseUrl} snapshot={snapshot} />
            )}
            {section === 'qualification' && (
              <QualificationReportSection snapshot={snapshot} />
            )}
            {section === 'gate-b' && <GateBSection snapshot={snapshot} />}
            {section === 'phase1' && <Phase1Workbench />}
          </main>
        </div>
      </div>
    </div>
  );
}
