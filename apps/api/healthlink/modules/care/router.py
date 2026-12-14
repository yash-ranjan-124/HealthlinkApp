from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from ...platform.access import Scope, authorize
from . import repository as repo, service

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition_id: UUID


class Submission(Search):
    coach: UUID


class Match(BaseModel):
    coach: UUID
    display_name: str
    skill: str
    available: bool


class Decline(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["At capacity", "Schedule conflict", "Outside my scope"]


class Progress(BaseModel):
    request_id: UUID
    status: Literal["pending", "accepted", "withdrawn", "declined", "ended"]
    skill: str
    display_name: str
    reason: str | None


class QueueItem(BaseModel):
    request_id: UUID
    status: Literal["pending", "accepted"]
    created_at: datetime
    display_name: str | None


class Chart(BaseModel):
    display_name: str | None
    language: str | None
    label: str
    effective: date
    source: str


@router.post("/coach-search")
def search(body: Search, scope: Scope = Depends(authorize("care.search", patient=True))) -> list[Match]:
    label = repo.condition(scope.db, scope.clinic, scope.actor, body.condition_id)
    if not label:
        scope.deny()
    rows = repo.matches(scope.db, scope.clinic, label)
    scope.record(True)
    return rows


@router.post("/care-requests", status_code=201)
def submit(body: Submission, scope: Scope = Depends(authorize("care.request", patient=True))) -> UUID:
    return service.submit(scope, body)


@router.get("/care-requests")
def history(scope: Scope = Depends(authorize("care.history", patient=True))) -> list[Progress]:
    rows = repo.history(scope.db, scope.clinic, scope.actor)
    scope.record(True)
    return rows


@router.post("/care-requests/{key}/withdraw", status_code=204)
def withdraw(key: UUID, scope: Scope = Depends(authorize("care.withdraw", patient=True))):
    service.change(scope, key, "withdrawn")


@router.post("/care-requests/{key}/accept", status_code=204)
def accept(key: UUID, scope: Scope = Depends(authorize("care.accept", coach=True))):
    service.change(scope, key, "accepted")


@router.post("/care-requests/{key}/decline", status_code=204)
def decline(key: UUID, body: Decline, scope: Scope = Depends(authorize("care.decline", coach=True))):
    service.change(scope, key, "declined", body.reason)


@router.get("/assignments")
def queue(status: Literal["pending", "accepted"] = "accepted", after: UUID | None = None,
          limit: int = Query(25, ge=1, le=50),
          scope: Scope = Depends(authorize("care.roster", coach=True))) -> list[QueueItem]:
    rows = repo.queue(scope.db, scope.clinic, scope.actor, status, after, limit)
    scope.record(True)
    return rows


@router.get("/assignments/{key}/chart")
def chart(key: UUID, scope: Scope = Depends(authorize("care.chart", coach=True))) -> Chart:
    scope.target = key
    row = repo.chart(scope.db, scope.clinic, scope.actor, key)
    if not row:
        scope.deny()
    scope.record(True)
    return Chart.model_validate(row)


@router.post("/assignments/{key}/end", status_code=204)
def end(key: UUID, scope: Scope = Depends(authorize("care.end"))):
    service.change(scope, key, "ended")
