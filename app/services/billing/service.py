"""Changes to tenant.billing: trials, checkout, cancel/resume, provider events, manual plan changes,
and the owner's billing view (GET /api/admin/billing).

tenant.billing = {plan_id, status trialing|active|past_due|paused|canceled|none, provider, customer_id,
                  subscription_id, interval, current_period_end, trial_ends_at, trial_started_at,
                  cancel_at_period_end, discount {code, description, ends_at}|None, overrides, last_payment_at,
                  pause {starts_at, resumes_at}|None, cancel_feedback {reason, details, at}}
"""
import logging
import math
import os
from datetime import timedelta

from fastapi import HTTPException

from app.utils import config
from app.models import db
from app.services import accounts
from app.services.billing import coupons, credits, entitlements, log_event, providers, referrals
from app.models import plans, billing_store as store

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
    """New business: no plan yet. They can set up and test; the assistant goes live once they pay."""
    b = {**empty(), "plan_id": plan_id, "status": "pending"}
    r = db.tenants.update_one({"_id": tenant_id, "billing": {"$exists": False}}, {"$set": {"billing": b}})
    if r.modified_count:
        log_event(tenant_id, "billing.awaiting_payment", details={"plan_id": plan_id})


def intro_offer(tenant, interval):
    """The first-month discount, when this business can still have it: monthly, and never paid before."""
    b = tenant.get("billing") or {}
    if interval != "month" or b.get("last_payment_at") or b.get("subscription_id") or b.get("intro_used_at"):
        return None
    if b.get("status") not in (None, "none", "pending"):
        return None
    return dict(plans.INTRO_OFFER)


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

def _text(v):
    """Ids from a provider's data, only when they're plain text: custom data is JSON, and {"$ne": null} must never
    reach a query."""
    return v if isinstance(v, str) and v else None


def _find(provider_name, ev):
    """-> (the business the event is about or None, our checkout record or None). An event with a checkout_ref
    (Paddle) belongs to the business the checkout was started for (billing_checkouts), whatever its own data says;
    a completed checkout we didn't start (one opened with Paddle.js in someone's browser) belongs to nobody."""
    ref = _text(ev.get("checkout_ref"))
    if ref:
        rec = store.checkouts.find_one({"_id": f"{provider_name}:{ref}"})
        if rec:
            return db.tenants.find_one({"_id": rec["tenant_id"]}), rec
        if ev["type"] == "checkout.completed":
            return None, None
    tid, sid, cid = _text(ev.get("tenant_id")), _text(ev.get("subscription_id")), _text(ev.get("customer_id"))
    if tid:
        t = db.tenants.find_one({"_id": tid})
        if t:
            return t, None
    if sid:
        t = db.tenants.find_one({"billing.subscription_id": sid})
        if t:
            return t, None
    if cid and ev.get("match_customer", True):
        return db.tenants.find_one({"billing.customer_id": cid}), None
    return None, None


def _utc(dt):
    from datetime import timezone
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)) if dt else None


def apply_event(provider_name, ev):
    """Apply one normalised provider event (providers/__init__.py) to tenant.billing. -> tenant_id or None.
    The write only lands if billing.last_event_at is still what was read, so two different events applied at the
    same moment can't let the older one overwrite the newer state: the loser reads again and decides again."""
    for _ in range(5):
        t, rec = _find(provider_name, ev)
        if not t:
            if _too_early(ev):
                raise RetryLater("This subscription isn't linked to a business yet. Please retry.")
            log.warning("billing event %s (%s) matches no business", ev.get("id"), ev.get("raw_type"))
            return None
        done = _apply_once(provider_name, ev, t, rec)
        if done is not None:
            return done
    raise BillingBusy(f"billing for this business kept changing while applying {ev.get('id')}")


EARLY_RETRY_S = 900     # how long a subscription event that came before its checkout is asked for again


def _too_early(ev):
    """A subscription event matched only through ids we know (Paddle) may arrive before the checkout that links its
    subscription to a business: while it's fresh, the provider is asked to send it again."""
    at = _utc(ev.get("occurred_at"))
    return ev.get("match_customer") is False and ev["type"] in ("subscription.updated", "subscription.canceled") \
        and at is not None and (_utc(db.now()) - at).total_seconds() < EARLY_RETRY_S


