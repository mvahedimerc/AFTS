# AFTS — Security Architecture & `IFC-07` Threat Model

**Status:** AUTHORITATIVE SPECIFICATION — Cross-language contract tests (`Python` + `MQL5`) required in Phase 2 before claiming cryptographic enforcement.
**Authority:** `ADR-0004`.

> **Explicit Security Axiom:** `HMAC-SHA256` provides **message authentication and integrity only — NOT confidentiality.** Binding to `localhost` (`127.0.0.1`) alone does **NOT** make a local protocol secure.

---

## 1. Complete 20-Point `IFC-07` Security Specification

| # | Security Area | Authoritative Requirement |
|---:|---|---|
| 1 | **Initial Key Provisioning** | Offline/installer generation using OS CSPRNG (`>= 256-bit`). Never committed to Git, embedded in EA inputs, or passed via Frontend/CLI args. |
| 2 | **Python & EA Peer Auth** | Mutual challenge-response handshake (`HELLO → SERVER_CHALLENGE → CLIENT_PROOF + CLIENT_CHALLENGE → SERVER_PROOF + AUTH_OK`). Both peers prove key knowledge. |
| 3 | **Session Creation & Termination** | Explicit TTL per session; graceful `CLOSE` message; immediate termination on auth error, MAC mismatch, sequence jump, idle timeout, or unexpected EOF. |
| 4 | **Session Identifier Binding** | Every MAC covers `session_id` + `session_epoch` + `protocol_version` + header + canonical payload, preventing cross-session splicing. |
| 5 | **Account & Terminal Binding** | Envelope carries `account_login`, `broker_server`, `terminal_id`. EA rejects if mismatch with `AccountInfoInteger(ACCOUNT_LOGIN)` / `ACCOUNT_SERVER` (`ERR_UNAUTHORIZED_ACCOUNT`). |
| 6 | **Key Storage & Access Control** | Stored protected by **Windows DPAPI** (`CryptProtectData`) under a dedicated low-privilege Windows service account with restrictive NTFS DACLs (`icacls`). |
| 7 | **Key Rotation** | Planned rotation supports short dual-key window with full audit trail; emergency rotation on suspected compromise immediately revokes old key and locks system until owner approval. |
| 8 | **Nonce Generation & Persistence** | 128-bit CSPRNG nonces per handshake and sensitive command; bounded in-memory set per session + durable last-accepted epoch marker on disk. |
| 9 | **Sequence Persistence Across Restart** | Monotonic `session_epoch` (persisted durably in PostgreSQL & EA state file) + per-session strictly increasing `sequence`. Restarts increment `session_epoch` — never reset into replayable range. |
| 10 | **Replay Detection Across Sessions** | Any frame with `session_epoch < current_epoch`, stale `session_id`, duplicate `nonce`, or `sequence <= last_seq` is rejected (`ERR_REPLAY` / `ERR_STALE_EPOCH`). |
| 11 | **Clock Skew** | UTC ISO-8601 timestamps; default acceptance window `±30s` (configurable). Excessive skew → fail closed + `P14` alert. |
| 12 | **Message Freshness** | Authorization/execution messages carry explicit `issued_at_utc` and `expires_at_utc`; EA independently rejects expired instructions even with valid MAC. |
| 13 | **Auth Failure Behavior** | Fail closed, drop socket, log redacted security event (`P13`), exponential backoff + lockout after `N` consecutive failures, trigger critical alert; repeated/tamper events lock trading until owner approval. |
| 14 | **Confidentiality Assessment** | Plaintext loopback TCP exposes payloads (account balance, orders, tickets) to **same-host malware or privileged local processes**. Baseline mitigation: dedicated Windows user account isolation + NTFS DACLs + no public ports. **Upgrade option (if threat model requires same-host eavesdropping defense):** Windows Named Pipes with strict Security Descriptor ACLs or local `mTLS` (ADR amendment required before enabling). |
| 15 | **Message Integrity** | Canonical UTF-8 JSON serialized deterministically + `HMAC-SHA256` verified using constant-time comparison (`hmac.compare_digest` / equivalent constant-time loop in MQL5). |
| 16 | **Multi-Terminal Isolation** | Distinct loopback port, DPAPI secret, `terminal_id`, and persisted `session_epoch` per MT5 terminal instance. |
| 17 | **Multi-Account Isolation** | Strict `account_id` partitioning in DB/API/EA; concurrent multi-account execution stays disabled until Multi-Account Accounting & Aggregated Risk pass qualification. |
| 18 | **Resource Exhaustion / Oversized Frames** | Reject any declared length `== 0` or `> 1,048,576 bytes` **before** allocating payload buffer; impose read timeout, max JSON nesting depth, and connection limit (`1` active peer per terminal port). |
| 19 | **Protocol Version Compatibility** | Explicit `protocol_version` (major.minor) negotiated in `HELLO`; incompatible major version fails closed with `ERR_VERSION_MISMATCH`. |
| 20 | **Recovery After Partial Comm Failure** | Any truncated frame or dropped socket invalidates session; `OnTimer` remains non-blocking (`OnTick` never waits); Python enters `E2/R` and reconciles broker state before new entries. |

