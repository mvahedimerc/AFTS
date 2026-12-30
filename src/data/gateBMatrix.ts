import type { GateBMatrix } from '../types/aftsApi';

/**
 * Offline reference mirror of docs/phases/Phase-02_Gate_B_Qualification_Matrix.md.
 * Displayed ONLY when the live GET /v1/qualification/gate-b endpoint is unreachable,
 * and always explicitly labeled as a local reference document (not live backend verification).
 */
export const OFFLINE_GATE_B_MATRIX: GateBMatrix = {
  overall_decision: 'BLOCKED',
  intended_broker: 'IFC Markets',
  broker_configuration_state: 'IFCMarkets-Demo (OWNER_VERIFIED_STALE_QUOTE)',
  baseline_commit: '963a0e4a5aca05c761fc794bd9b611a0a2b351fd',
  baseline_ci_run: '24',
  counts: {
    PASS: 30,
    FAIL: 0,
    WARN: 1,
    BLOCKED: 1,
    NOT_VERIFIED: 4,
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
          requirement: 'Frozen 15-call read-only MT5 allowlist, lazy SDK import, zero dynamic getattr dispatcher, SIMULATED provenance tag, login redaction in discovery.py:to_dict()',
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
          requirement: 'Windows deployment scripts PS 5.1 static safety, IFC Markets MT5 & MetaEditor discovery, fail-closed Gate B status',
          evidence: 'deploy/windows/*.ps1, test_phase2_security_guards.py',
          status: 'PASS',
        },
        {
          id: 'GB-C09',
          requirement: '15-check harness covers PASS, STALE (weekend closure note, threshold unchanged), INVALID (fail-closed steps 8 & 14), symbol_spec, redacted profile_summary, login redaction',
          evidence: 'deploy/windows/verify_mt5_readonly.py, test_phase2_verify_harness.py',
          status: 'PASS',
        },
        {
          id: 'GB-C10',
          requirement: 'MQL5 static zero-execution scan & contract constant/allowlist/error-code parity + standalone parity script (uncompiled on Linux)',
          evidence: 'mql5/, test_phase2_ifc07_and_parity.py',
          status: 'PASS',
        },
        {
          id: 'GB-C11',
          requirement: 'Unified qualification JSON schema (6-status taxonomy + Windows check fields), offline validator, single-line PS 5.1 runbook, Persian guide',
          evidence: 'deploy/windows/qualification_report_schema.json, validate_qualification_report.py, README.md, FA_OPERATIONAL_AND_TROUBLESHOOTING_GUIDE.md',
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
      title: '2. Automated CI Verification (GitHub Actions Run #24 — 963a0e4a)',
      items: [
        { id: 'GB-CI01', requirement: 'Ruff (core database apps infrastructure deploy tests)', evidence: 'Run #24', status: 'PASS' },
        { id: 'GB-CI02', requirement: 'Mypy strict (core database apps infrastructure deploy)', evidence: 'Run #24', status: 'PASS' },
        { id: 'GB-CI03', requirement: 'PostgreSQL 16 + Alembic upgrade / downgrade / upgrade', evidence: 'Run #24', status: 'PASS' },
        { id: 'GB-CI04', requirement: 'Pytest suite (incl. FastAPI TestClient HTTP tests)', evidence: 'Run #24', status: 'PASS' },
        { id: 'GB-CI05', requirement: 'unittest normal & optimized (-O)', evidence: 'Run #24 + local container', status: 'PASS' },
        { id: 'GB-CI06', requirement: 'pip-audit dependency security audit', evidence: 'Run #24', status: 'PASS' },
        { id: 'GB-CI07', requirement: 'Frontend (tsc, Vitest, vite build, npm audit, asset guard)', evidence: 'Run #24 + local container', status: 'PASS' },
        { id: 'GB-CI08', requirement: 'Secret scan (gitleaks)', evidence: 'Run #24', status: 'PASS' },
      ],
    },
    {
      title: '3. Windows Host Verification (Windows 10 x64 — D:\\WRK\\AFTS)',
      items: [
        { id: 'GB-W01', requirement: 'PowerShell 5.1 runtime parse & execution of preflight (check_prerequisites.ps1)', evidence: 'Runbook Step 1', status: 'NOT_VERIFIED' },
        { id: 'GB-W02', requirement: 'Windows 10 x64 + Python 3.13.2 x64 + %LOCALAPPDATA%\\AFTS\\venv + MetaTrader5 5.0.6231', evidence: 'Owner-confirmed environment', status: 'PASS' },
        { id: 'GB-W03', requirement: 'Windows DPAPI round-trip (DPAPI_ROUNDTRIP_PASS)', evidence: 'Owner-verified; qualification_evidence dpapi-check', status: 'PASS' },
        { id: 'GB-W04', requirement: 'Windows start/health/stop API lifecycle (127.0.0.1, workers=1, ACLs on logs/run/reports/evidence, HTTP 405 GET-only)', evidence: 'Runbook Step 3 (-VerifyApi)', status: 'NOT_VERIFIED' },
        { id: 'GB-W05', requirement: 'Windows Time sync (w32tm /query /status: real NTP source, stratum, offset <= ±30s)', evidence: 'Runbook Step 1', status: 'NOT_VERIFIED' },
        { id: 'GB-W06', requirement: 'MetaEditor compilation of EA & Parity script (0 errors, 0 warnings)', evidence: 'Owner-verified; qualification_evidence compile-check', status: 'PASS' },
        { id: 'GB-W07', requirement: 'MQL5 on-terminal parity run (pass=38 fail=0 safety flags false)', evidence: 'Owner-verified; qualification_evidence parity-check', status: 'PASS' },
      ],
    },
    {
      title: '4. Real IFC Markets MT5 Verification (IFCMarkets-Demo / DEMO)',
      items: [
        { id: 'GB-F01', requirement: 'Real IFC Markets terminal discovery (C:\\Program Files\\IFC Markets MT5\\terminal64.exe)', evidence: 'Owner-verified', status: 'PASS' },
        { id: 'GB-F02', requirement: 'Confirmed broker_id=ifc_markets, IFCMarkets-Demo, DEMO (login/currency/leverage NOT hardcoded)', evidence: 'Owner-verified', status: 'PASS' },
        { id: 'GB-F03', requirement: 'Real 612 symbols read, EURUSD 27-field spec complete, BrokerCapabilityProfile complete', evidence: 'Owner-verified', status: 'PASS' },
        { id: 'GB-F04', requirement: 'Live quote freshness (FRESH) — genuine STALE: last EURUSD tick 2026-12-24 18:59:59 UTC (Sunday 2026-12-27)', evidence: 'Threshold NOT weakened; re-verify open market', status: 'WARN' },
        { id: 'GB-F05', requirement: 'Exact account/server/terminal binding match with zero PROFILE_BINDING_MISMATCH', evidence: 'Owner-verified', status: 'PASS' },
        { id: 'GB-F06', requirement: 'Verification that zero orders/positions can be mutated in read-only mode (Algo Trading OFF)', evidence: 'Final Windows qualification report', status: 'NOT_VERIFIED' },
      ],
    },
    {
      title: '5. Operational / Security Qualification',
      items: [
        { id: 'GB-O01', requirement: 'Zero secrets/credentials in repo, .env.template, logs, discovery.py:to_dict(), or verification JSON (***<last3> redaction)', evidence: '', status: 'PASS' },
        { id: 'GB-O02', requirement: 'All 5 immutable safety invariants enforced across Python, API, IFC-07, MQL5, and PowerShell', evidence: '', status: 'PASS' },
        { id: 'GB-O03', requirement: 'Consolidated redacted qualification_report_<timestamp>.json passing offline validator (READY_FOR_GATE_B_SIGN_OFF)', evidence: '', status: 'BLOCKED' },
        { id: 'GB-O04', requirement: 'Order execution / Demo trading / Live trading / Phase 3–4 subsystems', evidence: 'strictly out of scope / NOT_AUTHORIZED', status: 'NOT_APPLICABLE' },
        { id: 'GB-O05', requirement: 'Repository visibility (PUBLIC until final project completion per owner directive)', evidence: 'tracked in ARR-010/OWN-005', status: 'NOT_APPLICABLE' },
      ],
    },
  ],
};
