# Implementation Roadmap

> **Current Phase:** Phase 1 — Architecture, Planning & Documentation (Complete upon maintainer approval).  
> **Next Phase:** Phase 2 — Backend Foundation (Begins only after explicit user approval).

Development is divided into **8 phases** broken into small, independently verifiable milestones. Each milestone delivers testable vertical or foundational progress without large, risky merges.

---

## Phase Overview

| Phase | Name | Goal | Status |
|---|---|---|---|
| **Phase 1** | Planning & Documentation | Finalise architecture, schema, API, security, standards, ADRs, roadmap | **In Review** |
| **Phase 2** | Backend Foundation | Package scaffold, config, DB/Alembic, Celery/Redis, auth/security, health, CI | Planned |
| **Phase 3** | Core Domain Functionality | Media catalog, watchlists, release normalisation, matching, deduplication | Planned |
| **Phase 4** | Availability Monitoring | Source adapters, rate limiting, circuit breaker, scheduled/manual monitoring jobs | Planned |
| **Phase 5** | Download Management | Encrypted provider accounts, provider adapters, manual downloads, status sync | Planned |
| **Phase 6** | Notifications | In-app notifications, preferences, deduplication, optional SMTP email delivery | Planned |
| **Phase 7** | Backend Integration & Validation | E2E workflows, performance checks, security verification, final doc sync | Planned |
| **Phase 8** | Future SaaS Preparation | Multi-user auth (OAuth/Argon2), sessions/CSRF, billing, quotas, ops scaling | Future |

---

## Phase 1 — Planning & Documentation

