"""Referrals: every business has a code; a business that signs up with it is a referral.

Terms come from the program (billing_settings "referrals", versioned) or the referrer's own override
(tenant.referral_terms, same shape; its keys win over the program's). A referral keeps a snapshot of
its terms from sign-up. When the platform admin changes terms they choose a scope (apply_to):
  "new_only"         only future sign-ups get the new terms
  "include_pending"  referrals not yet rewarded (signed_up, converted) are re-snapshotted too
The referee's discount is applied at their checkout. On their first payment the referral converts; the
referrer's reward (credit, credits ledger) waits HOLD_DAYS and is given only if the referred business is still
paying then, never refunded, and run by different people (release_due, hourly). It's never more than the referred
business paid. Tiers change the referrer's reward from the (after_conversions + 1)-th conversion on.

So a referral can't be farmed: paying for a business of your own and claiming the 14-day refund earns nothing, and
a reward priced from the referrer's (bigger) plan can't be worth more than the payment that earned it.
"""
import logging
import math
import secrets
import threading
from datetime import timedelta

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.models import db
from app.services.billing import credits, entitlements, log_event
from app.models import billing_store as store
from app.services.billing.coupons import money

log = logging.getLogger(__name__)
HOLD_DAYS = 30        # a reward waits this long after the referred business's first payment (refunds: 14 days)
RECHECK_DAYS = 7      # their renewal failed (or a trial is running) at that point: look again a week later
MAX_CREDIT_CENTS = 1_000_000       # the most a referral reward or discount amount can be set to ($/£10,000)

_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REFEREE_KINDS = ("percent", "amount", "free_months")
REFERRER_KINDS = ("credit_amount", "free_months", "percent_next_invoice")
SCOPES = ("new_only", "include_pending")
DEFAULT_PROGRAM = {"_id": "referrals", "enabled": True,
                   "referee": {"enabled": True, "kind": "percent", "value": 20, "months": 3},
                   "referrer": {"enabled": True, "kind": "credit_amount", "value": 2000},
                   "tiers": [], "version": 1, "updated_at": None}


# ---------- codes ----------

def code_for(tenant):
    """The business's referral code, made on first use."""
    if tenant.get("referral_code"):
        return tenant["referral_code"]
    for _ in range(20):
        code = "".join(secrets.choice(_ALPHABET) for _ in range(6))
        try:
            r = db.tenants.update_one({"_id": tenant["_id"], "referral_code": {"$exists": False}}, {"$set": {"referral_code": code}})
        except DuplicateKeyError:
            continue
        if r.modified_count:
            tenant["referral_code"] = code
            return code
        return (db.tenants.find_one({"_id": tenant["_id"]}, {"referral_code": 1}) or {}).get("referral_code")
    raise RuntimeError("couldn't make a referral code")


# ---------- terms ----------

def program():
    doc = store.billing_settings.find_one({"_id": "referrals"})
    return {**DEFAULT_PROGRAM, **(doc or {})}


def _side(d, kinds, name):
    d = d or {}
    if not isinstance(d, dict):
        raise HTTPException(422, f"{name}: invalid")
    kind = d.get("kind") or kinds[0]
    if kind not in kinds:
        raise HTTPException(422, f"{name}: choose one of {', '.join(kinds)}")
    try:
        value = float(d.get("value") or 0)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{name}: the amount must be a number")
    if not math.isfinite(value) or value < 0:
        raise HTTPException(422, f"{name}: the amount must be a number, 0 or more")
    if kind in ("percent", "percent_next_invoice") and value > 100:
        raise HTTPException(422, f"{name}: use a percentage between 0 and 100")
    if kind == "free_months" and value > 36:
        raise HTTPException(422, f"{name}: at most 36 free months")
    if kind in ("amount", "credit_amount") and value > MAX_CREDIT_CENTS:
        raise HTTPException(422, f"{name}: at most {money(MAX_CREDIT_CENTS)}")
    out = {"enabled": bool(d.get("enabled", True)), "kind": kind,
           "value": value if kind in ("percent", "percent_next_invoice") else int(value)}
    if name == "Referee":
        out["months"] = max(1, min(36, _whole(d.get("months") or 1, f"{name}: months")))
    return out


