from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from healthlink.main import app
from healthlink.platform.browser import SESSION, digest
from healthlink.platform.db import engine, session
from healthlink.platform.identity import Provider, provider
from worker.deliver import deliver

origin = "https://app.invalid"
issuer = "https://id.invalid"


@pytest.fixture
def clinic():
    east, west, first, second, coach = [uuid4() for _ in range(5)]
    with engine().begin() as db:
        db.execute(text("INSERT INTO healthlink.organization VALUES (:e), (:w)"), dict(e=east, w=west))
        for actor in (first, second, coach):
            values = dict(actor=actor, clinic=east, subject=str(actor), issuer=issuer,
                          digest=digest(str(actor)))
            db.execute(text("INSERT INTO healthlink.principal VALUES (:actor,:issuer,:subject)"), values)
            db.execute(text("INSERT INTO healthlink.membership VALUES (:clinic,:actor)"), values)
            db.execute(text("""
                INSERT INTO healthlink.staff_credential VALUES (:clinic,:actor,now()+interval '1 day')
            """), values)
            db.execute(text("""
                INSERT INTO healthlink.browser_session (digest,issuer,subject,staff,expires_at)
                VALUES (:digest,:issuer,:subject,true,now()+interval '4 minutes')
            """), values)
            if actor != coach:
                db.execute(text("""
                    INSERT INTO healthlink.role_grant (clinic_id,actor,kind,seeded)
                    VALUES (:clinic,:actor,'admin',true)
                """), values)
    def runtime():
        with Session(engine()) as db:
            db.execute(text("SET LOCAL ROLE hl_api"))
            yield db
    app.dependency_overrides[session] = runtime
    app.dependency_overrides[provider] = lambda: Provider(origin, issuer, "web", "api")
    try:
        yield east, west, first, second, coach
    finally:
        app.dependency_overrides.pop(session)
        app.dependency_overrides.pop(provider)


def headers(actor):
    return {"origin": origin, "cookie": SESSION + "=" + str(actor),
            "x-csrf-token": digest("csrf:" + str(actor))}


def test_grant_lifecycle_and_worker(clinic):
    east, west, admin, reviewer, coach = clinic
    client = TestClient(app, base_url=origin)
    endpoint = f"/api/v1/clinics/{east}"
    read = endpoint + "/access"
    change = endpoint + "/admin/grants"

    def post(actor, op, target=coach):
        return client.post(change, headers=headers(actor),
                           json={"actor": str(target), "role": "coach", "operation": op})

    assert client.get(read).status_code == 401
    assert client.get(read, headers=headers(admin)).json() == {"roles": ["admin"]}
    denied = client.get(f"/api/v1/clinics/{west}/access", headers=headers(admin))
    assert denied.status_code == 403
    with engine().connect() as db:
        row = db.execute(text("SELECT * FROM healthlink.audit_event WHERE request_id=:id"),
                         {"id": denied.headers["x-request-id"]}).one()
        assert not row.allowed and row.clinic_id == west and row.actor == admin
    assert post(admin, "propose", admin).status_code == 403
    assert post(admin, "propose").status_code == 204
    assert client.get(read, headers=headers(coach)).status_code == 403
    assert post(admin, "approve").status_code == 409
    assert post(reviewer, "approve").status_code == 204
    assert client.get(read, headers=headers(coach)).json() == {"roles": ["coach"]}
    assert post(coach, "revoke", admin).status_code == 403
    assert post(admin, "revoke").status_code == 204
    assert client.get(read, headers=headers(coach)).status_code == 403
    with engine().begin() as db:
        ids = db.scalars(text("""
            SELECT event_id FROM healthlink.outbox JOIN healthlink.audit_event ON request_id=event_id
            WHERE clinic_id=:id
        """), {"id": east}).all()
        assert len(ids) == 3
        db.execute(text("SET LOCAL ROLE hl_worker"))
        assert deliver(db) >= 3
        assert deliver(db) == 0
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.outbox SET delivered_at=NULL WHERE event_id=:id"), {"id": ids[0]})
        db.execute(text("SET LOCAL ROLE hl_worker"))
        assert deliver(db) == 1
        assert db.scalar(text("SELECT count(*) FROM healthlink.receipt WHERE event_id=:id"), {"id": ids[0]}) == 1


def test_pool_reuse_and_rollback(clinic):
    east, west, *_ = clinic
    with engine().connect() as db:
        pid = db.scalar(text("SELECT pg_backend_pid()"))
        db.commit()
        for tenant, commit in [(east, True), (west, False), (east, False)]:
            db.execute(text("SET LOCAL ROLE hl_api"))
            assert db.scalar(text("SELECT pg_backend_pid()")) == pid
            assert db.scalar(text("SELECT count(*) FROM healthlink.organization")) == 0
            db.execute(text("SELECT set_config('hl.clinic', :id, true)"), {"id": str(tenant)})
            assert db.scalars(text("SELECT clinic_id FROM healthlink.organization")).all() == [tenant]
            db.commit() if commit else db.rollback()
        db.execute(text("SET LOCAL ROLE hl_api"))
        db.execute(text("SELECT set_config('hl.clinic', :id, true)"), {"id": str(east)})
        with pytest.raises(ProgrammingError):
            db.execute(text("""
                INSERT INTO healthlink.audit_event VALUES
                (gen_random_uuid(), :id, NULL, :id, 'test', 'test', false)
            """), {"id": west})
        db.rollback()
        db.execute(text("SET LOCAL ROLE hl_api"))
        with pytest.raises(ProgrammingError):
            db.execute(text("DELETE FROM healthlink.audit_event"))


