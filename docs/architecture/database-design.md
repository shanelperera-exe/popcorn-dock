# Database Design

> **Status:** Planned specification (Phase 1). Migrations and ORM models will be implemented starting in Phase 2 and Phase 3.

Popcorn Dock uses **PostgreSQL 16+** as its single primary relational database, accessed via **SQLAlchemy 2.x** (`psycopg` v3 driver) and evolved strictly through versioned **Alembic** migrations.

---

## 1. Schema Design Principles

1. **Normalised Core Entities:** Avoid redundant mutable copies of media, release, or provider data. Use `JSONB` deliberately only for variable metadata snapshots, structured match breakdowns, and flexible preference arrays—never as a substitute for foreign keys or core query columns.
2. **UUID Primary Keys:** Use `UUID` (`uuid4` or time-ordered `uuid7` generated in application/DB) for all primary keys to prevent sequential ID enumeration (IDOR hardening) and simplify future SaaS partitioning or imports.
3. **UTC Timestamps Everywhere:** All timestamp columns use `TIMESTAMPTZ` (timezone-aware UTC).
4. **Multi-User Ready Ownership:** All user-scoped tables include a `user_id` foreign key from day one, while canonical media metadata tables (`media_items`, `tv_seasons`, `tv_episodes`, `media_metadata_snapshots`) remain shared across users.
5. **Selective Soft Deletion Only Where Justified:** Only `watchlist_entries` uses soft deletion (`deleted_at`), allowing users to remove tracked items without breaking historical foreign keys in `notifications` or `monitoring_executions`. All other tables use hard deletes with explicit `ON DELETE` rules or immutable audit rows.
6. **Database-Enforced Integrity:** Uniqueness, referential integrity, and non-negative/range checks are enforced at the PostgreSQL constraint layer, not only in Python code.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ watchlist_entries : owns
    users ||--o{ monitoring_jobs : configures
    users ||--o{ notifications : receives
    users ||--o{ download_provider_accounts : connects
    users ||--o{ download_requests : initiates
    users ||--o{ application_settings : customizes

    media_items ||--o{ media_external_ids : has
    media_items ||--o{ media_metadata_snapshots : caches
    media_items ||--o{ tv_seasons : contains
    media_items ||--o{ tv_episodes : contains
    media_items ||--o{ watchlist_entries : tracked_by
    media_items ||--o{ discovered_releases : matched_to

    tv_seasons ||--o{ tv_episodes : contains
    tv_seasons ||--o{ discovered_releases : matched_to
    tv_episodes ||--o{ discovered_releases : matched_to

    sources ||--o{ discovered_releases : provides
    sources ||--o{ release_identifiers : scopes
    sources ||--o{ monitoring_jobs : targeted_by
    sources ||--o{ monitoring_executions : queried_in

    discovered_releases ||--o{ release_identifiers : identified_by
    discovered_releases ||--o{ notifications : triggers
    discovered_releases ||--o{ download_requests : downloaded_via

    watchlist_entries ||--o{ monitoring_jobs : targeted_by
    watchlist_entries ||--o{ monitoring_executions : checked_in
    watchlist_entries ||--o{ notifications : relates_to

    monitoring_jobs ||--o{ monitoring_executions : runs

    download_provider_accounts ||--o{ download_requests : fulfills
    download_requests ||--o{ download_status_history : records
```

---

## 3. Table Specifications

### 3.1 `users`
Stores user accounts. In personal MVP mode, a single default `owner` record is seeded via bootstrap configuration.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `email` | `VARCHAR(320)` | `NOT NULL`, `UNIQUE` | Stored lowercased |
| `display_name` | `VARCHAR(120)` | `NOT NULL` | |
| `password_hash` | `TEXT` | `NULL` | Argon2id hash; unused until Phase 8 local auth |
| `role` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT 'user'` | `owner` \| `admin` \| `user` |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT true` | Deactivation revokes access/sessions |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

---

### 3.2 `media_items`
Canonical catalog of tracked movies and TV shows (shared across users in SaaS).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `media_type` | `VARCHAR(16)` | `NOT NULL`, CHECK (`movie`, `tv_show`) | |
| `title` | `VARCHAR(500)` | `NOT NULL` | Canonical display title |
| `original_title` | `VARCHAR(500)` | `NULL` | Original-language title for matching |
| `release_year` | `SMALLINT` | `NULL`, CHECK (`1880..2200`) | First air year for TV shows |
| `overview` | `TEXT` | `NULL` | Synopsis |
| `status` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT 'unknown'` | `planned`, `in_production`, `released`, `returning`, `ended`, `canceled`, `unknown` |
| `runtime_minutes` | `INTEGER` | `NULL`, CHECK (`> 0`) | Typical episode runtime for TV |
| `genres` | `JSONB` | `NOT NULL`, `DEFAULT '[]'` | Array of genre strings |
| `original_language` | `VARCHAR(16)` | `NULL` | ISO 639-1 code |
| `poster_url` | `TEXT` | `NULL` | Validated HTTPS metadata image URL |
| `backdrop_url` | `TEXT` | `NULL` | Validated HTTPS metadata image URL |
| `last_synced_at` | `TIMESTAMPTZ` | `NULL` | Last external metadata refresh |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

---

### 3.3 `media_external_ids`
Normalized mapping between canonical `media_items` and external metadata provider identifiers (`tmdb`, `imdb`, `tvdb`, etc.).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE CASCADE`) | |
| `provider` | `VARCHAR(32)` | `NOT NULL` | e.g. `tmdb`, `imdb`, `tvdb` |
| `external_id` | `VARCHAR(128)` | `NOT NULL` | Provider-scoped identifier |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Unique Constraints:**
- `UNIQUE (provider, external_id)` — Guarantees one canonical `media_item` per external ID.
- `UNIQUE (media_item_id, provider)` — One ID per provider per media item.

---

### 3.4 `media_metadata_snapshots`
Stores raw provider-specific metadata payloads independently of canonical `media_items` columns so metadata providers can be swapped or refreshed cleanly.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE CASCADE`) | |
| `provider` | `VARCHAR(32)` | `NOT NULL` | e.g. `tmdb` |
| `external_id` | `VARCHAR(128)` | `NOT NULL` | |
| `payload_json` | `JSONB` | `NOT NULL` | Raw structured metadata response |
| `etag` | `VARCHAR(255)` | `NULL` | Conditional refresh support |
| `fetched_at` | `TIMESTAMPTZ` | `NOT NULL` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Unique Constraints:** `UNIQUE (media_item_id, provider)`.

---

### 3.5 `tv_seasons`
Seasons belonging to `media_items` where `media_type = 'tv_show'`.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE CASCADE`) | |
| `season_number` | `INTEGER` | `NOT NULL`, CHECK (`>= 0`) | `0` supports specials |
| `title` | `VARCHAR(300)` | `NULL` | |
| `overview` | `TEXT` | `NULL` | |
| `air_date` | `DATE` | `NULL` | |
| `episode_count` | `INTEGER` | `NULL`, CHECK (`>= 0`) | |
| `poster_url` | `TEXT` | `NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Unique Constraints:** `UNIQUE (media_item_id, season_number)`.

---

### 3.6 `tv_episodes`
Individual episodes belonging to a TV season.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `season_id` | `UUID` | `NOT NULL`, FK → `tv_seasons.id` (`ON DELETE CASCADE`) | |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE CASCADE`) | Enables show-level indexing |
| `episode_number` | `INTEGER` | `NOT NULL`, CHECK (`>= 0`) | |
| `title` | `VARCHAR(500)` | `NULL` | |
| `overview` | `TEXT` | `NULL` | |
| `air_date` | `DATE` | `NULL` | |
| `runtime_minutes` | `INTEGER` | `NULL`, CHECK (`> 0`) | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Unique Constraints:** `UNIQUE (season_id, episode_number)`.

---

### 3.7 `watchlist_entries`
User-owned tracking configuration for movies and TV shows.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`) | Multi-user ownership |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE RESTRICT`) | |
| `monitoring_enabled` | `BOOLEAN` | `NOT NULL`, `DEFAULT true` | Toggle monitoring per item |
| `monitor_scope` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT 'all'` | `all`, `movie`, `future_episodes`, `specific_seasons` |
| `monitored_seasons` | `JSONB` | `NULL` | Optional list of season numbers when `specific_seasons` |
| `preferred_resolutions` | `JSONB` | `NOT NULL`, `DEFAULT '[]'` | Ordered list, e.g. `["2160p", "1080p"]` |
| `preferred_codecs` | `JSONB` | `NOT NULL`, `DEFAULT '[]'` | e.g. `["h265", "h264"]` |
| `preferred_formats` | `JSONB` | `NOT NULL`, `DEFAULT '[]'` | e.g. `["mkv", "mp4"]` |
| `min_size_mb` | `INTEGER` | `NULL`, CHECK (`>= 0`) | |
| `max_size_mb` | `INTEGER` | `NULL`, CHECK (`max_size_mb >= min_size_mb`) | |
| `min_match_confidence` | `NUMERIC(4,3)` | `NOT NULL`, `DEFAULT 0.750`, CHECK (`0..1`) | |
| `monitoring_interval_minutes` | `INTEGER` | `NULL`, CHECK (`>= 5`) | Overrides global default |
| `last_monitored_at` | `TIMESTAMPTZ` | `NULL` | |
| `next_monitor_at` | `TIMESTAMPTZ` | `NULL` | Indexed for due-entry selection |
| `notes` | `TEXT` | `NULL` | Optional personal notes |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft delete preserving notification history |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Constraints & Partial Indexes:**
- `UNIQUE (user_id, media_item_id) WHERE deleted_at IS NULL` — Prevents duplicate active watchlist items while allowing re-adding a previously removed item.
- `INDEX idx_watchlist_due ON watchlist_entries (next_monitor_at) WHERE monitoring_enabled = true AND deleted_at IS NULL`.

---

### 3.8 `sources`
Configured authorised availability source integrations and their live health state.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `slug` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` | Human-readable stable identifier |
| `name` | `VARCHAR(120)` | `NOT NULL` | |
| `adapter_key` | `VARCHAR(64)` | `NOT NULL` | Maps to registered `SourceAdapter` class |
| `base_url` | `TEXT` | `NULL` | Validated HTTPS endpoint |
| `is_enabled` | `BOOLEAN` | `NOT NULL`, `DEFAULT true` | |
| `supported_media_types` | `JSONB` | `NOT NULL`, `DEFAULT '["movie","tv_show"]'` | |
| `rate_limit_requests` | `INTEGER` | `NOT NULL`, `DEFAULT 30`, CHECK (`> 0`) | |
| `rate_limit_window_seconds` | `INTEGER` | `NOT NULL`, `DEFAULT 60`, CHECK (`> 0`) | |
| `timeout_seconds` | `INTEGER` | `NOT NULL`, `DEFAULT 15`, CHECK (`1..120`) | |
| `config_json` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Non-secret adapter configuration |
| `encrypted_credentials` | `TEXT` | `NULL` | Encrypted API key/token if source requires auth |
| `health_status` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT 'healthy'` | `healthy`, `degraded`, `unhealthy`, `disabled` |
| `consecutive_failures` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | Circuit-breaker counter |
| `last_checked_at` | `TIMESTAMPTZ` | `NULL` | |
| `last_success_at` | `TIMESTAMPTZ` | `NULL` | |
| `last_error` | `TEXT` | `NULL` | Sanitized error summary (never credentials) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

---

### 3.9 `discovered_releases`
Normalised releases discovered across configured sources and matched against canonical media.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `source_id` | `UUID` | `NOT NULL`, FK → `sources.id` (`ON DELETE RESTRICT`) | |
| `media_item_id` | `UUID` | `NOT NULL`, FK → `media_items.id` (`ON DELETE RESTRICT`) | |
| `season_id` | `UUID` | `NULL`, FK → `tv_seasons.id` (`ON DELETE SET NULL`) | |
| `episode_id` | `UUID` | `NULL`, FK → `tv_episodes.id` (`ON DELETE SET NULL`) | |
| `raw_title` | `TEXT` | `NOT NULL` | Original title from source |
| `normalized_title` | `VARCHAR(500)` | `NOT NULL` | Cleaned title |
| `release_fingerprint` | `VARCHAR(64)` | `NOT NULL` | SHA-256 deterministic dedupe key |
| `resolution` | `VARCHAR(16)` | `NOT NULL`, `DEFAULT 'unknown'` | `2160p`, `1080p`, `720p`, `480p`, `sd`, `unknown` |
| `video_codec` | `VARCHAR(16)` | `NOT NULL`, `DEFAULT 'unknown'` | `h265`, `h264`, `av1`, `vp9`, `unknown` |
| `audio_info` | `VARCHAR(128)` | `NULL` | |
| `file_format` | `VARCHAR(16)` | `NOT NULL`, `DEFAULT 'unknown'` | `mkv`, `mp4`, `avi`, `unknown` |
| `file_size_bytes` | `BIGINT` | `NULL`, CHECK (`>= 0`) | |
| `release_category` | `VARCHAR(24)` | `NOT NULL`, `DEFAULT 'unknown'` | `movie`, `tv_episode`, `tv_season_pack`, `unknown` |
| `season_number` | `INTEGER` | `NULL` | |
| `episode_number` | `INTEGER` | `NULL` | |
| `download_reference_type` | `VARCHAR(24)` | `NOT NULL` | `magnet`, `https_url`, `provider_ref` |
| `download_reference` | `TEXT` | `NOT NULL` | Validated reference; server-side only where sensitive |
| `match_confidence` | `NUMERIC(4,3)` | `NOT NULL`, CHECK (`0..1`) | |
| `match_details_json` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Score breakdown for transparency |
| `availability_status` | `VARCHAR(24)` | `NOT NULL`, `DEFAULT 'available'` | `available`, `unavailable`, `expired`, `unverified` |
| `published_at` | `TIMESTAMPTZ` | `NULL` | Source-reported publish time |
| `discovered_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | First discovery timestamp |
| `last_seen_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Updated on repeat sightings |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Constraints & Indexes:**
- `UNIQUE (source_id, release_fingerprint)` — Fallback deduplication guard per source.
- `INDEX idx_releases_media_discovered ON discovered_releases (media_item_id, discovered_at DESC)`.
- `INDEX idx_releases_media_season_ep ON discovered_releases (media_item_id, season_number, episode_number)`.

---

### 3.10 `release_identifiers`
Canonical deduplication keys attached to `discovered_releases` (supporting multiple identifiers per release).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `release_id` | `UUID` | `NOT NULL`, FK → `discovered_releases.id` (`ON DELETE CASCADE`) | |
| `identifier_type` | `VARCHAR(32)` | `NOT NULL` | `info_hash`, `source_item_id`, `guid`, `checksum` |
| `identifier_value` | `VARCHAR(255)` | `NOT NULL` | Normalized lowercase value |
| `source_id` | `UUID` | `NULL`, FK → `sources.id` (`ON DELETE CASCADE`) | `NULL` for globally unique IDs (`info_hash`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Partial Unique Indexes:**
- `UNIQUE (identifier_type, identifier_value) WHERE source_id IS NULL`
- `UNIQUE (source_id, identifier_type, identifier_value) WHERE source_id IS NOT NULL`

---

### 3.11 `monitoring_jobs`
Configurable monitoring schedules and targeted job definitions.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NULL`, FK → `users.id` (`ON DELETE CASCADE`) | `NULL` for system-wide sweep |
| `name` | `VARCHAR(120)` | `NOT NULL` | |
| `job_type` | `VARCHAR(32)` | `NOT NULL` | `scheduled_sweep`, `watchlist_item`, `manual_trigger` |
| `schedule_cron` | `VARCHAR(64)` | `NULL` | Optional cron expression |
| `interval_minutes` | `INTEGER` | `NULL`, CHECK (`>= 5`) | |
| `is_enabled` | `BOOLEAN` | `NOT NULL`, `DEFAULT true` | |
| `target_watchlist_entry_id` | `UUID` | `NULL`, FK → `watchlist_entries.id` (`ON DELETE SET NULL`) | |
| `target_source_id` | `UUID` | `NULL`, FK → `sources.id` (`ON DELETE SET NULL`) | |
| `last_run_at` | `TIMESTAMPTZ` | `NULL` | |
| `next_run_at` | `TIMESTAMPTZ` | `NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

---

### 3.12 `monitoring_executions`
Immutable execution log for monitoring runs, providing observability and debugging context.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `monitoring_job_id` | `UUID` | `NULL`, FK → `monitoring_jobs.id` (`ON DELETE SET NULL`) | |
| `watchlist_entry_id` | `UUID` | `NULL`, FK → `watchlist_entries.id` (`ON DELETE SET NULL`) | |
| `source_id` | `UUID` | `NULL`, FK → `sources.id` (`ON DELETE SET NULL`) | |
| `celery_task_id` | `VARCHAR(255)` | `NULL` | Correlates with worker logs |
| `trigger_type` | `VARCHAR(24)` | `NOT NULL` | `scheduled`, `manual`, `retry` |
| `status` | `VARCHAR(24)` | `NOT NULL` | `queued`, `running`, `succeeded`, `partial_failure`, `failed`, `skipped` |
| `candidates_found` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | |
| `releases_matched` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | |
| `releases_created` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | |
| `notifications_created` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | |
| `error_code` | `VARCHAR(64)` | `NULL` | |
| `error_message` | `TEXT` | `NULL` | Sanitized error summary |
| `started_at` | `TIMESTAMPTZ` | `NULL` | |
| `completed_at` | `TIMESTAMPTZ` | `NULL` | |
| `duration_ms` | `INTEGER` | `NULL`, CHECK (`>= 0`) | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Indexes:**
- `INDEX idx_mon_exec_created ON monitoring_executions (created_at DESC)`
- `INDEX idx_mon_exec_entry_created ON monitoring_executions (watchlist_entry_id, created_at DESC)`
- `INDEX idx_mon_exec_celery_task ON monitoring_executions (celery_task_id)`

---

### 3.13 `notifications`
User-owned release and operational notifications with built-in idempotency and delivery status tracking.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`) | |
| `watchlist_entry_id` | `UUID` | `NULL`, FK → `watchlist_entries.id` (`ON DELETE SET NULL`) | |
| `release_id` | `UUID` | `NULL`, FK → `discovered_releases.id` (`ON DELETE SET NULL`) | |
| `notification_type` | `VARCHAR(32)` | `NOT NULL` | `release_discovered`, `download_completed`, `download_failed`, `source_unhealthy` |
| `channel` | `VARCHAR(24)` | `NOT NULL` | `in_app`, `email` |
| `dedupe_key` | `VARCHAR(128)` | `NOT NULL` | Deterministic hash preventing duplicates |
| `title` | `VARCHAR(255)` | `NOT NULL` | |
| `message` | `TEXT` | `NOT NULL` | |
| `payload_json` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Structured metadata (resolution, media title, etc.) |
| `is_read` | `BOOLEAN` | `NOT NULL`, `DEFAULT false` | |
| `read_at` | `TIMESTAMPTZ` | `NULL` | |
| `delivery_status` | `VARCHAR(24)` | `NOT NULL`, `DEFAULT 'pending'` | `pending`, `sent`, `failed`, `skipped` |
| `delivery_attempts` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | |
| `last_error` | `TEXT` | `NULL` | |
| `delivered_at` | `TIMESTAMPTZ` | `NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Constraints & Indexes:**
- `UNIQUE (user_id, dedupe_key)` — Database-guaranteed duplicate notification prevention.
- `INDEX idx_notifications_user_unread ON notifications (user_id, created_at DESC) WHERE is_read = false`.
- `INDEX idx_notifications_pending_delivery ON notifications (delivery_status, created_at) WHERE delivery_status = 'pending'`.

---

### 3.14 `download_provider_accounts`
User-owned connections to cloud download providers with encrypted credentials.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`) | Per-user credentials for SaaS readiness |
| `provider_key` | `VARCHAR(64)` | `NOT NULL` | Maps to registered `DownloadProviderAdapter` |
| `display_name` | `VARCHAR(120)` | `NOT NULL` | User-chosen label |
| `encrypted_credentials` | `TEXT` | `NOT NULL` | Authenticated encryption ciphertext (Fernet/AES-GCM) |
| `key_version` | `SMALLINT` | `NOT NULL`, `DEFAULT 1` | Enables zero-downtime key rotation |
| `is_default` | `BOOLEAN` | `NOT NULL`, `DEFAULT false` | |
| `is_enabled` | `BOOLEAN` | `NOT NULL`, `DEFAULT true` | |
| `connection_status` | `VARCHAR(24)` | `NOT NULL`, `DEFAULT 'unverified'` | `unverified`, `connected`, `auth_failed`, `rate_limited`, `error` |
| `last_verified_at` | `TIMESTAMPTZ` | `NULL` | |
| `last_error` | `TEXT` | `NULL` | Sanitized error only |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Constraints:**
- `UNIQUE (user_id) WHERE is_default = true` — At most one default provider per user.

---

### 3.15 `download_requests`
Tracks explicit, user-initiated download requests submitted to cloud download providers.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`) | Owner |
| `release_id` | `UUID` | `NOT NULL`, FK → `discovered_releases.id` (`ON DELETE RESTRICT`) | |
| `provider_account_id` | `UUID` | `NOT NULL`, FK → `download_provider_accounts.id` (`ON DELETE RESTRICT`) | |
| `initiated_by_user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE RESTRICT`) | Explicit human initiation audit proof |
| `idempotency_key` | `VARCHAR(128)` | `NULL` | Client-supplied key preventing accidental double submits |
| `provider_download_id` | `VARCHAR(255)` | `NULL` | External provider's download identifier |
| `status` | `VARCHAR(24)` | `NOT NULL`, `DEFAULT 'pending_submission'` | See state machine in `system-design.md` |
| `progress_percent` | `NUMERIC(5,2)` | `NOT NULL`, `DEFAULT 0.00`, CHECK (`0..100`) | |
| `bytes_downloaded` | `BIGINT` | `NULL`, CHECK (`>= 0`) | |
| `total_bytes` | `BIGINT` | `NULL`, CHECK (`>= 0`) | |
| `provider_status_raw` | `VARCHAR(100)` | `NULL` | Unmodified provider status label |
| `result_metadata_json` | `JSONB` | `NULL` | Completed file names/sizes (no permanent signed tokens) |
| `error_code` | `VARCHAR(64)` | `NULL` | |
| `error_message` | `TEXT` | `NULL` | |
| `requested_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `submitted_at` | `TIMESTAMPTZ` | `NULL` | |
| `completed_at` | `TIMESTAMPTZ` | `NULL` | |
| `last_synced_at` | `TIMESTAMPTZ` | `NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Constraints & Indexes:**
- `UNIQUE (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL`.
- `INDEX idx_downloads_user_created ON download_requests (user_id, requested_at DESC)`.
- `INDEX idx_downloads_active_sync ON download_requests (status, last_synced_at) WHERE status IN ('submitted', 'queued', 'downloading', 'processing', 'canceling')`.

---

### 3.16 `download_status_history`
Append-only audit log of every state or progress transition on a `download_request`.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `download_request_id` | `UUID` | `NOT NULL`, FK → `download_requests.id` (`ON DELETE CASCADE`) | |
| `from_status` | `VARCHAR(24)` | `NULL` | `NULL` on initial creation |
| `to_status` | `VARCHAR(24)` | `NOT NULL` | |
| `progress_percent` | `NUMERIC(5,2)` | `NULL` | |
| `provider_status_raw` | `VARCHAR(100)` | `NULL` | |
| `message` | `TEXT` | `NULL` | |
| `recorded_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Indexes:** `INDEX idx_download_history_req_time ON download_status_history (download_request_id, recorded_at ASC)`.

---

### 3.17 `application_settings`
Typed global and per-user runtime configuration overrides (e.g., default monitoring interval, notification channel preferences).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | `NULL`, FK → `users.id` (`ON DELETE CASCADE`) | `NULL` = global setting; non-null = user override |
| `namespace` | `VARCHAR(64)` | `NOT NULL` | `monitoring`, `notifications`, `downloads` |
| `key` | `VARCHAR(128)` | `NOT NULL` | |
| `value_json` | `JSONB` | `NOT NULL` | Validated by Pydantic schema in `SettingsService` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | |

**Partial Unique Indexes:**
- `UNIQUE (namespace, key) WHERE user_id IS NULL`
- `UNIQUE (user_id, namespace, key) WHERE user_id IS NOT NULL`

---

## 4. Transaction & Query Management Strategy

- **Unit of Work Pattern:** Every application use case operates inside an explicit `AsyncUnitOfWork` context manager that manages a single `AsyncSession`, commits atomically on success, and rolls back on exception.
- **No External I/O Inside Open DB Transactions:** External HTTP calls (metadata providers, availability sources, cloud download providers, SMTP) MUST execute **outside** long-lived database transactions to prevent connection pool starvation and lock contention.
- **Preventing N+1 Queries:** Repositories use explicit SQLAlchemy `selectinload` / `joinedload` strategies for parent-child graphs (`media_items` + `media_external_ids`, `tv_seasons` + `tv_episodes`) and disable implicit lazy loading in async sessions (`lazy="raise"`).
- **Concurrency Safety:** Idempotent inserts use PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` (or `DO UPDATE`) for `release_identifiers`, `discovered_releases`, and `notifications` so concurrent worker retries never raise unhandled duplicate-key crashes.

---

## 5. Migration Strategy (Alembic)

1. Every schema change—including indexes, constraints, and enum updates—MUST be delivered as a versioned Alembic migration in `backend/migrations/versions/`.
2. Never edit an already-merged migration; always create a forward migration.
3. Autogenerated migrations MUST be manually reviewed for naming conventions (explicit constraint/index names via SQLAlchemy `MetaData(naming_convention=...)`), partial indexes, and data backfills.
4. Migrations MUST implement both `upgrade()` and `downgrade()` where safe and be verified from a clean database (`alembic upgrade head`) as part of CI integration tests.
5. In production, migrations run via a dedicated `DATABASE_MIGRATION_URL` role with DDL privileges, while runtime API and worker processes use a least-privilege role (`SELECT`, `INSERT`, `UPDATE`, `DELETE` only).
