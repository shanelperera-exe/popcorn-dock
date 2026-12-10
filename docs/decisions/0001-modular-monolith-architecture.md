# ADR-0001: Adopt a Clean Modular Monolith Architecture

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

Popcorn Dock starts as a personal, backend-first application for media availability monitoring and cloud download management, with an explicit long-term goal of evolving cleanly into a multi-user SaaS platform. The codebase must enforce strict boundaries (especially isolating availability monitoring from download execution and decoupling business logic from external APIs) without introducing premature operational overhead.

## Decision

Adopt a **Modular Monolith Architecture** organized with Clean Architecture layering (`domain/`, `application/`, `infrastructure/`, `integrations/`, `workers/`, `api/`) and feature-aligned submodules (`media`, `watchlist`, `releases`, `monitoring`, `downloads`, `notifications`, `providers`, `users`, `settings`) backed by a single PostgreSQL database.

Dependency direction flows strictly inward toward `domain/`, which contains zero framework, ORM, HTTP, or broker imports. Infrastructure and external adapters implement explicit Python `Protocol` interfaces defined in `domain/`.

## Alternatives Considered

1. **Microservices (separate services for Media, Monitoring, Downloads, Notifications):**
   - *Rejected:* Adds distributed deployment complexity, network latency, cross-service schema duplication, distributed transactions/sagas, and higher hosting costs with zero technical necessity at personal or early-SaaS scale.
2. **Flat Framework-Coupled CRUD App (Fat FastAPI routes + direct SQLAlchemy models everywhere):**
   - *Rejected:* Makes release matching, download state rules, and adapter replacement hard to test in isolation, invites circular dependencies, and risks accidental coupling between monitoring and download execution.
3. **Strict Vertical-Slice Monolith with Separate Schemas per Module:**
   - *Rejected:* Core relational integrity (`watchlist_entries → media_items`, `discovered_releases → media_items`, `download_requests → discovered_releases`) benefits directly from PostgreSQL foreign keys and atomic transactions. Feature sub-packages inside clean architectural layers provide strong modularity without fighting relational integrity.

## Consequences

- **Positive:** Simple deployment, atomic PostgreSQL transactions, fast pure-Python unit tests for domain rules, clear onboarding, and easy future extraction of worker pools or services if SaaS load ever demands it.
- **Negative:** Requires discipline (enforced via code review, `AGENTS.md`, and tests) to keep `domain/` free of infrastructure imports and avoid cross-module shortcuts.
