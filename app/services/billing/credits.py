"""Credits ledger: money a business has to spend on its next invoices (referral rewards, goodwill).
Balance = sum of entries; a negative entry is credit used. Pushed to the provider's customer balance
where it has one (Stripe); otherwise it stays in this ledger (manual, Paddle)."""
import logging
from datetime import timedelta, timezone

from app.models import db
from app.models import billing_store as store

log = logging.getLogger(__name__)


def add(tenant_id, amount_cents, currency, reason, referral_id=None, push=True, key=None):
    """`key` makes the entry idempotent (e.g. the provider event it comes from): adding it again changes nothing."""
    import hashlib
    from pymongo.errors import DuplicateKeyError
    _id = "cr_" + hashlib.sha256(key.encode()).hexdigest()[:24] if key else db.new_id("cr")
    doc = {"_id": _id, "tenant_id": tenant_id, "amount_cents": int(amount_cents), "currency": currency,
           "reason": reason[:200], "referral_id": referral_id, "at": db.now(), "provider_applied": False}
    try:
        store.credits.insert_one(doc)
    except DuplicateKeyError:
        return store.credits.find_one({"_id": _id})
    if push and doc["amount_cents"] > 0:
        push_pending(tenant_id)
    return doc


def balance(tenant_id):
    rows = list(store.credits.aggregate([{"$match": {"tenant_id": tenant_id}},
                                         {"$group": {"_id": "$currency", "sum": {"$sum": "$amount_cents"}}}]))
    return {r["_id"]: r["sum"] for r in rows}


def view(tenant_id, currency):
    entries = list(store.credits.find({"tenant_id": tenant_id}).sort("at", -1).limit(50))
    return {"balance_cents": balance(tenant_id).get(currency, 0), "currency": currency,
            "entries": [{"at": e["at"], "amount_cents": e["amount_cents"], "reason": e["reason"]} for e in entries]}


PUSH_STALE_S = 600            # a push claimed this long ago was left by a worker that died: it may be taken over
UNSURE_AFTER_S = 23 * 3600    # the provider forgets idempotency keys after a day: past this, only re-send when it's
                              # confirmed the credit isn't there


def _claim_push(credit_id):
    """Claim one credit for pushing, so two workers (or two webhooks at once) can never both send it.
    -> the entry as it was before the claim, or None when it's taken or already sent."""
    from pymongo import ReturnDocument
    now = db.now()
    return store.credits.find_one_and_update(
        {"_id": credit_id, "provider_applied": False, "needs_check": {"$ne": True},
         "$or": [{"pushing_at": None}, {"pushing_at": {"$lt": now - timedelta(seconds=PUSH_STALE_S)}}]},
        {"$set": {"pushing_at": now}, "$min": {"first_try_at": now}}, return_document=ReturnDocument.BEFORE)


def push_pending(tenant_id):
    """Send unapplied credit to the provider's customer balance, when it has one and we know the customer. Each
    credit is claimed first and sent with its own idempotency key, so it reaches the provider once, even when two
    pushes run together or a worker dies between sending and recording it."""
    from app.services.billing import providers
    t = db.tenants.find_one({"_id": tenant_id}, {"billing": 1})
    b = (t or {}).get("billing") or {}
    prov = providers.get(b.get("provider"))
    if not b.get("customer_id") or not prov.supports_credit or not prov.configured():
        return 0
    n, cust = 0, b["customer_id"]
    for e in store.credits.find({"tenant_id": tenant_id, "provider_applied": False, "amount_cents": {"$gt": 0}}):
        claim = _claim_push(e["_id"])
        if not claim:
            continue
        tried = claim.get("first_try_at")           # an earlier attempt may have reached the provider
        try:
            there = prov.credit_applied(cust, e["_id"]) if tried else False
            if there is None and _age_s(tried) > UNSURE_AFTER_S:
                store.credits.update_one({"_id": e["_id"]}, {"$set": {"needs_check": True}, "$unset": {"pushing_at": ""}})
                log.error("credit %s: can't tell whether %s already has it; not re-sent (needs_check)", e["_id"], prov.name)
                continue
            if not there:
                prov.apply_credit(cust, e["amount_cents"], e["currency"], e["reason"], key=e["_id"])
        except Exception:
            log.exception("couldn't push credit %s to %s", e["_id"], prov.name)
            store.credits.update_one({"_id": e["_id"]}, {"$unset": {"pushing_at": ""}})   # first_try_at stays
            break
        store.credits.update_one({"_id": e["_id"]}, {"$set": {"provider_applied": True, "applied_at": db.now()},
                                                     "$unset": {"pushing_at": ""}})
        n += 1
    return n


def _age_s(dt):
    if not dt:
        return 0.0
    return (db.now() - (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))).total_seconds()
