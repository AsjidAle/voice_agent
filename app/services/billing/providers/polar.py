"""Polar (polar.sh), a merchant of record like Paddle: Polar sells to the customer and handles VAT / sales tax.
REST over httpx, no SDK. Sandbox (sandbox-api.polar.sh) and production (api.polar.sh) are separate accounts with
separate tokens, products and webhooks; the token looks the same in both, so which API accepts it decides (key_env).

Checkout: POST /v1/checkouts/ with the plan's Polar product, the business id as external_customer_id (Polar pre-fills
and locks the owner's email) and our ids in metadata (Polar copies checkout metadata to the subscription and order).
The owner pays on Polar's hosted checkout page and comes back to Plan & billing.
Products: Polar prices belong to a product with one recurring interval, so each plan has a monthly and a yearly product,
made on the fly and remembered in plan.provider_auto.polar (sandbox) / .polar_live (production), unless the platform
admin pasted product ids in the plan editor (provider_price_ids.polar.month|year).
Webhooks: Standard Webhooks (headers webhook-id, webhook-timestamp, webhook-signature "v1,<base64>"; HMAC-SHA256 over
"<id>.<timestamp>.<raw body>"). The key is the base64-decoded part after "whsec_" for secrets made from 8 Sep 2026,
and the UTF-8 bytes of the whole "whsec_…" string for older ones; both are tried. 5 minute tolerance.
Events used: subscription.* (created, active, updated, canceled, uncanceled, past_due, paused, resumed, revoked),
order.paid and order.refunded (holds back a referral reward).
The business comes from the customer's external id (set only by our server), the plan from the product being paid
for (plans.for_price): never from metadata, which a checkout made anywhere else could fill in.
"""
import base64
import binascii
import hashlib
import hmac
import json
import logging
import math
import time
from datetime import datetime

from app.utils import config
from app.models import db
from app.models import plans, billing_store as store
from app.services.billing.providers import Provider, ProviderError, WebhookError, http, key_env, success_url

log = logging.getLogger(__name__)

TOLERANCE_S = 300
# Polar subscription status -> ours (None: leave the status as it is, e.g. a checkout still being paid)
STATUS = {"active": "active", "trialing": "trialing", "past_due": "past_due", "unpaid": "past_due",
          "trial_ended": "past_due", "paused": "paused", "canceled": "canceled", "incomplete": None,
          "incomplete_expired": "canceled"}


