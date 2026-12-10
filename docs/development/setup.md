# Development Setup Guide

> **Status:** M2.1 setup is available. API, migration, and worker commands remain planned for their later milestones.

This guide documents the prerequisites, local environment configuration, and workflow for developing **Popcorn Dock**.

---

## 1. Prerequisites

Ensure the following tools are installed:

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
2. Set `POSTGRES_PASSWORD` in `.env` and use the same local password in `DATABASE_URL`. Keep `.env` uncommitted.
3. API bearer-token and credential-encryption values in the template are placeholders; real values will be required when M2.2 configuration is implemented.
4. Confirm local services bind strictly to `127.0.0.1` (`APP_HOST=127.0.0.1`).

---

## 3. Local Development Workflow

### 3.1 Start Backing Services (PostgreSQL & Redis)
```bash
make infra-up
make infra-status
```
PostgreSQL and Redis ports will be mapped strictly to loopback (`127.0.0.1:5432`, `127.0.0.1:6379`) in local development.
If port `5432` is already in use, create a local, ignored `docker-compose.override.yml` to map PostgreSQL to an unused loopback port, then update the port in `DATABASE_URL`.

### 3.2 Install Python Dependencies
```bash
make install
```

### 3.3 Build the Backend Image
```bash
make docker-build
```
The image installs locked runtime dependencies and the package. It does not start an API server until the application entry point is implemented.

### 3.4 Run Quality Checks
```bash
make check
```

### 3.5 Validate Compose Configuration
```bash
make compose-check
```

---

## 4. Later Phase Commands

The following workflows become available after their application modules are implemented:

```bash
cd backend
uv run alembic upgrade head
uv run uvicorn popcorn_dock.main:app --host 127.0.0.1 --port 8000 --reload
uv run celery -A popcorn_dock.workers.celery_app worker --loglevel=info -Q monitoring,downloads,notifications
uv run celery -A popcorn_dock.workers.celery_app beat --loglevel=info
```

Database migrations and API startup arrive in M2.2/M2.3; background workers are added as their task modules are implemented.

---

## 5. Security Reminders for Local Setup

- Never use production credentials or live personal cloud provider keys when running automated tests.
- Never commit `.env`, `*.pem`, `*.key`, or database dumps.
- Keep `APP_DEBUG=false` and `DATABASE_ECHO_SQL=false` outside targeted local debugging.
