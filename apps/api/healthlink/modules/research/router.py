from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from . import repository

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class Transition(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(gt=0, strict=True)
    protocol: int = Field(gt=0, strict=True)
    action: Literal["authorize", "consent", "withdraw", "screen", "enroll", "activate",
                    "schedule", "deviation", "safety", "complete", "discontinue"]
    criterion: Literal["unknown", "met", "unmet"] = "unknown"
    evidence: str = Field(min_length=1, max_length=500)
    visit: AwareDatetime | None = None


class ResearchEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version: int
    protocol: int
    action: str
    evidence: str
    recipient: UUID | None
    created: datetime


class StudyView(BaseModel):
    site_id: UUID
    registry: str
    title: str
    sponsor: str
    site: str
    contact: str
    eligibility: str
    phase: str
    conditions: str
    status: str
    synced: datetime
    source_date: str
    protocol: int
    available: bool
    enrollment_id: UUID | None
    version: int
    stage: str | None
    visit: datetime | None
    consent: bool
    authorized: bool
    criterion: str
    actions: list[str]
    reason: str
    events: list[ResearchEvent]


class StudyTotal(BaseModel):
    site_id: UUID
    total: int | None


def rows(s, patient):
    result = [StudyView(**data) for data in repository.list_sites(s, patient)]
    s.record(True)
    return result


@router.get("/studies")
def catalog(s: Scope = Depends(authorize("research.catalog", patient=True))) -> list[StudyView]:
    return rows(s, True)


@router.post("/studies/{key}/interest")
def interest(key: UUID, s: Scope = Depends(authorize("research.interest", patient=True))) -> UUID:
    added = repository.interest(s, key)
    s.record(True, s.action if added else None)
    return s.target


@router.get("/study-visits")
def visits(s: Scope = Depends(authorize("research.visits"))) -> list[StudyView]:
    return rows(s, False)


@router.post("/enrollments/{key}/transitions", status_code=204)
def transition(key: UUID, body: Transition, s: Scope = Depends(authorize("research.transition"))):
    s.target = key
    s.action += "." + body.action
    repository.transition(s, body)
    s.record(True, "research.transition")


@router.get("/research/totals")
def totals(s: Scope = Depends(authorize("research.totals"))) -> list[StudyTotal]:
    result = repository.totals(s)
    s.record(True)
    return result


@router.get("/research/export", response_class=Response)
def export(s: Scope = Depends(authorize("research.export"))):
    result = repository.totals(s)
    if not result:
        s.deny()
    csv = "site_id,active_or_enrolled\n" + "".join(
        f"{row['site_id']},{row['total'] if row['total'] is not None else 'suppressed'}\n" for row in result)
    s.record(True)
    return Response(csv, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=studies.csv"})
