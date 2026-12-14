"""Kelviq (kelviq.com): hosted checkout and recurring subscriptions, with Stripe as the card processor behind it.
REST over httpx, no SDK. Sandbox (sandboxapi.kelviq.com) and production (api.kelviq.com) are separate accounts with
separate server API keys, plans and webhooks; the keys look the same in both, so which API accepts it decides (key_env;
Kelviq refuses a key from the other one with 403). Auth: "Authorization: Bearer <server API key>".

Customers: Kelviq lets us choose the customer id, so each business is a Kelviq customer whose customerId is our tenant id
(POST /customers/ before the first checkout). Every subscription webhook then carries it as customer.customer_id.

Plans: Kelviq sells a plan by its identifier plus a charge period (MONTHLY / YEARLY). Make one Kelviq plan per Reyoz plan in
the Kelviq dashboard, with its monthly and yearly prices in each currency, using the Reyoz plan id as the identifier
(e.g. "starter"), or paste a different identifier in the plan editor (provider_price_ids.kelviq.month|year).

Checkout: POST /checkout/ -> checkoutUrl (Kelviq's hosted page); our ids go in metadata, which comes back on checkout.completed.
Changes: POST /subscriptions/{id}/update/ (plan), /cancel/ (CURRENT_PERIOD_ENDS); billing portal: POST /portal/session/.
Kelviq has no documented API to undo a cancellation or to pause, so those send the owner to Kelviq's billing portal.

Webhooks: headers webhook-id, webhook-timestamp, webhook-signature "v1,<hex>"; HMAC-SHA256 with the whole signing secret
(kq_whsec_…) as the key, over "<webhook-id>.<webhook-timestamp>.<raw body>", hex. 5 minute tolerance.
Events used: checkout.completed, subscription.created|updated|plan_changed|paused|resumed|cancelled, invoice.paid,
invoice.payment_failed. A plan change can replace the subscription with a new one (the old one becomes "superseded"):
a new active subscription is applied like a completed checkout, so its id takes over.
"""
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from datetime import datetime

from app.utils import config
from app.models import db
from app.models import billing_store as store
from app.services.billing.providers import Provider, ProviderError, WebhookError, http, key_env, success_url

log = logging.getLogger(__name__)

TOLERANCE_S = 300
LIVE_API, SANDBOX_API = "https://api.kelviq.com/api/v1", "https://sandboxapi.kelviq.com/api/v1"
PERIOD = {"month": "MONTHLY", "year": "YEARLY"}
# Kelviq subscription status -> ours (None: leave the status as it is)
STATUS = {"active": "active", "trialing": "trialing", "past_due": "past_due", "unpaid": "past_due", "paused": "paused",
          "canceled": "canceled", "cancelled": "canceled", "incomplete": None, "incomplete_expired": "canceled",
          "superseded": None}


