from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from ...platform.access import Scope, authorize
from ...platform.models import CareRequest, Message
from . import repository

router = APIRouter(prefix="/api/v1/clinics/{clinic_id}")


class ThreadView(BaseModel):
    request_id: UUID
    skill: str
    display_name: str | None


class Letter(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")


class MessageView(Letter):
    position: int
    mine: bool
    sent_at: datetime


def participant(scope, key=None, writing=False):
    if not {"patient", "coach"}.intersection(scope.roles):
        scope.deny()
    if key:
        scope.target = key
        query = repository.active(scope).where(CareRequest.request_id == key)
        if not scope.db.scalar(query.with_for_update(read=not writing)):
            scope.deny()


@router.get("/inbox")
def inbox(scope: Scope = Depends(authorize("inbox.list"))) -> list[ThreadView]:
    participant(scope)
    rows = scope.db.execute(repository.directory(scope)).mappings().all()
    scope.record(True)
    return rows


@router.get("/inbox/events", response_class=Response)
def refresh(scope: Scope = Depends(authorize("inbox.refresh"))):
    participant(scope)
    scope.record(True)
    # One refresh pulse per reconnect. Never hold a DB session open between pulses.
    return Response("retry: 15000\ndata: refresh\n\n", media_type="text/event-stream",
                    headers={"Cache-Control": "no-store"})


@router.get("/threads/{key}/messages")
def history(key: UUID, after: int = Query(0, ge=0, le=2147483647),
            scope: Scope = Depends(authorize("inbox.read"))) -> list[MessageView]:
    participant(scope, key)
    rows = scope.db.scalars(repository.messages(scope).where(Message.position > after)
                            .order_by(Message.position).limit(50))
    result = [MessageView(position=m.position, mine=m.sender == scope.actor,
                          body=m.body, sent_at=m.sent_at) for m in rows]
    scope.record(True)
    return result


@router.post("/threads/{key}/messages")
def send(key: UUID, letter: Letter, idempotency_key: UUID = Header(),
         scope: Scope = Depends(authorize("message.sent"))) -> int:
    participant(scope, key, writing=True)
    position, event = repository.append(scope, idempotency_key, letter.body)
    scope.record(True, event)
    return position
