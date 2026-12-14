"""Collection handles for app/billing (shapes in app/models.py)."""
from app.models import db

plans = db.db.plans
coupons = db.db.coupons
coupon_redemptions = db.db.coupon_redemptions
referrals = db.db.referrals
credits = db.db.credits
billing_events = db.db.billing_events
billing_settings = db.db.billing_settings
webhook_events = db.db.webhook_events
# checkouts our server started at a provider whose checkout data a customer can change in the browser (Paddle):
# {_id: "<provider>:<its id>", tenant_id, plan_id, interval, price_id, coupon_code, at, expires_at}. Its webhooks are matched
# to a business through these, never through the data the checkout carries (service._find).
checkouts = db.db.billing_checkouts
platform_audit = db.db.platform_audit


