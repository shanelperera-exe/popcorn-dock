# REST API Design Specification

> **Status:** Planned specification (Phase 1). Endpoints will be implemented incrementally across Phases 2–6.

Popcorn Dock exposes a clean, versioned, JSON-only REST API prefixed with **`/api/v1/`**. The backend is designed to be fully usable and testable via OpenAPI / Swagger UI, Postman, or HTTP clients independently of any frontend.

---

## 1. API Conventions

### 1.1 Versioning & Base URL
- Base prefix: `/api/v1`
- Breaking changes require a new major version prefix (`/api/v2`). Non-breaking additions (optional response fields, new optional query filters, new endpoints) remain in `/api/v1`.
- OpenAPI schema: `/api/v1/openapi.json` and Swagger UI at `/docs` (enabled in `development`, disabled by default in `production`).

### 1.2 Authentication
- **Required on all endpoints** except `GET /api/v1/health/live`.
- Header: `Authorization: Bearer <token>`
- Tokens are **never** accepted via query string parameters.
- Phase 2–7 authenticates against the configured personal `API_AUTH_TOKEN` mapped to the seeded default owner; Phase 8 extends this seamlessly to multi-user session/token auth without changing endpoint shapes.

### 1.3 Response Envelopes & Pagination
All responses use a clean, uniform JSON envelope:
- **Single resource:** `{ "data": { ... }, "meta": { "request_id": "req_01J..." } }`
- **Paginated collection:**
  ```json
  {
    "data": [ { ... } ],
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 84,
      "total_pages": 5,
      "has_next": true
    },
    "meta": {
      "request_id": "req_01J..."
    }
  }
  ```
- `page` defaults to `1` (`>= 1`); `page_size` defaults to `20` (`1..100` hard cap to prevent unbounded memory/DB queries).
- Filtering uses explicit query parameters (`media_type=movie`, `is_read=false`, `status=downloading`); sorting uses explicit allow-listed fields (`sort_by=discovered_at&sort_order=desc`).

### 1.4 Consistent Error Response Contract
All `4xx` and `5xx` errors return a consistent structured payload (aligned with RFC 7807 principles):

```json
{
  "error": {
    "code": "CONFLICT_DUPLICATE_WATCHLIST_ENTRY",
    "message": "This media item is already on your watchlist.",
    "details": {},
    "request_id": "req_01J..."
  }
}
```

### 1.5 Standard HTTP Status Codes
- `200 OK` — Successful read, update, or synchronous action.
- `201 Created` — Resource created synchronously (includes `Location` header where appropriate).
- `202 Accepted` — Asynchronous background job accepted (manual monitoring trigger, manual download request, download cancellation).
- `204 No Content` — Successful deletion or empty acknowledgement.
- `400 Bad Request` — Domain rule violation (e.g., invalid state transition, unsupported provider capability).
- `401 Unauthorized` — Missing or invalid authentication credentials.
- `403 Forbidden` — Authenticated user lacks ownership or role permission.
- `404 Not Found` — Resource does not exist (or is not owned by the caller, preventing existence leaks).
- `409 Conflict` — Duplicate entry or conflicting idempotency key.
- `422 Unprocessable Entity` — Schema / input validation error.
- `429 Too Many Requests` — Rate limit exceeded (includes `Retry-After` header).
- `502 Bad Gateway` / `504 Gateway Timeout` — External integration error or timeout.
- `500 Internal Server Error` — Unexpected server error (generic message + `request_id`).

### 1.6 Idempotency Keys & Rate-Limit Headers
- State-changing endpoints with external side effects (`POST /api/v1/downloads`) accept an optional `Idempotency-Key` header (recommended UUID v4) to safely prevent accidental duplicate submissions on retries.
- Rate-limited endpoints return standard headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

---

## 2. Endpoint Catalog (`/api/v1/`)

### 2.1 Health Checks (Phase 2)

| Method | Path | Auth | Purpose | Success |
|---|---|---|---|---|
| `GET` | `/api/v1/health/live` | None | Liveness probe (process alive) | `200` |
| `GET` | `/api/v1/health/ready` | Required | Readiness probe (PostgreSQL & Redis connectivity) | `200` / `503` |

---

### 2.2 Media Search & Management (Phase 3)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/media/search` | Search external metadata provider (`q`, `media_type`, `year`, `page`) | `200` |
| `POST` | `/api/v1/media/import` | Import or refresh a movie/TV show by `provider` + `external_id` | `201` / `200` |
| `GET` | `/api/v1/media` | List locally stored media items (filter by `media_type`, `status`, `q`) | `200` |
| `GET` | `/api/v1/media/{media_id}` | Get media details, external IDs, and status | `200` |
| `POST` | `/api/v1/media/{media_id}/refresh` | Refresh metadata, seasons, and episodes from metadata provider | `200` |
| `GET` | `/api/v1/media/{media_id}/seasons` | List seasons for a TV show | `200` |
| `GET` | `/api/v1/media/{media_id}/seasons/{season_number}/episodes` | List episodes in a season | `200` |

---

