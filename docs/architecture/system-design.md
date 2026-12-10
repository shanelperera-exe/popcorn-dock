# System Design

> **Status:** Planned specification (Phase 1). Implementation begins in Phase 2.

This document specifies the domain model, service boundaries, reusable release normalisation and matching engine, end-to-end data flows, error handling hierarchy, and observability design for **Popcorn Dock**.

---

## 1. Domain Modules & Service Boundaries

Each bounded domain module exposes focused application services with explicit responsibilities. Giant "god services" are strictly avoided.

| Module | Core Entities / Aggregates | Application Services | Primary Responsibilities |
|---|---|---|---|
| **Users** | `User`, `UserRole` | `UserService` | Default owner bootstrap (MVP), user lookup, future SaaS registration/auth. |
| **Media** | `MediaItem`, `MediaExternalId`, `MediaMetadataSnapshot`, `TvSeason`, `TvEpisode` | `MediaService` | Search external metadata providers, import/refresh canonical movies, shows, seasons, and episodes, deduplicate by external IDs. |
| **Watchlist** | `WatchlistEntry`, `QualityPreferences` | `WatchlistService` | CRUD watchlist entries per user, toggle monitoring, update quality/resolution filters, prevent active duplicates, calculate `next_monitor_at`. |
| **Releases** | `DiscoveredRelease`, `ReleaseIdentifier`, `NormalizedRelease`, `MatchResult` | `ReleaseService`, `ReleaseNormalizationEngine`, `ReleaseMatchingEngine` | Normalise raw release strings, compute deterministic fingerprints, score candidate matches against media, deduplicate, persist availability updates. |
| **Monitoring** | `Source`, `MonitoringJob`, `MonitoringExecution` | `MonitoringService`, `SourceHealthService` | Discover due watchlist entries, coordinate source adapter queries within rate limits, invoke release matching, trigger notification creation, record execution metrics and source health. |
| **Notifications** | `Notification`, `NotificationPreferences` | `NotificationService`, `NotificationDeliveryService` | Create idempotent in-app notifications on newly discovered releases, mark read/unread, deliver optional email notifications with retry tracking. |
| **Providers** | `DownloadProviderAccount` | `ProviderAccountService` | Store/rotate encrypted provider credentials, verify provider connectivity via adapters, manage default provider per user. |
| **Downloads** | `DownloadRequest`, `DownloadStatusHistory` | `DownloadService`, `DownloadSyncService` | Validate explicit user download requests, submit references to provider adapters, track provider IDs, synchronise active download statuses, cancel supported downloads. |
| **Settings** | `ApplicationSetting` | `SettingsService` | Read/write typed global and per-user preferences (intervals, quiet hours, notification channels). |

### Strict Service Isolation Rules
- `MonitoringService` **may** call `WatchlistService` (read), `SourceAdapter` (via registry), `ReleaseService` (match & persist), and `NotificationService` (create notification).
- `MonitoringService` **MUST NEVER** import or call `DownloadService`, `DownloadSyncService`, or `DownloadProviderAdapter`.
- `DownloadService` **MUST ONLY** be invoked from authenticated user-facing API actions (with `initiated_by_user_id` recorded) and **never** from monitoring tasks.

---

## 2. Reusable Release Normalisation & Matching Engine

Source adapters must only fetch raw candidate data (`RawReleaseCandidate`). Parsing, normalisation, matching, and deduplication live entirely in pure, unit-tested domain components inside `domain/releases/`.

### 2.1 Normalisation Pipeline (`ReleaseNormalizer`)
Transforms a `RawReleaseCandidate` (raw title, optional size, optional source metadata, download reference) into a structured `NormalizedRelease`:

1. **Title Cleaning:** Strips container extensions, release-group tags, bracketed noise, punctuation separators (`.`, `_`, `-`), and normalises Unicode/casing.
2. **Structured Extraction:**
   - **Year:** Extracts 4-digit release year when present (disambiguating title years like *2001: A Space Odyssey* vs release year).
   - **Season / Episode:** Detects standard patterns (`S01E05`, `1x05`, `Season 1`, `S01` season packs, multi-episode spans `S01E01-E02`).
   - **Resolution:** Normalises to canonical enum (`2160p`, `1080p`, `720p`, `480p`, `sd`, `unknown`).
   - **Video Codec:** Normalises (`x265`/`HEVC` → `h265`, `x264`/`AVC` → `h264`, `AV1` → `av1`, `VP9` → `vp9`).
   - **Audio Info:** Extracts normalised audio tokens (`Atmos`, `TrueHD`, `DTS-HD`, `DDP5.1`, `AAC`).
   - **File Format:** Normalises (`mkv`, `mp4`, `avi`, `unknown`).
   - **Category:** Classifies as `movie`, `tv_episode`, `tv_season_pack`, or `unknown`.
3. **Download Reference Validation & Identifier Extraction:**
   - Validates URI syntax against allowed schemes.
   - Extracts canonical identifiers (e.g., lowercase info-hash from authorised `magnet:` URI, source-scoped item ID, or GUID).
