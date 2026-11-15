"""Called by other modules at lifecycle points (imported optionally, see app/api/admin.py)."""
from . import referrals, service


def on_tenant_created(tenant):
    """New business: give it a referral code and attach the referral from ?ref=. The 14-day trial starts once a
    card is added at checkout (nothing is charged until it ends); with no payment provider (test mode) it
    starts straight away."""
    from .providers import get as provider
    if provider().name == "manual":
        service.start_trial(tenant["_id"])
    else:
        service.await_card(tenant["_id"])
    referrals.code_for(tenant)
    referrals.attach(tenant)
