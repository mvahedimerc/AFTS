import type {
  AccountResponse,
  ApiResult,
  BrokerProfileResponse,
  DashboardSnapshot,
  GateBMatrixResponse,
  HealthResponse,
  Mt5StatusResponse,
  OrdersResponse,
  PositionsResponse,
  QualificationReportResponse,
  QuoteResponse,
  ReadyResponse,
  SafetyInvariants,
  SymbolInfoResponse,
  SymbolsResponse,
  TerminalResponse,
  V1StatusResponse,
} from '../types/aftsApi';

export const DEFAULT_AFTS_API_BASE_URL = 'http://127.0.0.1:8000';
export const API_BASE_URL_STORAGE_KEY = 'afts_phase2_api_base_url';
export const DEFAULT_REQUEST_TIMEOUT_MS = 6000;

export function getInitialApiBaseUrl(): string {
  const envUrl =
    typeof import.meta !== 'undefined' && import.meta.env?.VITE_AFTS_API_BASE_URL
      ? String(import.meta.env.VITE_AFTS_API_BASE_URL).trim()
      : '';
  if (typeof window !== 'undefined') {
    try {
      const saved = window.localStorage.getItem(API_BASE_URL_STORAGE_KEY);
      if (saved && normalizeBaseUrl(saved)) {
        return normalizeBaseUrl(saved) as string;
      }
    } catch {
      // Ignore storage access errors in restricted iframes.
    }
  }
  return normalizeBaseUrl(envUrl) ?? DEFAULT_AFTS_API_BASE_URL;
}

export function saveApiBaseUrl(rawUrl: string): string | null {
  const normalized = normalizeBaseUrl(rawUrl);
  if (!normalized) return null;
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(API_BASE_URL_STORAGE_KEY, normalized);
    } catch {
      // Non-fatal in restricted storage environments.
    }
  }
  return normalized;
}

export function normalizeBaseUrl(rawUrl: string): string | null {
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return null;
    }
    if (parsed.username || parsed.password) {
      return null;
    }
    return parsed.origin + parsed.pathname.replace(/\/+$/, '');
  } catch {
    return null;
  }
}

export function isLoopbackUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    const host = parsed.hostname.toLowerCase();
    return host === '127.0.0.1' || host === 'localhost' || host === '::1' || host === '[::1]';
  } catch {
    return false;
  }
}

export function redactLogin(login: string | null | undefined): string {
  if (!login) return 'NOT_CONFIGURED';
  const cleaned = String(login).trim();
  if (!cleaned) return 'NOT_CONFIGURED';
  if (
    cleaned === 'NOT_CONFIGURED' ||
    cleaned === 'REDACTED_SUPPLIED' ||
    cleaned === 'UNKNOWN'
  ) {
    return cleaned;
  }
  if (cleaned.startsWith('***')) return cleaned;
  if (cleaned.length <= 3) return '***';
  return `***${cleaned.slice(-3)}`;
}

export function extractSafetyViolation(payload: unknown): string | null {
  if (!payload || typeof payload !== 'object') return null;
  const obj = payload as SafetyInvariants & { trading_enabled?: boolean; live_mode_allowed?: boolean };
  if (obj.trading_authorized === true) return 'نقض سیاست: trading_authorized=true';
  if (obj.execution_enabled === true) return 'نقض سیاست: execution_enabled=true';
  if (obj.demo_order_permission === true) return 'نقض سیاست: demo_order_permission=true';
  if (obj.live_order_permission === true) return 'نقض سیاست: live_order_permission=true';
  if (obj.phase_4_execution !== undefined && obj.phase_4_execution !== 'NOT_AUTHORIZED') {
    return 'نقض سیاست: phase_4_execution!=NOT_AUTHORIZED';
  }
  if (obj.trading_enabled === true) return 'نقض سیاست: trading_enabled=true';
  if (obj.live_mode_allowed === true) return 'نقض سیاست: live_mode_allowed=true';
  return null;
}

