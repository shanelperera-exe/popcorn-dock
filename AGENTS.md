# AGENTS.md — Coding Agent Instructions for Popcorn Dock

This document defines mandatory, persistent rules for all AI coding agents and automated contributors working in the **Popcorn Dock** repository.

---

## 1. Current Project Phase & Scope Guardrail

Check [CHANGELOG.md](CHANGELOG.md) and [docs/implementation/roadmap.md](docs/implementation/roadmap.md) before making any changes.

- **Current Phase:** Phase 1 — Architecture, Planning & Documentation.
- Do **not** implement features belonging to future phases unless explicitly instructed by the project maintainer.
- Do **not** implement SaaS-only features (billing, multi-tenant admin panels, quotas) during the initial personal-use phases, but always preserve multi-user ownership boundaries (`user_id`) in schemas, repositories, and services.
- **Core Invariant:** Availability monitoring must **never** automatically initiate a download. `MonitoringService` must never depend on or invoke `DownloadService` or any download provider adapter.

---

## 2. Mandatory Operating Rules

Every coding agent working on this repository MUST follow these 17 rules without exception:

1. **Read documentation first:** Read [README.md](README.md), this file, and all relevant files in `docs/` before proposing or making changes.
2. **Understand existing architecture before creating modules:** Inspect existing packages, boundaries, and interfaces before adding new files or modules.
3. **Follow established project conventions:** Adhere strictly to [docs/development/code-quality.md](docs/development/code-quality.md), [docs/development/testing.md](docs/development/testing.md), and [docs/development/git-workflow.md](docs/development/git-workflow.md).
4. **Do not introduce unnecessary dependencies:** Prefer Python standard library and approved stack libraries. Any new package must be clearly justified and evaluated for maintenance, security, and footprint.
5. **Reuse existing functionality rather than duplicating it:** Centralise shared domain logic (such as release normalisation, matching, deduplication, and encryption helpers) instead of copying code across adapters or routes.
6. **Keep business logic independent of infrastructure:** Domain models and application services must not depend directly on FastAPI request objects, raw SQL/ORM internals, or vendor-specific HTTP payloads. Use explicit interfaces (Python `Protocol` / ABCs) at boundaries.
7. **Maintain strict type annotations:** All functions, methods, class attributes, and fixtures must carry accurate PEP 484+ type annotations passing `mypy --strict`. Avoid `Any` unless genuinely unavoidable and documented.
8. **Add or update tests whenever functionality changes:** Every feature, bug fix, or refactor requires corresponding unit and/or integration tests using mocks for external services. Never rely on live external APIs in automated test suites.
9. **Update documentation whenever architecture, APIs, or workflows change:** Keep `README.md`, `docs/`, `.env.example`, and `CHANGELOG.md` synchronized with actual code. Never claim unimplemented features already exist.
10. **Never commit secrets, credentials, or personal data:** Never hardcode API keys, tokens, passwords, encryption keys, or real provider accounts in source code, tests, fixtures, logs, or commits.
11. **Never silently change architectural decisions:** Any deviation from documented module boundaries, stack choices, schema conventions, or security invariants must be discussed first.
12. **Document significant architectural changes using ADRs:** Add a new numbered Architecture Decision Record in `docs/decisions/` whenever making or superseding a meaningful architectural choice.
13. **Do not implement unrelated features:** Keep every change narrowly scoped to the active milestone or ticket.
14. **Do not introduce speculative abstractions:** Follow KISS and YAGNI. Avoid deep inheritance trees, unused generic wrappers, or premature patterns without a current, concrete use case.
15. **Run verification before considering work complete:** Once application code exists (Phase 2+), run formatting, linting, static type checks, and relevant test suites (`ruff format --check`, `ruff check`, `mypy`, `pytest`) and verify all checks pass before reporting completion.
16. **Keep commits small and descriptive:** Follow Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`, `perf:`, `ci:`) on dedicated branches—never develop directly on `main`.
17. **Do not mark a feature complete unless its acceptance criteria are satisfied:** Verify every acceptance criterion and Definition of Done item in [docs/implementation/roadmap.md](docs/implementation/roadmap.md) before declaring a milestone done.

---

## 3. Handling Ambiguity

If a requirement is ambiguous or appears to conflict with existing documentation:

1. Inspect the repository, relevant `docs/` specifications, and existing ADRs in `docs/decisions/`.
2. If the ambiguity affects architecture, security, data modeling, or external integrations, **stop and ask the user for clarification** before making irreversible decisions.
3. For minor implementation details, document the explicit assumption in the PR description, code comments (sparingly), or relevant design doc.

---

## 4. Architecture & Dependency Direction Rules

When implementing code inside `backend/src/popcorn_dock/` (Phase 2+):

- **Allowed dependency flow (inward toward Domain):**
  - `api/` → `application/`, `domain/`, `config/`, `core/`
  - `workers/` → `application/`, `domain/`, `config/`, `core/`
  - `application/` → `domain/`, `core/` (depends on `infrastructure/` and `integrations/` only via `Protocol` interfaces)
  - `infrastructure/` → `domain/`, `application/` (ports), `config/`, `core/`
  - `integrations/` → `domain/`, `application/` (ports), `config/`, `core/`
  - `domain/` → standard library and `core/` errors/types ONLY (zero FastAPI, SQLAlchemy, Celery, or HTTPX imports)
- **Forbidden anti-patterns:**
  - Business logic inside FastAPI route handlers.
  - Database queries scattered outside repository classes.
  - Release parsing/matching logic embedded inside individual source adapters.
  - Direct imports between `monitoring` and `downloads` services.
  - Broad `except Exception:` blocks that swallow errors silently.
  - Blocking synchronous I/O inside `async def` FastAPI endpoints.

---

## 5. Security & Compliance Rules

Review [docs/architecture/security.md](docs/architecture/security.md) before touching authentication, database access, external requests, or credentials:

- **Parameterized queries only:** Use SQLAlchemy ORM / bound parameters; never concatenate untrusted strings into SQL.
- **Ownership enforcement:** Every repository method touching user-owned data (`watchlist_entries`, `notifications`, `download_requests`, `download_provider_accounts`, `application_settings`) MUST require and filter by `user_id`.
- **Credential protection:** Encrypt provider credentials at rest using the centralised encryption service (`cryptography`). Never return raw credentials in API responses or include them in structured logs.
- **No secret fallbacks:** Never use hardcoded default secrets in code or config.
- **External URL safety:** Validate all external URLs and download references against strict scheme allow-lists and SSRF protections.
- **Test binding:** Local test servers and databases MUST bind to `127.0.0.1` / `localhost`, never `0.0.0.0`.
- **Content & ToS compliance:** Support only authorised APIs and permitted integrations. Never implement CAPTCHA bypasses, anti-bot evasion, authentication bypasses, or workflows targeting unauthorised copyrighted content.
- **Deferred security controls:** If any planned security measure is intentionally deferred to a later phase, document the rationale and include an explicit `TODO(security)` annotation.

---

## 6. Expected Verification Commands (Phase 2+)

Once the `backend/` package is initialised in Phase 2, run these checks inside `backend/`:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest
```

For Phase 1 (documentation-only), verify internal Markdown links, Mermaid syntax validity, schema/API consistency, and that no unintended implementation files were created.
