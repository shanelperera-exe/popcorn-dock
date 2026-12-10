# External Integration Design

> **Status:** Planned specification (Phase 1). Adapters and registries will be implemented in Phases 3–6.

Popcorn Dock isolates all external third-party communication behind explicit, adapter-based interfaces (`Protocol` contracts) inside `domain/` with concrete implementations inside `integrations/`. Core domain and application logic never depend on vendor-specific HTTP clients, payload shapes, or SDKs.

---

## 1. Compliance, Authorisation & Legal Boundaries

All external integrations MUST obey these strict rules:

1. **Authorised Sources & Permitted APIs Only:** Support only documented, permitted APIs, feeds, and integrations for content the user is authorised to access and download.
2. **Respect Rate Limits, Robots Policies & Terms of Service:** Every adapter enforces configured rate limits, honours `Retry-After` headers, respects `robots.txt` where applicable, and identifies itself cleanly with an explicit `User-Agent`.
3. **No Bypassing Controls:** Never implement CAPTCHA solvers, anti-bot evasion, authentication bypasses, or unauthorised scraping workflows.
4. **No Browser Automation by Default:** Playwright is **not** part of the core MVP dependencies. If a permitted integration genuinely requires browser rendering in the future, it must be isolated behind an optional dependency group and approved via a dedicated ADR.
5. **Commercial / SaaS Redistribution Guardrail:** Public API access for personal use does **not** imply commercial resale or multi-user intermediation rights. Before enabling any source, metadata provider, or cloud download provider in a paid SaaS (Phase 8), review and document its commercial licensing and attribution terms.
6. **Server-Side Isolation:** Source-specific URLs, internal endpoints, and provider credentials stay strictly server-side and are never leaked to clients, frontend bundles, or logs.

---

## 2. Shared Hardened HTTP Client (`integrations/http_client.py`)

All HTTP-based adapters share a centrally constructed `httpx.AsyncClient` factory enforcing:
- Explicit connect, read, write, and pool timeouts (`EXTERNAL_HTTP_TIMEOUT_SECONDS`, default `15s`).
- TLS 1.2+ certificate verification strictly enabled (`verify=True`, never disabled).
- Redirect limits (`max_redirects=5`) with **SSRF validation on every target and redirect hop** (rejecting non-HTTPS schemes in production and blocking loopback, link-local, RFC 1918 private, and cloud metadata IP ranges).
- Structured request/response logging that logs method, host, status code, and latency while **scrubbing headers, cookies, and sensitive query parameters**.
- Clean error translation into domain integration exceptions (`ExternalTimeoutError`, `RateLimitExceededError`, `ProviderAuthError`, `ExternalIntegrationError`).

---

## 3. Adapter Categories & Contracts

### 3.1 Metadata Provider Adapter (`MetadataProviderAdapter`)
Used by `MediaService` to search movies/TV shows and fetch canonical metadata, external IDs, seasons, and episodes (e.g., TMDB API).

**Planned Interface Contract:**
- `provider_key: str` — Stable identifier (e.g., `"tmdb"`).
- `search_media(query: str, media_type: MediaType | None, year: int | None, page: int) -> MetadataSearchPage`
- `get_movie_details(external_id: str) -> ExternalMovieDetails`
- `get_tv_show_details(external_id: str) -> ExternalTvShowDetails`
- `get_tv_season_details(external_id: str, season_number: int) -> ExternalSeasonDetails`
- `health_check() -> AdapterHealth`

**Design Rules:**
- Returns typed domain DTOs, never raw vendor JSON dicts to `MediaService`.
- Stores raw JSON payload only in `media_metadata_snapshots` for audit/re-parsing.

---

### 3.2 Availability Source Adapter (`SourceAdapter`)
Used by `MonitoringService` to retrieve raw candidate releases from an authorised source.

**Planned Interface Contract:**
- `adapter_key: str` — Maps to `sources.adapter_key`.
- `supported_media_types: frozenset[MediaType]`
- `search_releases(query: ReleaseSearchQuery, config: SourceRuntimeConfig) -> list[RawReleaseCandidate]`
- `check_health(config: SourceRuntimeConfig) -> AdapterHealth`