def _apply_once(provider_name, ev, t, rec=None):
    """-> tenant_id, or None when another event changed billing first (read and try again). rec: our record of the
    checkout the event came from (Paddle), whose coupon is the one that counts."""
    tid, b, kind = t["_id"], t.get("billing") or empty(), ev["type"]
    cur_sub = b.get("subscription_id")
    if kind not in ("checkout.completed", "payment.refunded") and ev.get("subscription_id") and cur_sub \
            and ev["subscription_id"] != cur_sub:
        log_event(tid, "ignored." + kind, provider_name, {"subscription_id": ev["subscription_id"]}, ev.get("id"))
        return tid     # about an older subscription
    if kind == "checkout.completed" and ev.get("price_id") and (
            not plans.get(ev.get("plan_id")) or (rec and rec.get("price_id") and ev["price_id"] != rec["price_id"])):
        # paid with a price that isn't one of our plans', or not the one this checkout was made with (its items were
        # changed in the browser, e.g. to a free-trial price): nothing is switched on
        log_event(tid, "ignored.checkout.wrong_price", provider_name,
                  {"price_id": ev["price_id"], "expected": (rec or {}).get("price_id"),
                   "action": "Check what was paid in the provider's dashboard, and refund it"}, ev.get("id"))
        return tid
    # providers don't promise order: an event older than the last one applied must not undo a newer state
    seen = (t.get("billing") or {}).get("last_event_at")       # exactly as stored, for the compare-and-set
    at, last = _utc(ev.get("occurred_at")), _utc(seen)
    stale = bool(at and last and at < last)
    if stale and kind in ("subscription.updated", "subscription.canceled", "payment.failed"):
        log_event(tid, "ignored.stale." + kind, provider_name, {"occurred_at": at, "last_event_at": last}, ev.get("id"))
        return tid
    after = []          # side effects that must happen once, after the write has landed
    # a refund can be for an older payment, through a provider the business has since left
    sets = {} if kind == "payment.refunded" else {"billing.provider": provider_name}
    if at and not stale:
        sets["billing.last_event_at"] = at
    if kind in ("checkout.completed", "subscription.updated"):
        for k in _EVENT_FIELDS:
            if ev.get(k) is not None:
                sets[f"billing.{k}"] = ev[k]
        if "pause" in ev:
            sets["billing.pause"] = ev["pause"]
        if ev.get("plan_id") and not plans.get(ev["plan_id"]):
            sets.pop("billing.plan_id")
    if kind == "checkout.completed":
        code = rec.get("coupon_code") if rec else ev.get("coupon_code")
        end = ev.get("current_period_end") or b.get("current_period_end")
        if code == plans.INTRO_OFFER["code"]:
            sets["billing.discount"] = coupons.summary(plans.INTRO_OFFER, end)
            sets["billing.intro_used_at"] = db.now()
        elif code == "REFERRAL":
            d = referrals.pending_discount(tid)
            if d:
                sets["billing.discount"] = coupons.summary(d, end)
                after.append(lambda: referrals.discount_used(tid))
        elif code:
            c = store.coupons.find_one({"code": code})
            if c:
                after.append(lambda c=c: coupons.redeem(c, tid))
                if c["kind"] != "trial_days":
                    sets["billing.discount"] = coupons.summary(c, end)
    elif kind == "subscription.canceled":
        sets.update({"billing.status": "canceled", "billing.cancel_at_period_end": False, "billing.discount": None})
    elif kind == "payment.succeeded":
        sets["billing.last_payment_at"] = db.now()
        if not b.get("subscribed_at"):
            sets["billing.subscribed_at"] = db.now()
        # back on only for a payment of the subscription that's running (not a one-off paid on some other checkout)
        if b.get("status") in ("past_due", "none", "canceled") and not stale and _text(ev.get("subscription_id")) \
                and ev["subscription_id"] == cur_sub:
            sets["billing.status"] = "active"
    elif kind == "payment.failed":
        # only a renewal of the subscription that's running: a card declined at checkout (nothing running yet, or a
        # plan that has ended) must not turn into past_due, which keeps the plan on as a grace period
        if _text(ev.get("subscription_id")) and ev["subscription_id"] == cur_sub and b.get("status") in ("active", "trialing", "past_due"):
            sets["billing.status"] = "past_due"
        else:
            log_event(tid, "ignored.payment.failed", provider_name, {"subscription_id": ev.get("subscription_id"),
                                                                     "status": b.get("status")}, ev.get("id"))
            return tid
    elif kind == "payment.refunded":
        sets["billing.refunded_at"] = db.now()
        after.append(lambda: referrals.refunded(tid, ev.get("refund") or "refund"))
    if not db.tenants.update_one({"_id": tid, "billing.last_event_at": seen}, {"$set": sets}).matched_count:
        return None                     # another event landed since we read billing: decide again on fresh state
    for fn in after:
        fn()
    if kind == "checkout.completed" and b.get("provider") not in (None, provider_name) and b.get("subscription_id") \
            and b.get("subscription_id") != ev.get("subscription_id"):
        _end_old_subscription(tid, b, provider_name)
    if kind == "payment.succeeded":
        paid = int(ev.get("amount_cents") or 0)
        # real money only (test-mode payments too, on a developer's machine): the reward waits out the refund window
        if (paid > 0 and not ev.get("manual")) or (ev.get("manual") and config.DEV_MODE):
            referrals.convert(tid, paid, ev.get("currency") or b.get("currency") or plans.DEFAULT_CURRENCY)
        if ev.get("credit_used_cents"):     # keyed by the event: a repeat can never take the credit twice
            credits.add(tid, -int(ev["credit_used_cents"]), ev.get("currency") or "usd", "Used on an invoice", push=False,
                        key=f"{provider_name}:{ev.get('id')}:credit_used")
        credits.push_pending(tid)
    log_event(tid, kind, provider_name, {k: v for k, v in ev.items() if k not in ("id", "type") and v is not None}, ev.get("id"))
    entitlements.sync_seats(tid)
    return tid