export interface RequestOptions {
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/**
 * Strict GET-only HTTP client for the AFTS Phase 2 read-only API.
 * Never submits mutating HTTP verbs and never fabricates fallback data.
 */
export async function getJson<T>(
  baseUrl: string,
  path: string,
  options: RequestOptions = {}
): Promise<ApiResult<T>> {
  const checkedAtUtc = new Date().toISOString();
  const normalizedBase = normalizeBaseUrl(baseUrl);
  if (!normalizedBase) {
    return {
      kind: 'unavailable',
      httpStatus: null,
      code: 'INVALID_URL',
      message: 'آدرس پایه API معتبر نیست (باید با http:// یا https:// شروع شود و بدون اعتبارنامه باشد).',
      checkedAtUtc,
    };
  }
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  const fullUrl = `${normalizedBase}${cleanPath}`;
  const fetchFn = options.fetchImpl ?? globalThis.fetch;
  const timeoutMs = options.timeoutMs ?? DEFAULT_REQUEST_TIMEOUT_MS;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetchFn(fullUrl, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      signal: controller.signal,
    });

    const contentType = response.headers.get('content-type') ?? '';
    let parsed: unknown = null;
    if (contentType.includes('application/json')) {
      try {
        parsed = await response.json();
      } catch {
        return {
          kind: 'unavailable',
          httpStatus: null,
          code: 'INVALID_JSON',
          message: 'پاسخ JSON دریافتی از API قابل پارس نبود.',
          checkedAtUtc,
        };
      }
    } else {
      const text = await response.text();
      try {
        parsed = JSON.parse(text);
      } catch {
        return {
          kind: 'http_error',
          httpStatus: response.status,
          code: 'NON_JSON_RESPONSE',
          message: `پاسخ غیر-JSON با کد وضعیت ${response.status} دریافت شد.`,
          checkedAtUtc,
        };
      }
    }

    const safetyViolation = extractSafetyViolation(parsed);

    if (response.ok) {
      return {
        kind: 'ok',
        httpStatus: response.status,
        data: parsed as T,
        checkedAtUtc,
        safetyViolation,
      };
    }

    if (response.status === 503 && parsed && typeof parsed === 'object') {
      const obj = parsed as {
        readiness_state?: string;
        policy_state?: string;
        database?: string;
        detail?: string;
        error?: { code?: string; message?: string };
      };
      const readinessState =
        obj.readiness_state ?? (obj.policy_state ? `POLICY_${obj.policy_state}` : 'NOT_CONFIGURED');
      const code = obj.error?.code ?? readinessState;
      const message =
        obj.error?.message ??
        obj.detail ??
        (obj.database ? `وضعیت پایگاه داده: ${obj.database}` : 'سرویس به صورت fail-closed در دسترس نیست.');
      return {
        kind: 'fail_closed',
        httpStatus: response.status,
        data: parsed as T,
        readinessState,
        code,
        message,
        checkedAtUtc,
        safetyViolation,
      };
    }

    const errObj =
      parsed && typeof parsed === 'object'
        ? (parsed as { error?: { code?: string; message?: string }; detail?: string })
        : {};
    return {
      kind: 'http_error',
      httpStatus: response.status,
      code: errObj.error?.code ?? `HTTP_${response.status}`,
      message: errObj.error?.message ?? errObj.detail ?? `خطای HTTP ${response.status}`,
      checkedAtUtc,
    };
  } catch (err) {
    const isAbort =
      (err instanceof DOMException && err.name === 'AbortError') ||
      (err instanceof Error && err.name === 'AbortError');
    return {
      kind: 'unavailable',
      httpStatus: null,
      code: isAbort ? 'TIMEOUT' : 'NETWORK_ERROR',
      message: isAbort
        ? `مهلت زمانی درخواست (${timeoutMs} میلی‌ثانیه) به پایان رسید.`
        : 'اتصال به بک‌اند برقرار نشد (احتمالاً سرور محلی خاموش است یا CORS مسدود است).',
      checkedAtUtc,
    };
  } finally {
    clearTimeout(timer);
  }
}

