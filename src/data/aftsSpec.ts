export type Severity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export interface ReadinessFinding {
  id: string;
  severity: Severity;
  title: string;
  evidence: string;
  impact: string;
  resolution: string;
  testRequired: string;
  ownerApprovalRequired: boolean;
}

export interface RiskProfile {
  id: 'capital_preservation' | 'normal' | 'controlled_growth';
  name: string;
  persianName: string;
  sizingRule: string;
  targetPerTradePct: number;
  maxPerTradePct: number;
  openPortfolioCapPct: number;
  ddWarningPct: number;
  ddRiskReductionPct: number;
  ddEntryFreezePct: number;
  ddHardStopPct: number;
}

export interface EmergencyState {
  code: 'E0' | 'E1' | 'E2' | 'E3' | 'E4' | 'R';
  name: string;
  trigger: string;
  allowedEntries: boolean;
  actions: string[];
  recoveryRule: string;
  tone: 'emerald' | 'amber' | 'orange' | 'red' | 'sky';
}

export interface PositionClass {
  code: 'P-GREEN' | 'P-AMBER' | 'P-RED' | 'P-BLACK';
  action: string;
  criteria: string;
  tone: 'emerald' | 'amber' | 'orange' | 'red';
}

export interface Subsystem {
  id: string;
  name: string;
  summary: string;
  layer: 'Runtime' | 'Intelligence' | 'Safety & Control' | 'UI';
}

export interface ContractItem {
  id: string;
  name: string;
  schemaStatus: 'SPEC_ONLY' | 'IMPLEMENTED';
}

export interface AcceptanceTest {
  id: string;
  group: 'RSK' | 'CFG' | 'LOT' | 'CON' | 'EMG';
  title: string;
  status: 'NOT EXECUTED';
}

export interface ReleaseGate {
  id: string;
  phase: string;
  criterion: string;
  status: 'PENDING' | 'BLOCKED';
}

