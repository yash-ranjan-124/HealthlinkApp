"""Deliver a batch atomically using the caller's transaction."""
import os

from sqlalchemy import create_engine, func, select, update
from sqlalchemy.dialects.postgresql import insert

from healthlink.platform.models import Event, Receipt


def write_receipt(connection, event_id):
    connection.execute(insert(Receipt).values(event_id=event_id).on_conflict_do_nothing())


def deliver(connection, sink=write_receipt):
    events = connection.scalars(
        select(Event.event_id).where(Event.delivered_at.is_(None))
        .order_by(Event.created_at, Event.event_id).limit(50)
        .with_for_update(skip_locked=True)
    ).all()
    for event in events:
        sink(connection, event)
        connection.execute(update(Event).where(Event.event_id == event).values(delivered_at=func.now()))
    return len(events)


if __name__ == "__main__":
    with create_engine(os.environ["WORKER_DATABASE_URL"]).begin() as connection:
        print("Processed events", deliver(connection))
