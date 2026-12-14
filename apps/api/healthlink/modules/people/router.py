from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response

from ...platform.access import Scope, authorize
from . import repository as repo
from .schemas import Condition, Edit, InvitationView, Invite, ProfileView, Staff

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


def snapshot(scope, response):
    data = repo.profile(scope.db, scope.clinic, scope.actor)
    result = ProfileView.model_validate(data, from_attributes=True)
    response.headers["ETag"] = f'"{result.version}"'
    return result


@router.get("/me/profile")
def read_profile(response: Response, scope: Scope = Depends(authorize("profile.read", patient=True))) -> ProfileView:
    result = snapshot(scope, response)
    scope.record(True)
    return result


@router.patch("/me/profile")
def edit_profile(body: Edit, response: Response, if_match: str = Header(pattern=r'^"[0-9]{1,9}"$'),
                 scope: Scope = Depends(authorize("profile.edit", patient=True))) -> ProfileView:
    version = int(if_match[1:-1])
    if repo.save(scope.db, scope.clinic, scope.actor, version, body.model_dump()) is None:
        scope.deny(412)
    result = snapshot(scope, response)
    scope.record(True, "profile.updated")
    return result


@router.post("/me/conditions", status_code=201)
def add_condition(body: Condition, response: Response, idempotency_key: UUID = Header(),
                  scope: Scope = Depends(authorize("condition.append", patient=True))) -> ProfileView:
    scope.target = idempotency_key
    if not repo.append(scope.db, scope.clinic, scope.actor, idempotency_key, body.model_dump()):
        scope.deny(409)
    result = snapshot(scope, response)
    scope.record(True, "condition.added")
    return result


@router.get("/staff")
def staff(scope: Scope = Depends(authorize("directory.list", patient=True))) -> list[Staff]:
    results = [Staff.model_validate(row) for row in repo.directory(scope.db, scope.clinic)]
    scope.record(True)
    return results


@router.get("/admin/invitations")
def invitations(scope: Scope = Depends(authorize("invitation.list", admin=True))) -> list[InvitationView]:
    results = [InvitationView.model_validate(row, from_attributes=True)
               for row in repo.invitations(scope.db, scope.clinic)]
    scope.record(True)
    return results


@router.post("/admin/invitations", status_code=201)
def invite(body: Invite, scope: Scope = Depends(authorize("invitation.create", admin=True))) -> UUID:
    key = repo.invite(scope.db, scope.clinic, scope.actor, body.email, body.kind)
    if not key:
        scope.deny(409)
    scope.target = key
    scope.record(True, "invitation.created")
    return key


@router.delete("/admin/invitations/{key}", status_code=204)
def revoke(key: UUID, scope: Scope = Depends(authorize("invitation.revoke", admin=True))):
    scope.target = key
    if not repo.revoke(scope.db, scope.clinic, key):
        scope.deny(404)
    scope.record(True, "invitation.revoked")
