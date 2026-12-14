from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert

from ...platform.models import (
    Adherence, AssistedDraft as Draft, CarePlan as Plan, Observation as O,
    Resource, ReviewShare as Share, StaffListing,
)
from ..readings.repository import current


def now():
    return datetime.now(UTC)


def lock(s, plan_id):
    # Serialize sharing, revocation and review for one plan without granting provider write access.
    s.db.execute(select(func.pg_advisory_xact_lock(plan_id.int % (2**63 - 1))))


def choices(s):
    return s.db.execute(select(Plan.plan_id, Plan.provider, Plan.goal, StaffListing.display_name, Share.expires)
        .outerjoin(StaffListing, and_(StaffListing.clinic_id == Plan.clinic_id,
                                      StaffListing.actor == Plan.provider))
        .outerjoin(Share, and_(Share.clinic_id == Plan.clinic_id, Share.plan_id == Plan.plan_id))
        .where(Plan.clinic_id == s.clinic, Plan.patient == s.actor, Plan.active,
               Plan.approved_at.is_not(None))).mappings().all()


def share(s, message):
    lock(s, s.target)
    provider = s.db.scalar(select(Plan.provider).where(Plan.clinic_id == s.clinic, Plan.patient == s.actor,
            Plan.plan_id == s.target, Plan.active, Plan.approved_at.is_not(None)))
    if not provider:
        s.deny()
    fields = dict(provider=provider, message=message or "", expires=now() + timedelta(hours=24 if message else 0))
    s.db.execute(insert(Share).values(clinic_id=s.clinic, patient=s.actor, plan_id=s.target,
        revision=1, **fields).on_conflict_do_update(index_elements=["clinic_id", "plan_id"],
        set_=dict(revision=Share.revision + 1, **fields)))


def accessible(s):
    if "provider" not in s.roles:
        s.deny()
    return select(Plan, Share).join(Share, and_(Share.clinic_id == Plan.clinic_id,
        Share.plan_id == Plan.plan_id, Share.patient == Plan.patient, Share.provider == Plan.provider)).where(
        Plan.provider == s.actor, Plan.clinic_id == s.clinic, Plan.active,
        Plan.approved_at.is_not(None), Share.expires > func.clock_timestamp())


def queue(s):
    return s.db.execute(accessible(s).with_only_columns(
        Plan.plan_id, Plan.patient_label, Share.expires)).mappings().all()


def context(s, plan_id, days):
    lock(s, plan_id)
    pair = s.db.execute(accessible(s).where(Plan.plan_id == plan_id)).first()
    if not pair:
        s.deny()
    plan, permission = pair
    end = now()
    start = end.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    points = s.db.execute(select(O.reading_id, O.metric, O.unit, O.value, O.observed_at).where(
        O.clinic_id == s.clinic, O.patient == plan.patient, O.observed_at.between(start, end),
        current()).order_by(O.observed_at, O.reading_id)).mappings().all()
    resource = s.db.scalar(select(Resource).where(Resource.clinic_id == s.clinic,
        Resource.tag.is_(None), Resource.reviewed <= end, Resource.expires > end)
        .order_by(Resource.reviewed.desc(), Resource.resource_id).limit(1))
    report = s.db.get(Adherence, (s.clinic, plan_id))
    reviewed = s.db.scalar(select(func.max(Draft.reviewed)).where(Draft.clinic_id == s.clinic,
        Draft.provider == s.actor, Draft.plan_id == plan_id, Draft.revision == permission.revision))
    return dict(plan_id=plan_id, patient_label=plan.patient_label, revision=permission.revision,
        message=permission.message, days=days, start=start, points=points, goal=plan.goal,
        plan_version=plan.version, last_review=reviewed, due=plan.due_at,
        adherence=report.result if report else "unreported",
        education=dict(resource_id=resource.resource_id, title=resource.title, source=resource.source,
                       reviewed=resource.reviewed, content=resource.content) if resource else None)


def pending(s, plan_id, days):
    return s.db.scalar(select(Draft).filter_by(clinic_id=s.clinic, provider=s.actor,
        plan_id=plan_id, days=days, decision=None).order_by(Draft.created.desc()).limit(1))


def finish(s, draft, body):
    if not s.db.scalar(update(Draft).where(Draft.clinic_id == s.clinic, Draft.provider == s.actor,
            Draft.draft_id == draft.draft_id, Draft.decision.is_(None)).values(
            decision=body.decision, edit=body.edit, reviewed=func.clock_timestamp()).returning(Draft.draft_id)):
        s.deny(409)
