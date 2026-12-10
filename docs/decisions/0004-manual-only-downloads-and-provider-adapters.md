# ADR-0004: Strict Separation of Availability Monitoring and Manual-Only Downloads

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

Popcorn Dock monitors configured authorised sources for media availability and integrates with cloud download providers. Two core product, legal, and safety requirements apply:
1. Detecting an available release must **never** automatically initiate a download; users must explicitly request every download.
2. Source integrations and cloud download provider integrations must be modular, replaceable, compliant with provider terms, and isolated from core business logic.

## Decision

Enforce hard architectural, data-model, queue, and testing boundaries between availability monitoring and download management:

1. **Zero Dependency Between Services:** `MonitoringService` has no dependency on `DownloadService`, `DownloadSyncService`, or `DownloadProviderAdapter`. Monitoring ends strictly at persisting `DiscoveredRelease` records and creating `Notification` records.
2. **Explicit Human Initiation Audit:** `download_requests` requires a non-null `initiated_by_user_id` foreign key populated exclusively from an authenticated user request (`POST /api/v1/downloads`), plus optional `Idempotency-Key` protection against duplicate submissions.
3. **Separate Celery Queues:** `monitoring` and `downloads` tasks run in isolated queues with independent retry and timeout rules.
4. **Adapter Isolation & Centralised Matching:** `SourceAdapter` implementations return only raw candidates (`RawReleaseCandidate`); all normalisation, matching, scoring, and deduplication happen centrally in `domain/releases/`. `DownloadProviderAdapter` implementations expose explicit capability flags and receive decrypted credentials strictly in memory for the duration of an API call.
5. **Authorised Use & Compliance Gate:** Only permitted APIs and sources are supported; CAPTCHA/anti-bot bypasses are prohibited; commercial redistribution rights must be verified before Phase 8 SaaS launch.

## Alternatives Considered

1. **Optional "Auto-Download" Toggle Controlled by a Boolean Flag:**
   - *Rejected:* Directly violates the core product invariant and increases both accidental-download risk and legal/provider-ToS exposure.
2. **Embedding Release Parsing Inside Each Source Adapter:**
   - *Rejected:* Duplicates fragile parsing logic across sources, yields inconsistent confidence scores, and couples core matching rules to external site layouts.

## Consequences

- **Positive:** Provable human-in-the-loop download control, simpler debugging, independent scaling of monitoring vs downloads, and clean swap-out of any source or cloud download provider without rewriting domain logic.
- **Negative:** Users must perform an explicit API/UI action to start a download after receiving a notification—which is an intentional, core design requirement.
