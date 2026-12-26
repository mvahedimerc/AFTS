import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from 'lucide-react';
import type { SemanticTone } from '../../lib/formatters';

interface StatusLabelProps {
  label: string;
  tone: SemanticTone;
  monoDetail?: string;
}

const TONE_CLASS: Record<SemanticTone, string> = {
  ok: 'text-emerald-700',
  warn: 'text-amber-700',
  error: 'text-red-700',
  muted: 'text-slate-600',
};

/**
 * Unboxed semantic status indicator (icon + text, zero pill chrome, zero pulsing dot).
 */
export function StatusLabel({ label, tone, monoDetail }: StatusLabelProps) {
  const Icon =
    tone === 'ok'
      ? CheckCircle2
      : tone === 'warn'
        ? AlertTriangle
        : tone === 'error'
          ? XCircle
          : MinusCircle;

  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${TONE_CLASS[tone]}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
      {monoDetail && (
        <span dir="ltr" className="font-mono text-[11px] font-normal text-slate-500">
          ({monoDetail})
        </span>
      )}
    </span>
  );
}
