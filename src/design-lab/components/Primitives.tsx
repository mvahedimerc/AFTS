import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Info,
  MinusCircle,
  Moon,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  X,
  XCircle,
} from 'lucide-react';
import { DESIGN_LAB_SAFETY_FLAGS, SYNTHETIC_WATERMARK_LABEL } from '../syntheticData';
import type {
  DesignLabTheme,
  KpiCardSample,
  SemanticStatusCode,
} from '../types';

export function formatMaybePersianProse(text: string, mode: 'fa' | 'ascii'): string {
  if (mode === 'ascii') return text;
  const digits = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];
  return text.replace(/[0-9]/g, (d) => digits[Number(d)]);
}

const STATUS_META: Record<
  SemanticStatusCode,
  { fa: string; colorVar: string; icon: React.ComponentType<{ className?: string }> }
> = {
  CONNECTED: { fa: 'متصل (فنی)', colorVar: 'var(--dl-ok)', icon: CheckCircle2 },
  VERIFIED: { fa: 'تأیید شده', colorVar: 'var(--dl-ok)', icon: CheckCircle2 },
  READY: { fa: 'آماده', colorVar: 'var(--dl-ok)', icon: CheckCircle2 },
  STALE: { fa: 'کهنه', colorVar: 'var(--dl-warn)', icon: AlertTriangle },
  DEGRADED: { fa: 'کاهش‌یافته', colorVar: 'var(--dl-warn)', icon: AlertTriangle },
  NOT_VERIFIED: { fa: 'تأییدنشده', colorVar: 'var(--dl-warn)', icon: AlertTriangle },
  DEMO_ONLY: { fa: 'فقط دمو', colorVar: 'var(--dl-warn)', icon: Info },
  DISCONNECTED: { fa: 'قطع', colorVar: 'var(--dl-error)', icon: XCircle },
  INVALID: { fa: 'نامعتبر', colorVar: 'var(--dl-error)', icon: XCircle },
  BLOCKED: { fa: 'مسدود', colorVar: 'var(--dl-error)', icon: XCircle },
  NOT_AUTHORIZED: { fa: 'غیرمجاز', colorVar: 'var(--dl-error)', icon: ShieldAlert },
  POLICY_COMPROMISED: { fa: 'نقض سیاست', colorVar: 'var(--dl-error)', icon: ShieldAlert },
  MIRROR_ONLY: { fa: 'آینه نمایشی', colorVar: 'var(--dl-info)', icon: Info },
  UNAVAILABLE: { fa: 'ناموجود', colorVar: 'var(--dl-text-muted)', icon: MinusCircle },
};

/** Unboxed semantic status label (icon + Persian prose + optional LTR code). */
export function StatusBadge({
  code,
  showCode = true,
}: {
  code: SemanticStatusCode;
  showCode?: boolean;
}) {
  const meta = STATUS_META[code];
  const Icon = meta.icon;
  return (
    <span
      className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium"
      style={{ color: meta.colorVar }}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{meta.fa}</span>
      {showCode && (
        <bdi dir="ltr" className="font-mono text-[11px] opacity-80">
          {code}
        </bdi>
      )}
    </span>
  );
}

export function DataFreshnessIndicator({
  status,
  updatedAtUtc,
}: {
  status: SemanticStatusCode;
  updatedAtUtc?: string;
}) {
  return (
    <div className="inline-flex flex-wrap items-center gap-2 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
      <StatusBadge code={status} showCode={false} />
      {updatedAtUtc && (
        <>
          <span aria-hidden="true">·</span>
          <bdi dir="ltr" className="font-mono tabular-nums">
            {updatedAtUtc}
          </bdi>
        </>
      )}
    </div>
  );
}

export function GlassCard({
  children,
  className = '',
  solid = false,
  hover = false,
}: {
  children: React.ReactNode;
  className?: string;
  solid?: boolean;
  hover?: boolean;
}) {
  return (
    <div
      className={`rounded-xl p-5 ${solid ? 'dl-solid' : 'dl-glass'} ${
        hover ? 'dl-card-hover' : ''
      } ${className}`}
    >
      {children}
    </div>
  );
}

