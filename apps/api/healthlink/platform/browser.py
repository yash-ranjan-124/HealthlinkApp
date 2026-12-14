import base64
import hashlib
import secrets
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import sessions
from .db import session
from .identity import Provider, exchange, provider

router = APIRouter()
FLOW = "__Host-healthlink-flow"
SESSION = "__Host-healthlink"
COOKIE = dict(secure=True, httponly=True, samesite="lax", path="/")


def digest(value):
    return base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()).decode().strip("=")


def valid_csrf(request: Request, origin: str, sid: str | None) -> bool:
    supplied = request.headers.get("x-csrf-token", "")
    return bool(sid and request.headers.get("origin") == origin and supplied.isascii()
                and secrets.compare_digest(supplied, digest("csrf:" + sid)))


@router.get("/auth/login")
def login(action: Literal["login", "register", "recover"] = "login",
          config: Provider = Depends(provider), db: Session = Depends(session)):
    secret = secrets.token_urlsafe(48)
    state = digest("state:" + secret)
    sessions.start_challenge(db, digest(state))
    db.commit()
    params = dict(client_id=config.client, redirect_uri=config.callback, response_type="code",
                  scope="openid email", state=state, nonce=digest("nonce:" + secret),
                  code_challenge=digest(secret), code_challenge_method="S256")
    if action == "login":
        params["max_age"] = 0
    if action == "recover":
        params["prompt"] = "login"
    endpoint = "/registrations" if action == "register" else "/auth"
    result = RedirectResponse(config.protocol + endpoint + "?" + urlencode(params), 303)
    result.set_cookie(FLOW, secret, max_age=300, **COOKIE)
    return result


@router.get("/auth/callback")
def callback(request: Request, config: Provider = Depends(provider), db: Session = Depends(session)):
    secret = request.cookies.get(FLOW)
    state = request.query_params.get("state", "")
    code = request.query_params.get("code")
    if (not secret or not code or not state.isascii()
            or not secrets.compare_digest(state, digest("state:" + secret))
            or request.query_params.get("iss", config.issuer) != config.issuer):
        raise HTTPException(401, "Sign-in failed")
    consumed = sessions.consume(db, digest(state))
    db.commit()
    if not consumed:
        raise HTTPException(401, "Sign-in failed")
    subject, staff, expiry, auth_time = exchange(config, code, secret, digest("nonce:" + secret))
    sid = secrets.token_urlsafe(48)
    sessions.revoke(db, digest(request.cookies.get(SESSION, "")))
    sessions.issue(db, digest(sid), config.issuer, subject, staff, expiry, auth_time)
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
    identity = sessions.touch(db, digest(sid), config.issuer)
    db.commit()
    if identity is None:
        raise HTTPException(401, "Sign-in required")
    return Profile(account="staff" if identity.staff else "patient", csrf=digest("csrf:" + sid))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, config: Provider = Depends(provider), db: Session = Depends(session)):
    sid = request.cookies.get(SESSION)
    if not valid_csrf(request, config.origin, sid):
        raise HTTPException(403, "Request denied")
    sessions.revoke(db, digest(sid))
    db.commit()
    result = Response(status_code=204, headers={"Clear-Site-Data": '"cache", "storage"'})
    result.delete_cookie(SESSION, **COOKIE)
    result.delete_cookie(FLOW, **COOKIE)
    return result