export const READINESS_FINDINGS: ReadinessFinding[] = [
  {
    id: 'ARR-001',
    severity: 'CRITICAL',
    title: 'Repository contains specifications only (no executable code)',
    evidence:
      'Root contains only README.md, docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md, and docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md. No Python, MQL5, PostgreSQL migrations, CI workflow, or test suite exist yet.',
    impact:
      'Nothing can be executed, verified, or traded. Claiming any phase or acceptance test passed would violate Section 3.11 (No fabricated evidence).',
    resolution:
      'Initialize Phase 0 foundation cleanly on the intended Windows + Python 3.12+ + MQL5 repository, and treat this web app strictly as a read-only readiness workbench & risk calculator.',
    testRequired: 'Phase 0 CI boot, DB health check, pytest execution, secret scan',
    ownerApprovalRequired: true,
  },
  {
    id: 'ARR-002',
    severity: 'CRITICAL',
    title: 'AI Studio cannot host local Windows MT5 / MQL5 TCP runtime',
    evidence:
      'Spec Section 10 and Dev Prompt Section 25 explicitly state AI Studio must not be assumed to be the local MT5 runtime. MT5 terminal + MQL5 EA require Windows with loopback 127.0.0.1 TCP IPC.',
    impact:
      'Live or Demo MT5 execution, Broker Capability Discovery (P1.5), and EA Local Execution Guard (P7.8) cannot be tested inside this Linux preview container.',
    resolution:
      'Develop and unit-test Python core and React dashboard modules separately; execute Phase 1 (MT5 read-only gateway) integration tests strictly on a real Windows host with IFC Markets Demo.',
    testRequired: 'CON-001 through CON-006 on real Windows MT5 terminal',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-003',
    severity: 'HIGH',
    title: 'IFC Markets Demo contract specifications are unverified',
    evidence:
      'Spec Section 0 and P1.5 require extracting real min lot, step, tick value, contract size, stop/freeze level, stop-out %, commission, and swap directly from MT5. None are recorded yet.',
    impact:
      'On a 2,000 USD account, Normal risk (0.20% = 4 USD) or Capital Preservation (0.10% = 2 USD) may reject trades under LOT-001 if broker min lot (e.g. 0.01) exceeds risk budget at realistic stop distances.',
    resolution:
      'Run read-only P1.5 discovery on the actual IFC Markets Demo account before fixing symbol eligibility or sizing defaults. Never round volume upward past risk cap.',
    testRequired: 'RSK-004, LOT-001, CFG-001',
    ownerApprovalRequired: true,
  },
  {
    id: 'ARR-004',
    severity: 'HIGH',
    title: 'Length-prefixed TCP framing & auth wire spec missing exact details',
    evidence:
      'Spec Section 6.1 specifies TCP 127.0.0.1, length-prefix JSON, auth, nonce/replay protection, and sequence numbers, but does not lock endianness (uint32 BE vs LE), HMAC algorithm, max frame size, or handshake timeout.',
    impact:
      'MQL5 EA and Python AsyncIO server implementations can diverge or fail closed unpredictably during Phase 1.',
    resolution:
      'Lock IFC-07 before writing Phase 1: 4-byte unsigned big-endian length prefix, max 1 MiB frame, UTF-8 JSON, HMAC-SHA256 with rotating session nonce and Windows DPAPI secret storage.',
    testRequired: 'IFC-07 contract tests, CON-004 duplicate/replay test',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-005',
    severity: 'HIGH',
    title: 'Atomic Risk Reservation concurrency boundary unspecified for multi-process',
    evidence:
      'Spec P7 requires atomic Risk Reservation across concurrent requests, while Section 10 specifies PostgreSQL + SQLAlchemy 2 + AsyncIO.',
    impact:
      'In-memory asyncio locks alone will fail if multiple API workers or watchdog processes run; double-allocation could breach the 1.00% open portfolio risk cap.',
    resolution:
      'Enforce Risk Reservation inside PostgreSQL using SELECT ... FOR UPDATE on account risk state row or serializable transactions with expiry timestamps and idempotency keys.',
    testRequired: 'RSK-002 simultaneous risk reservation stress test',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-006',
    severity: 'HIGH',
    title: 'Drawdown calculation baseline vs cashflows needs exact formula lock',
    evidence:
      'Spec P0 requires deposits/withdrawals to be excluded from trading P&L and drawdown adjusted for cashflows, plus TWR/MWR, but does not specify unitized NAV vs adjusted High Water Mark algorithm.',
    impact:
      'Erroneous drawdown on deposit/withdrawal could falsely trigger E2/E3 or mask a true drawdown breach.',
    resolution:
      'Adopt unitized NAV / TWR High Water Mark in P9 canonical ledger: cashflows mint/redeem units at current NAV without altering unit price.',
    testRequired: 'RSK-009 DD breach + P9 cashflow reconciliation tests',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-007',
    severity: 'MEDIUM',
    title: 'Direct spec vs prompt conflict on initial task (readiness vs build)',
    evidence:
      'Prompt Section 28 instructs "Architecture Readiness Review Only — do not start coding immediately", while repository import migration requires a bootable web application on port 3000.',
    impact:
      'Building a simulated trading engine would violate AFTS truthfulness rules; shipping no app prevents the environment from booting.',
    resolution:
      'Provide this non-trading Architecture Readiness & Risk Specification Workbench using zero mock execution or fabricated pass claims, pending owner approval to begin Phase 0.',
    testRequired: 'Manual owner review of readiness report',
    ownerApprovalRequired: true,
  },
  {
    id: 'ARR-008',
    severity: 'MEDIUM',
    title: '13-state Order State Machine lacks explicit transition matrix table',
    evidence:
      'Spec P8 lists CREATED, VALIDATED, AUTHORIZED, SUBMITTED, ACKNOWLEDGED, PARTIALLY_FILLED, FILLED, REJECTED, CANCEL_PENDING, CANCELLED, EXPIRED, UNKNOWN, RECONCILING without allowed/forbidden edges.',
    impact:
      'Developers could inadvertently allow UNKNOWN -> SUBMITTED retries, violating the No Blind Retry mandate.',
    resolution:
      'Publish formal state transition matrix in IFC-08 before Phase 3 coding, forbidding any outbound retry from UNKNOWN without passing through RECONCILING.',
    testRequired: 'RSK-007, RSK-008, EMG-010 state machine property tests',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-009',
    severity: 'MEDIUM',
    title: 'Spread/MAD bootstrap behavior for cold-start symbols',
    evidence:
      'Spec Section 7.8 says use min(StrategyCostLimit, MedianSpread + 3×MAD) only with sufficient valid data, otherwise abstain or use configurable conservative limit, without defining N_min.',
    impact:
      'Undefined minimum sample count can cause silent permanent No Trade or uncalibrated spread acceptance on Demo start.',
    resolution:
      'Define N_min (e.g., 100 valid quotes per symbol/session as configurable engineering default) and explicitly report COLD_START / NO_TRADE state in cockpit.',
    testRequired: 'Data quality & spread gate unit tests',
    ownerApprovalRequired: false,
  },
  {
    id: 'ARR-010',
    severity: 'LOW',
    title: 'No ADR, .env.example, or .gitignore baseline exists in repo',
    evidence:
      'Repository tree lacks .gitignore (risk of committing .env, MT5 credentials, or local DBs) and lacks ADR templates referenced in Prompt Section 8.',
    impact:
      'Risk of accidental secret leakage when Phase 0 coding starts on Windows.',
    resolution:
      'Commit strict .gitignore, empty .env.example, and docs/decisions/ADR-0001 template as the first commit of Phase 0.',
    testRequired: 'Secret scan in CI workflow',
    ownerApprovalRequired: false,
  },
];