Where `ReleaseSearchQuery` provides:
- `media_type` (`movie` | `tv_show`)
- `title`, `original_title`, `release_year`
- `external_ids` (`dict[str, str]`, e.g. `imdb`, `tmdb`, `tvdb`)
- `season_number`, `episode_number` (optional for TV)

And `RawReleaseCandidate` provides:
- `raw_title: str`
- `download_reference_type: DownloadReferenceType`
- `download_reference: str`
- `source_item_id: str | None`
- `external_media_ids: dict[str, str]` (if provided by source)
- `file_size_bytes: int | None`
- `published_at: datetime | None`
- `extra_metadata: dict[str, Any]` (non-secret hints such as resolution/codec tags if the source exposes them natively)

**Critical Separation Rule:**
- Source adapters MUST **NOT** implement release matching, confidence scoring, duplicate detection, or watchlist preference filtering. Those live exclusively in `domain/releases/`.
- The system must never depend on any single source adapter; all adapters are registered dynamically via `SourceAdapterRegistry`.

---

### 3.3 Cloud Download Provider Adapter (`DownloadProviderAdapter`)
Used by `DownloadService`, `DownloadSyncService`, and `ProviderAccountService` to manage explicit user-requested downloads through cloud download providers.

**Planned Interface Contract:**
- `provider_key: str` — Maps to `download_provider_accounts.provider_key`.
- `capabilities: ProviderCapabilities` — Explicit feature flags (`supports_magnet`, `supports_https_url`, `supports_cancellation`, `supports_direct_download_url`).
- `validate_credentials(credentials: ProviderCredentials) -> ProviderConnectionStatus`
- `submit_download(credentials: ProviderCredentials, request: ProviderDownloadSubmission) -> ProviderSubmissionResult`
- `get_download_status(credentials: ProviderCredentials, provider_download_id: str) -> ProviderDownloadStatus`
- `cancel_download(credentials: ProviderCredentials, provider_download_id: str) -> ProviderCancellationResult`
- `get_completed_files(credentials: ProviderCredentials, provider_download_id: str) -> list[ProviderCompletedFile]`
- `get_direct_download_url(credentials: ProviderCredentials, provider_download_id: str, file_id: str) -> DirectDownloadLink | None` (only where permitted by provider terms; generated on demand with short expiry, never persisted permanently if tokenized).

**Credential Handling Rules:**
- Decrypted `ProviderCredentials` exist only in memory for the duration of a single adapter call and are never serialized to logs, error messages, task arguments, or Redis payloads.
- Celery task payloads pass only `download_request_id` or `provider_account_id` (UUIDs)—**never** credentials.

---

### 3.4 Notification Channel Adapter (`NotificationChannelAdapter`)
Used by `NotificationDeliveryService` to dispatch notifications to external channels (starting with optional SMTP email in Phase 6).

**Planned Interface Contract:**
- `channel_key: str` (e.g., `"email"`)
- `send(recipient: NotificationRecipient, message: RenderedNotification) -> DeliveryResult`
- `health_check() -> AdapterHealth`

---

## 4. Adapter Registries & Dependency Injection

Each integration category uses a simple, explicit registry (`SourceAdapterRegistry`, `DownloadProviderRegistry`, `MetadataProviderRegistry`) mapping string keys to adapter instances constructed at application startup via dependency wiring.

- Unknown adapter keys fail cleanly with a typed `DomainRuleViolationError` or `NotFoundError`.
- In automated tests, registries are populated with deterministic **fake / mock adapters** implementing the exact same `Protocol` contracts.

---

## 5. Adapter Contract Testing Strategy

Every real adapter implementation MUST pass a shared contract test suite (`tests/integration/adapters/`) using mocked HTTP responses (`respx` / `httpx.MockTransport`):
1. Valid happy-path payload parsing into domain DTOs.
2. Malformed / partial payload handling (graceful failure, no unhandled `KeyError`).
3. HTTP `401`/`403` mapped to `ProviderAuthError`.
4. HTTP `429` mapped to `RateLimitExceededError` with `Retry-After` preserved.
5. Timeouts and `5xx` errors mapped to transient `ExternalTimeoutError` / `ExternalIntegrationError`.
6. Verification that credentials and auth headers do **not** appear in captured logs or exception messages.
