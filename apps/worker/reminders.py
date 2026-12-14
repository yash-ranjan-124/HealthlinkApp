"""Synthetic delivery. No recipient or clinical data leaves the database."""
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from healthlink.platform.models import (
    DeliveryReceipt, Grant, Membership, Organization, Reminder, Visit, VisitSlot,
)


class Channel(Protocol):
    def delivered(self, key: UUID) -> bool: ...
    def send(self, key: UUID) -> None: ...


class LocalChannel:
    def __init__(self, db):
        self.db = db

    def delivered(self, key):
        return bool(self.db.scalar(select(DeliveryReceipt.delivery_key).filter_by(delivery_key=key)))

    def send(self, key):
        self.db.execute(insert(DeliveryReceipt).values(delivery_key=key).on_conflict_do_nothing())


def permitted(db, task):
    db.execute(select(func.set_config("hl.clinic", str(task.clinic_id), True)))
    return db.scalar(
        select(Visit.visit_id).join_from(Visit, VisitSlot).join_from(Visit, Membership)
        .join_from(Membership, Organization)
        .join(Grant, (Grant.clinic_id == Visit.clinic_id) & (Grant.actor == Visit.patient))
        .where(Visit.clinic_id == task.clinic_id, Visit.visit_id == task.visit_id,
               Visit.version == task.version, Visit.notify, ~Visit.cancelled,
               VisitSlot.starts > func.now(), Membership.active, Organization.active,
               Grant.kind == "patient", Grant.revoked_at.is_(None),
               Grant.seeded | Grant.approved_by.is_not(None)))


def dispatch(db, channel: Channel):
    batch = db.execute(select(Reminder).where(Reminder.state == "pending", Reminder.due <= func.now())
                       .order_by(Reminder.due).limit(50).with_for_update(skip_locked=True)).all()
    for task in batch:
        changes = {"state": "skipped"}
        if permitted(db, task):
            key = task.delivery_key
            try:
                if not channel.delivered(key):
                    channel.send(key)
                changes = {"state": "sent"}
            except (TimeoutError, ConnectionError):
                attempts = task.attempts + 1
                changes = dict(attempts=attempts, state="review" if attempts >= 3 else "pending",
                               due=func.now() + timedelta(minutes=2 ** attempts))
        db.execute(update(Reminder).where(Reminder.delivery_key == task.delivery_key).values(**changes))
    return len(batch)
