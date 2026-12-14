"""No payment provider: a plan activates as soon as it's chosen. For local testing, and for
enterprise customers invoiced by hand. Discounts are applied internally (tenant.billing.discount)
and credits stay in the ledger."""
from datetime import timedelta

from app.models import db
from app.services.billing.providers import Provider


def period_end(interval, start=None):
    return (start or db.now()) + timedelta(days=365 if interval == "year" else 30)


class Manual(Provider):
    name = "manual"

    def configured(self):
        return True

    def create_checkout(self, tenant, plan, interval, coupon=None):
        now, tid = db.now(), tenant["_id"]
        price = plan["price"]["year" if interval == "year" else "month"]
        ev = {"id": db.new_id("man"), "type": "checkout.completed", "raw_type": "manual.checkout", "tenant_id": tid,
              "plan_id": plan["_id"], "interval": interval, "status": "active", "cancel_at_period_end": False,
              "current_period_end": period_end(interval), "coupon_code": (coupon or {}).get("code")}
        if coupon and coupon.get("kind") == "trial_days":
            ev["status"], ev["trial_ends_at"] = "trialing", now + timedelta(days=int(coupon["value"]))
            ev["current_period_end"] = ev["trial_ends_at"]
        pay = {"id": db.new_id("man"), "type": "payment.succeeded", "raw_type": "manual.payment", "tenant_id": tid,
               "amount_cents": discounted(price, coupon), "currency": plan.get("currency") or "usd", "manual": True}
        return {"events": [ev] if ev["status"] == "trialing" else [ev, pay]}

    def change_plan(self, tenant, plan, interval):
        return self.create_checkout(tenant, plan, interval)["events"]

    def cancel(self, tenant):
        b = tenant.get("billing") or {}
        if b.get("status") == "trialing" and not b.get("subscription_id"):
            return [{"id": db.new_id("man"), "type": "subscription.canceled", "raw_type": "manual.cancel", "tenant_id": tenant["_id"]}]
        return [{"id": db.new_id("man"), "type": "subscription.updated", "raw_type": "manual.cancel",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": True}]

    def resume(self, tenant):
        return [{"id": db.new_id("man"), "type": "subscription.updated", "raw_type": "manual.resume",
                 "tenant_id": tenant["_id"], "cancel_at_period_end": False}]

    def pause(self, tenant, starts_at, resumes_at):
        b = tenant.get("billing") or {}
        # the paid period carries on after the pause: it renews `resumes_at - starts_at` later than it would have
        end = b.get("current_period_end")
        return [{"id": db.new_id("man"), "type": "subscription.updated", "raw_type": "manual.pause", "tenant_id": tenant["_id"],
                 "pause": {"starts_at": starts_at, "resumes_at": resumes_at},
                 "current_period_end": (end + (resumes_at - starts_at)) if end else None}]

    def unpause(self, tenant):
        b = tenant.get("billing") or {}
        p, now, end = b.get("pause") or {}, db.now(), b.get("current_period_end")
        ev = {"id": db.new_id("man"), "type": "subscription.updated", "raw_type": "manual.unpause", "tenant_id": tenant["_id"], "pause": None}
        if p.get("starts_at") and end:     # give back the unused part of the pause
            unused = p["resumes_at"] - max(now, p["starts_at"])
            ev["current_period_end"] = end - unused
        return [ev]


def discounted(price, coupon):
    """First payment after a coupon / referral discount."""
    if not coupon:
        return price
    kind, value = coupon.get("kind"), coupon.get("value") or 0
    if kind == "percent":
        return max(0, round(price * (100 - value) / 100))
    if kind == "amount":
        return max(0, price - int(value))
    if kind == "free_months":
        return 0
    return price
