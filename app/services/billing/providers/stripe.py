"""Stripe over its REST API (form-encoded, httpx; no SDK).

Checkout: a Checkout Session in subscription mode. Plans without a Stripe price id get one made on
the fly (POST /v1/prices with product_data) and remembered in plan.provider_auto.stripe.
Webhook: header `Stripe-Signature: t=<ts>,v1=<hex>` = HMAC-SHA256(secret, "<ts>.<raw body>"), 5 min tolerance.
Events used: checkout.session.completed, customer.subscription.created|updated|deleted, invoice.paid,
invoice.payment_failed, charge.refunded (holds back a referral reward).
The plan comes from the subscription's price (plans.for_price, or the plan_id we put on prices we make), not from the
subscription's metadata, which stays the same when a customer switches plans in the billing portal.
"""
import hmac
import json
import time
from datetime import datetime, timezone

from app.utils import config
from app.models import db
from app.models import plans, billing_store as store
from app.services.billing.providers import Provider, ProviderError, WebhookError, http, signed, success_url

API = "https://api.stripe.com/v1"
TOLERANCE_S = 300
STATUS = {"trialing": "trialing", "active": "active", "past_due": "past_due", "unpaid": "past_due",
          "canceled": "canceled", "incomplete_expired": "canceled", "paused": "paused"}


def form(data, prefix=""):
    """Nested dict/list -> Stripe's form fields: a[b][0][c]=v."""
    out = {}
    items = data.items() if isinstance(data, dict) else enumerate(data)
    for k, v in items:
        key = f"{prefix}[{k}]" if prefix else str(k)
        if v is None:
            continue
        if isinstance(v, (dict, list)):
            out.update(form(v, key))
        elif isinstance(v, bool):
            out[key] = "true" if v else "false"
        else:
            out[key] = str(v)
    return out


def _ts(v):
    return datetime.fromtimestamp(int(v), timezone.utc) if v else None