---

## 2. Behavior When Python Becomes Unavailable
- EA rejects all new entry commands and any expired authorizations.
- EA **keeps** its independent Local Safety Guard active and preserves server-side SL/TP.
- EA does **not** run strategies or initiate autonomous entries.
- Upon reconnection, full handshake + incremented `session_epoch` + full Broker Reconciliation are mandatory before resuming `E0`.

---

## 3. Repository Hygiene & Public Asset Audit (`ARR-014`, `ARR-016`)

### Public Assets Relocation (`ARR-014` / `A6`)
| Original Public Path | Non-Public Archive Path | Size (Bytes) | SHA-256 Verified | Keyword Scan Result | Status |
|---|---|---:|---|---|---|
| `public/assets/aistudio/Paste_December_23__2026_-_8_21PM_769e4d71` | `docs/archive/Paste_December_23__2026_-_8_21PM_769e4d71` | `29,796` | `769e4d71...` (exact match) | `0` literal keys/tokens/emails/URLs found | **Relocated out of `public/`** |
| `public/assets/aistudio/Paste_December_23__2026_-_8_49PM_3686e151` | `docs/archive/Paste_December_23__2026_-_8_49PM_3686e151` | `27,925` | `3686e151...` (exact match) | `0` literal keys/tokens/emails/URLs found | **Relocated out of `public/`** |

*(Caveat: A keyword grep check is **not** a complete security audit. Full secret scanning via `gitleaks` or equivalent must run in CI / on the real Git repository.)*

### Hygiene & Build Security Controls (Phase 1)
- **`.gitignore`:** Excludes `.env*` (except `.env.example`), `.venv/`, `__pycache__/`, local DBs, `logs/`, `*.key`/`*.dpapi`, MT5 terminal local profiles, `dist/`, `node_modules/`.
- **`.env.example`:** Variable names and non-secret placeholders only, zero real secrets.
- **Lockfiles:** JS standardized on `npm` (existing `bun.lock` noted for replacement once `npm install` lockfile is verified); Python dependencies declared in `pyproject.toml`.
- **`vite.config.ts` (`allowedHosts: true`):** Kept for AI Studio preview proxy only; separate local Windows production config must serve built static assets on `127.0.0.1` behind auth with strict `Host` validation.
- **Scanning & CI (`.github/workflows/ci.yml`):** Configured for `ruff`, `mypy`, `pytest`, `tsc`, `vitest`, `npm run build`, `gitleaks` secret scan, `pip-audit`, and `npm audit`.

### Repository Security & Git Governance Checklist (`A7` — External Owner Verification Required)
*Note: `.git` and GitHub API metadata are NOT available inside this AI Studio container; none of the remote GitHub items below are claimed active until verified by the project owner.*
- [ ] Confirm GitHub repository `mvahedimerc/AFTS` visibility is **Private** (currently `UNVERIFIED` / Owner action).
- [ ] Enable branch protection on `main` (require pull request review, block direct pushes and force pushes).
- [ ] Develop all changes on feature branches (never commit directly to `main`).
- [ ] Mark CI checks (`.github/workflows/ci.yml`) as required status checks before merge.
- [ ] Enable GitHub secret scanning & push protection (plus CI `gitleaks`).
- [ ] Enable Dependabot / dependency vulnerability scanning (`pip-audit`, `npm audit`).
- [ ] Confirm zero secrets, `.env` files, private keys, or MT5 credentials are committed anywhere in Git history.
