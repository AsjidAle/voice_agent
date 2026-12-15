"""Where the assistant may run (domains), its abuse limits, and the keys: what the Security screen shows and changes."""
from app.utils import config, security
from app.models import db
from app.http.controllers.base import ApiError
from app.utils.common import out
from app.services.tenants import domains_from, new_public_key


def view(tenant):
    s = security.settings(tenant)
    used = security.usage_today(tenant["_id"])
    events = [{"kind": e["kind"], "detail": e["detail"], "count": e["count"], "last_at": e["last_at"],
               "day": e["day"]} for e in security.recent_events(tenant["_id"])]
    return out({"domains": tenant.get("domains") or [], **s, "dev_mode": config.DEV_MODE,
                "localhost_testing": config.ALLOW_LOCALHOST,      # offer the localhost switch (never in production)
                "usage_today": {"messages": used["messages"], "call_minutes": round(used["call_seconds"] / 60, 1)},
                "events": events})



def update(tenant, changes):
    """changes: the settings sent (domains, limits, ...). Localhost testing can't be switched on where the server
    doesn't allow it (production): that one is ignored, the rest are saved."""
    if not config.ALLOW_LOCALHOST:
        changes.pop("allow_localhost", None)
    update = {f"security.{k}": v for k, v in changes.items() if k != "domains"}
    if "domains" in changes:
        update["domains"] = domains_from(changes["domains"])
        if not update["domains"]:
            raise ApiError("Keep at least one website, or the chat won't load anywhere", 422)
    if update:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update})
    return view(db.tenants.find_one({"_id": tenant["_id"]}))


def rotate_admin_key(tenant):
    """New dashboard key; the old one stops working immediately (e.g. after a staff member leaves)."""
    token, token_hash = security.new_admin_token()
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"admin_token_hash": token_hash}})
    return {"admin_token": token}


def rotate_session(tenant):
    """End every visitor session for this business only (e.g. tokens are being replayed by a bot)."""
    security.rotate_session_secret(tenant["_id"])
    return {"ok": True}


def rotate_public_key(tenant):
    """New widget key, if a copied snippet is being abused. The website's snippet must be updated."""
    key = new_public_key()
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"public_key": key}})
    return {"public_key": key}
