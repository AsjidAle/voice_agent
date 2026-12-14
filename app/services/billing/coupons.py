"""Coupon codes. Checked here at checkout (validate), recorded once per business (redeem), and created
at the active provider (Stripe coupon + promotion code, Paddle discount) when that isn't manual.
In manual mode the discount is only recorded on tenant.billing.discount."""
import logging
import math
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.utils import config, email_template
from app.models import db
from app.services import notify
from app.services.billing import providers
from app.models import billing_store as store

log = logging.getLogger(__name__)

KINDS = ("percent", "amount", "free_months", "trial_days")
# the most each kind can give: 100%, $/£10,000 off, 36 free months, a 365-day trial
MAX_VALUE = {"percent": 100, "amount": 1_000_000, "free_months": 36, "trial_days": 365}
MAX_USES = 1_000_000
DURATIONS = ("once", "repeating", "forever")
_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,39}$")
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class CouponError(Exception):
    pass


def money(cents, currency="usd"):
    sym = {"gbp": "£", "usd": "$"}.get((currency or "usd").lower(), "")
    cents = int(cents or 0)
    return f"{sym}{cents // 100}" if cents % 100 == 0 else f"{sym}{cents / 100:.2f}"


def _months(n):
    return "1 month" if int(n) == 1 else f"{int(n)} months"


def describe(c):
    """Plain English: '20% off for 3 months', '£10 off your first payment', '2 months free'."""
    kind, v = c.get("kind"), c.get("value") or 0
    if kind == "free_months":
        return f"{_months(v)} free"
    if kind == "trial_days":
        return f"{int(v)}-day free trial"
    off = f"{v:g}% off" if kind == "percent" else f"{money(v, c.get('currency'))} off"
    dur = c.get("duration") or "once"
    if dur == "forever":
        return f"{off} for as long as you subscribe"
    if dur == "repeating":
        return f"{off} for {_months(c.get('duration_months') or 1)}"
    return f"{off} your first payment"


def normal_code(code):
    code = re.sub(r"\s+", "", (code or "")).upper()
    if not _CODE_RE.match(code):
        raise HTTPException(422, "Codes are 3 to 40 letters, numbers, - or _")
    return code


def clean(body, partial=False):
    """Validate coupon fields from the platform admin."""
    out = {}
    if not partial or "kind" in body:
        if body.get("kind") not in KINDS:
            raise HTTPException(422, "Choose what the coupon gives")
        out["kind"] = body["kind"]
    if not partial or "value" in body:
        try:
            out["value"] = float(body.get("value") or 0)
        except (TypeError, ValueError):
            raise HTTPException(422, "The amount must be a number")
        kind = out.get("kind") or body.get("kind")
        v = out["value"]
        if not math.isfinite(v) or v <= 0:
            raise HTTPException(422, "Use a percentage between 1 and 100" if kind == "percent" else "The amount must be more than 0")
        if v > MAX_VALUE.get(kind, MAX_VALUE["amount"]):
            raise HTTPException(422, {"percent": "Use a percentage between 1 and 100", "free_months": "At most 36 free months",
                                      "trial_days": "A free trial of at most 365 days"}.get(kind) or f"At most {money(MAX_VALUE['amount'])}")
        if kind != "percent":
            out["value"] = int(v)
            if out["value"] < 1:
                raise HTTPException(422, "Use a whole number, 1 or more")
    for k in ("description",):
        if k in body:
            out[k] = (body[k] or "").strip()[:200]
    if "currency" in body or not partial:
        out["currency"] = body.get("currency") if body.get("currency") in ("gbp", "usd") else "usd"
    if "duration" in body or not partial:
        out["duration"] = body.get("duration") if body.get("duration") in DURATIONS else "once"
    if "duration_months" in body or not partial:
        out["duration_months"] = max(1, min(36, _whole(body.get("duration_months") or 1, "Months")))
    if "max_redemptions" in body or not partial:
        mr = body.get("max_redemptions")
        out["max_redemptions"] = _whole(mr, "Uses") if mr not in (None, "", 0, "0") else None
        if out["max_redemptions"] is not None and not 1 <= out["max_redemptions"] <= MAX_USES:
            raise HTTPException(422, f"Uses: between 1 and {MAX_USES}, or empty for no limit")
    if "expires_at" in body or not partial:
        out["expires_at"] = parse_date(body.get("expires_at"))
    if "plan_ids" in body or not partial:
        out["plan_ids"] = [str(p) for p in body.get("plan_ids") or []]
    if "active" in body or not partial:
        out["active"] = bool(body.get("active", True))
    return out


