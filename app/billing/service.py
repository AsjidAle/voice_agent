"""Changes to tenant.billing: trials, checkout, cancel/resume, provider events, manual plan changes,
and the owner's billing view (GET /api/admin/billing).

tenant.billing = {plan_id, status trialing|active|past_due|canceled|none, provider, customer_id,
                  subscription_id, interval, current_period_end, trial_ends_at, trial_started_at,
                  cancel_at_period_end, discount {code, description, ends_at}|None, overrides, last_payment_at}
"""
import logging
from datetime import timedelta

from fastapi import HTTPException

from .. import config, db, accounts
from . import coupons, credits, entitlements, log_event, plans, providers, referrals, store

log = logging.getLogger(__name__)
_EVENT_FIELDS = ("customer_id", "subscription_id", "plan_id", "interval", "status", "current_period_end",
                 "trial_ends_at", "cancel_at_period_end")


def empty():
    return {"plan_id": None, "status": "none", "provider": None, "customer_id": None, "subscription_id": None,
            "interval": None, "current_period_end": None, "trial_ends_at": None, "trial_started_at": None,
            "cancel_at_period_end": False, "discount": None, "overrides": {}}


def start_trial(tenant_id, plan_id=plans.TRIAL_PLAN, days=plans.TRIAL_DAYS):
    """New businesses: a free trial of Pro. Only when the business has no billing yet."""
    now = db.now()
    b = {**empty(), "plan_id": plan_id, "status": "trialing", "trial_started_at": now,
         "trial_ends_at": now + timedelta(days=days)}
    r = db.tenants.update_one({"_id": tenant_id, "billing": {"$exists": False}}, {"$set": {"billing": b}})
    if r.modified_count:
        entitlements.sync_seats(tenant_id)
        log_event(tenant_id, "trial.started", details={"plan_id": plan_id, "days": days})


def await_card(tenant_id, plan_id=plans.TRIAL_PLAN):
    """New business with a real payment provider: no plan yet; the trial starts when they add a card."""
    b = {**empty(), "plan_id": plan_id, "status": "pending"}
    r = db.tenants.update_one({"_id": tenant_id, "billing": {"$exists": False}}, {"$set": {"billing": b}})
    if r.modified_count:
        log_event(tenant_id, "trial.awaiting_card", details={"plan_id": plan_id})


def owner_email(tenant_id):
    m = accounts.memberships.find_one({"tenant_id": tenant_id, "role": "owner"}, sort=[("created_at", 1)])
    u = m and accounts.users.find_one({"_id": m["user_id"]}, {"email": 1})
    return u and u["email"]


def _tenant(tenant_id):
    t = db.tenants.find_one({"_id": tenant_id})
    if not t:
        raise HTTPException(404, "Not found")
    return t


# ---------- provider events ----------

def _find(ev):
    if ev.get("tenant_id"):
        t = db.tenants.find_one({"_id": ev["tenant_id"]})
        if t:
            return t
    if ev.get("subscription_id"):
        t = db.tenants.find_one({"billing.subscription_id": ev["subscription_id"]})
        if t:
            return t
    if ev.get("customer_id"):
        return db.tenants.find_one({"billing.customer_id": ev["customer_id"]})
    return None


