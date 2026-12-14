"""Paddle Billing (API v1, JSON over httpx; no SDK). Sandbox or live comes from the keys (env_of).

Checkout: a transaction whose checkout.url is our /pay page plus ?_ptxn=<transaction id>; /pay loads
Paddle.js (PADDLE_CLIENT_TOKEN), which opens the checkout. Paddle still needs a default payment link set in
Paddle > Checkout > Checkout configuration before it creates transactions, and live checkout only works on an
approved domain. Plans without a Paddle price id get a product + price made
on the fly and remembered in plan.provider_auto.paddle (sandbox) or .paddle_live (live).
Webhook: header `Paddle-Signature: ts=<ts>;h1=<hex>` = HMAC-SHA256(secret, "<ts>:<raw body>"), 5 min tolerance.
Events used: subscription.* (created, updated, activated, trialing, past_due, paused, resumed, canceled),
transaction.completed, transaction.payment_failed, adjustment.created|updated (refunds and chargebacks).
Credits: Paddle has no simple customer balance API, so referral credit stays in our ledger.

Nothing in a webhook's custom_data is trusted. The client token is public, and Paddle.js opens a checkout for any of
our prices with any customData (or changes the items of ours), so custom_data could name any business and any plan.
Instead:
  - the business: from the checkout our server created (its transaction id, kept in billing_checkouts, matched in
    service._find), or from a subscription we already know. A checkout someone opened in their own browser is ignored.
  - the plan and interval: from the price being paid (plans.for_price), never from what the checkout says; and a
    checkout of ours paid with any price but the one we set (items changed in the browser, e.g. to a free-trial
    price) switches nothing on.
  - discounts: made with enabled_for_checkout false and no code, so they can't be typed in or prefilled with Paddle.js;
    only our server attaches them, to the transactions it creates.
"""
import hmac
import json
import math
import time
from datetime import datetime
from urllib.parse import quote

from app.utils import config
from app.models import db
from app.models import plans, billing_store as store
from app.services.billing.providers import Provider, ProviderError, WebhookError, http, signed

TOLERANCE_S = 300
_COUNTRY = {"uk": "GB", "us": "US"}      # business region -> the country on its Paddle address
STATUS = {"active": "active", "trialing": "trialing", "past_due": "past_due", "paused": "paused", "canceled": "canceled"}


def env_of(api_key, client_token):
    """-> "live" | "sandbox". Paddle's sandbox is a separate account whose keys say so: API keys pdl_sdbx_ / pdl_live_,
    client tokens test_ / live_. With no prefix to go by, sandbox."""
    api_key, client_token = (api_key or "").strip(), (client_token or "").strip()
    if api_key.startswith(("pdl_live_", "pdl_sdbx_")):
        return "live" if api_key.startswith("pdl_live_") else "sandbox"
    return "live" if client_token.startswith("live_") else "sandbox"


