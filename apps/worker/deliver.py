"""Single-batch worker. The sink is a local durable receipt, never an external send."""
import os

from sqlalchemy import create_engine, text


def deliver(connection):
    events = connection.scalars(text("""
        SELECT event_id FROM healthlink.outbox WHERE delivered_at IS NULL
        ORDER BY created_at, event_id LIMIT 50 FOR UPDATE SKIP LOCKED
    """)).all()
    for event in events:
        connection.execute(text("""
            INSERT INTO healthlink.receipt(event_id) VALUES (:id)
            ON CONFLICT (event_id) DO NOTHING
        """), {"id": event})
        connection.execute(text("""
            UPDATE healthlink.outbox SET delivered_at=now() WHERE event_id=:id
        """), {"id": event})
    return len(events)


if __name__ == "__main__":
    with create_engine(os.environ["WORKER_DATABASE_URL"]).begin() as connection:
        print("Processed events", deliver(connection))