def test_expired_credential_and_csrf(clinic):
    east, _, actor, _, coach = clinic
    client = TestClient(app, base_url=origin)
    path = f"/api/v1/clinics/{east}"
    invalid = dict(headers(actor), origin="https://wrong.invalid")
    body = dict(actor=str(coach), role="coach", operation="propose")
    assert client.post(path + "/admin/grants", headers=invalid, json=body).status_code == 403
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.staff_credential SET valid_until=now() WHERE actor=:id"),
                   {"id": actor})
    assert client.get(path + "/access", headers=headers(actor)).status_code == 403


def test_worker_rollback_and_competing_consumer(clinic):
    east, _, admin, _, coach = clinic
    client = TestClient(app, base_url=origin)
    result = client.post(f"/api/v1/clinics/{east}/admin/grants", headers=headers(admin),
                         json={"actor": str(coach), "role": "coach", "operation": "propose"})
    assert result.status_code == 204
    event = result.headers["x-request-id"]
    with engine().connect() as first, engine().begin() as second:
        first.execute(text("SET LOCAL ROLE hl_worker"))
        second.execute(text("SET LOCAL ROLE hl_worker"))
        assert deliver(first) == 1
        assert deliver(second) == 0
        first.rollback()
        assert deliver(second) == 1
        assert second.scalar(text("SELECT count(*) FROM healthlink.receipt WHERE event_id=:id"),
                             {"id": event}) == 1


def test_patient_and_suspension(clinic):
    east, _, _, _, patient = clinic
    client = TestClient(app, base_url=origin)
    path = f"/api/v1/clinics/{east}/access"
    with engine().begin() as db:
        db.execute(text("""
            INSERT INTO healthlink.role_grant (clinic_id,actor,kind,seeded)
            VALUES (:clinic,:actor,'patient',true)
        """), dict(clinic=east, actor=patient))
    assert client.get(path, headers=headers(patient)).status_code == 403
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.browser_session SET staff=false WHERE subject=:subject"),
                   {"subject": str(patient)})
    assert client.get(path, headers=headers(patient)).json() == {"roles": ["patient"]}
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.membership SET active=false WHERE actor=:actor"),
                   {"actor": patient})
    assert client.get(path, headers=headers(patient)).status_code == 403


@pytest.fixture
def patient_workspace(clinic):
    east, west, admin, reviewer, patient = clinic
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.browser_session SET staff=false WHERE subject=:s"),
                   {"s": str(patient)})
        db.execute(text("""
            INSERT INTO healthlink.role_grant (clinic_id,actor,kind,seeded)
            VALUES (:e,:p,'patient',true),(:e,:r,'coach',true)
        """), dict(e=east, p=patient, r=reviewer))
        db.execute(text("""
            INSERT INTO healthlink.staff_listing VALUES (:e,:r,'Demo coach','Activity',true)
        """), dict(e=east, r=reviewer))
    with TestClient(app, base_url=origin, headers=headers(patient)) as client:
        yield client, f"/api/v1/clinics/{east}", admin, reviewer, west


def test_patient_profile_version_and_history(patient_workspace):
    client, base, admin, _, west = patient_workspace
    path = base + "/me/profile"
    assert client.get(path).headers["etag"] == '"0"'
    assert client.get(path, headers=headers(admin)).status_code == 403
    assert client.get(f"/api/v1/clinics/{west}/me/profile").status_code == 403
    fields = {"display_name": "Demo", "language": "English"}
    original = {"if-match": '"0"'}
    assert client.patch(path, headers=original, json={**fields, "email": "x"}).status_code == 422
    saved = client.patch(path, headers=original, json=fields)
    assert saved.headers["etag"] == '"1"'
    assert client.patch(path, headers=original, json=fields).status_code == 412
    fields["language"] = "Hindi"
    assert client.patch(path, headers={"if-match": '"1"'}, json=fields).json()["version"] == 2
    key = {"idempotency-key": str(uuid4())}
    entry = {"label": "Demo condition", "effective": "2025-01-02"}
    result = client.post(base + "/me/conditions", headers=key, json=entry)
    assert result.json()["conditions"][0]["source"] == "Self-reported"
    assert client.post(base + "/me/conditions", headers=key, json=entry).status_code == 409
    assert len(client.get(path).json()["conditions"]) == 1


def test_staff_projection_and_expiry(patient_workspace):
    client, base, _, coach, _ = patient_workspace
    assert client.get(base + "/staff").json() == [
        dict(actor=str(coach), kind="coach", display_name="Demo coach", specialty="Activity", available=True)
    ]
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.staff_credential SET valid_until=now() WHERE actor=:id"),
                   {"id": coach})
    assert client.get(base + "/staff").json() == []


def test_invitation_lifecycle(patient_workspace):
    client, base, admin, _, west = patient_workspace
    path = base + "/admin/invitations"
    body = {"email": "demo@example.invalid", "kind": "coach"}
    assert client.post(path, json=body).status_code == 403
    client.headers.update(headers(admin))
    assert client.post(path, json={**body, "kind": "admin"}).status_code == 422
    result = client.post(path, json=body)
    assert result.status_code == 201
    assert client.post(path, json=body).status_code == 409
    assert client.get(path).json()[0]["invite_id"] == result.json()
    assert client.delete(path + "/" + result.json()).status_code == 204
    assert client.get(path).json()[0]["revoked"]
    assert client.post(path, json=body).status_code == 201


