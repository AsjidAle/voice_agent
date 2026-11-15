"""Login, sessions, switching business, and the owner's team page (app/accounts.py has the model)."""
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from .. import accounts, db, security
from ..auth import tenant_for_admin, user_for_session

router = APIRouter()

RoleName = Literal["owner", "manager", "rep"]


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class SwitchIn(BaseModel):
    tenant_id: str


class PasswordIn(BaseModel):
    current: str = Field("", max_length=200)
    new: str = Field(max_length=200)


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
            "role": next((o["role"] for o in orgs if o["tenant_id"] == tenant_id), None)}


# ---------- login ----------

@router.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    ip = security.client_ip(request)
    u = accounts.users.find_one({"email": (body.email or "").strip().lower()})
    if not u or u.get("disabled") or not accounts.check_password(body.password, u.get("password_hash")):
        security.check_login_attempts(ip)          # counts towards the per-IP lockout
        raise HTTPException(401, "Wrong email or password")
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


@router.post("/api/auth/switch")
def switch(body: SwitchIn, request: Request, user=Depends(user_for_session)):
    if not accounts.memberships.find_one({"tenant_id": body.tenant_id, "user_id": user["_id"]}):
        raise HTTPException(403, "You're not part of that business")
    accounts.sessions.update_one({"_id": request.state.session["_id"]}, {"$set": {"tenant_id": body.tenant_id}})
    return _session_view(user, body.tenant_id)


@router.post("/api/auth/password")
def change_password(body: PasswordIn, user=Depends(user_for_session)):
    if not user.get("must_change_password") and not accounts.check_password(body.current, user.get("password_hash")):
        raise HTTPException(403, "Your current password isn't right")
    accounts.check_new_password(body.new)
    accounts.users.update_one({"_id": user["_id"]}, {"$set": {"password_hash": accounts.hash_password(body.new),
                                                             "must_change_password": False}})
    return {"ok": True}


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
                "pending": bool(us[m["user_id"]].get("must_change_password"))} for m in ms if m["user_id"] in us]
    order = {"owner": 0, "manager": 1, "rep": 2}
    members.sort(key=lambda x: (order[x["role"]], x["email"]))
    team = tenant.get("team") or {}
    return {"multi_user": bool(team.get("multi_user")), "members": members,
            "limit": team.get("seat_limit"), "roles": {
                "owner": "Everything, including deleting things, billing and the team",
                "manager": "Create and change things; can't delete",
                "rep": "Can add things and work their leads; can't change or delete"}}


def _out(doc):
    from .admin import out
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
    if team["limit"] and len(team["members"]) >= team["limit"]:
        raise HTTPException(402, f"Your plan includes {team['limit']} users. Upgrade to add more.")
    email = accounts.normal_email(body.email)
    u = accounts.users.find_one({"email": email})
    temp = None
    if not u:
        u = accounts.create_user(email, None, name=body.name)
        temp = u.pop("temp_password", None)
    accounts.add_member(tenant["_id"], u["_id"], body.role, invited_by=request.state.user_id)
    return {**_out(_team(tenant)), "temp_password": temp, "email": email,
            "message": "Share the email and this one-time password with them. They'll choose their own when they log in."
            if temp else "They already have an account; they'll see this business when they log in."}


@router.patch("/api/admin/team/{member_id}")
def change_role(member_id: str, body: MemberPatch, tenant=Depends(tenant_for_admin)):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant["_id"]})
    if not m:
        raise HTTPException(404, "Not found")
    if m["role"] == "owner" and body.role != "owner" and \
            accounts.memberships.count_documents({"tenant_id": tenant["_id"], "role": "owner"}) <= 1:
        raise HTTPException(409, "A business needs at least one owner")
    accounts.memberships.update_one({"_id": member_id}, {"$set": {"role": body.role}})
    return _out(_team(tenant))


@router.delete("/api/admin/team/{member_id}")
def remove_member(member_id: str, tenant=Depends(tenant_for_admin)):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant["_id"]})
    if not m:
        raise HTTPException(404, "Not found")
    if m["role"] == "owner" and accounts.memberships.count_documents({"tenant_id": tenant["_id"], "role": "owner"}) <= 1:
        raise HTTPException(409, "A business needs at least one owner")
    accounts.memberships.delete_one({"_id": member_id})
    accounts.sessions.delete_many({"user_id": m["user_id"], "tenant_id": tenant["_id"]})
    return _out(_team(tenant))
