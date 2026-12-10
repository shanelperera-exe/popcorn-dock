# Background Processing Architecture

> **Status:** Planned specification (Phase 1). Worker infrastructure will be implemented in Phase 2 and populated across Phases 4–6.

Popcorn Dock separates long-running and scheduled operations from the HTTP request/response lifecycle using **Celery**, **Redis**, and **Celery Beat**. No API request ever blocks while querying external availability sources, submitting cloud downloads, or delivering emails.

---

## 1. Pipeline Separation & Queue Topology

Availability monitoring, manual download management, and notification delivery operate on **strictly separate queues** with independent concurrency, timeout, and retry profiles.

```mermaid
flowchart LR
    Beat["Celery Beat Scheduler"] --> MonQ["Queue: monitoring"]
    Beat --> DlSyncQ["Queue: downloads"]

    API["FastAPI API"] -->|Manual Trigger| MonQ
    API -->|Explicit User Download / Cancel| DlSyncQ

    MonQ --> MonW["Monitoring Workers"]
    MonW -->|New Matched Releases| NotifQ["Queue: notifications"]

    DlSyncQ --> DlW["Download Workers"]
    DlW -->|Terminal Download Event| NotifQ

    NotifQ --> NotifW["Notification Workers"]
```

### Queue Configuration

| Queue | Purpose | Concurrency Profile | Hard / Soft Time Limits | Retry Profile |
|---|---|---|---|---|
| `monitoring` | Scheduled sweeps & per-entry source checks | Moderate (bounded by per-source rate limits) | Soft `120s` / Hard `150s` | Max 3 retries, exponential backoff + jitter (`30s`, `120s`, `300s`) |
| `downloads` | Explicit download submission, status polling, cancellation | Low-to-moderate (fast external API calls) | Soft `45s` / Hard `60s` | Max 3 retries on transient errors (`10s`, `30s`, `90s`); **never** blindly retry ambiguous non-idempotent submits without checking provider state |
| `notifications` | Optional email delivery & delivery retries | Moderate | Soft `30s` / Hard `45s` | Max 5 retries, exponential backoff (`60s`..`1800s`) |

> **Personal MVP Deployment Efficiency:** While queues are logically separated in code from day one, a single Celery worker container in personal development may subscribe to all three queues (`-Q monitoring,downloads,notifications`) to conserve RAM, while production/SaaS deployments run dedicated worker pools per queue with zero code changes.

---

## 2. Async Application Layer & Celery Bridge

As documented in [ADR-0002](../decisions/0002-technology-stack-and-background-workers.md), Popcorn Dock maintains a **single async repository and service layer** (`SQLAlchemy AsyncSession` + `psycopg` v3 + `HTTPX AsyncClient`) shared by FastAPI and Celery workers to prevent DRY violations from duplicating sync/async repositories.

### Bridge Rules (`workers/async_runner.py`)
1. Celery tasks remain thin synchronous entrypoints (`@celery_app.task(bind=True, acks_late=True)`).
2. Each task invokes a shared helper (`run_async(coro_factory)`) that executes the async application service cleanly inside a dedicated event loop using an isolated worker-scoped async engine (`NullPool` or worker-process-lifecycle pool initialized on `worker_process_init` and disposed on `worker_process_shutdown`).
3. Every task binds `celery_task_id`, `task_name`, and `queue` into `structlog` contextvars before invoking the service.
4. Database transactions are opened **only** for short persistence steps—never held open across external HTTP calls.

---

## 3. Monitoring Pipeline Details

`Scheduler → Monitoring Jobs → Source Adapters → Release Normalisation → Matching Engine → Database → Notifications`

### 3.1 Periodic Scheduling & Due-Item Selection
1. **Dispatcher Task (`monitoring.dispatch_due_checks`):** Runs every 5 minutes via Celery Beat.
2. Queries `watchlist_entries` where `monitoring_enabled = true AND deleted_at IS NULL AND (next_monitor_at IS NULL OR next_monitor_at <= now())` in bounded batches.
3. For each due entry, acquires a **Redis distributed lock** (`lock:monitor:entry:{watchlist_entry_id}`, TTL = `MONITORING_LOCK_TTL_SECONDS`) before enqueueing `monitoring.check_watchlist_entry(watchlist_entry_id, trigger_type="scheduled")`.
4. Immediately advances `next_monitor_at` upon completion (or safely reschedules on failure) so a single slow entry never causes overlapping duplicate checks.

