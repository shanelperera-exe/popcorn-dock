# ADR-0003: Self-Contained `backend/` Packaging Layout

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

The initial master specification suggested a repository tree containing both a root-level `pyproject.toml`/`uv.lock` and a `backend/pyproject.toml`. Maintaining two Python project definitions for a single backend package creates duplicate tool configuration (Ruff, Mypy, Pytest), split virtual environments, and confusion for developers and CI pipelines. At the same time, Popcorn Dock is expected to eventually house a separate web frontend (`frontend/`) alongside the backend.

## Decision

Keep the repository root **language-agnostic** and place the **sole `pyproject.toml` and `uv.lock` inside `backend/`**, alongside `backend/alembic.ini`, `backend/migrations/`, `backend/src/popcorn_dock/`, and `backend/tests/`.

Provide a root `docker-compose.yml` and (in Phase 2) a root `Makefile` for one-command developer workflows from the repo root.

## Alternatives Considered

1. **Both root `pyproject.toml` and `backend/pyproject.toml` (uv workspace):**
   - *Rejected:* Unnecessary workspace complexity when there is only one Python package; duplicates lint/type config.
2. **Single root `pyproject.toml` with `src/popcorn_dock/` directly at root:**
   - *Rejected:* Mixes Python packaging with root-level docs/compose files and requires restructuring if a `frontend/` application is added in the same repository later.

## Consequences

- **Positive:** Clean separation between language-agnostic repository assets (`docs/`, `docker-compose.yml`, `.github/`, `scripts/`) and the self-contained Python backend (`backend/`). Adding a `frontend/` directory later requires zero Python restructuring.
- **Negative:** Developers run `uv` commands from `backend/` (or via root `Makefile` targets / `uv --directory backend ...`).
