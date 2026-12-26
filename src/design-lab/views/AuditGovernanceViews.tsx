import { useState } from 'react';
import {
  ALL_SAFETY_VOCABULARY,
  SAMPLE_AUDIT_EVENTS,
  SAMPLE_MARKET_ROWS,
  SAMPLE_SUBSYSTEMS,
} from '../syntheticData';
import type { AuditEventSample } from '../types';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import {
  CopyableTechnicalValue,
  GlassCard,
  StatusBadge,
} from '../components/Primitives';

export function AccountView() {
  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          وضعیت حساب (نمایش طراحی)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          اطلاعات حساب کاملاً نمونه است — حساب واقعی Forexer تا اجرای آزمون ویندوز NOT_CONFIGURED است
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {[
          { label: 'شناسه حساب (ماسک‌شده)', value: '***000 (نمونه)', mono: true },
          { label: 'بروکر هدف', value: 'Forexer (تأییدنشده)', mono: false },
          { label: 'نوع و ارز پایه', value: 'DEMO · USD', mono: true },
        ].map((item) => (
          <GlassCard key={item.label}>
            <div className="text-xs" style={{ color: 'var(--dl-text-muted)' }}>{item.label}</div>
            <div className={`mt-2 text-base font-semibold ${item.mono ? 'font-mono' : ''}`} style={{ color: 'var(--dl-text-primary)' }}>
              <bdi dir={item.mono ? 'ltr' : 'auto'}>{item.value}</bdi>
            </div>
          </GlassCard>
        ))}
      </div>

      <GlassCard solid>
        <h3 className="border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          تفکیک مستقل وضعیت‌های اتصال و احراز هویت حساب
        </h3>
        <div className="mt-3 divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <span style={{ color: 'var(--dl-text-secondary)' }}>اتصال ترمینال MT5</span>
            <StatusBadge code="DISCONNECTED" />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <span style={{ color: 'var(--dl-text-secondary)' }}>اعتبار Binding حساب/سرور</span>
            <StatusBadge code="NOT_VERIFIED" />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <span style={{ color: 'var(--dl-text-secondary)' }}>پروفایل قابلیت ۲۷ فیلدی</span>
            <StatusBadge code="UNAVAILABLE" />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <span style={{ color: 'var(--dl-text-secondary)' }}>مجوز ثبت سفارش</span>
            <StatusBadge code="NOT_AUTHORIZED" />
          </div>
        </div>
      </GlassCard>
    </div>
  );
}

export function PortfolioView() {
  return (
    <div className="dl-view-enter space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
            سبد و مواجهه معاملاتی (Portfolio Exposure)
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            در حال طراحی (فاز ۵ / 5D) — هیچ سفارش یا پوزیشن واقعی در این محیط وجود ندارد
          </p>
        </div>
        <StatusBadge code="MIRROR_ONLY" />
      </div>

      <GlassCard solid>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-muted)' }}>
              <tr>
                <th className="py-2 text-start font-medium">نماد (نمونه)</th>
                <th className="py-2 text-end font-medium">حجم نمونه</th>
                <th className="py-2 text-end font-medium">اسپرد نمونه</th>
                <th className="py-2 text-end font-medium">وضعیت داده</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--dl-border)' }}>
              {SAMPLE_MARKET_ROWS.slice(0, 3).map((r, i) => (
                <tr key={r.symbol}>
                  <td className="py-2.5 font-mono font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                    <bdi dir="ltr">{r.symbol}</bdi>
                  </td>
                  <td className="py-2.5 text-end font-mono tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
                    <bdi dir="ltr">{i === 0 ? '0.02' : i === 1 ? '0.01' : '0.00'}</bdi>
                  </td>
                  <td className="py-2.5 text-end font-mono tabular-nums" style={{ color: 'var(--dl-text-secondary)' }}>
                    <bdi dir="ltr">{r.spread}</bdi>
                  </td>
                  <td className="py-2.5 text-end">
                    <StatusBadge code={r.freshness} showCode={false} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  );
}

export function CalculatorPlaceholderView({ onExitToPhase2 }: { onExitToPhase2: () => void }) {
  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          ماشین‌حساب مالی (اصل منع منبع حقیقت دوم)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          طبق محدودیت‌های مصوب، هیچ موتور محاسبه ریسک جداگانه‌ای درون Design Lab ایجاد نشده است
        </p>
      </div>

      <GlassCard solid>
        <p className="text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
          ماشین‌حساب مرجع ریسک فاز ۱ (<bdi dir="ltr" className="font-mono">RiskCalculator</bdi> / <bdi dir="ltr" className="font-mono">riskMathV2.ts</bdi>) بدون تغییر درون داشبورد عملیاتی فاز ۲ (بخش «ابزار طراحی فاز ۱») حفظ شده است. مرجع نهایی محاسبات مالی همچنان هسته پایتون (<bdi dir="ltr" className="font-mono">P7</bdi>) خواهد بود.
        </p>
        <div className="mt-4">
          <button
            type="button"
            onClick={onExitToPhase2}
            className="rounded-lg px-4 py-2 text-xs font-medium"
            style={{ backgroundColor: 'var(--dl-accent)', color: 'var(--dl-accent-ink)' }}
          >
            بازگشت به داشبورد فاز ۲ و ابزار فاز ۱
          </button>
        </div>
      </GlassCard>
    </div>
  );
}

