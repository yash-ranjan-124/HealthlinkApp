from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert

from ...platform.models import (
    Adherence as A, CarePlan as P, CareRequest as R, FollowUp as F,
    Message, Observation as O, PatientProfile, PlanPreference, Seen, Visit, VisitSlot,
)
from ..readings.repository import current


def reviews(s):
    return s.db.execute(select(P.plan_id, P.patient_label, P.source, P.allergies, P.goal,
                               P.medication, P.due_at, P.version, P.may_sign).where(
        P.clinic_id == s.clinic, P.provider == s.actor, P.active, P.approved_at.is_(None)
    ).order_by(P.due_at)).mappings().all()


def approve(s, version, rationale):
    return s.db.scalar(update(P).where(
        P.clinic_id == s.clinic, P.plan_id == s.target, P.provider == s.actor, P.active,
        P.may_sign, P.version == version, P.approved_at.is_(None)
    ).values(approved_at=func.now(), rationale=rationale, version=P.version + 1).returning(P.plan_id))


def schedule(s, patient):
    return s.db.execute(select(P.plan_id, P.goal, P.medication, P.due_at, P.approved_at,
                               func.coalesce(A.result, "unreported").label("status")).outerjoin(
        A, and_(A.clinic_id == P.clinic_id, A.plan_id == P.plan_id)
    ).where(P.clinic_id == s.clinic, P.patient == patient, P.active,
            P.approved_at.is_not(None)).order_by(P.due_at)).mappings().all()


def report(s, result):
    key = s.db.scalar(select(P.plan_id).where(
        P.clinic_id == s.clinic, P.plan_id == s.target, P.patient == s.actor, P.active,
        P.approved_at.is_not(None), P.due_at <= func.now()))
    if not key:
        s.deny()
    added = s.db.scalar(insert(A).values(clinic_id=s.clinic, plan_id=key, result=result,
                        recorded_at=func.now()).on_conflict_do_nothing().returning(A.plan_id))
    if not added and s.db.get(A, (s.clinic, key)).result != result:
        s.deny(409)
    return bool(added)


def preference(s, muted):
    s.db.execute(insert(PlanPreference).values(clinic_id=s.clinic, patient=s.actor, muted=muted)
                 .on_conflict_do_update(index_elements=["clinic_id", "patient"], set_={"muted": muted}))


def muted(s):
    return bool(s.db.scalar(select(PlanPreference.muted).filter_by(clinic_id=s.clinic, patient=s.actor)))


def assignments(s):
    return s.db.execute(select(R.request_id, R.patient, PatientProfile.display_name).join(
        PatientProfile, and_(PatientProfile.clinic_id == R.clinic_id, PatientProfile.actor == R.patient)
    ).where(R.clinic_id == s.clinic, R.coach == s.actor, R.status == "accepted")).all()


def followups(s, assignment=None):
    query = select(F.note, F.due_at).join(R, and_(
        R.clinic_id == F.clinic_id, R.request_id == F.assignment
    )).where(F.clinic_id == s.clinic, R.status == "accepted")
    if assignment:
        query = query.where(R.coach == s.actor, F.assignment == assignment)
    else:
        query = query.where(R.patient == s.actor)
    return s.db.execute(query.order_by(F.due_at)).mappings().all()


def add_task(s, key, body):
    if not s.db.scalar(select(R.patient).where(
            R.clinic_id == s.clinic, R.request_id == s.target, R.coach == s.actor,
            R.status == "accepted").with_for_update()):
        s.deny()
    added = s.db.scalar(insert(F).values(clinic_id=s.clinic, task_id=key, **body.model_dump())
                        .on_conflict_do_nothing().returning(F.task_id))
    if not added:
        old = s.db.get(F, (s.clinic, key))
        if not old or (old.assignment, old.note, old.due_at) != (s.target, body.note, body.due_at):
            s.deny(409)
    return bool(added)


def mark_seen(s, position):
    if not s.db.scalar(select(Message.position).filter_by(
            clinic_id=s.clinic, thread=s.target, position=position)):
        s.deny()
    return s.db.scalar(insert(Seen).values(clinic_id=s.clinic, actor=s.actor, thread=s.target,
        position=position).on_conflict_do_update(index_elements=["clinic_id", "thread", "actor"],
        set_={"position": position}, where=Seen.position < position).returning(Seen.position))


def today(s):
    unread = s.db.scalar(select(func.count()).select_from(Message).outerjoin(Seen, and_(
        Seen.clinic_id == Message.clinic_id, Seen.thread == Message.thread, Seen.actor == s.actor
    )).where(Message.clinic_id == s.clinic, Message.sender != s.actor,
             Message.position > func.coalesce(Seen.position, 0)))
    visit = s.db.scalar(select(func.min(VisitSlot.starts)).join(Visit, and_(
        Visit.slot_id == VisitSlot.slot_id, Visit.clinic_id == VisitSlot.clinic_id
    )).where(Visit.clinic_id == s.clinic, Visit.patient == s.actor, ~Visit.cancelled,
             VisitSlot.starts >= func.now()))
    latest = s.db.execute(select(O.metric, O.value, O.unit, O.observed_at).where(
        O.clinic_id == s.clinic, O.patient == s.actor, current()
    ).order_by(O.observed_at.desc()).limit(1)).mappings().first()
    return dict(unread=unread, visit=visit, latest=latest, tasks=followups(s))
