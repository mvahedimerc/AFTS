# AFTS UI/UX Architecture Plan (Persian / RTL / Peyda)

**Status:** `DEFERRED BY SCOPE` (Documentation & Architecture Only — Full Production UI Rebuild Deferred Until Backend API Contracts Are Finalized)  
**Baseline:** Batch 1 — Schema `v2.0.0` (Python Authoritative Core + TypeScript Mirror `src/lib/riskMathV2.ts`)

---

## 1. Current State Inspection (`src/components/RiskCalculator.tsx`)
- Language / Direction: Currently English LTR.
- Disclaimer: Clearly marked `DEMO / REFERENCE CALCULATOR ONLY — NOT AUTHORITATIVE`.
- Canonical naming: Uses `freeMarginAfterBuffer` (no `ctx.free_margin` / `M_free`).
- Calculation engine: Uses v1 BigInt mirror (`src/lib/riskMath.ts`) for interactive preview; Batch 1 Schema v2.0.0 mirror now lives alongside it in `src/lib/riskMathV2.ts`.
- Known UI limitation: Profile summary preview still uses JS `Number(equity)` + `.toFixed(2)` for non-authoritative display percentages; production UI must consume pre-formatted exact decimal strings from backend API or `riskMathV2.ts`.

## 2. Target Localization, RTL & Typography Architecture
- **Language:** 100% Persian (`fa-IR`) for labels, navigation, banners, validation messages, rejection explanations, and empty states. Machine codes (`REJECT_*`, `ERR_*`, ISO-4217 codes, symbols, SHA-256 digests, RFC-3339 `Z` timestamps) remain LTR (`dir="ltr"` / `<bdi>` / `font-mono tabular-nums`).
- **Direction:** Root `<html lang="fa" dir="rtl">`; Tailwind logical properties (`ms-*`, `me-*`, `ps-*`, `pe-*`, `text-start`, `text-end`) replacing directional `ml-*`/`mr-*`/`left`/`right`.
- **Typography (`Peyda` / `Vazirmatn` Interim Fallback):** Peyda commercial license & `.woff2` assets are **NOT yet verified (`OWN-004` OPEN)**. Until licensed Peyda assets are supplied, **`Vazirmatn` (SIL OFL 1.1)** is the approved legal interim fallback font (`'Vazirmatn', system-ui, sans-serif`; upgrade target: `'Peyda', 'Vazirmatn', system-ui, sans-serif` — zero unauthorized CDN hotlinking). Use `font-variant-numeric: tabular-nums` for financial tables and monospace `JetBrains Mono` / `ui-monospace` strictly for digests, codes, and symbol pairs.
- **Number Formatting:** Exact decimal strings preserved from backend without IEEE-754 parsing; Persian numerals optional display preference ONLY for prose, Western ASCII digits (`0-9`) MANDATORY for all trade inputs, lot sizes, prices, SL/TP, and monetary audit fields to prevent entry ambiguity.

## 3. Design Tokens & Visual Safety States
- **Palette:** High-contrast institutional light/dark tokens separating neutral analytics from safety-critical execution states.
- **Mandatory Execution Mode Badges (Never Hidden):**
  - `DEMO_ONLY` (Amber) — Demo simulation or sandbox mode.
  - `NOT_AUTHORIZED` (Slate/Red) — Phase 2/Live disabled or policy latch `UNINITIALIZED`.
  - `POLICY_COMPROMISED` (Critical Red, blocking modal/banner) — Kill latch tripped; all risk requests disabled until process restart.
  - `MIRROR_ONLY` (Indigo/Neutral) — Frontend preview only; never authorizes orders.
- **Zero False Comfort:** Never render green "Ready to Trade" indicators when MT5 is disconnected, broker spec is stale, or policy integrity is unverified.

## 4. Information Architecture & Planned Views (Post-API Freeze)
1. **Command Overview (`داشبورد ریسک`)**: Account currency, equity, `free_margin_after_buffer`, profile limits, policy state (`UNINITIALIZED` / `VERIFIED` / `COMPROMISED`), MT5 connection banner.
2. **Risk Evaluation Workbench (`ماشین‌حساب ریسک v2.0.0`)**: Explicit `Money(amount, currency)` inputs, broker spec snapshot metadata, FX quote binding inspector (DIRECT `ASK` / INVERSE `BID`, priority rank, source), 8 per-lot cost breakdown + itemized ticket-level fixed order costs, deterministic sorted rejection detail table (`priority_rank`, `code`, `category`, `cause`, `field_name`).
3. **Rejection & Audit Explorer (`گزارش رد و ممیزی`)**: Searchable log of `evaluation_digest_sha256`, `policy_content_sha256`, `authority_tag`, rejection cause taxonomy across the 43 official codes.
4. **Governance & Policy Viewer (`سیاست حاکمیت`)**: Read-only display of immutable policy version, SHA-256 TrustAnchor match status, active ISO-4217 allowlist (`list-one-2026-09-17.xml`), broker symbol mappings, Single-Worker lock status.

### Batch 2 Sitemap & Capability Caveats (`ADR-0012`)
- **No final UI build in `B2.0`** — final Persian RTL UI build is deferred to `B2.6` / Phase 6.
- **UI is strictly non-authoritative (`ADR-0006`):** Python `P7/P9` remains the sole decision authority; client calculations are mirror previews only.
- **Market Data:** Marked **DISCONNECTED / NO BROKER FEED** until Phase 2 MT5 read-only integration is authorized on Windows.
- **Research (`P11`) & Execution Controls:** Explicitly **DISABLED / NOT IMPLEMENTED** in Batch 2 (`TRADING_AUTHORIZED = false`). Never render fake charts, backtests, or enabled order buttons.

## 5. Backend Contract Alignment & Test Plan
- All UI requests/responses bind to Schema `v2.0.0` JSON with exact decimal strings and RFC-3339 trailing-`Z` UTC timestamps.
- Planned automated verification (once UI overhaul is authorized):
  - RTL visual regression snapshots (390px mobile + 1440px desktop).
  - Keyboard navigation, focus rings, ARIA live announcements for `POLICY_COMPROMISED` and rejection summaries, WCAG AA contrast checks.
  - Mixed-direction `<bdi>` checks ensuring `-0.01`, `EUR/GBP`, `2026-12-24T12:00:00Z`, and SHA-256 hashes never invert in RTL layout.
