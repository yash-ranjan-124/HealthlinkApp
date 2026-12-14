"""Clinic-scoped lookups and atomic grant transitions."""
from uuid import UUID

from sqlalchemy import and_, column, exists, func, insert, literal, select, table, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from .models import Credential, Decision, Event, Grant, Membership, Organization, Principal


def runtime_allowed(db: Session):
    roles = table("pg_roles", column("rolname"), column("rolsuper"), column("rolbypassrls"))
    user = func.current_user()
    return db.scalar(select(func.pg_has_role(user, func.to_regrole("hl_api"), "USAGE")).where(
        roles.c.rolname == user, roles.c.rolsuper.is_(False), roles.c.rolbypassrls.is_(False)
    ))


def bind_context(db: Session, **settings):
    db.execute(select(*(func.set_config("hl." + k, str(v), True) for k, v in settings.items())))


def principal(db: Session, issuer: str, subject: str):
    return db.execute(select(Principal.actor, Principal.active).where(
        Principal.issuer == issuer, Principal.subject == subject
    )).first()


def active_roles(db: Session, clinic: UUID, actor: UUID, staff: bool):
    valid_credential = exists().where(
        Credential.clinic_id == Grant.clinic_id, Credential.actor == Grant.actor,
        Credential.valid_until > func.now(),
    )
    eligible = and_(Grant.kind != "patient", valid_credential) if staff else Grant.kind == "patient"
    statement = (
        select(Grant.kind)
        .join(Membership, and_(Membership.clinic_id == Grant.clinic_id, Membership.actor == Grant.actor))
        .join(Organization, Organization.clinic_id == Grant.clinic_id)
        .where(Grant.clinic_id == clinic, Grant.actor == actor, Organization.active, Membership.active,
               Grant.revoked_at.is_(None), Grant.seeded | Grant.approved_by.is_not(None), eligible)
        .order_by(Grant.kind)
    )
    return list(db.scalars(statement))


def record(db: Session, *, request_id, clinic, actor, target, action, allowed, event):
    purpose = "access_management"
    if action.startswith("research."):
        purpose = "research"
    if action.startswith(("care.", "reading.", "review.", "visit.")):
        purpose = "care_coordination"
    elif action.startswith(("profile.", "condition.", "directory.")):
        purpose = "patient_self_service"
    db.execute(insert(Decision).values(
        request_id=request_id, clinic_id=clinic, actor=actor, reference=target,
        action=action, purpose=purpose, allowed=allowed,
    ))
    if event:
        db.execute(insert(Event).values(event_id=request_id, kind=event))


def propose(db, clinic, actor, role, admin):
    candidate = select(Membership.clinic_id, Membership.actor, literal(role), literal(admin)).where(
        Membership.clinic_id == clinic, Membership.actor == actor, Membership.active
    )
    statement = pg_insert(Grant).from_select(
        ["clinic_id", "actor", "kind", "proposed_by"], candidate
    ).on_conflict_do_nothing()
    return db.execute(statement.returning(Grant.actor)).scalar_one_or_none()


def _current(clinic, actor, role):
    return update(Grant).where(
        Grant.clinic_id == clinic, Grant.actor == actor, Grant.kind == role,
        Grant.revoked_at.is_(None),
    )


def approve(db, clinic, actor, role, admin):
    statement = _current(clinic, actor, role).where(
        Grant.proposed_by != admin, Grant.approved_by.is_(None)
    ).values(approved_by=admin)
    return db.scalar(statement.returning(Grant.actor))


def revoke(db, clinic, actor, role, admin):
    statement = _current(clinic, actor, role).values(revoked_at=func.now())
    return db.scalar(statement.returning(Grant.actor))
