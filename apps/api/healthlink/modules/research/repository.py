from uuid import uuid4

from sqlalchemy import and_, column, func, select, table
from sqlalchemy.dialects.postgresql import insert

from ...platform.models import Delegation as D, Enrollment as E, StudyEvent, StudySite as S
from . import service


def sites(s, patient):
    query = select(S, E).where(S.clinic_id == s.clinic)
    match = and_(S.clinic_id == E.clinic_id, S.site_id == E.site_id)
    if patient:
        return query.outerjoin(E, and_(match, E.patient == s.actor)).where(
            S.approved | E.enrollment_id.is_not(None))
    if "research" not in s.roles:
        s.deny()
    return query.join(E, match).join(D, and_(D.clinic_id == S.clinic_id, D.site_id == S.site_id,
        D.actor == s.actor, ~D.aggregate_only, D.expires > func.now()))


def list_sites(s, patient):
    result = []
    for site, row in s.db.execute(sites(s, patient).order_by(S.title, E.visit)):
        actions, reason = (service.options(site, row, patient, site.investigator == s.actor)
                           if row else ([], "Verify registry and site availability"))
        events = []
        if row and not patient and row.stage not in ("withdrawn", "discontinued"):
            events = s.db.scalars(select(StudyEvent).filter_by(
                clinic_id=s.clinic, enrollment_id=row.enrollment_id).order_by(StudyEvent.version.desc())).all()
        result.append(dict(site_id=site.site_id, registry=site.registry_id, title=site.title,
            sponsor=site.sponsor, site=site.site, contact=site.contact, eligibility=site.eligibility,
            phase=site.phase, conditions=site.conditions, status=site.status, synced=site.synced,
            source_date=site.source_date, protocol=site.protocol, available=service.available(site),
            enrollment_id=row.enrollment_id if row else None, version=row.version if row else 0,
            stage=row.stage if row else None, visit=row.visit if row else None, actions=actions,
            consent=bool(row and row.stage not in ("withdrawn","discontinued") and row.consent == site.protocol),
            authorized=bool(row and service.authorized(site, row)),
            criterion=row.criterion if row and row.reviewed == site.protocol else "unknown",
            reason=reason, events=events))
    return result


def interest(s, key):
    site = s.db.get(S, (s.clinic, key))
    if not site or not service.available(site):
        s.deny(409)
    added = s.db.scalar(insert(E).values(clinic_id=s.clinic, enrollment_id=uuid4(),
        site_id=key, patient=s.actor, stage="interest", version=1, criterion="unknown")
        .on_conflict_do_nothing().returning(E.enrollment_id))
    s.target = added or s.db.scalar(select(E.enrollment_id).filter_by(
        clinic_id=s.clinic, site_id=key, patient=s.actor))
    if not s.target:
        s.deny(409)
    return bool(added)


def transition(s, body):
    patient = body.action in ("withdraw", "authorize", "consent")
    if patient and "patient" not in s.roles:
        s.deny()
    pair = s.db.execute(sites(s, patient).where(E.enrollment_id == s.target)
                        .with_for_update(of=E)).first()
    if not pair:
        s.deny()
    site, row = pair
    if body.version != row.version or body.protocol != site.protocol:
        s.deny(409)
    allowed, _ = service.options(site, row, patient, site.investigator == s.actor)
    if body.action not in allowed:
        s.deny()
    if body.action == "schedule" and (not body.visit or body.visit <= service.now()):
        s.deny(422)
    service.apply(row, site, body)
    s.db.add(StudyEvent(clinic_id=s.clinic, enrollment_id=row.enrollment_id, version=row.version,
        actor=s.actor, action=body.action, evidence=body.evidence, created=service.now(),
        protocol=site.protocol, expires=row.expires if body.action == "authorize" else None,
        recipient=site.investigator if body.action in ("safety", "deviation") else None))


def totals(s):
    if "research" not in s.roles:
        s.deny()
    view = table("study_totals", column("site_id"), column("total"), schema="healthlink")
    return s.db.execute(select(view)).mappings().all()
