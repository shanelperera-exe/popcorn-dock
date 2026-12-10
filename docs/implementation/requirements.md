# Requirements & MVP Acceptance Criteria

> **Status:** Approved baseline specification (Phase 1).

This document formalises the functional, non-functional, compliance, and MVP acceptance requirements for **Popcorn Dock**, mapped to their target delivery phases.

---

## 1. Functional Requirements

### 1.1 Media Management (Phase 3)
- **FR-MEDIA-01:** Support canonical management of movies, TV shows, TV seasons, and individual TV episodes.
- **FR-MEDIA-02:** Persist canonical metadata (title, original title, year, overview, status, runtime, genres, language, poster/backdrop URLs) and external metadata identifiers (`tmdb`, `imdb`, `tvdb`, etc.).
- **FR-MEDIA-03:** Support searching external metadata providers and importing/refreshing media metadata without duplicating existing canonical media records.
- **FR-MEDIA-04:** Integrate metadata providers via replaceable `MetadataProviderAdapter` contracts independent of domain logic.

### 1.2 Watchlist Management (Phase 3)
- **FR-WATCH-01:** Users can add movies and TV shows to their personal watchlist, update tracking preferences, toggle monitoring on/off per entry, and remove entries.
- **FR-WATCH-02:** Support configurable tracking preferences: monitoring scope (`all`, `movie`, `future_episodes`, `specific_seasons`), preferred resolutions, codecs, file formats, min/max file size, minimum match confidence, and per-item check interval.
- **FR-WATCH-03:** Prevent duplicate active watchlist entries per `(user_id, media_item_id)` via database partial unique constraints while preserving historical records on removal (soft delete).
- **FR-WATCH-04:** Enforce `user_id` ownership on all watchlist operations for future multi-user SaaS isolation.

### 1.3 Release Management & Matching (Phase 3 & 4)
- **FR-REL-01:** Store normalised discovered release attributes: raw and normalised title, associated movie/show/season/episode, resolution, video codec, audio info, file format, file size, release category, source identifier, discovery timestamp, download reference, matching confidence, match details, and availability status.
- **FR-REL-02:** Provide a single, reusable `ReleaseNormalizer` and `ReleaseMatchingEngine` inside `domain/releases/` rather than duplicating parsing/matching logic in source adapters.
- **FR-REL-03:** Deduplicate releases deterministically using canonical identifiers (`release_identifiers`) and deterministic fingerprints (`release_fingerprint`), updating `last_seen_at` on repeat sightings instead of creating duplicate rows.

### 1.4 Availability Monitoring (Phase 4)
- **FR-MON-01:** Periodically identify due active watchlist entries and query enabled, healthy source adapters via background jobs without blocking API requests.
- **FR-MON-02:** Support both scheduled monitoring sweeps and explicit on-demand manual monitoring triggers.
- **FR-MON-03:** Track per-source health (`healthy`, `degraded`, `unhealthy`, `disabled`), consecutive failures, and rate limits.
- **FR-MON-04:** Record every monitoring run in `monitoring_executions` with counts (candidates found, matched, created, notifications created), duration, status, and sanitized errors.
- **FR-MON-05:** Availability monitoring MUST remain strictly independent of download processing and MUST NEVER initiate a download automatically.

### 1.5 Notification Management (Phase 6)
- **FR-NOTIF-01:** Generate an in-app notification when a newly discovered release matches an active watchlist entry and its preferences.
- **FR-NOTIF-02:** Store notification timestamp, release metadata summary, read/unread state, and delivery status.
- **FR-NOTIF-03:** Guarantee duplicate notification prevention via a database-enforced `(user_id, dedupe_key)` unique constraint.
- **FR-NOTIF-04:** Support optional email notification delivery where SMTP is configured, with delivery attempt tracking and retry handling.
- **FR-NOTIF-05:** Support configurable user notification preferences (channels, event types, quiet hours).

### 1.6 Cloud Download & Provider Management (Phase 5)
- **FR-DL-01:** Downloads MUST ONLY be initiated by an explicit authenticated user request (`POST /api/v1/downloads`), recording `initiated_by_user_id`.
- **FR-DL-02:** Integrate cloud download providers through replaceable `DownloadProviderAdapter` contracts supporting credential validation, download submission, status retrieval, cancellation (where supported), completed file listing, and on-demand direct download URL retrieval (where permitted).
- **FR-DL-03:** Store provider credentials encrypted at rest (`download_provider_accounts`) and never expose them in API responses, logs, or task payloads.
- **FR-DL-04:** Submit download requests asynchronously, store external `provider_download_id`, periodically synchronise progress and status, and record every state transition in `download_status_history`.
- **FR-DL-05:** Support idempotency keys (`Idempotency-Key`) on download submission to prevent accidental duplicate provider submissions.

