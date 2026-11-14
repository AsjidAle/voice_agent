"""Request authentication (details and threat model in app/security.py).

Widget: public key in the path + an allowed Origin + per-IP rate limit; everything except /config
also needs the session token /config handed out (header X-VA-Session).
Dashboard: the owner's admin token as a bearer token, checked against its stored hash.
"""
from fastapi import Header, HTTPException, Request

from . import db, security

LOCAL_HOSTS = security.LOCAL_HOSTS
# endpoint name (last path part) -> rate-limit kind
_KINDS = {"config": "config", "ping": "ping", "chat": "chat", "voice": "voice", "greeting": "greeting"}


def tenant_for_admin(request: Request, authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    tenant = db.tenants.find_one({"admin_token_hash": security.hash_token(token)}) if token.startswith("sk_") else None
    if not tenant:
        security.check_login_attempts(security.client_ip(request))
        raise HTTPException(401, "Invalid or missing admin token")
    return tenant


def tenant_for_widget(request: Request, key: str):
    tenant = db.tenants.find_one({"public_key": key})
    if not tenant:
        raise HTTPException(404, "Unknown agent key")
    ip, path = security.client_ip(request), request.url.path
    kind = _KINDS.get(path.rstrip("/").rsplit("/", 1)[-1], "config")
    security.rate_limit(tenant, kind, ip, path)
    host = security.check_origin(tenant, request.headers.get("origin"), request.headers.get("referer"), ip, path)
    if kind != "config":
        security.check_session(tenant, host, request.headers.get("x-va-session"), ip, path)
    request.state.page_host = host
    return tenant