def _whole(v, what):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{what}: use a whole number")
    if not math.isfinite(f):
        raise HTTPException(422, f"{what}: use a whole number")
    return int(f)


def clean_terms(body, partial=False):
    """Validate a program / override. partial: only the keys given (overrides)."""
    out = {}
    if not partial or "enabled" in body:
        out["enabled"] = bool(body.get("enabled", True))
    if not partial or "referee" in body:
        out["referee"] = _side(body.get("referee"), REFEREE_KINDS, "Referee")
    if not partial or "referrer" in body:
        out["referrer"] = _side(body.get("referrer"), REFERRER_KINDS, "Referrer")
    if not partial or "tiers" in body:
        tiers = []
        for t in body.get("tiers") or []:
            if not isinstance(t, dict):
                raise HTTPException(422, "Tiers: invalid")
            n = _whole(t.get("after_conversions") or 0, "Tiers")
            if n < 1 or n > 100_000:
                raise HTTPException(422, "Tiers start after 1 to 100000 conversions")
            tiers.append({"after_conversions": n, "referrer": _side(t.get("referrer"), REFERRER_KINDS, "Referrer")})
        out["tiers"] = sorted(tiers, key=lambda t: t["after_conversions"])
    return out


def effective_terms(referrer):
    p, o = program(), referrer.get("referral_terms") or {}
    keys = ("enabled", "referee", "referrer", "tiers")
    terms = {k: o[k] if k in o else p[k] for k in keys}
    return {**terms, "version": o.get("version") if o else p["version"], "source": "override" if o else "program",
            "program_version": p["version"]}


def referee_discount(terms):
    """The referee's one-off discount (a coupon-like dict for checkout) or None."""
    r = terms.get("referee") or {}
    if not terms.get("enabled") or not r.get("enabled") or not r.get("value"):
        return None
    months = int(r.get("months") or 1)
    d = {"ephemeral": True, "code": "REFERRAL", "kind": r["kind"], "value": r["value"],
         "duration": "once" if months == 1 else "repeating", "duration_months": months}
    d["description"] = "Referral: " + referee_text(r)
    return d


def referee_text(r, currency="usd"):
    months = int(r.get("months") or 1)
    if r["kind"] == "free_months":
        return f"{int(r['value'])} month{'s' if int(r['value']) != 1 else ''} free"
    off = f"{r['value']:g}% off" if r["kind"] == "percent" else f"{money(r['value'], currency)} off"
    return f"{off} {'the first month' if months == 1 else f'for {months} months'}"


def referrer_text(r, currency="usd"):
    if r["kind"] == "credit_amount":
        return f"{money(r['value'], currency)} credit"
    if r["kind"] == "free_months":
        return f"{int(r['value'])} month{'s' if int(r['value']) != 1 else ''} free"
    return f"{r['value']:g}% off your next invoice"


def describe(terms, currency="usd"):
    """-> {"referee": str, "referrer": str} in plain English, for the owner's referral page."""
    if not terms.get("enabled"):
        return {"referee": "The referral program is paused at the moment.", "referrer": "No rewards right now."}
    ee, er = terms.get("referee") or {}, terms.get("referrer") or {}
    referee = (f"Businesses you refer get {referee_text(ee, currency)}." if ee.get("enabled") and ee.get("value")
               else "Businesses you refer get our usual free trial.")
    if er.get("enabled") and er.get("value"):
        referrer = f"You get {referrer_text(er, currency)} for each one that starts paying."
        for t in terms.get("tiers") or []:
            if t["referrer"].get("enabled") and t["referrer"].get("value"):
                referrer += f" After {t['after_conversions']} paying referrals: {referrer_text(t['referrer'], currency)} each."
    else:
        referrer = "There's no reward for you on this program, but they still get their discount."
    return {"referee": referee, "referrer": referrer}


