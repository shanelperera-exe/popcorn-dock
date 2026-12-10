# Security Architecture & Verification Plan

> **Status:** Planned specification (Phase 1). Security controls will be enforced incrementally from Phase 2 onward, with deferred Phase 8 SaaS controls explicitly tracked via `TODO(security)`.

Security is designed into Popcorn Dock from Phase 1—not retrofitted after features exist.

---

## 1. Trust Boundaries & Threat Surface

```mermaid
flowchart LR
    Client["API Client (Untrusted Network Input)"] -->|TLS + Auth + Rate Limit| API["FastAPI Boundary"]
    API -->|Strict User Ownership Check| App["Application Services"]
    App -->|Parameterized ORM Queries| DB["PostgreSQL (Least-Privilege Role)"]
    App -->|Encrypted Credentials| Crypto["Fernet / AES-GCM Encryption"]
    App -->|SSRF-Checked HTTPS + Strict Timeouts| Ext["External APIs (Untrusted Responses)"]
```

Primary threats mitigated by design:
1. **Unauthorised Access / IDOR:** Unauthorized callers reading watchlists, triggering downloads, or accessing another user's provider accounts.
2. **Credential Leakage:** Exposure of API tokens, SMTP passwords, or cloud download provider keys via API responses, logs, Git commits, Redis payloads, or DB compromise.
3. **Unintended Auto-Downloads:** Background monitoring inadvertently triggering cloud downloads without explicit user consent.
4. **Injection & Unsafe Deserialization:** SQL injection, SSRF via untrusted source URLs, command injection, or insecure `pickle` payloads in background queues.
5. **Denial of Service / Abuse:** Unbounded API requests, unbounded pagination, or runaway external source polling.

---

## 2. Authentication & Authorization

### 2.1 Personal MVP Authentication (Phase 2–7)
- **All `/api/v1/*` endpoints MUST be authenticated** (the sole exception is `/api/v1/health/live`, which returns only `{"status": "ok"}` with zero internal details).
- Clients authenticate using `Authorization: Bearer <API_AUTH_TOKEN>`.
- Tokens are verified server-side using constant-time comparison (`hmac.compare_digest`).
- **Never** accept authentication tokens in URL query parameters (`?token=...`).
- The backend maps the verified personal token to the seeded default owner `User` in `AuthContext`.

### 2.2 Multi-User SaaS Authentication Evolution (Phase 8)
- `TODO(security)` **[Phase 8 — Local Auth, OAuth/OIDC & MFA]:** Defer multi-user password login, OAuth 2.0/OIDC social/SSO login, MFA (TOTP/WebAuthn), and leaked-password checking (HIBP/k-anonymity) until Phase 8, because Phases 2–7 operate strictly as a single-user personal backend with a server-configured bearer token.
- When Phase 8 introduces multi-user accounts:
  - **Password Validation & Hashing:** Enforce strong passwords (minimum 12 characters recommended, minimum 8 hard floor, up to 128 characters, allow all characters/Unicode without rigid composition rules), validate strength via an established library, and hash with **Argon2id** (`argon2-cffi` / `pwdlib[argon2]`) using unique per-user salts.
  - **Sessions / Cookies (when Web Frontend / BFF is introduced):**
    - Never store session tokens or Bearer JWTs in `localStorage` or `sessionStorage`.
    - Use hardened server-side session cookies prefixed with `__Host-` (or `__Secure-`), with `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`), no broad `Domain`, and bounded expiration / inactivity timeout.
    - Enforce CSRF protection (Synchronizer Token or Double-Submit Cookie) on all state-changing requests (`POST`, `PATCH`, `DELETE`) when cookie auth is active, including login/logout/signup/password-reset/settings endpoints. Never rely solely on `SameSite`.
    - Invalidate **all** active sessions and tokens on logout, password change, account deactivation, or deletion.
  - **JWT (if stateless API tokens are issued):** Hardcode expected verification algorithm (e.g., `EdDSA` or `HS256` with CSPRNG key), strictly reject `alg: "none"`, enforce `exp`/`nbf`/`iat`, and maintain revocation capability.

