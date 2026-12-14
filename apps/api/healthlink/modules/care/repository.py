from uuid import uuid4

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert

from ...platform.models import (
    CareRequest as Request, CoachSkill as Skill, ConditionEntry as Entry, Credential,
    Grant, Membership, PatientProfile as Profile, StaffListing as Listing,
)


def condition(db, clinic, patient, entry):
    return db.scalar(select(Entry.label).filter_by(clinic_id=clinic, actor=patient, entry_id=entry))


def eligible(clinic, label):
    return (select(Skill.coach, Skill.skill, Listing.display_name, Listing.available)
            .join_from(Skill, Membership)
            .join_from(Membership, Credential)
            .join_from(Membership, Listing)
            .join(Grant, and_(Grant.clinic_id == Skill.clinic_id, Grant.actor == Skill.coach))
            .where(Skill.clinic_id == clinic, Skill.approved, Membership.active,
                   func.lower(Skill.skill) == func.lower(label), Grant.kind == "coach",
                   Grant.revoked_at.is_(None), Grant.seeded | Grant.approved_by.is_not(None),
                   Credential.valid_until > func.now()))


def matches(db, clinic, label):
    return db.execute(eligible(clinic, label).order_by(Listing.display_name, Skill.coach)).mappings().all()


def available(db, clinic, coach, label):
    return db.scalar(eligible(clinic, label).where(
        Skill.coach == coach, Listing.available).with_only_columns(Skill.skill))


def submit(db, clinic, patient, coach, entry, skill):
    return db.scalar(insert(Request).values(
        clinic_id=clinic, request_id=uuid4(), patient=patient, coach=coach,
        condition_id=entry, skill=skill, status="pending",
    ).on_conflict_do_nothing().returning(Request.request_id))


def lock(db, clinic, key):
    return db.scalar(select(Request).filter_by(clinic_id=clinic, request_id=key).with_for_update())


def active_count(db, clinic, coach):
    # Serialize different requests competing for the same coach's last place.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"{clinic}/{coach}", 0))))
    return db.scalar(select(func.count()).select_from(Request).filter_by(
        clinic_id=clinic, coach=coach, status="accepted"))


def transition(db, row, status, reason):
    fields = dict(status=status, reason=reason)
    if status == "accepted":
        fields["accepted_at"] = func.now()
    if status == "ended":
        fields["ended_at"] = func.now()
    db.execute(update(Request).filter_by(clinic_id=row.clinic_id, request_id=row.request_id)
               .values(**fields))


def history(db, clinic, patient):
    return db.execute(select(Request.request_id, Request.status, Request.reason,
                             Request.skill, Listing.display_name)
                      .join(Listing, and_(Listing.clinic_id == Request.clinic_id,
                                          Listing.actor == Request.coach))
                      .where(Request.clinic_id == clinic, Request.patient == patient)
                      .order_by(Request.created_at.desc(), Request.request_id)).mappings().all()


def queue(db, clinic, coach, status, after, limit):
    query = (select(Request.request_id, Request.status, Request.created_at, Profile.display_name)
             .outerjoin(Profile, and_(Request.status == "accepted", Profile.actor == Request.patient,
                                      Profile.clinic_id == Request.clinic_id))
             .where(Request.clinic_id == clinic, Request.coach == coach, Request.status == status))
    if after:
        query = query.where(Request.request_id > after)
    return db.execute(query.order_by(Request.request_id).limit(limit)).mappings().all()


def chart(db, clinic, coach, key):
    return db.execute(select(Profile.display_name, Profile.language, Entry.label, Entry.effective, Entry.source)
        .select_from(Request).join(Entry)
        .outerjoin(Profile, and_(Profile.actor == Request.patient, Profile.clinic_id == Request.clinic_id))
        .where(Request.clinic_id == clinic, Request.coach == coach,
               Request.request_id == key, Request.status == "accepted")).mappings().first()
