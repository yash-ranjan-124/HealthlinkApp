"""Trusted provider configuration and distinct ID/access token validation."""
import os
import time
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

import httpx
import jwt
from fastapi import HTTPException


@dataclass(frozen=True)
class Provider:
    origin: str
    issuer: str
    client: str
    audience: str

    @property
    def callback(self):
        return self.origin + "/auth/callback"

    @property
    def protocol(self):
        return self.issuer + "/protocol/openid-connect"


def provider():
    try:
        config = Provider(*(os.environ[name] for name in (
            "APP_ORIGIN", "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_AUDIENCE"
        )))
        for url in (config.origin, config.issuer):
            parts = urlsplit(url)
            if (parts.scheme != "https" or not parts.hostname or parts.username
                    or parts.query or parts.fragment or url.endswith("/")):
                raise ValueError
        if (urlsplit(config.origin).path or not config.client or not config.audience
                or config.client == config.audience):
            raise ValueError
        return config
    except (KeyError, ValueError):
        raise HTTPException(503, "Sign-in unavailable") from None


@lru_cache
def keys(config):
    return jwt.PyJWKClient(config.protocol + "/certs", timeout=4, lifespan=300)


def decode(raw, config, access=False):
    header = jwt.get_unverified_header(raw)
    types = {"at+jwt", "application/at+jwt"} if access else {"JWT", None}
    if header.get("typ") not in types or header.get("alg") != "RS256" or not header.get("kid"):
        raise ValueError
    key = keys(config).get_signing_key_from_jwt(raw).key
    required = ["iss", "aud", "sub", "exp", "iat"]
    if access:
        required += ["jti", "client_id"]
    claims = jwt.decode(raw, key, algorithms=["RS256"], issuer=config.issuer,
                        audience=config.audience if access else config.client,
                        options={"require": required, "strict_aud": True})
    if not claims["sub"] or claims["exp"] <= claims["iat"]:
        raise ValueError
    if access and (claims["client_id"] != config.client or claims["exp"] - claims["iat"] > 300):
        raise ValueError
    return claims


def exchange(config, code, verifier, nonce):
    try:
        response = httpx.post(config.protocol + "/token", timeout=5, data={
            "client_id": config.client, "grant_type": "authorization_code",
            "redirect_uri": config.callback, "code": code, "code_verifier": verifier,
        })
        response.raise_for_status()
        tokens = response.json()
        identity = decode(tokens["id_token"], config)
        access = decode(tokens["access_token"], config, access=True)
        if (identity["nonce"] != nonce or identity["sub"] != access["sub"]
                or identity.get("azp", config.client) != config.client
                or identity.get("email_verified") is not True):
            raise ValueError
        kind = identity["account_type"]
        if kind not in ("patient", "staff"):
            raise ValueError
        if kind == "staff":
            methods = identity.get("amr")
            if not isinstance(methods, list) or "mfa" not in methods:
                raise ValueError
        expiry = min(identity["exp"], access["exp"], int(time.time()) + 300)
        when = identity.get("auth_time")
        fresh = when if type(when) is int and 0 < when <= identity["iat"] else None
        return identity["sub"], kind == "staff", expiry, fresh
    except (jwt.PyJWTError, httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError, AttributeError):
        raise HTTPException(401, "Sign-in failed") from None
