"""Billing: plans and entitlements, payment providers, coupons, referrals and the credits ledger.

Collection shapes: app/models.py (BILLING section).

    plans.py         default plans, feature keys + labels, plan lookups
    entitlements.py  has_feature(tenant, key), limits(tenant), plan_of(tenant)  (hot path, cached)
    service.py       tenant.billing changes: trial, checkout, cancel/resume, webhook events, owner view
    coupons.py       coupon codes: validation, redemption, provider sync, bulk codes
    referrals.py     referral codes, program terms (versioned), conversions and rewards
    credits.py       credits ledger (balance = sum of entries)
    providers/       stripe | paddle | polar | kelviq | manual, chosen in the platform admin (or BILLING_PROVIDER)
    hooks.py         on_tenant_created(tenant), called by POST /api/tenants
"""
from app.models import db
from app.models.billing_store import (billing_events,
                                      billing_settings,
                                      checkouts,
                                      coupon_redemptions,
                                      credits as credits_c,
                                      coupons as coupons_c,
                                      platform_audit,
                                      referrals as referrals_c,
                                      webhook_events)


def ensure_indexes():
    coupons_c.create_index("code", unique=True)
    coupon_redemptions.create_index([("coupon_id", 1), ("tenant_id", 1)], unique=True)
    referrals_c.create_index("referee_tenant_id", unique=True)
    referrals_c.create_index([("referrer_tenant_id", 1), ("created_at", -1)])
    credits_c.create_index([("tenant_id", 1), ("at", -1)])
    billing_events.create_index([("tenant_id", 1), ("at", -1)])
    webhook_events.create_index("at", expireAfterSeconds=90 * 24 * 3600)
    checkouts.create_index("expires_at", expireAfterSeconds=0)
    checkouts.create_index("tenant_id")
    referrals_c.create_index([("status", 1), ("reward_due_at", 1)])
    platform_audit.create_index("at")
    db.tenants.create_index("referral_code", unique=True, sparse=True)
    db.tenants.create_index("billing.customer_id", sparse=True)
    db.tenants.create_index("billing.subscription_id", sparse=True)


def setup():
    """On startup: indexes, default plans (only into an empty collection), and billing (awaiting payment)
    for any business created before billing existed."""
    from app.models import plans
    from app.services.billing import service
    ensure_indexes()
    plans.seed_defaults()
    for t in db.tenants.find({"billing": {"$exists": False}}, {"_id": 1, "demo": 1}):
        if not t.get("demo"):
            service.await_card(t["_id"])


def log_event(tenant_id, kind, provider=None, details=None, event_id=None):
    billing_events.insert_one({"_id": db.new_id("be"), "tenant_id": tenant_id, "type": kind, "provider": provider,
                               "event_id": event_id, "details": details or {}, "at": db.now()})