### Milestone M1.1 — Architecture & Engineering Specification
- **Objective:** Establish complete architectural, database, API, security, testing, and workflow documentation before writing application code.
- **Scope:** Root docs (`README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `.gitignore`, `.env.example`), `docs/architecture/*`, `docs/api/api-design.md`, `docs/development/*`, `docs/implementation/*`, `docs/decisions/0001–0005`.
- **Dependencies:** None.
- **Testing Requirements:** Consistency review across all docs, schema-to-API cross-check, Mermaid diagram validation, verification that zero premature implementation files exist.
- **Acceptance Criteria:** All 10 deliverables in Section 18 of the master specification exist, align cleanly, and contain no contradictions.
- **Definition of Done:** Maintainer reviews and explicitly approves Phase 1 deliverables and open decisions.

---

## Phase 2 — Backend Foundation

### Milestone M2.1 — Python Package, Tooling & Container Skeleton
- **Objective:** Initialise the self-contained `backend/` Python project, local Docker Compose infrastructure, and automated quality gates.
- **Scope:** `backend/pyproject.toml` (`uv`, FastAPI, SQLAlchemy 2.x, `psycopg`, Alembic, Pydantic v2, HTTPX, Celery, Redis, `structlog`, `cryptography`, Ruff, Mypy, Pytest), `backend/Dockerfile`, root `docker-compose.yml` (loopback-bound Postgres 16 + Redis), root `Makefile`, `.github/workflows/ci.yml`, PR/issue templates.
- **Dependencies:** M1.1 approved.
- **Files / Modules Affected:** `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `docker-compose.yml`, `Makefile`, `.github/`.
- **Testing Requirements:** `uv sync`, `ruff format --check`, `ruff check`, `mypy`, and smoke `pytest` pass locally and in CI.
- **Acceptance Criteria:** Containers start reliably on `127.0.0.1`; `uv run` toolchain executes cleanly from a fresh checkout.
- **Definition of Done:** CI green on `develop` with zero lint, format, or type errors.

### Milestone M2.2 — Configuration, Structured Logging, Security & Error Handling
- **Objective:** Implement typed settings validation, sensitive-data redacting `structlog`, exception hierarchy, Fernet encryption utility, SSRF URL validator, and FastAPI app factory with security middleware.
- **Scope:** `config/settings.py`, `core/exceptions.py`, `core/logging.py`, `infrastructure/security/encryption.py`, `infrastructure/security/ssrf.py`, `infrastructure/security/auth.py`, `api/app.py`, `api/v1/router.py`, `/api/v1/health/live`.
- **Dependencies:** M2.1.
- **Files / Modules Affected:** `backend/src/popcorn_dock/config/`, `core/`, `infrastructure/security/`, `api/`, `main.py`, `tests/unit/core/`.
- **Testing Requirements:** Unit tests for missing-secret startup failure, encryption round-trip & key rotation, SSRF guard blocking private/loopback/metadata IPs, log redaction, and API error envelope mapping; integration tests for security headers and `401` on unauthenticated calls.
- **Acceptance Criteria:** Missing `API_AUTH_TOKEN` or `CREDENTIALS_ENCRYPTION_KEY` fails fast; `/api/v1/health/live` returns `200` with security headers; protected test route rejects invalid bearer tokens with `401`.
- **Definition of Done:** All unit/integration tests pass with >= 95% coverage on `infrastructure/security/`.

### Milestone M2.3 — Database Connectivity, Alembic, Users Bootstrap, Redis & Celery Skeleton
- **Objective:** Wire async PostgreSQL (`psycopg` v3), Unit of Work, Alembic migrations, default owner user seeding, Redis client/rate limiter, `/api/v1/health/ready`, and Celery app + async runner bridge.
- **Scope:** Initial Alembic migration creating `users` and `application_settings`; `AsyncUnitOfWork`; `UserRepository` & `SettingsRepository`; `/api/v1/settings` base endpoints; Redis sliding-window rate limiter; Celery app with `monitoring`, `downloads`, `notifications` queues and JSON-only serializer; `workers/async_runner.py`.
- **Dependencies:** M2.2.
- **Files / Modules Affected:** `backend/alembic.ini`, `backend/migrations/`, `infrastructure/database/`, `infrastructure/cache/`, `infrastructure/persistence/`, `workers/`, `api/v1/routers/health.py`, `api/v1/routers/settings.py`.
- **Testing Requirements:** Integration tests running `alembic upgrade head` on a clean test DB, verifying `/api/v1/health/ready` checks Postgres & Redis, rate-limit `429` behaviour, Celery JSON serializer enforcement, and `async_runner` execution.
- **Acceptance Criteria:** Clean DB migrates forward and backward; default local owner seeds idempotently; FastAPI and Celery worker both boot and pass health checks.
- **Definition of Done:** Complete backend foundation verified in CI; docs updated if config changed.

---

## Phase 3 — Core Domain Functionality

### Milestone M3.1 — Canonical Media Catalog & Metadata Provider Adapter
- **Objective:** Implement movies, TV shows, seasons, episodes, external IDs, metadata snapshots, and pluggable metadata provider integration (e.g., TMDB adapter).
- **Scope:** Alembic migration for `media_items`, `media_external_ids`, `media_metadata_snapshots`, `tv_seasons`, `tv_episodes`; domain entities & ports; `MediaRepository`; `MetadataProviderAdapter` + initial concrete adapter (TMDB) + registry; `MediaService`; `/api/v1/media/*` endpoints.
- **Dependencies:** M2.3.
- **Files / Modules Affected:** `migrations/versions/`, `domain/media/`, `application/media/`, `infrastructure/persistence/media*`, `integrations/metadata/`, `api/v1/routers/media.py`, `api/v1/schemas/media.py`.
- **Testing Requirements:** Unit tests for metadata mapping & deduplication by external ID; adapter contract tests using `respx` mocks; repository & API integration tests for search, import, refresh, seasons, and episodes.
- **Acceptance Criteria:** Searching and importing a movie or TV show persists canonical records, seasons, and episodes without duplicating existing external IDs.
- **Definition of Done:** All tests pass with zero live TMDB calls; OpenAPI schema accurately documents `/api/v1/media/*`.

### Milestone M3.2 — Watchlist Management
- **Objective:** Implement user-owned watchlists with quality preferences, monitoring toggles, soft delete, and duplicate prevention.
- **Scope:** Alembic migration for `watchlist_entries` (including partial unique index `WHERE deleted_at IS NULL` and due-item index); `WatchlistRepository` with mandatory `user_id` scoping; `WatchlistService`; `/api/v1/watchlist/*` endpoints.
- **Dependencies:** M3.1.
- **Files / Modules Affected:** `migrations/versions/`, `domain/watchlist/`, `application/watchlist/`, `infrastructure/persistence/watchlist*`, `api/v1/routers/watchlist.py`.
- **Testing Requirements:** Unit tests for preference validation (`min_size_mb <= max_size_mb`, `min_match_confidence`); integration tests for CRUD, duplicate rejection (`409`), soft-delete + re-add flow, and cross-user IDOR rejection.
- **Acceptance Criteria:** Users can manage watchlist entries, toggle monitoring, and configure quality filters; duplicate active entries are blocked by PostgreSQL.
- **Definition of Done:** All tests and IDOR security checks pass cleanly.

### Milestone M3.3 — Release Domain Model, Normalisation, Matching & Deduplication Engine
- **Objective:** Build the pure, reusable release normalisation, matching, scoring, and deduplication engine and persistence layer.
- **Scope:** Alembic migration for `sources`, `discovered_releases`, `release_identifiers`; pure domain `ReleaseNormalizer`, `ReleaseMatcher`, and fingerprint generator; `ReleaseRepository`; `ReleaseService`; read endpoints `/api/v1/releases/*` and `/api/v1/watchlist/{id}/releases`.
- **Dependencies:** M3.2.
- **Files / Modules Affected:** `migrations/versions/`, `domain/releases/`, `application/releases/`, `infrastructure/persistence/releases*`, `api/v1/routers/releases.py`.
- **Testing Requirements:** Comprehensive parametrized unit test suite (`>= 95%` coverage) covering movie/TV title cleaning, `SxxExx`/`1x05`/season packs, resolution/codec/format extraction, year mismatch penalties, confidence thresholds, and multi-layer deduplication; repository integration tests verifying unique constraints on `release_identifiers` and `release_fingerprint`.
- **Acceptance Criteria:** Candidate releases are normalised, accurately matched with auditable `match_details_json`, and deduplicated cleanly across identifiers and fingerprints.
- **Definition of Done:** Domain tests achieve >= 95% coverage with zero infrastructure imports inside `domain/releases/`.

---

## Phase 4 — Availability Monitoring

### Milestone M4.1 — Source Adapter Framework, Rate Limiting & Health Tracking
- **Objective:** Implement source registration, `SourceAdapter` registry, hardened HTTPX client, per-source Redis rate limiting, and circuit-breaker health tracking.
- **Scope:** `integrations/http_client.py` (with SSRF guard & timeouts), `integrations/sources/` (`SourceAdapter` registry + initial authorised reference/configurable adapter(s) + deterministic mock adapter for testing), `SourceRepository`, `SourceHealthService`, `/api/v1/sources/*` endpoints.
- **Dependencies:** M3.3.
- **Files / Modules Affected:** `integrations/http_client.py`, `integrations/sources/`, `domain/monitoring/`, `application/monitoring/`, `api/v1/routers/sources.py`.
- **Testing Requirements:** Unit tests for health state transitions (`healthy` → `degraded` → `unhealthy` → recovery) and SSRF blocking; integration tests for per-source Redis rate limits and source adapter contracts.
- **Acceptance Criteria:** Authorised sources can be registered, enabled/disabled, rate-limited, and health-checked without leaking credentials or internal configs.
- **Definition of Done:** Contract and rate-limit tests pass; zero release-matching logic exists inside source adapters.

### Milestone M4.2 — Background Monitoring Engine, Scheduling & Execution Audit
- **Objective:** Deliver scheduled and on-demand availability monitoring through Celery Beat and the `monitoring` queue with full execution auditing.
- **Scope:** Alembic migration for `monitoring_jobs` and `monitoring_executions`; `MonitoringService`; Redis distributed locks preventing overlapping sweeps; Celery tasks (`monitoring.dispatch_due_checks`, `monitoring.check_watchlist_entry`); `/api/v1/monitoring/*` endpoints.
- **Dependencies:** M4.1.
- **Files / Modules Affected:** `migrations/versions/`, `application/monitoring/`, `workers/tasks/monitoring.py`, `workers/celery_app.py`, `api/v1/routers/monitoring.py`.
- **Testing Requirements:** Integration tests for due-entry selection, lock contention skipping, partial source failures (`partial_failure` execution record), transient retry classification, duplicate release prevention on repeat runs, and static/behavioural verification that monitoring **never** triggers downloads.
- **Acceptance Criteria:** Scheduled and manual triggers query enabled sources, persist matched releases, update `next_monitor_at`, and record `monitoring_executions` without blocking API requests.
- **Definition of Done:** All worker and API tests pass; architectural zero-auto-download invariant explicitly tested.

---

## Phase 5 — Download Management

### Milestone M5.1 — Encrypted Provider Accounts & Download Provider Adapter Framework
- **Objective:** Enable users to securely connect, verify, manage, and rotate credentials for cloud download providers via replaceable adapters.
- **Scope:** Alembic migration for `download_provider_accounts`; `ProviderAccountRepository` (`user_id`-scoped); `ProviderAccountService`; `DownloadProviderAdapter` contract + registry + initial authorised provider adapter; `/api/v1/providers/*` endpoints.
- **Dependencies:** M2.3, M4.1 (hardened HTTP client).
- **Files / Modules Affected:** `migrations/versions/`, `domain/downloads/`, `application/providers/`, `infrastructure/persistence/providers*`, `integrations/download_providers/`, `api/v1/routers/providers.py`.
- **Testing Requirements:** Integration tests confirming credentials are stored encrypted in DB, plaintext never appears in responses or captured logs, single-default partial unique constraint works, credential verification updates `connection_status`, and cross-user IDOR fails closed.
- **Acceptance Criteria:** Users can connect, verify, set default, rotate credentials for, and delete provider accounts safely.
- **Definition of Done:** Adapter contract tests and security log/response leak checks pass.

### Milestone M5.2 — Manual Download Requests, Status Synchronisation & Cancellation
- **Objective:** Implement explicit user-initiated download submission, asynchronous status synchronisation, audit history, cancellation, and on-demand direct URL retrieval.
- **Scope:** Alembic migration for `download_requests` and `download_status_history`; domain download state machine; `DownloadService` and `DownloadSyncService`; Celery tasks (`downloads.submit_download`, `downloads.sync_active_downloads`, `downloads.sync_download`, `downloads.cancel_download`); `/api/v1/downloads/*` endpoints.
- **Dependencies:** M3.3, M5.1.
- **Files / Modules Affected:** `migrations/versions/`, `domain/downloads/`, `application/downloads/`, `infrastructure/persistence/downloads*`, `workers/tasks/downloads.py`, `api/v1/routers/downloads.py`.
- **Testing Requirements:** Unit tests for state machine transitions; integration tests for `Idempotency-Key` deduplication, `initiated_by_user_id` audit enforcement, async submission, periodic status polling, status history audit log, cancellation, provider error handling, and cross-user IDOR checks.
- **Acceptance Criteria:** Users can manually request a download for a discovered release, track progress through terminal completion/failure/cancellation, and retrieve permitted completed file links.
- **Definition of Done:** All tests pass; zero path exists from monitoring to download initiation.

---

## Phase 6 — Notifications

### Milestone M6.1 — In-App Notifications, Deduplication & User Preferences
- **Objective:** Deliver idempotent in-app notifications triggered by newly discovered releases (and terminal download events) with read/unread management and user preferences.
- **Scope:** Alembic migration for `notifications`; `NotificationRepository` (`user_id`-scoped + `UNIQUE (user_id, dedupe_key)`); `NotificationService` hooked cleanly into `MonitoringService` and `DownloadSyncService`; notification preference schemas in `SettingsService`; `/api/v1/notifications/*` endpoints.
- **Dependencies:** M4.2, M5.2.
- **Files / Modules Affected:** `migrations/versions/`, `domain/notifications/`, `application/notifications/`, `infrastructure/persistence/notifications*`, `api/v1/routers/notifications.py`.
- **Testing Requirements:** Integration tests for automatic notification creation on new release discovery, zero duplicate notifications on repeat monitoring runs, read/unread state transitions, unread counts, preference filtering, and IDOR isolation.
- **Acceptance Criteria:** Discovering a new matching release creates exactly one in-app notification per user/release; marking read/unread and mark-all-read behave accurately.
- **Definition of Done:** All notification unit and integration tests pass.

### Milestone M6.2 — Optional Email Notification Delivery & Retries
- **Objective:** Add asynchronous SMTP email delivery via the `notifications` Celery queue with delivery tracking and retry handling.
- **Scope:** `NotificationChannelAdapter` + async SMTP adapter (`integrations/notifications/email.py`); `NotificationDeliveryService`; Celery task `notifications.deliver_notification`; failure tracking and bounded retries.
- **Dependencies:** M6.1.
- **Files / Modules Affected:** `integrations/notifications/`, `application/notifications/`, `workers/tasks/notifications.py`.
- **Testing Requirements:** Contract/integration tests using a mocked SMTP transport verifying delivery success (`sent`), transient retry backoff, permanent failure recording (`failed`), and safe skipping when `EMAIL_NOTIFICATIONS_ENABLED=false`.
- **Acceptance Criteria:** Email delivery is non-blocking, respects user preferences and global toggle, records attempts/errors, and never leaks SMTP credentials.
- **Definition of Done:** All delivery and retry tests pass cleanly.

---

## Phase 7 — Backend Integration & Validation

### Milestone M7.1 — End-to-End Workflows, Performance & Security Validation
- **Objective:** Validate complete personal-use MVP workflows end-to-end, benchmark key queries, execute the full Security Verification Plan, and synchronise all documentation with implemented reality.
- **Scope:** Full E2E test suites (`tests/e2e/test_availability_workflow.py`, `tests/e2e/test_manual_download_workflow.py`), query/index verification (`EXPLAIN ANALYZE` on hot queries), full execution of the Security Verification Plan in `docs/architecture/security.md`, dependency audit (`pip-audit`), OpenAPI contract check, documentation & `CHANGELOG.md` update.
- **Dependencies:** M6.2.
- **Files / Modules Affected:** `backend/tests/e2e/`, `docs/`, `README.md`, `CHANGELOG.md`.
- **Testing Requirements:** Every checklist item in `docs/implementation/requirements.md` Section 4 and `docs/architecture/security.md` Section 7 verified automatically.
- **Acceptance Criteria:** All MVP acceptance criteria satisfied; zero high/critical dependency vulnerabilities; CI green across all suites.
- **Definition of Done:** Release PR merged from `develop` to `main` marking the stable Personal MVP (`v0.1.0`).

---

## Phase 8 — Future SaaS Preparation (Post-MVP, Deferred)

> Do **not** implement Phase 8 milestones during Phases 2–7.

Planned high-level milestones once Personal MVP is proven in daily use:
- **M8.1 — Multi-User Authentication & Sessions:** Local Argon2id passwords, OAuth 2.0/OIDC login, MFA, `__Host-` `HttpOnly`/`Secure` sessions + CSRF protection, session revocation.
- **M8.2 — Tenant Quotas, Fair Scheduling & Billing:** Per-plan watchlist/monitoring quotas, fair per-tenant Beat scheduling, Stripe/billing integration, commercial Terms/API license audit for every external integration.
- **M8.3 — SaaS Operations & Frontend BFF:** Admin audit endpoints, production PostgreSQL mTLS, dedicated queue autoscaling, centralized metrics/alerting, and web frontend (BFF pattern).
