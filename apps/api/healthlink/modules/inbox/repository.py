from sqlalchemy import and_, select
from ...platform.models import PatientProfile, StaffListing
from ...platform.models import CareRequest as Assignment, Message


def active(scope):
    a = Assignment
    participant = a.patient if "patient" in scope.roles else a.coach
    return select(a.request_id, a.skill).where(
        a.clinic_id == scope.clinic, a.status == "accepted", participant == scope.actor
    )


def directory(scope):
    patient = "patient" in scope.roles
    contact = StaffListing if patient else PatientProfile
    peer = Assignment.coach if patient else Assignment.patient
    return active(scope).add_columns(contact.display_name).outerjoin(
        contact, and_(contact.clinic_id == Assignment.clinic_id, contact.actor == peer)
    ).order_by(Assignment.request_id)


def messages(scope):
    return select(Message).where(Message.clinic_id == scope.clinic, Message.thread == scope.target)


def append(scope, nonce, body):
    from datetime import UTC, datetime

    previous = scope.db.scalar(messages(scope).where(Message.sender == scope.actor, Message.nonce == nonce))
    if previous:
        if previous.body != body:
            scope.deny(409)
        return previous.position, None
    # The caller holds the assignment lock through commit, so a cursor cannot skip a late commit.
    last = scope.db.scalar(messages(scope).with_only_columns(Message.position)
                           .order_by(Message.position.desc()).limit(1))
    position = (last or 0) + 1
    scope.db.add(Message(clinic_id=scope.clinic, thread=scope.target, sender=scope.actor,
                         position=position, nonce=nonce, body=body, sent_at=datetime.now(UTC)))
    return position, "message.sent"