def _dt(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")) if v else None
    except ValueError:
        return None


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# Pinned so Polar's quarterly releases never change what the app sends or reads. Keep it the same as the
# webhook endpoint's "API Version" in the Polar dashboard; Polar keeps a version for about six months.
API_VERSION = "2026-10"
LIVE_API, SANDBOX_API = "https://api.polar.sh", "https://sandbox-api.polar.sh"


class Polar(Provider):
    name = "polar"

    def configured(self):
        return bool(config.POLAR_ACCESS_TOKEN)

    @property
    def env(self):
        return key_env("polar", config.POLAR_ACCESS_TOKEN, LIVE_API, SANDBOX_API, "/v1/products/?limit=1",
                       headers={"Polar-Version": API_VERSION})

    @property
    def live(self):
        return self.env == "live"

    @property
    def store_key(self):
        """Sandbox and production ids don't work in each other, so each keeps its own set."""
        return "polar_live" if self.live else "polar"

    @property
    def api(self):
        return LIVE_API if self.live else SANDBOX_API

    def _call(self, method, path, body=None):
        if not self.configured():
            raise ProviderError("Polar isn't set up on this server yet")
        return http(method, self.api + path, auth_header=f"Bearer {config.POLAR_ACCESS_TOKEN}", json=body,
                    headers={"Polar-Version": API_VERSION}) or {}

    # ---------- products ----------

    def product_id(self, plan, interval):
        """One Polar product per plan and interval, priced in every currency the plan has. Polar needs the organisation's
        default currency (USD) on every product, and picks the customer's currency at checkout (create_checkout)."""
        base = store.plans.find_one({"_id": plan["_id"]}) or plan          # the plan before localise(): its USD price
        for ids in (plan.get("provider_price_ids"), base.get("provider_price_ids")):
            set_id = ((ids or {}).get("polar") or {}).get(interval)
            if set_id:
                return set_id
        prices = {(base.get("currency") or "usd").lower(): int(base["price"][interval])}
        for cur, pr in (base.get("prices") or {}).items():
            if (pr or {}).get(interval):
                prices[cur.lower()] = int(pr[interval])
        prices.setdefault((plan.get("currency") or "usd").lower(), int(plan["price"][interval]))
        auto = (base.get("provider_auto") or {}).get(self.store_key) or {}
        key = f"{interval}:" + ",".join(f"{c}{a}" for c, a in sorted(prices.items()))
        if auto.get(key):
            return auto[key]
        pid = self._call("POST", "/v1/products/", {
            "name": f"{plan['name']} ({'Monthly' if interval == 'month' else 'Yearly'})"[:64],
            "recurring_interval": interval,
            "prices": [{"amount_type": "fixed", "price_amount": a, "price_currency": c} for c, a in prices.items()],
            "metadata": {"plan_id": plan["_id"], "interval": interval}})["id"]
        store.plans.update_one({"_id": plan["_id"]}, {"$set": {f"provider_auto.{self.store_key}.{key}": pid}})
        return pid

    def _currency_for(self, product_id, currency):
        """`currency` when the product has a price in it, else None (Polar then charges the default, USD)."""
        try:
            prod = self._call("GET", f"/v1/products/{product_id}")
        except ProviderError:
            return None
        have = {(p.get("price_currency") or "").lower() for p in prod.get("prices") or [] if not p.get("is_archived")}
        return currency if currency in have else None

    # ---------- discounts ----------

    def _discount_body(self, c, currency=None):
        kind, value = c["kind"], c.get("value") or 0
        if kind == "trial_days":
            return None
        body = {"name": (c.get("description") or c.get("code") or "Discount")[:200],
                "metadata": ({"coupon_code": c["code"]}
                    if c.get("code") else {})}
        if kind in ("percent", "free_months"):
            body.update(type="percentage", basis_points=10000 if kind == "free_months" else int(round(float(value) * 100)))
        else:
            body.update(type="fixed", amounts={(c.get("currency") or currency or "usd").lower(): int(value)})
        months = int(value) if kind == "free_months" else int(c.get("duration_months") or 1)
        dur = "repeating" if kind == "free_months" and months > 1 else ("once" if kind == "free_months" else c.get("duration") or "once")
        body["duration"] = dur
        if dur == "repeating":
            body["duration_in_months"] = months
        if not c.get("ephemeral"):
            body["code"] = c["code"]
            if c.get("max_redemptions"):
                body["max_redemptions"] = int(c["max_redemptions"])
            if c.get("expires_at"):
                body["ends_at"] = _iso(c["expires_at"])
        return body

    def sync_coupon(self, c):
        body = self._discount_body(c)
        return {"discount": self._call("POST", "/v1/discounts/", body)["id"]} if body else None

    # ---------- checkout and subscription changes ----------

    def create_checkout(self, tenant, plan, interval, coupon=None):
        b, tid = tenant.get("billing") or {}, tenant["_id"]
        extra = int(coupon["value"]) if coupon and coupon.get("kind") == "trial_days" else 0
        trial = extra or None
        if b.get("status") == "trialing" and not b.get("subscription_id") and b.get("trial_ends_at"):
            left = math.ceil((b["trial_ends_at"] - db.now()).total_seconds() / 86400)
            if left >= 2:                          # keep the rest of the free trial
                trial = left + extra
        if tenant.get("_carry_days"):              # moving from another provider: no charge until the paid period ends
            trial = max(trial or 0, int(tenant["_carry_days"]))
        product = self.product_id(plan, interval)
        cur = (plan.get("currency") or "usd").lower()
        body = {"products": [product],
                # the checkout is made from our server, so Polar can't tell the customer's country from the request:
                # name the plan's currency (GBP for UK businesses) when the product is priced in it
                "currency": cur if cur == "usd" else self._currency_for(product, cur),
                "external_customer_id": tid,
                "customer_name": (tenant.get("name") or "")[:256] or None,
                "metadata": {
                    "tenant_id": tid,
                    "plan_id": plan["_id"],
                    "interval": interval,
                    **(
                        {"coupon_code": coupon["code"]}
                        if coupon and coupon.get("code")
                        else {}
                    )
                },
                "success_url": success_url("done"),
                "return_url": success_url("cancelled"),
                "allow_discount_codes": False}
        if tenant.get("_owner_email"):
            body["customer_email"] = tenant["_owner_email"]
        if trial:
            body.update(trial_interval="day", trial_interval_count=min(int(trial), 1000))
        else:
            body["allow_trial"] = False
        if coupon and not (coupon.get("kind") == "trial_days"):
            if coupon.get("ephemeral"):
                body["discount_id"] = self._call("POST", "/v1/discounts/", self._discount_body(coupon, plan.get("currency")))["id"]
            else:
                ids = (coupon.get("provider_ids") or {}).get(self.store_key) or {}
                if not ids.get("discount"):
                    ids = self.sync_coupon(coupon) or {}
                    store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {f"provider_ids.{self.store_key}": ids}})
                if ids.get("discount"):
                    body["discount_id"] = ids["discount"]
        body = {k: v for k, v in body.items() if v is not None}
        co = self._call("POST", "/v1/checkouts/", body)
        if not co.get("url"):
            raise ProviderError("Polar didn't return a checkout link. Please try again.")
        return {"url": co["url"]}

    def _sub(self, tenant):
        return tenant["billing"]["subscription_id"]

    def change_plan(self, tenant, plan, interval):
        self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}",
                   {"product_id": self.product_id(plan, interval), "proration_behavior": "invoice"})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.change_plan",
                 "tenant_id": tenant["_id"], "plan_id": plan["_id"], "interval": interval}]

    def portal_url(self, tenant):
        b = tenant.get("billing") or {}
        if not (b.get("subscription_id") or b.get("customer_id")):
            return None
        s = self._call("POST", "/v1/customer-sessions/", {"external_customer_id": tenant["_id"],
                                                          "return_url": success_url("").rstrip("/")})
        return s.get("customer_portal_url")

    def pause(self, tenant, starts_at, resumes_at):
        self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}", {"pause_at_period_end": True, "resumes_at": _iso(resumes_at)})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.pause", "tenant_id": tenant["_id"],
                 "pause": {"starts_at": starts_at, "resumes_at": resumes_at}}]

    def unpause(self, tenant):
        p = tenant["billing"].get("pause") or {}
        if p.get("starts_at") and p["starts_at"] > db.now():
            self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}", {"pause_at_period_end": False})   # not started yet
        else:
            self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}", {"resume": True})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.unpause",
                 "tenant_id": tenant["_id"], "pause": None}]

    def cancel(self, tenant):
        if (tenant["billing"].get("pause") or {}).get("starts_at"):
            self.unpause(tenant)
        self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}", {"cancel_at_period_end": True})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.cancel",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": True}]

    def resume(self, tenant):
        self._call("PATCH", f"/v1/subscriptions/{self._sub(tenant)}", {"cancel_at_period_end": False})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.resume",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": False}]

    # ---------- webhooks ----------

    def verify_and_parse_webhook(self, headers, raw_body):
        secret = config.POLAR_WEBHOOK_SECRET
        if not secret:
            raise WebhookError("Polar webhooks aren't set up (POLAR_WEBHOOK_SECRET)")
        msg_id, ts = headers.get("webhook-id") or "", headers.get("webhook-timestamp") or ""
        sigs = [p.split(",", 1)[1] for p in (headers.get("webhook-signature") or "").split() if p.startswith("v1,")]
        if not msg_id or not ts.isdigit() or not sigs:
            raise WebhookError("Missing signature")
        if abs(time.time() - int(ts)) > TOLERANCE_S:
            raise WebhookError("Signature too old")
        content = f"{msg_id}.{ts}.".encode() + raw_body
        if not any(hmac.compare_digest(want, s) for want in
                   (base64.b64encode(hmac.new(k, content, hashlib.sha256).digest()).decode() for k in signing_keys(secret))
                   for s in sigs):
            raise WebhookError("Bad signature")
        return parse(json.loads(raw_body), msg_id)