def keys_match(api_key, client_token):
    """False when the API key and the client token are from different accounts (one sandbox, one live)."""
    api_key = (api_key or "").strip()
    if not api_key.startswith(("pdl_live_", "pdl_sdbx_")) or not (client_token or "").strip():
        return True
    return env_of(api_key, None) == env_of(None, client_token)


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
    def env(self):
        """-> "live" | "sandbox", from the keys themselves: API keys start pdl_live_ / pdl_sdbx_, client tokens
        live_ / test_ (older API keys have no prefix, so the client token decides for them)."""
        return env_of(config.PADDLE_API_KEY, config.PADDLE_CLIENT_TOKEN)

    @property
    def store_key(self):
        """Where IDs made at Paddle are remembered (plan.provider_auto.<key>, coupon.provider_ids.<key>). Sandbox and live
        are separate accounts whose IDs don't work in each other, so live keeps its own set."""
        return "paddle_live" if self.env == "live" else "paddle"

    @property
    def api(self):
        return "https://api.paddle.com" if self.env == "live" else "https://sandbox-api.paddle.com"

    def _call(self, method, path, body=None):
        if not self.configured():
            raise ProviderError("Paddle isn't set up on this server yet")
        return (http(method, self.api + path, auth_header=f"Bearer {config.PADDLE_API_KEY}", json=body) or {}).get("data") or {}

    def price_id(self, plan, interval, trial_days=None):
        set_id = ((plan.get("provider_price_ids") or {}).get("paddle") or {}).get(interval)
        if set_id and not trial_days:
            return set_id
        amount, cur = plan["price"][interval], (plan.get("currency") or "usd").upper()
        auto = (plan.get("provider_auto") or {}).get(self.store_key) or {}
        key = f"{interval}:{amount}:{cur}:{trial_days or 0}"
        if auto.get(key):
            return auto[key]
        product = auto.get("product")
        if not product:
            product = self._call("POST", "/products", {"name": plan["name"], "tax_category": "standard",
                                                      "custom_data": {"plan_id": plan["_id"]}})["id"]
            store.plans.update_one({"_id": plan["_id"]}, {"$set": {f"provider_auto.{self.store_key}.product": product}})
        body = {"product_id": product, "description": f"{plan['name']} ({interval}ly)",
                "unit_price": {"amount": str(amount), "currency_code": cur},
                "quantity": {"minimum": 1, "maximum": 1},          # one plan per business: no quantity stepper
                "billing_cycle": {"interval": interval, "frequency": 1}, "custom_data": {"plan_id": plan["_id"]}}
        if trial_days:
            body["trial_period"] = {"interval": "day", "frequency": int(trial_days)}
        pid = self._call("POST", "/prices", body)["id"]
        store.plans.update_one({"_id": plan["_id"]}, {"$set": {f"provider_auto.{self.store_key}.{key}": pid}})
        return pid

    def _discount_body(self, c, currency=None):
        kind, value = c["kind"], c.get("value") or 0
        if kind == "trial_days":
            return None
        # enabled_for_checkout false and no code: customers can't type it in or prefill it with Paddle.js (which would
        # skip our checks: who it's for, which plans, once per business); our server attaches it by id
        body = {"description": (c.get("description") or c.get("code") or "Discount")[:500], "enabled_for_checkout": False}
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
            if c.get("max_redemptions"):
                body["usage_limit"] = int(c["max_redemptions"])
            if c.get("expires_at"):
                body["expires_at"] = c["expires_at"].strftime("%Y-%m-%dT%H:%M:%SZ")
        return body

    def sync_coupon(self, c):
        body = self._discount_body(c)
        return {"discount": self._call("POST", "/discounts", body)["id"], "locked": True} if body else None

    def _lock_discount(self, coupon, ids):
        """A discount made before they were locked (ids without "locked") could be typed in at Paddle's checkout:
        switch that off, once."""
        if ids.get("locked"):
            return ids
        self._call("PATCH", f"/discounts/{ids['discount']}", {"enabled_for_checkout": False})
        ids = {**ids, "locked": True}
        store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {f"provider_ids.{self.store_key}": ids}})
        return ids

    def _prefill(self, tenant):
        """The Paddle customer and address for this business, so checkout opens straight on the card details
        instead of asking for an email and country we already have. -> (customer_id, address_id); either may be
        None (no email, a country checkout needs a postcode for and we have none, or the API key lacks the
        customer / address permissions); checkout then simply asks for what's missing."""
        email = tenant.get("_owner_email")
        cid = None
        try:
            if not cid and email:
                found = self._call("GET", "/customers?email=" + quote(email))
                cid = found[0]["id"] if isinstance(found, list) and found else \
                    self._call("POST", "/customers", {"email": email, "name": tenant.get("name") or None,
                                                      "custom_data": {"tenant_id": tenant["_id"]}})["id"]
            if not cid:
                return None, None
            country = _COUNTRY.get(tenant.get("region") or "")
            if not country:
                return cid, None
            from app.services.brain.bank import profile_fields
            from app.models.industry import roofing_guttering as pack
            f = profile_fields(tenant["_id"])
            postcode = pack.find_postcode(" ".join(str(f.get(k) or "") for k in ("address", "postcode")), tenant.get("region") or "uk")
            if not postcode:
                return cid, None
            norm = lambda v: (v or "").replace(" ", "").upper()
            have = self._call("GET", f"/customers/{cid}/addresses?status=active")
            aid = next((a["id"] for a in have if a.get("country_code") == country and norm(a.get("postal_code")) == norm(postcode)), None) \
                if isinstance(have, list) else None
            if not aid:
                aid = self._call("POST", f"/customers/{cid}/addresses", {"country_code": country, "postal_code": postcode})["id"]
            return cid, aid
        except (ProviderError, KeyError, IndexError, TypeError):
            return cid, None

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
        price = self.price_id(plan, interval, trial)
        body = {"items": [{"price_id": price, "quantity": 1}],
                "checkout": {"url": f"{config.PUBLIC_URL.rstrip('/')}/pay"},   # our page with Paddle.js
                # for people reading it in Paddle's dashboard only: webhooks never trust it (see the top of this file)
                "custom_data": {"tenant_id": tid, "plan_id": plan["_id"], "interval": interval,
                                "coupon_code": (coupon or {}).get("code")}}
        cid, aid = self._prefill(tenant)
        if cid:
            body["customer_id"] = cid
            if aid:
                body["address_id"] = aid
        if coupon and not trial:
            if coupon.get("ephemeral"):
                body["discount_id"] = self._call("POST", "/discounts", self._discount_body(coupon, plan.get("currency")))["id"]
            else:
                ids = (coupon.get("provider_ids") or {}).get(self.store_key) or {}
                if not ids.get("discount"):
                    ids = self.sync_coupon(coupon) or {}
                    store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {f"provider_ids.{self.store_key}": ids}})
                body["discount_id"] = self._lock_discount(coupon, ids)["discount"]
        t = self._call("POST", "/transactions", body)
        if not (t.get("checkout") or {}).get("url") or not t.get("id"):
            raise ProviderError("Paddle didn't return a checkout link. Set a default payment link in Paddle > Checkout > "
                                "Checkout configuration, and (live) get this domain approved.")
        # our own checkout page (/checkout/<txn>): our order summary with Paddle's card form inline
        return {"url": f"{config.PUBLIC_URL.rstrip('/')}/checkout/{t['id']}", "checkout_ref": t["id"], "checkout_price": price,
                "pending": {"transaction_id": t["id"], "customer_id": cid, "address_id": aid}}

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