def _dt(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")) if v else None
    except ValueError:
        return None


def _interval(recurrence):
    """Kelviq writes the period as "1 month", "month", "MONTH", "MONTHLY", "1 year"… -> month | year | None."""
    r = str(recurrence or "").lower()
    return "year" if "year" in r else "month" if "month" in r else None


def _code(code):
    """Kelviq discount codes are upper-case letters and digits only."""
    return re.sub(r"[^A-Z0-9]", "", str(code or "").upper())[:40]


def plan_for(identifier):
    """Our plan for a Kelviq plan identifier -> (plan_id, interval or None)."""
    if not identifier:
        return None, None
    for interval in ("month", "year"):
        p = store.plans.find_one({f"provider_price_ids.kelviq.{interval}": identifier}, {"provider_price_ids": 1})
        if p:
            ids = p["provider_price_ids"]["kelviq"]
            same = ids.get("month") == ids.get("year")
            return p["_id"], None if same else interval
    p = store.plans.find_one({"_id": identifier}, {"_id": 1})
    return (p["_id"], None) if p else (None, None)


class Kelviq(Provider):
    name = "kelviq"

    def configured(self):
        return bool(config.KELVIQ_API_KEY)

    @property
    def env(self):
        return key_env("kelviq", config.KELVIQ_API_KEY, LIVE_API, SANDBOX_API, "/customers/", rejected=(401, 403))

    @property
    def live(self):
        return self.env == "live"

    @property
    def store_key(self):
        return "kelviq_live" if self.live else "kelviq"

    @property
    def api(self):
        return LIVE_API if self.live else SANDBOX_API

    def _call(self, method, path, body=None):
        if not self.configured():
            raise ProviderError("Kelviq isn't set up on this server yet")
        return http(method, self.api + path, auth_header=f"Bearer {config.KELVIQ_API_KEY}", json=body,
                    headers={"Accept": "application/json"}) or {}

    # ---------- plans and customers ----------

    def plan_identifier(self, plan, interval):
        base = store.plans.find_one({"_id": plan["_id"]}) or plan
        for ids in (plan.get("provider_price_ids"), base.get("provider_price_ids")):
            ident = ((ids or {}).get("kelviq") or {}).get(interval)
            if ident:
                return ident
        return plan["_id"]

    def ensure_customer(self, tenant):
        """The business as a Kelviq customer, with our tenant id as its customerId (made once)."""
        tid = tenant["_id"]
        if ((tenant.get("billing") or {}).get("kelviq_customer") or {}).get(self.store_key):
            return tid
        body = {"customerId": tid, "name": (tenant.get("name") or "")[:200] or None, "metadata": {"tenant_id": tid}}
        if tenant.get("_owner_email"):
            body["email"] = tenant["_owner_email"]
        try:
            self._call("POST", "/customers/", {k: v for k, v in body.items() if v is not None})
        except ProviderError as e:     # already there (made by an earlier checkout): carry on
            if not re.search(r"exist|unique|already|duplicate", str(e), re.I):
                raise
        db.tenants.update_one({"_id": tid}, {"$set": {f"billing.kelviq_customer.{self.store_key}": True}})
        return tid

    # ---------- discounts ----------

    def _discount_body(self, c, code):
        kind, value = c["kind"], c.get("value") or 0
        if kind == "trial_days":
            return None
        body = {"name": (c.get("description") or c.get("code") or "Discount")[:100], "code": code}
        if kind in ("percent", "free_months"):
            body.update(discountType="PERCENTAGE", percentageOff=100 if kind == "free_months" else int(round(float(value))))
        else:
            body.update(discountType="FIXED_AMOUNT", amountOff=f"{int(value) / 100:.2f}",
                        currency=(c.get("currency") or "usd").upper())
        months = int(value) if kind == "free_months" else int(c.get("duration_months") or 1)
        dur = "REPEATING" if (kind == "free_months" and months > 1) or c.get("duration") == "repeating" else \
            "FOREVER" if c.get("duration") == "forever" else "ONCE"
        body["duration"] = dur
        if dur == "REPEATING":
            body["durationInMonths"] = months
        if c.get("ephemeral"):
            body["maxRedemptions"] = 1
        else:
            if c.get("max_redemptions"):
                body["maxRedemptions"] = int(c["max_redemptions"])
            if c.get("expires_at"):
                body["redeemBy"] = c["expires_at"].strftime("%Y-%m-%dT%H:%M:%SZ")
        return body

    def sync_coupon(self, c):
        code = _code(c.get("code"))
        body = self._discount_body(c, code)
        if not body or not code:
            return None
        d = self._call("POST", "/discount/", body)
        return {"discount": d.get("id"), "code": d.get("code") or code}

    def _discount_code(self, coupon, currency):
        if not coupon or coupon.get("kind") == "trial_days":
            return None
        if coupon.get("ephemeral"):   # a one-off (referral, first-month offer): its own single-use code
            code = _code(coupon.get("code"))[:20] + secrets.token_hex(4).upper()
            self._call("POST", "/discount/", self._discount_body({**coupon, "currency": coupon.get("currency") or currency}, code))
            return code
        ids = (coupon.get("provider_ids") or {}).get(self.store_key) or {}
        if not ids.get("code"):
            ids = self.sync_coupon(coupon) or {}
            store.coupons.update_one({"_id": coupon["_id"]}, {"$set": {f"provider_ids.{self.store_key}": ids}})
        return ids.get("code")

    # ---------- checkout and subscription changes ----------

    def create_checkout(self, tenant, plan, interval, coupon=None):
        b, tid = tenant.get("billing") or {}, tenant["_id"]
        extra = int(coupon["value"]) if coupon and coupon.get("kind") == "trial_days" else 0
        trial = extra or None
        if b.get("status") == "trialing" and not b.get("subscription_id") and b.get("trial_ends_at"):
            left = int((b["trial_ends_at"] - db.now()).total_seconds() // 86400) + 1
            if left >= 2:                          # keep the rest of the free trial
                trial = left + extra
        if tenant.get("_carry_days"):              # moving from another provider: no charge until the paid period ends
            trial = max(trial or 0, int(tenant["_carry_days"]))
        self.ensure_customer(tenant)
        ident = self.plan_identifier(plan, interval)
        body = {"planIdentifier": ident, "chargePeriod": PERIOD[interval], "customerId": tid,
                # only the plan and period chosen in Reyoz: the checkout page must not offer a switch to another one
                "plansEnabled": ident, "billingPeriodsEnabled": PERIOD[interval],
                "successUrl": success_url("done"), "cancelUrl": success_url("cancelled"),
                "metadata": {"tenant_id": tid, "plan_id": plan["_id"], "interval": interval,
                             "coupon_code": (coupon or {}).get("code") or ""},
                "discountsEnabled": False}
        # Tax: Kelviq adds tax on top unless "Include tax in prices" is on for the plan's currency in the Kelviq
        # dashboard (Plan > ... > Tax behavior). That's a dashboard setting; the API's taxBehavior is for custom amounts only.
        country = {"uk": "GB", "us": "US"}.get((tenant.get("region") or "").lower())
        if country:
            body["defaultBillingCountry"] = country
        ip = tenant.get("_client_ip") or ""
        if ip and ip not in ("127.0.0.1", "::1", "?") and not ip.startswith(("10.", "192.168.")):
            body["ipAddress"] = ip      # Kelviq prices by location (local currency) from the buyer's address
        if tenant.get("_owner_email"):
            body.update(email=tenant["_owner_email"], lockEmail=True)
        if trial:
            body["trialPeriod"] = min(int(trial), 1000)
        code = self._discount_code(coupon, plan.get("currency"))
        if code:
            body["discountCode"] = code
        co = self._call("POST", "/checkout/", body)
        if not co.get("checkoutUrl"):
            raise ProviderError("Kelviq didn't return a checkout link. Please try again.")
        return {"url": co["checkoutUrl"]}

    def _sub(self, tenant):
        return tenant["billing"]["subscription_id"]

    def change_plan(self, tenant, plan, interval):
        r = self._call("POST", f"/subscriptions/{self._sub(tenant)}/update/",
                       {"planIdentifier": self.plan_identifier(plan, interval), "chargePeriod": PERIOD[interval],
                        "prorationBehavior": "IMMEDIATE_CHARGE"})
        ev = {"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.change_plan",
              "tenant_id": tenant["_id"], "plan_id": plan["_id"], "interval": interval}
        new_sub = r.get("subscriptionId")
        if new_sub and new_sub != self._sub(tenant):   # Kelviq replaced the subscription: follow the new one
            ev.update(type="checkout.completed", subscription_id=new_sub)
        return [ev]

    def portal_url(self, tenant):
        b = tenant.get("billing") or {}
        if not (b.get("subscription_id") or b.get("customer_id")):
            return None
        s = self._call("POST", "/portal/session/", {"customerId": b.get("customer_id") or tenant["_id"]})
        url, tok = s.get("customerPortalUrl"), s.get("token")
        if not url:
            return None
        return f"{url}{'&' if '?' in url else '?'}token={tok}" if tok else url

    def cancel(self, tenant):
        self._call("POST", f"/subscriptions/{self._sub(tenant)}/cancel/", {"cancellationType": "CURRENT_PERIOD_ENDS"})
        return [{"id": db.new_id("local"), "type": "subscription.updated", "raw_type": "local.cancel",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": True}]

    def resume(self, tenant):
        raise ProviderError("To keep your plan, open Manage billing and undo the cancellation there.")

    def pause(self, tenant, starts_at, resumes_at):
        raise ProviderError("Pausing is done in the billing portal: open Manage billing.")

    def unpause(self, tenant):
        raise ProviderError("Restart your plan from the billing portal: open Manage billing.")

    # ---------- webhooks ----------

    def verify_and_parse_webhook(self, headers, raw_body):
        secret = config.KELVIQ_WEBHOOK_SECRET
        if not secret:
            raise WebhookError("Kelviq webhooks aren't set up (KELVIQ_WEBHOOK_SECRET)")
        msg_id, ts = headers.get("webhook-id") or "", headers.get("webhook-timestamp") or ""
        sigs = [p.split(",", 1)[1] for p in (headers.get("webhook-signature") or "").split() if "," in p]
        if not msg_id or not ts.isdigit() or not sigs:
            raise WebhookError("Missing signature")
        if abs(time.time() - int(ts)) > TOLERANCE_S:
            raise WebhookError("Signature too old")
        want = hmac.new(secret.encode(), f"{msg_id}.{ts}.".encode() + raw_body, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(want, s.strip().lower()) for s in sigs):
            raise WebhookError("Bad signature")
        return parse(json.loads(raw_body), msg_id)


def _cents(o, key):
    """Kelviq gives amounts in minor units (…_units) and as a decimal string; prefer the units."""
    v = o.get(f"{key}_units")
    if v is not None:
        try:
            return int(v)
        except (TypeError, ValueError):
            pass
    try:
        return int(round(float(o.get(key) or 0) * 100))
    except (TypeError, ValueError):
        return 0


def parse(payload, msg_id):
    """Kelviq webhook JSON -> [normalised Event] (unknown types -> [])."""
    t = payload.get("type") or ""
    o = (payload.get("data") or {}).get("object") or {}
    cust = o.get("customer") if isinstance(o.get("customer"), dict) else {}
    md = o.get("metadata") or {}
    tid = md.get("tenant_id") or cust.get("customer_id")     # we create each customer with our tenant id as customerId
    base = {"id": payload.get("id") or msg_id, "raw_type": t, "occurred_at": _dt(payload.get("created_at"))}
    who = {"tenant_id": tid, "customer_id": cust.get("customer_id") or tid}
    who = {k: v for k, v in who.items() if v}
    if t == "checkout.completed":
        plan_id = plan_for((o.get("plan") or {}).get("identifier"))[0] or md.get("plan_id")     # what was bought
        ev = {**base, **who, "type": "checkout.completed", "plan_id": plan_id,
              "interval": md.get("interval") if md.get("interval") in ("month", "year") else None,
              "coupon_code": md.get("coupon_code") or None}
        return [{k: v for k, v in ev.items() if v is not None}]
    if t.startswith("subscription."):
        sid, st = o.get("id"), str(o.get("status") or "").lower()
        if t == "subscription.cancelled" or STATUS.get(st) == "canceled":
            return [{**base, **who, "type": "subscription.canceled", "subscription_id": sid}]
        if st == "superseded":     # replaced by a new subscription after a plan change: the new one's events follow
            return []
        ours = STATUS.get(st)
        if t == "subscription.paused":
            ours = "paused"
        plan_id, interval = plan_for((o.get("plan") or {}).get("identifier"))
        # set cancel_at_period_end only from what the event shows; a field that's simply missing changes nothing
        prev = (payload.get("data") or {}).get("previous_attributes") or {}
        if (o.get("canceled_at") or o.get("cancellation_reason")) and ours in ("active", "trialing"):
            canceling = True
        elif t == "subscription.resumed" or ("canceled_at" in prev and not o.get("canceled_at")):
            canceling = False
        else:
            canceling = None
        ev = {**base, **who, "type": "subscription.updated", "subscription_id": sid, "status": ours, "plan_id": plan_id,
              "interval": interval or _interval(o.get("recurrence") or o.get("recurrence_type")),
              "current_period_end": _dt(o.get("billing_period_end_time") or o.get("current_period_end")),
              "trial_ends_at": _dt(o.get("trial_end")) if ours == "trialing" else None,
              "cancel_at_period_end": canceling}
        ev = {k: v for k, v in ev.items() if v is not None}
        out = [ev]
        if t in ("subscription.created", "subscription.plan_changed") and tid and ours in ("active", "trialing"):
            # a new subscription (first checkout, or a plan change that replaced it) takes over from any older one
            out.insert(0, {**ev, "id": f"{base['id']}:start", "type": "checkout.completed"})
        return out
    if t == "invoice.paid":
        return [{**base, **who, "type": "payment.succeeded", "subscription_id": o.get("subscription_id"),
                 "amount_cents": _cents(o, "amount_total"), "currency": (o.get("currency") or "").lower() or None}]
    if t == "invoice.payment_failed":
        return [{**base, **who, "type": "payment.failed", "subscription_id": o.get("subscription_id")}]
    if t and not t.startswith(("customer.", "order.", "refund.", "payment_method.", "feature.", "invoice.")):
        log.info("kelviq webhook %s ignored", t)
    return []
