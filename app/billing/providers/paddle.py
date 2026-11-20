"""Paddle Billing (API v1, JSON over httpx; no SDK). PADDLE_ENV picks sandbox or live.

Checkout: a transaction whose checkout.url is our /pay page plus ?_ptxn=<transaction id>; /pay loads
Paddle.js (PADDLE_CLIENT_TOKEN), which opens the checkout. Paddle still needs a default payment link set in
Paddle > Checkout > Checkout configuration before it creates transactions, and live checkout only works on an
approved domain. Plans without a Paddle price id get a product + price made
on the fly and remembered in plan.provider_auto.paddle.
Webhook: header `Paddle-Signature: ts=<ts>;h1=<hex>` = HMAC-SHA256(secret, "<ts>:<raw body>"), 5 min tolerance.
Events used: subscription.* (created, updated, activated, trialing, past_due, paused, resumed, canceled),
transaction.completed, transaction.payment_failed.
Credits: Paddle has no simple customer balance API, so referral credit stays in our ledger.
"""
import hmac
import json
import math
import time
from datetime import datetime

from ... import config, db
from .. import store
from . import Provider, ProviderError, WebhookError, http, signed

TOLERANCE_S = 300
STATUS = {"active": "active", "trialing": "trialing", "past_due": "past_due", "paused": "paused", "canceled": "canceled"}


def _dt(v):
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")) if v else None
    except ValueError:
        return None


