# Changelog

All notable changes to **Popcorn Dock** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once versioned releases begin.

---

## [Unreleased]

### Phase 1 — Architecture, Planning & Documentation

#### Added
- Project root documentation: `README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `.gitignore`, and `.env.example`.
- Architecture documentation in `docs/architecture/`:
  - Modular monolith overview and dependency boundaries (`overview.md`).
  - Domain model, service boundaries, matching engine, workflows, and error handling (`system-design.md`).
  - Normalised PostgreSQL database design and Mermaid ER diagram (`database-design.md`).
  - Celery/Redis background processing architecture and async worker bridge (`background-processing.md`).
  - Adapter-based external integration contracts and compliance rules (`integration-design.md`).
  - Security architecture, threat boundaries, credential encryption, and verification checklist (`security.md`).
- Versioned `/api/v1/` REST API specification (`docs/api/api-design.md`).
- Development guides in `docs/development/`: local setup (`setup.md`), testing strategy (`testing.md`), code quality standards (`code-quality.md`), and Git workflow (`git-workflow.md`).
- Implementation planning in `docs/implementation/`: structured requirements and MVP acceptance criteria (`requirements.md`) and milestone-based roadmap (`roadmap.md`).
- Architecture Decision Records (ADRs 0001–0005) in `docs/decisions/`.

### Phase 2 — Backend Foundation (M2.1 in progress)

#### Added
- Self-contained backend package with locked dependencies, Ruff/Mypy/Pytest configuration, and an import smoke test.
- Loopback-bound PostgreSQL and Redis Compose services, a non-root backend image, and Makefile developer commands.
- GitHub Actions quality workflow and pull-request / issue templates.