def apply_events(provider_name, events):
    for ev in events:
        apply_event(provider_name, ev)


class RetryLater(Exception):
    """Another worker is applying this very event now; the provider should deliver it again later."""


class BillingBusy(RetryLater):
    """The business's billing kept changing under this event: let the provider deliver it again."""


CLAIM_STALE_S = 600     # a claim this old was left by a worker that died mid-event: it may be taken over


def _claim(key, ev):
    """Claim an event before applying it (insert-first on its unique id), so two deliveries arriving together can
    never both apply it. -> "mine" | "done" | "busy"."""
    from pymongo.errors import DuplicateKeyError
    now = db.now()
    try:
        store.webhook_events.insert_one({"_id": key, "type": ev.get("raw_type"), "status": "processing", "claimed_at": now, "at": now})
        return "mine"
    except DuplicateKeyError:
        pass
    took = store.webhook_events.update_one({"_id": key, "status": "processing", "claimed_at": {"$lt": now - timedelta(seconds=CLAIM_STALE_S)}},
                                           {"$set": {"claimed_at": now}})
    if took.modified_count:
        return "mine"
    doc = store.webhook_events.find_one({"_id": key}, {"status": 1}) or {}
    return "busy" if doc.get("status") == "processing" else "done"     # older receipts have no status: done


