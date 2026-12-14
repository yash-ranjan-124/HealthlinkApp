from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from . import repository as repo

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Choice(Input):
    personalized: bool = Field(strict=True)


class Article(BaseModel):
    title: str
    content: str
    source: str
    reviewed: datetime
    language: str
    why: str


class Feed(Choice):
    items: list[Article]


class Settings(Input):
    version: int = Field(ge=0, strict=True)
    survey_open: bool = Field(strict=True)


class Answer(Input):
    answer: str = Field(min_length=1, max_length=1500)


class Survey(Input):
    answer: Literal["Easy", "Neutral", "Difficult"]


class Action(Input):
    version: int = Field(ge=0, strict=True)
    state: Literal["assigned", "resolved", "escalated"]
    evidence: str = Field(min_length=1, max_length=500)


class History(Action):
    model_config = ConfigDict(from_attributes=True)
    owner: UUID
    created: datetime


class Feedback(BaseModel):
    receipt: UUID
    answer: str


class PrivacyCase(Feedback):
    due: datetime
    version: int
    state: str
    mine: bool
    history: list[History]


class EncounterInput(Input):
    plan_id: UUID
    plan_version: int
    version: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=2000)
    outcome: str = Field(min_length=1, max_length=500)
    referral: str = Field(max_length=500)
    feedback: str = Field(max_length=500)
    draft: str = Field(max_length=500)


class EncounterView(BaseModel):
    plan_id: UUID
    patient_label: str
    plan_version: int
    version: int
    note: str | None
    outcome: str | None
    referral: str | None
    feedback: str | None
    draft: str | None


class AuditLine(BaseModel):
    action: str
    allowed: bool
    occurred_at: datetime


class Snapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    report_id: UUID
    created: datetime


class Metrics(BaseModel):
    oldest: datetime | None
    as_of: datetime
    cohort: int | None
    settings: Settings
    recent: list[AuditLine]
    reports: list[Snapshot]


@router.get("/feed")
def feed(s: Scope = Depends(authorize("care.feed", patient=True))) -> Feed:
    data = repo.feed(s)
    s.record(True)
    return data


@router.patch("/feed", status_code=204)
def choice(body: Choice, s: Scope = Depends(authorize("care.preference", patient=True))):
    repo.choose(s, body.personalized)
    s.record(True, s.action)


@router.get("/surveys/v1")
def survey(s: Scope = Depends(authorize("care.survey", patient=True))) -> Settings:
    data = repo.setting(s)
    s.record(True)
    return data


def submit(s, key, kind, answer):
    receipt, event = repo.submit(s, key, kind, answer)
    s.record(True, event)
    return receipt


@router.post("/surveys/v1/responses")
def answer(body: Survey, idempotency_key: UUID = Header(),
           s: Scope = Depends(authorize("care.survey", patient=True))) -> UUID:
    return submit(s, idempotency_key, "survey-v1", body.answer)


@router.post("/feedback")
def feedback(body: Answer, idempotency_key: UUID = Header(),
             s: Scope = Depends(authorize("care.feedback", patient=True))) -> UUID:
    return submit(s, idempotency_key, "feedback", body.answer)


@router.get("/feedback")
def received(s: Scope = Depends(authorize("care.feedback.queue", admin=True))) -> list[Feedback]:
    rows = [Feedback(receipt=r.receipt, answer=r.answer) for r in s.db.scalars(repo.queue(s, "feedback"))]
    s.record(True)
    return rows


@router.post("/privacy/requests")
def request_case(body: Answer, idempotency_key: UUID = Header(),
                 s: Scope = Depends(authorize("privacy.create", patient=True))) -> UUID:
    return submit(s, idempotency_key, "privacy", body.answer)


@router.get("/privacy/requests")
def cases(s: Scope = Depends(authorize("privacy.list", admin=True))) -> list[PrivacyCase]:
    rows = [PrivacyCase(**row) for row in repo.cases(s)]
    s.record(True)
    return rows


@router.post("/privacy/requests/{key}", status_code=204)
def decide(key: UUID, body: Action, s: Scope = Depends(authorize("privacy.action", admin=True))):
    s.target = key
    repo.decide(s, body)
    s.record(True, "care.decision")


@router.get("/encounters")
def encounters(s: Scope = Depends(authorize("care.encounters"))) -> list[EncounterView]:
    if "provider" not in s.roles:
        s.deny()
    rows = repo.encounters(s)
    s.record(True)
    return rows


@router.post("/encounters", status_code=204)
def encounter(body: EncounterInput, s: Scope = Depends(authorize("care.encounter"))):
    if "provider" not in s.roles:
        s.deny()
    s.target = body.plan_id
    repo.save_encounter(s, body)
    s.record(True, s.action)


@router.get("/admin/metrics")
def metrics(days: Literal["7", "30"] = "7",
            s: Scope = Depends(authorize("operations.metrics", admin=True))) -> Metrics:
    result = Metrics(**repo.metrics(s, int(days)))
    s.record(True)
    return result


@router.patch("/admin/settings", status_code=204)
def settings(body: Settings, s: Scope = Depends(authorize("operations.setting", admin=True))):
    repo.configure(s, body)
    s.record(True, s.action)


@router.post("/reports")
def report(days: Literal["7", "30"], idempotency_key: UUID = Header(),
           s: Scope = Depends(authorize("operations.report", admin=True))) -> UUID:
    s.target = idempotency_key
    created = repo.snapshot(s, int(days))
    s.record(True, s.action if created else None)
    return idempotency_key


@router.get("/reports/{key}", response_class=Response)
def download(key: UUID, s: Scope = Depends(authorize("operations.download", admin=True))):
    s.target = key
    csv = repo.download(s)
    s.record(True)
    return Response(csv, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=members.csv"})
