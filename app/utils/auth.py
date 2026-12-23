"""Request authentication (details and threat model in app/security.py).

Widget: public key in the path + an allowed Origin + per-IP rate limit; everything except /config
also needs the session token /config handed out (header X-VA-Session).
Dashboard: a bearer token, either a user session ("us_...", app/accounts.py) for the business the
session is switched to, or the business's legacy dashboard key ("sk_...", acts as the owner).
Every dashboard request is then checked against the caller's role (ROLE_RULES below).
Platform admin (the SaaS operator): a user session whose user has platform_admin set.
"""
import re

from fastapi import Header, HTTPException, Request

from app.services import accounts
from app.models import db
from app.utils import security

LOCAL_HOSTS = security.LOCAL_HOSTS
# endpoint name (last path part) -> rate-limit kind
_KINDS = {"config": "config", "ping": "ping", "chat": "chat", "restore": "chat", "voice": "voice", "greeting": "greeting",
          "updates": "poll", "release": "chat", "callback": "call", "transcribe": "voice", "live": "listen"}


# (method, path regex, lowest role allowed). First match wins; otherwise GET -> rep, POST/PUT/PATCH -> manager
# (anything that changes the business), DELETE -> owner. A POST a rep may make is listed here by name, so a new
# endpoint is never open to reps by accident. Keep owner-only things here explicitly.
ROLE_RULES = [
    ("*", r"^/api/admin/(team|billing|keys|security|referrals?)(/|$)", "owner"),
    ("POST", r"^/api/admin/billing/(checkout|portal)$", "owner"),
    ("*", r"^/api/admin/voice/clone", "owner"),
    ("PATCH", r"^/api/admin/settings$", "owner"),
    ("PUT", r"^/api/admin/security$", "owner"),
    ("PATCH", r"^/api/admin/leads/[^/]+$", "rep"),          # reps work their leads; status changes checked in the handler
    ("POST", r"^/api/admin/(publish|crawl|recrawl|answers/approve-pack|verify)$", "manager"),
    ("POST", r"^/api/admin/profile/review/", "manager"),     # choosing which value of a business fact is true
    ("POST", r"^/api/admin/conversations/[^/]+/delete$", "manager"),   # a customer's deletion request
    ("POST", r"^/api/admin/unanswered/(dismiss|[^/]+/(dismiss|reopen))$", "manager"),
    ("POST", r"^/api/admin/bookings/[^/]+/cancel$", "manager"),
    ("POST", r"^/api/admin/(branding|voice)(/|$)", "manager"),
    ("POST", r"^/api/admin/handover/", "rep"),
    ("POST", r"^/api/admin/test/(chat|reset|speak)$", "rep"),          # trying the assistant out changes nothing
    ("POST", r"^/api/admin/answers$", "rep"),                           # a rep may add an answer (never change one)
    ("*", r"^/api/admin/telephony", "owner"),
]
_DEFAULT_ROLE = {"GET": "rep", "HEAD": "rep", "POST": "manager", "PUT": "manager", "PATCH": "manager", "DELETE": "owner"}


def needed_role(method, path):
    for m, pattern, role in ROLE_RULES:
        if (m == "*" or m == method) and re.search(pattern, path):
            return role
    return _DEFAULT_ROLE.get(method, "owner")