---

## 2. Non-Functional Requirements

- **NFR-ARCH-01 (Modularity):** Modular Monolith with strict inward dependency direction and zero circular dependencies.
- **NFR-REL-01 (Reliability & Idempotency):** Background jobs use `acks_late`, Redis locks, DB unique constraints, explicit timeouts, and bounded retries; failed jobs are always persisted and logged.
- **NFR-SEC-01 (Security):** Authenticated APIs, server-side `user_id` ownership enforcement, encrypted credentials at rest, strict SSRF/URL validation, parameterized ORM queries, security headers, rate limiting, and sensitive-field log redaction.
- **NFR-PERF-01 (Non-Blocking I/O):** All external network I/O runs asynchronously or in background workers; API endpoints paginate bounded pages (`max 100`) and prevent N+1 queries.
- **NFR-QUAL-01 (Code Quality):** 100% Ruff format/lint compliance, strict Mypy type checking, and >= 85% automated test coverage (>= 95% on core domain rules).
- **NFR-OPS-01 (Maintainability):** Reproducible local setup via `uv` and Docker Compose; Alembic migrations cleanly build schema from an empty PostgreSQL database.
- **NFR-SAAS-01 (SaaS Evolution):** Multi-user ownership and shared canonical media catalog ready for Phase 8 without implementing premature billing, quotas, or admin UIs in Phases 2–7.

---

## 3. Compliance & Content Restrictions

- **COMP-01:** Support only authorised APIs, feeds, and permitted integrations for content users are authorised to access.
- **COMP-02:** Strictly respect rate limits, robots policies, access controls, and provider terms of service.
- **COMP-03:** Never bypass CAPTCHAs, anti-bot protections, or authentication controls.
- **COMP-04:** Never build workflows intended to discover or distribute unauthorised copyrighted material.
- **COMP-05:** Verify commercial/reseller permissions before exposing any third-party metadata, source, or download provider in a paid multi-user SaaS.

---

## 4. Initial Personal-Use MVP Acceptance Criteria (End of Phase 7)

The initial backend MVP is complete when **all** of the following criteria are demonstrably verified:

- [ ] Application configures cleanly from `.env` and fails fast when required secrets are absent.
- [ ] Clean PostgreSQL database migrates cleanly via `alembic upgrade head` (and passes downgrade smoke checks).
- [ ] Movies and TV shows (with seasons and episodes) can be searched, imported, and refreshed via a pluggable metadata adapter.
- [ ] Media can be added to, updated on, toggled, and removed from a user watchlist without active duplicates.
- [ ] Background monitoring runs on schedule and on demand through Celery workers without blocking the API.
- [ ] Supported authorised sources are queried independently via `SourceAdapter` implementations respecting rate limits and health tracking.
- [ ] Discovered releases are normalised, matched, scored, and persisted via the central `domain/releases/` engine.
- [ ] Repeat monitoring runs do not create duplicate `discovered_releases` or duplicate `notifications`.
- [ ] Newly matched releases generate in-app notifications (and optional email notifications when enabled) with read/unread and delivery tracking.
- [ ] **Zero downloads are ever initiated automatically** following availability discovery (verified by automated tests).
- [ ] An authenticated user can connect a cloud download provider, validate credentials, and explicitly initiate a download for a discovered release.
- [ ] The configured provider adapter receives the download reference, stores `provider_download_id`, synchronises status asynchronously, records `download_status_history`, and supports cancellation where permitted.
- [ ] Provider credentials are encrypted at rest and never appear in API responses or logs.
- [ ] Errors are mapped cleanly to consistent JSON responses and structured logs with correlation IDs.
- [ ] Automated unit, integration, contract, and end-to-end tests pass without contacting live external services, meeting coverage and security verification gates.
- [ ] OpenAPI documentation (`/api/v1/openapi.json` / Swagger UI) and all project setup/architecture documentation accurately reflect the implemented system.