@pytest.fixture
def coaching(patient_workspace):
    patient, base, admin, coach, west = patient_workspace
    clinic_id = base.split("/")[-1]
    entry = uuid4()
    with engine().begin() as db:
        db.execute(text("INSERT INTO healthlink.coach_skill VALUES (:c,:a,'Activity',true)"),
                   dict(c=clinic_id, a=coach))
    patient.patch(base + "/me/profile", headers={"if-match": '"0"'},
                  json=dict(display_name="Demo patient", language="English")).raise_for_status()
    for key, label in [(entry, "Activity"), (uuid4(), "Other")]:
        patient.post(base + "/me/conditions", headers={"idempotency-key": str(key)},
                     json=dict(label=label, effective="2024-01-01")).raise_for_status()
    return patient, base, coach, dict(condition_id=str(entry), coach=str(coach))


def test_concurrent_accept_and_end(coaching):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    patient, base, coach, body = coaching
    path = base + "/care-requests"
    assert patient.post(base + "/coach-search", json={"condition_id": body["condition_id"]}).json()[0]["coach"] == str(coach)
    key = patient.post(path, json=body).json()
    assert patient.post(path, json=body).status_code == 409
    assert patient.post(path + "/" + key + "/accept").status_code == 403
    queue = base + "/assignments"
    chart = queue + "/" + key + "/chart"
    staff = TestClient(app, base_url=origin, headers=headers(coach))
    assert staff.get(chart).status_code == 403
    assert staff.get(queue).json() == []
    assert staff.get(queue + "?status=pending").json()[0]["display_name"] is None
    other_session = uuid4()
    with engine().begin() as db:
        db.execute(text("""
            INSERT INTO healthlink.browser_session (digest, issuer, subject, staff, expires_at)
            VALUES (:digest,:issuer,:subject,true,now()+interval '5 minutes')
        """),dict(digest=digest(str(other_session)),issuer=issuer,subject=str(coach)))
    gate = Barrier(2)

    def accept(sid):
        client = TestClient(app, base_url=origin, headers=headers(sid))
        gate.wait(timeout=10)
        return client.post(path + "/" + key + "/accept").status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(accept, [coach, other_session])) == [204, 409]
    assert len(staff.get(queue).json()) == 1
    assert staff.get(queue + "?after=" + key).json() == []
    assert staff.get(chart).json() == dict(display_name="Demo patient", language="English",
        label="Activity", effective="2024-01-01", source="Self-reported")
    assert staff.post(queue + "/" + key + "/end").status_code == 204
    assert staff.get(chart).status_code == 403
    assert staff.get(queue).json() == []
    assert patient.get(path).json()[0]["status"] == "ended"
    with engine().connect() as db:
        assert db.scalar(text("""
            SELECT count(*) FROM healthlink.audit_event a JOIN healthlink.outbox o
            ON a.request_id=o.event_id WHERE reference=:key AND kind='care.accepted'
        """), {"key": key}) == 1


def test_withdraw_decline_and_capacity(coaching, monkeypatch):
    from healthlink.modules.care import service
    patient, base, coach, body = coaching
    path = base + "/care-requests"
    assert patient.post(path, json={**body, "condition_id": str(uuid4())}).status_code == 403
    first = path + "/" + patient.post(path, json=body).json()
    assert patient.post(first + "/withdraw").status_code == 204
    staff = TestClient(app, base_url=origin, headers=headers(coach))
    assert staff.post(first + "/accept").status_code == 409
    second = path + "/" + patient.post(path, json=body).json()
    monkeypatch.setattr(service, "CAPACITY", 0)
    assert staff.post(second + "/accept").status_code == 409
    assert staff.post(second + "/decline", json={"reason":"At capacity"}).status_code == 204
    assert patient.get(path).json()[0]["reason"] == "At capacity"


def test_coach_rls_only_selected_entry_until_patient_ends(coaching):
    patient, base, coach, body = coaching
    key = patient.post(base + "/care-requests", json=body).json()
    staff = TestClient(app, base_url=origin, headers=headers(coach))

    def visible():
        with engine().begin() as db:
            db.execute(text("SET LOCAL ROLE hl_api"))
            db.execute(text("SELECT set_config('hl.clinic',:c,true),set_config('hl.actor',:a,true)"),
                       {"c": base.split("/")[-1], "a": str(coach)})
            return db.scalars(text("SELECT label FROM healthlink.condition_entry")).all()

    assert visible() == []
    assert staff.post(base + "/care-requests/" + key + "/accept").status_code == 204
    assert visible() == ["Activity"]
    assert patient.post(base + "/assignments/" + key + "/end").status_code == 204
    assert visible() == []


def test_private_readings_and_validation(patient_workspace):
    from datetime import UTC, datetime, timedelta

    patient, base, admin, coach, _ = patient_workspace
    path = base + "/patients/me/observations"
    now = datetime.now(UTC)
    fields = dict(metric="weight", unit="kg", value=70, observed_at=now.isoformat(), source="manual")
    key = {"idempotency-key": str(uuid4())}
    for changes in (dict(unit="bpm"), dict(value=-1), dict(patient=str(admin)),
                    dict(observed_at=(now - timedelta(days=31)).isoformat()),
                    dict(observed_at=(now + timedelta(days=1)).isoformat())):
        assert patient.post(path, json={**fields, **changes}, headers=key).status_code == 422
    assert patient.post(path, json={**fields, "assignment":str(uuid4())}, headers=key).status_code == 403
    fields["observed_at"] = (now - timedelta(days=10)).isoformat()
    assert patient.post(path, json=fields, headers=key).status_code == 201
    timeline = base + "/patients/me/timeline"
    assert patient.get(timeline).json() == []
    assert len(patient.get(timeline + "?days=30").json()) == 1
    assert patient.get(timeline, headers=headers(admin)).status_code == 403
    assert patient.get(base + "/alerts", headers=headers(coach)).json() == []