export const RISK_PROFILES: RiskProfile[] = [
  {
    id: 'capital_preservation',
    name: 'Capital Preservation',
    persianName: 'حفاظت سرمایه',
    sizingRule: 'Minimum valid broker volume, only if within risk cap (never round up).',
    targetPerTradePct: 0.1,
    maxPerTradePct: 0.2,
    openPortfolioCapPct: 0.5,
    ddWarningPct: 2.0,
    ddRiskReductionPct: 3.0,
    ddEntryFreezePct: 4.0,
    ddHardStopPct: 5.0,
  },
  {
    id: 'normal',
    name: 'Normal Mode',
    persianName: 'عادی',
    sizingRule:
      'Fixed conservative minimum volume per Symbol + Strategy + Timeframe in Demo; equity growth must not auto-increase lot size.',
    targetPerTradePct: 0.2,
    maxPerTradePct: 0.35,
    openPortfolioCapPct: 1.0,
    ddWarningPct: 3.0,
    ddRiskReductionPct: 4.5,
    ddEntryFreezePct: 6.0,
    ddHardStopPct: 7.0,
  },
  {
    id: 'controlled_growth',
    name: 'Controlled Growth',
    persianName: 'رشد کنترل‌شده',
    sizingRule:
      'Dynamic sizing based on SL, volatility, risk budget, portfolio exposure, liquidity, costs, and evidence quality.',
    targetPerTradePct: 0.35,
    maxPerTradePct: 0.5,
    openPortfolioCapPct: 1.5,
    ddWarningPct: 4.0,
    ddRiskReductionPct: 6.0,
    ddEntryFreezePct: 8.0,
    ddHardStopPct: 10.0,
  },
];

export const MARGIN_THRESHOLDS = [
  { label: 'Warning', levelPct: 500, note: 'Enhanced monitoring; compare with broker stop-out.' },
  { label: 'Risk Reduction', levelPct: 300, note: 'Evaluate selective reduction of high-margin positions.' },
  { label: 'Critical', levelPct: 200, note: 'Entry freeze & mandatory position risk reassessment.' },
  { label: 'Immediate Critical', levelPct: 150, note: 'Enter E4 critical protection; authorized exit attempts.' },
];

export const OPERATIONAL_TARGETS = [
  { label: 'Protocol ACK Target', value: '2 seconds', note: 'Python–EA TCP heartbeat/ACK' },
  { label: 'Initial Execution Response', value: '10 seconds', note: 'Timeout → UNKNOWN + Reconciliation' },
  { label: 'Missing SL Repair Attempts', value: 'Max 3 attempts (~2s)', note: 'Unresolved → critical classification' },
  { label: 'E3 Recovery Stability Period', value: '≥ 30 minutes', note: 'Staged re-entry after reconciliation' },
];

