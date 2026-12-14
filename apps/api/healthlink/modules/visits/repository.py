from datetime import timedelta
from uuid import uuid4

from sqlalchemy import and_, delete, exists, func, insert, select

from ...platform.models import (
    CareRequest, Credential, Grant, Membership, Reminder, Reservation, StaffListing,
    Visit, VisitCommand, VisitSlot as Slot,
)


def eligible(clinic, patient):
    assignment = exists().where(
        CareRequest.clinic_id == clinic, CareRequest.coach == Slot.staff,
        CareRequest.patient == patient, CareRequest.status == "accepted")
    return (select(Slot.slot_id, Slot.staff, Slot.starts, Slot.ends, StaffListing.display_name)
            .join_from(Slot, Membership).join_from(Membership, StaffListing)
            .join_from(Membership, Credential)
            .join(Grant, and_(Grant.clinic_id == Slot.clinic_id, Grant.actor == Slot.staff))
            .where(Slot.clinic_id == clinic, Slot.starts > func.now(), Slot.staff != patient,
                   Membership.active, StaffListing.available, Credential.valid_until >= Slot.ends,
                   Grant.revoked_at.is_(None), Grant.seeded | Grant.approved_by.is_not(None),
                   (Grant.kind == "provider") | ((Grant.kind == "coach") & assignment)))


def availability(db, clinic, patient):
    busy = exists().where(
        Reservation.clinic_id == clinic,
        (Reservation.resource == Slot.staff) | (Reservation.resource == patient),
        Reservation.starts < Slot.ends, Reservation.ends > Slot.starts)
    return db.execute(eligible(clinic, patient).where(~busy).distinct()
                      .order_by(Slot.starts, Slot.slot_id).limit(100)).mappings().all()


def calendar(db, clinic, patient):
    return db.execute(select(Visit.visit_id, Visit.slot_id, Visit.version, Visit.purpose, Visit.notify,
                             Slot.starts, Slot.ends, StaffListing.display_name)
                      .join_from(Visit, Slot)
                      .join(StaffListing, and_(StaffListing.clinic_id == Slot.clinic_id,
                                               StaffListing.actor == Slot.staff))
                      .where(Visit.clinic_id == clinic, Visit.patient == patient,
                             ~Visit.cancelled, Slot.starts > func.now())
                      .order_by(Slot.starts)).mappings().all()


def replay(db, clinic, patient, action, token):
    db.execute(select(func.pg_advisory_xact_lock(
        func.hashtextextended(f"{clinic}/{patient}/{action}/{token}", 0))))
    return db.get(VisitCommand, (clinic, patient, action, token))


def lock_visit(db, clinic, patient, key):
    return db.scalar(select(Visit).join(Slot).where(
        Visit.clinic_id == clinic, Visit.patient == patient, Visit.visit_id == key,
        Slot.starts > func.now()).with_for_update(of=Visit))


def release(db, clinic, visit):
    for model in (Reminder, Reservation):
        db.execute(delete(model).filter_by(clinic_id=clinic, visit_id=visit))


def reserve(db, visit, slot, delivery_key):
    for resource in sorted([visit.patient, slot.staff]):
        db.execute(insert(Reservation).values(
            clinic_id=visit.clinic_id, visit_id=visit.visit_id, resource=resource,
            starts=slot.starts, ends=slot.ends))
    if visit.notify:
        db.execute(insert(Reminder).values(
            clinic_id=visit.clinic_id, visit_id=visit.visit_id, version=visit.version,
            delivery_key=delivery_key, due=slot.starts - timedelta(hours=24), state="pending"))


def apply(db, clinic, patient, visit, slot, body, token, operation, fingerprint, event):
    if visit is None:
        visit = Visit(clinic_id=clinic, visit_id=uuid4(), patient=patient, slot_id=slot.slot_id,
                      version=1, purpose=body.purpose, notify=body.notify, cancelled=False)
        db.add(visit)
    else:
        release(db, clinic, visit.visit_id)
        visit.version += 1
        if slot is None:
            visit.cancelled = True
        else:
            visit.slot_id = slot.slot_id
    db.flush()
    if slot is not None:
        reserve(db, visit, slot, event)
    db.execute(insert(VisitCommand).values(
        clinic_id=clinic, patient=patient, operation=operation, token=token,
        fingerprint=fingerprint, visit_id=visit.visit_id, version=visit.version))
    return dict(visit_id=visit.visit_id, version=visit.version)


def find_slot(db, clinic, patient, key):
    return db.execute(eligible(clinic, patient).where(Slot.slot_id == key)).first()
