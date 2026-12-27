export type ReadinessState =
  | 'NOT_CONFIGURED'
  | 'TERMINAL_NOT_FOUND'
  | 'TERMINAL_DISCONNECTED'
  | 'ACCOUNT_UNAVAILABLE'
  | 'READ_ONLY_CONNECTED'
  | 'DATA_STALE'
  | 'BROKER_PROFILE_INCOMPLETE'
  | 'POLICY_COMPROMISED'
  | 'STORAGE_UNAVAILABLE'
  | 'ERROR';

export type DataSourceStatus =
  | 'LIVE_MT5_READ_ONLY'
  | 'SIMULATED'
  | 'NOT_AVAILABLE'
  | 'UNKNOWN';

export type FreshnessStatus = 'FRESH' | 'STALE' | 'INVALID' | 'UNKNOWN';

export type DataValidityStatus =
  | 'VALID'
  | 'INCOMPLETE'
  | 'INVALID'
  | 'DISCONNECTED'
  | 'NOT_AVAILABLE'
  | 'IDENTITY_MISMATCH';

export type GateBStatus =
  | 'PASS'
  | 'FAIL'
  | 'WARN'
  | 'BLOCKED'
  | 'NOT_VERIFIED'
  | 'NOT_APPLICABLE';

export interface SafetyInvariants {
  trading_authorized?: boolean;
  execution_enabled?: boolean;
  phase_4_execution?: string;
  demo_order_permission?: boolean;
  live_order_permission?: boolean;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
}

export interface ReadOnlyEnvelope extends SafetyInvariants {
  source_id: string;
  source_status: DataSourceStatus;
  terminal_id: string;
  broker_server: string;
  account_id: string;
  symbol: string | null;
  retrieved_at_utc: string | null;
  source_timestamp_utc: string | null;
  freshness: FreshnessStatus;
  validity: DataValidityStatus;
  adapter_version: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  timestamp_utc: string;
  correlation_id: string | null;
}

export interface ReadyResponse {
  ready: boolean;
  database: string;
  policy_ready: boolean;
  policy_state: string;
  trading_enabled: boolean;
  mt5_connected: boolean;
  timestamp_utc: string;
  correlation_id: string | null;
}

export interface V1StatusResponse {
  phase: string;
  env: string;
  trading_enabled: boolean;
  execution_mode: string;
  live_mode_allowed: boolean;
  mt5_integration: string;
  order_submission: string;
  database: string;
  policy_ready: boolean;
  policy_state: string;
  ready: boolean;
  timestamp_utc: string;
  correlation_id: string | null;
}

export interface Mt5StatusResponse extends SafetyInvariants {
  ok: boolean;
  mode: string;
  readiness_state: ReadinessState;
  source_status: DataSourceStatus;
  detail: string | null;
  mt5_real_runtime_verified: boolean;
  broker_profile_configured: boolean;
}

export interface TerminalInfoDTO {
  envelope: ReadOnlyEnvelope;
  connected: boolean;
  build: number | null;
  version_text: string | null;
  terminal_path: string | null;
  data_path: string | null;
  company: string | null;
  name: string | null;
  trade_allowed_flag_observed: boolean | null;
}

export interface TerminalResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  data?: TerminalInfoDTO;
  error?: ApiErrorDetail;
}

export interface AccountInfoDTO {
  envelope: ReadOnlyEnvelope;
  login: string | null;
  login_redacted?: string | null;
  server: string | null;
  company: string | null;
  currency: string | null;
  account_type: string | null;
  balance: string | null;
  balance_raw: string | null;
  equity: string | null;
  equity_raw: string | null;
  margin: string | null;
  margin_raw: string | null;
  margin_free: string | null;
  margin_free_raw: string | null;
  leverage: number | null;
  trade_allowed_observed: boolean | null;
  trade_expert_observed: boolean | null;
  margin_so_call: string | null;
  margin_so_so: string | null;
}

export interface AccountResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  data?: AccountInfoDTO;
  error?: ApiErrorDetail;
}

/** All 27 P1.5 Broker Capability symbol specification fields. */
export interface SymbolSpecDTO {
  symbol: string;
  base_currency: string | null;
  quote_currency: string | null;
  profit_currency: string | null;
  margin_currency: string | null;
  digits: number | null;
  point: string | null;
  trade_tick_size: string | null;
  trade_tick_value: string | null;
  contract_size: string | null;
  volume_min: string | null;
  volume_max: string | null;
  volume_step: string | null;
  volume_limit: string | null;
  stops_level: string | null;
  freeze_level: string | null;
  trade_mode: string | null;
  calculation_mode: string | null;
  execution_mode: string | null;
  filling_mode: string | null;
  expiration_mode: string | null;
  swap_mode: string | null;
  swap_long: string | null;
  swap_short: string | null;
  margin_initial: string | null;
  margin_maintenance: string | null;
  allowed_order_types: string[] | null;
}

export interface SymbolsResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  source_status?: DataSourceStatus;
  count?: number;
  symbols?: SymbolSpecDTO[];
  error?: ApiErrorDetail;
}