export const EMERGENCY_STATES: EmergencyState[] = [
  {
    code: 'E0',
    name: 'NORMAL',
    trigger: 'All risk, margin, data, and connectivity checks healthy.',
    allowedEntries: true,
    actions: [
      'Normal authorized entries through Mandate → P7 → Reservation → Auth → EA Guard.',
      'Continuous position monitoring and server-side SL/TP verification.',
    ],
    recoveryRule: 'Baseline operating state (staged re-entry when returning from higher states).',
    tone: 'emerald',
  },
  {
    code: 'E1',
    name: 'CAUTION',
    trigger: 'DD Warning threshold, abnormal spread/slippage, degraded data quality, higher concentration, or shrinking margin buffer.',
    allowedEntries: true,
    actions: [
      'Heightened monitoring cadence and stricter cost/risk filtering.',
      'Limit incremental exposure without shutting down existing protected positions.',
    ],
    recoveryRule: 'Automatic return to E0 once triggering condition clears.',
    tone: 'amber',
  },
  {
    code: 'E2',
    name: 'ENTRY FREEZE',
    trigger: 'Entry Freeze DD breach, Python/broker disconnect, or critical stale data.',
    allowedEntries: false,
    actions: [
      'Halt all new entries immediately.',
      'Cancel pending orders that increase exposure.',
      'Preserve server-side SL/TP and reassess every open position.',
    ],
    recoveryRule: 'Automatic return after cause clears AND full Broker Reconciliation completes.',
    tone: 'orange',
  },
  {
    code: 'E3',
    name: 'CONTROLLED RISK REDUCTION',
    trigger: 'Hard DD breach (NOT automatic Close All) or margin risk reduction threshold.',
    allowedEntries: false,
    actions: [
      'Mandatory independent assessment of every position (P-GREEN to P-BLACK).',
      'Staged selective reduction/exit prioritizing unauthorized, missing-SL, and high-stress positions.',
      'Re-read real volume, risk, margin, and exposure from MT5 after each partial close.',
    ],
    recoveryRule: 'Auto-recover only after cause clears, reconciliation finishes, risk check passes, and ≥ 30 min stability window completes.',
    tone: 'red',
  },
  {
    code: 'E4',
    name: 'CRITICAL PROTECTION',
    trigger: 'Imminent Stop Out risk, uncontrollable position, missing critical protection, or loss of operational control.',
    allowedEntries: false,
    actions: [
      'Attempt authorized exit immediately without letting spread veto critical protection indefinitely.',
      'If exit cannot execute (market closed/disconnected), mark EXIT_PENDING — never assume closed.',
      'Record actual execution costs and alert operator.',
    ],
    recoveryRule: 'Financial E4 recovers after all critical checks pass + Recovery Checklist. Security/Mandate tamper stays LOCKED until Owner Approval.',
    tone: 'red',
  },
  {
    code: 'R',
    name: 'RECOVERY / RECONCILIATION',
    trigger: 'Post-incident or post-restart return before resuming normal trading.',
    allowedEntries: false,
    actions: [
      'Reconcile account snapshot, open orders, open positions, SL/TP integrity, and canonical ledger with MT5.',
      'Resolve any UNKNOWN orders before permitting new outbound instructions.',
      'Verify heartbeat, clock sync, and Broker Capability Profile version.',
    ],
    recoveryRule: 'Advance to E0 with staged re-entry only after reconciliation succeeds.',
    tone: 'sky',
  },
];

export const POSITION_CLASSES: PositionClass[] = [
  {
    code: 'P-GREEN',
    action: 'HOLD',
    criteria: 'Valid authorization, intact SL, controlled remaining risk, sufficient margin, compatible with Mandate.',
    tone: 'emerald',
  },
  {
    code: 'P-AMBER',
    action: 'HOLD / TIGHTEN SL',
    criteria: 'Enhanced protection required; no volume expansion; tighten SL only if strategy permits and risk does not increase.',
    tone: 'amber',
  },
  {
    code: 'P-RED',
    action: 'REDUCE / SELECTIVE CLOSE',
    criteria: 'Partial close computed from risk delta (CloseVolume = Current - RequiredRemaining) or selective exit.',
    tone: 'orange',
  },
  {
    code: 'P-BLACK',
    action: 'FULL CLOSE / EXIT_PENDING',
    criteria: 'Unauthorized position, unrepairable missing SL, or imminent margin danger. Exit at first lawful opportunity.',
    tone: 'red',
  },
];

