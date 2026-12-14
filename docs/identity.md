# PT01 - Identity preview

[Back to setup](../README.md#run-locally) / [API routes](../apps/api/healthlink/platform/browser.py) / [Integration tests](../tests/test_identity.py)

## Try the flow

Run the [local stack](../README.md#run-locally) and open `/start`. Without a configured issuer, the preview displays a retry message and keeps the synthetic workspace available. No account or clinic permissions exist in the preview.

![Synthetic sign-in screen](screens/start.png)

To exercise sign-in with invented users, serve the web app and API behind one trusted HTTPS origin. Route `/auth/*`, `/me` and `/health/*` to FastAPI. Route `/start` to the web entry point. Disable request logging for callback URLs, authorization codes, cookies, headers and provider responses. Set these environment variables in the API process only.

| Setting | Example or requirement |
| --- | --- |
| APP_ORIGIN | https://app.example.invalid without trailing slash |
| OIDC_ISSUER | https://id.example.invalid/realms/demo with Keycloak-style endpoints |
| OIDC_CLIENT_ID | Public browser backend client, e.g. healthlink-web |
| OIDC_AUDIENCE | Distinct single API audience, e.g. healthlink-api |

The sample domains intentionally do not resolve. Configure an exact callback of `APP_ORIGIN/auth/callback`, authorization code flow, S256 PKCE and the openid and email scopes. Require provider-managed contact verification, resend limits, generic recovery responses and invitation-only staff setup. Enable the hosted Forgot password flow. Only the provider can set account type and authentication methods. Never let users edit these claims.

## Protocol contract

1. Sign-in creates a five-minute one-use state challenge in PostgreSQL. The browser receives an HTTP-only flow cookie. Registration redirects to the provider's registration page. Recovery prompts for login where the user chooses Forgot password.
2. FastAPI consumes the challenge and exchanges the code. Signing keys come from the configured realm's certs endpoint. Both tokens must be RS256 signed and have the expected issuer, subject, audience and lifetime.
3. The ID token must include the request nonce, boolean email_verified and account_type of patient or staff. Staff must also have mfa in the amr array. The access token requires an at+jwt or application/at+jwt header type, jti, matching client_id and a lifetime of at most 300 seconds. Configure the issuer to match this profile. Default realm settings may differ.
4. The API discards provider tokens. The browser receives an opaque Secure, HttpOnly, SameSite=Lax session cookie. The database stores its digest, issuer, subject, account class and timestamps. Reauthentication replaces the prior session. GET /me returns the account class and a session-bound CSRF value.
5. POST /auth/logout requires the exact Origin and X-CSRF-Token. Logout deletes the local session. The upstream provider session may remain active. Sessions expire after two minutes of inactivity or five minutes total, capped by token expiry. No refresh tokens are stored or used.

## Review boundaries

Run `uv run pytest tests/test_identity.py` with a migrated disposable database. These tests use temporary signing keys and simulated provider responses. Before a pilot, verify real issuer compatibility, MFA enrollment, recovery, resend cooldowns, key rollover, rate limiting, suspension events and provider logout. See [clinic policy and audit](tenancy.md) for the new scoped endpoints. Privileged step-up remains separate work. No patient records are accessible.

Platform owns this migration. Stop the API before running `uv run alembic downgrade 0001` on a disposable database. This destroys all clinic data, audit history, preview sessions and challenges. Restore the previous API at the same time or run `uv run alembic upgrade head` before restarting this version.

Protocol references include [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html), [JWT access token profile](https://www.rfc-editor.org/rfc/rfc9068.html) and [OAuth security practices](https://www.rfc-editor.org/rfc/rfc9700.html).
