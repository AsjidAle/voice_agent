"""Called by other modules at lifecycle points (imported optionally, see app/api/admin.py)."""
from app.services.billing import referrals, service


def on_tenant_created(tenant):
    """New business: give it a referral code and attach the referral from ?ref=. No free trial: it can set up
    and test straight away, and goes live once it pays (the first month is 30% off, plans.INTRO_OFFER)."""
    service.await_card(tenant["_id"])
    referrals.code_for(tenant)
    referrals.attach(tenant)
