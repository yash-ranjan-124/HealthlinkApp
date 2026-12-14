# Healthlink synthetic workspace

Run `node --test tests/baseline.test.cjs` with Node 22 or newer from this directory. No install, database, credentials or network required. The fixtures are invented and contain no login data.

Only the current tree is intended for synthetic development. History includes sensitive legacy material. Never distribute the Git directory, run the old server, or use legacy accounts. Use a fresh single-branch shallow checkout without tags for build inputs.

See [the architecture decision and containment checklist](docs/adr/0001-baseline.md). Real data and deployment remain blocked.

## PR 02 development

Use Node 22.16+, npm, uv and an empty, disposable PostgreSQL database. Set DATABASE_URL in the shell using the postgresql+psycopg driver. Keep connection details out of Git. The database user needs permission to create the healthlink schema.

```sh
uv sync --locked
uv run alembic upgrade head
uv run pytest tests
uv run uvicorn healthlink.main:app --app-dir apps/api --no-access-log
```

In another terminal from the repository root run

```sh
npm ci --prefix apps/web
bash contracts.sh
git diff --exit-code packages/contracts
cd apps/web
npm run dev
```

Vite proxies /health to port 8000. The shell contacts /health/ready on startup. /health/live only checks the API process. Missing configuration or an unmigrated database should leave the shell in its retry state. The role picker only changes synthetic navigation. It grants no access and stores no patient data.

For browser checks run `npm run build`, `npx playwright install --with-deps chromium --only-shell` and `npm test` in apps/web. Tests stub readiness and use the production web build. Run `npm run stories` after the build for the static catalog at dist/stories. Review the shell at 320, 390, 768, 1280 and 1440px against plan sections 13 and 15. Manual screen-reader and design approval remain open.

Platform owns the schema and health routes. Stop the services before rollback. On an isolated PR 02 database only, run `uv run alembic downgrade base`. The migration refuses to drop a nonempty schema. Update the revision checked by readiness with the next migration. No real data or production rollout is authorized.
