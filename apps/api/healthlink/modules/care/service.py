from . import repository as repo

# Synthetic pilot limit. No external scheduling is implied.
CAPACITY = 20


def submit(scope, body):
    label = repo.condition(scope.db, scope.clinic, scope.actor, body.condition_id)
    if not label or scope.actor == body.coach:
        scope.deny()
    skill = repo.available(scope.db, scope.clinic, body.coach, label)
    if not skill:
        scope.deny(409)
    key = repo.submit(scope.db, scope.clinic, scope.actor, body.coach, body.condition_id, skill)
    if not key:
        scope.deny(409)
    scope.target = key
    scope.record(True, "care.requested")
    return key


def change(scope, key, status, reason=None):
    scope.target = key
    row = repo.lock(scope.db, scope.clinic, key)
    if not row:
        scope.deny()
    patient = row.patient == scope.actor and "patient" in scope.roles
    coach = row.coach == scope.actor and "coach" in scope.roles
    if status == "ended":
        allowed = patient or coach
    else:
        allowed = patient if status == "withdrawn" else coach
    if not allowed:
        scope.deny()
    if row.status != ("accepted" if status == "ended" else "pending"):
        scope.deny(409)
    if status == "accepted":
        if repo.active_count(scope.db, scope.clinic, row.coach) >= CAPACITY:
            scope.deny(409)
        if not repo.available(scope.db, scope.clinic, row.coach, row.skill):
            scope.deny(409)
    repo.transition(scope.db, row, status, reason)
    scope.record(True, "care." + status)