def handle_webhook(provider_name, headers, raw_body):
    """Verify, then apply each event exactly once. Each event is claimed first (webhook_events, unique id) and marked
    done after; a failure releases the claim so the provider's retry applies it. -> count applied."""
    prov = providers.get(provider_name)
    events = prov.verify_and_parse_webhook(headers, raw_body)
    n, busy = 0, False
    for ev in events:
        if not ev.get("id"):
            continue
        key = f"{provider_name}:{ev['id']}"
        claim = _claim(key, ev)
        if claim == "busy":
            busy = True
            continue
        if claim == "done":
            continue
        try:
            apply_event(provider_name, ev)
        except Exception:
            store.webhook_events.delete_one({"_id": key, "status": "processing"})
            raise
        store.webhook_events.update_one({"_id": key}, {"$set": {"status": "done", "done_at": db.now()}})
        n += 1
    if busy:
        raise RetryLater("This event is being processed. Please retry.")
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
        raise HTTPException(409, f"Email {config.HELLO_EMAIL} and we'll set this plan up for you.")
    if interval not in ("month", "year"):
        raise HTTPException(422, "Choose monthly or yearly")
    b = tenant.get("billing") or empty()
    live_sub = b.get("subscription_id") and entitlements.status_of(tenant) in entitlements.PAID
    moving = bool(live_sub and must_move(b))
    prov = providers.get(b.get("provider") if live_sub and not moving else None)
    if not prov.configured():
        raise HTTPException(503, "Payments aren't set up yet. Please try again later.")
    if prov.name == "manual" and not manual_checkout():
        # "manual" switches a plan on without taking a payment: an owner may only do that on a developer's machine
        if live_sub and b.get("provider") == "manual":
            raise HTTPException(409, f"Your plan is billed by our team. Email {config.BILLING_EMAIL} to change it.")
        raise HTTPException(503, "Payments aren't set up yet. Please try again later.")
    if moving and prov.name == b.get("provider"):
        raise HTTPException(503, "Payments aren't available right now. Please try again later.")
    if live_sub and not moving and prov.name != "manual":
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
    else:   # a referral discount if they have one, otherwise the first-month offer
        coupon = referrals.pending_discount(tenant["_id"]) or intro_offer(tenant, interval)
    extra = {"_owner_email": owner_email(tenant["_id"])}
    if moving:   # their old provider is retired: no charge on the new one until the period they've paid for ends
        end = b.get("current_period_end")
        if end and _utc(end) > _utc(db.now()) and entitlements.status_of(tenant) in ("active", "trialing"):
            extra["_carry_days"] = max(1, math.ceil((_utc(end) - _utc(db.now())).total_seconds() / 86400))
        coupon = None if not coupon_code else coupon     # no first-month offer when moving an existing subscriber
    try:
        res = prov.create_checkout({**tenant, **extra}, plan, interval, coupon)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    if "events" in res:
        apply_events(prov.name, res["events"])
        return {"activated": True}
    log_event(tenant["_id"], "checkout.started", prov.name, {"plan_id": plan_id, "interval": interval,
                                                             "coupon": (coupon or {}).get("code"),
                                                             **({"moving_from": b.get("provider")} if moving else {})})
    if res.get("checkout_ref"):   # its webhooks are matched to this business through this record (_find)
        now = db.now()
        store.checkouts.update_one({"_id": f"{prov.name}:{res['checkout_ref']}"}, {"$set": {
            "tenant_id": tenant["_id"], "provider": prov.name, "plan_id": plan["_id"], "interval": interval,
            "price_id": res.get("checkout_price"), "coupon_code": (coupon or {}).get("code"), "at": now,
            "expires_at": now + timedelta(days=CHECKOUT_KEEP_DAYS)}}, upsert=True)
    if res.get("pending"):   # our checkout page shows this plan's summary for the transaction
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"billing.pending_checkout": {
            **res["pending"], "plan_id": plan["_id"], "interval": interval, "currency": plan.get("currency") or cur,
            "at": db.now()}}})
    return {"url": res["url"]}


CHECKOUT_KEEP_DAYS = 180     # a checkout record is kept this long: a checkout paid later than that is ignored


def manual_checkout():
    """May owners pick a plan through the "manual" provider (switched on at once, nothing charged)? Only on a
    developer's machine (DEV_MODE), or where BILLING_MANUAL_CHECKOUT=1 says so on purpose."""
    return config.DEV_MODE or os.environ.get("BILLING_MANUAL_CHECKOUT", "0") == "1"


def must_move(b):
    """A business still paying through a provider that's retired (or whose keys are gone) must re-enter its card with
    the active provider."""
    name = (b or {}).get("provider")
    if not name or name == "manual" or not (b or {}).get("subscription_id"):
        return False
    return name in providers.retired() or not providers.get(name).configured()


def _end_old_subscription(tid, old_b, new_provider):
    """After a business re-subscribes through another provider, stop the old subscription so it's never charged twice.
    Best effort: a provider that can't be reached is logged for the platform admin to cancel by hand."""
    old = old_b.get("provider")
    if not old or old in ("manual", new_provider) or not old_b.get("subscription_id"):
        return
    try:
        providers.get(old).cancel({"_id": tid, "billing": old_b})
        log_event(tid, "moved.old_subscription_cancelled", old, {"subscription_id": old_b["subscription_id"], "to": new_provider})
    except Exception as e:      # noqa: BLE001 - never let this undo the new subscription
        log.warning("couldn't cancel old %s subscription for %s: %s", old, tid, type(e).__name__)
        log_event(tid, "moved.old_subscription_cancel_failed", old, {"subscription_id": old_b["subscription_id"], "to": new_provider,
                                                                     "action": f"Cancel it by hand in {old.title()}"})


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
        return {"message": f"Billing is handled by our team for this account. Email {config.BILLING_EMAIL} to change payment details."
                if b.get("provider") == "manual" and config.BILLING_PROVIDER != "manual"
                else "Billing is in test mode, so there are no payment details to manage."}
    try:
        url = prov.portal_url(tenant)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    return {"url": url} if url else {"message": "You can manage payment details here once you've chosen a plan."}


