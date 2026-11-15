"""Called by other modules at lifecycle points (imported optionally, see app/api/admin.py)."""
from . import referrals, service


def on_tenant_created(tenant):
    """New business: start the Pro trial, give it a referral code, attach the referral from ?ref=."""
    service.start_trial(tenant["_id"])
    referrals.code_for(tenant)
    referrals.attach(tenant)
