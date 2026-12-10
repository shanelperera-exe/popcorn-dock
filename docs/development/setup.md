# Development Setup Guide

> **Status:** Planned setup workflow (Phase 1). The `backend/` package, `docker-compose.yml`, and `Makefile` described below will be created during **Phase 2 — Backend Foundation**.

This guide documents the prerequisites, local environment configuration, and planned workflow for developing **Popcorn Dock**.

---

## 1. Prerequisites

Ensure the following tools are installed on your workstation before Phase 2 begins:

- **Python 3.12+**
- **`uv`** (Python package & virtualenv manager: https://docs.astral.sh/uv/)
- **Docker** and **Docker Compose** (for local PostgreSQL 16 and Redis)
- **Git**

---

## 2. Environment Configuration

1. Copy the template file at the repository root:
   ```bash
   cp .env.example .env
   ```
2. Generate real local secrets (never commit `.env` to Git):
   ```bash
   # API bearer token
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"

   # Fernet encryption key for provider credentials
   python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
3. Populate `API_AUTH_TOKEN`, `CREDENTIALS_ENCRYPTION_KEY`, and PostgreSQL passwords in `.env`.
4. Confirm local services bind strictly to `127.0.0.1` (`APP_HOST=127.0.0.1`).

---

## 3. Planned Local Startup Workflow (Available in Phase 2+)

Once Phase 2 initialises `docker-compose.yml` and `backend/`:

### 3.1 Start Backing Services (PostgreSQL & Redis)
```bash
docker compose up -d postgres redis
```
PostgreSQL and Redis ports will be mapped strictly to loopback (`127.0.0.1:5432`, `127.0.0.1:6379`) in local development.

### 3.2 Install Python Dependencies
```bash
cd backend
uv sync --all-groups
```

### 3.3 Run Database Migrations
```bash
cd backend
uv run alembic upgrade head
```

### 3.4 Start the API Server
```bash
cd backend
uv run uvicorn popcorn_dock.main:app --host 127.0.0.1 --port 8000 --reload
```
In `development` mode, interactive API documentation will be available at `http://127.0.0.1:8000/docs`.

### 3.5 Start Background Workers & Scheduler (Phase 2 / Phase 4+)
```bash
# Worker (personal dev can listen to all queues in one process)
cd backend
uv run celery -A popcorn_dock.workers.celery_app worker --loglevel=info -Q monitoring,downloads,notifications

# Scheduler (Celery Beat)
uv run celery -A popcorn_dock.workers.celery_app beat --loglevel=info
```

---

## 4. Planned Verification Commands (Available in Phase 2+)

Run all quality gates inside `backend/` before opening a pull request:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest
```

---

## 5. Security Reminders for Local Setup

- Never use production credentials or live personal cloud provider keys when running automated tests.
- Never commit `.env`, `*.pem`, `*.key`, or database dumps.
- Keep `APP_DEBUG=false` and `DATABASE_ECHO_SQL=false` outside targeted local debugging.