def snapshot(terms):
    return {**terms, "at": db.now()}


# ---------- lifecycle ----------

def attach(referee):
    """Record the referral for a new business from tenant.referred_by_code (self / unknown codes ignored)."""
    code = (referee.get("referred_by_code") or "").strip().upper()
    if not code:
        return None
    referrer = db.tenants.find_one({"referral_code": code})
    if not referrer or referrer["_id"] == referee["_id"] or same_people(referrer["_id"], referee["_id"]):
        return None
    terms = effective_terms(referrer)
    if not terms["enabled"]:
        return None
    doc = {"_id": db.new_id("rf"), "referrer_tenant_id": referrer["_id"], "referee_tenant_id": referee["_id"],
           "code": code, "status": "signed_up", "terms": snapshot(terms), "referee_discount": referee_discount(terms),
           "referrer_reward": None, "created_at": db.now(), "converted_at": None, "rewarded_at": None}
    try:
        store.referrals.insert_one(doc)
    except DuplicateKeyError:
        return None
    return doc


def pending_discount(tenant_id):
    """The referee discount still waiting to be used at this business's checkout, or None."""
    r = store.referrals.find_one({"referee_tenant_id": tenant_id, "status": "signed_up",
                                  "referee_discount_used_at": None})
    return (r or {}).get("referee_discount")


def discount_used(tenant_id):
    store.referrals.update_one({"referee_tenant_id": tenant_id}, {"$set": {"referee_discount_used_at": db.now()}})


def same_people(a, b):
    """Do two businesses share anyone (someone who's a member of both)? A referral between them earns nothing."""
    from app.services import accounts
    members = [m["user_id"] for m in accounts.memberships.find({"tenant_id": a}, {"user_id": 1})]
    return bool(members) and bool(accounts.memberships.find_one({"tenant_id": b, "user_id": {"$in": members}}))


def convert(referee_tenant_id, paid_cents=0, currency="usd"):
    """First payment by a referred business: converted. The referrer's reward waits HOLD_DAYS (release_due)."""
    now = db.now()
    return store.referrals.find_one_and_update(
        {"referee_tenant_id": referee_tenant_id, "status": "signed_up"},
        {"$set": {"status": "converted", "converted_at": now, "paid_cents": max(0, int(paid_cents or 0)),
                  "paid_currency": currency, "reward_due_at": now + timedelta(days=HOLD_DAYS)}},
        return_document=True)


def _held_back(r):
    """-> None when the referrer may have the reward now; "later" to look again in RECHECK_DAYS; else why not."""
    referee = db.tenants.find_one({"_id": r["referee_tenant_id"]}, {"billing": 1, "demo": 1})
    if not referee:
        return "the business was deleted"
    b = referee.get("billing") or {}
    if b.get("refunded_at") and r.get("converted_at") and b["refunded_at"] >= r["converted_at"]:
        return "their payment was refunded"
    if same_people(r["referrer_tenant_id"], r["referee_tenant_id"]):
        return "the same people run both businesses"
    st = entitlements.status_of(referee)
    if st in ("active", "paused"):
        return None
    if st in ("past_due", "trialing"):
        return "later"
    return f"they stopped paying within {HOLD_DAYS} days"


def release_due(now=None):
    """Give the rewards whose wait is over (or say why not). -> how many were given."""
    now, n = now or db.now(), 0
    for r in store.referrals.find({"status": "converted", "reward_due_at": {"$lte": now}}).limit(500):
        try:
            why = _held_back(r)
            if why == "later":
                store.referrals.update_one({"_id": r["_id"], "status": "converted"},
                                           {"$set": {"reward_due_at": now + timedelta(days=RECHECK_DAYS)}})
            elif why:
                store.referrals.update_one({"_id": r["_id"], "status": "converted"},
                                           {"$set": {"status": "void", "voided_at": now, "void_reason": why}})
            elif reward(r).get("status") == "rewarded":
                n += 1
            else:       # the terms give nothing: it stays converted, and isn't looked at again
                store.referrals.update_one({"_id": r["_id"], "status": "converted"}, {"$unset": {"reward_due_at": ""}})
        except Exception:      # noqa: BLE001 - one bad referral mustn't hold up the rest
            log.exception("referral reward %s", r["_id"])
    return n


