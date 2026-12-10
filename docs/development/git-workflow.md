# Git Branching & Commit Workflow

Popcorn Dock uses a disciplined GitHub branching and commit workflow to keep history clean, auditable, and releasable at all times.

---

## 1. Branching Model

| Branch | Purpose | Protection Rules |
|---|---|---|
| `main` | Stable, validated, release-ready code | No direct commits; merges via reviewed PRs from `develop` (or urgent hotfixes) with all CI checks passing |
| `develop` | Primary integration branch for ongoing milestones | No direct feature commits; merges via PRs from working branches |
| `feature/<name>` | New features or milestone deliverables | Branched from `develop`; deleted after merge |
| `fix/<name>` | Bug fixes | Branched from `develop` (or `main` for hotfixes) |
| `refactor/<name>` | Internal restructuring without behaviour change | Branched from `develop` |
| `docs/<name>` | Documentation, architecture specs, and ADRs | Branched from `develop` (or `main` during Phase 1 bootstrap) |
| `test/<name>` | Standalone testing improvements | Branched from `develop` |

### Branch Naming Examples
- `docs/phase-1-architecture-spec`
- `feature/phase-2-backend-foundation`
- `feature/watchlist-crud-api`
- `fix/release-matcher-year-disambiguation`
- `refactor/extract-source-rate-limiter`
- `test/download-workflow-e2e`

---

## 2. Conventional Commits

Every commit MUST follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```text
<type>(<optional-scope>): <imperative lowercase summary>

[optional body explaining WHY the change was made]
```

### Allowed Types
- `feat:` — New user-facing or domain capability.
- `fix:` — Bug fix.
- `refactor:` — Code restructuring with no behavioural change.
- `docs:` — Documentation, specs, ADRs, README, AGENTS.
- `test:` — Adding, fixing, or expanding tests.
- `chore:` — Tooling, dependencies, project scaffolding, config.
- `perf:` — Measurable performance improvement.
- `ci:` — GitHub Actions / CI pipeline changes.

### Commit Hygiene Rules
1. Keep commits **small, atomic, and self-contained** (one logical change per commit).
2. Do **not** squash an entire multi-milestone phase into a single giant commit.
3. Each commit on `develop` and `main` must leave the test suite and linters passing (Phase 2+).
4. Never commit `.env` files, secrets, local DB dumps, or editor clutter.

---

## 3. Pull Request & Review Process

1. Branch from the latest `develop`.
2. Implement the milestone or fix incrementally with clean commits.
3. Run all local verification checks (`ruff format --check`, `ruff check`, `mypy`, `pytest`).
4. Update relevant `docs/`, `.env.example`, and `CHANGELOG.md`.
5. Open a pull request against `develop` referencing the milestone ID (e.g., `M3.2`) and listing verified acceptance criteria.
6. Merge only after CI passes and review feedback is resolved.
7. At the completion of a validated phase, open a release PR from `develop` into `main` and tag the release if applicable.
