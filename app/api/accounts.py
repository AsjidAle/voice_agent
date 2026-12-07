"""Login, sessions, switching business, and the owner's team page (app/accounts.py has the model)."""
import hashlib
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import BackgroundTasks, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import accounts, config, db, email_template, login_guard, notify, security, twofa
from ..auth import tenant_for_admin, user_for_session

router = ApiRouter()

RoleName = Literal["owner", "manager", "rep"]


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class SwitchIn(BaseModel):
    tenant_id: str


class PasswordIn(BaseModel):
    current: str = Field("", max_length=200)
    new: str = Field(max_length=200)


class ForgotIn(BaseModel):
    email: str = Field(max_length=200)


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(max_length=200)


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


class OwnerLoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)
    name: str = Field("", max_length=80)


class TeamSettingsIn(BaseModel):
    multi_user: bool


class InviteIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=80)
    role: RoleName = "rep"


class MemberPatch(BaseModel):
    role: RoleName


def _session_view(user, tenant_id):
    orgs = accounts.orgs_for(user["_id"])
    return {"user": accounts.public_user(user), "orgs": orgs, "tenant_id": tenant_id,
            "invites": accounts.invites_for(user["_id"]),
            "role": next((o["role"] for o in orgs if o["tenant_id"] == tenant_id), None)}


# ---------- login ----------

@router.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    email = (body.email or "").strip().lower()
    keys = (login_guard.account_key(email), login_guard.address_key(security.client_ip(request)))
    login_guard.check(*keys)          # before the password: a locked account stays locked, even for the right one
    u = accounts.users.find_one({"email": email})
    ok = accounts.check_password(body.password, (u or {}).get("password_hash") or accounts.dummy_hash())
    if not u or u.get("disabled") or not ok:
        login_guard.failed(*keys)
        raise HTTPException(401, "Wrong email or password")
    login_guard.cleared(keys[0])
    u = accounts.flag_if_leaked(u, body.password)   # leaked since it was chosen: change it before going on
    orgs = accounts.orgs_for(u["_id"])
    tenant_id = orgs[0]["tenant_id"] if orgs else None
    accounts.users.update_one({"_id": u["_id"]}, {"$set": {"last_login_at": db.now()}})
    return {"token": accounts.new_session(u["_id"], tenant_id), **_session_view(u, tenant_id)}


@router.post("/api/auth/logout")
def logout(authorization: str = Header(default="")):
    accounts.end_session(authorization.removeprefix("Bearer ").strip())
    return {"ok": True}


@router.get("/api/auth/me")
def auth_me(request: Request, user=Depends(user_for_session)):
    return _session_view(user, request.state.session.get("tenant_id"))