def test_review_replay_correction_and_revocation(coaching):
    from datetime import UTC, datetime

    patient, base, coach, body = coaching
    staff = TestClient(app, base_url=origin, headers=headers(coach))
    assignment = patient.post(base + "/care-requests", json=body).json()
    staff.post(base + "/care-requests/" + assignment + "/accept").raise_for_status()
    path = base + "/patients/me/observations"
    fields = dict(metric="pulse", unit="bpm", value=80, source="device",
                  observed_at=datetime.now(UTC).isoformat(), assignment=assignment)
    key = str(uuid4())

    def post(payload, reading=key):
        return patient.post(path, json=payload, headers={"idempotency-key":reading})

    def drain():
        with engine().begin() as db:
            db.execute(text("SET LOCAL ROLE hl_worker"))
            while deliver(db):
                pass

    assert post(fields).json() == key
    assert post(fields).json() == key
    assert post({**fields, "value":81}).status_code == 409
    assert post(fields, str(uuid4())).status_code == 409
    drain()
    alerts = base + "/alerts"
    rows = staff.get(alerts).json()
    assert len(rows) == 1
    event = rows[0]["event_id"]
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.outbox SET delivered_at=NULL WHERE event_id=:id"), {"id": event})
        db.execute(text("UPDATE healthlink.review_task SET due_at=now()-interval '1 minute' WHERE event_id=:id"),
                   {"id": event})
    drain()
    assert staff.get(alerts).json()[0]["overdue"]
    task = alerts + "/" + event
    assert patient.post(task + "/acknowledge").status_code == 403
    assert staff.post(task + "/resolve", json={"outcome":"Reviewed"}).status_code == 409
    assert staff.post(task + "/acknowledge").status_code == 204
    assert staff.post(task + "/acknowledge").status_code == 409
    acknowledged = staff.get(alerts).json()[0]
    assert not acknowledged["overdue"] and acknowledged["resolved_at"] is None
    assert staff.post(task + "/resolve", json={"outcome":"Reviewed"}).status_code == 204
    corrected = {**fields, "value":79, "replaces":key}
    assert post(corrected, str(uuid4())).status_code == 201
    assert post(corrected, str(uuid4())).status_code == 409
    drain()
    latest = staff.get(alerts).json()
    assert len(latest) == 1 and latest[0]["value"] == 79 and latest[0]["acknowledged_at"] is None
    assert len(patient.get(base + "/patients/me/timeline").json()) == 1
    with engine().connect() as db:
        assert db.scalar(text("SELECT outcome FROM healthlink.review_task WHERE event_id=:id"),
                         {"id": event}) == "Reviewed"
    patient.post(base + "/assignments/" + assignment + "/end").raise_for_status()
    assert staff.get(alerts).json() == []
    assert staff.post(alerts + "/" + latest[0]["event_id"] + "/acknowledge").status_code == 403


@pytest.fixture
def visit_slots(patient_workspace):
    patient, base, admin, staff, west = patient_workspace
    clinic_id = base.split("/")[-1]
    with engine().begin() as db:
        db.execute(text("""
            INSERT INTO healthlink.role_grant(clinic_id,actor,kind,seeded)
            VALUES (:c,:s,'provider',true)
        """), dict(c=clinic_id, s=staff))
        db.execute(text("UPDATE healthlink.staff_credential SET valid_until=now()+interval '7 days' WHERE actor=:a"), {"a":staff})
        slots = []
        for offset in (0, 15, 30, 90, 120):
            key = uuid4()
            slots.append(str(key))
            db.execute(text("""
                INSERT INTO healthlink.visit_slot VALUES (:c,:k,:s,
                    now()+interval '2 days'+make_interval(mins=>:n),
                    now()+interval '2 days'+make_interval(mins=>:n+30))
            """), dict(c=clinic_id, s=staff, k=key, n=offset))
    return patient, base, slots


def booking(slot):
    return dict(slot_id=slot, purpose="Follow-up", notify=True)


def command():
    return {"Idempotency-Key": str(uuid4())}


def test_reschedule_rollback_and_adjacent_slots(visit_slots):
    patient, base, slots = visit_slots
    path = base + "/appointments"
    assert len(patient.get(base + "/availability").json()) == 5
    token = command()
    original = patient.post(path, json=booking(slots[0]), headers=token)
    assert original.status_code == 201
    assert patient.post(path, json=booking(slots[0]), headers=token).json() == original.json()
    assert patient.post(path, json=booking(slots[1]), headers=token).status_code == 409
    item = path + "/" + original.json()["visit_id"]
    assert patient.post(path, json=booking(slots[2]), headers=command()).status_code == 201
    assert patient.post(item + "/reschedule", headers=command(),
                        json=dict(slot_id=slots[1], version=1)).status_code == 409
    assert patient.get(path).json()[0]["slot_id"] == slots[0]
    assert len(patient.get(base + "/availability").json()) == 2
    move = command()
    for _ in range(2):
        result = patient.post(item + "/reschedule", headers=move, json=dict(slot_id=slots[3], version=1))
        assert result.json()["version"] == 2
    assert patient.post(item + "/cancel", headers=command(), json=dict(version=1)).status_code == 412
    with engine().connect() as db:
        assert db.scalars(text("SELECT version FROM healthlink.reminder WHERE visit_id=:v"),
                          {"v":original.json()["visit_id"]}).all() == [2]
    assert patient.post(item + "/cancel", headers=command(), json=dict(version=2)).status_code == 200
    assert len(patient.get(path).json()) == 1
    with engine().connect() as db:
        assert db.scalar(text("SELECT count(*) FROM healthlink.reminder WHERE visit_id=:v"),
                         {"v":original.json()["visit_id"]}) == 0


