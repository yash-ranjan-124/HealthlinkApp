# Synthetic readings and review tasks

[Patient UI](../apps/web/src/readings/Readings.tsx) / [Coach UI](../apps/web/src/readings/Reviews.tsx) / [API](../apps/api/healthlink/modules/readings/router.py) / [Worker](../apps/worker/deliver.py)

> **Demo only.** No clinical thresholds or triage rules have been approved. The review-all policy exercises the workflow with invented readings. It does not interpret values, send notifications, guarantee monitoring or schedule a visit.

## Try the demo

Start [local Storybook](../README.md#try-the-demo) and open **People / Readings**. Select weight or pulse, record a synthetic value and compare the 7-day and 30-day views. Each point is a measurement. Blank periods have no recorded data. Exact values and times appear in the list below the plot.

Open **People / Reviews** to try acknowledging an overdue task. The task stays open until a separate resolution. These two demo stories use independent in-memory examples.

## Connected walkthrough

1. Follow the [assignment walkthrough](coaching.md). Use separate authenticated browser sessions for the patient and the assigned coach. Serve /health/readings and /coach/alerts through the SPA.
2. The patient opens **My readings** from /start. Private readings stay in their own timeline. To submit a reading for review, choose an accepted assignment in **Share with** before saving.
3. Run the [worker](../apps/worker/deliver.py) with WORKER_DATABASE_URL set to an isolated worker login permitted to assume hl_worker.

```bash
PYTHONPATH=apps/api uv run python apps/worker/deliver.py
```

4. Each invocation processes up to 50 events. For a shared reading the worker creates one review task per event ID with rule synthetic-review-all-v1. It never needs the reading value. The receipt, task and delivery update commit together. Repeat the command for additional batches.
5. The coach opens **Reading reviews** and refreshes. The demo marks unacknowledged tasks overdue 24 hours after event creation, evaluated on read. Acknowledging records ownership. The owner can then record Reviewed or Follow-up requested. This is a disposition only.
6. Correct the value on the patient screen. The new entry supersedes the original and preserves the measurement time, metric, source and sharing scope. Existing decisions remain in storage. The old task leaves the current view. Run the worker again to open the replacement task.
7. End the assignment. Subsequent review reads and actions no longer permit access to that assignment. Open tabs must refresh to see changes. Shared corrections currently require the original assignment to remain active.

## API contract

Use the [clinic prefix and CSRF requirements](people.md). The server derives patient identity from the session. No patient ID is supplied by the browser.

| Endpoint | Behavior |
| --- | --- |
| POST /patients/me/observations | UUID Idempotency-Key. A matching replay returns the existing ID. A changed payload with the same key or an already corrected revision returns 409. |
| GET /patients/me/timeline?days=7 | Use 7 or 30. Only current revisions appear. |
| GET /alerts | Active, assigned coaches only. Includes the recorded source, timestamps, rule and current review state. |
| POST /alerts/{event}/acknowledge | Claims an open review. Duplicate acknowledgement returns 409. |
| POST /alerts/{event}/resolve | Requires the owner and a supported outcome. |

Example private reading. Replace the example timestamp with a recent offset-aware time.

```json
{"metric":"weight","unit":"kg","value":68.2,"source":"manual","observed_at":"2026-12-14T08:00:00+05:30"}
```

The preview accepts positive finite numbers and pairs weight with kg and pulse with bpm. Sources are manual and device. Device is a provenance label only. Measurements older than 30 days or in the future are rejected. A correction supplies the original reading ID in replaces. A shared reading supplies the active assignment ID in assignment. The author is the authenticated patient.

## Rollout

Platform and care teams own migration 0006. Apply it before deploying the worker and API. Reapply the [isolated role provisioning](tenancy.md). Run the [development checks](development.md) with disposable data. Stop the worker and API before rollback. Downgrading to 0005 deletes all readings and tasks. Existing audit and outbox events remain. Restore the matching previous builds. Never use this rollback with real data.
