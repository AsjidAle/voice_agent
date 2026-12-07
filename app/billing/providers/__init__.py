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

from ... import config, db

log = logging.getLogger(__name__)


_key_envs = {}


def key_env(name, key, live_api, sandbox_api, path, rejected=(401,)):
    """-> "live" | "sandbox": which of the provider's two APIs takes `key`, for keys that don't say so themselves
    (Polar's tokens and Kelviq's keys look the same in both). Sandbox and live are separate accounts, so a key works in
    exactly one: a GET on `path` answered with a status in `rejected` means the key isn't from there. Asked once per
    key and remembered while the app runs; when neither API can be reached or both refuse, "live" is assumed for now
    (calls will fail and say so) and it's asked again next time."""
    if not key:
        return "sandbox"
    k = (name, hashlib.sha256(key.encode()).hexdigest())
    if k in _key_envs:
        return _key_envs[k]
    for env, api in (("live", live_api), ("sandbox", sandbox_api)):
        try:
            r = httpx.get(api + path, headers={"Authorization": f"Bearer {key}", "Accept": "application/json"}, timeout=10)
        except httpx.HTTPError:
            return "live"
        if r.status_code not in rejected and r.status_code < 500:
            _key_envs[k] = env
            return env
    log.warning("%s: neither the live nor the sandbox API accepts the key", name)
    return "live"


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

    def pause(self, tenant, starts_at, resumes_at):
        """Stop billing from starts_at (the end of the paid period) until resumes_at, then carry on. -> [Event]"""
        raise NotImplementedError

    def unpause(self, tenant):
        """Restart now (or drop a pause that hasn't started yet). -> [Event]"""
        raise NotImplementedError

    def verify_and_parse_webhook(self, headers, raw_body):
        """-> [Event]. Raises WebhookError when the signature is missing, wrong or too old."""
        raise WebhookError("This provider has no webhooks")

    def sync_coupon(self, coupon):
        """Create the coupon at the provider. -> provider ids to store in coupon.provider_ids[name], or None."""
        return None

    def apply_credit(self, customer_id, amount_cents, currency, reason, key):
        """Add credit to the customer's balance. `key` is stable for one ledger entry: sending the same key again
        must never add the credit twice."""
        raise NotImplementedError

    def credit_applied(self, customer_id, key):
        """True when credit `key` is already on the customer's balance, None when the provider can't say. Asked
        before re-sending a credit whose earlier attempt may have reached the provider."""
        return None


def success_url(state="done"):
    return f"{config.PUBLIC_URL}/dashboard#/billing/{state}"