export function Tooltip({
  text,
  children,
}: {
  text: string;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      {open && (
        <span
          role="tooltip"
          className="dl-glass-elevated pointer-events-none absolute bottom-full end-0 z-40 mb-2 w-56 max-w-[72vw] rounded-lg px-3 py-2 text-[11px] leading-relaxed"
          style={{ color: 'var(--dl-text-primary)' }}
        >
          {text}
        </span>
      )}
    </span>
  );
}

export function CopyableTechnicalValue({
  value,
  truncate = true,
  label,
}: {
  value: string;
  truncate?: boolean;
  label?: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  const display = truncate && value.length > 22 ? `${value.slice(0, 10)}…${value.slice(-8)}` : value;

  return (
    <span className="inline-flex max-w-full items-center gap-1.5">
      <bdi
        dir="ltr"
        title={value}
        className="truncate font-mono text-[11px] tabular-nums"
        style={{ color: 'var(--dl-text-secondary)' }}
      >
        {display}
      </bdi>
      <button
        type="button"
        onClick={() => void handleCopy()}
        aria-label={label ? `کپی ${label}` : 'کپی مقدار فنی'}
        className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md transition-colors hover:opacity-100"
        style={{
          color: copied ? 'var(--dl-ok)' : 'var(--dl-text-muted)',
          backgroundColor: copied ? 'var(--dl-ok-soft)' : 'transparent',
        }}
      >
        {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
      </button>
    </span>
  );
}

export function KPIStatCard({
  item,
  compact = false,
}: {
  item: KpiCardSample;
  compact?: boolean;
}) {
  const min = Math.min(...item.sparkline);
  const max = Math.max(...item.sparkline);
  const range = max - min || 1;
  const width = 96;
  const height = 28;
  const points = item.sparkline
    .map((v, i) => {
      const x = (i / Math.max(1, item.sparkline.length - 1)) * width;
      const y = height - ((v - min) / range) * (height - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const strokeColor = item.deltaPositive ? 'var(--dl-ok)' : 'var(--dl-error)';

  return (
    <div
      className={`dl-glass dl-card-hover flex h-full flex-col justify-between rounded-xl ${
        compact ? 'p-3.5' : 'p-4'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="text-xs font-medium" style={{ color: 'var(--dl-text-secondary)' }}>
          {item.titleFa}
        </div>
        <Tooltip text={item.tooltipFa}>
          <button
            type="button"
            aria-label={`توضیح ${item.titleFa}`}
            className="rounded p-0.5 transition-opacity hover:opacity-100"
            style={{ color: 'var(--dl-text-muted)' }}
          >
            <Info className="h-3.5 w-3.5" />
          </button>
        </Tooltip>
      </div>

      <div className="mt-3 flex items-end justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-baseline gap-1.5">
            <bdi
              dir="ltr"
              className={`font-mono font-semibold tabular-nums ${
                compact ? 'text-xl' : 'text-2xl'
              }`}
              style={{ color: 'var(--dl-text-primary)' }}
            >
              {item.value}
            </bdi>
            <bdi
              dir="ltr"
              className="font-mono text-[11px]"
              style={{ color: 'var(--dl-text-muted)' }}
            >
              {item.currency}
            </bdi>
          </div>
          <div className="mt-1 flex items-center gap-1.5 text-[11px]">
            <bdi
              dir="ltr"
              className="font-mono font-medium tabular-nums"
              style={{ color: strokeColor }}
            >
              {item.delta}
            </bdi>
            <span aria-hidden="true" style={{ color: 'var(--dl-text-muted)' }}>·</span>
            <span className="truncate" style={{ color: 'var(--dl-text-muted)' }}>
              {item.subtitleFa}
            </span>
          </div>
        </div>

        <svg
          width={width}
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          className="shrink-0 opacity-90"
          aria-hidden="true"
        >
          <polyline
            fill="none"
            stroke={strokeColor}
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={points}
          />
        </svg>
      </div>

      <div
        className="mt-3 flex items-center justify-between border-t pt-2 text-[11px]"
        style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-muted)' }}
      >
        <StatusBadge code={item.freshness} showCode={false} />
        <span>داده نمونه</span>
      </div>
    </div>
  );
}

export function ChartCard({
  titleFa,
  subtitleFa,
  unit,
  timeRange,
  sourceLabel = 'داده نمونه و غیرواقعی',
  controls,
  children,
}: {
  titleFa: string;
  subtitleFa?: string;
  unit?: string;
  timeRange?: string;
  sourceLabel?: string;
  controls?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="dl-glass rounded-xl p-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b pb-3.5" style={{ borderColor: 'var(--dl-border)' }}>
        <div className="min-w-0">
          <h3 className="text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
            {titleFa}
          </h3>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
            {subtitleFa && <span>{subtitleFa}</span>}
            {unit && (
              <>
                <span aria-hidden="true">·</span>
                <span>واحد: <bdi dir="ltr" className="font-mono">{unit}</bdi></span>
              </>
            )}
            {timeRange && (
              <>
                <span aria-hidden="true">·</span>
                <span>بازه: <bdi dir="ltr" className="font-mono">{timeRange}</bdi></span>
              </>
            )}
            <span aria-hidden="true">·</span>
            <span style={{ color: 'var(--dl-warn)' }}>{sourceLabel}</span>
          </div>
        </div>
        {controls && <div className="flex flex-wrap items-center gap-1.5">{controls}</div>}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="در حال بارگذاری پیش‌نمایش">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="dl-skeleton h-10 w-full rounded-lg" />
      ))}
    </div>
  );
}

export function EmptyState({
  titleFa,
  descriptionFa,
  actionLabel,
  onAction,
}: {
  titleFa: string;
  descriptionFa: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div
      className="flex flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center"
      style={{ borderColor: 'var(--dl-border-strong)' }}
    >
      <MinusCircle className="h-7 w-7" style={{ color: 'var(--dl-text-muted)' }} aria-hidden="true" />
      <h4 className="mt-3 text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
        {titleFa}
      </h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
        {descriptionFa}
      </p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 rounded-lg px-4 py-2 text-xs font-medium transition-opacity hover:opacity-90"
          style={{ backgroundColor: 'var(--dl-accent)', color: 'var(--dl-accent-ink)' }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

export function ErrorState({
  titleFa,
  detailFa,
  onRetry,
}: {
  titleFa: string;
  detailFa: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-xl border px-6 py-8 text-center"
      style={{
        borderColor: 'var(--dl-safety-border)',
        backgroundColor: 'var(--dl-error-soft)',
      }}
    >
      <AlertTriangle className="h-7 w-7" style={{ color: 'var(--dl-error)' }} aria-hidden="true" />
      <h4 className="mt-2.5 text-sm font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
        {titleFa}
      </h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
        {detailFa}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg border px-4 py-2 text-xs font-medium"
          style={{ borderColor: 'var(--dl-border-strong)', color: 'var(--dl-text-primary)', backgroundColor: 'var(--dl-surface-solid)' }}
        >
          بازگشت به داده نمایشی
        </button>
      )}
    </div>
  );
}

export function ThemeSwitcher({
  theme,
  onChange,
  compact = false,
}: {
  theme: DesignLabTheme;
  onChange: (next: DesignLabTheme) => void;
  compact?: boolean;
}) {
  const options: { id: DesignLabTheme; labelFa: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: 'midnight-glass', labelFa: 'Midnight Glass', icon: Sparkles },
    { id: 'arctic-light', labelFa: 'Arctic Light', icon: Sun },
    { id: 'obsidian-pro', labelFa: 'Obsidian Pro', icon: Moon },
  ];

  return (
    <div
      role="group"
      aria-label="انتخاب پوسته ظاهری"
      className="inline-flex items-center gap-1 rounded-lg border p-1"
      style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}
    >
      {options.map((opt) => {
        const Icon = opt.icon;
        const active = theme === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => onChange(opt.id)}
            aria-pressed={active}
            title={opt.labelFa}
            className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 text-[11px] font-medium transition-colors"
            style={{
              backgroundColor: active ? 'var(--dl-accent)' : 'transparent',
              color: active ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
            }}
          >
            <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {!compact && <bdi dir="ltr">{opt.labelFa}</bdi>}
          </button>
        );
      })}
    </div>
  );
}

export function DesignLabSafetyBar() {
  return (
    <section
      aria-label="نوار دائمی ایمنی و برچسب داده نمونه"
      className="border-b"
      style={{ borderColor: 'var(--dl-safety-border)', backgroundColor: 'var(--dl-safety-bg)' }}
    >
      {/* Permanent synthetic preview label */}
      <div
        className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-1.5 text-[11px] font-semibold sm:px-6"
        style={{
          borderColor: 'var(--dl-synthetic-border)',
          backgroundColor: 'var(--dl-synthetic-bg)',
          color: 'var(--dl-warn)',
        }}
      >
        <span className="inline-flex items-center gap-1.5">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{SYNTHETIC_WATERMARK_LABEL}</span>
        </span>
        <span style={{ color: 'var(--dl-text-secondary)' }}>
          محیط آزمایش طراحی UI/UX · بدون اتصال به MT5، API یا پایگاه داده
        </span>
      </div>

      {/* Permanent 5 immutable safety invariants */}
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-4 py-2 sm:px-6">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
          <ShieldCheck className="h-4 w-4 shrink-0" style={{ color: 'var(--dl-error)' }} aria-hidden="true" />
          <span>محدودیت‌های ایمنی تغییرناپذیر (فقط‌خواندنی)</span>
        </span>
        <div
          dir="ltr"
          className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] tabular-nums"
        >
          {DESIGN_LAB_SAFETY_FLAGS.map((flag, i) => (
            <span key={flag.flagName} className="inline-flex items-center gap-1">
              <span style={{ color: 'var(--dl-text-muted)' }}>{flag.flagName}=</span>
              <span className="font-semibold" style={{ color: 'var(--dl-error)' }}>
                {flag.displayValue}
              </span>
              {i < DESIGN_LAB_SAFETY_FLAGS.length - 1 && (
                <span className="ms-1.5 opacity-40" aria-hidden="true">·</span>
              )}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Modal({
  open,
  titleFa,
  onClose,
  children,
}: {
  open: boolean;
  titleFa: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={titleFa}
    >
      <div
        className="fixed inset-0 bg-slate-950/60"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="dl-glass-elevated relative z-10 w-full max-w-lg rounded-2xl p-6">
        <div className="flex items-center justify-between gap-3 border-b pb-3" style={{ borderColor: 'var(--dl-border)' }}>
          <h3 className="text-base font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
            {titleFa}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="بستن پنجره"
            className="rounded-lg p-1.5 transition-opacity hover:opacity-80"
            style={{ color: 'var(--dl-text-secondary)' }}
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmationDialog({
  open,
  titleFa,
  messageFa,
  confirmLabel = 'تأیید نمایشی',
  onCancel,
  onConfirm,
}: {
  open: boolean;
  titleFa: string;
  messageFa: string;
  confirmLabel?: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <Modal open={open} titleFa={titleFa} onClose={onCancel}>
      <p className="text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
        {messageFa}
      </p>
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border px-4 py-2 text-xs font-medium"
          style={{ borderColor: 'var(--dl-border-strong)', color: 'var(--dl-text-primary)' }}
        >
          انصراف
        </button>
        <button
          type="button"
          onClick={onConfirm}
          className="rounded-lg px-4 py-2 text-xs font-medium"
          style={{ backgroundColor: 'var(--dl-accent)', color: 'var(--dl-accent-ink)' }}
        >
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}
