import { SAMPLE_AI_EVIDENCE_GROUPS, SAMPLE_CALIBRATION_POINTS } from '../syntheticData';
import { CalibrationChart } from '../components/Charts';
import { ChartCard, GlassCard, StatusBadge } from '../components/Primitives';

export function AiResearchView() {
  return (
    <div className="dl-view-enter space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--dl-text-primary)' }}>
            مرکز پژوهش و هوش مصنوعی (AI Research Center)
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: 'var(--dl-text-secondary)' }}>
            هنوز پیاده‌سازی نشده (فاز ۵ / 5E–5G) — هیچ مدل هوش مصنوعی اختیار تغییر ریسک یا ارسال سفارش ندارد
          </p>
        </div>
        <StatusBadge code="NOT_AUTHORIZED" />
      </div>

      {/* Explicit epistemic separation */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {SAMPLE_AI_EVIDENCE_GROUPS.map((grp) => (
          <GlassCard key={grp.category} hover>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-xs font-semibold" style={{ color: 'var(--dl-text-primary)' }}>
                {grp.category}
              </h3>
              <StatusBadge code={grp.status} showCode={false} />
            </div>
            <p className="mt-2.5 text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
              {grp.textFa}
            </p>
            <div className="mt-3 border-t pt-2 text-[11px]" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-muted)' }}>
              {grp.uncertaintyFa}
            </div>
          </GlassCard>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard
          titleFa="نمودار کالیبراسیون اطمینان مدل (Confidence Calibration)"
          subtitleFa="برآورد همراه با عدم قطعیت — نه قطعیت"
        >
          <div className="flex justify-center">
            <CalibrationChart points={SAMPLE_CALIBRATION_POINTS} />
          </div>
        </ChartCard>

        <GlassCard solid>
          <h3 className="border-b pb-3 text-sm font-semibold" style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}>
            گزارش چالش مستقل (Independent Challenge)
          </h3>
          <div className="mt-4 space-y-3 text-xs leading-relaxed" style={{ color: 'var(--dl-text-secondary)' }}>
            <p>
              در معماری AFTS (فاز 5F)، نقش چالشگر مستقل موظف است فرضیات، محدودیت‌های داده، ریسک برازش بیش‌ازحد (Overfitting) و عدم قطعیت مدل را به‌صورت شفاف نمایش دهد.
            </p>
            <div className="border-t pt-3" style={{ borderColor: 'var(--dl-border)' }}>
              <div className="font-medium" style={{ color: 'var(--dl-text-primary)' }}>
                وضعیت پایش انحراف مدل (Drift Monitor):
              </div>
              <div className="mt-1">
                <StatusBadge code="UNAVAILABLE" />
              </div>
            </div>
          </div>
        </GlassCard>
      </div>
    </div>
  );
}
