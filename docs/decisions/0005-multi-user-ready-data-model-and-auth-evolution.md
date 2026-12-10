# ADR-0005: Multi-User Ready Data Model and Phased Authentication Evolution

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

Popcorn Dock will initially operate as a single-user personal backend (Phases 2–7) before potentially evolving into a public multi-user SaaS platform (Phase 8). Building full SaaS auth, billing, and quota infrastructure upfront would delay the personal MVP with unnecessary complexity, yet ignoring multi-tenancy in the schema and repository layer would force an invasive rewrite later.

## Decision

Implement **multi-user readiness at the data and repository boundaries from day one**, while keeping personal-use authentication lightweight and secure:

1. **User Ownership Columns Everywhere Applicable:** `watchlist_entries`, `monitoring_jobs`, `notifications`, `download_provider_accounts`, `download_requests`, and `application_settings` include `user_id` foreign keys from their initial migrations. Every repository method for user-owned data requires and filters by `user_id`.
2. **Shared Canonical Media Catalog:** `media_items`, `media_external_ids`, `media_metadata_snapshots`, `tv_seasons`, and `tv_episodes` are non-user-owned canonical tables shared across users.
3. **Seeded Default Owner in Personal Mode:** A single `owner` record in `users` is bootstrapped from environment config during personal MVP operation.
4. **Phased `AuthContext` Dependency:**
   - **Phases 2–7 (Personal MVP):** Every `/api/v1/*` endpoint (except `/health/live`) authenticates a required server-configured `Authorization: Bearer <API_AUTH_TOKEN>` using constant-time verification (`hmac.compare_digest`), resolving to the seeded owner `CurrentUser`. No hardcoded token fallbacks exist.
   - **Phase 8 (SaaS):** Extend `AuthContext` to support OAuth 2.0/OIDC + Argon2id local credentials + hardened `__Host-` `HttpOnly`/`Secure`/`SameSite` session cookies with CSRF protection and full session revocation—without changing downstream service or repository interfaces.

## Alternatives Considered

1. **No `users` Table / No `user_id` Columns in Personal MVP:**
   - *Rejected:* Retrofitting `user_id` foreign keys, composite unique constraints, and repository filters across 10+ tables later is high-risk and error-prone.
2. **Unauthenticated Local API in Personal MVP:**
   - *Rejected:* Violates secure-by-default engineering principles; even personal self-hosted APIs can be accidentally exposed on a LAN or reverse proxy.
3. **Full OAuth + Registration + Billing in Phase 2:**
   - *Rejected:* Violates KISS/YAGNI and directly contradicts the phased strategy to deliver personal utility first.

## Consequences

- **Positive:** Zero schema migration pain when transitioning to SaaS, strong IDOR prevention tested from Phase 3 onward, secure personal deployment out of the box, and minimal Phase 2 auth code.
- **Negative:** Slight extra boilerplate passing `user_id` through services and repositories even while running with one user—a small, high-leverage investment for future SaaS evolution.
