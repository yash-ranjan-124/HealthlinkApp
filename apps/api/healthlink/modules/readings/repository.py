from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from ...platform.models import CareRequest, Observation as O, PatientProfile, ReviewTask as T


def current():
    later = aliased(O)
    return ~select(later.reading_id).where(
        later.clinic_id == O.clinic_id, later.patient == O.patient,
        later.replaces == O.reading_id).exists()


def timeline(db, clinic, patient, days):
    return db.scalars(select(O).filter_by(clinic_id=clinic, patient=patient)
                      .where(current(), O.observed_at >= func.now() - timedelta(days=days))
                      .order_by(O.observed_at.desc(), O.reading_id)).all()


def active(db, clinic, patient, assignment):
    return db.scalar(select(CareRequest.request_id).filter_by(
        clinic_id=clinic, patient=patient, request_id=assignment, status="accepted"
    ).with_for_update())


def get(db, clinic, patient, key):
    return db.get(O, (clinic, patient, key))


def append(db, clinic, patient, key, event, fields):
    return db.scalar(insert(O).values(
        clinic_id=clinic, patient=patient, reading_id=key, event_id=event, **fields
    ).on_conflict_do_nothing().returning(O.reading_id))


def assigned(clinic, coach):
    return (T.event_id == O.event_id, O.clinic_id == clinic,
            CareRequest.clinic_id == clinic, CareRequest.request_id == O.assignment,
            CareRequest.patient == O.patient, CareRequest.coach == coach,
            CareRequest.status == "accepted", current())


def alerts(db, clinic, coach):
    statement = (select(T.event_id, O.assignment, PatientProfile.display_name,
                        O.metric, O.value, O.unit, O.source, O.observed_at, T.rule, T.due_at,
                        ((T.acknowledged_at.is_(None)) & (T.due_at <= func.now())).label("overdue"),
                        T.acknowledged_at, T.resolved_at, T.outcome)
                 .select_from(T).join(O, T.event_id == O.event_id)
                 .join(CareRequest, (CareRequest.request_id == O.assignment) &
                       (CareRequest.clinic_id == O.clinic_id))
                 .outerjoin(PatientProfile, (PatientProfile.clinic_id == O.clinic_id) &
                            (PatientProfile.actor == O.patient))
                 .where(*assigned(clinic, coach))
                 .order_by(T.resolved_at.is_not(None), T.due_at, T.event_id))
    return db.execute(statement).mappings().all()


def decide(db, clinic, coach, event, outcome):
    # Serialize with assignment termination and corrections before rechecking eligibility.
    assignment = db.scalar(select(CareRequest.request_id).where(*assigned(clinic, coach),
        T.event_id == event).with_for_update(of=CareRequest))
    if not assignment:
        return False
    query = update(T).where(*assigned(clinic, coach), T.event_id == event, T.resolved_at.is_(None))
    if outcome:
        query = query.where(T.owner == coach).values(resolved_at=func.now(), outcome=outcome)
    else:
        query = query.where(T.acknowledged_at.is_(None)).values(owner=coach, acknowledged_at=func.now())
    return db.scalar(query.returning(T.event_id).execution_options(synchronize_session=False))
