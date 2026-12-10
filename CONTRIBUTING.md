# Contributing to Popcorn Dock

Thank you for contributing to **Popcorn Dock**. This project prioritises clean architecture, readability, security, automated testing, and thorough documentation over rushed implementation.

Before contributing, read:
- [README.md](README.md)
- [AGENTS.md](AGENTS.md)
- [docs/architecture/overview.md](docs/architecture/overview.md)
- [docs/development/git-workflow.md](docs/development/git-workflow.md)
- [docs/development/code-quality.md](docs/development/code-quality.md)
- [docs/development/testing.md](docs/development/testing.md)

---

## Development Workflow

1. **Check the roadmap:** Verify which phase and milestone is currently active in [docs/implementation/roadmap.md](docs/implementation/roadmap.md).
2. **Create a branch from `develop`:**
   - Never commit directly to `main`.
   - Use structured branch names:
     - `feature/<short-description>`
     - `fix/<short-description>`
     - `refactor/<short-description>`
     - `docs/<short-description>`
     - `test/<short-description>`
3. **Keep changes focused:** One logical milestone, feature, or fix per pull request.
4. **Write tests alongside code:** All new behaviour and bug fixes must include automated unit and/or integration tests. Never depend on live external APIs in automated tests.
5. **Update documentation:** If your change affects architecture, schema, API contracts, environment variables, or workflows, update the corresponding files in `docs/`, `.env.example`, and `CHANGELOG.md`.
6. **Document major decisions:** Significant architectural changes require an ADR in `docs/decisions/`.

---

## Commit Message Convention

Popcorn Dock uses [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<optional-scope>): <short imperative summary>
```

Allowed types:
- `feat`: New functionality
- `fix`: Bug fix
- `refactor`: Code restructuring without behavioural change
- `docs`: Documentation changes
- `test`: Adding or updating tests
- `chore`: Maintenance, tooling, dependencies
- `perf`: Performance improvement
- `ci`: CI/CD workflow changes

Examples:
- `docs(architecture): add database schema and ER diagram`
- `feat(watchlist): add watchlist entry creation endpoint`
- `test(releases): add unit tests for resolution normalisation`
- `fix(workers): enforce idempotency lock on monitoring sweep`

---

## Pull Request Checklist

Before opening a pull request, confirm all of the following:

- [ ] Branch is up to date with `develop` and targets the correct base branch.
- [ ] Code adheres to clean architecture boundaries (no business logic in routes, no DB queries outside repositories, no auto-download coupling).
- [ ] All functions and modules have strict type annotations (`mypy` passes with zero errors).
- [ ] Code is formatted and linted cleanly (`ruff format --check` and `ruff check`).
- [ ] Automated test suite passes (`pytest`) with meaningful coverage of happy paths and failure cases.
- [ ] No secrets, tokens, passwords, or personal data appear anywhere in the diff or test fixtures.
- [ ] Relevant documentation, `.env.example`, and `CHANGELOG.md` are updated.
- [ ] All acceptance criteria for the targeted milestone are satisfied.
