"""Browser session persistence. Callers own transaction boundaries."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, insert, update
from sqlalchemy.orm import Session

from .models import BrowserSession, Challenge


def start_challenge(db: Session, key: str):
    for model in (Challenge, BrowserSession):
        db.execute(delete(model).where(model.expires_at <= func.now()))
    db.execute(insert(Challenge).values(digest=key))


def consume(db: Session, key: str):
    return db.scalar(delete(Challenge).where(
        Challenge.digest == key, Challenge.expires_at > func.now()
    ).returning(Challenge.digest))


def revoke(db: Session, key: str):
    db.execute(delete(BrowserSession).where(BrowserSession.digest == key))


def issue(db: Session, key: str, issuer: str, subject: str, staff: bool, expiry: int, auth_time=None):
    db.execute(insert(BrowserSession).values(
        digest=key, auth_time=auth_time, issuer=issuer, subject=subject, staff=staff,
        expires_at=datetime.fromtimestamp(expiry, UTC),
    ))


def touch(db: Session, key: str, issuer: str):
    return db.execute(update(BrowserSession).where(
        BrowserSession.digest == key, BrowserSession.issuer == issuer,
        BrowserSession.expires_at > func.now(),
        BrowserSession.touched_at > func.now() - timedelta(minutes=2),
    ).values(touched_at=func.now()).returning(
        BrowserSession.subject, BrowserSession.staff, BrowserSession.auth_time
    )).first()
