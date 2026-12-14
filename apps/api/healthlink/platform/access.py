"""All authorization, audit and grant mutations share one database transaction."""
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from . import grants, sessions
from .browser import SESSION, digest, valid_csrf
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
    auth_time: int | None = None

    def record(self, allowed, event=None):
        grants.record(self.db, request_id=self.request_id, clinic=self.clinic,
                      actor=self.actor, target=self.target, action=self.action,
                      allowed=allowed, event=event)
        self.db.commit()

    def deny(self, status=403):
        self.record(False)
        raise HTTPException(status, "Access unavailable", headers={"X-Request-ID": str(self.request_id)})


def authorize(action, admin=False, patient=False, coach=False):
    def policy(clinic_id: UUID, request: Request, response: Response,
               config: Provider = Depends(provider), db: Session = Depends(session)):
        if not grants.runtime_allowed(db):
            raise HTTPException(503, "Runtime role unavailable")
        sid = request.cookies.get(SESSION, "")
        identity = sessions.touch(db, digest(sid), config.issuer)
        scope = Scope(db, clinic_id, None, [], uuid4(), action, clinic_id)
        response.headers["X-Request-ID"] = str(scope.request_id)
        grants.bind_context(db, clinic=clinic_id)
        if not identity:
            scope.deny(401)
        grants.bind_context(db, issuer=config.issuer, subject=identity.subject)
        principal = grants.principal(db, config.issuer, identity.subject)
        if not principal:
            scope.deny()
        scope.actor = principal.actor
        scope.auth_time = identity.auth_time
        grants.bind_context(db, actor=scope.actor)
        if not principal.active:
            scope.deny()
        scope.roles = grants.active_roles(db, clinic_id, scope.actor, identity.staff)
        if (not scope.roles or (coach and "coach" not in scope.roles) or (admin and "admin" not in scope.roles)
                or (patient and "patient" not in scope.roles)):
            scope.deny()
        if request.method != "GET" and not valid_csrf(request, config.origin, sid):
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


TRANSITIONS = {
    "propose": (grants.propose, "grant.proposed"),
    "approve": (grants.approve, "grant.approved"),
    "revoke": (grants.revoke, "grant.revoked"),
}


@router.post("/clinics/{clinic_id}/admin/grants", status_code=204)
def change_grant(change: Change, scope: Scope = Depends(authorize("grant.change", admin=True))):
    scope.target = change.actor
    scope.action = f"grant.{change.operation}.{change.role}"
    if change.actor == scope.actor:
        scope.deny()
    transition, event = TRANSITIONS[change.operation]
    if transition(scope.db, scope.clinic, change.actor, change.role, scope.actor) is None:
        scope.deny(409)
    scope.record(True, event)