def _whole(v, what):
    """A whole number from the admin's form (422, not a crash, for anything else: text, NaN, infinity)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{what}: use a whole number")
    if not math.isfinite(f) or f != int(f):
        raise HTTPException(422, f"{what}: use a whole number")
    return int(f)


def parse_date(v):
    if not v:
        return None
    if isinstance(v, datetime):
        return v
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, "Use a date like 2026-12-31")
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    if len(str(v)) <= 10:
        d += timedelta(hours=23, minutes=59)    # a date means "until the end of that day"
    return d


def _new(code, fields, user_id, issued_to=None):
    return {"_id": db.new_id("cp"), "code": code, "description": "", "redeemed_count": 0, "issued_to": issued_to or [],
            "created_by": user_id, "created_at": db.now(), "provider_ids": {}, **fields}


def create(body, user_id):
    fields = clean(body)
    c = _new(normal_code(body.get("code") or random_code(body.get("prefix") or "")), fields, user_id,
             [str(t) for t in body.get("issued_to") or []])
    if not c["description"]:
        c["description"] = describe(c)
    try:
        store.coupons.insert_one(c)
    except DuplicateKeyError:
        raise HTTPException(409, "There's already a coupon with that code")
    sync(c)
    return c


def sync(c):
    """Create the coupon at the active provider (not manual). Errors are kept on the coupon, and
    checkout tries again."""
    prov = providers.get()
    if prov.name == "manual" or not prov.configured():
        return
    try:
        ids = prov.sync_coupon(c)
        if ids:
            key = getattr(prov, "store_key", prov.name)     # Paddle: separate ids for sandbox and live
            c.setdefault("provider_ids", {})[key] = ids
            store.coupons.update_one({"_id": c["_id"]}, {"$set": {f"provider_ids.{key}": ids}, "$unset": {"sync_error": 1}})
    except providers.ProviderError as e:
        c["sync_error"] = str(e)
        store.coupons.update_one({"_id": c["_id"]}, {"$set": {"sync_error": str(e)}})


def random_code(prefix="", n=8):
    prefix = re.sub(r"[^A-Z0-9-]", "", (prefix or "").upper())[:20]
    return prefix + "".join(secrets.choice(_ALPHABET) for _ in range(n))


def bulk(count, prefix, body, user_id):
    """N unique codes sharing one set of terms. Synced to the provider when first used at checkout."""
    if not 1 <= count <= 1000:
        raise HTTPException(422, "Make between 1 and 1000 codes at a time")
    fields = clean(body)
    if not fields.get("max_redemptions"):
        fields["max_redemptions"] = 1     # bulk codes are single use unless said otherwise
    batch, made = db.new_id("bulk"), []
    while len(made) < count:
        c = _new(random_code(prefix), {**fields, "batch": batch}, user_id)
        if not c["description"]:
            c["description"] = describe(c)
        try:
            store.coupons.insert_one(c)
            made.append(c)
        except DuplicateKeyError:
            continue
    return batch, made


def validate(code, tenant, plan=None):
    """-> coupon doc, or raises CouponError with a message for the owner."""
    try:
        code = normal_code(code)
    except HTTPException:
        raise CouponError("That code isn't valid")
    c = store.coupons.find_one({"code": code})
    if not c or not c.get("active", True):
        raise CouponError("That code isn't valid")
    if c.get("expires_at") and c["expires_at"] < db.now():
        raise CouponError("That code has expired")
    if c.get("max_redemptions") and c.get("redeemed_count", 0) >= c["max_redemptions"]:
        raise CouponError("That code has been used up")
    if c.get("issued_to") and tenant["_id"] not in c["issued_to"]:
        raise CouponError("That code isn't for this account")
    if store.coupon_redemptions.find_one({"coupon_id": c["_id"], "tenant_id": tenant["_id"]}):
        raise CouponError("You've already used that code")
    if plan is not None:
        if c.get("plan_ids") and plan["_id"] not in c["plan_ids"]:
            raise CouponError("That code doesn't work with this plan")
        if c["kind"] == "amount" and (c.get("currency") or "usd") != (plan.get("currency") or "usd"):
            raise CouponError("That code is for a different currency")
    return c


def redeem(c, tenant_id):
    try:
        store.coupon_redemptions.insert_one({"_id": db.new_id("rd"), "coupon_id": c["_id"], "code": c["code"],
                                             "tenant_id": tenant_id, "at": db.now()})
    except DuplicateKeyError:
        return False
    store.coupons.update_one({"_id": c["_id"]}, {"$inc": {"redeemed_count": 1}})
    return True


def discount_ends(c, period_end=None):
    kind = c.get("kind")
    if kind == "free_months":
        return db.now() + timedelta(days=30 * int(c.get("value") or 1))
    if c.get("duration") == "repeating":
        return db.now() + timedelta(days=30 * int(c.get("duration_months") or 1))
    if c.get("duration") == "forever":
        return None
    return period_end or db.now() + timedelta(days=30)


def summary(c, period_end=None):
    """-> tenant.billing.discount {code, description, ends_at}."""
    return {"code": c.get("code"), "description": c.get("description") or describe(c), "ends_at": discount_ends(c, period_end)}


def issue(c, tenant_ids, user_id, message=""):
    """Add businesses to issued_to and queue an email to each owner (outbox)."""
    from app.services import accounts
    tenant_ids = [t for t in dict.fromkeys(tenant_ids) if db.tenants.find_one({"_id": t}, {"_id": 1})]
    if not tenant_ids:
        raise HTTPException(422, "Choose at least one organisation")
    store.coupons.update_one({"_id": c["_id"]}, {"$addToSet": {"issued_to": {"$each": tenant_ids}}})
    sent = 0
    for t in db.tenants.find({"_id": {"$in": tenant_ids}}):
        ms = list(accounts.memberships.find({"tenant_id": t["_id"], "role": "owner"}))
        emails = [u["email"] for u in accounts.users.find({"_id": {"$in": [m["user_id"] for m in ms]}})]
        body = (f"{message.strip()}\n\n" if message and message.strip() else "") + \
            f"Here's a code for {t.get('name') or 'your business'}: {c['code']} ({c.get('description') or describe(c)}).\n" \
            f"Enter it when you choose a plan: {config.PUBLIC_URL}/dashboard#/billing"
        for email in emails or [None]:
            notify.send(t, "email", email, "A discount for your AI receptionist", body,
                        html=email_template.discount(t.get("name") or "your business", c["code"], c.get("description") or describe(c),
                                                     f"{config.PUBLIC_URL}/dashboard#/billing", (message or "").strip() or None),
                        kind="account")
            sent += 1
    return tenant_ids, sent
