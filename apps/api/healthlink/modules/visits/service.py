from hashlib import sha256

from sqlalchemy.exc import IntegrityError

from . import repository as repo


def execute(scope, token, body, key=None):
    db, clinic, patient = scope.db, scope.clinic, scope.actor
    fingerprint = sha256(f"{key}:{body.model_dump_json()}".encode()).hexdigest()
    prior = repo.replay(db, clinic, patient, scope.action, token)
    if prior:
        if fingerprint != prior.fingerprint:
            scope.deny(409)
        scope.target = prior.visit_id
        result = dict(visit_id=prior.visit_id, version=prior.version)
        scope.record(True)
        return result
    visit = None
    if key is not None:
        scope.target = key
        visit = repo.lock_visit(db, clinic, patient, key)
        if not visit:
            scope.deny(404)
        if visit.cancelled or visit.version != body.version:
            scope.deny(412)
    slot = None
    if scope.action != "visit.cancelled":
        slot = repo.find_slot(db, clinic, patient, body.slot_id)
        if not slot or (visit and slot.slot_id == visit.slot_id):
            scope.deny(409)
    try:
        with db.begin_nested():
            result = repo.apply(db, clinic, patient, visit, slot, body, token, scope.action,
                                fingerprint, scope.request_id)
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) != "23P01":
            raise
        scope.deny(409)
    scope.target = result["visit_id"]
    scope.record(True, scope.action)
    return result
