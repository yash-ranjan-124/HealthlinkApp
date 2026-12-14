# Healthlink developer guide

[Overview and setup](../README.md) / [Schema migration](../migrations/versions/0001_baseline.py) / [CI workflow](../.github/workflows/baseline.yml)

## Check a change

Run from the repository root after [local setup](../README.md#run-locally). Use an isolated PostgreSQL cluster and follow the [test role setup](tenancy.md) first. Keep the disposable administrator database URL exported in this test shell only.

```bash
node --test tests/baseline.test.cjs
uv run pytest tests
bash contracts.sh
git diff --exit-code packages/contracts
```

The baseline suite inspects files in the Git index and validates two synthetic clinics. Stage new files before running it. The API tests expect a migrated database and check the missing-configuration response. If you deliberately changed the schema, review the contract diff before staging it.

## Review the interface

```bash
cd apps/web
npm run build
npx playwright install --with-deps chromium --only-shell
npm test
npm run stories
```

Build Storybook last because Vite clears the web output directory. The Chromium suite uses the production web build with stubbed readiness responses. It checks keyboard navigation, role and clinic changes, axe findings and recovery after a failed request. Test against the live API separately using the [recovery example](../README.md#3-check-the-connection).

| Viewport | Review manually |
| --- | --- |
| 320 and 390 px | Reach all navigation items, including horizontally scrollable staff options. Check that focus stays visible above the bottom bar. |
| 768 px | Check the compact rail and switch clinics with the keyboard. |
| 1280 and 1440 px | Check sidebar order, active state and heading changes with a screen reader. |

Automated results do not replace manual design and screen-reader review. Keep screenshots synthetic and refresh the [gallery](screens/) when navigation changes.

## Roll back the baseline

Platform owns the schema and health endpoints. Stop the services first. Only run this against a disposable database at revision `0012`. This removes review shares, draft history, study sites, delegations, enrollment records, study events, product and operations records, plan approvals, adherence events, preferences, follow-ups, read positions, messages, visits, slots, reservations, reminders, readings, review tasks, coaching assignments, requests, skills, profile data, conditions, staff listings, invitations, clinic records, audit history, pending events and preview sessions.

```bash
uv run alembic current
uv run alembic downgrade base
```

The migration refuses to drop a nonempty schema. Investigate unexpected objects before proceeding. To restore the baseline run `uv run alembic upgrade head`. Update the revision expected by readiness when adding a migration.

## Code boundaries

Follow [Agent.md](../Agent.md) for both application layers. Keep database changes in Alembic and update [typed mappings](../apps/api/healthlink/platform/models.py) alongside migrations. Runtime queries live in [sessions](../apps/api/healthlink/platform/sessions.py) and [clinic grants](../apps/api/healthlink/platform/grants.py). The request owns the transaction. The worker accepts an existing transaction and a receipt writer. A replacement writer must be replay-safe and participate in the same transaction.

The web entry point wires the [HTTP adapter](../apps/web/src/http.ts) to [typed capabilities](../apps/web/src/ports.ts). The [account hook](../apps/web/src/useAccount.ts) owns session state and request cleanup. The [screen](../apps/web/src/Start.tsx) gets a display state and callbacks only. Keep the CSRF value inside the session workflow.

Run the full backend suite to verify the model columns and primary keys against PostgreSQL. The architecture check also flags direct calls to SQLAlchemy text and driver SQL in runtime modules. It is a review aid, not a complete SQL parser. Direct SQL in migration, provisioning and isolation tests serves a different purpose.
