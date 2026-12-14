# Assisted review pilot

[Patient sharing](screens/review-share.png) / [Provider review](screens/assisted-review.png) / [Rules](../apps/api/healthlink/modules/assist/language.py) / [Evaluation](../tests/assist_eval.py)

This synthetic, local demonstration helps a reviewer compare readings and prepare a response. The draft generator uses deterministic extraction, a small vocabulary and three exact Romanized Hindi translations. It makes no network calls. It cannot identify urgent cases reliably, predict risk, sign orders, send messages, enroll patients or apply treatment changes.

## Try AI01

1. Use the [isolated setup](tenancy.md), upgrade to 0012 and reapply infra/roles.py. Start the API with `HEALTHLINK_ASSIST=synthetic` to enable drafting. All other values leave drafting off.
2. Use a synthetic patient with an approved [care plan](care-workflows.md). Add two readings. Open **Request a review** and check the provider. Enter ?Meri appointment kab hai?? and select **Share for 24 hours**. This grants the named provider a rolling 30-UTC-day window of readings, including new readings, and access to the submitted message and selected plan status.
3. Open **Review requests** as the assigned provider. Pick a patient, compare 7 and 30 days, and check dates and units. The first and latest uncorrected values define the change. Empty days count calendar dates without an observation for that metric. An unreported occurrence is never converted to a skipped dose. The most recent review time covers this sharing period.
4. Select **Generate cited draft**. With no supported reading, continue manually. Follow the source links and compare the original message with any suggested translation. The latest approved, in-date general resource is shown as context when available. It is not a patient-specific recommendation. The goal repeats the approved plan.
5. Edit the internal reply or record a review note. Approve or reject. The server records reviewer, model version, evidence snapshot, edit, decision and timestamps. The final note is human-authored. Approval does not publish the draft. Evidence changes require a fresh draft. Revocation ends new access and hides earlier drafts from the application. Records remain in storage.

## Verification and limits

Run `PYTHONPATH=apps/api uv run python tests/assist_eval.py`. On the 11 hand-written fixtures, extractive-en-hi-v1 matched 6/6 English and 4/5 Romanized Hindi category labels. Always choosing manual review matched 4/11. The phrase ?Kal mil sakte hain?? fell back to manual review. All three flagged examples had no reply suggestion. This small regression check does not establish clinical accuracy, translation quality or urgent-message recall.

Run `uv run pytest tests/test_access.py -k "assist or local_nlp"` for access isolation, missing evidence, replay, evidence changes, the kill switch and revocation. To disable drafting, remove HEALTHLINK_ASSIST and restart every API process. Confirm generation and approval fail while manual review remains available. Existing clinical rules are independent.

Platform owns the schema. Stop services before downgrading a disposable database to 0011. This removes shares and draft history. Preserve required records separately before any non-demo rollout. Restrict access to evidence snapshots and treat them as sensitive.

The clinical lead must still approve datasets, thresholds and sample sizes. Measure omissions, review time and language coverage in a blinded evaluation, then run an approved shadow comparison and drift monitoring before considering rollout. No trained predictive model, external model, autonomous triage or personalized treatment generation is enabled.
