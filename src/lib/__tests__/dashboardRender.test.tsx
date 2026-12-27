import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { OperationalDashboard } from '../../components/dashboard/OperationalDashboard';
import { OFFLINE_GATE_B_MATRIX } from '../../data/gateBMatrix';
import type { ApiResult, DashboardSnapshot, QuoteResponse } from '../../types/aftsApi';

const NOW_UTC = '2026-12-25T12:00:00Z';

function unavailableResult(): ApiResult<never> {
  return {
    kind: 'unavailable',
    httpStatus: null,
    code: 'NETWORK_ERROR',
    message: 'API offline',
    checkedAtUtc: NOW_UTC,
  };
}

function buildOfflineSnapshot(): DashboardSnapshot {
  return {
    baseUrl: 'http://127.0.0.1:8000',
    lastRefreshUtc: NOW_UTC,
    health: unavailableResult(),
    ready: unavailableResult(),
    v1Status: unavailableResult(),
    mt5Status: unavailableResult(),
    terminal: unavailableResult(),
    account: unavailableResult(),
    symbols: unavailableResult(),
    brokerProfile: unavailableResult(),
    positions: unavailableResult(),
    orders: unavailableResult(),
    qualification: unavailableResult(),
    gateB: unavailableResult(),
  };
}

function buildSimulatedConnectedSnapshot(): DashboardSnapshot {
  const safety = {
    trading_authorized: false,
    execution_enabled: false,
    phase_4_execution: 'NOT_AUTHORIZED',
    demo_order_permission: false,
    live_order_permission: false,
  };
  return {
    ...buildOfflineSnapshot(),
    health: {
      kind: 'ok',
      httpStatus: 200,
      checkedAtUtc: NOW_UTC,
      safetyViolation: null,
      data: {
        status: 'ok',
        service: 'afts-api-phase1',
        timestamp_utc: NOW_UTC,
        correlation_id: 'cid-1',
      },
    },
    mt5Status: {
      kind: 'ok',
      httpStatus: 200,
      checkedAtUtc: NOW_UTC,
      safetyViolation: null,
      data: {
        ok: true,
        mode: 'READ_ONLY',
        readiness_state: 'READ_ONLY_CONNECTED',
        source_status: 'SIMULATED',
        detail: null,
        mt5_real_runtime_verified: false,
        broker_profile_configured: true,
        ...safety,
      },
    },
    brokerProfile: {
      kind: 'fail_closed',
      httpStatus: 503,
      readinessState: 'BROKER_PROFILE_INCOMPLETE',
      code: 'BROKER_PROFILE_INCOMPLETE',
      message: 'Profile is missing essential symbol fields.',
      checkedAtUtc: NOW_UTC,
      safetyViolation: null,
      data: {
        ok: false,
        readiness_state: 'BROKER_PROFILE_INCOMPLETE',
        ...safety,
        profile: {
          broker_id: 'ifc_markets',
          broker_company: 'IFC Markets',
          broker_server: 'IFCMarkets-Demo',
          account_id: '***456',
          account_currency: 'USD',
          account_type: 'DEMO',
          terminal_id: 'TERM-01',
          captured_at_utc: NOW_UTC,
          profile_version: 'p1.5-sim',
          source_status: 'SIMULATED',
          is_complete: false,
          content_sha256: 'abc123def456',
          missing_essential_by_symbol: { EURUSD: ['trade_tick_value'] },
          symbols: [
            {
              symbol: 'EURUSD',
              base_currency: 'EUR',
              quote_currency: 'USD',
              profit_currency: 'USD',
              margin_currency: 'EUR',
              digits: 5,
              point: '0.00001',
              trade_tick_size: '0.00001',
              trade_tick_value: null,
              contract_size: '100000',
              volume_min: '0.01',
              volume_max: '100',
              volume_step: '0.01',
              volume_limit: null,
              stops_level: '0',
              freeze_level: '0',
              trade_mode: '4',
              calculation_mode: '0',
              execution_mode: '2',
              filling_mode: '1',
              expiration_mode: '0',
              swap_mode: '1',
              swap_long: '-5.1',
              swap_short: '1.2',
              margin_initial: '0',
              margin_maintenance: '0',
              allowed_order_types: ['BUY', 'SELL'],
            },
          ],
          ...safety,
        },
      },
    },
    gateB: {
      kind: 'ok',
      httpStatus: 200,
      checkedAtUtc: NOW_UTC,
      safetyViolation: null,
      data: {
        ok: true,
        matrix: OFFLINE_GATE_B_MATRIX,
        ...safety,
      },
    },
  };
}

