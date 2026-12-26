import type { GateBMatrix } from '../types/aftsApi';

/**
 * Offline reference mirror of docs/phases/Phase-02_Gate_B_Qualification_Matrix.md.
 * Displayed ONLY when the live GET /v1/qualification/gate-b endpoint is unreachable,
 * and always explicitly labeled as a local reference document (not live backend verification).
 */
export const OFFLINE_GATE_B_MATRIX: GateBMatrix = {
  overall_decision: 'BLOCKED',
  intended_broker: 'Forexer',
  broker_configuration_state: 'NOT_CONFIGURED',
  baseline_commit: 'e063bbdae31701cf75e5d970fdea356638f15348',
  baseline_ci_run: '51865979531',
  counts: {
    PASS: 22,
    FAIL: 0,
    BLOCKED: 7,
    NOT_VERIFIED: 7,
    NOT_APPLICABLE: 2,
  },
  sections: [
    {
      title: '1. Code-Level Verification (Local & Repository Source)',
      items: [
        {
          id: 'GB-C01',
          requirement: 'Broker-neutral DTOs, 27-field SymbolSpecDTO, BrokerCapabilityProfile, deterministic SHA-256, validate_profile_binding',
          evidence: 'core/broker/models.py, test_phase2_mt5_and_discovery.py',
          status: 'PASS',
        },
        {
          id: 'GB-C02',
          requirement: 'Exact Decimal MT5 parsing (rejects bool, NaN, Inf, empty/non-numeric strings)',
          evidence: 'core/broker/models.py, test_phase2_mt5_and_discovery.py',
          status: 'PASS',
        },
        {
          id: 'GB-C03',
          requirement: 'Frozen 15-call read-only MT5 allowlist, lazy SDK import, zero dynamic getattr dispatcher, SIMULATED provenance tag',
          evidence: 'infrastructure/mt5/adapter.py, discovery.py, test_phase2_security_guards.py',
          status: 'PASS',
        },
        {
          id: 'GB-C04',
          requirement: 'IFC-07 uint32 BE framing, 1 MiB pre-alloc cap, 17-message allowlist, canonical JSON, decimal-string check, HMAC-SHA256',
          evidence: 'core/broker/ifc07.py, contracts/fixtures/ifc07_protocol_vectors.json',
          status: 'PASS',
        },
        {
          id: 'GB-C05',
          requirement: 'Replay, session_epoch, sequence gap, nonce reuse, clock skew (±30s), idle timeout, session TTL, bad challenge, lockout',
          evidence: 'tests/unit/test_phase2_ifc07_and_parity.py',
          status: 'PASS',
        },
        {
          id: 'GB-C06',
          requirement: 'Read-only application service & 10 strict GET-only FastAPI routes (fail-closed 503/400)',
          evidence: 'apps/application/read_only_mt5_service.py, apps/api/mt5_routes.py, apps/api/main.py',
          status: 'PASS',
        },
        {
          id: 'GB-C07',
          requirement: 'Non-Windows DPAPI fail-closed behavior (zero plaintext fallback, min 32-byte key check)',
          evidence: 'infrastructure/security/dpapi.py, test_phase2_security_guards.py',
          status: 'PASS',
        },
        {
          id: 'GB-C08',
          requirement: 'Windows deployment scripts PS 5.1 static safety, PID ownership, ACL, fail-closed env, invariant check',
          evidence: 'deploy/windows/*.ps1, test_phase2_security_guards.py',
          status: 'PASS',
        },
        {
          id: 'GB-C09',
          requirement: '15-check harness covers PASS, STALE, INVALID, binding mismatch FAIL, missing account FAIL, incomplete spec WARN, login redaction',
          evidence: 'deploy/windows/verify_mt5_readonly.py, test_phase2_verify_harness.py',
          status: 'PASS',
        },
        {
          id: 'GB-C10',
          requirement: 'MQL5 static zero-execution scan & contract constant/allowlist/error-code parity with Python header',
          evidence: 'mql5/, test_phase2_ifc07_and_parity.py',
          status: 'PASS',
        },
        {
          id: 'GB-C11',
          requirement: 'Unified qualification JSON schema + Persian operational & troubleshooting guide',
          evidence: 'deploy/windows/qualification_report_schema.json, FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md',
          status: 'PASS',
        },
        {
          id: 'GB-C12',
          requirement: 'Architecture import-boundary AST guards & cycle detection (D.5 / ADR-0009)',
          evidence: 'tests/unit/test_arch_boundaries.py',
          status: 'PASS',
        },
      ],
    },
    {
      title: '2. Automated CI Verification (GitHub Actions Run #16 — e063bbda)',
      items: [
        { id: 'GB-CI01', requirement: 'Ruff (core database apps infrastructure deploy tests)', evidence: 'Run #16 51865979531', status: 'PASS' },
        { id: 'GB-CI02', requirement: 'Mypy strict (core database apps infrastructure deploy)', evidence: 'Run #16 51865979531', status: 'PASS' },
        { id: 'GB-CI03', requirement: 'PostgreSQL 16 + Alembic upgrade / downgrade / upgrade', evidence: 'Run #16 51865979531', status: 'PASS' },
        { id: 'GB-CI04', requirement: 'Pytest suite (incl. FastAPI TestClient HTTP tests)', evidence: 'Run #16 51865979531', status: 'PASS' },
        { id: 'GB-CI05', requirement: 'unittest normal & optimized (-O)', evidence: 'Run #16 + local container', status: 'PASS' },
        { id: 'GB-CI06', requirement: 'pip-audit dependency security audit', evidence: 'Run #16 51865979531', status: 'PASS' },
        { id: 'GB-CI07', requirement: 'Frontend (tsc, Vitest, vite build, npm audit, asset guard)', evidence: 'Run #16 + local container', status: 'PASS' },
        { id: 'GB-CI08', requirement: 'Secret scan (gitleaks)', evidence: 'Run #16 51865979531', status: 'PASS' },
      ],
    },
    {
      title: '3. Windows Host Verification (Requires Owner Windows x64 Machine)',
      items: [
        { id: 'GB-W01', requirement: 'PowerShell 5.1 runtime parse & execution of preflight (check_prerequisites.ps1)', evidence: 'verify_readonly_integration.ps1 -VerifyApi', status: 'NOT_VERIFIED' },
        { id: 'GB-W02', requirement: 'Windows x64 + Python 3.11+ 64-bit + MetaTrader5 package installation', evidence: 'check_prerequisites.ps1', status: 'NOT_VERIFIED' },
        { id: 'GB-W03', requirement: 'Windows DPAPI CryptProtectData / CryptUnprotectData round-trip under service account', evidence: 'Windows host Python check', status: 'NOT_VERIFIED' },
        { id: 'GB-W04', requirement: 'Windows start/health/stop API lifecycle (127.0.0.1, workers=1, ACLs, PID ownership)', evidence: 'verify_readonly_integration.ps1 -VerifyApi', status: 'NOT_VERIFIED' },
        { id: 'GB-W05', requirement: 'Windows Time sync (w32tm /query /status) within IFC-07 ±30s clock-skew window', evidence: 'check_prerequisites.ps1', status: 'NOT_VERIFIED' },
        { id: 'GB-W06', requirement: 'MetaEditor compilation of AFTS_ReadOnly_Telemetry_EA.mq5 & AFTS_IFC07_ReadOnly.mqh (0 errors, 0 warnings)', evidence: 'Windows MetaEditor CLI/GUI', status: 'NOT_VERIFIED' },
        { id: 'GB-W07', requirement: 'MQL5 live TCP loopback socket loop + HMAC-SHA256 + epoch/sequence replay parity', evidence: 'Windows MT5 + Python peer test', status: 'NOT_VERIFIED' },
      ],
    },
    {
      title: '4. Real Forexer MT5 Verification (External Broker Dependency)',
      items: [
        { id: 'GB-F01', requirement: 'Real Forexer terminal discovery (terminal64.exe & data folder)', evidence: '', status: 'BLOCKED' },
        { id: 'GB-F02', requirement: 'Confirmed broker_server, redacted account_login, account_currency, leverage, account type (DEMO)', evidence: '', status: 'BLOCKED' },
        { id: 'GB-F03', requirement: 'Complete real 27-field BrokerCapabilityProfile (contract/tick/volume/calc_mode/costs)', evidence: '', status: 'BLOCKED' },
        { id: 'GB-F04', requirement: 'Live quote freshness (FRESH), spread/validity check, deterministic content_sha256 reproducibility', evidence: '', status: 'BLOCKED' },
        { id: 'GB-F05', requirement: 'Exact account/server/terminal binding match with zero PROFILE_BINDING_MISMATCH', evidence: '', status: 'BLOCKED' },
        { id: 'GB-F06', requirement: 'Verification that zero orders/positions can be mutated in read-only mode (Algo Trading OFF)', evidence: '', status: 'BLOCKED' },
      ],
    },
    {
      title: '5. Operational / Security Qualification',
      items: [
        { id: 'GB-O01', requirement: 'Zero secrets/credentials in repo, .env.template, logs, or verification JSON (***<last3> redaction)', evidence: '', status: 'PASS' },
        { id: 'GB-O02', requirement: 'All 5 immutable safety invariants enforced across Python, API, IFC-07, MQL5, and PowerShell', evidence: '', status: 'PASS' },
        { id: 'GB-O03', requirement: 'Consolidated redacted qualification_report_<timestamp>.json produced on real Windows host & reviewed', evidence: '', status: 'BLOCKED' },
        { id: 'GB-O04', requirement: 'Order execution / Demo trading / Live trading / Phase 3–4 subsystems', evidence: 'strictly out of scope / NOT_AUTHORIZED', status: 'NOT_APPLICABLE' },
        { id: 'GB-O05', requirement: 'Repository visibility (PUBLIC until final project completion per owner directive)', evidence: 'tracked in ARR-010/OWN-005', status: 'NOT_APPLICABLE' },
      ],
    },
  ],
};