### 2.3 Watchlist Management (Phase 3)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/watchlist` | List caller's active watchlist entries (`monitoring_enabled`, `media_type`, pagination) | `200` |
| `POST` | `/api/v1/watchlist` | Add media item to watchlist with quality & monitoring preferences | `201` |
| `GET` | `/api/v1/watchlist/{entry_id}` | Get a single watchlist entry with preferences and last check status | `200` |
| `PATCH` | `/api/v1/watchlist/{entry_id}` | Update monitoring toggle, scope, resolutions, codecs, size limits, interval, or notes | `200` |
| `DELETE` | `/api/v1/watchlist/{entry_id}` | Soft-delete watchlist entry (stops monitoring while preserving history) | `204` |

---

### 2.4 Discovered Releases (Phase 3 & 4)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/releases` | List discovered releases (filter by `media_item_id`, `season_number`, `episode_number`, `resolution`, `availability_status`, `min_confidence`) | `200` |
| `GET` | `/api/v1/releases/{release_id}` | Get full release metadata, match confidence breakdown, and availability status (raw source internals, tokenized references, and credentials remain server-side) | `200` |
| `GET` | `/api/v1/watchlist/{entry_id}/releases` | List discovered releases matching a specific watchlist entry | `200` |

---

### 2.5 Sources & Availability Monitoring (Phase 4)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/sources` | List configured authorised sources and live health status (no credentials returned) | `200` |
| `POST` | `/api/v1/sources` | Register a configured authorised source adapter (owner/admin only) | `201` |
| `PATCH` | `/api/v1/sources/{source_id}` | Enable/disable source or update rate-limit/timeout configuration | `200` |
| `POST` | `/api/v1/sources/{source_id}/health-check` | Trigger a connectivity health check on a source | `200` |
| `GET` | `/api/v1/monitoring/jobs` | List configured monitoring schedules/jobs | `200` |
| `POST` | `/api/v1/monitoring/jobs` | Create a monitoring schedule/job | `201` |
| `PATCH` | `/api/v1/monitoring/jobs/{job_id}` | Enable/disable or modify schedule interval | `200` |
| `POST` | `/api/v1/monitoring/trigger` | Enqueue an on-demand monitoring check (entire watchlist or specific `watchlist_entry_id`) | `202` |
| `GET` | `/api/v1/monitoring/executions` | List monitoring execution history (filter by `status`, `watchlist_entry_id`, `source_id`) | `200` |
| `GET` | `/api/v1/monitoring/executions/{execution_id}` | Inspect a single monitoring run's metrics and sanitized error details | `200` |

---

### 2.6 Cloud Download Provider Connections (Phase 5)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/providers` | List caller's connected download provider accounts (credentials never returned) | `200` |
| `GET` | `/api/v1/providers/supported` | List registered provider adapters and their declared capability flags | `200` |
| `POST` | `/api/v1/providers` | Create provider account connection (encrypts credentials at rest) | `201` |
| `PATCH` | `/api/v1/providers/{account_id}` | Update display name, default flag, enabled flag, or rotate credentials | `200` |
| `POST` | `/api/v1/providers/{account_id}/verify` | Validate provider credentials against the external provider | `200` |
| `DELETE` | `/api/v1/providers/{account_id}` | Delete a provider connection (rejected if active downloads are in flight unless canceled) | `204` |

---

### 2.7 Manual Download Management (Phase 5)

> **Invariant:** Downloads can **only** be created via `POST /api/v1/downloads` by an authenticated user.

| Method | Path | Purpose | Success |
|---|---|---|---|
| `POST` | `/api/v1/downloads` | Explicitly request a download for `release_id` via `provider_account_id` (supports `Idempotency-Key`) | `202` |
| `GET` | `/api/v1/downloads` | List caller's download requests & history (filter by `status`, `release_id`, `provider_account_id`) | `200` |
| `GET` | `/api/v1/downloads/{download_id}` | Get download request details, progress, and completed file metadata | `200` |
| `GET` | `/api/v1/downloads/{download_id}/history` | Get append-only status transition audit log | `200` |
| `POST` | `/api/v1/downloads/{download_id}/sync` | Enqueue immediate status synchronisation with provider | `202` |
| `POST` | `/api/v1/downloads/{download_id}/cancel` | Request cancellation of an active download where provider supports it | `202` |
| `POST` | `/api/v1/downloads/{download_id}/files/{file_id}/link` | Request a short-lived direct download URL from provider where permitted | `200` |

---

### 2.8 Notifications (Phase 6)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/notifications` | List caller's notifications (filter by `is_read`, `notification_type`, `channel`) | `200` |
| `GET` | `/api/v1/notifications/unread-count` | Get count of unread in-app notifications | `200` |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Mark a single notification as read (or unread via payload) | `200` |
| `POST` | `/api/v1/notifications/mark-all-read` | Mark all unread notifications for the caller as read | `200` |

---

### 2.9 Application Settings (Phase 2 & 6)

| Method | Path | Purpose | Success |
|---|---|---|---|
| `GET` | `/api/v1/settings` | Retrieve effective settings (global defaults merged with caller's overrides) | `200` |
| `PATCH` | `/api/v1/settings/{namespace}` | Update validated settings for a namespace (`monitoring`, `notifications`, `downloads`) | `200` |
