"""Pilot rules. No treatment records or third-party disclosures."""
from datetime import UTC, datetime, timedelta


def now():
    return datetime.now(UTC)


def available(site):
    return (site.approved and site.recruiting and site.status == "RECRUITING"
            and now() - timedelta(days=7) <= site.synced <= now())


def authorized(site, row):
    return row.authority_version == site.protocol and row.expires and row.expires > now()


def options(site, row, patient, investigator):
    if row.stage in ("withdrawn", "completed", "discontinued"):
        return [], "Closed"
    if patient:
        actions = ["withdraw"]
        if site.approved and not authorized(site, row):
            actions.append("authorize")
        if site.approved and row.consent != site.protocol:
            actions.append("consent")
        return actions, "Check the current protocol with the site before confirming."
    actions = ["discontinue"] if investigator else []
    if row.stage in ("enrolled", "active"):
        actions += ["safety", "deviation"]
    if not site.approved or not authorized(site, row):
        return actions, "Current research authorization required"
    if row.consent != site.protocol:
        return actions, "Re-consent required"
    if row.reviewed != site.protocol or row.criterion != "met":
        return actions + ["screen"], "Eligibility requires evidence"
    if row.stage == "interest":
        if not available(site):
            return actions, "Verify registry and site availability"
        if not investigator:
            return actions, "Investigator decision required"
        return actions + ["enroll"], "Ready for investigator decision"
    if row.stage == "enrolled":
        return actions + ["activate"], "Enrollment recorded"
    return actions + ["schedule", "complete"], "Active"


def apply(row, site, body):
    action = body.action
    if action == "authorize":
        row.authority_version = site.protocol
        row.expires = now() + timedelta(days=30)
    elif action == "consent":
        row.consent = site.protocol
    elif action == "screen":
        row.reviewed = site.protocol
        row.criterion = body.criterion
    elif action == "schedule":
        row.visit = body.visit
    elif action in ("withdraw", "discontinue", "complete"):
        row.stage = {"withdraw": "withdrawn", "discontinue": "discontinued", "complete": "completed"}[action]
        row.visit = None
        row.expires = now()
    elif action in ("activate", "enroll"):
        row.stage = "active" if action == "activate" else "enrolled"
    row.version += 1
