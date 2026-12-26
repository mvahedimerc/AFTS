import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { DesignLabApp } from '../../design-lab/DesignLabApp';
import { SYNTHETIC_WATERMARK_LABEL } from '../../design-lab/syntheticData';
import type { DesignLabTheme, DesignLabViewId } from '../../design-lab/types';

const noop = () => undefined;

describe('AFTS Design Lab — isolation, safety, themes, and RTL SSR checks', () => {
  it('always displays the permanent synthetic watermark and all 5 immutable safety flags', () => {
    const html = renderToStaticMarkup(
      <DesignLabApp onExitToPhase2={noop} initialView="overview" initialTheme="midnight-glass" />
    );

    expect(html).toContain(SYNTHETIC_WATERMARK_LABEL);
    expect(html).toContain('TRADING_AUTHORIZED');
    expect(html).toContain('EXECUTION_ENABLED');
    expect(html).toContain('PHASE_4_EXECUTION');
    expect(html).toContain('NOT_AUTHORIZED');
    expect(html).toContain('DEMO_ORDER_PERMISSION');
    expect(html).toContain('LIVE_ORDER_PERMISSION');
    expect(html).toContain('dir="rtl"');
  });

  it('contains zero trading execution button labels across views', () => {
    const views: DesignLabViewId[] = [
      'overview',
      'performance',
      'account',
      'market',
      'ai-research',
      'risk',
      'calculator',
      'portfolio',
      'audit',
      'governance',
      'system',
      'components',
      'settings',
    ];

    for (const view of views) {
      const html = renderToStaticMarkup(
        <DesignLabApp onExitToPhase2={noop} initialView={view} initialTheme="midnight-glass" />
      );
      expect(html).toContain(SYNTHETIC_WATERMARK_LABEL);
      expect(html).not.toMatch(/<button[^>]*>[^<]*(PLACE ORDER|CLOSE POSITION|\bBUY\b|\bSELL\b)[^<]*<\/button>/i);
    }
  });

  it('renders all three themes cleanly with scoped data-dl-theme attribute', () => {
    const themes: DesignLabTheme[] = ['midnight-glass', 'arctic-light', 'obsidian-pro'];

    for (const theme of themes) {
      const html = renderToStaticMarkup(
        <DesignLabApp onExitToPhase2={noop} initialView="overview" initialTheme={theme} />
      );
      expect(html).toContain(`data-dl-theme="${theme}"`);
      expect(html).toContain('dl-root');
    }
  });

  it('isolates BiDi technical stress-test values in the Design System showcase view', () => {
    const html = renderToStaticMarkup(
      <DesignLabApp onExitToPhase2={noop} initialView="components" initialTheme="arctic-light" />
    );

    expect(html).toContain('-0.01');
    expect(html).toContain('0.03');
    expect(html).toContain('EUR/GBP');
    expect(html).toContain('2026-12-24T12:00:00Z');
    expect(html).toContain('dir="ltr"');
  });
});
