"""Everyone with a login, as the platform admin sees them: their organisations, disabling them, resetting passwords."""
import re
import secrets

from .. import accounts, db
from ..api.base import ApiError
from .common import audit, find_or_404, out


def _user(user_id):
    return find_or_404(accounts.users, user_id)


def _row(u, orgs):
    return {**accounts.public_user(u), "disabled": bool(u.get("disabled")), "created_at": u.get("created_at"),
            "last_login_at": u.get("last_login_at"), "orgs": orgs.get(u["_id"], [])}


def _orgs_of(user_ids):
    ms = list(accounts.memberships.find({"user_id": {"$in": user_ids}}))
    names = {t["_id"]: t.get("name") for t in db.tenants.find({"_id": {"$in": [m["tenant_id"] for m in ms]}}, {"name": 1})}
    res = {}
    for m in ms:
        res.setdefault(m["user_id"], []).append({"tenant_id": m["tenant_id"], "name": names.get(m["tenant_id"]) or "",
                                                 "role": m["role"], "member_id": m["_id"]})
    return res



def list_users(q="", limit=200):
    query = {}
    if q.strip():
        rx = re.compile(re.escape(q.strip()), re.I)
        query = {"$or": [{"email": rx}, {"name": rx}]}
    us = list(accounts.users.find(query, {"password_hash": 0}).sort("created_at", -1).limit(max(1, min(limit, 1000))))
    orgs = _orgs_of([u["_id"] for u in us])
    return out({"users": [_row(u, orgs) for u in us], "total": accounts.users.count_documents(query)})


def update(user_id, changes, admin):
    """changes: name, disabled, platform_admin. Nobody can lock themselves out."""
    _user(user_id)
    if user_id == admin["_id"] and (changes.get("disabled") or changes.get("platform_admin") is False):
        raise ApiError("You can't disable yourself or remove your own platform admin access", 409)
    if "name" in changes:
        changes["name"] = changes["name"].strip()
    if changes:
        accounts.users.update_one({"_id": user_id}, {"$set": changes})
    if changes.get("disabled"):
        accounts.end_all_sessions(user_id)
    audit(admin, "user.update", user_id, changes)
    return out(_row(_user(user_id), _orgs_of([user_id])))


def reset_password(user_id, admin):
    """A new one-time password, shown once; they choose their own at the next login."""
    _user(user_id)
    temp = "-".join(secrets.token_urlsafe(4) for _ in range(3))
    accounts.users.update_one({"_id": user_id}, {"$set": {"password_hash": accounts.hash_password(temp),
                                                         "must_change_password": True}})
    accounts.end_all_sessions(user_id)
    audit(admin, "user.reset_password", user_id)
    return {"temp_password": temp}