export interface SymbolInfoResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  envelope?: ReadOnlyEnvelope;
  symbol?: SymbolSpecDTO;
  missing_essential_fields?: string[];
  error?: ApiErrorDetail;
}

export interface TickQuoteDTO {
  envelope: ReadOnlyEnvelope;
  symbol: string;
  bid: string | null;
  bid_raw: string | null;
  ask: string | null;
  ask_raw: string | null;
  last: string | null;
  volume: string | null;
}

export interface QuoteResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  data?: TickQuoteDTO;
  error?: ApiErrorDetail;
}

export interface PositionDTO {
  ticket: number;
  symbol: string;
  side: string;
  volume: string;
  price_open: string;
  sl: string | null;
  tp: string | null;
  profit: string | null;
  swap: string | null;
  time_utc: string | null;
}

export interface PositionsResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  envelope?: ReadOnlyEnvelope;
  count?: number;
  positions?: PositionDTO[];
  error?: ApiErrorDetail;
}

export interface OrderDTO {
  ticket: number;
  symbol: string;
  order_type: string;
  volume_initial: string;
  volume_current: string;
  price_open: string;
  sl: string | null;
  tp: string | null;
  time_setup_utc: string | null;
}

export interface OrdersResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  envelope?: ReadOnlyEnvelope;
  count?: number;
  orders?: OrderDTO[];
  error?: ApiErrorDetail;
}

export interface BrokerCapabilityProfile extends SafetyInvariants {
  broker_id: string;
  broker_company: string;
  broker_server: string;
  account_id: string;
  account_currency: string;
  account_type: string;
  terminal_id: string;
  captured_at_utc: string | null;
  profile_version: string;
  source_status: DataSourceStatus;
  symbols: SymbolSpecDTO[];
  missing_essential_by_symbol: Record<string, string[]>;
  is_complete: boolean;
  content_sha256?: string;
}

export interface BrokerProfileResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  profile?: BrokerCapabilityProfile;
  mismatched_fields?: string[];
  error?: ApiErrorDetail;
}

export interface QualificationCheck {
  id?: string;
  name?: string;
  status?: string;
  detail?: string;
  message?: string;
  [key: string]: unknown;
}

export interface QualificationReportData extends SafetyInvariants {
  schema_version?: string;
  generated_at_utc?: string;
  timestamp_utc?: string;
  overall_status?: string;
  gate_b_decision?: string;
  broker_target?: string;
  mode?: string;
  checks?: QualificationCheck[];
  summary?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface QualificationReportResponse extends SafetyInvariants {
  ok: boolean;
  readiness_state: ReadinessState;
  report_filename?: string;
  report?: QualificationReportData;
  error?: ApiErrorDetail;
}

export interface GateBItem {
  id: string;
  requirement: string;
  evidence: string;
  status: GateBStatus;
}

export interface GateBSection {
  title: string;
  items: GateBItem[];
}

export interface GateBCounts {
  PASS: number;
  FAIL: number;
  WARN: number;
  BLOCKED: number;
  NOT_VERIFIED: number;
  NOT_APPLICABLE: number;
}

export interface GateBMatrix {
  overall_decision: GateBStatus;
  intended_broker: string;
  broker_configuration_state: string;
  baseline_commit: string;
  baseline_ci_run: string;
  counts: GateBCounts;
  sections: GateBSection[];
}

export interface GateBMatrixResponse extends SafetyInvariants {
  ok: boolean;
  source_document?: string;
  matrix?: GateBMatrix;
  error?: ApiErrorDetail;
}

export type ApiOutcomeKind = 'ok' | 'fail_closed' | 'http_error' | 'unavailable';

export type ApiResult<T> =
  | {
      kind: 'ok';
      httpStatus: number;
      data: T;
      checkedAtUtc: string;
      safetyViolation: string | null;
    }
  | {
      kind: 'fail_closed';
      httpStatus: number;
      data: T | null;
      readinessState: ReadinessState | string;
      code: string;
      message: string;
      checkedAtUtc: string;
      safetyViolation: string | null;
    }
  | {
      kind: 'http_error';
      httpStatus: number;
      code: string;
      message: string;
      checkedAtUtc: string;
    }
  | {
      kind: 'unavailable';
      httpStatus: null;
      code: 'NETWORK_ERROR' | 'TIMEOUT' | 'INVALID_JSON' | 'INVALID_URL';
      message: string;
      checkedAtUtc: string;
    };

export interface DashboardSnapshot {
  baseUrl: string;
  lastRefreshUtc: string | null;
  health: ApiResult<HealthResponse>;
  ready: ApiResult<ReadyResponse>;
  v1Status: ApiResult<V1StatusResponse>;
  mt5Status: ApiResult<Mt5StatusResponse>;
  terminal: ApiResult<TerminalResponse>;
  account: ApiResult<AccountResponse>;
  symbols: ApiResult<SymbolsResponse>;
  brokerProfile: ApiResult<BrokerProfileResponse>;
  positions: ApiResult<PositionsResponse>;
  orders: ApiResult<OrdersResponse>;
  qualification: ApiResult<QualificationReportResponse>;
  gateB: ApiResult<GateBMatrixResponse>;
}
