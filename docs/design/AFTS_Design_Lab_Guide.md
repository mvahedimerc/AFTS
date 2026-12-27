# AFTS Design Lab — Isolated UI/UX System Guide

> **Scope & Isolation:** Everything in `/src/design-lab/` is an isolated, synthetic-data UI/UX design preview (`پیش‌نمایش طراحی — داده‌های نمونه و غیرواقعی`). It does **not** alter the Phase 2 Operational Dashboard (`src/components/dashboard/*`), backend services, API contracts, MT5 adapters, financial math engines, or safety invariants.

---

## 1. Entry & Route Isolation

- **Routes:** `/design-lab` and `#design-lab` (lazy-loaded via `React.lazy` + `Suspense` in `src/App.tsx` so Phase 2 initial bundle stays minimal).
- **Zero Operational Effects:** No `fetch`, WebSocket, MT5, database, or trading execution calls exist inside `src/design-lab/`.
- **Persistence:** Only non-sensitive UI preferences (theme, density, prose numeral mode, reduced-motion preview, sidebar collapse) are saved in `localStorage` under `afts_design_lab_prefs_v1`.

---

## 2. Three Scoped Themes

All Design Lab tokens are scoped strictly under `.dl-root[data-dl-theme="..."]` in `src/index.css` so nothing leaks into the Phase 2 Operational Dashboard.

| Theme ID | Name | Surface Character | Intended Role |
| --- | --- | --- | --- |
| `midnight-glass` | Midnight Glass | Deep navy ambient canvas (`#07111f`) + controlled glass chrome | Primary institutional dark mode |
| `arctic-light` | Arctic Light | Crisp light slate canvas (`#f3f6fb`) + crisp white analytical surfaces | Executive light mode |
| `obsidian-pro` | Obsidian Pro | Neutral institutional charcoal (`#090b0f`) + minimal ambient tint | High-density dark desk mode |

### Glassmorphism Fallback Strategy
- `.dl-glass` and `.dl-glass-elevated` default to solid opaque surfaces (`var(--dl-surface-solid)` / `var(--dl-surface-glass-strong)`) and progressively enhance with `backdrop-filter: blur(16px|20px)` inside `@supports`.
- Dense analytical tables, correlation matrices, financial figures, and primary safety strips intentionally use `.dl-solid` surfaces for maximum legibility.

---

## 3. Typography, Persian RTL & BiDi Rules

- **Direction:** `dir="rtl"` root shell using logical CSS properties (`start`/`end`, `ps`/`pe`, `border-e`, `insetInlineStart`).
- **Font Stack:** `"Peyda", "Vazirmatn", "Noto Sans Arabic", "Tahoma", "Segoe UI", system-ui, sans-serif`.
- **Font License Status (`OWN-004`):** Licensed `.woff2` files for `Peyda` are **NOT bundled** yet (zero unlicensed CDN links or hotlinks). `src/index.css` declares weight-matched `@font-face` rules (`400` Regular, `500` Medium, `600` SemiBold, `700` Bold) using `local()` only so any locally installed licensed `Peyda` works immediately without 404 errors, falling back cleanly to `Vazirmatn` / system fonts. When the owner supplies licensed webfont files, drop them into `public/fonts/peyda/`:
  - `PeydaWeb-Regular.woff2` (`400`)
  - `PeydaWeb-Medium.woff2` (`500`)
  - `PeydaWeb-SemiBold.woff2` (`600`)
  - `PeydaWeb-Bold.woff2` (`700`)
- **BiDi Isolation:** Technical tokens, signed numbers (`-0.01`, `0.03`), currency pairs (`EUR/GBP`), ISO timestamps (`2026-12-24T12:00:00Z`), and SHA-256 hashes must always be wrapped in `<bdi dir="ltr" className="font-mono tabular-nums">`.
- **Monospace:** Financial figures use `tabular-nums` so columns align strictly vertically.

---

## 4. Component Architecture & Usage Rules

- **Location:** `src/design-lab/`
  - `types.ts` — Strongly typed view IDs, theme/density enums, and synthetic DTOs.
  - `syntheticData.ts` — 100% synthetic sample data with safety flag descriptors (`flagName`/`displayValue` naming kept free of secret-like patterns).
  - `components/Primitives.tsx` — `GlassCard`, `KPIStatCard`, `ChartCard`, `StatusBadge`, `DataFreshnessIndicator`, `Tooltip`, `CopyableTechnicalValue`, `LoadingSkeleton`, `EmptyState`, `ErrorState`, `ThemeSwitcher`, `DesignLabSafetyBar`, `Modal`, `ConfirmationDialog`.
  - `components/Charts.tsx` — Hand-crafted accessible SVG charts (Equity/Drawdown with range + strategy comparison, Monthly Heatmap, Candlestick multi-TF, Horizontal Bar, Correlation Matrix, Stacked Cost Chart, Histogram, Calibration Curve).
  - `components/DataTable.tsx` — Sticky header, sortable columns, search, column visibility toggle, pagination, and visual-only export preview notice.
  - `views/*` — 13 interactive views covering Overview, Performance, Account, Market, AI Research, Risk, Calculator placeholder (delegates to Phase 1 without duplicating math), Portfolio, Audit, Governance, System Ops, Component Showcase, and Settings.

### Anti-Clutter & Semantic Discipline
- **No decorative pulsing dots** or fake "live" indicators on synthetic data.
- **Unboxed inline status indicators** (`StatusBadge`: icon + text label) rather than rounded pill walls.
- **Explicit 8-state separation:** `Connected`, `Authenticated`, `Account Verified`, `Market Data Fresh`, `Data Validated`, `Risk Approved`, `Policy Authorized`, and `Execution Enabled` are displayed independently — never collapsed into one green indicator.

---

## 5. Financial Safety UX Rules

1. The permanent synthetic watermark **`پیش‌نمایش طراحی — داده‌های نمونه و غیرواقعی`** stays visible at the top of every Design Lab view.
2. All 5 immutable safety flags are always visible in `DesignLabSafetyBar`:
   - `TRADING_AUTHORIZED = false`
   - `EXECUTION_ENABLED = false`
   - `PHASE_4_EXECUTION = NOT_AUTHORIZED`
   - `DEMO_ORDER_PERMISSION = false`
   - `LIVE_ORDER_PERMISSION = false`
3. Zero order-entry or execution controls (`BUY`, `SELL`, `PLACE ORDER`, `CLOSE POSITION`, broker login forms) appear anywhere in the Design Lab.
4. Machine-learning / AI research view (`AiResearchView`) enforces epistemic separation between `Observed`, `Model Output`, `Policy`, `Hypothesis`, and `Historical`.

---

## 6. Motion & Reduced-Motion Budget

- Transitions use `cubic-bezier(0.16, 1, 0.3, 1)` within `150ms–280ms` (`--dl-dur-fast/base/slow`).
- No perpetual ambient wobble, neon glow flicker, or bounce springs.
- Both OS-level `@media (prefers-reduced-motion: reduce)` and the in-app `reduceMotionPreview` toggle clamp animations and transitions to `0.01ms`.

---

## 7. Responsive Breakpoints

- Target layout widths: `390px` (mobile drawer, single-column KPI grid), `768px` (tablet 2-column grid), `1440px` (desktop collapsible right-side sidebar + 4-column KPIs), `1920px` (`max-w-[1920px]` container).
- Note: Interactive viewport layout is coded with responsive Tailwind breakpoints, while real browser screenshot verification across `390/768/1440/1920px` remains **`NOT VERIFIED`** in this environment until executed on a headless or desktop browser.