### 2.3 Authorization & Resource Ownership
- **Server-Side Ownership Enforcement:** Every repository query and service method operating on user-owned entities (`watchlist_entries`, `monitoring_jobs`, `notifications`, `download_provider_accounts`, `download_requests`, `application_settings`) MUST take `user_id` from server-verified `AuthContext` and include `WHERE user_id = :user_id` at the database query layer.
- **Role-Based Access Control (RBAC):** Enforce explicit role checks (`owner`, `admin`, `user`) for privileged actions (e.g., modifying global `sources` or global `application_settings`).
- **Fail Closed:** Missing auth context, invalid token, or inactive user (`is_active = false`) always fails closed with `401`/`403`.

---

## 3. Secrets & Credential Management

- **Zero Hardcoded Secrets & Zero Literal Fallbacks:** Required secrets (`API_AUTH_TOKEN`, `CREDENTIALS_ENCRYPTION_KEY`, `DATABASE_URL`) have **no** default values in code. Startup fails fast with a clear configuration error if missing in `development`, `staging`, or `production`. In automated `testing`, fixtures generate ephemeral random secrets via Python's `secrets` / `Fernet.generate_key()`.
- **Provider Credentials at Rest:**
  - Encrypted before persistence using authenticated encryption (`cryptography.fernet.Fernet` / AES-256-GCM) via `CredentialEncryptor`.
  - Stored with `key_version` so master keys can be rotated via `MultiFernet` without downtime.
  - Production deployments MUST inject master keys via a secrets manager / KMS (never committed to Git or stored unencrypted on disk).
- **Credential Non-Exposure Guarantee:**
  - `encrypted_credentials` and decrypted secrets are **never** included in API response schemas, Celery task arguments, Redis keys, or error traces.
  - API endpoints return only safe metadata (`provider_key`, `display_name`, `connection_status`, `has_credentials: true`, `last_verified_at`).

---

## 4. Database Security

- **SQL Injection Prevention:** Strictly use SQLAlchemy 2.x ORM / parameterized queries. String concatenation or f-strings in SQL statements are forbidden.
- **Least-Privilege Roles:**
  - Runtime application and worker connections use a dedicated PostgreSQL role granted only `SELECT`, `INSERT`, `UPDATE`, `DELETE` on application tables—never superuser or DDL privileges (`DROP`, `ALTER`, `CREATE`).
  - Alembic migrations run under a separate migration role (`DATABASE_MIGRATION_URL`) in staging/production.
- **Transport Encryption:** Production PostgreSQL connections MUST enforce TLS (`sslmode=verify-full`) and support mTLS client certificates.
  - `TODO(security)` **[Production Deployment — DB mTLS]:** Local Docker development uses loopback PostgreSQL on `127.0.0.1`; enforce TLS/mTLS certificates before any remote or SaaS database deployment.
- **Error Masking:** Raw SQLAlchemy / PostgreSQL error messages are logged internally and mapped to generic safe API errors.

---

## 5. HTTP Hardening, CORS, Rate Limiting & SSRF

### 5.1 Security Headers & Allowed Methods
- **Allowed HTTP Methods:** Explicitly allow only `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS` (and `HEAD` where standard). Reject `TRACE`, `CONNECT`, and unused methods.
- **Mandatory Response Headers (Middleware):**
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: no-referrer`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
  - `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on API JSON responses (Swagger UI `/docs` enabled only in `development`, disabled by default in `production`).
  - `Cache-Control: no-store` on authenticated API responses containing user data, download links, or provider details.
- **CORS Policy:** Disabled (`allow_origins=[]`) during backend-only MVP. When a frontend is introduced, only explicit trusted origins may be configured—never wildcard `*` with credentials.

