from datetime import UTC, datetime, timedelta

from . import repository as repo
from .schemas import Measurement


def save(scope, key, body):
    db, clinic, patient = scope.db, scope.clinic, scope.actor
    scope.target = key
    previous = repo.get(db, clinic, patient, key)
    if previous:
        if Measurement.model_validate(previous) != body:
            scope.deny(409)
        scope.record(True)
        return key
    now = datetime.now(UTC)
    if not now - timedelta(days=30) <= body.observed_at <= now:
        scope.deny(422)
    if body.assignment and not repo.active(db, clinic, patient, body.assignment):
        scope.deny()
    if body.replaces:
        original = repo.get(db, clinic, patient, body.replaces)
        if not original:
            scope.deny()
        if any(getattr(original, k) != getattr(body, k)
               for k in ("assignment", "observed_at", "metric", "source")):
            scope.deny(409)
    inserted = repo.append(db, clinic, patient, key, scope.request_id, body.model_dump())
    if not inserted:
        replay = repo.get(db, clinic, patient, key)
        if not replay or Measurement.model_validate(replay) != body:
            scope.deny(409)
        scope.record(True)
    else:
        scope.record(True, "reading.shared" if body.assignment else "reading.private")
    return key


def decide(scope, event, outcome=None):
    scope.target = event
    result = repo.decide(scope.db, scope.clinic, scope.actor, event, outcome)
    if result is False:
        scope.deny()
    if result is None:
        scope.deny(409)
    scope.record(True, "review.resolved" if outcome else "review.acknowledged")
