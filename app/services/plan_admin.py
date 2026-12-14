"""The plans businesses can be on, as the platform admin edits them. A plan in use is archived, never deleted.
Every change refreshes the landing page's prices (they're read from a snapshot) and goes in the audit log."""
from app.models import db
from app.utils import site_snapshot
from app.services.billing import entitlements
from app.models import plans, billing_store as store
from app.utils.common import audit, find_or_404, out


def _plan(plan_id):
    return find_or_404(store.plans, plan_id)


def _changed(admin, action, plan_id, details=None):
    audit(admin, action, plan_id, details)
    site_snapshot.refresh()   # the landing page shows prices from the snapshot


def _row(p):
    return {**plans.public(p), "active": p.get("active", True), "custom": bool(p.get("custom")), "tenant_id": p.get("tenant_id"),
            "sort": p.get("sort"), "provider_price_ids": p.get("provider_price_ids") or {}, "in_use": plans.in_use(p["_id"]),
            "updated_at": p.get("updated_at")}



def list_plans():
    rows = list(store.plans.find().sort([("custom", 1), ("sort", 1), ("price.month", 1)]))
    return out({"plans": [_row(p) for p in rows], "feature_labels": plans.FEATURE_LABELS,
                "limit_labels": plans.LIMIT_LABELS, "trial": {"plan_id": plans.TRIAL_PLAN, "days": plans.TRIAL_DAYS},
                "intro_offer": plans.INTRO_OFFER["description"]})


def create(body, admin):
    p = plans.create(body, tenant_id=body.get("tenant_id") or None)
    _changed(admin, "plan.create", p["_id"], {"name": p["name"], "price": p["price"]})
    return out(_row(p))


def update(plan_id, body, admin):
    p = _plan(plan_id)
    fields = plans.clean(body, partial=True)
    unset = {}
    if "price" in fields and fields["price"] != p["price"] or "currency" in fields and fields["currency"] != p.get("currency"):
        unset["provider_auto"] = 1     # prices made on the fly at Stripe/Paddle are for the old amount
    store.plans.update_one({"_id": plan_id}, {"$set": {**fields, "updated_at": db.now()}, **({"$unset": unset} if unset else {})})
    entitlements.invalidate(plan_id=plan_id)
    if "limits" in fields:
        for t in db.tenants.find({"billing.plan_id": plan_id}, {"_id": 1}):
            entitlements.sync_seats(t["_id"])
    _changed(admin, "plan.update", plan_id, dict(fields))
    return out(_row(_plan(plan_id)))


def delete(plan_id, admin):
    """Archive when any business uses it (or ever did, per billing events); delete otherwise."""
    _plan(plan_id)
    if plans.in_use(plan_id) or store.billing_events.find_one({"details.plan_id": plan_id}):
        store.plans.update_one({"_id": plan_id}, {"$set": {"active": False, "updated_at": db.now()}})
        _changed(admin, "plan.archive", plan_id)
        return {"archived": True}
    store.plans.delete_one({"_id": plan_id})
    entitlements.invalidate(plan_id=plan_id)
    _changed(admin, "plan.delete", plan_id)
    return {"deleted": True}