const AUDIT_COLUMNS: DataTableColumn<AuditEventSample>[] = [
  {
    id: 'id',
    headerFa: 'شناسه',
    sortable: true,
    sortValue: (r) => r.id,
    render: (r) => <bdi dir="ltr" className="font-mono font-semibold">{r.id}</bdi>,
  },
  {
    id: 'type',
    headerFa: 'نوع رویداد',
    sortable: true,
    sortValue: (r) => r.type,
    render: (r) => <bdi dir="ltr" className="font-mono text-[11px]">{r.type}</bdi>,
  },
  {
    id: 'summary',
    headerFa: 'شرح',
    render: (r) => <span>{r.summaryFa}</span>,
  },
  {
    id: 'status',
    headerFa: 'وضعیت',
    sortable: true,
    sortValue: (r) => r.status,
    render: (r) => <StatusBadge code={r.status} showCode={false} />,
  },
  {
    id: 'digest',
    headerFa: 'SHA-256',
    render: (r) => <CopyableTechnicalValue value={r.digestSha256} label="SHA-256" />,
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

export function AuditView() {
  const [filterType, setFilterType] = useState<string>('ALL');
  const rows =
    filterType === 'ALL'
      ? SAMPLE_AUDIT_EVENTS
      : SAMPLE_AUDIT_EVENTS.filter((e) => e.type === filterType);

  return (
    <div className="dl-view-enter space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
            گزارش‌ها و ممیزی (Audit &amp; Governance)
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            خط زمانی رویدادهای نمونه با شناسه‌های SHA-256 قابل انتخاب و کپی
          </p>
        </div>

        <div className="inline-flex flex-wrap gap-1 rounded-lg border p-1" style={{ borderColor: 'var(--dl-border)', backgroundColor: 'var(--dl-surface-inset)' }}>
          {['ALL', 'SECURITY', 'QUALIFICATION', 'POLICY', 'BINDING', 'REJECTION'].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setFilterType(t)}
              aria-pressed={filterType === t}
              className="rounded-md px-2.5 py-1 font-mono text-[11px]"
              style={{
                backgroundColor: filterType === t ? 'var(--dl-accent)' : 'transparent',
                color: filterType === t ? 'var(--dl-accent-ink)' : 'var(--dl-text-secondary)',
              }}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* Timeline */}
      <GlassCard solid>
        <h3 className="mb-4 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          خط زمانی تغییرناپذیر (نمونه)
        </h3>
        <ol className="space-y-4">
          {rows.map((ev) => (
            <li key={ev.id} className="flex flex-col gap-1.5 border-b pb-3 sm:flex-row sm:items-start sm:justify-between" style={{ borderColor: 'var(--dl-border)' }}>
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <bdi dir="ltr" className="font-mono font-semibold" style={{ color: 'var(--dl-text-primary)' }}>{ev.id}</bdi>
                  <span aria-hidden="true" style={{ color: 'var(--dl-text-muted)' }}>·</span>
                  <span style={{ color: 'var(--dl-text-secondary)' }}>{ev.actor}</span>
                  <span aria-hidden="true" style={{ color: 'var(--dl-text-muted)' }}>·</span>
                  <bdi dir="ltr" className="font-mono text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>{ev.timestampUtc}</bdi>
                </div>
                <p className="text-xs" style={{ color: 'var(--dl-text-primary)' }}>{ev.summaryFa}</p>
                <CopyableTechnicalValue value={ev.digestSha256} truncate={false} label="SHA-256" />
              </div>
              <div className="shrink-0">
                <StatusBadge code={ev.status} />
              </div>
            </li>
          ))}
        </ol>
      </GlassCard>

      <GlassCard>
        <DataTable
          rows={rows}
          columns={AUDIT_COLUMNS}
          searchPlaceholder="جستجو در رویدادهای ممیزی..."
          searchText={(r) => `${r.id} ${r.type} ${r.summaryFa} ${r.digestSha256}`}
          pageSize={5}
        />
      </GlassCard>
    </div>
  );
}

export function GovernanceView() {
  const eightStates = [
    { label: '۱. وضعیت اتصال MT5', status: 'DISCONNECTED' as const },
    { label: '۲. وضعیت Binding حساب', status: 'NOT_VERIFIED' as const },
    { label: '۳. اعتبار مشخصات بروکر', status: 'UNAVAILABLE' as const },
    { label: '۴. تازگی داده بازار', status: 'STALE' as const },
    { label: '۵. وضعیت PolicyGuard', status: 'VERIFIED' as const },
    { label: '۶. آمادگی عملیاتی (Gate B)', status: 'BLOCKED' as const },
    { label: '۷. مجوز معاملاتی', status: 'NOT_AUTHORIZED' as const },
    { label: '۸. مجوز اجرای سفارش', status: 'NOT_AUTHORIZED' as const },
  ];

  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          سیاست‌ها، حاکمیت و ایمنی مالی (Financial Safety UX)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          تفکیک اجباری هشت مفهوم ایمنی — هرگز نباید همه آن‌ها در یک نشان سبز «Connected» ادغام شوند
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {eightStates.map((s) => (
          <GlassCard key={s.label}>
            <div className="text-xs font-medium" style={{ color: 'var(--dl-text-secondary)' }}>
              {s.label}
            </div>
            <div className="mt-2.5">
              <StatusBadge code={s.status} />
            </div>
          </GlassCard>
        ))}
      </div>

      <GlassCard solid>
        <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
          واژه‌نامه رسمی وضعیت‌های ایمنی (Status Vocabulary)
        </h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {ALL_SAFETY_VOCABULARY.map((item) => (
            <div
              key={item.code}
              className="flex flex-wrap items-center justify-between gap-2 border-b pb-2.5 text-xs"
              style={{ borderColor: 'var(--dl-border)' }}
            >
              <StatusBadge code={item.code} />
              <span className="text-[11px]" style={{ color: 'var(--dl-text-secondary)' }}>
                {item.meaningFa}
              </span>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}

export function SystemOpsView() {
  const gates = [
    { gate: 'Gate A', phase: 'Phase 0', status: 'VERIFIED' as const },
    { gate: 'Gate B', phase: 'Phase 2 (MT5 Read-Only)', status: 'BLOCKED' as const },
    { gate: 'Gate C', phase: 'Phase 3 (P0/P7/P9)', status: 'NOT_VERIFIED' as const },
    { gate: 'Gate D/E', phase: 'Phase 4 (Execution)', status: 'NOT_AUTHORIZED' as const },
    { gate: 'Gate F', phase: 'Phase 5 (Research)', status: 'UNAVAILABLE' as const },
    { gate: 'Gate G/H', phase: 'Phase 7 (Demo / Live)', status: 'NOT_AUTHORIZED' as const },
  ];

  return (
    <div className="dl-view-enter space-y-6">
      <div>
        <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
          وضعیت سیستم و عملیات (System Operations)
        </h2>
        <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
          تفکیک صریح میان READY، DEGRADED، BLOCKED، NOT_VERIFIED و UNAVAILABLE
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <GlassCard solid>
          <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
            ماتریس سلامت زیرسیستم‌ها (نمونه)
          </h3>
          <div className="divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
            {SAMPLE_SUBSYSTEMS.map((s) => (
              <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <div>
                  <div className="font-medium" style={{ color: 'var(--dl-text-primary)' }}>{s.nameFa}</div>
                  <bdi dir="ltr" className="font-mono text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
                    {s.technicalName} · {s.checkedAtUtc}
                  </bdi>
                </div>
                <StatusBadge code={s.status} />
              </div>
            ))}
          </div>
        </GlassCard>

        <GlassCard solid>
          <h3 className="mb-3 border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
            وضعیت دروازه‌های انتشار (Gates A–H)
          </h3>
          <div className="divide-y text-xs" style={{ borderColor: 'var(--dl-border)' }}>
            {gates.map((g) => (
              <div key={g.gate} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <bdi dir="ltr" className="font-mono font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                    {g.gate}
                  </bdi>
                  <span className="ms-2 text-[11px]" style={{ color: 'var(--dl-text-secondary)' }}>
                    {g.phase}
                  </span>
                </div>
                <StatusBadge code={g.status} />
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </div>
  );
}
