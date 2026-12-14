from datetime import datetime
from time import time
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from . import repository as repo

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Decision(Strict):
    rationale: str = Field(min_length=1, max_length=1000)
    version: int = Field(strict=True, gt=0)


class ReviewProposal(BaseModel):
    plan_id: UUID
    patient_label: str
    allergies: str | None
    source: str
    goal: str
    medication: str
    due_at: datetime
    version: int
    may_sign: bool


class PlanItem(BaseModel):
    plan_id: UUID
    goal: str
    medication: str
    due_at: datetime
    approved_at: datetime
    status: Literal["taken", "skipped", "unreported"]


class Preference(Strict):
    muted: bool = Field(strict=True)


class ScheduleView(Preference):
    items: list[PlanItem]


class Report(Strict):
    plan_id: UUID
    result: Literal["taken", "skipped"]


class FollowUpView(Strict):
    note: str = Field(min_length=1, max_length=500)
    due_at: AwareDatetime


class TaskInput(FollowUpView):
    assignment: UUID


class CoachPlan(BaseModel):
    assignment: UUID
    display_name: str
    tasks: list[FollowUpView]
    items: list[PlanItem]


class Latest(BaseModel):
    metric: str
    value: float
    unit: str
    observed_at: datetime


class TodayView(BaseModel):
    unread: int
    visit: datetime | None
    latest: Latest | None
    tasks: list[FollowUpView]


@router.get("/reviews")
def reviews(s: Scope = Depends(authorize("care.reviews"))) -> list[ReviewProposal]:
    if "provider" not in s.roles:
        s.deny()
    rows = repo.reviews(s)
    s.record(True)
    return rows


@router.post("/care-plans/{key}/approve", status_code=204)
def approve(key: UUID, body: Decision, s: Scope = Depends(authorize("care.approved"))):
    s.target = key
    if "provider" not in s.roles or not s.auth_time or not 0 <= time() - s.auth_time <= 120:
        s.deny()
    if not repo.approve(s, body.version, body.rationale):
        s.deny(409)
    s.record(True, s.action)


@router.get("/me/plan")
def plan(s: Scope = Depends(authorize("care.plan", patient=True))) -> ScheduleView:
    result = ScheduleView(items=repo.schedule(s, s.actor), muted=repo.muted(s))
    s.record(True)
    return result


@router.post("/adherence-events", status_code=204)
def report(body: Report, s: Scope = Depends(authorize("care.reported", patient=True))):
    s.target = body.plan_id
    added = repo.report(s, body.result)
    s.record(True, s.action if added else None)


@router.patch("/me/preferences", status_code=204)
def preferences(body: Preference, s: Scope = Depends(authorize("care.muted", patient=True))):
    repo.preference(s, body.muted)
    s.record(True, s.action)


@router.get("/coach/plans")
def coach(s: Scope = Depends(authorize("care.roster", coach=True))) -> list[CoachPlan]:
    result = [CoachPlan(assignment=key, display_name=name, tasks=repo.followups(s, key),
                        items=repo.schedule(s, patient)) for key, patient, name in repo.assignments(s)]
    s.record(True)
    return result


@router.post("/tasks", status_code=204)
def task(body: TaskInput, idempotency_key: UUID = Header(),
         s: Scope = Depends(authorize("care.followup", coach=True))):
    s.target = body.assignment
    added = repo.add_task(s, idempotency_key, body)
    s.record(True, s.action if added else None)


@router.get("/me/today")
def today(s: Scope = Depends(authorize("care.today", patient=True))) -> TodayView:
    result = TodayView(**repo.today(s))
    s.record(True)
    return result


@router.post("/threads/{key}/seen/{position}", status_code=204)
def seen(key: UUID, position: int, s: Scope = Depends(authorize("care.seen"))):
    if not {"patient", "coach"}.intersection(s.roles):
        s.deny()
    s.target = key
    updated = repo.mark_seen(s, position)
    s.record(True, s.action if updated else None)