PAUSE_MONTHS = (1, 2, 3)


def current_pause(b):
    """The pause that's coming up or running now (a finished one counts as nothing)."""
    p = (b or {}).get("pause") or None
    return p if p and p.get("resumes_at") and p["resumes_at"] > db.now() else None
CANCEL_REASONS = ("too_expensive", "not_enough_use", "seasonal", "wrong_answers", "missing_feature", "switching", "other")


def pause(tenant, months):
    """Pause from the end of the paid period for `months`, then carry on automatically."""
    b = tenant.get("billing") or empty()
    st = entitlements.status_of(tenant)
    if st not in ("active", "past_due"):
        raise HTTPException(409, "Only a running paid plan can be paused" if st != "trialing"
                            else "You're on a free trial, so there's nothing to pause. You can cancel at no cost.")
    if months not in PAUSE_MONTHS:
        raise HTTPException(422, "Pause for 1, 2 or 3 months")
    if current_pause(b):
        raise HTTPException(409, "Your plan is already set to pause")
    if b.get("cancel_at_period_end"):
        raise HTTPException(409, "Your plan is set to end. Keep it first, then pause it.")
    now = db.now()
    starts = b.get("current_period_end") if b.get("current_period_end") and b["current_period_end"] > now else now
    resumes = starts + timedelta(days=30 * months)
    prov = providers.get(b.get("provider") or "manual") if b.get("subscription_id") else providers.get("manual")
    try:
        events = prov.pause(tenant, starts, resumes)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    except NotImplementedError:
        raise HTTPException(409, "Pausing isn't available with this payment provider")
    apply_events(prov.name if b.get("subscription_id") else (b.get("provider") or "manual"), events)
    log_event(tenant["_id"], "plan.paused", b.get("provider"), {"months": months, "starts_at": starts, "resumes_at": resumes})


def unpause(tenant):
    b = tenant.get("billing") or empty()
    if not current_pause(b):
        raise HTTPException(409, "Your plan isn't paused")
    prov = providers.get(b.get("provider") or "manual") if b.get("subscription_id") else providers.get("manual")
    try:
        events = prov.unpause(tenant)
    except providers.ProviderError as e:
        raise HTTPException(502, str(e))
    apply_events(prov.name if b.get("subscription_id") else (b.get("provider") or "manual"), events)
    log_event(tenant["_id"], "plan.unpaused", b.get("provider"))


