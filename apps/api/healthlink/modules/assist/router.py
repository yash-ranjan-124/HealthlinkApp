from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from . import repository as repo, service

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class ShareOption(BaseModel):
    provider: UUID
    plan_id: UUID
    goal: str
    display_name: str | None
    expires: datetime | None


class ReviewRequest(BaseModel):
    plan_id: UUID
    patient_label: str
    expires: datetime


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ShareInput(Strict):
    message: str | None = Field(min_length=1, max_length=1000)


class DraftInput(Strict):
    plan_id: UUID
    days: Literal[7, 30]


class DraftDecision(Strict):
    decision: Literal["approved", "rejected"]
    edit: str = Field(min_length=1, max_length=2000)


class Point(BaseModel):
    reading_id: UUID
    observed_at: datetime
    value: float
    metric: str
    unit: str


class Trend(BaseModel):
    metric: str
    unit: str
    count: int
    days_without_data: int
    first: Point | None
    latest: Point | None
    change: float | None


class Education(BaseModel):
    resource_id: UUID
    title: str
    source: str
    content: str
    reviewed: datetime


class Evidence(BaseModel):
    plan_id: UUID
    patient_label: str
    plan_version: int
    goal: str
    due: datetime
    adherence: str
    days: Literal[7, 30]
    trends: list[Trend]
    education: Education | None
    start: datetime
    last_review: datetime | None
    message: str


class DraftView(BaseModel):
    draft_id: UUID
    model: str
    category: str
    translation: str | None
    reply: str | None
    evidence: Evidence


@router.get("/review-shares")
def shares(s: Scope = Depends(authorize("care.shares", patient=True))) -> list[ShareOption]:
    result = repo.choices(s)
    s.record(True)
    return result


@router.put("/review-shares/{key}", status_code=204)
def share(key: UUID, body: ShareInput, s: Scope = Depends(authorize("care.shared", patient=True))):
    s.target = key
    repo.share(s, body.message)
    s.record(True, s.action)


@router.get("/review-queue")
def queue(s: Scope = Depends(authorize("care.queue"))) -> list[ReviewRequest]:
    result = repo.queue(s)
    s.record(True)
    return result


@router.get("/review-queue/{key}")
def manual(key: UUID, days: Literal["7", "30"] = "7",
           s: Scope = Depends(authorize("care.trends"))) -> Evidence:
    s.target = key
    result = Evidence(**service.evidence(s, key, int(days)))
    s.record(True)
    return result


@router.post("/summaries")
def generate(body: DraftInput, s: Scope = Depends(authorize("care.drafted"))) -> DraftView:
    s.target = body.plan_id
    data, event = service.generate(s, body)
    result = DraftView(**data)
    s.record(True, event)
    return result


@router.post("/summaries/{key}/decision", status_code=204)
def decide(key: UUID, body: DraftDecision, s: Scope = Depends(authorize("care.reviewed"))):
    s.target = key
    service.decide(s, body)
    s.record(True, s.action)