4. **Deterministic Fingerprint:** Computes `SHA-256` over `(canonical_title, release_year, category, season_number, episode_number, resolution, video_codec, file_size_bucket, primary_identifier_or_source_id)` as a fallback deduplication key.

### 2.2 Matching Engine (`ReleaseMatcher`)
Scores a `NormalizedRelease` against a target `MediaItem` (and its `WatchlistEntry` quality preferences), producing a `MatchResult(confidence: Decimal, matched_season_id, matched_episode_id, is_accepted: bool, breakdown: dict)`:

| Signal | Weight / Rule | Notes |
|---|---|---|
| **External ID Exact Match** | Direct high-confidence boost (`+0.50`) | If the authorised source provides a matching IMDB/TMDB/TVDB ID. |
| **Title Similarity** | Up to `0.45` | Exact canonical match (`1.0`), alias/original-title match (`0.95`), token-set similarity for minor punctuation differences. |
| **Media Type Consistency** | Hard gate | A `tv_episode` candidate cannot match a `movie` item, and vice versa. |
| **Release Year Match** | `+0.15` exact, `+0.05` (±1 yr tolerance), `-0.35` mismatch | Prevents remakes/same-title films from colliding. |
| **Season & Episode Alignment** | Hard gate for TV | Matches against known `tv_seasons` / `tv_episodes` and respects `monitor_scope` (e.g., `specific_seasons`, `future_episodes`). |
| **Preference Filtering** | Post-match filter | Evaluates `preferred_resolutions`, `preferred_codecs`, `preferred_formats`, `min_size_mb`, and `max_size_mb` for notification eligibility. |

Matches with `confidence >= entry.min_match_confidence` (default `0.750`) are accepted. Every stored `DiscoveredRelease` retains `match_confidence` and `match_details_json` so matching behaviour can be audited and tuned safely.

### 2.3 Multi-Layer Duplicate Prevention
Before inserting a `DiscoveredRelease`, `ReleaseService` checks in order:
1. **Global Identifier Match:** Existing `release_identifiers` entry for `(identifier_type='info_hash', identifier_value)` (if present).
2. **Source-Scoped Identifier Match:** Existing `release_identifiers` entry for `(source_id, identifier_type='source_item_id', identifier_value)`.
3. **Fingerprint Match:** Existing `discovered_releases` row matching `(source_id, release_fingerprint)`.

If a duplicate is found:
- No new row is created.
- `last_seen_at` and `availability_status` are updated on the existing record.
- No duplicate notification is generated.

---

## 3. Core End-to-End Workflows

### 3.1 Availability Monitoring Workflow (Zero Auto-Downloads)

```mermaid
sequenceDiagram
    autonumber
    participant Beat as Celery Beat
    participant MonTask as Monitoring Worker
    participant MonSvc as MonitoringService
    participant Src as SourceAdapter
    participant Match as Normalizer & Matcher
    participant DB as PostgreSQL
    participant NotifSvc as NotificationService
    participant NotifQ as Notifications Queue

    Beat->>MonTask: Dispatch periodic monitoring sweep
    MonTask->>MonSvc: run_scheduled_sweep()
    MonSvc->>DB: Query due active WatchlistEntries
    loop For each due WatchlistEntry & enabled Source
        MonSvc->>DB: Create MonitoringExecution (status=running)
        MonSvc->>Src: search_releases(query_context)
        Src-->>MonSvc: list[RawReleaseCandidate]
        MonSvc->>Match: normalise + match + deduplicate
        Match-->>MonSvc: list[NewMatchedRelease]
        MonSvc->>DB: Persist DiscoveredReleases + ReleaseIdentifiers (tx)
        loop For each newly discovered release matching user prefs
            MonSvc->>NotifSvc: create_release_notification(user_id, release)
            NotifSvc->>DB: Insert Notification (UNIQUE user_id + dedupe_key)
            NotifSvc->>NotifQ: Enqueue email delivery (if enabled)
        end
        MonSvc->>DB: Update MonitoringExecution (status=succeeded) & Source health
    end
```

### 3.2 Manual Download Workflow

```mermaid
sequenceDiagram
    autonumber
    participant User as Authenticated User
    participant API as FastAPI (/api/v1/downloads)
    participant DlSvc as DownloadService
    participant Crypto as CredentialEncryptor
    participant DB as PostgreSQL
    participant DlQ as Downloads Queue
    participant DlWorker as Download Worker
    participant Prov as DownloadProviderAdapter

    User->>API: POST /api/v1/downloads (release_id, provider_account_id, Idempotency-Key)
    API->>DlSvc: request_download(user_id, cmd)
    DlSvc->>DB: Verify release exists, provider belongs to user, check idempotency key
    DlSvc->>DB: Create DownloadRequest (status=pending_submission, initiated_by_user_id=user_id)
    DlSvc->>DB: Append DownloadStatusHistory (null -> pending_submission)
    DlSvc->>DlQ: Enqueue submit_download(download_request_id)
    DlSvc-->>API: Return DownloadRequest (202 Accepted)
    API-->>User: 202 Accepted + download_request_id

    DlWorker->>DlSvc: submit_to_provider(download_request_id)
    DlSvc->>DB: Load DownloadRequest + encrypted provider credentials
    DlSvc->>Crypto: decrypt(encrypted_credentials)
    DlSvc->>Prov: submit_download(creds, release.download_reference)
    Prov-->>DlSvc: ProviderSubmissionResult(provider_download_id, status)
    DlSvc->>DB: Update DownloadRequest (provider_download_id, status=submitted) + StatusHistory
    DlSvc->>DlQ: Schedule status sync polling

    loop Until terminal status (completed / failed / canceled)
        DlWorker->>Prov: get_download_status(creds, provider_download_id)
        Prov-->>DlWorker: ProviderDownloadStatus(status, progress, bytes)
        DlWorker->>DB: Update DownloadRequest + append DownloadStatusHistory on transition
    end
```