export function createAftsApiClient(baseUrl: string, options: RequestOptions = {}) {
  return {
    getHealth: () => getJson<HealthResponse>(baseUrl, '/health', options),
    getReady: () => getJson<ReadyResponse>(baseUrl, '/ready', options),
    getV1Status: () => getJson<V1StatusResponse>(baseUrl, '/v1/status', options),
    getMt5Status: () => getJson<Mt5StatusResponse>(baseUrl, '/v1/mt5/status', options),
    getTerminal: () => getJson<TerminalResponse>(baseUrl, '/v1/mt5/terminal', options),
    getAccount: () => getJson<AccountResponse>(baseUrl, '/v1/mt5/account', options),
    getSymbols: () => getJson<SymbolsResponse>(baseUrl, '/v1/mt5/symbols', options),
    getSymbolInfo: (symbol: string) =>
      getJson<SymbolInfoResponse>(baseUrl, `/v1/mt5/symbols/${encodeURIComponent(symbol)}`, options),
    getQuote: (symbol: string) =>
      getJson<QuoteResponse>(baseUrl, `/v1/mt5/quotes/${encodeURIComponent(symbol)}`, options),
    getPositions: () => getJson<PositionsResponse>(baseUrl, '/v1/mt5/positions', options),
    getOrders: () => getJson<OrdersResponse>(baseUrl, '/v1/mt5/orders', options),
    getBrokerProfile: () =>
      getJson<BrokerProfileResponse>(baseUrl, '/v1/broker/profile', options),
    getLatestQualification: () =>
      getJson<QualificationReportResponse>(baseUrl, '/v1/qualification/latest', options),
    getGateBMatrix: () =>
      getJson<GateBMatrixResponse>(baseUrl, '/v1/qualification/gate-b', options),
    async fetchSnapshot(): Promise<DashboardSnapshot> {
      const [
        health,
        ready,
        v1Status,
        mt5Status,
        terminal,
        account,
        symbols,
        brokerProfile,
        positions,
        orders,
        qualification,
        gateB,
      ] = await Promise.all([
        getJson<HealthResponse>(baseUrl, '/health', options),
        getJson<ReadyResponse>(baseUrl, '/ready', options),
        getJson<V1StatusResponse>(baseUrl, '/v1/status', options),
        getJson<Mt5StatusResponse>(baseUrl, '/v1/mt5/status', options),
        getJson<TerminalResponse>(baseUrl, '/v1/mt5/terminal', options),
        getJson<AccountResponse>(baseUrl, '/v1/mt5/account', options),
        getJson<SymbolsResponse>(baseUrl, '/v1/mt5/symbols', options),
        getJson<BrokerProfileResponse>(baseUrl, '/v1/broker/profile', options),
        getJson<PositionsResponse>(baseUrl, '/v1/mt5/positions', options),
        getJson<OrdersResponse>(baseUrl, '/v1/mt5/orders', options),
        getJson<QualificationReportResponse>(baseUrl, '/v1/qualification/latest', options),
        getJson<GateBMatrixResponse>(baseUrl, '/v1/qualification/gate-b', options),
      ]);
      return {
        baseUrl,
        lastRefreshUtc: new Date().toISOString(),
        health,
        ready,
        v1Status,
        mt5Status,
        terminal,
        account,
        symbols,
        brokerProfile,
        positions,
        orders,
        qualification,
        gateB,
      };
    },
  };
}

export function triggerJsonDownload(filename: string, payload: unknown): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try {
    const jsonText = JSON.stringify(payload, null, 2) + '\n';
    const blob = new Blob([jsonText], { type: 'application/json;charset=utf-8' });
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    return true;
  } catch {
    return false;
  }
}
