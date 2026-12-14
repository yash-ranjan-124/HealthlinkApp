# PT06 - Visits and reminders

[Patient screen](../apps/web/src/visits/Visits.tsx) / [Booking service](../apps/api/healthlink/modules/visits/service.py) / [Reservation schema](../migrations/versions/0007_visits.py) / [Worker](../apps/worker/reminders.py)

## Try the calendar

Start [local Storybook](../README.md#try-the-demo) and open **People / Visits**. Select a time zone, choose a visit purpose, select a time and check the summary before confirming. Try moving the visit, keeping its original time or cancelling. The story resets on refresh. The race and duplicate checks run against PostgreSQL in the integration tests.

For the connected preview, use a synthetic patient with [clinic access](tenancy.md). Serve /visits through the web application and open **Visits** from /start. A provisioning operator must populate healthlink.visit_slot with clinic, slot UUID, staff UUID and two offset-aware instants. Slots are immutable after publication. No slots are inserted by the migration. The staff member needs an active membership, available listing, approved grant and credential valid through the end of the visit. Coaches also need an accepted assignment with this patient.

## Booking contract

Use the same clinic prefix, session, Origin and CSRF headers as the [people endpoints](people.md). Every mutation needs a new UUID Idempotency-Key. When the response is uncertain, retry the same request with the same key. Reusing the key with a different payload for the same operation returns 409.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /availability | Next 100 eligible slots, excluding busy patient and staff intervals |
| GET | /appointments | Current patient's upcoming confirmed visits |
| POST | /appointments | Reserve both resources and optionally queue a reminder |
| POST | /appointments/{id}/reschedule | Submit slot_id and current version. The purpose and reminder preference carry forward |
| POST | /appointments/{id}/cancel | Submit current version. Release both resources and remove the reminder |

Example booking with an invented slot identifier

```json
{"slot_id":"00000000-0000-4000-8000-000000000012","purpose":"Follow-up","notify":true}
```

PostgreSQL stores instants. The browser renders local dates and time zone abbreviations so two occurrences of a repeated hour are distinguishable. Half-open ranges allow adjacent visits. A GiST exclusion constraint prevents overlap for either resource within a clinic. The service uses a savepoint so a failed move can roll back the reservation changes and still record the denial. The client reloads the calendar before confirming whether the original visit remains. A stale version returns 412.

## Reminder simulation

Run the [worker command](readings.md#connected-walkthrough) periodically. An opted-in visit has one current reminder due 24 hours before its start. Short-notice bookings become due immediately. The worker locks due rows, checks the current visit version, cancellation, opt-in and patient membership and grant. A move replaces the reminder with a new delivery key.

The local channel records a synthetic receipt without sending any email or SMS. The same delivery key is checked before a retry. Connection errors and timeouts are retried with backoff. After three failed attempts the reminder enters review for manual reconciliation. Production delivery requires a verified channel, provider deduplication and an operational review queue. The demo does not run a background scheduler by itself.

## Verification and rollout

Use the [development guide](development.md) with a fresh disposable database. The concurrency test submits 100 requests from distinct patients to the same slot. Admission queues excess requests ahead of the synchronous database dependencies, with ten scheduling requests in flight per event loop. The expected result is one success, 99 conflicts, two reservation rows and one logical reminder.

Scheduling and platform own revision 0007. Use PostgreSQL with btree_gist available to the migration role. Upgrade, reapply infra/roles.py and deploy the worker and API together. Stop both before downgrading to 0006 on disposable data. Rollback removes slots, visits, reservations, retry keys and reminder receipts. It retains audit and outbox history and the shared database extension.