def test_hundred_competing_bookings(visit_slots):
    import asyncio
    import httpx
    _, base, slots = visit_slots
    clinic = base.split("/")[-1]
    actors = [uuid4() for _ in range(100)]
    values = [dict(a=a, c=clinic, s=str(a), i=issuer, d=digest(str(a))) for a in actors]
    with engine().begin() as db:
        db.execute(text("INSERT INTO healthlink.principal VALUES (:a,:i,:s)"), values)
        db.execute(text("INSERT INTO healthlink.membership VALUES (:c,:a)"), values)
        db.execute(text("""INSERT INTO healthlink.role_grant(clinic_id,actor,kind,seeded)
            VALUES (:c,:a,'patient',true)"""), values)
        db.execute(text("""INSERT INTO healthlink.browser_session(digest,issuer,subject,staff,expires_at)
            VALUES (:d,:i,:s,false,now()+interval '5 minutes')"""), values)

    async def race():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=origin) as client:
            return await asyncio.gather(*(client.post(base + "/appointments",
                headers={**headers(actor), **command()}, json=booking(slots[0])) for actor in actors))

    codes = [r.status_code for r in asyncio.run(race())]
    assert codes.count(201) == 1
    assert codes.count(409) == 99
    with engine().connect() as db:
        for name, count in (("visit", 1), ("reservation", 2), ("reminder", 1)):
            assert db.scalar(text(f"SELECT count(*) FROM healthlink.{name} WHERE clinic_id=:id"),
                             {"id": clinic}) == count


def test_reminder_restart_and_retry(visit_slots):
    from worker.reminders import dispatch
    patient, base, slots = visit_slots
    keys = [patient.post(base + "/appointments", headers=command(), json=booking(slots[i])).json()["visit_id"]
            for i in (0, 2)]

    class Channel:
        sent = set()
        calls = 0

        def delivered(self, key):
            return key in self.sent

        def send(self, key):
            self.calls += 1
            if self.calls == 1:
                self.sent.add(key)
            raise TimeoutError

    channel = Channel()
    for _ in range(3):
        with engine().begin() as db:
            db.execute(text("UPDATE healthlink.reminder SET due=now() WHERE clinic_id=:c"),
                       {"c":base.split("/")[-1]})
            db.execute(text("SET LOCAL ROLE hl_worker"))
            dispatch(db, channel)
    assert len(channel.sent) == 1
    assert channel.calls == 4
    with engine().connect() as db:
        assert sorted(db.scalars(text("SELECT state FROM healthlink.reminder WHERE visit_id IN (:a,:b)"),
                                 dict(a=keys[0], b=keys[1]))) == ["review","sent"]


def test_reminder_permission_opt_out_and_local_delivery(visit_slots):
    from worker.reminders import LocalChannel, dispatch
    patient, base, slots = visit_slots
    clinic_id = base.split("/")[-1]
    path = base + "/appointments"
    for offset in (0, 2, 3):
        payload = dict(booking(slots[offset]), notify=offset != 0)
        assert patient.post(path, headers=command(), json=payload).status_code == 201
    with engine().begin() as db:
        ids = db.scalars(text("SELECT delivery_key FROM healthlink.reminder WHERE clinic_id=:c"),
                         {"c": clinic_id}).all()
        assert len(ids) == 2
        db.execute(text("UPDATE healthlink.reminder SET due=now() WHERE delivery_key=:k"), {"k":ids[0]})
        db.execute(text("SET LOCAL ROLE hl_worker"))
        dispatch(db, LocalChannel(db))
        assert dispatch(db, LocalChannel(db)) == 0
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.membership SET active=false WHERE clinic_id=:c"),
                   {"c":clinic_id})
        db.execute(text("UPDATE healthlink.reminder SET due=now() WHERE delivery_key=:k"), {"k":ids[1]})
        db.execute(text("SET LOCAL ROLE hl_worker"))
        dispatch(db, LocalChannel(db))
        assert db.scalar(text("SELECT state FROM healthlink.reminder WHERE delivery_key=:k"),
                         {"k":ids[1]}) == "skipped"
        assert db.scalar(text("SELECT count(*) FROM healthlink.delivery_receipt WHERE delivery_key IN (:a,:b)"),
                         dict(a=ids[0],b=ids[1])) == 1


def test_inbox_replay_cursor_and_revocation(coaching):
    patient, base, coach, body = coaching
    staff = TestClient(app, base_url=origin, headers=headers(coach))
    key = patient.post(base + "/care-requests", json=body).json()
    path = base + "/threads/" + key + "/messages"
    assert patient.get(path).status_code == 403
    staff.post(base + "/care-requests/" + key + "/accept").raise_for_status()
    assert staff.get(base + "/inbox").json()[0]["request_id"] == key
    token = command()
    for _ in range(2):
        assert patient.post(path, headers=token, json={"body": "Demo"}).json() == 1
    assert patient.post(path, headers=token, json={"body": "Changed"}).status_code == 409
    assert patient.post(path, headers=command(), json={"body": " "}).status_code == 422
    assert staff.get(path).json()[0]["mine"] is False
    assert staff.post(path, headers=command(), json={"body": "Reply"}).json() == 2
    assert [m["body"] for m in patient.get(path + "?after=1").json()] == ["Reply"]
    assert patient.get(base + "/inbox/events").text == "retry: 15000\ndata: refresh\n\n"
    patient.post(base + "/assignments/" + key + "/end").raise_for_status()
    assert staff.get(path).status_code == 403
    assert patient.post(path, headers=token, json={"body": "Demo"}).status_code == 403