### 3.2 Per-Source Rate Limiting & Circuit Breaking
- Before querying a `SourceAdapter`, `MonitoringService` checks a Redis token-bucket / sliding-window rate limiter keyed by `ratelimit:source:{source_id}` using the source's configured `rate_limit_requests` and `rate_limit_window_seconds`.
- If a source's rate limit is exhausted, the task defers/requeues with jitter rather than hammering the upstream source.
- **Source Health Circuit Breaker:**
  - `0` consecutive failures → `healthy`
  - `1–2` consecutive failures → `degraded`
  - `>= 5` consecutive failures → `unhealthy` (temporarily skipped during scheduled sweeps for a cooldown period, and optionally generates a deduplicated `source_unhealthy` notification)
  - A successful probe resets `consecutive_failures = 0` and restores `healthy`.

### 3.3 Failure Visibility & Execution Audit
- Every monitoring run writes a `monitoring_executions` row (`queued` → `running` → `succeeded` | `partial_failure` | `failed` | `skipped`).
- Partial failures (e.g., Source A succeeds while Source B times out) persist Source A's discovered releases and mark the execution `partial_failure` with Source B's sanitized error summary so work is neither lost nor silently hidden.

---

## 4. Download Pipeline Details

`User Request → API Validation → Download Service → Provider Adapter → External Provider → Status Synchronisation`

1. **Manual Initiation Only:** `POST /api/v1/downloads` validates ownership, checks `Idempotency-Key`, creates `download_requests` (`status = pending_submission`, `initiated_by_user_id = current_user.id`), appends `download_status_history`, and enqueues `downloads.submit_download(download_request_id)`.
2. **Idempotent Submission Guard:** `downloads.submit_download` acquires a Redis lock (`lock:download:submit:{download_request_id}`) and verifies `status == pending_submission` and `provider_download_id IS NULL` before calling `DownloadProviderAdapter.submit_download(...)`.
3. **Asynchronous Status Synchronisation:**
   - A periodic Celery Beat task (`downloads.sync_active_downloads`, every `DOWNLOAD_SYNC_INTERVAL_SECONDS`, default `30s`) selects non-terminal `download_requests` (`submitted`, `queued`, `downloading`, `processing`, `canceling`) in bounded batches.
   - Dispatches per-request sync tasks (deduplicated via Redis lock) to query `DownloadProviderAdapter.get_download_status(...)`.
   - Updates `progress_percent`, `bytes_downloaded`, `provider_status_raw`, and `last_synced_at`, appending to `download_status_history` whenever `status` changes.
   - On reaching `completed` or `failed`, emits a deduplicated notification (`download_completed` / `download_failed`) if enabled in user preferences.
4. **Cancellation:** `POST /api/v1/downloads/{id}/cancel` transitions an active download to `canceling` and enqueues `downloads.cancel_download(download_request_id)` to invoke `DownloadProviderAdapter.cancel_download(...)` where supported.

---

## 5. Reliability, Retries & Dead-Letter Handling

| Mechanism | Design Choice |
|---|---|
| **Broker Acknowledgements** | `task_acks_late = True` + `worker_prefetch_multiplier = 1` so crashed workers do not silently drop in-flight jobs. |
| **Transient vs Permanent Errors** | Only `ExternalTimeoutError`, `RateLimitExceededError`, and transient 5xx/network `ExternalIntegrationError` trigger automatic retries. Validation, auth (`ProviderAuthError`), and domain rule errors fail fast without futile retries. |
| **Max Retries Exhausted** | `on_failure` task hook records final failure details into `monitoring_executions`, `download_requests` (+ `download_status_history`), or `notifications` (`delivery_status = failed`), logs a structured `ERROR` event, and ensures no failed job silently vanishes. |
| **Idempotency** | Redis locks prevent concurrent execution; PostgreSQL `UNIQUE` constraints (`release_identifiers`, `discovered_releases`, `notifications.dedupe_key`, `download_requests.idempotency_key`) guarantee safety under at-least-once delivery. |
| **Serializer Safety** | Celery strictly uses `task_serializer = "json"` and `accept_content = ["json"]`—never `pickle` (eliminating insecure deserialization risks). |
