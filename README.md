# Popcorn Dock

> **Current Project Status:** Phase 2 — Backend Foundation (M2.1 in progress).
> The Python package, quality tooling, local PostgreSQL/Redis services, backend image, and smoke test are in place. Application configuration, APIs, persistence, and workers will be implemented in later Phase 2 milestones.

**Popcorn Dock** is a backend-first **media availability monitoring and download management platform** for tracking movies and TV shows, monitoring availability across authorised sources, receiving release notifications, and explicitly managing downloads through integrated cloud download providers.

Popcorn Dock starts as a reliable, single-user personal application, while its modular architecture, relational data model, and security boundaries are intentionally designed to evolve cleanly into a multi-user SaaS platform without a rewrite.

---

## Core Design Guarantees

1. **Manual-Only Downloads:** Availability monitoring **never** triggers a download automatically. Every download requires an explicit user request and audit trail.
2. **Backend-First Engineering:** The initial MVP delivers a complete, versioned REST API (`/api/v1/`), OpenAPI documentation, background workers, and automated test coverage before any frontend is built.
3. **Modular Monolith:** Clean separation of concerns across domain, application, infrastructure, integration adapters, workers, and API layers—avoiding premature microservices.
4. **Authorised Integrations Only:** Only permitted APIs, sources, and cloud download providers are supported. Source and provider adapters are isolated, replaceable, and strictly respect rate limits, robots policies, and terms of service.
5. **Security by Design:** Secrets and provider credentials are encrypted at rest, never logged, never returned to clients, and isolated server-side.

---

## Planned Feature Scope (Personal MVP)

- **Media Management:** Track movies, TV shows, seasons, and episodes with pluggable external metadata providers and canonical external identifiers.
- **Watchlist Management:** Add, update, enable/disable monitoring, configure quality/format preferences, and remove items without duplicates.
- **Availability Monitoring:** Scheduled and on-demand background jobs querying independent source adapters, normalising release metadata, scoring matches, deduplicating releases, and tracking source health.
- **Notifications:** Idempotent in-app and optional email notifications when matching releases are discovered, with read/unread state and delivery tracking.
- **Cloud Download Management:** Adapter-based integration with cloud download providers for explicit user-requested download submission, asynchronous status synchronisation, history tracking, and cancellation.

---

## Evaluated Technology Stack

See [ADR-0002](docs/decisions/0002-technology-stack-and-background-workers.md) for the full trade-off evaluation.

| Layer | Selection | Purpose |
|---|---|---|
| **Language** | Python 3.12+ | Core backend runtime and strict static typing |
| **Web Framework** | FastAPI + Uvicorn | Versioned async REST API and OpenAPI generation |
| **Validation & Config** | Pydantic v2 + `pydantic-settings` | Strict schema validation and typed environment config |
| **Database** | PostgreSQL 16+ | Primary relational store with ACID guarantees and JSONB |
| **ORM & Driver** | SQLAlchemy 2.x + `psycopg` (v3) | Async ORM queries and unified sync/async Postgres driver |
| **Migrations** | Alembic | Versioned, reversible schema migrations |
| **HTTP Client** | HTTPX | Async external API calls with explicit timeouts and pooling |
| **Background Workers** | Celery + Redis + Celery Beat | Isolated monitoring, download-sync, and notification queues |
| **Encryption & Auth** | `cryptography` (Fernet/AES-GCM), `argon2-cffi` (Phase 8) | Encrypted provider credentials at rest; memory-hard password hashing for SaaS |
| **Logging** | `structlog` | Structured JSON logging with sensitive-field redaction |
| **Testing** | Pytest + `pytest-asyncio` + `respx` | Unit, integration, contract, and end-to-end backend tests |
| **Linting & Typing** | Ruff + Mypy (strict) | Automated formatting, linting, and static type checking |
| **Packaging** | `uv` | Fast, deterministic Python dependency management |
| **Containers** | Docker + Docker Compose | Reproducible local runtime for Postgres, Redis, API, and workers |

---

## Planned Repository Structure

See [ADR-0003](docs/decisions/0003-repository-layout-and-packaging.md) for the packaging and layout rationale. Directories marked *(planned)* will be created starting in Phase 2.

```text
popcorn-dock/
├── README.md                  # Project overview and documentation index
├── AGENTS.md                  # Persistent instructions for coding agents
├── CONTRIBUTING.md            # Contribution, branching, and review guidelines
├── CHANGELOG.md               # Notable project milestones and changes
├── .gitignore                 # Git exclusion rules
├── .env.example               # Documented environment variable template
├── Makefile                   # (planned, Phase 2) Common developer shortcuts
├── docker-compose.yml         # (planned, Phase 2) Local stack orchestration
├── backend/                   # (planned, Phase 2) Self-contained Python backend package
│   ├── pyproject.toml         # Dependencies, Ruff, Mypy, and Pytest config
│   ├── uv.lock                # Locked dependency graph
│   ├── alembic.ini            # Migration configuration
│   ├── migrations/            # Alembic migration scripts
│   ├── src/popcorn_dock/      # Modular monolith application package
│   └── tests/                 # Unit, integration, and E2E test suites
├── docs/                      # Architecture, API, development, roadmap & ADR docs
├── scripts/                   # (planned, Phase 2) Utility and maintenance scripts
└── .github/                   # (planned, Phase 2) CI workflows and PR/issue templates
```

---

## Documentation Index

### Architecture & Design
- [Architecture Overview](docs/architecture/overview.md) — Modular monolith boundaries, dependency direction, and SaaS evolution path
- [System Design](docs/architecture/system-design.md) — Domain entities, service boundaries, release matching engine, workflows, and error handling
- [Database Design](docs/architecture/database-design.md) — PostgreSQL schema, ER diagram, indexes, constraints, and migration strategy
- [Background Processing](docs/architecture/background-processing.md) — Celery queues, scheduling, async execution bridge, retries, and idempotency
- [Integration Design](docs/architecture/integration-design.md) — Metadata, source, download provider, and notification adapter contracts
- [Security Architecture](docs/architecture/security.md) — Threat model boundaries, authentication, credential encryption, SSRF protection, and verification checklist

### API Specification
- [REST API Design](docs/api/api-design.md) — `/api/v1/` endpoints, pagination, error contracts, authentication, and OpenAPI conventions

### Development & Engineering Standards
- [Development Setup](docs/development/setup.md) — Planned local environment setup and configuration guide
- [Testing Strategy](docs/development/testing.md) — Unit, integration, contract, and E2E backend testing rules
- [Code Quality Standards](docs/development/code-quality.md) — Style, typing, Ruff, Mypy, logging, and anti-patterns
- [Git Workflow](docs/development/git-workflow.md) — Branching model and Conventional Commits

### Implementation & Decisions
- [Requirements & MVP Acceptance Criteria](docs/implementation/requirements.md) — Functional, non-functional, compliance, and MVP acceptance criteria
- [Implementation Roadmap](docs/implementation/roadmap.md) — Phased milestones (Phases 1–8) with scope, dependencies, and Definition of Done
- [Architecture Decision Records (ADRs)](docs/decisions/README.md) — Index of significant architectural decisions

---

## Licence

A licence file (`LICENSE`) has not been added yet and will be selected once the project's distribution model (private personal tool vs. open-source vs. commercial SaaS) is finalised.