---

## 4. Download State Machine

`DownloadRequest.status` follows a strict, validated state transition model enforced inside the domain layer:

```mermaid
stateDiagram-v2
    [*] --> pending_submission
    pending_submission --> submitted
    pending_submission --> failed
    pending_submission --> canceled

    submitted --> queued
    submitted --> downloading
    submitted --> failed
    submitted --> canceling

    queued --> downloading
    queued --> processing
    queued --> completed
    queued --> failed
    queued --> canceling

    downloading --> processing
    downloading --> completed
    downloading --> failed
    downloading --> canceling

    processing --> completed
    processing --> failed
    processing --> canceling

    canceling --> canceled
    canceling --> failed
    canceling --> completed

    completed --> [*]
    failed --> [*]
    canceled --> [*]
```

Every transition appends an immutable row to `download_status_history`. Terminal states (`completed`, `failed`, `canceled`) cannot transition further; retrying a failed download creates a new explicit `DownloadRequest` or user-triggered retry action.

---

## 5. Error Handling Strategy

Popcorn Dock defines a centralised exception hierarchy in `core/exceptions.py` mapped deterministically to HTTP status codes in the API layer and retry policies in workers:

| Exception Class | Layer | HTTP Status | Worker Behaviour | Client Exposure |
|---|---|---|---|---|
| `ValidationError` | Domain / API | `422 Unprocessable Entity` | No retry (permanent) | Field-level validation messages |
| `AuthenticationError` | API / Security | `401 Unauthorized` | N/A | Generic auth failure message |
| `AuthorizationError` | Application | `403 Forbidden` | No retry | Generic permission denied |
| `NotFoundError` | Application | `404 Not Found` | No retry | Resource type + safe ID |
| `ConflictError` | Application | `409 Conflict` | No retry (idempotent skip) | Safe conflict reason (e.g., duplicate watchlist entry) |
| `RateLimitExceededError` | API / Integrations | `429 Too Many Requests` | Retry with backoff / `Retry-After` | Safe rate-limit message + retry header |
| `ExternalIntegrationError` | Integrations | `502 Bad Gateway` | Retry (if transient) | Generic upstream failure (no raw URLs/tokens) |
| `ExternalTimeoutError` | Integrations | `504 Gateway Timeout` | Retry with exponential backoff | Generic timeout message |
| `ProviderAuthError` | Integrations | `422` or `502` | No retry; marks provider `auth_failed` | Safe notice to reconnect provider |
| `DomainRuleViolationError` | Domain | `400 Bad Request` | No retry | Safe business-rule explanation |
| `InternalApplicationError` | Any unexpected | `500 Internal Server Error` | Log full trace; retry only if safe | Generic `"An unexpected error occurred"` + `request_id` |

**Rules:**
- Raw SQL exceptions, stack traces, internal URLs, and third-party response bodies are **never** returned to API clients.
- Every unexpected error is logged with its correlation `request_id` or `celery_task_id` for debugging.

---

## 6. Logging & Observability Strategy

- **Library:** `structlog` configured for JSON output in staging/production and human-readable console output in local development.
- **Correlation Context:**
  - Every HTTP request binds `request_id`, `method`, `path`, `user_id` (anonymized UUID), and `duration_ms`.
  - Every Celery task binds `celery_task_id`, `task_name`, `queue`, `execution_id`, and relevant entity IDs (`watchlist_entry_id`, `source_id`, `download_request_id`).
- **Sensitive Data Redaction:** A mandatory `structlog` processor recursively scrubs keys matching sensitive patterns (`password`, `token`, `secret`, `authorization`, `cookie`, `api_key`, `credential`, `encrypted_credentials`, `x-api-key`) and redacts sensitive URI query strings before any log event leaves the process.
- **Health Checks:**
  - `GET /api/v1/health/live` — Lightweight process liveness check (no external I/O, unauthenticated).
  - `GET /api/v1/health/ready` — Verifies PostgreSQL and Redis connectivity and reports component latency (authenticated or restricted to internal probes).
- **Operational Visibility:** Monitoring execution outcomes (`monitoring_executions`), source health counters (`sources.consecutive_failures`, `health_status`), and download state transitions (`download_status_history`) are persisted in PostgreSQL so operational health can be inspected directly via API without deploying heavy observability stacks prematurely.