class TwoFactorIn(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class TwoFactorSetupIn(BaseModel):
    email_code: str = Field(min_length=6, max_length=12)
    code: str = Field(min_length=6, max_length=12)


def _not_viewing_as(request):
    if request.state.session.get("impersonated_by"):
        raise HTTPException(403, "Not while viewing as a business")


@router.get("/api/auth/invites")
def my_invites(user=Depends(user_for_session)):
    return {"invites": accounts.invites_for(user["_id"])}


@router.post("/api/auth/invites/{invite_id}/accept")
def accept_invite(invite_id: str, request: Request, user=Depends(user_for_session)):
    """Join the business; this login then opens it."""
    _not_viewing_as(request)
    tid = accounts.accept_invite(invite_id, user["_id"])
    accounts.sessions.update_one({"_id": request.state.session["_id"]}, {"$set": {"tenant_id": tid}})
    return _session_view(user, tid)


@router.post("/api/auth/invites/{invite_id}/decline")
def decline_invite(invite_id: str, request: Request, user=Depends(user_for_session)):
    _not_viewing_as(request)
    accounts.decline_invite(invite_id, user["_id"])
    return {"invites": accounts.invites_for(user["_id"])}


@router.get("/api/auth/2fa")
def two_factor_status(request: Request, user=Depends(user_for_session)):
    return twofa.status(user, request.state.session)


@router.post("/api/auth/2fa/setup")
def two_factor_setup(request: Request, user=Depends(user_for_session)):
    """Start: a new secret for the authenticator app, and a code emailed to the account."""
    _not_viewing_as(request)
    return twofa.start_setup(user)


@router.post("/api/auth/2fa/setup/finish")
def two_factor_setup_finish(body: TwoFactorSetupIn, request: Request, user=Depends(user_for_session)):
    _not_viewing_as(request)
    twofa.finish_setup(user, request.state.session, body.email_code, body.code)
    return {"ok": True}


@router.post("/api/auth/2fa/verify")
def two_factor_verify(body: TwoFactorIn, request: Request, user=Depends(user_for_session)):
    """The code from the app, for this login (platform admin access needs it)."""
    _not_viewing_as(request)
    twofa.verify(user, request.state.session, body.code)
    return {"ok": True}


@router.post("/api/auth/switch")
def switch(body: SwitchIn, request: Request, user=Depends(user_for_session)):
    if request.state.session.get("impersonated_by"):
        raise HTTPException(403, "Stop viewing as this business first, then open another one from the platform admin.")
    if not accounts.memberships.find_one({"tenant_id": body.tenant_id, "user_id": user["_id"]}):
        raise HTTPException(403, "You're not part of that business")
    accounts.sessions.update_one({"_id": request.state.session["_id"]}, {"$set": {"tenant_id": body.tenant_id}})
    return _session_view(user, body.tenant_id)


@router.post("/api/auth/password")
def change_password(body: PasswordIn, request: Request, user=Depends(user_for_session)):
    if request.state.session.get("impersonated_by"):
        raise HTTPException(403, "You're viewing as this person: you can't change their password.")
    if not user.get("must_change_password") and not accounts.check_password(body.current, user.get("password_hash")):
        raise HTTPException(403, "Your current password isn't right")
    accounts.check_new_password(body.new)
    if accounts.check_password(body.new, user.get("password_hash")):
        raise HTTPException(422, "Choose a password you haven't used here before")
    accounts.users.update_one({"_id": user["_id"]}, {"$set": {"password_hash": accounts.hash_password(body.new),
                                                             "must_change_password": False}, "$unset": {"password_reason": ""}})
    # every other device is logged out: whoever knew the old password (or holds an old login) is out too
    ended = accounts.sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": request.state.session["_id"]}}).deleted_count
    return {"ok": True, "other_sessions_ended": ended}


# ---------- confirming the email after sign-up ----------

@router.post("/api/auth/verify-email")
def verify_email(body: CodeIn, request: Request, user=Depends(user_for_session)):
    if not security.limiter.allow(f"verify:{user['_id']}", 10):
        raise HTTPException(429, "Too many attempts. Try again in a minute.")
    accounts.check_email_code(user, body.code)
    return {"ok": True}


@router.post("/api/auth/verify-email/resend")
def resend_email_code(request: Request, background_tasks: BackgroundTasks, user=Depends(user_for_session)):
    if accounts.email_verified(user):
        return {"ok": True, "already": True}
    if not security.limiter.allow(f"verify-send:{user['_id']}", 1) or not security.limiter.allow(f"verify-send-ip:{security.client_ip(request)}", 5):
        raise HTTPException(429, "Wait a minute before asking for another code.")
    # Send verification email out of the request lifecycle
    accounts.send_email_code(user, request.state.session.get("tenant_id"), background_tasks=background_tasks)
    return {"ok": True}


# ---------- forgotten password: a one-time link by email ----------

RESET_MINUTES = 60


def _reset_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _wait_words(seconds):
    mins = max(1, -(-int(seconds) // 60))
    return f"{mins} minute{'s' if mins != 1 else ''}" if mins < 120 else f"{round(mins / 60)} hours"


@router.post("/api/auth/forgot")
def forgot_password(body: ForgotIn, request: Request, background_tasks: BackgroundTasks):
    """Email a reset link. Always answers the same, and as fast, whether or not the email has an account: the request
    only checks the limits; finding the account, making the link and sending it happen after the answer.

    Limits (in the database, so a restart doesn't reset them), counted for every email typed, registered or not, so
    a refusal never tells anyone who has an account:
      per email address  1 a minute, 3 an hour, 6 a day   (accounts.RESET_EMAIL_LIMITS)
      per client address 20 an hour, 60 a day             (accounts.RESET_IP_LIMITS), plus 5 a minute in memory"""
    ip, email = security.client_ip(request), accounts.normal_email(body.email or "")
    if not security.unlimited(ip):
        if not security.limiter.allow(f"forgot:{ip}", 5):
            raise HTTPException(429, "Too many requests. Try again in a minute.")
        wait = accounts.reset_slot(f"ip:{ip}", accounts.RESET_IP_LIMITS)
        if wait:
            raise HTTPException(429, f"Too many reset requests from here. Try again in {_wait_words(wait)}.")
        wait = accounts.reset_slot(accounts.reset_email_key(email), accounts.RESET_EMAIL_LIMITS)
        if wait:
            raise HTTPException(429, "A reset link was asked for this email a moment ago. If there's an account, check "
                                     f"its inbox and spam folder, or ask again in {_wait_words(wait)}.")
    background_tasks.add_task(_email_reset_link, email)
    return {"ok": True}


def _email_reset_link(email):
    """After the answer has gone: if the email has a working account, replace its reset link and email the new one."""
    u = accounts.users.find_one({"email": email})
    if not u or u.get("disabled"):
        return
    token = secrets.token_urlsafe(32)
    accounts.password_resets.delete_many({"user_id": u["_id"]})   # only the newest link works
    accounts.password_resets.insert_one({"_id": _reset_hash(token), "user_id": u["_id"],
                                         "expires_at": db.now() + timedelta(minutes=RESET_MINUTES)})
    link = f"{config.PUBLIC_URL.rstrip('/')}/reset#{token}"   # in the #fragment: never sent to servers or logs
    orgs = accounts.orgs_for(u["_id"])
    name = (u.get("name") or "").split(" ")[0]
    notify.send(
        {"_id": orgs[0]["tenant_id"] if orgs else None},
        "email",
        u["email"],
        f"Reset your {config.BRAND_NAME} password",
        f"Hi{' ' + name if name else ''},\n\n"
        f"Someone (hopefully you) asked to reset the password for {u['email']}.\n"
        f"Choose a new password here (the link works once, for {RESET_MINUTES} minutes):\n\n{link}\n\n"
        "If you didn't ask for this, you can ignore this email: your password stays the same.\n\n"
        f"{config.BRAND_NAME}",
        html=email_template.password_reset(name, u["email"], link, RESET_MINUTES, number=accounts.customer_number(u)),
        kind="account",
    )


@router.post("/api/auth/reset")
def reset_password(body: ResetIn, request: Request):
    """Set a new password from an emailed link, log out every other device, and log in here."""
    if not security.limiter.allow(f"reset:{security.client_ip(request)}", 10):
        raise HTTPException(429, "Too many attempts. Try again in a minute.")
    doc = accounts.password_resets.find_one_and_delete({"_id": _reset_hash(body.token)})
    if not doc or doc["expires_at"] < db.now():
        raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")
    u = accounts.users.find_one({"_id": doc["user_id"]})
    if not u or u.get("disabled"):
        raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")
    accounts.check_new_password(body.password)
    accounts.users.update_one({"_id": u["_id"]}, {"$set": {"password_hash": accounts.hash_password(body.password),
                                                          "must_change_password": False, "last_login_at": db.now(),
                                                          "email_verified": True},   # the link proved the address
                                                 "$unset": {"password_reason": ""}})
    accounts.end_all_sessions(u["_id"])
    login_guard.cleared(login_guard.account_key(u["email"]))   # the link proved the email: lift a lock on it
    orgs = accounts.orgs_for(u["_id"])
    tenant_id = orgs[0]["tenant_id"] if orgs else None
    return {"token": accounts.new_session(u["_id"], tenant_id), **_session_view(u, tenant_id)}


# ---------- the owner's own login (for businesses that started with just the dashboard key) ----------

@router.post("/api/admin/account/login")
def set_owner_login(body: OwnerLoginIn, request: Request, tenant=Depends(tenant_for_admin)):
    """Give the owner an email + password for this business (the sk_ key keeps working)."""
    if request.state.role != "owner":
        raise HTTPException(403, "Only the business owner can do this.")
    email = accounts.normal_email(body.email)
    u = accounts.users.find_one({"email": email})
    if u:
        if not accounts.check_password(body.password, u.get("password_hash")):
            raise HTTPException(409, "That email already has an account. Enter its password to link it.")
    else:
        u = accounts.create_user(email, body.password, name=body.name)
    if not accounts.memberships.find_one({"tenant_id": tenant["_id"], "user_id": u["_id"]}):
        accounts.add_member(tenant["_id"], u["_id"], "owner")
    return {"ok": True, "email": email}


# ---------- team ----------

def _team(tenant):
    ms = list(accounts.memberships.find({"tenant_id": tenant["_id"]}))
    us = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": [m["user_id"] for m in ms]}})}
    members = [{"id": m["_id"], "user_id": m["user_id"], "email": us[m["user_id"]]["email"], "name": us[m["user_id"]].get("name") or "",
                "role": m["role"], "joined_at": m["created_at"], "last_login_at": us[m["user_id"]].get("last_login_at"),
                "pending": bool(us[m["user_id"]].get("must_change_password")) and us[m["user_id"]].get("password_reason") != "leaked"} for m in ms if m["user_id"] in us]
    order = {"owner": 0, "manager": 1, "rep": 2}
    members.sort(key=lambda x: (order[x["role"]], x["email"]))
    team = tenant.get("team") or {}
    inv = list(accounts.invites.find({"tenant_id": tenant["_id"], "expires_at": {"$gt": db.now()}}))
    iu = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": [i["user_id"] for i in inv]}}, {"email": 1, "name": 1})}
    invites = [{"id": i["_id"], "email": iu[i["user_id"]]["email"], "name": iu[i["user_id"]].get("name") or "",
                "role": i["role"], "sent_at": i["created_at"]} for i in inv if i["user_id"] in iu]
    return {"multi_user": bool(team.get("multi_user")), "members": members, "invites": invites,
            "limit": team.get("seat_limit"), "roles": {
                "owner": "Everything, including deleting things, billing and the team",
                "manager": "Create and change things; can't delete",
                "rep": "Can add answers, try the assistant and work their leads; can't change settings or delete"}}


def _out(doc):
    from ..services.common import out
    return out(doc)


@router.get("/api/admin/team")
def get_team(tenant=Depends(tenant_for_admin)):
    return _out(_team(tenant))


@router.put("/api/admin/team/settings")
def team_settings(body: TeamSettingsIn, tenant=Depends(tenant_for_admin)):
    """Multiple users are opt-in: the owner switches them on (and can switch back off)."""
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"team.multi_user": body.multi_user,
                                                           "team.changed_at": db.now()}})
    return _out(_team(db.tenants.find_one({"_id": tenant["_id"]})))