_RENEWAL = ("subscription_recurring", "subscription_charge", "subscription_update", "subscription_payment_method_change")
REFUNDS = ("refund", "chargeback")


def _price(item):
    return (item.get("price") or {}).get("id") or item.get("price_id")


def parse(event):
    """Paddle notification JSON -> [normalised Event] (unknown types -> []). Never from custom_data (top of this file):
    checkout_ref names the transaction a checkout or subscription came from, which service._find matches to a checkout
    our server created; match_customer=False: an unknown subscription is never matched through its Paddle customer."""
    t, o = event.get("event_type") or "", event.get("data") or {}
    base = {"id": event.get("event_id"), "raw_type": t, "occurred_at": _when(event.get("occurred_at")), "match_customer": False}
    if t == "subscription.canceled":
        return [{**base, "type": "subscription.canceled", "customer_id": o.get("customer_id"), "subscription_id": o.get("id")}]
    if t.startswith("subscription."):
        item = (o.get("items") or [{}])[0]
        price = _price(item)
        plan_id, interval = plans.for_price("paddle", price)
        st = STATUS.get(o.get("status"))
        ev = {**base, "type": "subscription.updated", "customer_id": o.get("customer_id"),
              "subscription_id": o.get("id"), "status": st, "plan_id": plan_id, "price_id": price,
              "current_period_end": _dt((o.get("current_billing_period") or {}).get("ends_at")),
              "cancel_at_period_end": (o.get("scheduled_change") or {}).get("action") == "cancel",
              "interval": interval or (o.get("billing_cycle") or {}).get("interval"),
              "trial_ends_at": _dt((item.get("trial_dates") or {}).get("ends_at")) if st == "trialing" else None}
        ev = {k: v for k, v in ev.items() if v is not None or k == "cancel_at_period_end"}
        if t == "subscription.created" and o.get("transaction_id"):
            # made by a checkout: it takes over from any older subscription, but only if that checkout was ours
            return [{**ev, "id": f"{base['id']}:checkout", "type": "checkout.completed", "checkout_ref": o["transaction_id"]}, ev]
        return [ev]
    if t in ("transaction.completed", "transaction.payment_failed"):
        first = o.get("origin") not in _RENEWAL         # the checkout's own transaction, not a renewal
        ev = {**base, "customer_id": o.get("customer_id"), "subscription_id": o.get("subscription_id"),
              "currency": (o.get("currency_code") or "").lower() or None, "checkout_ref": o.get("id") if first else None}
        if t == "transaction.payment_failed":
            return [{**ev, "type": "payment.failed"}]
        total = ((o.get("details") or {}).get("totals") or {}).get("grand_total") or "0"
        out = []
        if first:
            items = o.get("items") or ((o.get("details") or {}).get("line_items")) or [{}]
            price = _price(items[0])
            plan_id, interval = plans.for_price("paddle", price)
            out.append({**ev, "id": f"{base['id']}:checkout", "type": "checkout.completed", "plan_id": plan_id,
                        "interval": interval, "price_id": price})
        out.append({**ev, "type": "payment.succeeded", "amount_cents": int(float(total))})
        return out
    if t in ("adjustment.created", "adjustment.updated"):
        if o.get("action") in REFUNDS and o.get("status") == "approved":
            return [{**base, "type": "payment.refunded", "customer_id": o.get("customer_id"),
                     "subscription_id": o.get("subscription_id"), "checkout_ref": o.get("transaction_id"),
                     "refund": o.get("action")}]
        return []
    return []