class Stripe(Provider):
    name = "stripe"
    supports_credit = True

    def configured(self):
        return bool(config.STRIPE_SECRET_KEY)

    def _call(self, method, path, data=None, idempotency_key=None):
        if not self.configured():
            raise ProviderError("Stripe isn't set up on this server yet")
        if method == "GET":
            return http("GET", API + path, auth_header=f"Bearer {config.STRIPE_SECRET_KEY}", params=form(data or {}))
        return http(method, API + path, auth_header=f"Bearer {config.STRIPE_SECRET_KEY}", form=form(data or {}),
                    headers={"Idempotency-Key": idempotency_key} if idempotency_key else None)

    # ---------- prices and discounts ----------

    def price_id(self, plan, interval):
        set_id = ((plan.get("provider_price_ids") or {}).get("stripe") or {}).get(interval)
        if set_id:
            return set_id
        amount, cur = plan["price"][interval], plan.get("currency") or "usd"
        key = f"{interval}:{amount}:{cur}"
        auto = ((plan.get("provider_auto") or {}).get("stripe") or {}).get(key)
        if auto:
            return auto
        p = self._call("POST", "/prices", {"unit_amount": amount, "currency": cur, "recurring": {"interval": interval},
                                            "product_data": {"name": plan["name"], "metadata": {"plan_id": plan["_id"]}},
                                            "metadata": {"plan_id": plan["_id"]}})
        store.plans.update_one({"_id": plan["_id"]}, {"$set": {f"provider_auto.stripe.{key}": p["id"]}})
        return p["id"]

    def _coupon_params(self, c, plan_currency=None):
        kind, value = c["kind"], c.get("value") or 0
        d = {"name": (c.get("description") or c.get("code") or "Discount")[:40], "metadata": {"code": c.get("code") or ""}}
        if kind == "free_months":
            d.update(percent_off=100, duration="repeating" if int(value) > 1 else "once",
                     duration_in_months=int(value) if int(value) > 1 else None)
            return d
        if kind == "percent":
            d["percent_off"] = value
        elif kind == "amount":
            d.update(amount_off=int(value), currency=c.get("currency") or plan_currency or "usd")
        else:
            return None
        dur = c.get("duration") or "once"
        d["duration"] = dur
        if dur == "repeating":
            d["duration_in_months"] = int(c.get("duration_months") or 1)
        return d

    def sync_coupon(self, c):
        params = self._coupon_params(c)
        if not params:
            return None     # trial_days: applied as trial_period_days at checkout
        if c.get("max_redemptions"):
            params["max_redemptions"] = int(c["max_redemptions"])
        if c.get("expires_at"):
            params["redeem_by"] = int(c["expires_at"].timestamp())
        coupon = self._call("POST", "/coupons", params)
        promo = self._call("POST", "/promotion_codes", {"coupon": coupon["id"], "code": c["code"]})
        return {"coupon": coupon["id"], "promotion_code": promo["id"]}

    # ---------- checkout and subscriptions ----------

    def create_checkout(self, tenant, plan, interval, coupon=None):
        b, tid = tenant.get("billing") or {}, tenant["_id"]
        meta = {"tenant_id": tid, "plan_id": plan["_id"], "interval": interval, "coupon_code": (coupon or {}).get("code")}
        sub = {"metadata": {k: v for k, v in meta.items() if k != "coupon_code"}}
        params = {"mode": "subscription", "line_items": [{"price": self.price_id(plan, interval), "quantity": 1}],
                  "success_url": success_url("done"), "cancel_url": success_url("cancelled"),
                  "client_reference_id": tid, "metadata": meta, "subscription_data": sub}
        if b.get("customer_id"):
            params["customer"] = b["customer_id"]
        elif tenant.get("_owner_email"):
            params["customer_email"] = tenant["_owner_email"]
        trial_end = b.get("trial_ends_at") if b.get("status") == "trialing" and not b.get("subscription_id") else None
        if coupon and coupon.get("kind") == "trial_days":   # no trial otherwise: the first payment is taken now
            sub["trial_period_days"] = int(coupon["value"])
        elif trial_end and trial_end.timestamp() > time.time() + 2 * 86400:   # Stripe needs >= 48 h
            sub["trial_end"] = int(trial_end.timestamp())
        if coupon and coupon.get("kind") != "trial_days":
            ids = (coupon.get("provider_ids") or {}).get("stripe") or {}
            if coupon.get("ephemeral"):
                params["discounts"] = [{"coupon": self._call("POST", "/coupons", self._coupon_params(coupon, plan.get("currency")))["id"]}]
            else:
                if not ids.get("promotion_code"):
                    ids = self.sync_coupon(coupon) or {}
                    store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {"provider_ids.stripe": ids}})
                params["discounts"] = [{"promotion_code": ids["promotion_code"]}]
        s = self._call("POST", "/checkout/sessions", params)
        return {"url": s["url"]}

    def change_plan(self, tenant, plan, interval):
        sid = tenant["billing"]["subscription_id"]
        sub = self._call("GET", f"/subscriptions/{sid}")
        item = sub["items"]["data"][0]["id"]
        self._call("POST", f"/subscriptions/{sid}", {"items": [{"id": item, "price": self.price_id(plan, interval)}],
                                                       "proration_behavior": "create_prorations",
                                                       "metadata": {"plan_id": plan["_id"], "interval": interval}})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.change_plan",
                 "tenant_id": tenant["_id"], "plan_id": plan["_id"], "interval": interval}]

    def portal_url(self, tenant):
        cid = (tenant.get("billing") or {}).get("customer_id")
        if not cid:
            return None
        return self._call("POST", "/billing_portal/sessions", {"customer": cid, "return_url": success_url("portal")})["url"]

    def _set_cancel(self, tenant, on):
        self._call("POST", f"/subscriptions/{tenant['billing']['subscription_id']}", {"cancel_at_period_end": on})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.cancel" if on else "local.resume",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": on}]

    def pause(self, tenant, starts_at, resumes_at):
        # invoices are voided until resumes_at; the period already paid for carries on until starts_at
        self._call("POST", f"/subscriptions/{tenant['billing']['subscription_id']}",
                   {"pause_collection": {"behavior": "void", "resumes_at": int(resumes_at.timestamp())}})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.pause", "tenant_id": tenant["_id"],
                 "pause": {"starts_at": starts_at, "resumes_at": resumes_at}}]

    def unpause(self, tenant):
        self._call("POST", f"/subscriptions/{tenant['billing']['subscription_id']}", {"pause_collection": ""})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.unpause",
                 "tenant_id": tenant["_id"], "pause": None}]

    def cancel(self, tenant):
        return self._set_cancel(tenant, True)

    def resume(self, tenant):
        return self._set_cancel(tenant, False)

    def apply_credit(self, customer_id, amount_cents, currency, reason, key):
        # Stripe replays the first result for a repeated Idempotency-Key (kept 24 hours); the metadata lets
        # credit_applied() find the transaction after that
        self._call("POST", f"/customers/{customer_id}/balance_transactions",
                   {"amount": -int(amount_cents), "currency": currency, "description": reason[:300],
                    "metadata": {"credit_key": key}}, idempotency_key=f"credit-{customer_id}-{key}")

    def credit_applied(self, customer_id, key):
        after = None
        for _ in range(10):                              # newest first, up to 1,000 transactions
            page = self._call("GET", f"/customers/{customer_id}/balance_transactions",
                              {"limit": 100, "starting_after": after})
            rows = page.get("data") or []
            if any((r.get("metadata") or {}).get("credit_key") == key for r in rows):
                return True
            if not page.get("has_more") or not rows:
                return False
            after = rows[-1]["id"]
        return None                                      # too far back to be sure

    # ---------- webhooks ----------

    def verify_and_parse_webhook(self, headers, raw_body):
        secret = config.STRIPE_WEBHOOK_SECRET
        if not secret:
            raise WebhookError("Stripe webhooks aren't set up (STRIPE_WEBHOOK_SECRET)")
        parts = [p.split("=", 1) for p in (headers.get("stripe-signature") or "").split(",") if "=" in p]
        ts = next((v for k, v in parts if k.strip() == "t"), None)
        sigs = [v.strip() for k, v in parts if k.strip() == "v1"]
        if not ts or not sigs or not ts.isdigit():
            raise WebhookError("Missing signature")
        if abs(time.time() - int(ts)) > TOLERANCE_S:
            raise WebhookError("Signature too old")
        want = signed(secret, ts.encode() + b"." + raw_body)
        if not any(hmac.compare_digest(want, s) for s in sigs):
            raise WebhookError("Bad signature")
        return parse(json.loads(raw_body))


