"""Everyone with a login, as the platform admin sees them: their organisations, disabling them, resetting passwords,
and deleting them for good (confirmed like a business deletion: app/org_deletion.py)."""
import re
import secrets

from app.services import accounts
from app.utils import config
from app.models import db
from app.http.controllers.base import ApiError
from app.http.controllers.base import NotFound
from app.utils.common import audit, find_or_404, out


def _user(user_id):
    """A person to manage here. The main platform admin isn't one: not listed, and as if it didn't exist (404), so
    nobody given platform access can reset its password, disable it, take its access away or delete it."""
    u = find_or_404(accounts.users, user_id)
    if accounts.is_platform_owner(u):
        raise NotFound("Not found")
    return u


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
    if accounts.platform_owner_email():      # the main platform admin is never listed (other platform admins are)
        query = {**query, "email": {"$ne": accounts.platform_owner_email()}}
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


def deletion_preview(user_id):
    """What deleting this person touches. alone: businesses where they're the only member (deleted with them, if
    asked); needs_owner: businesses where they're the only owner but others remain (blocks the deletion)."""
    from app.services import org_deletion
    u = _user(user_id)
    alone, needs_owner = [], []
    for m in accounts.memberships.find({"user_id": user_id}):
        tid = m["tenant_id"]
        t = db.tenants.find_one({"_id": tid}, {"name": 1, "billing": 1}) or {}
        row = {"tenant_id": tid, "name": t.get("name") or tid, "role": m["role"]}
        if not accounts.memberships.count_documents({"tenant_id": tid, "user_id": {"$ne": user_id}}):
            alone.append({**row, "paying": org_deletion._paid_subscription(t)})
        elif m["role"] == "owner" and not accounts.memberships.count_documents(
                {"tenant_id": tid, "role": "owner", "user_id": {"$ne": user_id}}):
            needs_owner.append(row)
    return {"alone": alone, "needs_owner": needs_owner, "platform_admin": bool(u.get("platform_admin")),
            "confirm_with": org_deletion.confirm_with()}


def delete(user_id, confirm_email, secret, delete_orgs, admin, ip):
    """Delete a person's account for good: their login, memberships, sessions and codes. Businesses where they're
    the only member are erased too when delete_orgs is set; where they're the only owner of a business that has
    other people, someone else must be made owner first. Never yourself."""
    from app.services import org_deletion
    u = _user(user_id)
    if user_id == admin["_id"]:
        raise ApiError("You can't delete your own account", 409)
    if (confirm_email or "").strip().lower() != u["email"].lower():
        raise ApiError("Type their email address exactly to confirm", 422)
    p = deletion_preview(user_id)
    names = lambda rows: ", ".join(f"“{r['name']}”" for r in rows)
    if p["needs_owner"]:
        raise ApiError(f"They're the only owner of {names(p['needs_owner'])}. Make another member the owner first "
                       "(Organisations → the business → People).", 409)
    if p["alone"] and not delete_orgs:
        raise ApiError(f"They're the only member of {names(p['alone'])}. Tick “also delete” to erase "
                       f"{'it' if len(p['alone']) == 1 else 'them'} too, or add someone else first.", 409)
    paying = [r for r in p["alone"] if r["paying"]]
    if paying:
        raise ApiError(f"{names(paying)} still {'has' if len(paying) == 1 else 'have'} a paying subscription. Cancel it "
                       "first, so nobody is charged for an account that no longer exists.", 409)
    try:
        org_deletion.check_key(secret, admin, ip)
    except org_deletion.DeletionError as e:
        audit(admin, "user.delete.refused", user_id, {"reason": str(e)[:200], "ip": ip})
        raise ApiError(str(e), e.status)
    erased = []
    for r in p["alone"]:
        org_deletion.purge(r["tenant_id"])
        erased.append(r["name"])
        audit(admin, "org.erase", r["tenant_id"], {"with_user": user_id, "ip": ip})
    accounts.memberships.delete_many({"user_id": user_id})
    accounts.sessions.delete_many({"user_id": user_id})
    accounts.password_resets.delete_many({"user_id": user_id})
    accounts.invites.delete_many({"user_id": user_id})
    db.db["email_codes"].delete_many({"_id": user_id})
    accounts.users.delete_one({"_id": user_id})
    audit(admin, "user.delete", user_id, {"email": u["email"], "orgs_erased": erased, "ip": ip})
    org_deletion._alert(f"{config.BRAND_NAME}: a user was deleted",
                        f"{admin.get('email')} ({ip}) deleted the account {u['email']}"
                        + (f" and the business{'es' if len(erased) > 1 else ''} {', '.join(erased)}" if erased else "") + ".")
    return out({"deleted": True, "orgs_erased": erased})


def me_view(user):
    return {
        **accounts.public_user(user),
        "voice_clone_enabled": config.VOICE_CLONE_ENABLED,
    }