class Paddle(Provider):
    name = "paddle"

    def configured(self):
        return bool(config.PADDLE_API_KEY and config.PADDLE_CLIENT_TOKEN)

    @property
    def api(self):
        return "https://api.paddle.com" if config.PADDLE_ENV == "live" else "https://sandbox-api.paddle.com"

    def _call(self, method, path, body=None):
        if not self.configured():
            raise ProviderError("Paddle isn't set up on this server yet")
        return (http(method, self.api + path, auth_header=f"Bearer {config.PADDLE_API_KEY}", json=body) or {}).get("data") or {}

    def price_id(self, plan, interval, trial_days=None):
        set_id = ((plan.get("provider_price_ids") or {}).get("paddle") or {}).get(interval)
        if set_id and not trial_days:
            return set_id
        amount, cur = plan["price"][interval], (plan.get("currency") or "usd").upper()
        auto = (plan.get("provider_auto") or {}).get("paddle") or {}
        key = f"{interval}:{amount}:{cur}:{trial_days or 0}"
        if auto.get(key):
            return auto[key]
        product = auto.get("product")
        if not product:
            product = self._call("POST", "/products", {"name": plan["name"], "tax_category": "standard",
                                                      "custom_data": {"plan_id": plan["_id"]}})["id"]
            store.plans.update_one({"_id": plan["_id"]}, {"$set": {"provider_auto.paddle.product": product}})
        body = {"product_id": product, "description": f"{plan['name']} ({interval}ly)",
                "unit_price": {"amount": str(amount), "currency_code": cur},
                "billing_cycle": {"interval": interval, "frequency": 1}, "custom_data": {"plan_id": plan["_id"]}}
        if trial_days:
            body["trial_period"] = {"interval": "day", "frequency": int(trial_days)}
        pid = self._call("POST", "/prices", body)["id"]
        store.plans.update_one({"_id": plan["_id"]}, {"$set": {f"provider_auto.paddle.{key}": pid}})
        return pid

    def _discount_body(self, c, currency=None):
        kind, value = c["kind"], c.get("value") or 0
        if kind == "trial_days":
            return None
        body = {"description": (c.get("description") or c.get("code") or "Discount")[:500], "enabled_for_checkout": True}
        if kind in ("percent", "free_months"):
            body.update(type="percentage", amount=str(100 if kind == "free_months" else value))
        else:
            body.update(type="flat", amount=str(int(value)), currency_code=(c.get("currency") or currency or "usd").upper())
        months = int(value) if kind == "free_months" else int(c.get("duration_months") or 1)
        dur = "repeating" if kind == "free_months" and months > 1 else ("once" if kind == "free_months" else c.get("duration") or "once")
        body["recur"] = dur != "once"
        if dur == "repeating":
            body["maximum_recurring_intervals"] = months
        if not c.get("ephemeral"):
            body["code"] = c["code"]
            if c.get("max_redemptions"):
                body["usage_limit"] = int(c["max_redemptions"])
            if c.get("expires_at"):
                body["expires_at"] = c["expires_at"].strftime("%Y-%m-%dT%H:%M:%SZ")
        return body

    def sync_coupon(self, c):
        body = self._discount_body(c)
        return {"discount": self._call("POST", "/discounts", body)["id"]} if body else None

    def create_checkout(self, tenant, plan, interval, coupon=None):
        b, tid = tenant.get("billing") or {}, tenant["_id"]
        extra = int(coupon["value"]) if coupon and coupon.get("kind") == "trial_days" else 0
        trial = extra or None
        if b.get("status") == "trialing" and not b.get("subscription_id") and b.get("trial_ends_at"):
            left = math.ceil((b["trial_ends_at"] - db.now()).total_seconds() / 86400)
            if left >= 2:                          # keep the rest of the free trial
                trial = left + extra
        body = {"items": [{"price_id": self.price_id(plan, interval, trial), "quantity": 1}],
                "checkout": {"url": f"{config.PUBLIC_URL.rstrip('/')}/pay"},   # our page with Paddle.js
                "custom_data": {"tenant_id": tid, "plan_id": plan["_id"], "interval": interval,
                                "coupon_code": (coupon or {}).get("code")}}
        if b.get("customer_id"):
            body["customer_id"] = b["customer_id"]
        if coupon and not trial:
            if coupon.get("ephemeral"):
                body["discount_id"] = self._call("POST", "/discounts", self._discount_body(coupon, plan.get("currency")))["id"]
            else:
                ids = (coupon.get("provider_ids") or {}).get("paddle") or {}
                if not ids.get("discount"):
                    ids = self.sync_coupon(coupon) or {}
                    store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {"provider_ids.paddle": ids}})
                body["discount_id"] = ids["discount"]
        t = self._call("POST", "/transactions", body)
        url = (t.get("checkout") or {}).get("url")
        if not url:
            raise ProviderError("Paddle didn't return a checkout link. Set a default payment link in Paddle > Checkout > "
                                "Checkout configuration, and (live) get this domain approved.")
        return {"url": url}

    def change_plan(self, tenant, plan, interval):
        self._call("PATCH", f"/subscriptions/{tenant['billing']['subscription_id']}",
                   {"items": [{"price_id": self.price_id(plan, interval), "quantity": 1}],
                    "proration_billing_mode": "prorated_immediately",
                    "custom_data": {"tenant_id": tenant["_id"], "plan_id": plan["_id"], "interval": interval}})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.change_plan",
                 "tenant_id": tenant["_id"], "plan_id": plan["_id"], "interval": interval}]

    def portal_url(self, tenant):
        b = tenant.get("billing") or {}
        if not b.get("customer_id"):
            return None
        body = {"subscription_ids": [b["subscription_id"]]} if b.get("subscription_id") else {}
        data = self._call("POST", f"/customers/{b['customer_id']}/portal-sessions", body)
        return ((data.get("urls") or {}).get("general") or {}).get("overview")

    def pause(self, tenant, starts_at, resumes_at):
        sid = tenant["billing"]["subscription_id"]
        self._call("POST", f"/subscriptions/{sid}/pause",
                   {"effective_from": "next_billing_period", "resume_at": resumes_at.strftime("%Y-%m-%dT%H:%M:%SZ")})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.pause", "tenant_id": tenant["_id"],
                 "pause": {"starts_at": starts_at, "resumes_at": resumes_at}}]

    def unpause(self, tenant):
        b = tenant["billing"]
        p = b.get("pause") or {}
        if p.get("starts_at") and p["starts_at"] > db.now():
            self._call("PATCH", f"/subscriptions/{b['subscription_id']}", {"scheduled_change": None})   # not started yet
        else:
            self._call("POST", f"/subscriptions/{b['subscription_id']}/resume", {"effective_from": "immediately"})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.unpause",
                 "tenant_id": tenant["_id"], "pause": None}]

    def cancel(self, tenant):
        if (tenant["billing"].get("pause") or {}).get("starts_at"):
            self.unpause(tenant)     # Paddle allows one scheduled change at a time
        self._call("POST", f"/subscriptions/{tenant['billing']['subscription_id']}/cancel", {"effective_from": "next_billing_period"})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.cancel",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": True}]

    def resume(self, tenant):
        self._call("PATCH", f"/subscriptions/{tenant['billing']['subscription_id']}", {"scheduled_change": None})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.resume",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": False}]

    def verify_and_parse_webhook(self, headers, raw_body):
        secret = config.PADDLE_WEBHOOK_SECRET
        if not secret:
            raise WebhookError("Paddle webhooks aren't set up (PADDLE_WEBHOOK_SECRET)")
        parts = [p.split("=", 1) for p in (headers.get("paddle-signature") or "").split(";") if "=" in p]
        ts = next((v for k, v in parts if k.strip() == "ts"), None)
        sigs = [v.strip() for k, v in parts if k.strip() == "h1"]
        if not ts or not sigs or not ts.isdigit():
            raise WebhookError("Missing signature")
        if abs(time.time() - int(ts)) > TOLERANCE_S:
            raise WebhookError("Signature too old")
        want = signed(secret, ts.encode() + b":" + raw_body)
        if not any(hmac.compare_digest(want, s) for s in sigs):
            raise WebhookError("Bad signature")
        return parse(json.loads(raw_body))


