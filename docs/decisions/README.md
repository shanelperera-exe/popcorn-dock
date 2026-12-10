# Architecture Decision Records (ADRs)

Significant architectural, technical, and security decisions for **Popcorn Dock** are recorded here as immutable, numbered Markdown documents. When a decision is later reversed or refined, a new ADR is created referencing and superseding the previous one rather than silently rewriting history.

---

## Index

| ID | Title | Status | Date |
|---|---|---|---|
| [ADR-0001](0001-modular-monolith-architecture.md) | Adopt a Clean Modular Monolith Architecture | Accepted | 2026-12-01 |
| [ADR-0002](0002-technology-stack-and-background-workers.md) | Technology Stack Evaluation and Async Celery Worker Strategy | Accepted | 2026-12-01 |
| [ADR-0003](0003-repository-layout-and-packaging.md) | Self-Contained `backend/` Packaging Layout | Accepted | 2026-12-01 |
| [ADR-0004](0004-manual-only-downloads-and-provider-adapters.md) | Strict Separation of Availability Monitoring and Manual-Only Downloads | Accepted | 2026-12-01 |
| [ADR-0005](0005-multi-user-ready-data-model-and-auth-evolution.md) | Multi-User Ready Data Model and Phased Authentication Evolution | Accepted | 2026-12-01 |

---

## ADR Template

When adding a new ADR (`docs/decisions/NNNN-short-title.md`), use the following structure:

```markdown
# ADR-NNNN: <Short Decision Title>

- **Status:** Proposed | Accepted | Superseded by ADR-XXXX
- **Date:** YYYY-MM-DD
- **Context:** What problem, constraint, or trade-off requires a decision?
- **Decision:** What is the concrete choice?
- **Alternatives Considered:** What other options were evaluated and why were they rejected?
- **Consequences:** Positive outcomes, negative trade-offs, and mitigation steps.
```