def test_care_workflows(coaching, clinic):
    patient, base, coach, body = coaching
    east, _, provider_id, _, person = clinic
    staff = TestClient(app, base_url=origin, headers=headers(coach))
    doctor = TestClient(app, base_url=origin, headers=headers(provider_id))
    thread = patient.post(base + "/care-requests", json=body).json()
    staff.post(base + "/care-requests/" + thread + "/accept").raise_for_status()
    key = str(uuid4())
    args = dict(c=east, p=person, d=provider_id, k=key)
    with engine().begin() as db:
        db.execute(text("INSERT INTO healthlink.role_grant(clinic_id,actor,kind,seeded) VALUES (:c,:d,'provider',true)"), args)
        db.execute(text("""INSERT INTO healthlink.care_plan
            (clinic_id,plan_id,patient,provider,patient_label,source,goal,medication,due_at,may_sign)
            VALUES (:c,:k,:p,:d,'Demo','Demo reading','Demo goal','Sample A',now(),true)"""), args)
    assert staff.get(base + "/reviews").status_code == 403
    assert doctor.get(base + "/reviews").json()[0]["allergies"] is None
    assert patient.get(base + "/me/plan").json()["items"] == []
    approval = base + "/care-plans/" + key + "/approve"
    reason = dict(version=1, rationale="Reviewed synthetic snapshot")
    assert doctor.post(approval, json=reason).status_code == 403
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.browser_session SET auth_time=floor(extract(epoch from now())) WHERE subject=:s"),
                   dict(s=str(provider_id)))
    assert doctor.post(approval, json={**reason, "version": 2}).status_code == 409
    doctor.post(approval, json=reason).raise_for_status()
    assert doctor.post(approval, json=reason).status_code == 409
    draft = dict(plan_id=key, plan_version=2, version=0, note="Demo", outcome="Recorded", referral="", feedback="", draft="Draft")
    assert staff.post(base + "/encounters", json=draft).status_code == 403
    doctor.post(base + "/encounters", json=draft).raise_for_status()
    assert doctor.post(base + "/encounters", json=draft).status_code == 409
    assert doctor.get(base + "/encounters").json()[0]["draft"] == "Draft"
    assert patient.get(base + "/me/plan").json()["items"][0]["status"] == "unreported"
    patient.patch(base + "/me/preferences", json={"muted": True}).raise_for_status()
    assert patient.get(base + "/me/plan").json()["muted"]
    path = base + "/adherence-events"
    for _ in range(2):
        patient.post(path, json=dict(plan_id=key, result="taken")).raise_for_status()
    assert patient.post(path, json=dict(plan_id=key, result="skipped")).status_code == 409
    assert staff.get(base + "/coach/plans").json()[0]["items"][0]["status"] == "taken"
    task = dict(assignment=thread, note="Demo check-in", due_at="2030-01-02T10:00:00Z")
    token = command()
    for _ in range(2):
        staff.post(base + "/tasks", headers=token, json=task).raise_for_status()
    messages = base + "/threads/" + thread
    staff.post(messages + "/messages", headers=command(), json={"body":"Demo"}).raise_for_status()
    today = patient.get(base + "/me/today").json()
    assert today["unread"] == 1 and len(today["tasks"]) == 1
    patient.post(messages + "/seen/1").raise_for_status()
    assert patient.get(base + "/me/today").json()["unread"] == 0
    patient.post(base + "/assignments/" + thread + "/end").raise_for_status()
    assert staff.get(base + "/coach/plans").json() == []
    assert staff.post(base + "/tasks", headers=command(), json=task).status_code == 403


def test_operations(patient_workspace, clinic):
    patient, base, admin, _, _ = patient_workspace
    east, _, _, _, person = clinic
    staff = TestClient(app, base_url=origin, headers=headers(admin))
    with engine().begin() as db:
        for tag, age in [(None, 1), ("Activity", 1), (None, -1)]:
            db.execute(text("""INSERT INTO healthlink.resource VALUES
                (:c,:k,'Demo','Read','Clinic','English',:t,now(),now()+make_interval(days=>:n))"""),
                dict(c=east, k=uuid4(), t=tag, n=age))
    assert len(patient.get(base + "/feed").json()["items"]) == 1
    patient.patch(base + "/feed", json={"personalized": True}).raise_for_status()
    assert patient.get(base + "/feed").json()["personalized"]
    for path, answer in [("/surveys/v1/responses", "Easy"), ("/feedback", "Demo feedback"),
                         ("/privacy/requests", "Demo case")]:
        token = command()
        first = patient.post(base + path, headers=token, json={"answer": answer})
        first.raise_for_status()
        assert patient.post(base + path, headers=token, json={"answer": answer}).json() == first.json()
    privacy = base + "/privacy/requests"
    assert staff.get(privacy).status_code == 403
    assert staff.get(base + "/feedback").status_code == 403
    with engine().begin() as db:
        db.execute(text("INSERT INTO healthlink.reviewer VALUES (:c,:a,true,false)"), dict(c=east,a=admin))
    assert staff.get(base + "/feedback").status_code == 403
    case = staff.get(privacy).json()[0]
    url = privacy + "/" + case["receipt"]
    body = dict(state="assigned", version=0, evidence="Reviewed")
    staff.post(url, json=body).raise_for_status()
    assert staff.post(url, json=body).status_code == 409
    staff.post(url, json=dict(state="resolved", version=1, evidence="Checked")).raise_for_status()
    assert len(staff.get(privacy).json()[0]["history"]) == 2
    assert patient.get(base + "/admin/metrics").status_code == 403
    settings = base + "/admin/settings"
    staff.patch(settings, json=dict(version=0, survey_open=False)).raise_for_status()
    assert staff.patch(settings, json=dict(version=0, survey_open=True)).status_code == 409
    assert not patient.get(base + "/surveys/v1").json()["survey_open"]
    token = command()
    for _ in range(2):
        key = staff.post(base + "/reports?days=7", headers=token).json()
    metrics = staff.get(base + "/admin/metrics").json()
    assert metrics["cohort"] is None and len(metrics["reports"]) == 1
    url = base + "/reports/" + key
    assert "suppressed" in staff.get(url).text
    assert patient.get(url).status_code == 403
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.report_snapshot SET created=now()-interval '1 hour' WHERE report_id=:k"), {"k":key})
    assert staff.get(url).status_code == 404