def refunded(referee_tenant_id, what="refund"):
    """The referred business's payment was refunded or charged back: a reward still waiting is cancelled. One already
    given isn't taken back automatically: it's logged for the platform admin."""
    r = store.referrals.find_one({"referee_tenant_id": referee_tenant_id})
    if not r:
        return None
    reason = "their payment was charged back" if what == "chargeback" else "their payment was refunded"
    if r["status"] == "converted":
        store.referrals.update_one({"_id": r["_id"], "status": "converted"},
                                   {"$set": {"status": "void", "voided_at": db.now(), "void_reason": reason}})
    elif r["status"] == "rewarded":
        log_event(r["referrer_tenant_id"], "referral.rewarded_then_refunded", None,
                  {"referral_id": r["_id"], "referee_tenant_id": referee_tenant_id, "what": what,
                   "reward": r.get("referrer_reward"), "action": "Take the credit back by hand if it should go"})
    return store.referrals.find_one({"_id": r["_id"]})


_stop = threading.Event()


def start():
    """Release referral rewards whose wait is over: now, then every hour."""
    def loop():
        while not _stop.is_set():
            try:
                release_due()
            except Exception:      # noqa: BLE001
                log.exception("referral rewards")
            _stop.wait(3600)
    threading.Thread(target=loop, name="referral-rewards", daemon=True).start()


def stop():
    _stop.set()


def _reward_terms(r):
    terms = r["terms"]
    n = store.referrals.count_documents({"referrer_tenant_id": r["referrer_tenant_id"],
                                         "status": {"$in": ["converted", "rewarded"]}})
    side = terms.get("referrer") or {}
    for t in terms.get("tiers") or []:
        if n > t["after_conversions"]:
            side = t["referrer"]
    return side, n


def reward(r, force=False):
    """Give the referrer their credit. -> the referral doc (status "rewarded" when something was given)."""
    if r["status"] not in ("converted",) and not force:
        return r
    referrer = db.tenants.find_one({"_id": r["referrer_tenant_id"]})
    if not referrer:
        return r
    side, n = _reward_terms(r)
    if not r["terms"].get("enabled") or not side.get("enabled") or not side.get("value"):
        return r
    plan = entitlements.plan_of(referrer)
    if plan["_id"] == "free":
        referee = db.tenants.find_one({"_id": r["referee_tenant_id"]}) or {}
        plan = entitlements.plan_of(referee)
    cur = plan.get("currency") or "usd"
    interval = (referrer.get("billing") or {}).get("interval") or "month"
    if side["kind"] == "credit_amount":
        amount = int(side["value"])
    elif side["kind"] == "free_months":
        amount = int(side["value"]) * int(plan["price"]["month"])
    else:
        amount = round(plan["price"][interval] * side["value"] / 100)
    if not force and r.get("paid_cents"):
        # never more than the payment that earned it (in its own currency; across £/$ this is approximate)
        amount = min(amount, int(r["paid_cents"]))
    referee = db.tenants.find_one({"_id": r["referee_tenant_id"]}, {"name": 1}) or {}
    entry = credits.add(referrer["_id"], amount, cur, f"Referral reward: {referee.get('name') or 'a business you referred'}",
                        referral_id=r["_id"], key=None if force else f"referral:{r['_id']}:reward") if amount > 0 else None
    rew = {"kind": side["kind"], "value": side["value"], "amount_cents": amount, "currency": cur,
           "credit_id": entry and entry["_id"], "conversion_number": n}
    store.referrals.update_one({"_id": r["_id"]}, {"$set": {"status": "rewarded", "rewarded_at": db.now(), "referrer_reward": rew}})
    return store.referrals.find_one({"_id": r["_id"]})