def _when(value):
    """Paddle's ISO 8601 occurred_at -> aware datetime (None if missing or unreadable)."""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None
    except ValueError:
        return None


def parse(event):
    """Paddle notification JSON -> [normalised Event] (unknown types -> [])."""
    t, o = event.get("event_type") or "", event.get("data") or {}
    base, cd = {"id": event.get("event_id"), "raw_type": t, "occurred_at": _when(event.get("occurred_at"))}, o.get("custom_data") or {}
    if t == "subscription.canceled":
        return [{**base, "type": "subscription.canceled", "tenant_id": cd.get("tenant_id"),
                 "customer_id": o.get("customer_id"), "subscription_id": o.get("id")}]
    if t.startswith("subscription."):
        item = (o.get("items") or [{}])[0]
        st = STATUS.get(o.get("status"))
        ev = {**base, "type": "subscription.updated", "tenant_id": cd.get("tenant_id"), "customer_id": o.get("customer_id"),
              "subscription_id": o.get("id"), "status": st, "plan_id": cd.get("plan_id"),
              "current_period_end": _dt((o.get("current_billing_period") or {}).get("ends_at")),
              "cancel_at_period_end": (o.get("scheduled_change") or {}).get("action") == "cancel",
              "interval": (o.get("billing_cycle") or {}).get("interval"), "price_id": (item.get("price") or {}).get("id"),
              "trial_ends_at": _dt((item.get("trial_dates") or {}).get("ends_at")) if st == "trialing" else None}
        return [{k: v for k, v in ev.items() if v is not None or k == "cancel_at_period_end"}]
    if t in ("transaction.completed", "transaction.payment_failed"):
        ev = {**base, "tenant_id": cd.get("tenant_id"), "customer_id": o.get("customer_id"),
              "subscription_id": o.get("subscription_id"), "currency": (o.get("currency_code") or "").lower() or None}
        if t == "transaction.payment_failed":
            return [{**ev, "type": "payment.failed"}]
        total = ((o.get("details") or {}).get("totals") or {}).get("grand_total") or "0"
        out = []
        if cd.get("tenant_id"):
            out.append({**ev, "id": f"{base['id']}:checkout", "type": "checkout.completed", "plan_id": cd.get("plan_id"),
                        "interval": cd.get("interval"), "coupon_code": cd.get("coupon_code") or None})
        out.append({**ev, "type": "payment.succeeded", "amount_cents": int(float(total))})
        return out
    return []