def tenant_for_admin(request: Request, authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    tenant, role, user_id = None, None, None
    if token.startswith("sk_"):
        tenant, role = db.tenants.find_one({"admin_token_hash": security.hash_token(token)}), "owner"
    elif token.startswith("us_"):
        s = accounts.session_for(token)
        if s and s.get("tenant_id") and s.get("impersonated_by"):   # a platform admin viewing as this business
            admin = accounts.users.find_one({"_id": s["impersonated_by"]}, {"platform_admin": 1, "disabled": 1})
            if admin and admin.get("platform_admin") and not admin.get("disabled"):
                tenant, role, user_id = db.tenants.find_one({"_id": s["tenant_id"]}), s.get("impersonated_role") or "owner", s["user_id"]
                request.state.impersonated_by = admin["_id"]
        elif s and s.get("tenant_id"):
            m = accounts.memberships.find_one({"tenant_id": s["tenant_id"], "user_id": s["user_id"]})
            if m:
                tenant, role, user_id = db.tenants.find_one({"_id": s["tenant_id"]}), m["role"], s["user_id"]
    if not tenant:
        security.check_login_attempts(security.client_ip(request))
        raise HTTPException(401, "Please log in again")
    if tenant.get("suspended"):
        raise HTTPException(403, "This account is suspended. Contact support.")
    if user_id and request.url.path != "/api/admin/me" and not getattr(request.state, "impersonated_by", None):
        # new sign-ups confirm their email before using the dashboard
        u = accounts.users.find_one({"_id": user_id}, {"email_verified": 1})
        if u and not accounts.email_verified(u):
            raise HTTPException(403, "email_unverified")
    request.state.role, request.state.user_id = role, user_id
    need = needed_role(request.method, request.url.path)
    operator_identity = (request.method == "PUT" and request.url.path == "/api/admin/identity"
                         and platform_operator(request))
    if not accounts.role_at_least(role, need) and not operator_identity:
        raise HTTPException(403, {"owner": "Only the business owner can do this.",
                                  "manager": "Ask a manager or the owner to do this."}[need])
    return tenant


def user_for_session(request: Request, authorization: str = Header(default="")):
    """Any logged-in user (no business needed): account and org switching endpoints."""
    s = accounts.session_for(authorization.removeprefix("Bearer ").strip())
    u = s and accounts.users.find_one({"_id": s["user_id"]})
    if not u or u.get("disabled"):
        security.check_login_attempts(security.client_ip(request))
        raise HTTPException(401, "Please log in again")
    request.state.session = s
    return u


def platform_admin(request: Request, authorization: str = Header(default="")):
    """The SaaS operator: a logged-in user with platform_admin set, on a session where the two-step code was entered
    (app/twofa.py). Without it: 403 two_factor_setup (not set up yet) or two_factor_required (enter the code)."""
    from app.utils import twofa
    u = user_for_session(request, authorization)
    if not u.get("platform_admin"):
        raise HTTPException(403, "Platform admins only")
    if request.state.session.get("impersonated_by"):
        # a "view as" session is for one business's dashboard only: viewing as a platform admin (say the main one)
        # never opens the platform admin as them
        raise HTTPException(403, "Platform admins only")
    if twofa.required() and not request.state.session.get("mfa"):
        raise HTTPException(403, "two_factor_required" if u.get("totp_sealed") else "two_factor_setup")
    return u


def tenant_for_widget(request: Request, key: str):
    tenant = db.tenants.find_one({"public_key": key})
    if not tenant:
        raise HTTPException(404, "Unknown agent key")
    if tenant.get("suspended"):         # suspension stops the public assistant too (live calls: app/voice/call.py watchdog)
        raise HTTPException(403, "This assistant isn't available right now.")
    ip, path = security.client_ip(request), request.url.path
    kind = _KINDS.get(path.rstrip("/").rsplit("/", 1)[-1], "config")
    security.rate_limit(tenant, kind, ip, path)
    host = security.check_origin(tenant, request.headers.get("origin"), request.headers.get("referer"), ip, path)
    # Not live before the first payment: it answers in our dashboard (test playground) and on localhost,
    # not on the business's own website. /ping still works, so the dashboard can see it's been installed.
    if host not in security.LOCAL_HOSTS and host != security.own_host() and not path.rstrip("/").endswith("/ping"):
        from app.services.billing import entitlements
        if not entitlements.can_go_live(tenant):
            raise HTTPException(402, "This assistant isn't live yet: the business needs to choose a plan.")
    if kind != "config":
        security.check_session(tenant, host, request.headers.get("x-va-session"), ip, path)
    request.state.page_host = host
    return tenant


def platform_operator(request: Request):
    """A verified platform administrator, including a validated business-view session."""
    if getattr(request.state, "impersonated_by", None):
        return True  # tenant_for_admin revalidates the operator on every request
    if not getattr(request.state, "user_id", None):
        return False
    try:
        platform_admin(request, request.headers.get("authorization", ""))
        return True
    except HTTPException:
        return False


conversation_diagnostics = platform_operator
