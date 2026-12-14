# Profiles and clinic staff

[Routes](../apps/api/healthlink/modules/people/router.py) / [ORM repository](../apps/api/healthlink/modules/people/repository.py) / [Screens](../apps/web/src/people/People.tsx)

## Try it with synthetic data

Follow the [Storybook setup](../README.md#try-the-demo). Open **People** in the sidebar. History, Directory and Invitations each use a separate in-memory client. Refresh the story to discard changes. Do not enter real patient records or contact details.

| Screen | Example |
| --- | --- |
| PT03 ? Health history | Change the preferred language, save and add a sample condition with a past effective date. |
| PT04 ? Staff directory | Search for Activity, enter an unmatched term and select Clear filters. |
| AD01 ? People | Invite coach@example.invalid as a coach and revoke the invitation. No message leaves the app. |

## Connected preview

Use [provider setup](identity.md) and [clinic access setup](tenancy.md) in a disposable environment. Set VITE_CLINIC_ID to the UUID of a provisioned synthetic clinic before running Vite or building the web app. The default preview UUID is 00000000-0000-4000-8000-000000000001. A migration creates no identities, grants or clinic records. The API checks the signed-in account on every request. The public preview picker never grants access.

Serve /health/history, /care-team and /admin/people through the SPA entry point. Forward /api/v1, /me, /auth and the two health probes to FastAPI. Open /start to sign in. Staff without an admin grant cannot manage invitations.

All endpoints below use the prefix `/api/v1/clinics/{clinic_id}`. Mutations require the session CSRF header and matching Origin.

| Endpoint | Contract |
| --- | --- |
| GET /me/profile | Returns the patient's own display name, preferred language, version and condition timeline. An empty profile starts at version 0. |
| PATCH /me/profile | Send both editable fields and a quoted If-Match version. On 412 the UI fetches the current values, keeps the draft and requires another confirmation. |
| POST /me/conditions | Send a label and effective date with a UUID Idempotency-Key. Duplicate keys return 409. Self-reported entries are append-only. |
| GET /staff | Lists current clinic coaches and providers with active memberships, valid credentials, approved grants and a directory listing. Search runs in the browser. |
| GET or POST /admin/invitations | Admins can list or create seven-day invitations for coach, provider or research roles. Pending duplicate email addresses return 409. |
| DELETE /admin/invitations/{key} | Revokes an invitation. A replacement receives a new ID. No staff account or grant is created. |

Example profile body for If-Match `"0"`

```json
{"display_name":"Alex Demo","language":"English"}
```

This milestone excludes email delivery, invitation redemption, editing verified contact details, clinical record corrections. See [coaching](coaching.md) for coach requests.

## Checks and rollout

Run the [development checks](development.md). Backend scenarios use disposable PostgreSQL. Browser tests use synthetic API responses. To refresh the three screenshots run `GALLERY=1 npm test` in apps/web after the production build finishes.

Platform and care teams own revision 0004. Apply `uv run alembic upgrade head` and reapply `PYTHONPATH=apps/api uv run python infra/roles.py` using the isolated provisioning role before switching to the API login. Review RLS and database permissions together. Grant decisions and profile changes produce audit records. Events reference the audit ID and carry no profile or contact fields.

Stop the API and worker before a test rollback. On a disposable database only, `uv run alembic downgrade 0003` drops profiles, condition entries, listings and invitations. Deploy the matching previous API. Existing audit and outbox rows remain. When profile events exist, the migration retains their allowed event kinds to keep the ledger valid.