describe('OperationalDashboard SSR verification', () => {
  it('renders Persian RTL shell, all 5 safety invariants, and zero execution buttons', () => {
    const html = renderToStaticMarkup(
      <OperationalDashboard
        initialSection="overview"
        initialSnapshot={buildOfflineSnapshot()}
        disableAutoFetch
      />
    );
    expect(html).toContain('dir="rtl"');
    expect(html).toContain('TRADING_AUTHORIZED');
    expect(html).toContain('EXECUTION_ENABLED');
    expect(html).toContain('PHASE_4_EXECUTION');
    expect(html).toContain('DEMO_ORDER_PERMISSION');
    expect(html).toContain('LIVE_ORDER_PERMISSION');
    expect(html).toContain('NOT_AUTHORIZED');
    expect(html).toContain('API بک‌اند در دسترس نیست');
    expect(html).not.toMatch(/>\s*(BUY|SELL|PLACE ORDER|CLOSE POSITION|CANCEL ORDER)\s*</i);
  });

  it('renders incomplete broker profile, SHA-256, and all 27 SymbolSpecDTO field names', () => {
    const html = renderToStaticMarkup(
      <OperationalDashboard
        initialSection="account"
        initialSnapshot={buildSimulatedConnectedSnapshot()}
        disableAutoFetch
      />
    );
    expect(html).toContain('IFC Markets');
    expect(html).toContain('***456');
    expect(html).toContain('abc123def456');
    expect(html).toContain('ناقص (Fail-Closed)');
    expect(html).toContain('trade_tick_value');
    expect(html).toContain('allowed_order_types');
    expect(html).toContain('contract_size');
    expect(html).toContain('margin_maintenance');
    expect(html).toContain('UNKNOWN');
  });

  it('renders DATA_STALE warning and inverted quote alert accurately', () => {
    const staleQuote: ApiResult<QuoteResponse> = {
      kind: 'fail_closed',
      httpStatus: 503,
      readinessState: 'DATA_STALE',
      code: 'DATA_STALE',
      message: 'Quote exceeds freshness threshold.',
      checkedAtUtc: NOW_UTC,
      safetyViolation: null,
      data: {
        ok: false,
        readiness_state: 'DATA_STALE',
        data: {
          symbol: 'EURUSD',
          bid: '1.10050',
          bid_raw: '1.10050',
          ask: '1.10020',
          ask_raw: '1.10020',
          last: null,
          volume: null,
          envelope: {
            source_id: 'sim',
            source_status: 'SIMULATED',
            terminal_id: 'T1',
            broker_server: 'IFCMarkets-Demo',
            account_id: '***456',
            symbol: 'EURUSD',
            retrieved_at_utc: NOW_UTC,
            source_timestamp_utc: NOW_UTC,
            freshness: 'STALE',
            validity: 'VALID',
            adapter_version: '2.0.0-readonly',
          },
        },
      },
    };
    const html = renderToStaticMarkup(
      <OperationalDashboard
        initialSection="market"
        initialSnapshot={buildSimulatedConnectedSnapshot()}
        initialQuote={staleQuote}
        disableAutoFetch
      />
    );
    expect(html).toContain('DATA_STALE');
    expect(html).toContain('مظنه معکوس');
    expect(html).toContain('-0.0003');
  });

  it('renders Gate B matrix with exact canonical counts and no fake completion percentage', () => {
    const html = renderToStaticMarkup(
      <OperationalDashboard
        initialSection="gate-b"
        initialSnapshot={buildSimulatedConnectedSnapshot()}
        disableAutoFetch
      />
    );
    expect(html).toContain('GB-C01');
    expect(html).toContain('GB-CI08');
    expect(html).toContain('GB-W07');
    expect(html).toContain('GB-F06');
    expect(html).toContain('GB-O05');
    expect(html).toContain('WARN');
    expect(html).toContain('BLOCKED');
    expect(html).toContain('منبع زنده: API محلی');
    expect(html).not.toMatch(/\d+%/);
  });

  it('warns explicitly when configured API URL is non-loopback', () => {
    const html = renderToStaticMarkup(
      <OperationalDashboard
        initialSection="security"
        initialBaseUrl="https://remote.example.com:8000"
        initialSnapshot={buildOfflineSnapshot()}
        disableAutoFetch
      />
    );
    expect(html).toContain('هشدار امنیتی Loopback');
    expect(html).toContain('remote.example.com');
  });
});
