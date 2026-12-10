# Architecture Overview

> **Status:** Planned specification (Phase 1). Implementation begins in Phase 2.

This document defines the high-level software architecture, module boundaries, dependency direction, repository layout, and SaaS evolution strategy for **Popcorn Dock**.

---

## 1. Architectural Style: Modular Monolith

Popcorn Dock uses a **Modular Monolith Architecture** organized around Clean Architecture boundaries.

### Why a Modular Monolith?
- **Low Operational Overhead:** A single deployable Python codebase runs both the API service and background worker processes against one PostgreSQL database and one Redis instance—ideal for personal hosting and low-cost infrastructure.
- **Strong Transactional Integrity:** Relational invariants across watchlists, releases, notifications, and download requests remain atomic inside PostgreSQL transactions without distributed sagas or eventual consistency complexity.
- **Clear Internal Boundaries:** Domain modules (`media`, `watchlist`, `releases`, `monitoring`, `downloads`, `notifications`, `providers`, `users`, `settings`) interact via explicit services and interfaces, avoiding tight coupling while retaining simple refactoring and debugging.
- **Incremental Scaling Path:** Because background pipelines (`monitoring`, `downloads`, `notifications`) are decoupled through Redis/Celery queues and strict module boundaries, workers can scale independently or be extracted into separate services only if real SaaS load justifies it.

See [ADR-0001](../decisions/0001-modular-monolith-architecture.md) for the full architectural rationale.

---

## 2. High-Level System Topology

```mermaid
flowchart TB
    Client["API Clients / Swagger UI / Future Frontend"]

    subgraph App["Popcorn Dock Modular Monolith"]
        API["FastAPI REST API (/api/v1)"]
        Beat["Celery Beat Scheduler"]
        MonWorker["Celery Worker (monitoring queue)"]
        DlWorker["Celery Worker (downloads queue)"]
        NotifWorker["Celery Worker (notifications queue)"]
    end

    subgraph Data["Data & Broker Infrastructure"]
        PG["PostgreSQL 16 (Primary Relational Store)"]
        Redis["Redis (Broker, Locks, Rate Limits)"]
    end

    subgraph External["Authorised External Integrations"]
        MetaAPI["Metadata Providers (e.g. TMDB)"]
        SourceAPI["Authorised Availability Sources"]
        CloudDL["Cloud Download Providers"]
        SMTP["Email / SMTP Provider (Optional)"]
    end

    Client -->|HTTPS + Auth Header| API
    API --> PG
    API --> Redis
    API -.->|Enqueue Manual Download / Sync| DlWorker
    API -.->|Enqueue On-Demand Monitor| MonWorker

    Beat -->|Schedule Periodic Sweeps| Redis
    Redis --> MonWorker
    Redis --> DlWorker
    Redis --> NotifWorker

    MonWorker --> PG
    MonWorker --> SourceAPI
    MonWorker -.->|Enqueue Delivery| NotifWorker

    DlWorker --> PG
    DlWorker --> CloudDL

    NotifWorker --> PG
    NotifWorker --> SMTP

    API --> MetaAPI
```

> **Architectural Invariant:** Notice there is **no path** from `MonWorker` (Availability Monitoring) to `DlWorker` (Cloud Downloads) or `CloudDL`. Downloads can only enter `DlWorker` following an authenticated, explicit user request to the API.

---

## 3. Clean Layering & Dependency Direction

Dependencies point strictly **inward** toward the `domain/` layer. Outer layers adapt external protocols (HTTP, SQL, Redis, third-party APIs) to inner domain contracts.

```mermaid
flowchart LR
    API["api/ (FastAPI Routers & Schemas)"] --> App["application/ (Use Cases & Services)"]
    Workers["workers/ (Celery Task Entrypoints)"] --> App
    App --> Domain["domain/ (Entities, Value Objects, Pure Rules, Ports)"]
    Infra["infrastructure/ (SQLAlchemy Repos, Crypto, Redis, Logging)"] -.->|Implements Ports| Domain
    Integ["integrations/ (Source, Metadata, Provider, Email Adapters)"] -.->|Implements Ports| Domain
    API --> Core["core/ & config/ (Errors, Settings, DI Wiring)"]
    Workers --> Core
    Infra --> Core
    Integ --> Core
```

### Layer Responsibilities

| Layer | Package Path | Responsibilities | Forbidden Dependencies |
|---|---|---|---|
| **Core & Config** | `core/`, `config/` | Typed settings (`pydantic-settings`), domain/application exception hierarchy, structured logging setup, shared types/time helpers. | No business rules, no route handlers. |
| **Domain** | `domain/` | Pure entities, value objects, enums, release normalisation/matching logic, deduplication rules, repository & adapter `Protocol` interfaces (ports). | **Zero** imports from FastAPI, SQLAlchemy, Celery, Redis, or HTTPX. |
| **Application** | `application/` | Orchestrating use-case services (`MediaService`, `WatchlistService`, `MonitoringService`, `ReleaseService`, `DownloadService`, `NotificationService`, `ProviderAccountService`, `SettingsService`), transaction boundaries (Unit of Work), authorization checks. | No FastAPI request/response objects, no raw SQL, no vendor-specific API payloads. |
| **Infrastructure** | `infrastructure/` | SQLAlchemy 2.x ORM models, repository implementations, Alembic migration glue, Unit of Work implementation, Fernet/AES-GCM credential encryption, Redis locks & rate limiters. | No business policy decisions (e.g., matching scores or download approval logic). |
| **Integrations** | `integrations/` | Pluggable adapters for external metadata APIs, authorised availability sources, cloud download providers, and SMTP email delivery, plus adapter registries. | No direct DB access, no embedded release-matching logic inside source adapters. |
| **Workers** | `workers/` | Thin Celery app configuration, Beat schedules, task definitions, async execution bridge, retry configuration. Delegates all logic to `application/` services. | No embedded domain logic or direct SQL queries. |
| **API** | `api/` | FastAPI app factory, middleware (security headers, request ID, rate limiting, CORS), exception-to-HTTP mapping, authentication dependencies, versioned `/api/v1/` routers, Pydantic request/response schemas. | No business logic, no direct DB sessions in route handlers. |

