"""Payment providers behind one small interface. BILLING_PROVIDER picks the active one (default manual).

Every provider turns its webhooks into the same normalised events, which app/billing/service.py
applies to tenant.billing:

    Event = {"id": provider event id, "type": "checkout.completed" | "subscription.updated" |
             "subscription.canceled" | "payment.succeeded" | "payment.failed", "raw_type": str,
             "tenant_id"?, "customer_id"?, "subscription_id"?, "plan_id"?, "interval"? "month"|"year",
             "status"? trialing|active|past_due|canceled, "current_period_end"? dt, "trial_ends_at"? dt,
             "cancel_at_period_end"? bool, "amount_cents"? int, "currency"?, "coupon_code"?,
             "credit_used_cents"? int}

Secrets come from the environment only and are never logged or returned (status() gives booleans).
"""
import hashlib
import hmac
import logging

import httpx

from ... import config

log = logging.getLogger(__name__)


class ProviderError(Exception):
    """A provider call failed; the message is safe to show (no secrets)."""


class WebhookError(Exception):
    """Bad or unsigned webhook."""


class Provider:
    name = "base"
    supports_credit = False

    def configured(self):
        return False

    def create_checkout(self, tenant, plan, interval, coupon=None):
        """-> {"url": str} to send the owner to, or {"events": [Event]} applied straight away.
        coupon: a coupons doc, or a one-off discount dict (referral) with "ephemeral": True."""
        raise NotImplementedError

    def change_plan(self, tenant, plan, interval):
        """Switch an existing subscription. -> [Event] to apply now (the webhook confirms later)."""
        raise NotImplementedError

    def portal_url(self, tenant):
        return None

    def cancel(self, tenant):
        raise NotImplementedError

    def resume(self, tenant):
        raise NotImplementedError

    def verify_and_parse_webhook(self, headers, raw_body):
        """-> [Event]. Raises WebhookError when the signature is missing, wrong or too old."""
        raise WebhookError("This provider has no webhooks")

    def sync_coupon(self, coupon):
        """Create the coupon at the provider. -> provider ids to store in coupon.provider_ids[name], or None."""
        return None

    def apply_credit(self, customer_id, amount_cents, currency, reason):
        raise NotImplementedError


def success_url(state="done"):
    return f"{config.PUBLIC_URL}/admin/#/billing/{state}"


def http(method, url, *, auth_header, form=None, json=None, params=None):
    """One provider API call. -> parsed JSON. Raises ProviderError with the provider's message."""
    try:
        r = httpx.request(method, url, headers={"Authorization": auth_header}, data=form, json=json,
                          params=params, timeout=20)
    except httpx.HTTPError as e:
        raise ProviderError(f"Couldn't reach the payment provider ({type(e).__name__})")
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 400:
        err = data.get("error") if isinstance(data, dict) else None
        msg = (err.get("message") or err.get("detail")) if isinstance(err, dict) else None
        log.warning("payment provider %s %s -> %s", method, url.split("?")[0], r.status_code)
        raise ProviderError(msg or f"The payment provider refused the request ({r.status_code})")
    return data


def signed(secret, message):
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def get(name=None):
    from . import manual, paddle, stripe
    name = name or config.BILLING_PROVIDER
    return {"stripe": stripe.Stripe, "paddle": paddle.Paddle}.get(name, manual.Manual)()


def status():
    """For the platform admin: which provider is active and whether its keys are set (booleans only)."""
    return {"active": config.BILLING_PROVIDER, "providers": {
        "manual": {"configured": True},
        "stripe": {"configured": get("stripe").configured(), "secret_key": bool(config.STRIPE_SECRET_KEY),
                   "webhook_secret": bool(config.STRIPE_WEBHOOK_SECRET),
                   "test_keys": (config.STRIPE_SECRET_KEY or "").startswith(("sk_test_", "rk_test_"))},
        "paddle": {"configured": get("paddle").configured(), "api_key": bool(config.PADDLE_API_KEY),
                   "webhook_secret": bool(config.PADDLE_WEBHOOK_SECRET), "env": config.PADDLE_ENV}},
        "webhook_urls": {"stripe": f"{config.PUBLIC_URL}/api/billing/webhook/stripe",
                         "paddle": f"{config.PUBLIC_URL}/api/billing/webhook/paddle"}}
