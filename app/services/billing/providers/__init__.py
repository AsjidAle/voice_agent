"""Payment providers (Stripe, Paddle, Polar, Kelviq, Manual) and shared helpers."""
import hashlib
import hmac

import httpx

from app.models import billing_store as store, db
from app.utils import config

_key_envs = {}


class ProviderError(Exception):
    """Raised when a payment provider rejects a request or is unreachable."""


class WebhookError(Exception):
    """Raised when an incoming webhook fails signature or configuration checks."""


class Provider:
    """Common interface implemented by each billing provider."""

    name = ""
    supports_credit = False

    def configured(self):
        return False

    def create_checkout(self, tenant, plan, interval, coupon=None):
        raise NotImplementedError

    def change_plan(self, tenant, plan, interval):
        raise NotImplementedError

    def portal_url(self, tenant):
        return None

    def pause(self, tenant, starts_at, resumes_at):
        raise NotImplementedError

    def unpause(self, tenant):
        raise NotImplementedError

    def cancel(self, tenant):
        raise NotImplementedError

    def resume(self, tenant):
        raise NotImplementedError

    def sync_coupon(self, coupon):
        return None

    def apply_credit(self, customer_id, amount_cents, currency, reason, key):
        raise NotImplementedError

    def credit_applied(self, customer_id, key):
        return False

    def verify_and_parse_webhook(self, headers, raw_body):
        raise WebhookError("Webhooks aren't supported by this provider")


def signed(secret, payload):
    """Lowercase hex HMAC-SHA256 signature."""
    body = payload.encode() if isinstance(payload, str) else payload
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def success_url(outcome=""):
    """Dashboard billing return URL for hosted checkouts and customer portals."""
    base = f"{config.PUBLIC_URL.rstrip('/')}/dashboard#/billing"
    return f"{base}/{outcome}" if outcome else base


def http(method, url, auth_header=None, json=None, form=None, params=None, headers=None, timeout=15):
    """Send an HTTP request to a provider REST API and return parsed JSON (or {})."""
    hdrs = dict(headers or {})
    if auth_header:
        hdrs["Authorization"] = auth_header
    try:
        r = httpx.request(
            method,
            url,
            headers=hdrs,
            json=json if form is None else None,
            data=form,
            params=params,
            timeout=timeout,
        )
    except httpx.HTTPError as e:
        raise ProviderError(f"Payment provider request failed: {e}") from e
    if r.status_code >= 400:
        detail = r.text[:500]
        try:
            err = r.json()
            if isinstance(err, dict):
                e_obj = err.get("error")
                detail = (
                    (e_obj.get("message") or e_obj.get("detail") if isinstance(e_obj, dict) else None)
                    or err.get("message")
                    or err.get("detail")
                    or detail
                )
        except ValueError:
            pass
        raise ProviderError(f"Provider error ({r.status_code}): {detail}")
    if not r.content:
        return {}
    try:
        return r.json()
    except ValueError:
        return {}


def key_env(name, key, live_api, sandbox_api, path, rejected=(401,)):
    """Detect whether an unprefixed API key belongs to live or sandbox, cached by SHA-256 hash."""
    key = (key or "").strip()
    if not key:
        return "sandbox"
    ck = (name, hashlib.sha256(key.encode()).hexdigest())
    if ck in _key_envs:
        return _key_envs[ck]
    hdrs = {"Authorization": f"Bearer {key}"}
    try:
        r = httpx.get(live_api + path, headers=hdrs, timeout=5)
    except httpx.HTTPError:
        return "live"
    if r.status_code not in rejected:
        _key_envs[ck] = "live"
        return "live"
    try:
        r2 = httpx.get(sandbox_api + path, headers=hdrs, timeout=5)
    except httpx.HTTPError:
        return "live"
    env = "sandbox" if r2.status_code not in rejected else "live"
    _key_envs[ck] = env
    return env


def registry():
    """Map of provider key -> Provider subclass."""
    from app.services.billing.providers import kelviq, manual, paddle, polar, stripe

    return {
        "paddle": paddle.Paddle,
        "polar": polar.Polar,
        "kelviq": kelviq.Kelviq,
        "stripe": stripe.Stripe,
        "manual": manual.Manual,
    }


def active_name():
    """Currently active billing provider key."""
    reg = registry()
    doc = store.billing_settings.find_one({"_id": "provider"})
    name = (doc or {}).get("active")
    if name in reg:
        return name
    return config.BILLING_PROVIDER if config.BILLING_PROVIDER in reg else "manual"