def apply_event(provider_name, ev):
    """Apply one normalised provider event (providers/__init__.py) to tenant.billing. -> tenant_id or None."""
    t = _find(ev)
    if not t:
        log.warning("billing event %s (%s) matches no business", ev.get("id"), ev.get("raw_type"))
        return None
    tid, b, kind = t["_id"], t.get("billing") or empty(), ev["type"]
    cur_sub = b.get("subscription_id")
    if kind != "checkout.completed" and ev.get("subscription_id") and cur_sub and ev["subscription_id"] != cur_sub:
        log_event(tid, "ignored." + kind, provider_name, {"subscription_id": ev["subscription_id"]}, ev.get("id"))
        return tid     # about an older subscription
    sets = {"billing.provider": provider_name}
    if kind in ("checkout.completed", "subscription.updated"):
        for k in _EVENT_FIELDS:
            if ev.get(k) is not None:
                sets[f"billing.{k}"] = ev[k]
        if ev.get("plan_id") and not plans.get(ev["plan_id"]):
            sets.pop("billing.plan_id")
    if kind == "checkout.completed":
        code = ev.get("coupon_code")
        end = ev.get("current_period_end") or b.get("current_period_end")
        if code == "REFERRAL":
            d = referrals.pending_discount(tid)
            if d:
                sets["billing.discount"] = coupons.summary(d, end)
                referrals.discount_used(tid)
        elif code:
            c = store.coupons.find_one({"code": code})
            if c:
                coupons.redeem(c, tid)
                if c["kind"] != "trial_days":
                    sets["billing.discount"] = coupons.summary(c, end)
    elif kind == "subscription.canceled":
        sets.update({"billing.status": "canceled", "billing.cancel_at_period_end": False, "billing.discount": None})
    elif kind == "payment.succeeded":
        sets["billing.last_payment_at"] = db.now()
        if b.get("status") in ("past_due", "none", "canceled"):
            sets["billing.status"] = "active"
    elif kind == "payment.failed":
        sets["billing.status"] = "past_due"
    db.tenants.update_one({"_id": tid}, {"$set": sets})
    if kind == "payment.succeeded":
        if (ev.get("amount_cents") or 0) > 0 or ev.get("manual"):
            referrals.convert(tid)
        if ev.get("credit_used_cents"):
            credits.add(tid, -int(ev["credit_used_cents"]), ev.get("currency") or "usd", "Used on an invoice", push=False)
        credits.push_pending(tid)
    log_event(tid, kind, provider_name, {k: v for k, v in ev.items() if k not in ("id", "type") and v is not None}, ev.get("id"))
    entitlements.sync_seats(tid)
    return tid


def apply_events(provider_name, events):
    for ev in events:
        apply_event(provider_name, ev)


def handle_webhook(provider_name, headers, raw_body):
    """Verify, then apply each event once (processed ids kept in webhook_events). -> count applied."""
    prov = providers.get(provider_name)
    events = prov.verify_and_parse_webhook(headers, raw_body)
    n = 0
    for ev in events:
        key = f"{provider_name}:{ev.get('id')}"
        if not ev.get("id") or store.webhook_events.find_one({"_id": key}):
            continue
        apply_event(provider_name, ev)
        try:
            store.webhook_events.insert_one({"_id": key, "type": ev.get("raw_type"), "at": db.now()})
        except Exception:
            pass    # a retry processed it at the same moment; events are safe to apply twice
        n += 1
    return n


# ---------- owner actions ----------

def checkout(tenant, plan_id, interval, coupon_code=None):
    """-> {"url"} (send the owner to the provider) or {"activated": True}."""
    cur = plans.currency_for(tenant)
    plan = plans.localise(plans.get(plan_id), cur)
    if not plan or plan["_id"] == "free" or not plan.get("active", True) or \
            (plan.get("custom") and plan.get("tenant_id") != tenant["_id"]):
        raise HTTPException(404, "That plan isn't available")
    if plan.get("contact_sales"):
        raise HTTPException(409, "Get in touch and we'll set this plan up for you.")
    if interval not in ("month", "year"):
        raise HTTPException(422, "Choose monthly or yearly")
    b = tenant.get("billing") or empty()
    live_sub = b.get("subscription_id") and entitlements.status_of(tenant) in entitlements.PAID
    prov = providers.get(b.get("provider") if live_sub else None)
    if not prov.configured():
        raise HTTPException(503, "Payments aren't set up yet. Please try again later.")
    if live_sub and prov.name != "manual":
        try:
            apply_events(prov.name, prov.change_plan(tenant, plan, interval))
        except providers.ProviderError as e:
            raise HTTPException(502, str(e))
        log_event(tenant["_id"], "plan.changed", prov.name, {"plan_id": plan_id, "interval": interval})
        return {"activated": True}
    if not b.get("currency"):   # their currency is fixed from their first checkout
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"billing.currency": plan.get("currency") or cur}})
    coupon = None
    if coupon_code:
        try:
            coupon = coupons.validate(coupon_code, tenant, plan)
        except coupons.CouponError as e:
            raise HTTPException(422, str(e))
    else:
        coupon = referrals.pending_discount(tenant["_id"])
    try:
        res = prov.create_checkout({**tenant, "_owner_email": owner_email(tenant["_id"])}, plan, interval, coupon)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    if "events" in res:
        apply_events(prov.name, res["events"])
        return {"activated": True}
    log_event(tenant["_id"], "checkout.started", prov.name, {"plan_id": plan_id, "interval": interval,
                                                             "coupon": (coupon or {}).get("code")})
    return {"url": res["url"]}


