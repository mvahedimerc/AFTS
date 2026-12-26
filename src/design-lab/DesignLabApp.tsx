import React, { useEffect, useState } from 'react';
import {
  Activity,
  ArrowRight,
  Bell,
  Bot,
  Briefcase,
  Calculator,
  ChevronLeft,
  ChevronRight,
  FileSearch,
  Layers,
  LayoutDashboard,
  Menu,
  Scale,
  ServerCog,
  Settings,
  ShieldAlert,
  TrendingUp,
  User,
  Wallet,
  X,
} from 'lucide-react';
import type { DesignLabPreferences, DesignLabViewId } from './types';
import {
  DesignLabSafetyBar,
  formatMaybePersianProse,
  StatusBadge,
  ThemeSwitcher,
} from './components/Primitives';
import { OverviewView } from './views/OverviewView';
import { PerformanceView } from './views/PerformanceView';
import { RiskView } from './views/RiskView';
import { MarketView } from './views/MarketView';
import { AiResearchView } from './views/AiResearchView';
import {
  AccountView,
  AuditView,
  CalculatorPlaceholderView,
  GovernanceView,
  PortfolioView,
  SystemOpsView,
} from './views/AuditGovernanceViews';
import { DesignSystemView, SettingsView } from './views/ShowcaseSettingsViews';

const DL_PREFS_STORAGE = 'afts_design_lab_prefs_v1';

const DEFAULT_PREFS: DesignLabPreferences = {
  theme: 'midnight-glass',
  density: 'comfortable',
  proseNumerals: 'fa',
  reduceMotionPreview: false,
  sidebarCollapsed: false,
};

function loadPrefs(): DesignLabPreferences {
  if (typeof window === 'undefined') return DEFAULT_PREFS;
  try {
    const raw = window.localStorage.getItem(DL_PREFS_STORAGE);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw) as Partial<DesignLabPreferences>;
    return {
      theme:
        parsed.theme === 'arctic-light' ||
        parsed.theme === 'obsidian-pro' ||
        parsed.theme === 'midnight-glass'
          ? parsed.theme
          : DEFAULT_PREFS.theme,
      density: parsed.density === 'compact' ? 'compact' : 'comfortable',
      proseNumerals: parsed.proseNumerals === 'ascii' ? 'ascii' : 'fa',
      reduceMotionPreview: Boolean(parsed.reduceMotionPreview),
      sidebarCollapsed: Boolean(parsed.sidebarCollapsed),
    };
  } catch {
    return DEFAULT_PREFS;
  }
}