export const RISK_REDUCTION_PRIORITY = [
  '1. Unauthorized position (not bound to valid authorization)',
  '2. Position missing a valid server-side Stop Loss',
  '3. Position creating immediate Margin danger',
  '4. Position whose remaining risk exceeds its Authorization',
  '5. Position with highest Stress / Portfolio Exposure contribution',
  '6. Position violating deterministic strategy exit conditions',
  '7. Other positions requiring reduction to restore portfolio budget',
];

export const ORDER_STATES = [
  'CREATED',
  'VALIDATED',
  'AUTHORIZED',
  'SUBMITTED',
  'ACKNOWLEDGED',
  'PARTIALLY_FILLED',
  'FILLED',
  'REJECTED',
  'CANCEL_PENDING',
  'CANCELLED',
  'EXPIRED',
  'UNKNOWN',
  'RECONCILING',
];

export const SUBSYSTEMS: Subsystem[] = [
  { id: 'P0', name: 'Investment Mandate & Capital Governance', layer: 'Safety & Control', summary: 'Capital Registry, objectives, risk policy, 3 profiles, versioning, cashflow separation.' },
  { id: 'P1', name: 'Market Data Acquisition & Quality', layer: 'Intelligence', summary: 'Tick/bar ingestion, normalization, timestamp/clock checks, staleness/gap/duplicate guards.' },
  { id: 'P1.5', name: 'Broker Intelligence & Capability Discovery', layer: 'Runtime', summary: 'Live MT5 extraction of account/symbol specs; unknown values stay UNKNOWN.' },
  { id: 'P2', name: 'Multi-Layer Market Intelligence', layer: 'Intelligence', summary: 'Trend, momentum, volatility, structure, liquidity proxy, MTF, correlation, regime.' },
  { id: 'P3', name: 'Alpha Generation & Predictive Intelligence', layer: 'Intelligence', summary: 'Lineaged predictions with calibration status and uncertainty; raw confidence never scales lots.' },
  { id: 'P4', name: 'Multi-Strategy Engine', layer: 'Intelligence', summary: 'Versioned deterministic/research strategies emitting signals only; zero direct MT5 access.' },
  { id: 'P5', name: 'Portfolio Construction & Capital Allocation', layer: 'Intelligence', summary: 'Risk budget allocation, correlation, currency concentration, stress checks.' },
  { id: 'P6', name: 'FTAI Advisory Intelligence', layer: 'Intelligence', summary: 'Eight advisory roles including Independent Challenge; zero execution authority.' },
  { id: 'P7', name: 'Independent Portfolio Risk Authority', layer: 'Safety & Control', summary: 'Trade risk calculator, atomic reservation, authorization binding, local guard, emergency controller.' },
  { id: 'P8', name: 'Execution & Position Management', layer: 'Runtime', summary: '13-state order machine, router, SL/TP manager, partial close, controlled liquidation.' },
  { id: 'P9', name: 'Canonical Portfolio Ledger & Accounting', layer: 'Safety & Control', summary: 'Event-sourced ledger reconciled continuously against broker truth (orders, deals, costs, cashflows).' },
  { id: 'P10', name: 'Profitability & Performance Intelligence', layer: 'Intelligence', summary: 'Net return after all costs, TWR/MWR, expectancy, cost attribution, slippage.' },
  { id: 'P11', name: 'Research, Learning & Optimization Lab', layer: 'Intelligence', summary: 'Backtest, OOS, walk-forward, purged/embargo, Monte Carlo, shadow, 90-day Demo.' },
  { id: 'P12', name: 'Model Governance', layer: 'Safety & Control', summary: 'Model registry, versioning, calibration, drift monitoring, promotion/rollback.' },
  { id: 'P13', name: 'Security, Audit & Governance', layer: 'Safety & Control', summary: 'Windows DPAPI secrets, RBAC, IPC auth, replay protection, audit trail.' },
  { id: 'P14', name: 'Monitoring, Reliability & Disaster Recovery', layer: 'Runtime', summary: 'Watchdog, heartbeat, crash recovery, DB backup/restore, restart reconciliation.' },
  { id: 'P15', name: 'Investment Management Cockpit & Notifications', layer: 'UI', summary: '17-page operational UI with audited Pause, Resume, Emergency Stop, Reconcile.' },
];