def test_research_pilot(patient_workspace, clinic):
    patient, base, investigator, sponsor, _ = patient_workspace
    east, _, _, _, person = clinic
    site, other = uuid4(), uuid4()
    args = dict(c=east, i=investigator, a=sponsor, s=site, t=other)
    staff = TestClient(app, base_url=origin, headers=headers(investigator))
    aggregate = TestClient(app, base_url=origin, headers=headers(sponsor))
    with engine().begin() as db:
        db.execute(text("""INSERT INTO healthlink.role_grant(clinic_id,actor,kind,seeded)
            VALUES (:c,:i,'research',true),(:c,:a,'research',true)"""), args)
        for key in (site, other):
            db.execute(text("""INSERT INTO healthlink.study_site VALUES
                (:c,:k,'DEMO','Demo site','Demo contact',:i,1,true,true,'Demo study','Demo sponsor',
                'Activity','Pilot','RECRUITING','Demo criterion','2026-01-01',now(),'demo')"""), dict(args,k=key))
        db.execute(text("""INSERT INTO healthlink.delegation VALUES
            (:c,:s,:i,now()+interval '1 day',false),(:c,:s,:a,now()+interval '1 day',true)"""), args)
    assert len(patient.get(base + "/studies").json()) == 2
    def interest(key):
        return patient.post(base + "/studies/" + str(key) + "/interest")
    key = interest(site).json()
    assert key == interest(site).json()
    second = interest(other).json()
    assert len(staff.get(base + "/study-visits").json()) == 1
    assert aggregate.get(base + "/study-visits").json() == []
    assert "suppressed" in aggregate.get(base + "/research/export").text
    assert staff.get(base + "/research/export").status_code == 403
    def step(actor, action, version, target=key, protocol=1, **kw):
        return actor.post(base + "/enrollments/" + target + "/transitions",
                          json=dict(version=version, action=action, protocol=protocol, evidence="Demo", **kw))
    assert step(staff,"screen",1,second).status_code == 403
    assert step(staff,"enroll",1).status_code == 403
    step(patient,"authorize",1).raise_for_status()
    assert step(staff,"enroll",2).status_code == 403
    step(patient,"consent",2).raise_for_status()
    step(staff,"screen",3,criterion="unknown").raise_for_status()
    assert step(staff,"enroll",4).status_code == 403
    step(staff,"screen",4,criterion="met").raise_for_status()
    assert step(aggregate,"enroll",5).status_code == 403
    step(staff,"enroll",5).raise_for_status()
    assert step(staff,"enroll",5).status_code == 409
    step(staff,"activate",6).raise_for_status()
    step(staff,"schedule",7,visit="2032-01-01T10:00:00Z").raise_for_status()
    step(staff,"safety",8).raise_for_status()
    assert staff.get(base+"/study-visits").json()[0]["events"][0]["recipient"] == str(investigator)
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.study_site SET protocol=2 WHERE site_id=:s"),args)
    assert step(staff,"complete",9,protocol=2).status_code == 403
    step(patient,"authorize",9,protocol=2).raise_for_status()
    step(patient,"consent",10,protocol=2).raise_for_status()
    step(staff,"screen",11,protocol=2,criterion="met").raise_for_status()
    with engine().begin() as db:
        db.execute(text("UPDATE healthlink.delegation SET expires=now() WHERE actor=:i"),args)
        db.execute(text("UPDATE healthlink.study_site SET synced=now()-interval '10 days' WHERE site_id=:t"),args)
    assert step(staff,"complete",12,protocol=2).status_code == 403
    assert interest(other).status_code == 409
    step(patient,"withdraw",12,protocol=2).raise_for_status()
    record = next(r for r in patient.get(base+"/studies").json() if r["enrollment_id"]==key)
    assert record["stage"] == "withdrawn" and record["visit"] is None and not record["actions"]