interface NavDef {
  id: DesignLabViewId;
  labelFa: string;
  tagFa?: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavDef[] = [
  { id: 'overview', labelFa: 'نمای کلی', icon: LayoutDashboard },
  { id: 'performance', labelFa: 'داشبورد عملکرد', tagFa: 'در حال طراحی', icon: TrendingUp },
  { id: 'account', labelFa: 'وضعیت حساب', icon: Wallet },
  { id: 'market', labelFa: 'بازار و نمادها', icon: Activity },
  { id: 'ai-research', labelFa: 'تحلیل و هوش مصنوعی', tagFa: 'فاز ۵', icon: Bot },
  { id: 'risk', labelFa: 'مدیریت ریسک', icon: ShieldAlert },
  { id: 'calculator', labelFa: 'ماشین‌حساب مالی', icon: Calculator },
  { id: 'portfolio', labelFa: 'سبد و مواجهه معاملاتی', tagFa: 'در حال طراحی', icon: Briefcase },
  { id: 'audit', labelFa: 'گزارش‌ها و ممیزی', icon: FileSearch },
  { id: 'governance', labelFa: 'سیاست‌ها و حاکمیت', icon: Scale },
  { id: 'system', labelFa: 'وضعیت سیستم', icon: ServerCog },
  { id: 'components', labelFa: 'ویترین کامپوننت‌ها', icon: Layers },
  { id: 'settings', labelFa: 'تنظیمات', icon: Settings },
];

export interface DesignLabAppProps {
  onExitToPhase2: () => void;
  initialView?: DesignLabViewId;
  initialTheme?: DesignLabPreferences['theme'];
}

export function DesignLabApp({
  onExitToPhase2,
  initialView = 'overview',
  initialTheme,
}: DesignLabAppProps) {
  const [prefs, setPrefs] = useState<DesignLabPreferences>(() => {
    const loaded = loadPrefs();
    return initialTheme ? { ...loaded, theme: initialTheme } : loaded;
  });
  const [view, setView] = useState<DesignLabViewId>(initialView);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [clockText, setClockText] = useState<string>('—');

  useEffect(() => {
    const updateClock = () => {
      try {
        const now = new Date();
        const t = new Intl.DateTimeFormat('fa-IR', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: false,
        }).format(now);
        const d = new Intl.DateTimeFormat('fa-IR', {
          year: 'numeric',
          month: 'short',
          day: 'numeric',
        }).format(now);
        setClockText(`${d} · ${t}`);
      } catch {
        setClockText(new Date().toISOString().slice(11, 19) + ' UTC');
      }
    };
    updateClock();
    const id = window.setInterval(updateClock, 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    if (!mobileMenuOpen && !notifOpen && !profileOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileMenuOpen(false);
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileMenuOpen, notifOpen, profileOpen]);

  const updatePrefs = (patch: Partial<DesignLabPreferences>) => {
    setPrefs((prev) => {
      const next = { ...prev, ...patch };
      if (typeof window !== 'undefined') {
        try {
          window.localStorage.setItem(DL_PREFS_STORAGE, JSON.stringify(next));
        } catch {
          // Ignore restricted storage errors.
        }
      }
      return next;
    });
  };

  const resetPrefs = () => {
    setPrefs(DEFAULT_PREFS);
    if (typeof window !== 'undefined') {
      try {
        window.localStorage.removeItem(DL_PREFS_STORAGE);
      } catch {
        // Ignore restricted storage errors.
      }
    }
  };

  const activeNav = NAV_ITEMS.find((n) => n.id === view) ?? NAV_ITEMS[0];

  const handleSelectView = (next: DesignLabViewId) => {
    setView(next);
    setMobileMenuOpen(false);
    setNotifOpen(false);
    setProfileOpen(false);
  };

  return (
    <div
      dir="rtl"
      data-dl-theme={prefs.theme}
      className={`dl-root dl-ambient-canvas min-h-screen ${
        prefs.reduceMotionPreview ? 'dl-reduced-motion' : ''
      }`}
    >
      {/* Permanent Synthetic Label + 5 Immutable Safety Flags */}
      <DesignLabSafetyBar />

      <div className="mx-auto flex max-w-[1920px]">
        {/* Desktop Collapsible Right-Side Sidebar (RTL) */}
        <aside
          className={`hidden shrink-0 border-e lg:flex lg:flex-col transition-all ${
            prefs.sidebarCollapsed ? 'w-[76px]' : 'w-64'
          }`}
          style={{
            borderColor: 'var(--dl-border)',
            backgroundColor: 'var(--dl-surface-solid)',
          }}
        >
          <div
            className="flex items-center justify-between border-b px-4 py-3.5"
            style={{ borderColor: 'var(--dl-border)' }}
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <span
                dir="ltr"
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg font-mono text-xs font-bold"
                style={{ backgroundColor: 'var(--dl-accent)', color: 'var(--dl-accent-ink)' }}
              >
                AF
              </span>
              {!prefs.sidebarCollapsed && (
                <div className="min-w-0">
                  <div className="truncate text-sm font-bold" style={{ color: 'var(--dl-text-primary)' }}>
                    AFTS Design Lab
                  </div>
                  <div className="truncate text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                    آزمایشگاه طراحی رابط
                  </div>
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => updatePrefs({ sidebarCollapsed: !prefs.sidebarCollapsed })}
              aria-label={prefs.sidebarCollapsed ? 'باز کردن نوار کناری' : 'جمع کردن نوار کناری'}
              className="rounded-md p-1 transition-opacity hover:opacity-80"
              style={{ color: 'var(--dl-text-muted)' }}
            >
              {prefs.sidebarCollapsed ? (
                <ChevronLeft className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </button>
          </div>

          <nav className="flex-1 space-y-0.5 overflow-y-auto p-2.5" aria-label="منوی اصلی Design Lab">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleSelectView(item.id)}
                  aria-current={active ? 'page' : undefined}
                  title={prefs.sidebarCollapsed ? item.labelFa : undefined}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-start text-xs font-medium transition-colors"
                  style={{
                    backgroundColor: active ? 'var(--dl-accent-soft)' : 'transparent',
                    color: active ? 'var(--dl-accent)' : 'var(--dl-text-secondary)',
                  }}
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {!prefs.sidebarCollapsed && (
                    <span className="flex min-w-0 flex-1 items-center justify-between gap-1.5">
                      <span className="truncate">{item.labelFa}</span>
                      {item.tagFa && (
                        <span className="shrink-0 text-[10px]" style={{ color: 'var(--dl-text-muted)' }}>
                          {formatMaybePersianProse(item.tagFa, prefs.proseNumerals)}
                        </span>
                      )}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          <div className="border-t p-3" style={{ borderColor: 'var(--dl-border)' }}>
            <button
              type="button"
              onClick={onExitToPhase2}
              className="flex w-full items-center justify-center gap-2 rounded-lg border px-2.5 py-2 text-xs font-medium transition-colors"
              style={{
                borderColor: 'var(--dl-border-strong)',
                color: 'var(--dl-text-primary)',
              }}
            >
              <ArrowRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {!prefs.sidebarCollapsed && <span className="truncate">بازگشت به داشبورد فاز ۲</span>}
            </button>
          </div>
        </aside>

        {/* Mobile Right-Side Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-950/60"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <aside
              className="dl-glass-elevated relative z-10 flex w-72 max-w-[85vw] flex-col"
              aria-label="منوی موبایل Design Lab"
            >
              <div
                className="flex items-center justify-between border-b px-4 py-3.5"
                style={{ borderColor: 'var(--dl-border)' }}
              >
                <span className="text-sm font-bold" style={{ color: 'var(--dl-text-primary)' }}>
                  AFTS Design Lab
                </span>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="بستن منو"
                  className="rounded-md p-1.5"
                  style={{ color: 'var(--dl-text-secondary)' }}
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav className="flex-1 space-y-1 overflow-y-auto p-3">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const active = view === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelectView(item.id)}
                      aria-current={active ? 'page' : undefined}
                      className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-start text-xs font-medium"
                      style={{
                        backgroundColor: active ? 'var(--dl-accent-soft)' : 'transparent',
                        color: active ? 'var(--dl-accent)' : 'var(--dl-text-secondary)',
                      }}
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{item.labelFa}</span>
                    </button>
                  );
                })}
              </nav>
              <div className="border-t p-3" style={{ borderColor: 'var(--dl-border)' }}>
                <button
                  type="button"
                  onClick={onExitToPhase2}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium"
                  style={{ borderColor: 'var(--dl-border-strong)', color: 'var(--dl-text-primary)' }}
                >
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>بازگشت به داشبورد فاز ۲</span>
                </button>
              </div>
            </aside>
          </div>
        )}

        {/* Main Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Compact TopBar */}
          <header
            className="dl-glass sticky top-0 z-30 border-b px-4 py-3 sm:px-6"
            style={{ borderColor: 'var(--dl-border)' }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(true)}
                  aria-label="باز کردن منو"
                  aria-expanded={mobileMenuOpen}
                  className="rounded-lg border p-2 lg:hidden"
                  style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}
                >
                  <Menu className="h-4 w-4" />
                </button>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                    <span>AFTS</span>
                    <span aria-hidden="true">/</span>
                    <span>Design Lab</span>
                    <span aria-hidden="true">/</span>
                    <span className="truncate" style={{ color: 'var(--dl-text-secondary)' }}>
                      {activeNav.labelFa}
                    </span>
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                    <span>محیط ایزوله طراحی</span>
                    <span aria-hidden="true">·</span>
                    <span className="tabular-nums">{clockText}</span>
                    <span aria-hidden="true">·</span>
                    <StatusBadge code="DISCONNECTED" showCode={false} />
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <div className="hidden md:block">
                  <ThemeSwitcher
                    theme={prefs.theme}
                    onChange={(theme) => updatePrefs({ theme })}
                    compact
                  />
                </div>

                {/* Visual-only Notification Center */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => {
                      setNotifOpen((v) => !v);
                      setProfileOpen(false);
                    }}
                    aria-label="اعلان‌های پیش‌نمایش"
                    aria-expanded={notifOpen}
                    className="rounded-lg border p-2"
                    style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-secondary)' }}
                  >
                    <Bell className="h-4 w-4" />
                  </button>
                  {notifOpen && (
                    <div className="dl-glass-elevated absolute end-0 z-40 mt-2 w-72 rounded-xl p-4">
                      <div className="text-xs font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                        اعلان‌ها (فقط پیش‌نمایش طراحی)
                      </div>
                      <p className="mt-2 text-[11px] leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
                        هیچ اعلان سود یا سفارش واقعی در این محیط تولید نمی‌شود. داده بازار نمونه و وضعیت اتصال MT5 قطع است.
                      </p>
                    </div>
                  )}
                </div>

                {/* Design-Only Profile Placeholder */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen((v) => !v);
                      setNotifOpen(false);
                    }}
                    aria-label="پروفایل پیش‌نمایش طراحی"
                    aria-expanded={profileOpen}
                    className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs"
                    style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}
                  >
                    <User className="h-3.5 w-3.5" aria-hidden="true" />
                    <span className="hidden sm:inline">طراحی فقط</span>
                  </button>
                  {profileOpen && (
                    <div className="dl-glass-elevated absolute end-0 z-40 mt-2 w-60 rounded-xl p-4">
                      <div className="text-xs font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                        پروفایل نمونه (غیرعملیاتی)
                      </div>
                      <p className="mt-1.5 text-[11px] leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
                        هیچ حساب کاربری، احراز هویت یا دسترسی بروکر در Design Lab فعال نیست.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </header>

          {/* Main Viewport */}
          <main className="flex-1 p-4 sm:p-6">
            {view === 'overview' && (
              <OverviewView density={prefs.density} onNavigate={handleSelectView} />
            )}
            {view === 'performance' && <PerformanceView />}
            {view === 'account' && <AccountView />}
            {view === 'market' && <MarketView />}
            {view === 'ai-research' && <AiResearchView />}
            {view === 'risk' && <RiskView />}
            {view === 'calculator' && (
              <CalculatorPlaceholderView onExitToPhase2={onExitToPhase2} />
            )}
            {view === 'portfolio' && <PortfolioView />}
            {view === 'audit' && <AuditView />}
            {view === 'governance' && <GovernanceView />}
            {view === 'system' && <SystemOpsView />}
            {view === 'components' && (
              <DesignSystemView
                theme={prefs.theme}
                onThemeChange={(theme) => updatePrefs({ theme })}
              />
            )}
            {view === 'settings' && (
              <SettingsView
                prefs={prefs}
                onUpdate={updatePrefs}
                onReset={resetPrefs}
              />
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

export default DesignLabApp;
