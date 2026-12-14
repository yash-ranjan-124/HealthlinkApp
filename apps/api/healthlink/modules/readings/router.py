from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header

from ...platform.access import Scope, authorize
from . import repository, service
from .schemas import Alert, Measurement, Reading, Resolution

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


@router.post("/patients/me/observations", status_code=201)
def record(body: Measurement, idempotency_key: UUID = Header(),
           scope: Scope = Depends(authorize("reading.save", patient=True))) -> UUID:
    return service.save(scope, idempotency_key, body)


@router.get("/patients/me/timeline")
def timeline(days: Literal["7", "30"] = "7",
             scope: Scope = Depends(authorize("reading.timeline", patient=True))) -> list[Reading]:
    rows = [Reading.model_validate(row) for row in repository.timeline(
        scope.db, scope.clinic, scope.actor, int(days))]
    scope.record(True)
    return rows


@router.get("/alerts")
def alerts(scope: Scope = Depends(authorize("review.list", coach=True))) -> list[Alert]:
    rows = repository.alerts(scope.db, scope.clinic, scope.actor)
    scope.record(True)
    return rows


@router.post("/alerts/{event}/acknowledge", status_code=204)
def acknowledge(event: UUID, scope: Scope = Depends(authorize("review.acknowledge", coach=True))):
    service.decide(scope, event)


@router.post("/alerts/{event}/resolve", status_code=204)
def resolve(event: UUID, body: Resolution, scope: Scope = Depends(authorize("review.resolve", coach=True))):
    service.decide(scope, event, body.outcome)