export const CONTRACTS: ContractItem[] = [
  { id: 'IFC-01', name: 'Market Data Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-02', name: 'Feature Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-03', name: 'Prediction Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-04', name: 'Strategy Signal Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-05', name: 'Portfolio Allocation Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-06', name: 'Risk Authorization Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-07', name: 'Python–MQL5 Protocol', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-08', name: 'Broker Execution Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-09', name: 'Position Management Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-10', name: 'Accounting Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-11', name: 'Model Governance Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-12', name: 'Audit & Event Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-13', name: 'Investment Mandate Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-14', name: 'Risk Assessment Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-15', name: 'Risk Reservation & Authorization Contract', schemaStatus: 'SPEC_ONLY' },
  { id: 'IFC-16', name: 'Risk State & Emergency Event Contract', schemaStatus: 'SPEC_ONLY' },
];

export const ACCEPTANCE_TESTS: AcceptanceTest[] = [
  { id: 'RSK-001', group: 'RSK', title: 'Over-risk lot reject', status: 'NOT EXECUTED' },
  { id: 'RSK-002', group: 'RSK', title: 'Simultaneous risk reservation', status: 'NOT EXECUTED' },
  { id: 'RSK-003', group: 'RSK', title: 'Expired authorization', status: 'NOT EXECUTED' },
  { id: 'RSK-004', group: 'RSK', title: 'Broker contract change', status: 'NOT EXECUTED' },
  { id: 'RSK-005', group: 'RSK', title: 'Python disconnect', status: 'NOT EXECUTED' },
  { id: 'RSK-006', group: 'RSK', title: 'Internet disconnect', status: 'NOT EXECUTED' },
  { id: 'RSK-007', group: 'RSK', title: 'Unknown order state', status: 'NOT EXECUTED' },
  { id: 'RSK-008', group: 'RSK', title: 'Partial fill', status: 'NOT EXECUTED' },
  { id: 'RSK-009', group: 'RSK', title: 'DD breach', status: 'NOT EXECUTED' },
  { id: 'RSK-010', group: 'RSK', title: 'Unauthorized mandate change', status: 'NOT EXECUTED' },
  { id: 'RSK-011', group: 'RSK', title: 'Authorization replay', status: 'NOT EXECUTED' },
  { id: 'RSK-012', group: 'RSK', title: 'Ledger-broker mismatch', status: 'NOT EXECUTED' },

  { id: 'CFG-001', group: 'CFG', title: 'Three profiles in setup', status: 'NOT EXECUTED' },
  { id: 'CFG-002', group: 'CFG', title: 'Profile change with open positions', status: 'NOT EXECUTED' },

  { id: 'LOT-001', group: 'LOT', title: 'Min lot exceeds risk', status: 'NOT EXECUTED' },
  { id: 'LOT-002', group: 'LOT', title: 'Different lot per strategy', status: 'NOT EXECUTED' },
  { id: 'LOT-003', group: 'LOT', title: 'Equity increase must not auto-increase lot in Normal', status: 'NOT EXECUTED' },
  { id: 'LOT-004', group: 'LOT', title: 'Dynamic sizing in Controlled Growth obeys risk caps', status: 'NOT EXECUTED' },

  { id: 'CON-001', group: 'CON', title: 'Python-EA disconnect', status: 'NOT EXECUTED' },
  { id: 'CON-002', group: 'CON', title: 'MT5-broker disconnect', status: 'NOT EXECUTED' },
  { id: 'CON-003', group: 'CON', title: 'Reconnect and state recovery', status: 'NOT EXECUTED' },
  { id: 'CON-004', group: 'CON', title: 'Duplicate message', status: 'NOT EXECUTED' },
  { id: 'CON-005', group: 'CON', title: 'Expired authorization', status: 'NOT EXECUTED' },
  { id: 'CON-006', group: 'CON', title: 'EA local guard while Python down', status: 'NOT EXECUTED' },

  { id: 'EMG-001', group: 'EMG', title: 'Warning Trigger', status: 'NOT EXECUTED' },
  { id: 'EMG-002', group: 'EMG', title: 'Entry Freeze', status: 'NOT EXECUTED' },
  { id: 'EMG-003', group: 'EMG', title: 'Hard DD Conditional Exit', status: 'NOT EXECUTED' },
  { id: 'EMG-004', group: 'EMG', title: 'Healthy Position Retention', status: 'NOT EXECUTED' },
  { id: 'EMG-005', group: 'EMG', title: 'Invalid SL', status: 'NOT EXECUTED' },
  { id: 'EMG-006', group: 'EMG', title: 'Margin Crisis', status: 'NOT EXECUTED' },
  { id: 'EMG-007', group: 'EMG', title: 'Partial Close', status: 'NOT EXECUTED' },
  { id: 'EMG-008', group: 'EMG', title: 'Full Close Authorization', status: 'NOT EXECUTED' },
  { id: 'EMG-009', group: 'EMG', title: 'Exit Failure', status: 'NOT EXECUTED' },
  { id: 'EMG-010', group: 'EMG', title: 'Unknown Exit Order', status: 'NOT EXECUTED' },
  { id: 'EMG-011', group: 'EMG', title: 'Python Disconnect', status: 'NOT EXECUTED' },
  { id: 'EMG-012', group: 'EMG', title: 'Recovery Reconciliation', status: 'NOT EXECUTED' },
  { id: 'EMG-013', group: 'EMG', title: 'No Blind Close All', status: 'NOT EXECUTED' },
  { id: 'EMG-014', group: 'EMG', title: 'No Risk Expansion', status: 'NOT EXECUTED' },
  { id: 'EMG-015', group: 'EMG', title: 'Unauthorized Position', status: 'NOT EXECUTED' },
  { id: 'EMG-016', group: 'EMG', title: 'Emergency Audit', status: 'NOT EXECUTED' },
  { id: 'EMG-017', group: 'EMG', title: 'Re-Arm Control', status: 'NOT EXECUTED' },
  { id: 'EMG-018', group: 'EMG', title: 'Duplicate Emergency Action', status: 'NOT EXECUTED' },
];

export const RELEASE_GATES: ReleaseGate[] = [
  { id: 'Gate A', phase: 'Phase 0 — Foundation', criterion: 'Architecture and contracts approved by owner.', status: 'BLOCKED' },
  { id: 'Gate B', phase: 'Phase 1 — MT5 Read-only Gateway', criterion: 'Real Windows MT5 read-only integration verified.', status: 'PENDING' },
  { id: 'Gate C', phase: 'Phase 2 — Mandate, Risk & Ledger', criterion: 'Risk, sizing, reservation, and ledger tests passed.', status: 'PENDING' },
  { id: 'Gate D', phase: 'Phase 3 — Execution Engine', criterion: 'Order State Machine and reconciliation verified.', status: 'PENDING' },
  { id: 'Gate E', phase: 'Phase 8 — Emergency & Recovery', criterion: 'Emergency E0–E4/R and crash recovery tests passed.', status: 'PENDING' },
  { id: 'Gate F', phase: 'Phase 4–6 — Strategy & Research', criterion: 'Strategy evidence and OOS/walk-forward validation sufficient.', status: 'PENDING' },
  { id: 'Gate G', phase: 'Phase 9 — Demo & Broker Qualification', criterion: '90-day Demo evidence and broker qualification complete.', status: 'PENDING' },
  { id: 'Gate H', phase: 'Live Activation', criterion: 'Explicit owner approval for Live capital.', status: 'PENDING' },
];

export const BLOCKING_OWNER_DECISIONS = [
  {
    id: 'OWN-001',
    title: 'Approve Architecture Readiness Review to unlock Phase 0',
    detail: 'Confirm repository layout, Phase 0 foundation scope, and locking of IFC-07 / IFC-08 wire & state-machine contracts.',
  },
  {
    id: 'OWN-002',
    title: 'Confirm Windows host & IFC Markets Demo account availability',
    detail: 'Phase 1 requires a real Windows machine running MT5 Terminal to extract authoritative P1.5 broker capability specs.',
  },
  {
    id: 'OWN-003',
    title: 'Confirm initial Investment Mandate & Risk Profile defaults',
    detail: 'Base capital 2,000 USD with Normal Mode (0.20% target / 0.35% max / 1.00% open portfolio / 7% hard DD) as engineering defaults for Demo.',
  },
];
