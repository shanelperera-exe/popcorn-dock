# Testing Strategy

> **Status:** Planned specification (Phase 1). Test infrastructure will be established in Phase 2 and expanded alongside every milestone in Phases 3–7.

Testing is mandatory throughout Popcorn Dock development. Every feature, bug fix, and refactor must ship with meaningful automated tests using **Pytest**.

---

## 1. Testing Pyramid & Directory Structure

Planned test directory inside `backend/tests/`:

```text
backend/tests/
├── conftest.py                 # Shared async engine, DB rollback fixtures, test settings, auth headers
├── factories/                  # Deterministic test data builders (Media, Watchlist, Release, Download)
├── unit/                       # Fast, zero-I/O pure logic tests
│   ├── domain/
│   │   ├── test_release_normalizer.py
│   │   ├── test_release_matcher.py
│   │   ├── test_release_deduplication.py
│   │   └── test_download_state_machine.py
│   └── core/
│       ├── test_credential_encryption.py
│       └── test_ssrf_guard.py
├── integration/                # PostgreSQL, Redis, FastAPI API, Celery tasks, adapter contracts
│   ├── repositories/
│   ├── api/
│   ├── workers/
│   └── adapters/
└── e2e/                        # Complete multi-step backend workflow verification
    ├── test_availability_workflow.py
    └── test_manual_download_workflow.py
```

---

## 2. Testing Levels & Mandatory Coverage

### 2.1 Unit Tests (`tests/unit/`)
- **Characteristics:** Sub-millisecond execution, zero database/network/Redis dependencies.
- **Must cover:**
  - Release title normalisation (movies, TV episodes `S01E05`/`1x05`, season packs, codecs, resolutions, audio tags, malformed strings, Unicode).
  - Matching engine confidence scoring, media-type gating, year mismatch penalties, season/episode alignment, and watchlist preference filtering.
  - Duplicate release fingerprinting and identifier extraction.
  - Download state machine allowed & forbidden transitions.
  - Encryption/decryption round-trip, key version rotation, and tampered-ciphertext rejection.
  - SSRF URL validator and download-reference scheme validator.
  - Settings startup validation (missing secrets fail fast; no hardcoded defaults).

### 2.2 Integration Tests (`tests/integration/`)
- **Characteristics:** Run against an isolated local test PostgreSQL database (`127.0.0.1`) and test Redis instance (or isolated test DB/prefix), with all external HTTP services mocked via `respx` / `httpx.MockTransport`.
- **Must cover:**
  - Clean database migration test (`alembic upgrade head` + `downgrade` smoke test).
  - Repository CRUD, partial unique indexes (e.g., soft-deleted watchlist re-add, single default provider, duplicate notification `dedupe_key`), and strict `user_id` ownership isolation (IDOR tests).
  - API endpoints via `httpx.AsyncClient(transport=ASGITransport(app=app))`: status codes, validation errors, pagination, auth rejection (`401`), rate limiting (`429`), and security headers.
  - Background worker task execution, idempotency locks, retry classification (transient vs permanent errors), and `monitoring_executions` / `download_status_history` recording.
  - Adapter contract tests for every Metadata, Source, Download Provider, and Email adapter.

### 2.3 End-to-End Backend Tests (`tests/e2e/`)
Verify the two core business workflows end-to-end with mocked external providers:

1. **Availability Workflow:**
   `Import Media → Add to Watchlist → Run Monitoring Task → Query Mock Source → Normalise & Match → Persist Release → Generate In-App Notification → Re-run Monitoring (verify zero duplicate releases & zero duplicate notifications) → Assert zero download requests were created`
2. **Manual Download Workflow:**
   `Select Discovered Release → Connect Mock Cloud Provider → Verify Credentials → Explicitly Request Download (POST /api/v1/downloads with Idempotency-Key) → Execute Submit Task → Execute Status Sync Tasks (queued → downloading → completed) → Verify Status History Audit Trail & Completion Notification`

---

## 3. Mocking, Determinism & Isolation Rules

1. **No Live External Services:** Automated tests MUST NEVER call TMDB, live availability sources, cloud download providers, or real SMTP servers. All outbound HTTP calls are intercepted with `respx` or fake adapter implementations.
2. **Database Isolation:** Each integration test runs inside a rolled-back transaction or truncated isolated test schema so test ordering never affects results.
3. **Test Network Binding:** Test servers, test PostgreSQL, and test Redis MUST listen strictly on `127.0.0.1` / `localhost` (never `0.0.0.0`).
4. **Factories Over Brittle Fixtures:** Use small, composable factory helpers (`tests/factories/`) with explicit overrides rather than massive static JSON fixture files.
5. **Test Behaviour, Not Implementation:** Assert observable outcomes (HTTP responses, database rows, emitted notifications, provider adapter calls) rather than private helper method call counts.

---

## 4. Failure, Retry & Security Test Matrix

Every critical pipeline must explicitly test failure scenarios:
- Upstream HTTP `500`, `502`, `429` (with `Retry-After`), and network timeouts.
- Invalid/revoked provider credentials (`401`/`403`) marking `download_provider_accounts.connection_status = 'auth_failed'` without infinite retries.
- Partial monitoring failures (1 of 2 sources fails; healthy source results still saved; execution recorded as `partial_failure`).
- Repeated `POST /api/v1/downloads` with identical `Idempotency-Key` returning the existing request rather than submitting twice.
- Cross-user authorization (IDOR) checks verifying User B receives `404`/`403` on User A's resources.
- Log redaction assertions verifying plaintext tokens/credentials never appear in captured `structlog` output.

---

## 5. Coverage Policy

- Maintain **>= 85% line coverage** overall and **>= 95% coverage** on core domain logic (`domain/releases/`, `domain/downloads/`, `infrastructure/security/`).
- Coverage thresholds are enforced as a quality signal in CI, never gamed with meaningless assertions.