def http(method, url, *, auth_header, form=None, json=None, params=None, headers=None):
    """One provider API call. -> parsed JSON. Raises ProviderError with the provider's message."""
    try:
        r = httpx.request(method, url, headers={"Authorization": auth_header, **(headers or {})}, data=form, json=json,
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
        if not msg and isinstance(data, dict):        # Polar: {"error": "Code", "detail": "text" | [{"msg": …}]}
            det = data.get("detail")
            msg = det if isinstance(det, str) else (det[0].get("msg") if isinstance(det, list) and det and isinstance(det[0], dict) else None)
        log.warning("payment provider %s %s -> %s", method, url.split("?")[0], r.status_code)
        raise ProviderError(msg or f"The payment provider refused the request ({r.status_code})")
    return data


def signed(secret, message):
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def registry():
    """Every payment provider the platform can use: name -> class. To add one (e.g. Lemon Squeezy), write a
    module with the Provider interface and list it here; it then appears in the platform admin to switch to."""
    from . import kelviq, manual, paddle, polar, stripe
    return {"stripe": stripe.Stripe, "paddle": paddle.Paddle, "polar": polar.Polar, "kelviq": kelviq.Kelviq,
            "manual": manual.Manual}


_active_cache = [0.0, None, []]


def _settings():
    import time
    if time.time() - _active_cache[0] > 5:
        doc = db.db.billing_settings.find_one({"_id": "provider"}) or {}
        _active_cache[:] = [time.time(), doc.get("active"), list(doc.get("retired") or [])]
    return _active_cache


def active_name():
    """The provider new checkouts use: chosen in the platform admin (Billing settings), else BILLING_PROVIDER.
    Businesses already subscribed keep the provider they signed up with (tenant.billing.provider)."""
    name = _settings()[1] or config.BILLING_PROVIDER
    return name if name in registry() else "manual"


def retired():
    """Providers switched off as a fallback (account restricted, outage): businesses still paying through one are asked
    to re-enter their card with the active provider, with no charge until their paid period ends; the old
    subscription is then cancelled at that provider (app/billing/service.py)."""
    return [n for n in _settings()[2] if n in registry() and n != "manual"]


def set_active(name):
    if name not in registry():
        raise ValueError("Unknown payment provider")
    db.db.billing_settings.update_one({"_id": "provider"}, {"$set": {"active": name, "updated_at": db.now()}}, upsert=True)
    _active_cache[:] = [0.0, None, []]


def set_retired(name, on):
    if name not in registry() or name == "manual":
        raise ValueError("Unknown payment provider")
    db.db.billing_settings.update_one({"_id": "provider"}, {("$addToSet" if on else "$pull"): {"retired": name},
                                                            "$set": {"updated_at": db.now()}}, upsert=True)
    _active_cache[:] = [0.0, None, []]


def subscribers():
    """Businesses with a running subscription, by provider: who'd be affected by retiring one."""
    rows = db.tenants.aggregate([{"$match": {"billing.subscription_id": {"$nin": [None, ""]},
                                             "billing.status": {"$in": ["active", "trialing", "past_due", "paused"]}}},
                                 {"$group": {"_id": "$billing.provider", "n": {"$sum": 1}}}])
    return {r["_id"] or "manual": r["n"] for r in rows}


def get(name=None):
    return registry().get(name or active_name(), registry()["manual"])()


def status():
    from .paddle import keys_match as paddle_keys_match
    """For the platform admin: which provider is active and whether its keys are set (booleans only)."""
    return {"active": active_name(), "from_env": config.BILLING_PROVIDER, "providers": {
        "manual": {"configured": True},
        "stripe": {"configured": get("stripe").configured(), "secret_key": bool(config.STRIPE_SECRET_KEY),
                   "webhook_secret": bool(config.STRIPE_WEBHOOK_SECRET),
                   "test_keys": (config.STRIPE_SECRET_KEY or "").startswith(("sk_test_", "rk_test_"))},
        "paddle": {"configured": get("paddle").configured(), "api_key": bool(config.PADDLE_API_KEY),
                   "client_token": bool(config.PADDLE_CLIENT_TOKEN), "pay_page": f"{config.PUBLIC_URL}/pay",
                   "webhook_secret": bool(config.PADDLE_WEBHOOK_SECRET), "env": get("paddle").env,
                   "keys_match": paddle_keys_match(config.PADDLE_API_KEY, config.PADDLE_CLIENT_TOKEN)},
        "polar": {"configured": get("polar").configured(), "access_token": bool(config.POLAR_ACCESS_TOKEN),
                  "webhook_secret": bool(config.POLAR_WEBHOOK_SECRET), "env": get("polar").env},
        "kelviq": {"configured": get("kelviq").configured(), "api_key": bool(config.KELVIQ_API_KEY),
                   "webhook_secret": bool(config.KELVIQ_WEBHOOK_SECRET), "env": get("kelviq").env}},
        "retired": retired(), "subscribers": subscribers(),
        "webhook_urls": {"stripe": f"{config.PUBLIC_URL}/api/billing/webhook/stripe",
                         "paddle": f"{config.PUBLIC_URL}/api/billing/webhook/paddle",
                         "polar": f"{config.PUBLIC_URL}/api/billing/webhook/polar",
                         "kelviq": f"{config.PUBLIC_URL}/api/billing/webhook/kelviq"}}