def check_coupon(tenant, code):
    try:
        c = coupons.validate(code, tenant)
    except coupons.CouponError as e:
        return {"valid": False, "error": str(e)}
    return {"valid": True, "description": c.get("description") or coupons.describe(c),
            "plan_ids": c.get("plan_ids") or []}


def portal(tenant):
    b = tenant.get("billing") or {}
    prov = providers.get(b.get("provider") or None)
    if prov.name == "manual":
        return {"message": "Billing is handled by our team for this account. Get in touch to change payment details."
                if b.get("provider") == "manual" and config.BILLING_PROVIDER != "manual"
                else "Billing is in test mode, so there are no payment details to manage."}
    try:
        url = prov.portal_url(tenant)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    return {"url": url} if url else {"message": "You can manage payment details here once you've chosen a plan."}


def cancel(tenant):
    b = tenant.get("billing") or empty()
    st = entitlements.status_of(tenant)
    if st not in entitlements.PAID:
        raise HTTPException(409, "There's no plan to cancel")
    if not b.get("subscription_id") or (b.get("provider") or "manual") == "manual":
        events = providers.get("manual").cancel(tenant)
        name = b.get("provider") or "manual"
    else:
        prov = providers.get(b["provider"])
        try:
            events = prov.cancel(tenant)
        except providers.ProviderError as e:
            raise HTTPException(502, str(e))
        name = prov.name
    apply_events(name, events)


def resume(tenant):
    b = tenant.get("billing") or empty()
    if entitlements.status_of(tenant) not in entitlements.PAID:
        raise HTTPException(409, "Your plan has ended. Choose a plan to start again.")
    if not b.get("cancel_at_period_end"):
        return
    if not b.get("subscription_id") or (b.get("provider") or "manual") == "manual":
        events, name = providers.get("manual").resume(tenant), b.get("provider") or "manual"
    else:
        prov = providers.get(b["provider"])
        try:
            events = prov.resume(tenant)
        except providers.ProviderError as e:
            raise HTTPException(502, str(e))
        name = prov.name
    apply_events(name, events)


# ---------- platform admin ----------

def set_plan(tenant_id, plan_id, status="active", interval="month", period_end=None, trial_days=None, user_id=None):
    """Change a business's plan by hand (no payment provider involved)."""
    t = _tenant(tenant_id)
    plan = plans.get(plan_id)
    if not plan or plan["_id"] == "free":
        raise HTTPException(404, "Unknown plan")
    if status not in ("trialing", "active", "past_due", "canceled", "none"):
        raise HTTPException(422, "Unknown status")
    b, now = t.get("billing") or empty(), db.now()
    sets = {"billing.plan_id": plan_id, "billing.status": status, "billing.interval": interval if interval in ("month", "year") else "month"}
    if status == "trialing":
        sets.update({"billing.trial_started_at": now, "billing.trial_ends_at": now + timedelta(days=int(trial_days or plans.TRIAL_DAYS))})
    if status == "active":
        sets["billing.current_period_end"] = period_end or _period_end(b, sets["billing.interval"])
        sets["billing.cancel_at_period_end"] = False
        if not b.get("subscription_id"):
            sets["billing.provider"] = "manual"
    if "billing" not in t:
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"billing": empty()}})
    db.tenants.update_one({"_id": tenant_id}, {"$set": sets})
    entitlements.sync_seats(tenant_id)
    log_event(tenant_id, "plan.set_by_admin", "manual", {"plan_id": plan_id, "status": status, "by": user_id})
    return db.tenants.find_one({"_id": tenant_id})


def _period_end(b, interval):
    from .providers.manual import period_end
    cpe = b.get("current_period_end")
    return cpe if cpe and cpe > db.now() else period_end(interval)