@router.post("/api/admin/team/invite")
def invite(body: InviteIn, request: Request, tenant=Depends(tenant_for_admin)):
    team = _team(tenant)
    if not team["multi_user"]:
        raise HTTPException(409, "Turn on team members first")
    if team["limit"] and len(team["members"]) + len(team["invites"]) >= team["limit"]:
        raise HTTPException(402, f"Your plan includes {team['limit']} users. Upgrade to add more.")
    email = accounts.normal_email(body.email)
    u = accounts.users.find_one({"email": email})
    if u:      # an existing account is never added silently: they accept the invitation when they log in
        accounts.invite_existing(tenant["_id"], u["_id"], body.role, invited_by=request.state.user_id)
        return {**_out(_team(tenant)), "temp_password": None, "email": email,
                "message": "They already have an account: they'll see your invitation when they log in, and join once they accept."}
    u = accounts.create_user(email, None, name=body.name)
    temp = u.pop("temp_password", None)
    accounts.add_member(tenant["_id"], u["_id"], body.role, invited_by=request.state.user_id)
    return {**_out(_team(tenant)), "temp_password": temp, "email": email,
            "message": "Share the email and this one-time password with them. They'll choose their own when they log in."}


@router.delete("/api/admin/team/invites/{invite_id}")
def cancel_invite(invite_id: str, tenant=Depends(tenant_for_admin)):
    accounts.invites.delete_one({"_id": invite_id, "tenant_id": tenant["_id"]})
    return _out(_team(tenant))