def signing_keys(secret):
    """Standard Webhooks key (base64 after "whsec_"), then Polar's older key (the UTF-8 bytes of the whole secret)."""
    keys = []
    raw = secret[6:] if secret.startswith("whsec_") else secret
    try:
        keys.append(base64.b64decode(raw, validate=True))
    except (binascii.Error, ValueError):
        pass
    keys.append(secret.encode())
    return keys


def parse(payload, msg_id):
    """Polar webhook JSON -> [normalised Event] (unknown types -> [])."""
    t, o = payload.get("type") or "", payload.get("data") or {}
    md, cust = o.get("metadata") or {}, o.get("customer") or {}
    base = {"id": msg_id, "raw_type": t, "occurred_at": _dt(payload.get("timestamp"))}
    # the business: the customer's external id, which only our server sets (external_customer_id at checkout); never
    # the metadata, which a checkout made anywhere else could fill in
    tid = cust.get("external_id")
    who = {"tenant_id": tid, "customer_id": o.get("customer_id") or cust.get("id")}
    if t.startswith("subscription."):
        sid, st = o.get("id"), o.get("status")
        if t == "subscription.revoked" or STATUS.get(st) == "canceled":
            return [{**base, **who, "type": "subscription.canceled", "subscription_id": sid}]
        ours = STATUS.get(st)
        # the plan from the product being paid for: one we made or were given, or a product that names its plan
        plan_id, interval = plans.for_price("polar", o.get("product_id"))
        plan_id = plan_id or ((o.get("product") or {}).get("metadata") or {}).get("plan_id")
        if interval is None and o.get("recurring_interval") in ("month", "year"):
            interval = o["recurring_interval"]
        ev = {**base, **who, "type": "subscription.updated", "subscription_id": sid, "status": ours, "plan_id": plan_id,
              "interval": interval,
              "current_period_end": _dt(o.get("current_period_end")),
              "cancel_at_period_end": bool(o.get("cancel_at_period_end")),
              "trial_ends_at": _dt(o.get("trial_end")) if ours == "trialing" else None,
              "price_id": o.get("product_id")}
        ev = {k: v for k, v in ev.items() if v is not None or k == "cancel_at_period_end"}
        out = [ev]
        if t == "subscription.created" and tid and ours in ("active", "trialing"):
            out.insert(0, {**ev, "id": f"{msg_id}:checkout", "type": "checkout.completed",
                           "coupon_code": md.get("coupon_code") or None})
        return out
    if t == "order.paid":
        amount = o.get("total_amount")
        if amount is None:
            amount = o.get("amount") or 0
        return [{**base, **who, "type": "payment.succeeded", "subscription_id": o.get("subscription_id"),
                 "amount_cents": int(amount or 0), "currency": (o.get("currency") or "").lower() or None}]
    if t == "order.refunded" and o.get("status") == "refunded":    # refunded in full
        return [{**base, **who, "type": "payment.refunded", "subscription_id": o.get("subscription_id"), "refund": "refund"}]
    if t and not t.startswith(("checkout.", "customer.", "benefit", "product.", "discount.", "order.", "refund.")):
        log.info("polar webhook %s ignored", t)
    return []