### 5.2 Rate Limiting
- All API routes (including auth failures) are rate-limited via Redis sliding-window counters (`RATE_LIMIT_DEFAULT_PER_MINUTE`, stricter `RATE_LIMIT_WRITE_PER_MINUTE` on `POST`/`PATCH`/`DELETE` and trigger endpoints).
- External source adapters additionally obey per-source rate limits stored in `sources`.

### 5.3 Safe External URLs, Download References & File Handling
- **SSRF Guard:** Every configured `base_url` and external HTTP request URL is validated against an allow-list of schemes (`https://` in production; `http://` only for explicit local mock/test URLs when configured) and resolved DNS IPs are checked to block loopback (`127.0.0.0/8`, `::1`), private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`, cloud metadata), and multicast addresses.
- **Download Reference Validation:** Validate `download_reference` syntax strictly per `download_reference_type` (`magnet:?xt=urn:btih:...`, validated `https://`, or opaque provider reference). Never pass download references or titles to shell commands (`subprocess`, `os.system`) or filesystem paths.
- **No Untrusted File Uploads in MVP:** Phase 2–7 does not accept file uploads. If file uploads (e.g., `.torrent` or watchlist import files) are added in a future phase, they MUST enforce allow-listed extensions + magic-byte validation, strict size limits, randomized UUID storage names outside web root, non-executable storage, disabled XML DTD/XXE parsing, and malware scanning (`TODO(security)`).
- **Safe Serialization:** Use JSON / Pydantic strictly everywhere (API, Redis cache, Celery broker). Never use `pickle`, `marshal`, or unsafe `yaml.load`.

---

## 6. Secure Logging & Local Testing Rules

- **Sensitive Field Redaction:** `structlog` redaction processor strips all auth headers, tokens, passwords, provider keys, and sensitive query parameters before log emission.
- **Local & Test Server Binding:** FastAPI dev/test servers, PostgreSQL, and Redis in test environments **MUST bind to `127.0.0.1` / `localhost`**, never `0.0.0.0`.
- **Dependency Vulnerability Scanning:** CI runs `pip-audit` (or `uv` lockfile vulnerability scanning) and static security checks (`ruff` Bandit/`S` rules) on every pull request.

---

## 7. Security Verification Plan

Every phase from Phase 2 onward MUST validate the applicable security controls before milestone sign-off:

| Verification Check | Automated Test / Gate | Target Phase |
|---|---|---|
| Unauthenticated requests to `/api/v1/*` (except `/health/live`) return `401` | Integration test | Phase 2 |
| Missing `API_AUTH_TOKEN` or `CREDENTIALS_ENCRYPTION_KEY` fails startup fast (no fallback) | Unit test | Phase 2 |
| Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `CSP`, `Cache-Control: no-store`) present on responses | Integration test | Phase 2 |
| Rate limiter returns `429` when threshold exceeded | Integration test | Phase 2 |
| Cross-user IDOR tests (User B cannot read/update/delete User A's watchlist, notifications, providers, or downloads) | Integration test | Phase 3, 5, 6 |
| Monitoring pipeline cannot invoke `DownloadService` (import-graph / behavioural test) | Unit + E2E test | Phase 4, 5 |
| Provider credentials encrypted in DB (plaintext absent from DB row, API response, and captured logs) | Integration test | Phase 5 |
| SSRF guard blocks `127.0.0.1`, `169.254.169.254`, `10.0.0.1`, and `file://` URLs | Unit test | Phase 4, 5 |
| Celery rejects `pickle` serialization (`accept_content == ["json"]`) | Unit test | Phase 2 |
| Static security linting (`ruff` `S` rules) + dependency audit (`pip-audit`) pass cleanly | CI gate | Phase 2+ |
| Local test server and DB bind strictly to `127.0.0.1` | Test harness assertion | Phase 2+ |
