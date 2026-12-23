# AFTS — Inter-Module Interface Contracts (`IFC-01` through `IFC-16`)

**Status:** CONTRACT INVENTORY & `IFC-07` WIRE SPECIFICATION (No code schemas generated yet; scheduled across Phases 1–5).
**Validation Rule:** Every contract must eventually carry versioned JSON Schema + Pydantic v2 model + (where relevant) MQL5 struct + valid/invalid fixture tests.

| ID | Contract Name | Producer → Consumer | Primary Phase | Schema Status |
|---|---|---|---|---|
| `IFC-01` | Market Data Contract | `P1` → `P2, P4, P7` | Phase 2 (raw) / 5A (full) | `SPEC_ONLY` |
| `IFC-02` | Feature Contract | `P2` → `P3, P4` | Phase 5B | `SPEC_ONLY` |
| `IFC-03` | Prediction Contract | `P3` → `P4, P5, P12` | Phase 5E | `SPEC_ONLY` |
| `IFC-04` | Strategy Signal Contract | `P4` → `P5` | Phase 5C | `SPEC_ONLY` |
| `IFC-05` | Portfolio Allocation Contract | `P5` → `P7` | Phase 5D | `SPEC_ONLY` |
| `IFC-06` | Risk Authorization Contract | `P7` → `P8` | Phase 3 | `SPEC_ONLY` |
| `IFC-07` | Python–MQL5 Secure Protocol | `Python Core` ↔ `MQL5 EA` | Phase 2 (RO) / 4 (Exec) | `SPEC_LOCKED_PENDING_IMPL` |
| `IFC-08` | Broker Execution Contract | `P8` ↔ `MT5 Adapter` | Phase 2 (RO) / 4 (Exec) | `SPEC_ONLY` |
| `IFC-09` | Position Management Contract | `P8` ↔ `P7, P9` | Phase 4 | `SPEC_ONLY` |
| `IFC-10` | Accounting & Ledger Contract | `P8/MT5` → `P9` → `P10` | Phase 3 | `SPEC_ONLY` |
| `IFC-11` | Model Governance Contract | `P11/P12` → `P3` | Phase 5E / 6 | `SPEC_ONLY` |
| `IFC-12` | Audit & Event Contract | All → `P13, P14` | Phase 1 (base) / 6 (full) | `SPEC_ONLY` |
| `IFC-13` | Investment Mandate Contract | `P0` → `P5, P7, P8` | Phase 3 | `SPEC_ONLY` |
| `IFC-14` | Risk Assessment Contract | `P7` → `Audit, P15` | Phase 3 | `SPEC_ONLY` |
| `IFC-15` | Risk Reservation & Auth Contract | `P7` ↔ `DB` ↔ `P8` | Phase 3 | `SPEC_ONLY` |
| `IFC-16` | Risk State & Emergency Event Contract | `P7/P8` → `P14, P15` | Phase 4 | `SPEC_ONLY` |

## `IFC-07` Wire Framing Summary
*(Full 20-point threat model and security requirements live canonically in `docs/architecture/AFTS_Security_and_Threat_Model.md`.)*
- Transport: TCP loopback `127.0.0.1` only (never `0.0.0.0`).
- Frame: `4-byte uint32 big-endian` length prefix + `UTF-8 JSON` payload (`max = 1,048,576 bytes`).
- Financial precision: Monetary and volume values serialized as **JSON strings** (e.g., `"0.01"`), never IEEE-754 JSON numbers.
- Envelope fields: `protocol_version`, `session_id`, `session_epoch`, `message_id`, `correlation_id`, `causation_id`, `idempotency_key` (mutating msgs), `sequence`, `timestamp_utc`, `nonce`, `account_login`, `broker_server`, `message_type`, `payload`, `mac`.
- Phase 2 Read-Only allowlist: `HEARTBEAT`, `GET_ACCOUNT_INFO`, `GET_SYMBOLS`, `GET_SYMBOL_INFO`, `GET_TICK`, `GET_POSITIONS`, `GET_ORDERS`, `GET_HISTORY`. All mutating commands return `ERR_READ_ONLY_MODE`.