def _owner_only_by_owner(request, m):
    """A platform admin viewing as a business can't change or remove the main platform admin there."""
    by = getattr(request.state, "impersonated_by", None)
    if by and accounts.is_platform_owner(m["user_id"]) and not accounts.is_platform_owner(by):
        raise HTTPException(403, "This is the main platform admin's account: only they can change it.")


@router.patch("/api/admin/team/{member_id}")
def change_role(member_id: str, body: MemberPatch, request: Request, tenant=Depends(tenant_for_admin)):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant["_id"]})
    if not m:
        raise HTTPException(404, "Not found")
    _owner_only_by_owner(request, m)
    if m["role"] == "owner" and body.role != "owner" and \
            accounts.memberships.count_documents({"tenant_id": tenant["_id"], "role": "owner"}) <= 1:
        raise HTTPException(409, "A business needs at least one owner")
    accounts.memberships.update_one({"_id": member_id}, {"$set": {"role": body.role}})
    return _out(_team(tenant))


@router.delete("/api/admin/team/{member_id}")
def remove_member(member_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant["_id"]})
    if not m:
        raise HTTPException(404, "Not found")
    _owner_only_by_owner(request, m)
    if m["role"] == "owner" and accounts.memberships.count_documents({"tenant_id": tenant["_id"], "role": "owner"}) <= 1:
        raise HTTPException(409, "A business needs at least one owner")
    accounts.memberships.delete_one({"_id": member_id})
    accounts.sessions.delete_many({"user_id": m["user_id"], "tenant_id": tenant["_id"]})
    return _out(_team(tenant))
