"""Deliver a batch atomically using the caller's transaction."""
import os
from datetime import timedelta

from sqlalchemy import create_engine, func, select, update
from sqlalchemy.dialects.postgresql import insert

from healthlink.platform.models import Event, Receipt, ReviewTask


def write_receipt(connection, event_id):
    connection.execute(insert(Receipt).values(event_id=event_id).on_conflict_do_nothing())


def deliver(connection, sink=write_receipt):
    events = connection.execute(
        select(Event.event_id, Event.kind, Event.created_at).where(Event.delivered_at.is_(None))
        .order_by(Event.created_at, Event.event_id).limit(50)
        .with_for_update(skip_locked=True)
    ).all()
    for event, kind, created in events:
        if kind == "reading.shared":
            connection.execute(insert(ReviewTask).values(
                event_id=event, rule="synthetic-review-all-v1",
                due_at=created + timedelta(hours=24),
            ).on_conflict_do_nothing())
        sink(connection, event)
        connection.execute(update(Event).where(Event.event_id == event).values(delivered_at=func.now()))
    return len(events)


if __name__ == "__main__":
    from reminders import LocalChannel, dispatch
    with create_engine(os.environ["WORKER_DATABASE_URL"]).begin() as connection:
        connection.execute(select(func.set_config("role", "hl_worker", True)))
        print("Processed events", deliver(connection))
        print("Processed reminders", dispatch(connection, LocalChannel(connection)))
