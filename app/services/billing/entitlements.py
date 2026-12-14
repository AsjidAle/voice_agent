"""What a business may use: has_feature(tenant, key), limits(tenant), plan_of(tenant).

Called on hot paths (every widget request), so plan docs (and billing looked up for partial tenant
docs) are cached for a few seconds. Trialing, active and past_due (grace) get the plan's features;
anything else gets plans.FREE_PLAN (chat only). tenant.billing.overrides win over the plan:
{features_add: [], features_remove: [], limits: {}}.
"""
import time

from app.models import db
from app.models import plans as plans_mod, billing_store as store

PAID = ("trialing", "active", "past_due")
_TTL = 5.0
_plans = {}      # plan_id -> (fetched_at, doc or None)
_billing = {}    # tenant_id -> (fetched_at, billing dict)


def invalidate(plan_id=None, tenant_id=None):
    if plan_id is None and tenant_id is None:
        _plans.clear()
        _billing.clear()
    if plan_id:
        _plans.pop(plan_id, None)
    if tenant_id:
        _billing.pop(tenant_id, None)


def _plan(plan_id):
    if plan_id == "free" or not plan_id:
        return plans_mod.FREE_PLAN
    hit = _plans.get(plan_id)
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    doc = store.plans.find_one({"_id": plan_id})
    if len(_plans) > 1000:
        _plans.clear()
    _plans[plan_id] = (time.monotonic(), doc)
    return doc


def billing_of(tenant):
    """tenant.billing; loaded (cached) when the caller has a partial tenant doc."""
    if "billing" in tenant or "_id" not in tenant:
        return tenant.get("billing") or {}
    hit = _billing.get(tenant["_id"])
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    b = (db.tenants.find_one({"_id": tenant["_id"]}, {"billing": 1}) or {}).get("billing") or {}
    if len(_billing) > 10_000:
        _billing.clear()
    _billing[tenant["_id"]] = (time.monotonic(), b)
    return b


def status_of(tenant):
    """Effective status: a trial past its end without a subscription, or a manual plan cancelled at
    the end of its period once that's passed, count as over."""
    b = billing_of(tenant)
    st, now = b.get("status") or "none", db.now()
    p = b.get("pause") or {}
    if p.get("starts_at") and p.get("resumes_at") and st in PAID + ("paused",):
        if p["starts_at"] <= now < p["resumes_at"]:
            return "paused"          # nothing billed, nothing but the basic chat until it restarts
        if now >= p["resumes_at"] and st == "paused":
            return "active"          # restarted on schedule (the provider's webhook confirms)
    if st == "trialing" and not b.get("subscription_id") and b.get("trial_ends_at") and b["trial_ends_at"] < now:
        return "none"
    if st in PAID and b.get("cancel_at_period_end") and (b.get("provider") or "manual") == "manual" \
            and b.get("current_period_end") and b["current_period_end"] < now:
        return "canceled"
    return st


def can_go_live(tenant):
    """May the assistant answer on the business's own website (and phone)? Not before they've paid:
    until then they set up and test in the dashboard. Businesses that paid and then cancelled or paused
    keep the basic chat (plans.FREE_PLAN), as before; earlier free trials keep working until they end."""
    if tenant.get("demo"):
        return True
    st = status_of(tenant)
    if st in PAID or st == "paused":
        return True
    b = billing_of(tenant)
    return st in ("none", "canceled") and bool(b.get("last_payment_at") or b.get("subscription_id"))


def plan_of(tenant):
    """The plan doc in force (plans.FREE_PLAN when nothing is paid for)."""
    if status_of(tenant) not in PAID:
        return plans_mod.FREE_PLAN
    plan = _plan(billing_of(tenant).get("plan_id")) or plans_mod.FREE_PLAN
    return plans_mod.localise(plan, plans_mod.currency_for(tenant))


def features(tenant):
    o = billing_of(tenant).get("overrides") or {}
    have = (set(plan_of(tenant).get("features") or []) | set(o.get("features_add") or [])) - set(o.get("features_remove") or [])
    return [f for f in plans_mod.FEATURES if f in have]


def has_feature(tenant, key):
    return key in features(tenant)


def limits(tenant):
    """{messages_per_month, call_minutes_per_month, seats, websites}; None = unlimited."""
    base = {k: (plan_of(tenant).get("limits") or {}).get(k) for k in plans_mod.LIMIT_KEYS}
    over = (billing_of(tenant).get("overrides") or {}).get("limits") or {}
    return {**base, **{k: v for k, v in over.items() if k in plans_mod.LIMIT_KEYS}}


CHAT_MEMORY_DEFAULT_HOURS, CHAT_MEMORY_MAX_HOURS = 1, 72


def chat_memory_hours(tenant):
    """How long a visitor's chat survives a page reload on this business's website: 0 = not at all (the default).
    Needs the "chat_memory" feature (from the plan, or given to this business in the platform admin); the length is
    the "chat_memory_hours" limit (empty = 1 hour, at most 72)."""
    if not has_feature(tenant, "chat_memory"):
        return 0
    h = limits(tenant).get("chat_memory_hours")
    return max(0, min(int(CHAT_MEMORY_DEFAULT_HOURS if h is None else h), CHAT_MEMORY_MAX_HOURS))


def sync_seats(tenant_id):
    """Keep tenant.team.seat_limit (read by the team invite endpoint) in step with the plan."""
    invalidate(tenant_id=tenant_id)
    t = db.tenants.find_one({"_id": tenant_id})
    if t:
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"team.seat_limit": limits(t)["seats"]}})