def set_overrides(tenant_id, body, user_id=None):
    _tenant(tenant_id)
    add = [f for f in body.get("features_add") or [] if f in plans.FEATURE_LABELS]
    remove = [f for f in body.get("features_remove") or [] if f in plans.FEATURE_LABELS and f not in add]
    lim = {}
    for k, v in (body.get("limits") or {}).items():
        if k not in plans.LIMIT_KEYS:
            raise HTTPException(422, f"Unknown limit: {k}")
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            raise HTTPException(422, f"{plans.LIMIT_LABELS[k]}: use a whole number, or null for unlimited")
        lim[k] = v
    o = {"features_add": add, "features_remove": remove, "limits": lim}
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"billing.overrides": o}})
    entitlements.sync_seats(tenant_id)
    log_event(tenant_id, "overrides.set", None, {**o, "by": user_id})
    return o


# ---------- views ----------

def period_start(t):
    b, now = t.get("billing") or {}, db.now()
    start = None
    if b.get("status") == "trialing" and b.get("trial_started_at"):
        start = b["trial_started_at"]
    elif b.get("current_period_end"):
        start = b["current_period_end"] - timedelta(days=365 if b.get("interval") == "year" else 30)
    if not start or start > now:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    while start + timedelta(days=31) < now and b.get("interval") != "year":   # a period that's long gone
        start += timedelta(days=30)
    return start


def usage(t):
    start = period_start(t)
    tid = t["_id"]
    rows = list(db.usage.aggregate([
        {"$match": {"_id": {"$gte": f"{tid}:{start:%Y-%m-%d}", "$lte": f"{tid}:9999"}}},
        {"$group": {"_id": None, "m": {"$sum": "$messages"}, "s": {"$sum": "$call_seconds"}}}]))
    r = rows[0] if rows else {}
    return {"messages": int(r.get("m") or 0), "call_minutes": round((r.get("s") or 0) / 60),
            "seats": accounts.memberships.count_documents({"tenant_id": tid}), "since": start}


def owner_view(t):
    """GET /api/admin/billing."""
    b, plan = t.get("billing") or empty(), entitlements.plan_of(t)
    cur = plans.currency_for(t)
    prov = providers.get()
    st = entitlements.status_of(t)
    shown = {**plans.public(plan), "features": entitlements.features(t), "limits": entitlements.limits(t),
             "custom": bool(plan.get("custom"))}
    for k in ("tagline", "highlighted", "contact_sales"):
        shown.pop(k)
    d = b.get("discount")
    if d and d.get("ends_at") and d["ends_at"] < db.now():
        d = None
    return {"plan": shown, "status": st, "trial_ends_at": b.get("trial_ends_at") if st == "trialing" else None,
            "current_period_end": b.get("current_period_end"), "cancel_at_period_end": bool(b.get("cancel_at_period_end")),
            "interval": b.get("interval"), "provider": b.get("provider") or prov.name,
            "usage": {k: v for k, v in usage(t).items() if k != "since"},
            "credits": credits.view(t["_id"], cur), "discount": d,
            "plans": [plans.public(plans.localise(p, cur)) for p in plans.listed(t["_id"])], "currency": cur, "feature_labels": plans.FEATURE_LABELS,
            "can_checkout": prov.configured(), "test_mode": prov.name == "manual",
            "trial_days": plans.TRIAL_DAYS, "needs_card": st == "pending"}


def mrr():
    """Monthly recurring revenue in cents by currency (active and past_due; yearly / 12)."""
    out, cache = {}, {}
    for t in db.tenants.find({"billing.status": {"$in": ["active", "past_due"]}, "demo": {"$ne": True}}, {"billing": 1, "region": 1}):
        b = t["billing"]
        if b.get("plan_id") not in cache:
            cache[b.get("plan_id")] = plans.get(b.get("plan_id"))
        p = plans.localise(cache[b.get("plan_id")], plans.currency_for(t))
        if not p or entitlements.status_of(t) not in ("active", "past_due"):
            continue
        amount = p["price"]["year"] / 12 if b.get("interval") == "year" else p["price"]["month"]
        cur = p.get("currency") or plans.DEFAULT_CURRENCY
        out[cur] = out.get(cur, 0) + round(amount)
    return out
