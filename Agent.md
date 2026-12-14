# Healthlink engineering rules

Apply these rules to every backend, worker and frontend change. Read this before editing. Include relevant checks and deliberate exceptions in the PR.

## SOLID in practice

| Principle | Backend | Frontend |
| --- | --- | --- |
| Single responsibility | Routes translate HTTP. Policies authorize. Services own workflows and transactions. Repositories perform persistence. | Views render typed props. Hooks manage effects and state. Adapters handle network calls. |
| Open / closed | Extend independent operations through focused functions or handlers. Keep shared authorization intact. | Compose screens from components and feature adapters. Keep domain-specific branches out of shared controls. |
| Liskov substitution | Implementations and test doubles must preserve failures, isolation and transaction semantics. | Alternative clients and mocks must honor loading, failure, cancellation and success contracts. |
| Interface segregation | Depend on the smallest required repository capability. Keep public response schemas separate from persistence models. | Pass only the data and callbacks a component needs. Avoid passing entire stores or clients to presentation components. |
| Dependency inversion | Inject the session, repository or callable at a composition boundary. Keep domain decisions independent of HTTP and driver details. | Inject typed capabilities into hooks and workflows. Wire concrete adapters at the app boundary. |

Prefer small functions and composition. Add an abstraction only where it isolates a real responsibility or variation. Avoid generic CRUD layers and one-interface-per-class boilerplate.

## Persistence and safety

- Use typed SQLAlchemy 2 declarative models and ORM expressions for application queries. Prefer select, insert, update, delete, returning, conflict handling and with_for_update. Keep Alembic authoritative for schema changes.
- Use native SQL only for a documented database-specific need such as migration DDL, role provisioning or direct RLS test probes. Bind data parameters. Keep business queries out of routes and views.
- Keep one transaction for a mutation, its audit entry and outbox event. Repositories never commit. Preserve single-use login challenges, session expiry, transaction-local tenant scope, explicit field projections and deny-by-default policies.
- Use synthetic data only. Never expose secrets, patient information or tokens in logs, fixtures, screenshots or PRs.

## Verification and delivery

Work in WSL. Start from the current main branch. Preserve user changes. Follow the setup and test guide in docs/development.md. Test changed behavior, relevant negative cases, migration rollback and worker replay where applicable. Regenerate API types after contract changes. Run web type checks, builds, keyboard, accessibility and browser tests for UI changes. Update docs and synthetic screenshots when behavior or visuals change.

For the agreed phase workflow, verify locally before pushing a feature branch and opening a PR against main. Leave review and merge to the repository owner. Report checks that could not run and outstanding risks.
