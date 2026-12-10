# ADR-0002: Technology Stack Evaluation and Async Celery Worker Strategy

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

The project specification proposes a Python backend stack centered on FastAPI, Pydantic, SQLAlchemy 2.x, PostgreSQL, Alembic, HTTPX, Celery, Redis, Pytest, Ruff, Mypy/Pyright, `uv`, and Docker Compose. We must critically evaluate each component for necessity, operational complexity, resource consumption, developer experience, free-tier suitability, and SaaS scaling—specifically resolving the well-known sync/async impedance mismatch between async FastAPI/SQLAlchemy and synchronous Celery workers.

## Decision

Confirm the core proposed stack with targeted refinements that eliminate duplication and unnecessary complexity:

1. **Python 3.12+ with `uv`:** Fast deterministic lockfiles (`uv.lock`), modern type syntax, low setup friction.
2. **FastAPI + Pydantic v2 + `pydantic-settings`:** Strong async API ergonomics, automatic OpenAPI docs, strict runtime input validation.
3. **PostgreSQL 16+ + SQLAlchemy 2.x + `psycopg` (v3) + Alembic:**
   - **Refinement:** Standardise on **`psycopg` v3** (`psycopg[binary]`) instead of maintaining both `asyncpg` (for FastAPI) and `psycopg2` (for Alembic/scripts). `psycopg` v3 natively supports both `postgresql+psycopg_async` and `postgresql+psycopg` with SQLAlchemy 2.x.
4. **HTTPX:** Single async HTTP client with explicit timeouts, pooling, TLS verification, and clean `respx` testing.
5. **Celery + Redis + Celery Beat (with Async Execution Bridge):**
   - Confirm Celery + Redis + Beat for mature queue routing (`monitoring`, `downloads`, `notifications`), exponential retries, rate limiting, and horizontal SaaS scaling. Redis also serves distributed locking and API/source rate limiting.
   - **Critical Architectural Decision (Single Async Service Layer):** To avoid duplicating sync and async repositories (DRY violation), all repositories and application services remain **async**. Celery tasks act as thin synchronous wrappers calling a centralised `workers/async_runner.py` helper managing a worker-scoped async engine/session lifecycle (`worker_process_init` / `worker_process_shutdown` or `NullPool`). Celery strictly enforces `json` serialization (`pickle` disabled).
6. **Ruff + Mypy (strict mode):** Ruff handles both formatting and linting (including `S` Bandit security and `DTZ` UTC checks); Mypy strict mode provides first-class `pydantic.mypy` and SQLAlchemy 2.x typing with zero Node.js runtime dependency.
7. **`structlog` + `cryptography`:** Minimal, battle-tested additions for structured JSON logging with automatic sensitive-field redaction and authenticated Fernet/AES-GCM encryption of provider credentials.
8. **Playwright Deferred:** Excluded from core MVP dependencies; only permitted as an optional integration extra if a legally authorised source strictly requires browser rendering in the future.
9. **Explicitly Excluded:** Kubernetes, Kafka, Elasticsearch, RabbitMQ, and secondary NoSQL databases are rejected as unnecessary complexity.

## Alternatives Considered

1. **ARQ / Taskiq (native async Redis workers):**
   - *Evaluated:* Cleaner native `asyncio` ergonomics and slightly smaller memory footprint than Celery.
   - *Why Celery won:* Larger production ecosystem, mature Beat scheduling, well-understood queue routing, reliability guarantees (`acks_late`), and straightforward SaaS scaling. The thin `async_runner` helper mitigates the async bridge cost cleanly.
2. **Procrastinate (PostgreSQL-backed async task queue, removing Redis):**
   - *Evaluated:* Simplifies personal deployment by removing Redis.
   - *Why Redis + Celery won:* Redis is already high-value for distributed monitoring locks, per-source sliding-window rate limits, and API rate limiting without adding write load to PostgreSQL.
3. **Pyright instead of Mypy:**
   - *Evaluated:* Very fast incremental checks.
   - *Why Mypy won:* Pure-Python CLI via `uv`, official Pydantic v2 plugin support, and straightforward CI integration. (Standard PEP 484+ annotations keep editor Pylance/Pyright support high as well.)

## Consequences

- **Positive:** Single async repository/service layer (zero sync/async duplication), single Postgres driver (`psycopg` v3), mature queue isolation, low free-tier RAM usage (single worker process can listen to all queues in personal mode), and clean SaaS scalability.
- **Negative:** Running Redis + Celery worker + Celery Beat alongside Postgres + API adds 3 lightweight local processes in Docker Compose, and `async_runner.py` must be carefully tested for event-loop/connection-pool cleanup.
