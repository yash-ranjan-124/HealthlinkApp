"""Scheduled reconciliation of an operator-approved allowlist, one public study per request."""
import hashlib
import json
import re
from datetime import UTC, datetime
from uuid import UUID

import httpx
from sqlalchemy import select

from healthlink.platform.db import engine
from healthlink.platform.grants import bind_context
from healthlink.platform.models import StudySite


def fetch(nct):
    response = httpx.get("https://clinicaltrials.gov/api/v2/studies/" + nct, timeout=15)
    response.raise_for_status()
    return response.json()["protocolSection"]


def reconcile(db, clinic, nct, read=fetch):
    if not re.fullmatch("NCT[0-9]{8}", nct):
        raise ValueError("Expected a public NCT identifier")
    bind_context(db, clinic=clinic)
    query = select(StudySite).filter_by(clinic_id=clinic, registry_id=nct)
    if not db.scalar(query):
        raise ValueError("No configured site")
    record = read(nct)
    identity = record["identificationModule"]
    if identity["nctId"] != nct:
        raise ValueError("Registry mismatch")
    status = record["statusModule"]
    fields = dict(title=identity["briefTitle"], status=status["overallStatus"],
                  sponsor=record["sponsorCollaboratorsModule"]["leadSponsor"]["name"],
                  conditions=", ".join(record["conditionsModule"]["conditions"]),
                  phase=", ".join(record.get("designModule", {}).get("phases", [])) or "Unspecified",
                  eligibility=record["eligibilityModule"]["eligibilityCriteria"],
                  source_date=status["lastUpdatePostDateStruct"]["date"])
    digest = hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    for site in db.scalars(query.with_for_update().execution_options(populate_existing=True)):
        if site.fingerprint != digest:
            # Registry data cannot grant local approval or reopen recruitment.
            if site.eligibility != fields["eligibility"]:
                site.approved = False
                site.recruiting = False
            for key, value in fields.items():
                setattr(site, key, value)
            site.fingerprint = digest
        site.synced = datetime.now(UTC)


if __name__ == "__main__":
    import sys
    from sqlalchemy.orm import Session

    with Session(engine()) as session, session.begin():
        reconcile(session, UUID(sys.argv[1]), sys.argv[2])