def cancel_feedback(tenant, reason, details):
    """Why they're leaving (asked in the cancel steps). Kept on the business and in the billing log."""
    if reason not in CANCEL_REASONS:
        reason = "other"
    fb = {"reason": reason, "details": (details or "").strip()[:1000] or None, "at": db.now()}
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"billing.cancel_feedback": fb}})
    log_event(tenant["_id"], "cancel.feedback", None, {"reason": reason, "details": fb["details"]})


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
            if not must_move(b):
                raise HTTPException(502, str(e))
            # retired provider that can't be reached: record the cancellation here, and flag it to cancel by hand there
            events = providers.get("manual").cancel(tenant)
            log_event(tenant["_id"], "cancel.provider_unreachable", prov.name,
                      {"subscription_id": b["subscription_id"], "action": f"Cancel it by hand in {prov.name.title()}"})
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
    from app.services.billing.providers.manual import period_end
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
    sub_at = b.get("subscribed_at") or b.get("last_payment_at") or b.get("trial_started_at") or t.get("created_at")
    sub_str = sub_at.isoformat() if hasattr(sub_at, "isoformat") else (str(sub_at) if sub_at else None)
    return {"plan": shown, "status": st, "trial_ends_at": b.get("trial_ends_at") if st == "trialing" else None,
            "current_period_end": b.get("current_period_end"), "cancel_at_period_end": bool(b.get("cancel_at_period_end")),
            "interval": b.get("interval"), "provider": b.get("provider") or prov.name,
            "usage": {k: v for k, v in usage(t).items() if k != "since"},
            "credits": credits.view(t["_id"], cur), "discount": d,
            "plans": [plans.public(plans.localise(p, cur)) for p in plans.listed(t["_id"])], "currency": cur, "feature_labels": plans.FEATURE_LABELS,
            "can_checkout": prov.configured() and (prov.name != "manual" or manual_checkout()),
            "test_mode": prov.name == "manual" and manual_checkout(),
            "trial_days": plans.TRIAL_DAYS, "needs_card": st == "pending",
            "live": entitlements.can_go_live(t),
            "intro_offer": plans.INTRO_OFFER["description"] if intro_offer(t, "month") else None,
            "pause": current_pause(b), "can_pause": st in ("active", "past_due") and not current_pause(b) and not b.get("cancel_at_period_end"),
            "pause_months": list(PAUSE_MONTHS), "subscribed_at": sub_str,
            "contact": {"sales": config.HELLO_EMAIL, "billing": config.BILLING_EMAIL, "support": config.SUPPORT_EMAIL},
            "must_move": bool(b.get("subscription_id") and st in entitlements.PAID and must_move(b) and prov.configured()
                              and prov.name != b.get("provider"))}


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


# ---------- owner controller workflows ----------

def _fresh_owner_view(tenant):
    from app.utils.common import out

    fresh = db.tenants.find_one({"_id": tenant["_id"]})
    return out(owner_view(fresh))


def checkout_for_request(tenant, client_ip, plan_id, interval, coupon=None):
    cleaned_coupon = (coupon or "").strip() or None
    return checkout({**tenant, "_client_ip": client_ip}, plan_id, interval, cleaned_coupon)


def cancel_and_view(tenant, reason=None, details=None):
    cancel(tenant)
    if reason:
        cancel_feedback(tenant, reason, details)
    return _fresh_owner_view(tenant)


def pause_and_view(tenant, months):
    pause(tenant, months)
    return _fresh_owner_view(tenant)


def unpause_and_view(tenant):
    unpause(tenant)
    return _fresh_owner_view(tenant)


def resume_and_view(tenant):
    resume(tenant)
    return _fresh_owner_view(tenant)


def referrals_view(tenant):
    from app.utils.common import out

    code = referrals.code_for(tenant)
    cur = plans.currency_for(tenant)
    rows = list(
        store.referrals.find({"referrer_tenant_id": tenant["_id"], "status": {"$ne": "void"}})
        .sort("created_at", -1)
        .limit(200)
    )
    referee_ids = [r["referee_tenant_id"] for r in rows]
    names = {
        t["_id"]: t.get("name")
        for t in db.tenants.find({"_id": {"$in": referee_ids}}, {"name": 1})
    }

    referral_items = []
    for row in rows:
        referral_items.append({
            "name": names.get(row["referee_tenant_id"]) or "A business",
            "status": row["status"],
            "signed_up_at": row["created_at"],
            "reward": referrals.reward_text(row),
        })

    return out({
        "code": code,
        "link": f"{config.PUBLIC_URL}/signup?ref={code}",
        "terms": referrals.describe(referrals.effective_terms(tenant), cur),
        "stats": referrals.stats(tenant["_id"]),
        "referrals": referral_items,
        "credits_balance_cents": credits.balance(tenant["_id"]).get(cur, 0),
        "currency": cur,
    })


async def process_webhook_payload(provider_name, headers, raw_body):
    from fastapi.concurrency import run_in_threadpool
    from app.http.controllers.base import ApiError

    if len(raw_body) > 1_000_000:
        raise ApiError("Too large", 413)

    try:
        applied = await run_in_threadpool(handle_webhook, provider_name, headers, raw_body)
    except providers.WebhookError as exc:
        raise ApiError(str(exc), 400) from exc
    except RetryLater as exc:
        raise ApiError(str(exc), 503) from exc
    except ValueError as exc:
        raise ApiError("Invalid JSON", 400) from exc

    return {"ok": True, "applied": applied}

