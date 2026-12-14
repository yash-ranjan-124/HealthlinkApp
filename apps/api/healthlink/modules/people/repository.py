from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ...platform.models import (
    ConditionEntry, Credential, Grant, Invitation, Membership, PatientProfile, StaffListing,
)


def profile(db, clinic, actor):
    row = db.get(PatientProfile, (clinic, actor))
    entries = db.scalars(select(ConditionEntry).filter_by(clinic_id=clinic, actor=actor)
                         .order_by(ConditionEntry.effective.desc(), ConditionEntry.entry_id))
    return dict(display_name=row.display_name if row else "", language=row.language if row else "",
                version=row.version if row else 0, conditions=list(entries))


def save(db, clinic, actor, version, fields):
    if version == 0:
        statement = pg_insert(PatientProfile).values(
            clinic_id=clinic, actor=actor, version=1, **fields
        ).on_conflict_do_nothing()
    else:
        statement = update(PatientProfile).filter_by(
            clinic_id=clinic, actor=actor, version=version
        ).values(version=version + 1, **fields)
    return db.scalar(statement.returning(PatientProfile.version))


def append(db, clinic, actor, entry, fields):
    return db.scalar(pg_insert(ConditionEntry).values(
        clinic_id=clinic, actor=actor, entry_id=entry, **fields
    ).on_conflict_do_nothing().returning(ConditionEntry.entry_id))


def directory(db, clinic):
    listing = StaffListing
    query = (select(listing.actor, listing.display_name, listing.specialty, listing.available, Grant.kind)
             .join_from(listing, Membership)
             .join_from(Membership, Credential)
             .join(Grant, (Grant.clinic_id == listing.clinic_id) & (Grant.actor == listing.actor))
             .where(listing.clinic_id == clinic, Membership.active, Credential.valid_until > func.now(),
                    Grant.kind.in_(["coach", "provider"]), Grant.revoked_at.is_(None),
                    Grant.seeded | Grant.approved_by.is_not(None))
             .order_by(listing.display_name, listing.actor))
    return db.execute(query).mappings().all()


def invitations(db, clinic):
    return db.scalars(select(Invitation).filter_by(clinic_id=clinic)
                      .order_by(Invitation.expires_at.desc())).all()


def invite(db, clinic, actor, email, kind):
    proposed = pg_insert(Invitation).values(
        clinic_id=clinic, actor=actor, invite_id=uuid4(), email=email.lower(), kind=kind,
        expires_at=func.now() + timedelta(days=7), revoked=False)
    return db.scalar(proposed.on_conflict_do_update(
        index_elements=[Invitation.clinic_id, Invitation.email],
        set_={key: proposed.excluded[key] for key in ("actor", "invite_id", "kind", "expires_at", "revoked")},
        where=Invitation.revoked | (Invitation.expires_at <= func.now())
    ).returning(Invitation.invite_id))


def revoke(db, clinic, key):
    return db.scalar(update(Invitation).filter_by(clinic_id=clinic, invite_id=key, revoked=False)
                     .values(revoked=True).returning(Invitation.invite_id))