def set_active(name):
    """Persist the active billing provider for new checkouts."""
    if name not in registry():
        raise ValueError(f"Unknown payment provider: {name}")
    store.billing_settings.update_one(
        {"_id": "provider"},
        {"$set": {"active": name, "updated_at": db.now()}},
        upsert=True,
    )


def retired():
    """List of retired provider keys."""
    reg = registry()
    doc = store.billing_settings.find_one({"_id": "provider"})
    return [p for p in (doc or {}).get("retired") or [] if p in reg and p != "manual"]


def set_retired(name, is_retired):
    """Mark or unmark a billing provider as retired."""
    op = "$addToSet" if is_retired else "$pull"
    store.billing_settings.update_one(
        {"_id": "provider"},
        {op: {"retired": name}, "$set": {"updated_at": db.now()}},
        upsert=True,
    )


def get(name=None):
    """Instantiate the named provider, or the active provider when name is omitted."""
    reg = registry()
    key = (name or active_name()).strip().lower()
    return (reg.get(key) or reg["manual"])()


def subscribers():
    """Count of paying businesses per provider."""
    counts = {}
    for t in db.tenants.find(
        {"demo": {"$ne": True}, "billing.status": {"$in": ["trialing", "active", "past_due"]}},
        {"billing": 1},
    ):
        b = t.get("billing") or {}
        if not b.get("subscription_id") and b.get("provider") != "manual":
            continue
        p = b.get("provider")
        if p:
            counts[p] = counts.get(p, 0) + 1
    return counts


def status():
    """Provider status summary for platform admin and system checks."""
    from app.services.billing.providers import kelviq, manual, paddle, polar, stripe

    base_url = config.PUBLIC_URL.rstrip("/")
    p, po, k, s = paddle.Paddle(), polar.Polar(), kelviq.Kelviq(), stripe.Stripe()
    return {
        "active": active_name(),
        "retired": retired(),
        "subscribers": subscribers(),
        "webhook_urls": {
            name: f"{base_url}/api/billing/webhook/{name}"
            for name in ("paddle", "polar", "kelviq", "stripe")
        },
        "providers": {
            "paddle": {
                "configured": p.configured(),
                "api_key": bool(config.PADDLE_API_KEY),
                "webhook_secret": bool(config.PADDLE_WEBHOOK_SECRET),
                "client_token": bool(config.PADDLE_CLIENT_TOKEN),
                "env": p.env,
                "keys_match": paddle.keys_match(config.PADDLE_API_KEY, config.PADDLE_CLIENT_TOKEN),
                "pay_page": f"{base_url}/pay",
            },
            "polar": {
                "configured": po.configured(),
                "access_token": bool(config.POLAR_ACCESS_TOKEN),
                "webhook_secret": bool(config.POLAR_WEBHOOK_SECRET),
                "env": po.env,
            },
            "kelviq": {
                "configured": k.configured(),
                "api_key": bool(config.KELVIQ_API_KEY),
                "webhook_secret": bool(config.KELVIQ_WEBHOOK_SECRET),
                "env": k.env,
            },
            "stripe": {
                "configured": s.configured(),
                "secret_key": bool(config.STRIPE_SECRET_KEY),
                "webhook_secret": bool(config.STRIPE_WEBHOOK_SECRET),
                "test_keys": (config.STRIPE_SECRET_KEY or "").startswith("sk_test_"),
            },
            "manual": {
                "configured": manual.Manual().configured(),
            },
        },
    }


def switch_active_provider(active, user):
    """Switch the provider new checkouts use; existing subscriptions stay on theirs."""
    from app.http.controllers.base import ApiError
    from app.utils.common import audit

    if active not in registry():
        raise ApiError("Unknown payment provider", 422)
    if active != "manual" and not get(active).configured():
        raise ApiError("Add this provider's keys on the server first (see the card below).", 409)

    before = active_name()
    set_active(active)
    if active in retired():
        set_retired(active, False)

    audit(user, "billing.provider", active, {"from": before})
    return status()


def retire_provider(provider, is_retired, user):
    """Retire or restore a billing provider."""
    from app.http.controllers.base import ApiError
    from app.utils.common import audit

    if provider not in registry() or provider == "manual":
        raise ApiError("Unknown payment provider", 422)
    if is_retired and provider == active_name():
        raise ApiError("Switch new sign-ups to another provider first, then retire this one.", 409)

    set_retired(provider, is_retired)
    action = "billing.provider.retired" if is_retired else "billing.provider.restored"
    audit(user, action, provider, {"subscribers": subscribers().get(provider, 0)})
    return status()