export type DesignLabTheme = 'midnight-glass' | 'arctic-light' | 'obsidian-pro';
export type DesignLabDensity = 'comfortable' | 'compact';
export type ProseNumeralMode = 'fa' | 'ascii';
export type ViewDemoState = 'populated' | 'loading' | 'empty' | 'error';
export type TimeRangeId = '7D' | '30D' | '90D' | 'YTD';

export type DesignLabViewId =
  | 'overview'
  | 'performance'
  | 'account'
  | 'market'
  | 'ai-research'
  | 'risk'
  | 'calculator'
  | 'portfolio'
  | 'audit'
  | 'governance'
  | 'system'
  | 'components'
  | 'settings';

export type SemanticStatusCode =
  | 'CONNECTED'
  | 'DISCONNECTED'
  | 'STALE'
  | 'INVALID'
  | 'VERIFIED'
  | 'NOT_VERIFIED'
  | 'BLOCKED'
  | 'NOT_AUTHORIZED'
  | 'POLICY_COMPROMISED'
  | 'MIRROR_ONLY'
  | 'DEMO_ONLY'
  | 'UNAVAILABLE'
  | 'READY'
  | 'DEGRADED';

export interface DesignLabPreferences {
  theme: DesignLabTheme;
  density: DesignLabDensity;
  proseNumerals: ProseNumeralMode;
  reduceMotionPreview: boolean;
  sidebarCollapsed: boolean;
}

export interface SafetyFlagDescriptor {
  flagName: string;
  displayValue: string;
  expectedValue: string;
  noteFa: string;
}

export interface KpiCardSample {
  id: string;
  titleFa: string;
  value: string;
  currency: string;
  delta: string;
  deltaPositive: boolean;
  subtitleFa: string;
  freshness: SemanticStatusCode;
  tooltipFa: string;
  sparkline: number[];
}

export interface EquityPoint {
  dateIso: string;
  label: string;
  equity: number;
  balance: number;
  drawdownPct: number;
  strategyA: number;
  strategyB: number;
}

export interface MarketRowSample {
  symbol: string;
  bid: string;
  ask: string;
  spread: string;
  digits: number;
  marketStatus: 'OPEN' | 'QUIET' | 'CLOSED';
  freshness: SemanticStatusCode;
  volatility: 'LOW' | 'NORMAL' | 'ELEVATED';
  quality: 'HIGH' | 'MEDIUM' | 'UNAVAILABLE';
  updatedAtUtc: string;
}

export interface CandlePoint {
  label: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface SubsystemHealthSample {
  id: string;
  nameFa: string;
  technicalName: string;
  status: SemanticStatusCode;
  noteFa: string;
  checkedAtUtc: string;
}

export interface RiskBudgetSample {
  id: string;
  labelFa: string;
  usedPct: number;
  thresholdPct: number;
  displayValue: string;
  noteFa: string;
}

export interface RejectionEventSample {
  id: string;
  timestampUtc: string;
  code: string;
  category: string;
  symbol: string;
  severity: 'HIGH' | 'MEDIUM' | 'INFO';
  digestSha256: string;
  explanationFa: string;
  policyVersion: string;
}

export interface AuditEventSample {
  id: string;
  timestampUtc: string;
  actor: string;
  type: 'POLICY' | 'BINDING' | 'REJECTION' | 'SECURITY' | 'QUALIFICATION';
  summaryFa: string;
  digestSha256: string;
  status: SemanticStatusCode;
}