def reapply(scope, referrer_tenant_id=None):
    """After a terms change. include_pending: re-snapshot referrals not yet rewarded. -> count updated."""
    if scope not in SCOPES:
        raise HTTPException(422, "Choose who the change applies to: new_only or include_pending")
    if scope == "new_only":
        return 0
    q = {"status": {"$in": ["signed_up", "converted"]}}
    if referrer_tenant_id:
        q["referrer_tenant_id"] = referrer_tenant_id
    n, tenants = 0, {}
    for r in store.referrals.find(q):
        tid = r["referrer_tenant_id"]
        if tid not in tenants:
            tenants[tid] = db.tenants.find_one({"_id": tid}) or {"_id": tid}
        terms = effective_terms(tenants[tid])
        if not referrer_tenant_id and terms["source"] == "override":
            continue     # a program change doesn't touch referrers with their own terms
        sets = {"terms": snapshot(terms)}
        if r["status"] == "signed_up" and not r.get("referee_discount_used_at"):
            sets["referee_discount"] = referee_discount(terms)
        store.referrals.update_one({"_id": r["_id"]}, {"$set": sets})
        n += 1
    return n


def save_program(body, scope, user_id):
    if scope not in SCOPES:
        raise HTTPException(422, "Choose who the change applies to: new_only or include_pending")
    terms = clean_terms(body)
    p = program()
    doc = {**terms, "version": int(p.get("version") or 1) + 1, "updated_at": db.now(), "updated_by": user_id}
    store.billing_settings.update_one({"_id": "referrals"}, {"$set": doc}, upsert=True)
    return program(), reapply(scope)


def save_override(tenant_id, body, scope, user_id):
    if scope not in SCOPES:
        raise HTTPException(422, "Choose who the change applies to: new_only or include_pending")
    t = db.tenants.find_one({"_id": tenant_id}, {"referral_terms": 1})
    if not t:
        raise HTTPException(404, "Not found")
    terms = clean_terms(body, partial=True)
    if not terms:
        raise HTTPException(422, "Nothing to override")
    version = int((t.get("referral_terms") or {}).get("version") or 0) + 1
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"referral_terms": {**terms, "version": version,
                                                                         "updated_at": db.now(), "updated_by": user_id}}})
    return reapply(scope, tenant_id)


def clear_override(tenant_id, scope):
    if scope not in SCOPES:
        raise HTTPException(422, "Choose who the change applies to: new_only or include_pending")
    db.tenants.update_one({"_id": tenant_id}, {"$unset": {"referral_terms": 1}})
    return reapply(scope, tenant_id)


def reward_text(r):
    rw = r.get("referrer_reward")
    if rw and rw.get("amount_cents"):
        return f"{money(rw['amount_cents'], rw.get('currency'))} credit"
    if r["status"] == "signed_up":
        return "When they start paying"
    if r["status"] == "converted" and r.get("reward_due_at"):
        d = r["reward_due_at"]
        return f"Due {d.day} {d:%b %Y}, if they're still subscribed"
    if r["status"] == "void" and r.get("void_reason"):
        return "No reward: " + r["void_reason"]
    return None


def stats(tenant_id):
    out = {"signed_up": 0, "converted": 0, "rewarded": 0}
    for row in store.referrals.aggregate([{"$match": {"referrer_tenant_id": tenant_id}},
                                          {"$group": {"_id": "$status", "n": {"$sum": 1}}}]):
        if row["_id"] in out:
            out[row["_id"]] = row["n"]
    # "signed up" counts everyone who joined; converted includes those already rewarded
    out["converted"] += out["rewarded"]
    out["signed_up"] += out["converted"]
    return out
