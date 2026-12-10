# Code Quality & Engineering Standards

> **Status:** Planned specification (Phase 1). Tooling configuration will be added in `backend/pyproject.toml` during Phase 2.

Popcorn Dock prioritises readability, maintainability, strict typing, and clear architectural boundaries over clever abstractions or rushed code.

---

## 1. Core Engineering Principles

- **Clean Architecture & Separation of Concerns:** Keep domain logic free of framework and persistence imports.
- **SOLID:** Small, cohesive classes and functions with single responsibilities and explicit `Protocol` interfaces at integration boundaries.
- **DRY without Over-Abstraction:** Centralise genuine domain logic (normalisation, matching, encryption, HTTP error mapping) while avoiding speculative generic base classes.
- **KISS & YAGNI:** Prefer straightforward, readable Python over metaprogramming, deep inheritance trees, or premature patterns.

---

## 2. Python Style, Formatting & Linting (`Ruff`)

**Ruff** is the single tool for formatting and linting (configured in `backend/pyproject.toml`):

- **Target Python:** `py312`
- **Line length:** `100` characters
- **Formatting:** `ruff format` (Black-compatible deterministic formatting)
- **Enabled lint rule families:**
  - `E`, `W`, `F` — pycodestyle & pyflakes
  - `I` — isort import sorting
  - `B` — flake8-bugbear (common bugs and design traps)
  - `UP` — pyupgrade (modern Python 3.12+ idioms)
  - `S` — flake8-bandit (security checks, e.g., no hardcoded secrets, no `pickle`, no `subprocess` shell=True; relaxed `S101` assert only in `tests/`)
  - `ASYNC` — flake8-async (prevents blocking calls in async code)
  - `SIM` — flake8-simplify
  - `C4` — flake8-comprehensions
  - `DTZ` — flake8-datetimez (enforces timezone-aware UTC datetimes everywhere)
  - `RUF` — Ruff-specific rules
  - `PT` — flake8-pytest-style

---

## 3. Static Type Checking (`Mypy`)

**Mypy** runs in **strict mode** across `src/` and `tests/` (`disallow_untyped_defs = true`, `warn_return_any = true`, `strict_equality = true`, `no_implicit_optional = true`), with the `pydantic.mypy` plugin enabled.

- Use modern Python 3.12 type syntax (`list[str]`, `str | None`, `type Alias = ...`).
- Never suppress type errors with bare `# type: ignore`; if an upstream library lacks stubs, use a targeted `# type: ignore[error-code]` with a brief justification.
- Prefer `Protocol` over heavy abstract base classes when defining repository and adapter ports.

---

## 4. Naming, Structure & Documentation Conventions

- **Modules & Functions:** `snake_case`, descriptive verbs for functions/methods (`match_candidate`, `submit_download`), nouns for domain entities and value objects (`WatchlistEntry`, `NormalizedRelease`).
- **Constants & Enums:** `UPPER_SNAKE_CASE` for module constants; `StrEnum` for domain/DB status enums. Zero unexplained magic numbers or magic strings.
- **File & Class Size:** Keep modules focused and cohesive (generally `< 350` lines). Split large services along clear domain boundaries before they grow into god classes.
- **Docstrings:** Write concise Google-style docstrings for public modules, classes, interfaces (`Protocol`), and non-obvious service methods explaining *intent, invariants, and side effects*—not restating variable names.
- **Comments:** Explain *why* a non-obvious constraint or trade-off exists; avoid redundant narrating comments. Mark intentionally deferred security measures explicitly with `TODO(security)`.

---

## 5. Exception Handling & Logging Rules

- Catch only specific, expected exception types—**never** use bare `except:` or broad `except Exception:` blocks that silently swallow errors.
- Always chain exceptions with `raise DomainError(...) from exc` to preserve diagnostic context.
- Use `structlog` structured key-value events (`logger.info("release.discovered", release_id=..., source_id=...)`) instead of f-string log formatting or `print()`.
- Never log credentials, tokens, passwords, or raw `Authorization` headers.

---

## 6. Explicitly Forbidden Anti-Patterns

Pull requests containing any of the following will be rejected:
1. Business logic or raw SQLAlchemy queries inside FastAPI route handlers.
2. Release matching or deduplication logic inside individual source adapters.
3. Any call path from `MonitoringService` to `DownloadService` or cloud download providers.
4. Synchronous blocking HTTP or DB calls inside `async def` routes.
5. Hardcoded secrets, fallback secret strings, or real credentials in tests.
6. Dead code, commented-out code blocks, or unused dependencies.

---

## 7. CI Quality Gates (Phase 2+)

Every pull request must pass automated GitHub Actions checks:
1. `uv run ruff format --check .`
2. `uv run ruff check .`
3. `uv run mypy src tests`
4. `uv run pytest --cov=popcorn_dock --cov-fail-under=85`
5. Dependency vulnerability audit (`pip-audit`)