---

## 4. Finalised Repository Layout

See [ADR-0003](../decisions/0003-repository-layout-and-packaging.md) for why Python packaging lives exclusively inside `backend/` rather than duplicating `pyproject.toml` at the repository root.

```text
popcorn-dock/
├── README.md
├── AGENTS.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── .gitignore
├── .env.example
├── Makefile                           # (Phase 2) Developer convenience targets
├── docker-compose.yml                 # (Phase 2) Postgres, Redis, API, Worker, Beat
│
├── backend/                           # (Phase 2+) Self-contained Python backend package
│   ├── Dockerfile
│   ├── pyproject.toml                 # Single source of truth for deps, Ruff, Mypy, Pytest
│   ├── uv.lock
│   ├── alembic.ini
│   ├── migrations/
│   │   ├── env.py
│   │   └── versions/
│   ├── src/
│   │   └── popcorn_dock/
│   │       ├── main.py                # FastAPI ASGI entrypoint
│   │       ├── config/                # Typed pydantic-settings configuration
│   │       ├── core/                  # Exceptions, logging, security/crypto, DI container
│   │       ├── domain/                # Pure domain layer organized by bounded context
│   │       │   ├── common/            # Pagination, IDs, timestamps, UnitOfWork port
│   │       │   ├── users/
│   │       │   ├── media/
│   │       │   ├── watchlist/
│   │       │   ├── releases/          # Normalizer, matcher, fingerprint/dedupe engine
│   │       │   ├── monitoring/
│   │       │   ├── downloads/
│   │       │   ├── notifications/
│   │       │   └── settings/
│   │       ├── application/           # Use-case services & DTOs per bounded context
│   │       │   ├── media/
│   │       │   ├── watchlist/
│   │       │   ├── releases/
│   │       │   ├── monitoring/
│   │       │   ├── downloads/
│   │       │   ├── notifications/
│   │       │   ├── providers/
│   │       │   └── settings/
│   │       ├── infrastructure/        # Persistence, Redis, crypto, health probes
│   │       │   ├── database/          # Engine, session factory, Base, UnitOfWork
│   │       │   ├── persistence/       # ORM models & repository implementations
│   │       │   ├── cache/             # Redis client, distributed locks, rate limiter
│   │       │   └── security/          # Encryption service, token verification
│   │       ├── integrations/          # Replaceable external adapters & registries
│   │       │   ├── http_client.py     # Shared hardened HTTPX factory & SSRF guard
│   │       │   ├── metadata/          # MetadataProviderAdapter implementations
│   │       │   ├── sources/           # SourceAdapter implementations
│   │       │   ├── download_providers/# DownloadProviderAdapter implementations
│   │       │   └── notifications/     # Email / SMTP channel adapters
│   │       ├── workers/               # Celery application, Beat schedules & thin tasks
│   │       │   ├── celery_app.py
│   │       │   ├── async_runner.py    # Clean async service execution bridge
│   │       │   └── tasks/
│   │       │       ├── monitoring.py
│   │       │       ├── downloads.py
│   │       │       └── notifications.py
│   │       └── api/
│   │           ├── app.py             # App factory, middleware, exception handlers
│   │           ├── dependencies.py    # AuthContext, service/UoW wiring
│   │           └── v1/
│   │               ├── router.py      # Aggregates all v1 sub-routers
│   │               ├── schemas/       # Request/response Pydantic models
│   │               └── routers/       # health, media, watchlist, releases, monitoring,
│   │                                  # notifications, downloads, providers, settings
│   └── tests/
│       ├── conftest.py
│       ├── factories/
│       ├── unit/
│       ├── integration/
│       └── e2e/
│
├── docs/
│   ├── architecture/
│   ├── api/
│   ├── development/
│   ├── implementation/
│   └── decisions/
│
├── scripts/                           # (Phase 2+) Bootstrap, seed, and ops helper scripts
└── .github/                           # (Phase 2+) CI workflows, PR & issue templates
```

---

## 5. Multi-User SaaS Evolution Path (Phase 8 Readiness)

During Phases 2–7, Popcorn Dock runs cleanly as a single-user personal application without premature SaaS complexity (no billing, no admin console, no tenant quotas). However, four foundational design choices prevent costly rewrites later:

1. **Ownership Column Everywhere It Belongs:** All user-scoped tables (`watchlist_entries`, `monitoring_jobs`, `notifications`, `download_provider_accounts`, `download_requests`, `application_settings`) include `user_id` FK from day one, and repository queries enforce `user_id` filtering on every read/write.
2. **Shared Canonical Media Catalog:** `media_items`, `tv_seasons`, `tv_episodes`, and `media_metadata_snapshots` are canonical and non-user-owned so multiple users tracking the same film or show do not duplicate metadata fetches or catalog rows.
3. **Pluggable `AuthContext` Boundary:** Route handlers never read raw API tokens directly; they depend on a typed `CurrentUser` context. Swapping MVP personal bearer-token authentication for OAuth 2.0/OIDC + Argon2id sessions in Phase 8 is isolated to the auth dependency and user module.
4. **Isolated Worker Queues:** Separating `monitoring`, `downloads`, and `notifications` queues allows per-tenant fair scheduling, priority tiers, and horizontal worker autoscaling when transitioning to SaaS.
