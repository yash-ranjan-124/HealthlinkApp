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
