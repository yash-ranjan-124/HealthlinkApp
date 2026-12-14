# A synthetic care cycle

[Today](screens/today-care.png) / [Plan](screens/care-plan.png) / [Coach](screens/coach-plans.png) / [Provider](screens/provider-review.png)

## Run the scenario

Use a disposable PostgreSQL cluster and [test roles](tenancy.md). Upgrade to 0009 and reapply infra/roles.py. Run `uv run pytest -q tests/test_access.py -k care_workflows` for a reproducible patient, provider and coach journey. The test provisions a synthetic proposal and MFA session timestamps. Browser tests use separate simulated HTTP responses.

1. In a connected sandbox a trusted operator must first provision a care_plan row. The [fixture](../tests/test_access.py) shows the fields. Each row represents one scheduled occurrence, an explicit patient-provider relationship, a source snapshot and a separate signing grant. Use synthetic labels only. Revoke access by disabling the row. Increment the version for every draft change. Never modify approved clinical content.
2. Sign in with an MFA-enabled provider account. The identity provider must include auth_time in the signed ID token. Open **Plan review** within two minutes of authentication. Check patient identity, allergies, source and proposed change. Record a rationale before approval. A stale version requires reloading. The assigned provider, approval time, rationale and audit entry capture the decision.
3. As the patient, open **Today**. The reminder count reflects due, unreported occurrences at load time. Muting hides the in-app reminder only. Open **Care plan** to record a due occurrence once. An identical repeat has no further effect. A conflicting report is rejected. Unreported does not mean skipped.
4. An assigned coach can view the approved schedule and add a dated patient-visible note under **Patient follow-ups**. Review alerts and chart history separately via the linked screens. Ending the assignment removes access and hides its notes. A follow-up is a dated note with no completion workflow.
5. Open **Inbox** to advance the read cursor. It only advances after message retrieval. A failed read receipt may leave an inflated count until the next successful load. Refresh Today for the latest count.

## Scope and rollout

This is a synthetic pilot. It does not issue prescriptions, verify allergy data, generate recurring schedules or send medication notifications outside Today. The core release still needs clinical escalation drills, operational review and independent security and privacy checks. Stop the app before downgrading a disposable database to 0008. This deletes plans, reports, notes, preferences, cursors and session authentication timestamps.

## Consolidated review sequence

| Batch | Scope | Evidence still required outside code review |
| --- | --- | --- |
| 1 / P3 | Today, care plans, adherence, provider review and follow-ups | Synthetic pilot and clinical escalation rehearsal |
| 2 / P4 | Provider outcomes, feedback, education, feed, surveys, admin, reporting, privacy and migration tooling | Clinical UAT, restore drill, compliance and security approvals |
| 3 / P5 | Study registry, sites, delegation, consent, enrollment, visits and exports | Site separation, reconciliation and research approval |
| 4 / P6 | Trends, evaluated summaries, NLP and human review | Approved evaluation data, shadow comparison, kill-switch exercise and clinical sign-off |

Predictive validation depends on the dataset. Each batch gets a separate feature branch and owner review.
