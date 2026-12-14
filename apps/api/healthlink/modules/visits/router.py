import asyncio
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from . import repository, service


async def admission(request: Request):
    # Queue before sync dependencies can occupy the entire DB pool and thread pool.
    loop = asyncio.get_running_loop()
    if getattr(request.app.state, "visit_loop", None) is not loop:
        request.app.state.visit_loop = loop
        request.app.state.visit_capacity = asyncio.Semaphore(10)
    async with request.app.state.visit_capacity:
        yield


router = APIRouter(prefix="/api/v1/clinics/{clinic_id}", dependencies=[Depends(admission)])


class SlotView(BaseModel):
    slot_id: UUID
    display_name: str
    starts: datetime
    ends: datetime


class Booking(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=False)
    slot_id: UUID
    purpose: Literal["Follow-up", "Care planning"]
    notify: bool = Field(strict=True)


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(gt=0, strict=True)


class Move(Version):
    slot_id: UUID


class Confirmation(Version):
    visit_id: UUID


class VisitView(SlotView, Confirmation):
    purpose: str
    notify: bool


@router.get("/availability")
def available(scope: Scope = Depends(authorize("visit.slots", patient=True))) -> list[SlotView]:
    rows = repository.availability(scope.db, scope.clinic, scope.actor)
    scope.record(True)
    return rows


@router.get("/appointments")
def calendar(scope: Scope = Depends(authorize("visit.list", patient=True))) -> list[VisitView]:
    rows = repository.calendar(scope.db, scope.clinic, scope.actor)
    scope.record(True)
    return rows


@router.post("/appointments", status_code=201)
def book(body: Booking, idempotency_key: UUID = Header(),
         scope: Scope = Depends(authorize("visit.booked", patient=True))) -> Confirmation:
    return service.execute(scope, idempotency_key, body)


@router.post("/appointments/{key}/reschedule")
def move(key: UUID, body: Move, idempotency_key: UUID = Header(),
         scope: Scope = Depends(authorize("visit.moved", patient=True))) -> Confirmation:
    return service.execute(scope, idempotency_key, body, key)


@router.post("/appointments/{key}/cancel")
def cancel(key: UUID, body: Version, idempotency_key: UUID = Header(),
           scope: Scope = Depends(authorize("visit.cancelled", patient=True))) -> Confirmation:
    return service.execute(scope, idempotency_key, body, key)
