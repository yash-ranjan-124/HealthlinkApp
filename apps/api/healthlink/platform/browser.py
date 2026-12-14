import base64
import hashlib
import secrets
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import session
from .identity import Provider, exchange, provider

router = APIRouter()
FLOW = "__Host-healthlink-flow"
SESSION = "__Host-healthlink"
COOKIE = dict(secure=True, httponly=True, samesite="lax", path="/")


def digest(value):
    return base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()).decode().strip("=")


@router.get("/auth/login")
def login(action: Literal["login", "register", "recover"] = "login",
          config: Provider = Depends(provider), db: Session = Depends(session)):
    secret = secrets.token_urlsafe(48)
    state = digest("state:" + secret)
    db.execute(text("DELETE FROM healthlink.challenge WHERE expires_at <= now()"))
    db.execute(text("DELETE FROM healthlink.browser_session WHERE expires_at <= now()"))
    db.execute(text("INSERT INTO healthlink.challenge (digest) VALUES (:digest)"),
               {"digest": digest(state)})
    db.commit()
    params = dict(client_id=config.client, redirect_uri=config.callback, response_type="code",
                  scope="openid email", state=state, nonce=digest("nonce:" + secret),
                  code_challenge=digest(secret), code_challenge_method="S256")
    if action == "recover":
        params["prompt"] = "login"
    endpoint = "/registrations" if action == "register" else "/auth"
    result = RedirectResponse(config.protocol + endpoint + "?" + urlencode(params), 303)
    result.set_cookie(FLOW, secret, max_age=300, **COOKIE)
    return result


def revoke(db, request):
    db.execute(text("DELETE FROM healthlink.browser_session WHERE digest=:digest"),
               {"digest": digest(request.cookies.get(SESSION, ""))})


@router.get("/auth/callback")
def callback(request: Request, config: Provider = Depends(provider), db: Session = Depends(session)):
    secret = request.cookies.get(FLOW)
    state = request.query_params.get("state", "")
    code = request.query_params.get("code")
    if (not secret or not code or not state.isascii()
            or not secrets.compare_digest(state, digest("state:" + secret))
            or request.query_params.get("iss", config.issuer) != config.issuer):
        raise HTTPException(401, "Sign-in failed")
    consumed = db.scalar(text("""
        DELETE FROM healthlink.challenge WHERE digest=:digest AND expires_at > now()
        RETURNING digest
    """), {"digest": digest(state)})
    db.commit()
    if not consumed:
        raise HTTPException(401, "Sign-in failed")
    subject, staff, expiry = exchange(config, code, secret, digest("nonce:" + secret))
    sid = secrets.token_urlsafe(48)
    revoke(db, request)
    db.execute(text("""
        INSERT INTO healthlink.browser_session (digest, issuer, subject, staff, expires_at)
        VALUES (:digest, :issuer, :subject, :staff, to_timestamp(:expiry))
    """), dict(digest=digest(sid), issuer=config.issuer, subject=subject, staff=staff, expiry=expiry))
    db.commit()
    result = RedirectResponse(config.origin + "/start", 303)
    result.delete_cookie(FLOW, **COOKIE)
    result.set_cookie(SESSION, sid, max_age=300, **COOKIE)
    return result


class Profile(BaseModel):
    account: Literal["staff", "patient"]
    csrf: str


@router.get("/me")
def me(request: Request, config: Provider = Depends(provider), db: Session = Depends(session)) -> Profile:
    sid = request.cookies.get(SESSION, "")
    staff = db.scalar(text("""
        UPDATE healthlink.browser_session SET touched_at=now()
        WHERE digest=:digest AND issuer=:issuer AND expires_at > now()
          AND touched_at > now() - interval '2 minutes'
        RETURNING staff
    """), dict(digest=digest(sid), issuer=config.issuer))
    db.commit()
    if staff is None:
        raise HTTPException(401, "Sign-in required")
    return Profile(account="staff" if staff else "patient", csrf=digest("csrf:" + sid))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, config: Provider = Depends(provider), db: Session = Depends(session)):
    sid = request.cookies.get(SESSION)
    supplied = request.headers.get("x-csrf-token", "")
    if (not sid or request.headers.get("origin") != config.origin or not supplied.isascii()
            or not secrets.compare_digest(supplied, digest("csrf:" + sid))):
        raise HTTPException(403, "Request denied")
    revoke(db, request)
    db.commit()
    result = Response(status_code=204, headers={"Clear-Site-Data": '"cache", "storage"'})
    result.delete_cookie(SESSION, **COOKIE)
    result.delete_cookie(FLOW, **COOKIE)
    return result