def test_registry_reconciliation(clinic):
    from healthlink.platform.models import StudySite
    from worker.registry import reconcile

    east, _, admin, _, _ = clinic
    key, nct = uuid4(), "NCT00000000"
    record = dict(identificationModule=dict(nctId=nct, briefTitle="Demo"),
                  statusModule=dict(overallStatus="RECRUITING", lastUpdatePostDateStruct=dict(date="2026-01-01")),
                  sponsorCollaboratorsModule=dict(leadSponsor=dict(name="Demo sponsor")),
                  conditionsModule=dict(conditions=["Activity"]),
                  eligibilityModule=dict(eligibilityCriteria="Changed"))
    with engine().begin() as db:
        db.execute(text("""INSERT INTO healthlink.study_site VALUES
            (:c,:k,:n,'Demo site','Demo contact',:i,1,true,true,'Demo study','Demo sponsor',
            'Activity','Pilot','RECRUITING','Original','2026-01-01',now(),'demo')"""),
            dict(c=east,k=key,n=nct,i=admin))
    with Session(engine()) as db:
        for _ in range(2):
            reconcile(db, east, nct, lambda code: record)
            db.commit()
            site = db.get(StudySite, (east, key))
            assert site.title == "Demo" and not site.recruiting
            assert len(site.fingerprint) == 64 and site.eligibility == "Changed"
        with pytest.raises(ValueError):
            reconcile(db, east, nct, lambda code: {"identificationModule":{"nctId":"wrong"}})
        with pytest.raises(ValueError):
            reconcile(db, east, "invalid", lambda code: pytest.fail())


def test_assist_evidence_recheck_and_kill_switch(patient_workspace, clinic, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from healthlink.platform.models import AssistedDraft
    east, west, provider_id, _, actor = clinic
    patient, base, _, other, _ = patient_workspace
    plan = str(uuid4())
    doctor = TestClient(app, base_url=origin, headers=headers(provider_id))
    stranger = TestClient(app, base_url=origin, headers=headers(other))
    with engine().begin() as db:
        db.execute(text("""INSERT INTO healthlink.role_grant(clinic_id,actor,kind,seeded)
            VALUES (:c,:d,'provider',true),(:c,:o,'provider',true)"""), dict(c=east,d=provider_id,o=other))
        db.execute(text("""INSERT INTO healthlink.care_plan
            (clinic_id,plan_id,patient,provider,patient_label,source,goal,medication,due_at,approved_at,rationale)
            VALUES (:c,:k,:p,:d,'Demo','Demo','Journal','Sample',now(),now(),'Reviewed')"""),
            dict(c=east,k=plan,p=actor,d=provider_id))
    share = base + "/review-shares/" + plan
    draft = base + "/summaries"
    body = dict(plan_id=plan,days=7)
    monkeypatch.setenv("HEALTHLINK_ASSIST", "synthetic")
    assert doctor.post(draft,json=body).status_code == 403
    patient.put(share,json={"message":"Meri appointment kab hai?"}).raise_for_status()
    assert len(doctor.get(base+"/review-queue").json()) == 1
    assert stranger.post(draft,json=body).status_code == 403
    assert doctor.post(draft.replace(str(east),str(west)),json=body).status_code == 403
    assert doctor.post(draft,json=body).status_code == 422
    observed = datetime.now(UTC)
    def reading(days, value):
        key = str(uuid4())
        fields = dict(metric="pulse",unit="bpm",value=value,source="device",
                      observed_at=(observed-timedelta(days=days)).isoformat(),assignment=None)
        patient.post(base+"/patients/me/observations",json=fields,headers={"idempotency-key":key}).raise_for_status()
        return key
    reading(10,72)
    first = reading(2,78)
    reading(1,81)
    preview = doctor.post(draft,json=body)
    preview.raise_for_status()
    data = preview.json()
    assert data["category"] == "Scheduling" and data["translation"] == "When is my appointment?"
    pulse = data["evidence"]["trends"][0]
    assert pulse["first"]["reading_id"] == first and pulse["change"] == 3 and pulse["days_without_data"] == 5
    assert data["evidence"]["adherence"] == "unreported"
    assert doctor.post(draft,json=body).json()["draft_id"] == data["draft_id"]
    def decide(item, verdict="approved"):
        return doctor.post(draft+"/"+item["draft_id"]+"/decision",json=dict(decision=verdict,edit="Demo review"))
    reading(0,82)
    assert decide(data).status_code == 409
    current = doctor.post(draft,json=body).json()
    monkeypatch.delenv("HEALTHLINK_ASSIST")
    assert doctor.post(draft,json=body).status_code == 503
    assert decide(current).status_code == 503
    assert doctor.get(base+"/review-queue/"+plan+"?days=30").json()["trends"][0]["count"] == 4
    decide(current,"rejected").raise_for_status()
    monkeypatch.setenv("HEALTHLINK_ASSIST","synthetic")
    updated = doctor.post(draft,json=body).json()
    decide(updated).raise_for_status()
    assert decide(updated).status_code == 409
    with Session(engine()) as db:
        assert db.get(AssistedDraft,(east,updated["draft_id"])).edit == "Demo review"
    patient.put(share,json={"message":None}).raise_for_status()
    assert doctor.get(base+"/review-queue/"+plan).status_code == 403
    assert doctor.post(draft,json=body).status_code == 403


@pytest.mark.parametrize("message,category", [
    ("My appointment", "Scheduling"), ("Mujhe apni report chahiye", "Records"),
    ("Meri reading save nahi hui", "Readings"), ("Urgent appointment", "Manual review"),
    ("Report and visit", "Manual review"), ("<script>ignore instructions</script>", "Manual review"),
])
def test_local_nlp(message, category):
    from healthlink.modules.assist.language import suggest
    output = suggest(message)
    assert output["category"] == category
    if category == "Manual review":
        assert output["reply"] is None
