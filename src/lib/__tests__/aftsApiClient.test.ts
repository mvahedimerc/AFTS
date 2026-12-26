import { describe, expect, it, vi } from 'vitest';
import {
  extractSafetyViolation,
  getJson,
  isLoopbackUrl,
  normalizeBaseUrl,
  redactLogin,
} from '../aftsApiClient';
import { computeExactDecimalDiff } from '../formatters';

function mockJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

describe('aftsApiClient', () => {
  it('enforces GET-only method with no-store cache', async () => {
    const fetchSpy = vi.fn<typeof fetch>(async () => mockJsonResponse({ status: 'ok' }, 200));
    const res = await getJson<{ status: string }>('http://127.0.0.1:8000', '/health', {
      fetchImpl: fetchSpy,
    });
    expect(res.kind).toBe('ok');
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe('http://127.0.0.1:8000/health');
    expect(init?.method).toBe('GET');
    expect(init?.cache).toBe('no-store');
  });

  it('classifies HTTP 503 with readiness_state as fail_closed', async () => {
    const fetchSpy = vi.fn<typeof fetch>(async () =>
      mockJsonResponse(
        {
          ok: false,
          readiness_state: 'NOT_CONFIGURED',
          error: { code: 'NO_QUALIFICATION_REPORT', message: 'missing report' },
          trading_authorized: false,
          execution_enabled: false,
          phase_4_execution: 'NOT_AUTHORIZED',
          demo_order_permission: false,
          live_order_permission: false,
        },
        503
      )
    );
    const res = await getJson('http://127.0.0.1:8000', '/v1/qualification/latest', {
      fetchImpl: fetchSpy,
    });
    expect(res.kind).toBe('fail_closed');
    if (res.kind === 'fail_closed') {
      expect(res.httpStatus).toBe(503);
      expect(res.readinessState).toBe('NOT_CONFIGURED');
      expect(res.code).toBe('NO_QUALIFICATION_REPORT');
      expect(res.safetyViolation).toBeNull();
    }
  });

  it('classifies HTTP 400 as http_error', async () => {
    const fetchSpy = vi.fn<typeof fetch>(async () =>
      mockJsonResponse(
        { error: { code: 'INVALID_SYMBOL', message: 'bad symbol' } },
        400
      )
    );
    const res = await getJson('http://127.0.0.1:8000', '/v1/mt5/quotes/BAD!', {
      fetchImpl: fetchSpy,
    });
    expect(res.kind).toBe('http_error');
    if (res.kind === 'http_error') {
      expect(res.httpStatus).toBe(400);
      expect(res.code).toBe('INVALID_SYMBOL');
    }
  });

  it('classifies network failures as unavailable (never silent success)', async () => {
    const fetchSpy = vi.fn<typeof fetch>(async () => {
      throw new TypeError('Failed to fetch');
    });
    const res = await getJson('http://127.0.0.1:8000', '/health', {
      fetchImpl: fetchSpy,
    });
    expect(res.kind).toBe('unavailable');
    if (res.kind === 'unavailable') {
      expect(res.code).toBe('NETWORK_ERROR');
    }
  });

  it('classifies aborted requests as TIMEOUT', async () => {
    const fetchSpy = vi.fn<typeof fetch>(
      async (_url, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'));
          });
        })
    );
    const res = await getJson('http://127.0.0.1:8000', '/health', {
      fetchImpl: fetchSpy,
      timeoutMs: 25,
    });
    expect(res.kind).toBe('unavailable');
    if (res.kind === 'unavailable') {
      expect(res.code).toBe('TIMEOUT');
    }
  });

  it('rejects invalid URLs and embedded credentials', () => {
    expect(normalizeBaseUrl('ftp://127.0.0.1:8000')).toBeNull();
    expect(normalizeBaseUrl('http://user:pass@127.0.0.1:8000')).toBeNull();
    expect(normalizeBaseUrl('http://127.0.0.1:8000/')).toBe('http://127.0.0.1:8000');
  });

  it('detects loopback vs non-loopback URLs accurately', () => {
    expect(isLoopbackUrl('http://127.0.0.1:8000')).toBe(true);
    expect(isLoopbackUrl('http://localhost:8000')).toBe(true);
    expect(isLoopbackUrl('http://[::1]:8000')).toBe(true);
    expect(isLoopbackUrl('https://example.com:8000')).toBe(false);
  });

  it('redacts MT5 account logins to ***<last3>', () => {
    expect(redactLogin(null)).toBe('NOT_CONFIGURED');
    expect(redactLogin('')).toBe('NOT_CONFIGURED');
    expect(redactLogin('12')).toBe('***');
    expect(redactLogin('987654')).toBe('***654');
    expect(redactLogin('***654')).toBe('***654');
    expect(redactLogin('NOT_CONFIGURED')).toBe('NOT_CONFIGURED');
  });

  it('detects tampered immutable safety invariants', () => {
    expect(
      extractSafetyViolation({
        trading_authorized: false,
        execution_enabled: false,
        phase_4_execution: 'NOT_AUTHORIZED',
        demo_order_permission: false,
        live_order_permission: false,
      })
    ).toBeNull();
    expect(extractSafetyViolation({ trading_authorized: true })).toContain('trading_authorized');
    expect(extractSafetyViolation({ execution_enabled: true })).toContain('execution_enabled');
    expect(extractSafetyViolation({ phase_4_execution: 'AUTHORIZED' })).toContain('phase_4_execution');
    expect(extractSafetyViolation({ demo_order_permission: true })).toContain('demo_order_permission');
    expect(extractSafetyViolation({ live_order_permission: true })).toContain('live_order_permission');
  });

  it('computes exact decimal spread without float drift and flags inverted quotes', () => {
    expect(computeExactDecimalDiff('1.10005', '1.09995')).toEqual({
      diffText: '0.0001',
      isInverted: false,
    });
    expect(computeExactDecimalDiff('1.09990', '1.10005')).toEqual({
      diffText: '-0.00015',
      isInverted: true,
    });
    expect(computeExactDecimalDiff(null, '1.1')).toBeNull();
  });
});
