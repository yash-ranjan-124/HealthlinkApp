"""All authorization, audit and grant mutations share one database transaction."""
import secrets
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.orm import Session

from .browser import SESSION, digest
from .db import session
from .identity import Provider, provider

router = APIRouter(prefix="/api/v1")
Role = Literal["patient", "coach", "provider", "admin", "research"]


@dataclass
class Scope:
    db: Session
    clinic: UUID
    actor: UUID | None
    roles: list[str]
    request_id: UUID
    action: str
    target: UUID

    def record(self, allowed, event=None):
        self.db.execute(text("""
            INSERT INTO healthlink.audit_event
                (request_id, clinic_id, actor, reference, action, purpose, allowed)
            VALUES (:id, :clinic, :actor, :target, :action, 'access_management', :allowed)
        """), dict(id=self.request_id, clinic=self.clinic, actor=self.actor,
                   target=self.target, action=self.action, allowed=allowed))
        if event:
            self.db.execute(text("""
                INSERT INTO healthlink.outbox(event_id, kind) VALUES (:id, :event)
            """), dict(id=self.request_id, event=event))
        self.db.commit()

    def deny(self, status=403):
        self.record(False)
        raise HTTPException(status, "Access unavailable", headers={"X-Request-ID": str(self.request_id)})


def authorize(action, admin=False):
    def policy(clinic_id: UUID, request: Request, response: Response,
               config: Provider = Depends(provider), db: Session = Depends(session)):
        if not db.scalar(text("""
            SELECT NOT rolsuper AND NOT rolbypassrls AND pg_has_role(current_user,to_regrole('hl_api'),'USAGE')
            FROM pg_roles WHERE rolname=current_user
        """)):
            raise HTTPException(503, "Runtime role unavailable")
        sid = request.cookies.get(SESSION, "")
        identity = db.execute(text("""
            UPDATE healthlink.browser_session SET touched_at=now()
            WHERE digest=:digest AND issuer=:issuer AND expires_at > now()
              AND touched_at > now() - interval '2 minutes'
            RETURNING subject, staff
        """), dict(digest=digest(sid), issuer=config.issuer)).first()
        scope = Scope(db, clinic_id, None, [], uuid4(), action, clinic_id)
        response.headers["X-Request-ID"] = str(scope.request_id)
        db.execute(text("SELECT set_config('hl.clinic', :clinic, true)"), {"clinic": str(clinic_id)})
        if not identity:
            scope.deny(401)
        db.execute(text("""
            SELECT set_config('hl.issuer', :issuer, true), set_config('hl.subject', :subject, true)
        """), dict(issuer=config.issuer, subject=identity.subject))
        principal = db.execute(text("""
            SELECT actor, active FROM healthlink.principal WHERE issuer=:issuer AND subject=:subject
        """), dict(issuer=config.issuer, subject=identity.subject)).first()
        if not principal:
            scope.deny()
        scope.actor = principal.actor
        db.execute(text("SELECT set_config('hl.actor', :actor, true)"), {"actor": str(scope.actor)})
        if not principal.active:
            scope.deny()
        scope.roles = list(db.scalars(text("""
            SELECT g.kind FROM healthlink.role_grant g
            JOIN healthlink.membership m USING (clinic_id, actor)
            JOIN healthlink.organization o USING (clinic_id)
            WHERE g.clinic_id=:clinic AND g.actor=:actor AND o.active AND m.active
              AND g.revoked_at IS NULL AND (g.seeded OR g.approved_by IS NOT NULL)
              AND ((NOT :staff AND g.kind='patient') OR
                (:staff AND g.kind <> 'patient' AND EXISTS (
                    SELECT 1 FROM healthlink.staff_credential c WHERE c.clinic_id=g.clinic_id
                    AND c.actor=g.actor AND c.valid_until > now())))
            ORDER BY g.kind
        """), dict(clinic=clinic_id, actor=scope.actor, staff=identity.staff)))
        if not scope.roles or (admin and "admin" not in scope.roles):
            scope.deny()
        if request.method != "GET":
            csrf = request.headers.get("x-csrf-token", "")
            if (request.headers.get("origin") != config.origin or not csrf.isascii()
                    or not secrets.compare_digest(csrf, digest("csrf:" + sid))):
                scope.deny()
        return scope
    return policy


class Access(BaseModel):
    roles: list[Role]


@router.get("/clinics/{clinic_id}/access")
def access(scope: Scope = Depends(authorize("access.read"))) -> Access:
    scope.record(True)
    return Access(roles=scope.roles)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: UUID
    role: Role
    operation: Literal["propose", "approve", "revoke"]


@router.post("/clinics/{clinic_id}/admin/grants", status_code=204)
def change_grant(change: Change, scope: Scope = Depends(authorize("grant.change", admin=True))):
    scope.target = change.actor
    scope.action = f"grant.{change.operation}.{change.role}"
    if change.actor == scope.actor:
        scope.deny()
    values = dict(clinic=scope.clinic, target=change.actor, role=change.role, admin=scope.actor)
    if change.operation == "propose":
        query = """
            INSERT INTO healthlink.role_grant(clinic_id, actor, kind, proposed_by)
            SELECT clinic_id, actor, :role, :admin FROM healthlink.membership
            WHERE clinic_id=:clinic AND actor=:target AND active
            ON CONFLICT DO NOTHING
        """
        event = "grant.proposed"
    elif change.operation == "approve":
        query = """
            UPDATE healthlink.role_grant SET approved_by=:admin
            WHERE clinic_id=:clinic AND actor=:target AND kind=:role
              AND proposed_by <> :admin AND approved_by IS NULL AND revoked_at IS NULL
        """
        event = "grant.approved"
    else:
        query = """
            UPDATE healthlink.role_grant SET revoked_at=now()
            WHERE clinic_id=:clinic AND actor=:target AND kind=:role AND revoked_at IS NULL
        """
        event = "grant.revoked"
    if scope.db.execute(text(query), values).rowcount != 1:
        scope.deny(409)
    scope.record(True, event)
