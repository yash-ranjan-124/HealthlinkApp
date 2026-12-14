# Clinic access and delivery

[Access routes](../apps/api/healthlink/platform/access.py) / [Migration](../migrations/versions/0003_tenants.py) / [Worker](../apps/worker/deliver.py) / [Tests](../tests/test_access.py)

## Try the synthetic scenario

Use a fresh isolated PostgreSQL cluster. The setup below creates two cluster-wide NOLOGIN roles. Use a disposable administrator connection for migration and fixtures only. Do not use an existing shared cluster or reuse roles from another environment.

```bash
uv sync --locked
uv run alembic upgrade head
PYTHONPATH=apps/api uv run python infra/roles.py
uv run pytest -q tests/test_access.py
```

The tests create temporary identities and clinic records in the configured database. Run them on a fresh database without queued work. They use the administrator to seed synthetic records and switch to the restricted API and worker roles for the operations under test. The first two approved admins are fixture data. There is no public bootstrap endpoint.

## Request lifecycle

1. Start the API with DATABASE_URL pointing to a separate, non-owner login inheriting only hl_api. Use the [identity guide](identity.md) to configure the provider. The clinic routes reject superusers and roles with BYPASSRLS.
2. A session resolves to an issuer and subject. The API looks up that principal and binds the selected clinic and actor locally for one transaction. The clinic UUID identifies a requested scope. It grants no access.
3. Active organization, membership and approved grant are required. Staff need a staff session and current credential. The patient account class can only use a patient grant.
4. Each policy decision writes a restricted ledger entry including a request ID, actor if known, clinic, operation, purpose, target, timestamp and outcome. The API role has insert-only ledger privileges. Denials commit before the HTTP error. Invalid input rejected before policy evaluation and infrastructure failures are outside this ledger.
5. A grant change commits with its audit entry and outbox event. Events carry only a reference, type and delivery timestamps. Treat identifiers as sensitive.

## API example

Use a synthetic session through the same-origin application. Obtain the CSRF value from GET /me and keep it in memory. Send the configured Origin and X-CSRF-Token for changes. Never paste session values into a ticket.

| Method and path | Response |
| --- | --- |
| GET /api/v1/clinics/{clinic_id}/access | Own active role names only. No chart or roster access. |
| POST /api/v1/clinics/{clinic_id}/admin/grants | 204 on success. Admin access required. |

Example request body for an existing synthetic member

```json
{
  "actor": "917a67e0-bd13-48ce-986a-ec4a8cb8c5ea",
  "role": "coach",
  "operation": "propose"
}
```

A different admin submits the same actor and role with operation `approve`. The recipient cannot approve their own grant. An admin can `revoke` another member's grant. Revocation is terminal for this clinic, actor and role in this preview. Re-issuance, staff invitations, privileged reauthentication and approval UI are outside this change.

A missing session returns 401. A policy denial returns 403. An invalid state transition returns 409. Use the X-Request-ID response header for restricted review.

## Worker and rollback

Use a separate non-owner login inheriting only hl_worker. Set WORKER_DATABASE_URL in its process environment and run `PYTHONPATH=apps/api uv run python apps/worker/deliver.py` to drain up to 50 events. Concurrent consumers skip locked rows. A rollback releases the batch for a later invocation. A unique event ID prevents duplicate receipts on replay. This worker writes a local receipt only. External delivery, scheduling and a protected audit archive still need separate implementation.

Platform owns the migration and policies. Stop API and worker processes before rollback. On a disposable database only, `uv run alembic downgrade 0002` removes clinic data, grant history, audit records and pending events. Restore the matching API revision. The cluster roles remain. Reapply the role grants after recreating the tables.

Review [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and [transaction-local settings](https://www.postgresql.org/docs/current/sql-set.html) when extending these policies.
