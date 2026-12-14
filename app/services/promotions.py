"""Coupons and the referral program, as the platform admin runs them. Every change goes in the audit log.
A coupon that has been used (or synced to a payment provider) keeps what it gives; only its admin fields change."""
import re

from app.models import db
from app.services.billing import coupons, referrals
from app.models import billing_store as store
from app.utils.common import audit, find_or_404, out


def _coupon_row(c):
    return {**{k: v for k, v in c.items() if k != "provider_ids"}, "id": c["_id"],
            "synced": sorted((c.get("provider_ids") or {}).keys()), "summary": coupons.describe(c)}



# ---------- coupons ----------

def list_coupons(q="", batch=""):
    query = {}
    if q.strip():
        rx = re.compile(re.escape(q.strip()), re.I)
        query["$or"] = [{"code": rx}, {"description": rx}]
    if batch:
        query["batch"] = batch
    return out({"coupons": [_coupon_row(c) for c in store.coupons.find(query).sort("created_at", -1).limit(2000)]})


def coupon(coupon_id):
    """One coupon with who used it and who it was issued to."""
    c = find_or_404(store.coupons, coupon_id)
    reds = list(store.coupon_redemptions.find({"coupon_id": coupon_id}).sort("at", -1))
    names = {t["_id"]: t.get("name") for t in db.tenants.find(
        {"_id": {"$in": [r["tenant_id"] for r in reds] + (c.get("issued_to") or [])}}, {"name": 1})}
    return out({**_coupon_row(c), "redemptions": [{**r, "name": names.get(r["tenant_id"])} for r in reds],
                "issued_to_orgs": [{"id": t, "name": names.get(t) or t} for t in c.get("issued_to") or []]})


def create_coupon(body, admin):
    c = coupons.create(body, admin["_id"])
    audit(admin, "coupon.create", c["_id"], {"code": c["code"], "kind": c["kind"], "value": c["value"]})
    return out(_coupon_row(c))


def bulk_coupons(count, prefix, terms, admin):
    batch, made = coupons.bulk(count, prefix, terms, admin["_id"])
    audit(admin, "coupon.bulk", batch, {"count": len(made), "prefix": prefix})
    return {"batch": batch, "codes": [c["code"] for c in made]}


def update_coupon(coupon_id, body, admin):
    c = find_or_404(store.coupons, coupon_id)
    editable = {k: body[k] for k in ("description", "active", "max_redemptions", "expires_at", "plan_ids") if k in body}
    if not (c.get("redeemed_count") or c.get("provider_ids")):   # what it gives can't change once used or synced
        editable.update({k: body[k] for k in ("kind", "value", "currency", "duration", "duration_months") if k in body})
    fields = {k: v for k, v in coupons.clean({**c, **editable}, partial=True).items() if k in editable}
    if "issued_to" in body:
        fields["issued_to"] = [str(t) for t in body["issued_to"] or []]
    store.coupons.update_one({"_id": coupon_id}, {"$set": fields})
    audit(admin, "coupon.update", coupon_id, dict(fields))
    return coupon(coupon_id)


def delete_coupon(coupon_id, admin):
    """Deactivate when it's been used (keeps the history); delete otherwise."""
    c = find_or_404(store.coupons, coupon_id)
    if c.get("redeemed_count"):
        store.coupons.update_one({"_id": coupon_id}, {"$set": {"active": False}})
        audit(admin, "coupon.deactivate", coupon_id, {"code": c["code"]})
        return {"deactivated": True}
    store.coupons.delete_one({"_id": coupon_id})
    audit(admin, "coupon.delete", coupon_id, {"code": c["code"]})
    return {"deleted": True}


def issue_coupon(coupon_id, tenant_ids, message, admin):
    c = find_or_404(store.coupons, coupon_id)
    ids, sent = coupons.issue(c, tenant_ids, admin["_id"], message)
    audit(admin, "coupon.issue", coupon_id, {"code": c["code"], "tenant_ids": ids, "notifications": sent})
    return {**coupon(coupon_id), "notified": sent}


# ---------- referral program ----------

def program():
    p = referrals.program()
    return out({**p, "preview": referrals.describe(p)})


def save_program(terms, apply_to, admin):
    p, n = referrals.save_program(terms, apply_to, admin["_id"])
    audit(admin, "referral.program", "referrals", {"terms": terms, "apply_to": apply_to, "version": p["version"], "updated": n})
    return out({**p, "preview": referrals.describe(p), "updated_referrals": n})


def list_referrals(status="", referrer=""):
    q = {**({"status": status} if status else {}), **({"referrer_tenant_id": referrer} if referrer else {})}
    rows = list(store.referrals.find(q).sort("created_at", -1).limit(1000))
    ids = {r["referrer_tenant_id"] for r in rows} | {r["referee_tenant_id"] for r in rows}
    names = {t["_id"]: t.get("name") for t in db.tenants.find({"_id": {"$in": list(ids)}}, {"name": 1})}
    overrides = [{"id": t["_id"], "name": t.get("name"), "terms": t["referral_terms"]}
                 for t in db.tenants.find({"referral_terms": {"$exists": True}}, {"name": 1, "referral_terms": 1})]
    return out({"referrals": [{**r, "referrer_name": names.get(r["referrer_tenant_id"]),
                               "referee_name": names.get(r["referee_tenant_id"]),
                               "reward_text": referrals.reward_text(r)} for r in rows],
                "overrides": overrides})


def set_referral_status(referral_id, status, give_reward, admin):
    r = find_or_404(store.referrals, referral_id)
    now, prev = db.now(), r["status"]
    if status == "void":
        store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "void", "voided_at": now}})
    elif status == "converted":
        store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "converted", "converted_at": r.get("converted_at") or now}})
        if give_reward:
            referrals.reward(store.referrals.find_one({"_id": referral_id}))
    else:
        store.referrals.update_one({"_id": referral_id}, {"$set": {"converted_at": r.get("converted_at") or now}})
        r = store.referrals.find_one({"_id": referral_id})
        r = referrals.reward(r, force=True) if give_reward and not r.get("referrer_reward") else r
        if r["status"] != "rewarded":
            store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "rewarded", "rewarded_at": now}})
    audit(admin, "referral.status", referral_id, {"from": prev, "to": status, "give_reward": give_reward})
    return out(store.referrals.find_one({"_id": referral_id}))
