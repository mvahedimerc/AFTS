import { useState } from 'react';
import { ALL_SAFETY_VOCABULARY } from '../syntheticData';
import type { DesignLabPreferences, DesignLabTheme } from '../types';
import {
  ConfirmationDialog,
  CopyableTechnicalValue,
  EmptyState,
  ErrorState,
  GlassCard,
  LoadingSkeleton,
  Modal,
  StatusBadge,
  ThemeSwitcher,
  Tooltip,
} from '../components/Primitives';

export function DesignSystemView({
  theme,
  onThemeChange,
}: {
  theme: DesignLabTheme;
  onThemeChange: (next: DesignLabTheme) => void;
}) {
  const [modalOpen, setModalOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmToast, setConfirmToast] = useState(false);

  const tokens = [
    { name: '--dl-bg', role: 'بوم پس‌زمینه' },
    { name: '--dl-surface-solid', role: 'سطح مات (جدول / هشدار)' },
    { name: '--dl-surface-elevated', role: 'سطح برجسته' },
    { name: '--dl-accent', role: 'رنگ تأکید اصلی' },
    { name: '--dl-accent-cyan', role: 'تأکید ثانویه Cyan' },
    { name: '--dl-accent-violet', role: 'تأکید پژوهشی Violet' },
    { name: '--dl-ok', role: 'وضعیت موفق (هرگز مجوز معامله نیست)' },
    { name: '--dl-warn', role: 'هشدار / داده کهنه' },
    { name: '--dl-error', role: 'خطا / مسدود / غیرمجاز' },
  ];

  const bidiSamples = ['-0.01', '0.03', 'EUR/GBP', 'USD', '2026-12-24T12:00:00Z', 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'];

  return (
    <div className="dl-view-enter space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
            سیستم طراحی و ویترین کامپوننت‌ها (Component Showcase)
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            آزمایش زنده توکن‌های رنگی، سطوح شیشه‌ای، تایپوگرافی RTL/BiDi و تعاملات
          </p>
        </div>
        <ThemeSwitcher theme={theme} onChange={onThemeChange} />
      </div>

      {/* Color Tokens */}
      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          توکن‌های رنگی فعال در پوسته فعلی
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {tokens.map((t) => (
            <div key={t.name} className="flex items-center gap-3 rounded-lg border p-2.5" style={{ borderColor: 'var(--dl-border)' }}>
              <span
                className="h-9 w-9 shrink-0 rounded-md border"
                style={{ backgroundColor: `var(${t.name})`, borderColor: 'var(--dl-border-strong)' }}
                aria-hidden="true"
              />
              <div className="min-w-0">
                <bdi dir="ltr" className="block truncate font-mono text-xs font-medium" style={{ color: 'var(--dl-text-primary)' }}>
                  {t.name}
                </bdi>
                <span className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>{t.role}</span>
              </div>
            </div>
          ))}
        </div>
      </GlassCard>

      {/* Glass vs Solid vs Elevated */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <GlassCard>
          <h4 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>Glass Surface</h4>
          <p className="mt-1 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            شفافیت کنترل‌شده + <bdi dir="ltr" className="font-mono">blur(16px)</bdi> با fallback مات در مرورگرهای قدیمی.
          </p>
        </GlassCard>
        <GlassCard solid>
          <h4 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>Solid Surface</h4>
          <p className="mt-1 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            ویژه جداول مالی متراکم، هشدارهای حیاتی و وضعیت‌های امنیتی برای خوانایی حداکثری.
          </p>
        </GlassCard>
        <div className="dl-glass-elevated rounded-xl p-5">
          <h4 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>Elevated Surface</h4>
          <p className="mt-1 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            ویژه منوهای شناور، پنجره‌های مودال و Tooltip با سایه و حاشیه برجسته‌تر.
          </p>
        </div>
      </div>

      {/* Typography & BiDi Stress Test */}
      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          آزمون تایپوگرافی فارسی و ایزوله‌سازی جهت (RTL / LTR BiDi Test)
        </h3>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-2">
            <div className="text-[28px] font-bold leading-tight" style={{ color: 'var(--dl-text-primary)' }}>
              عنوان اصلی صفحه (28px Bold)
            </div>
            <div className="text-[20px] font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
              عنوان بخش (20px SemiBold)
            </div>
            <div className="text-[15px] font-semibold" style={{ color: 'var(--dl-text-secondary)' }}>
              عنوان کارت مالی (15px SemiBold)
            </div>
            <p className="text-sm leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
              متن فارسی نمونه (14px): فونت هدف تولید <bdi dir="ltr" className="font-mono">Peyda</bdi> است که هنوز مجوز آن تأیید نشده (<bdi dir="ltr" className="font-mono">OWN-004</bdi>) و از جایگزین مجاز <bdi dir="ltr" className="font-mono">Vazirmatn</bdi> استفاده می‌شود.
            </p>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-medium" style={{ color: 'var(--dl-text-muted)' }}>
              مقادیر فنی و مالی ایزوله‌شده با <bdi dir="ltr" className="font-mono">&lt;bdi dir=&quot;ltr&quot;&gt;</bdi>:
            </div>
            <div className="divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
              {bidiSamples.map((val) => (
                <div key={val} className="flex items-center justify-between gap-2 py-2">
                  <span style={{ color: 'var(--dl-text-secondary)' }}>مقدار نمایشی در جمله:</span>
                  <CopyableTechnicalValue value={val} truncate={val.length > 28} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </GlassCard>

      {/* Interactive Dialogs & States */}
      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          تعاملات: Modal، ConfirmationDialog، Tooltip و وضعیت‌ها
        </h3>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="rounded-lg px-4 py-2 text-xs font-medium"
            style={{ backgroundColor: 'var(--dl-accent)', color: 'var(--dl-accent-ink)' }}
          >
            باز کردن Modal
          </button>
          <button
            type="button"
            onClick={() => setConfirmOpen(true)}
            className="rounded-lg border px-4 py-2 text-xs font-medium"
            style={{ borderColor: 'var(--dl-border-strong)', color: 'var(--dl-text-primary)' }}
          >
            باز کردن ConfirmationDialog
          </button>
          <Tooltip text="این Tooltip با ماوس و فوکوس کیبورد کار می‌کند.">
            <button
              type="button"
              className="rounded-lg border px-4 py-2 text-xs font-medium"
              style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-secondary)' }}
            >
              نمایش Tooltip (Hover/Focus)
            </button>
          </Tooltip>
        </div>
        {confirmToast && (
          <div className="mt-3 text-xs font-medium" style={{ color: 'var(--dl-ok)' }} role="status">
            تأیید نمایشی ثبت شد (هیچ عملیاتی روی بک‌اند یا حساب انجام نشد).
          </div>
        )}

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="space-y-2">
            <div className="text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>Loading Skeleton</div>
            <LoadingSkeleton rows={3} />
          </div>
          <EmptyState titleFa="حالت خالی" descriptionFa="نمایش واضح نبود داده همراه با راهنما." />
          <ErrorState titleFa="حالت خطا" detailFa="تفکیک کامل خطا از داده معتبر." />
        </div>
      </GlassCard>

      {/* StatusBadge gallery */}
      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          مجموعه نشانگرهای وضعیت (بدون رنگ‌تنهایی)
        </h3>
        <div className="flex flex-wrap gap-x-5 gap-y-2.5">
          {ALL_SAFETY_VOCABULARY.map((v) => (
            <StatusBadge key={v.code} code={v.code} />
          ))}
        </div>
      </GlassCard>

      {/* Breakpoint Reference */}
      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          رفتار واکنش‌گرا در ۴ نقطه شکست هدف
        </h3>
        <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
          {[
            { bp: '390 × 844', desc: 'منوی کشویی راست، تک‌ستونه، نوار ایمنی همیشه قابل‌مشاهده، بدون سرریز افقی.' },
            { bp: '768 × 1024', desc: 'سایدبار جمع‌شونده، گرید دوسطره کارت‌ها و جداول با اسکرول داخلی.' },
            { bp: '1440 × 900', desc: 'سایدبار کامل راست، گرید ۴ ستونه KPI و فضای عریض نمودار.' },
            { bp: '1920 × 1080', desc: 'حداکثر عرض کنترل‌شده برای جلوگیری از کشیدگی سطرهای متنی.' },
          ].map((item) => (
            <div key={item.bp} className="rounded-lg border p-3" style={{ borderColor: 'var(--dl-border)' }}>
              <bdi dir="ltr" className="font-mono font-semibold" style={{ color: 'var(--dl-text-primary)' }}>{item.bp}</bdi>
              <p className="mt-1 text-[11px] leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>{item.desc}</p>
            </div>
          ))}
        </div>
      </GlassCard>

      <Modal open={modalOpen} titleFa="پیش‌نمایش پنجره مودال (Modal)" onClose={() => setModalOpen(false)}>
        <p className="text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
          این پنجره با کلید <bdi dir="ltr" className="font-mono">Escape</bdi> یا کلیک روی پس‌زمینه بسته می‌شود و سطح <bdi dir="ltr" className="font-mono">Elevated Glass</bdi> دارد.
        </p>
      </Modal>

      <ConfirmationDialog
        open={confirmOpen}
        titleFa="تأیید نمایشی تغییر ظاهری"
        messageFa="این دیالوگ صرفاً برای آزمون الگوی تأیید دو مرحله‌ای در Design Lab است و هیچ تغییری در سیستم ایجاد نمی‌کند."
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => {
          setConfirmOpen(false);
          setConfirmToast(true);
          window.setTimeout(() => setConfirmToast(false), 2500);
        }}
      />
    </div>
  );
}

export function SettingsView({
  prefs,
  onUpdate,
  onReset,
}: {
  prefs: DesignLabPreferences;
  onUpdate: (patch: Partial<DesignLabPreferences>) => void;
  onReset: () => void;
}) {
  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          تنظیمات و شخصی‌سازی (Design Lab)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          صرفاً ترجیحات ظاهری در مرورگر ذخیره می‌شوند — هیچ اطلاعات حساب یا اعتباری ذخیره نمی‌شود
        </p>
      </div>

      <GlassCard solid>
        <div className="divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <div className="font-semibold" style={{ color: 'var(--dl-text-primary)' }}>پوسته ظاهری (Theme)</div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                هر سه پوسته از رنگ‌های معنایی و منطق ایمنی یکسان پیروی می‌کنند.
              </div>
            </div>
            <ThemeSwitcher theme={prefs.theme} onChange={(theme) => onUpdate({ theme })} />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <div className="font-semibold" style={{ color: 'var(--dl-text-primary)' }}>تراکم نمایش (Density)</div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                تنظیم فاصله‌گذاری کارت‌های KPI در نمای کلی.
              </div>
            </div>
            <div className="inline-flex gap-1 rounded-lg border p-1" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
              {(
                [
                  { id: 'comfortable', label: 'راحت' },
                  { id: 'compact', label: 'متراکم' },
                ] as const
              ).map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => onUpdate({ density: d.id })}
                  aria-pressed={prefs.density === d.id}
                  className="rounded-md px-3 py-1.5 text-xs font-medium"
                  style={{
                    backgroundColor: prefs.density === d.id ? 'var(--dl-accent)' : 'transparent',
                    color: prefs.density === d.id ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
                  }}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <div className="font-semibold" style={{ color: 'var(--dl-text-primary)' }}>نمایش ارقام متنی (Prose Numerals)</div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                ارقام مالی و ورودی‌ها همواره ASCII باقی می‌مانند.
              </div>
            </div>
            <div className="inline-flex gap-1 rounded-lg border p-1" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
              {(
                [
                  { id: 'fa', label: 'متن فارسی' },
                  { id: 'ascii', label: 'ASCII' },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => onUpdate({ proseNumerals: m.id })}
                  aria-pressed={prefs.proseNumerals === m.id}
                  className="rounded-md px-3 py-1.5 text-xs font-medium"
                  style={{
                    backgroundColor: prefs.proseNumerals === m.id ? 'var(--dl-accent)' : 'transparent',
                    color: prefs.proseNumerals === m.id ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
                  }}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <div className="font-semibold" style={{ color: 'var(--dl-text-primary)' }}>کاهش حرکت (Reduced Motion Preview)</div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                غیرفعال‌سازی انیمیشن‌های غیرضروری به‌صورت مستقل از تنظیم سیستم‌عامل.
              </div>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={prefs.reduceMotionPreview}
              onClick={() => onUpdate({ reduceMotionPreview: !prefs.reduceMotionPreview })}
              className="rounded-lg border px-3 py-1.5 text-xs font-medium"
              style={{
                borderColor: prefs.reduceMotionPreview ? 'var(--dl-accent)' : 'var(--dl-border-strong)',
                backgroundColor: prefs.reduceMotionPreview ? 'var(--dl-accent-soft)' : 'transparent',
                color: 'var(--dl-text-primary)',
              }}
            >
              {prefs.reduceMotionPreview ? 'فعال' : 'غیرفعال'}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <div className="font-semibold" style={{ color: 'var(--dl-text-primary)' }}>وضعیت فونت و مجوز</div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                <bdi dir="ltr" className="font-mono">Peyda</bdi> (وزن‌های <bdi dir="ltr" className="font-mono">400 / 500 / 600 / 700</bdi>): صرفاً از طریق <bdi dir="ltr" className="font-mono">local()</bdi> سیستم فعال است؛ فایل‌های وب‌فونت لایسنس‌شده (<bdi dir="ltr" className="font-mono">.woff2</bdi>) هنوز تحویل نشده‌اند (<bdi dir="ltr" className="font-mono">OWN-004</bdi>). fallback: <bdi dir="ltr" className="font-mono">Vazirmatn</bdi> / سیستم.
              </div>
            </div>
            <StatusBadge code="NOT_VERIFIED" showCode={false} />
          </div>
        </div>

        <div className="mt-4 flex justify-end border-t pt-4" style={{ borderColor: 'var(--dl-border)' }}>
          <button
            type="button"
            onClick={onReset}
            className="rounded-lg border px-4 py-2 text-xs font-medium"
            style={{ borderColor: 'var(--dl-border-strong)', color: 'var(--dl-text-primary)' }}
          >
            بازنشانی ترجیحات طراحی
          </button>
        </div>
      </GlassCard>
    </div>
  );
}
