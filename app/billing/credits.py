"""Credits ledger: money a business has to spend on its next invoices (referral rewards, goodwill).
Balance = sum of entries; a negative entry is credit used. Pushed to the provider's customer balance
where it has one (Stripe); otherwise it stays in this ledger (manual, Paddle)."""
import logging

from .. import db
from . import store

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


def push_pending(tenant_id):
    """Send unapplied credit to the provider's customer balance, when it has one and we know the customer."""
    from . import providers
    t = db.tenants.find_one({"_id": tenant_id}, {"billing": 1})
    b = (t or {}).get("billing") or {}
    prov = providers.get(b.get("provider"))
    if not b.get("customer_id") or not prov.supports_credit or not prov.configured():
        return 0
    n = 0
    for e in store.credits.find({"tenant_id": tenant_id, "provider_applied": False, "amount_cents": {"$gt": 0}}):
        try:
            prov.apply_credit(b["customer_id"], e["amount_cents"], e["currency"], e["reason"])
        except Exception:
            log.exception("couldn't push credit %s to %s", e["_id"], prov.name)
            break
        store.credits.update_one({"_id": e["_id"]}, {"$set": {"provider_applied": True}})
        n += 1
    return n
