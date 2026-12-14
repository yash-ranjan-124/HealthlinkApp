# Product and clinic operations

[Patient learning](screens/learn.png) / [Survey](screens/survey.png) / [Encounters](screens/encounter.png) / [Overview](screens/operations.png) / [Privacy](screens/privacy.png)

## Follow the synthetic journey

1. **Patient / Learn (PT09)** shows approved education in its publication window. The trusted content operator provisions versioned resources as separate rows. Each revision needs a new UUID, source, language, review timestamp and expiry. Leave reviewed null until approved. Leave tag null for general education. A patient can opt in to exact matches against condition labels. Trial listings remain disabled.
2. **Patient / Surveys and feedback (PT10)** offers a one-question scheduling survey. Review the answer before confirming. Version 1 accepts one response per clinic and patient. Repeating the same response returns its original receipt. Feedback and privacy requests go to separate queues. Keep a copy of the confirmation ID. Retry in the same mounted form to reuse the submission key.
3. **Provider / Encounters (DR02)** lists active, approved plans assigned to the signed-in provider. Save notes, outcomes, referrals, feedback and an order draft together. Reopen the screen if another editor saved first. Each plan holds one editable encounter. This demo has no prescription partner, signing or external delivery.
4. **Admin / Clinic overview (AD02)** shows a database-backed API snapshot, the oldest pending event, recent audit outcomes and the current active membership count. The 7/30-day window filters audit activity and the report list. Counts include staff and patients. Fewer than five members hides the count on screen and in CSV. This demo threshold requires privacy review before deployment. Reports are synchronous, scoped to their creator and downloadable for 15 minutes with a fresh admin check. Survey availability changes require the current settings version.
5. **Admin / Privacy cases (AD03)** requires an explicit privacy reviewer grant in addition to admin access. A reviewer claims a request with evidence, then resolves or escalates it. An escalated request can be claimed again. The seven-day target is an illustrative internal service target. Each transition retains its owner, evidence and time. The feedback queue uses an independent grant. Neither permission is available through self-service.

## Rehearse a deployment

Platform owns migrations and runtime grants. Use [the disposable cluster setup](tenancy.md) with synthetic data only. Upgrade to 0010 and apply infra/roles.py. The operator provisions healthlink.reviewer rows for specific clinic memberships. Both permissions default off. See test_operations in tests/test_access.py for synthetic records and role examples.

Run the API suite, then rehearse rollback on a disposable copy. Stop services and downgrade to 0009. This drops resources, feed choices, responses, privacy records, encounters, settings and report snapshots. It preserves existing audit and outbox history. Upgrade again, reapply grants and run the suite again. Reconcile synthetic fixtures before reopening. The fresh-schema path imports no legacy records.

## Before a real rollout

No production approval is implied. Require clinical review, independent security testing, privacy review, accessibility testing with assistive technology, backup restoration evidence and operational sign-off. The demo has no automated escalation notifications, clinical publishing console or protected legacy transfer. Never load live records into the sample environment.
