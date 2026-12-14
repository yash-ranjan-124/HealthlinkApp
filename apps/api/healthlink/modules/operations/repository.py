from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, column, func, select, table, update
from sqlalchemy.dialects.postgresql import insert

from ...platform.models import (
    CarePlan, CaseAction, ConditionEntry, Encounter, FeedChoice, Membership,
    ReportSnapshot, Resource, Reviewer, Setting, Submission,
)


def now():
    return datetime.now(UTC)


def feed(s):
    choice = s.db.get(FeedChoice, (s.clinic, s.actor))
    enabled = bool(choice and choice.personalized)
    tags = select(ConditionEntry.label).filter_by(clinic_id=s.clinic, actor=s.actor)
    audience = Resource.tag.is_(None)
    if enabled:
        audience |= Resource.tag.in_(tags)
    rows = s.db.scalars(select(Resource).where(
        Resource.clinic_id == s.clinic, audience, Resource.reviewed <= func.now(),
        Resource.expires > func.now()).order_by(Resource.reviewed.desc()))
    return dict(personalized=enabled, items=[
        dict(title=r.title, content=r.content, language=r.language, source=r.source,
             reviewed=r.reviewed, why="Condition match" if r.tag else "General education") for r in rows])


def choose(s, value):
    s.db.execute(insert(FeedChoice).values(clinic_id=s.clinic, actor=s.actor, personalized=value)
                 .on_conflict_do_update(index_elements=["clinic_id", "actor"], set_={"personalized": value}))


def setting(s):
    row = s.db.get(Setting, s.clinic)
    return dict(version=row.version if row else 0, survey_open=row.survey_open if row else True)


def configure(s, body):
    values = dict(version=body.version + 1, survey_open=body.survey_open)
    query = (update(Setting).where(Setting.clinic_id == s.clinic, Setting.version == body.version)
             if body.version else insert(Setting).values(clinic_id=s.clinic).on_conflict_do_nothing())
    if not s.db.scalar(query.values(**values).returning(Setting.version)):
        s.deny(409)


def submit(s, key, kind, answer):
    survey = kind == "survey-v1"
    s.target = key
    if not survey or setting(s)["survey_open"]:
        added = s.db.scalar(insert(Submission).values(
            clinic_id=s.clinic, receipt=key, actor=s.actor, kind=kind,
            answer=answer, created=now()).on_conflict_do_nothing().returning(Submission.receipt))
        if added:
            return key, "care.submitted"
    query = select(Submission).filter_by(clinic_id=s.clinic, actor=s.actor, kind=kind)
    previous = s.db.scalar(query if survey else query.where(Submission.receipt == key))
    if not previous or previous.answer != answer:
        s.deny(409)
    s.target = previous.receipt
    return previous.receipt, None


def queue(s, kind):
    reviewer = s.db.get(Reviewer, (s.clinic, s.actor))
    if not reviewer or not (reviewer.privacy if kind == "privacy" else reviewer.feedback):
        s.deny()
    return select(Submission).filter_by(clinic_id=s.clinic, kind=kind).order_by(Submission.created)


def history(s, key):
    return s.db.scalars(select(CaseAction).filter_by(
        clinic_id=s.clinic, receipt=key).order_by(CaseAction.version.desc())).all()


def cases(s):
    result = []
    for row in s.db.scalars(queue(s, "privacy")):
        actions = history(s, row.receipt)
        last = actions[0] if actions else None
        result.append(dict(receipt=row.receipt, answer=row.answer, due=row.created + timedelta(days=7),
                           version=len(actions), mine=bool(last and last.owner == s.actor),
                           state=last.state if last else "open", history=actions))
    return result


def decide(s, body):
    if not s.db.scalar(queue(s, "privacy").where(Submission.receipt == s.target)):
        s.deny()
    actions = history(s, s.target)
    if len(actions) != body.version:
        s.deny(409)
    previous = actions[0] if actions else None
    if body.state == "assigned":
        if previous and previous.state != "escalated":
            s.deny(409)
    elif not previous or previous.owner != s.actor or previous.state != "assigned":
        s.deny()
    if not s.db.scalar(insert(CaseAction).values(
            clinic_id=s.clinic, receipt=s.target, version=body.version + 1, owner=s.actor,
            state=body.state, evidence=body.evidence, created=now()
    ).on_conflict_do_nothing().returning(CaseAction.version)):
        s.deny(409)


def encounters(s):
    p, e = CarePlan, Encounter
    return s.db.execute(select(p.plan_id, p.patient_label, p.version.label("plan_version"),
        func.coalesce(e.version, 0).label("version"), e.note, e.outcome, e.referral, e.feedback, e.draft)
        .outerjoin(e, and_(p.clinic_id == e.clinic_id, p.plan_id == e.plan_id, e.provider == s.actor))
        .where(p.clinic_id == s.clinic, p.active, p.provider == s.actor, p.approved_at.is_not(None))
        .order_by(p.patient_label)).mappings().all()


def save_encounter(s, body):
    p = CarePlan
    if not s.db.scalar(select(p.plan_id).where(p.clinic_id == s.clinic, p.plan_id == body.plan_id,
            p.active, p.provider == s.actor, p.approved_at.is_not(None), p.version == body.plan_version)):
        s.deny(409)
    fields = body.model_dump(exclude={"plan_id", "plan_version", "version"})
    query = (update(Encounter).filter_by(clinic_id=s.clinic, plan_id=body.plan_id,
             provider=s.actor, version=body.version) if body.version else insert(Encounter).values(
             clinic_id=s.clinic, plan_id=body.plan_id, provider=s.actor).on_conflict_do_nothing())
    if not s.db.scalar(query.values(**fields, version=body.version + 1).returning(Encounter.version)):
        s.deny(409)


def cohort(s):
    count = s.db.scalar(select(func.count()).select_from(Membership).filter_by(clinic_id=s.clinic, active=True))
    return count if count >= 5 else None


def metrics(s, days):
    audit = table("audit_summary", column("action"), column("allowed"), column("occurred_at"), schema="healthlink")
    recent = s.db.execute(select(audit).where(audit.c.occurred_at >= now()-timedelta(days=days))
                          .order_by(audit.c.occurred_at.desc()).limit(10)).mappings().all()
    reports = s.db.scalars(select(ReportSnapshot).filter_by(clinic_id=s.clinic, actor=s.actor, days=days)
                           .order_by(ReportSnapshot.created.desc()).limit(10)).all()
    queue_age = table("queue_age", column("oldest"), schema="healthlink")
    oldest = s.db.scalar(select(queue_age.c.oldest))
    return dict(oldest=oldest, as_of=now(), cohort=cohort(s), settings=setting(s), recent=recent, reports=reports)


def snapshot(s, days):
    row = s.db.scalar(insert(ReportSnapshot).values(clinic_id=s.clinic, actor=s.actor,
        report_id=s.target, days=days, cohort=cohort(s), created=now()).on_conflict_do_nothing()
        .returning(ReportSnapshot.report_id))
    if not row:
        prior = s.db.get(ReportSnapshot, (s.clinic, s.target))
        if not prior or prior.days != days or prior.actor != s.actor:
            s.deny(409)
    return bool(row)


def download(s):
    row = s.db.get(ReportSnapshot, (s.clinic, s.target))
    if not row or row.actor != s.actor or row.created + timedelta(minutes=15) <= now():
        s.deny(404)
    return f"as_of,active_members_only\n{row.created.isoformat()},{row.cohort or 'suppressed'}\n"