def parse(event):
    """Stripe event JSON -> [normalised Event] (unknown types -> [])."""
    t, o = event.get("type") or "", (event.get("data") or {}).get("object") or {}
    base = {"id": event.get("id"), "raw_type": t,     # occurred_at: lets late, out-of-order deliveries be spotted
            "occurred_at": datetime.fromtimestamp(event["created"], timezone.utc) if isinstance(event.get("created"), (int, float)) else None}
    meta = o.get("metadata") or {}
    if t == "checkout.session.completed":
        return [{**base, "type": "checkout.completed", "tenant_id": o.get("client_reference_id") or meta.get("tenant_id"),
                 "customer_id": o.get("customer"), "subscription_id": o.get("subscription"),
                 "plan_id": meta.get("plan_id"), "interval": meta.get("interval"), "coupon_code": meta.get("coupon_code") or None}]
    if t.startswith("customer.subscription."):
        if t == "customer.subscription.deleted":
            return [{**base, "type": "subscription.canceled", "tenant_id": meta.get("tenant_id"),
                     "customer_id": o.get("customer"), "subscription_id": o.get("id")}]
        item = ((o.get("items") or {}).get("data") or [{}])[0]
        price = item.get("price") or {}
        # the plan from the price being paid (a portal switch changes the price, not our metadata): one of the prices we
        # made or were given, or a price that names its plan (we set that when we make one; customers can't)
        plan_id = plans.for_price("stripe", price.get("id"))[0] or (price.get("metadata") or {}).get("plan_id")
        ev = {**base, "type": "subscription.updated", "tenant_id": meta.get("tenant_id"), "customer_id": o.get("customer"),
              "subscription_id": o.get("id"), "status": STATUS.get(o.get("status")),
              "current_period_end": _ts(o.get("current_period_end") or item.get("current_period_end")),
              "cancel_at_period_end": bool(o.get("cancel_at_period_end")), "trial_ends_at": _ts(o.get("trial_end")),
              "plan_id": plan_id, "interval": (price.get("recurring") or {}).get("interval"), "price_id": price.get("id")}
        return [{k: v for k, v in ev.items() if v is not None or k in ("cancel_at_period_end",)}]
    if t == "charge.refunded" and o.get("refunded"):        # refunded in full
        return [{**base, "type": "payment.refunded", "customer_id": o.get("customer"), "refund": "refund"}]
    if t in ("invoice.paid", "invoice.payment_failed"):
        sub = o.get("subscription") or (((o.get("parent") or {}).get("subscription_details") or {}).get("subscription"))
        ev = {**base, "customer_id": o.get("customer"), "subscription_id": sub, "currency": o.get("currency"),
              "tenant_id": ((o.get("subscription_details") or {}).get("metadata") or {}).get("tenant_id")}
        if t == "invoice.paid":
            start, end = o.get("starting_balance") or 0, o.get("ending_balance") or 0
            return [{**ev, "type": "payment.succeeded", "amount_cents": int(o.get("amount_paid") or 0),
                     "credit_used_cents": max(0, end - start) if start < 0 else 0}]
        return [{**ev, "type": "payment.failed"}]
    return []
