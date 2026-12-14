import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from healthlink.main import app
from healthlink.platform import identity
from healthlink.platform.browser import FLOW, SESSION, digest
from healthlink.platform.db import engine

origin = "https://app.invalid"
issuer = "https://id.invalid/realms/demo"
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def browser(monkeypatch):
    for name, value in dict(APP_ORIGIN=origin, OIDC_ISSUER=issuer,
                            OIDC_CLIENT_ID="web", OIDC_AUDIENCE="api").items():
        monkeypatch.setenv(name, value)
    signer = SimpleNamespace(key=key.public_key())
    monkeypatch.setattr(identity, "keys", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda raw: signer))
    return TestClient(app, base_url=origin, follow_redirects=False)


def setup_login(browser, monkeypatch, id_changes=None, changes=None, typ="at+jwt"):
    start = browser.get("/auth/login")
    params = parse_qs(urlsplit(start.headers["location"]).query)
    assert params["redirect_uri"] == [origin + "/auth/callback"]
    assert params["code_challenge_method"] == ["S256"]
    now = int(time.time())
    common = dict(iss=issuer, sub="demo", exp=now + 290, iat=now)
    profile = dict(common, aud="web", nonce=params["nonce"][0],
                   email_verified=True, account_type="patient")
    access = dict(common, aud="api", client_id="web", jti="example")
    profile.update(id_changes or {})
    access.update(changes or {})

    def sign(values, kind):
        return jwt.encode(values, key, algorithm="RS256", headers={"kid": "demo", "typ": kind})

    def exchange(url, data, timeout):
        assert url == issuer + "/protocol/openid-connect/token"
        assert digest(data["code_verifier"]) == params["code_challenge"][0]
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
            "id_token": sign(profile, "JWT"), "access_token": sign(access, typ)})
    monkeypatch.setattr(identity.httpx, "post", exchange)
    return "/auth/callback?code=demo&state=" + params["state"][0]


def test_session(browser, monkeypatch):
    url = setup_login(browser, monkeypatch)
    flow = browser.cookies[FLOW]
    assert browser.get(url + "x").status_code == 401
    response = browser.get(url)
    assert response.status_code == 303
    assert response.headers["location"] == origin + "/start"
    cookie = response.headers.get_list("set-cookie")[-1]
    assert all(term in cookie for term in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
    assert "Domain=" not in cookie
    assert browser.get(url, headers={"cookie": FLOW + "=" + flow}).status_code == 401
    me = browser.get("/me")
    assert me.headers["cache-control"] == "no-store"
    assert me.json()["account"] == "patient"
    sid = browser.cookies[SESSION]
    csrf = me.json()["csrf"]
    assert browser.post("/auth/logout", headers={"origin": origin}).status_code == 403
    assert browser.post("/auth/logout", headers={"x-csrf-token": csrf}).status_code == 403
    assert browser.post("/auth/logout", headers={
        "origin": origin, "x-csrf-token": csrf}).status_code == 204
    assert browser.get("/me", headers={"cookie": SESSION + "=" + sid}).status_code == 401


@pytest.mark.parametrize("kwargs", [
    {"typ": "JWT"}, {"changes": {"aud": "other"}}, {"changes": {"iss": "wrong"}},
    {"changes": {"exp": 1}}, {"changes": {"sub": "other"}},
    {"changes": {"exp": int(time.time()) + 900}},
    {"id_changes": {"email_verified": False}}, {"id_changes": {"nonce": "wrong"}},
    {"id_changes": {"account_type": "staff"}},
])
def test_invalid_claims(browser, monkeypatch, kwargs):
    assert browser.get(setup_login(browser, monkeypatch, **kwargs)).status_code == 401
    assert browser.get("/me").status_code == 401


@pytest.mark.parametrize("field", ["expires_at", "touched_at"])
def test_timeout(browser, monkeypatch, field):
    url = setup_login(browser, monkeypatch, {"account_type": "staff", "amr": ["mfa"]})
    assert browser.get(url).status_code == 303
    assert browser.get("/me").json()["account"] == "staff"
    with engine().begin() as connection:
        connection.execute(text(f"UPDATE healthlink.browser_session SET {field}=now() - interval '3 minutes' WHERE digest=:d"),
                           {"d": digest(browser.cookies[SESSION])})
    assert browser.get("/me").status_code == 401


def test_recovery(browser):
    response = browser.get("/auth/login?action=recover")
    assert response.status_code == 303
    assert "prompt=login" in response.headers["location"]
    assert "email" not in response.text
    assert "/registrations?" in browser.get("/auth/login?action=register").headers["location"]


def test_rotation(browser, monkeypatch):
    assert browser.get(setup_login(browser, monkeypatch)).status_code == 303
    old = browser.cookies[SESSION]
    assert browser.get(setup_login(browser, monkeypatch)).status_code == 303
    assert old != browser.cookies[SESSION]
    assert browser.get("/me", headers={"cookie": SESSION + "=" + old}).status_code == 401
    assert browser.get("/me").status_code == 200


def test_missing_provider(browser, monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER")
    assert browser.get("/auth/login").status_code == 503
    assert browser.get("/me").status_code == 503


def test_wrong_key(browser, monkeypatch):
    url = setup_login(browser, monkeypatch)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(identity, "keys", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda raw: SimpleNamespace(key=other.public_key())))
    assert browser.get(url).status_code == 401
