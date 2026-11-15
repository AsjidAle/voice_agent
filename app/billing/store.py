"""Collection handles for app/billing (shapes in app/models.py)."""
from .. import db

plans = db.db.plans
coupons = db.db.coupons
coupon_redemptions = db.db.coupon_redemptions
referrals = db.db.referrals
credits = db.db.credits
billing_events = db.db.billing_events
billing_settings = db.db.billing_settings
webhook_events = db.db.webhook_events
platform_audit = db.db.platform_audit


