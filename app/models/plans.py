"""Plans and feature keys. Other code checks features by these EXACT keys (entitlements.has_feature)."""
import re

from fastapi import HTTPException

from app.utils import config
from app.models import db
from app.models import billing_store as store

FEATURE_LABELS = {
    "chat": "Website chat",
    "voice_replies": "Voice replies",
    "live_calls": "Live calls in the browser",
    "booking": "Calendar booking",
    "human_handover": "Hand over to a person",
    "call_transfer": "Transfer calls to the team",
    "phone_number": "Phone number",
    "voice_clone": "Your own cloned voice",
    "team": "Team members",
    "custom_branding": "Custom branding",
    "chat_memory": "Chat kept after a page reload",
}
FEATURES = list(FEATURE_LABELS)
LIMIT_KEYS = ("messages_per_month", "call_minutes_per_month", "seats", "websites", "chat_memory_hours", "google_calendars")
LIMIT_LABELS = {"messages_per_month": "Messages a month", "call_minutes_per_month": "Call minutes a month",
                "seats": "Team members", "websites": "Websites",
                "chat_memory_hours": "Chat memory, hours (empty = 1)",
                "google_calendars": "Google calendars (empty = 1)"}
# Suggested number of Google calendars per plan; added to plans that don't have the limit yet (_migrate_calendars)
CALENDARS_DEFAULT = {"starter": 1, "pro": 2, "business": 5, "enterprise": 20}

TRIAL_PLAN = "pro"      # the plan suggested to a new business (no free trial any more: see INTRO_OFFER)
TRIAL_DAYS = 14         # only for coupons of kind trial_days and businesses that started a trial before

# New businesses don't get a free trial: they set up and test for free, pay to go live, and their first
# monthly payment is 30% off. Applied automatically at checkout (monthly plans, never paid before) unless a
# coupon or referral discount is used instead. An ephemeral coupon: nothing to create at the provider first.
INTRO_OFFER = {"code": "FIRSTMONTH30", "kind": "percent", "value": 30, "duration": "once", "ephemeral": True,
               "description": "30% off your first month"}

# Used when there's no paid plan (trial over, cancelled): the chat keeps working, nothing else.
# Prices are in US dollars by default; a plan can also have prices in other currencies (prices: {"gbp": {...}}),
# used for businesses in that region (currency_for). A business's currency is fixed when it subscribes.
DEFAULT_CURRENCY = "usd"
CURRENCIES = ("usd", "gbp")
REGION_CURRENCY = {"uk": "gbp", "us": "usd"}

FREE_PLAN = {"_id": "free", "name": "Free", "tagline": "Website chat only", "price": {"month": 0, "year": 0},
             "currency": "usd", "features": ["chat"],
             "limits": {"messages_per_month": 100, "call_minutes_per_month": 0, "seats": 1, "websites": 1},
             "highlighted": False, "contact_sales": False, "custom": False, "active": True, "sort": -1}

_PRO = ["chat", "voice_replies", "live_calls", "booking", "human_handover", "call_transfer", "phone_number", "custom_branding", "team"]
PRO_TAGLINE, PRO_CALL_MINUTES = "Chat and calls on your website, put through live to your team", 500
DEFAULTS = [
    {"_id": "starter", "name": "Starter", "tagline": "Answer website visitors and take bookings",
     "price": {"month": 12900, "year": 129000}, "prices": {"gbp": {"month": 9900, "year": 99000}}, "features": ["chat", "booking"],
     "limits": {"messages_per_month": 1000, "call_minutes_per_month": 0, "seats": 1, "websites": 1, "google_calendars": 1}, "sort": 1},
    {"_id": "pro", "name": "Pro", "tagline": PRO_TAGLINE,
     "price": {"month": 49900, "year": 499000}, "prices": {"gbp": {"month": 27900, "year": 279000}}, "features": _PRO, "highlighted": True,
     "limits": {"messages_per_month": 5000, "call_minutes_per_month": PRO_CALL_MINUTES, "seats": 3, "websites": 1, "google_calendars": 2}, "sort": 2},
    {"_id": "business", "name": "Business", "tagline": "Live calls and a phone number",
     "active": False,
     "price": {"month": 69900, "year": 699000}, "prices": {"gbp": {"month": 54900, "year": 549000}},
     "features": _PRO + ["chat_memory"],
     "limits": {"messages_per_month": 20000, "call_minutes_per_month": 1000, "seats": 10, "websites": 3, "chat_memory_hours": 3, "google_calendars": 5}, "sort": 3},
    {"_id": "enterprise", "name": "Enterprise", "tagline": "Several branches, custom limits and invoicing",
     "price": {"month": 0, "year": 0}, "features": FEATURES, "contact_sales": True,
     "limits": {"messages_per_month": None, "call_minutes_per_month": None, "seats": None, "websites": None, "google_calendars": 20}, "sort": 4},
]


def _complete(p):
    """Fill every field of a plan doc with its default."""
    return {"tagline": "", "currency": DEFAULT_CURRENCY, "prices": {}, "highlighted": False, "contact_sales": False, "custom": False,
            "active": True, "sort": 99, "tenant_id": None, "provider_price_ids": {"stripe": {}, "paddle": {}}, **p,
            "limits": {k: (p.get("limits") or {}).get(k) for k in LIMIT_KEYS}}


def currency_for(tenant):
    """The currency a business sees and pays in: fixed once it has subscribed (billing.currency), otherwise
    pounds for UK businesses and dollars for everyone else."""
    fixed = ((tenant or {}).get("billing") or {}).get("currency")
    if fixed in CURRENCIES:
        return fixed
    return REGION_CURRENCY.get((tenant or {}).get("region") or "", DEFAULT_CURRENCY)


def localise(plan, currency):
    """The plan priced in `currency` when it has a price there; otherwise unchanged (its own currency)."""
    if not plan or not currency or currency == (plan.get("currency") or DEFAULT_CURRENCY):
        return plan
    local = (plan.get("prices") or {}).get(currency)
    if not local:
        return plan
    ids = (plan.get("provider_price_ids_by_currency") or {}).get(currency) or {"stripe": {}, "paddle": {}}
    return {**plan, "price": dict(local), "currency": currency, "provider_price_ids": ids}


def _migrate_currency():
    """Plans seeded when pounds were the default: dollars become the main price, pounds the UK price."""
    for d in DEFAULTS:
        p = store.plans.find_one({"_id": d["_id"]})
        if p and d.get("contact_sales") and (p.get("currency") or "gbp") == "gbp" and not p["price"]["month"]:
            store.plans.update_one({"_id": d["_id"]}, {"$set": {"currency": "usd"}})   # custom price: just the label
        if p and (p.get("currency") or "gbp") == "gbp" and not p.get("prices") and d["price"]["month"]:
            store.plans.update_one({"_id": d["_id"]}, {"$set": {
                "currency": "usd", "price": d["price"], "prices": {"gbp": p["price"]},
                "provider_price_ids_by_currency": {"gbp": p.get("provider_price_ids") or {"stripe": {}, "paddle": {}}},
                "provider_price_ids": {"stripe": {}, "paddle": {}}, "updated_at": db.now()}})


def _migrate_calendars():
    """Plans made before the Google calendars limit get the suggested number (empty would mean 1)."""
    for pid, n in CALENDARS_DEFAULT.items():
        store.plans.update_one({"_id": pid, "limits.google_calendars": {"$exists": False}}, {"$set": {"limits.google_calendars": n}})


def _migrate_clone_tagline():
    """The Business plan stopped promising "your own voice" while cloning is off: update the old default tagline."""
    if not config.VOICE_CLONE_ENABLED:
        store.plans.update_many({"tagline": "Live calls, a phone number and your own voice"},
                                {"$set": {"tagline": "Live calls and a phone number"}})


def _migrate_call_transfer():
    """Once: "Transfer calls to the team" (app/transfers.py) is a feature of its own now. Every plan, and every
    business's extra features, that could already put callers through (a hand-over or a phone number) gets it, so
    nothing changes until the platform admin unticks it. Marked done, so unticking it later sticks."""
    marker = {"_id": "migration_call_transfer"}
    if db.platform_settings.find_one(marker):
        return
    could = ["human_handover", "phone_number"]
    store.plans.update_many({"features": {"$in": could}}, {"$addToSet": {"features": "call_transfer"}})
    db.tenants.update_many({"billing.overrides.features_add": {"$in": could}},
                           {"$addToSet": {"billing.overrides.features_add": "call_transfer"}})
    db.platform_settings.insert_one({**marker, "at": db.now()})


def _migrate_public_pricing():
    """Retire the old public Business offer while keeping its subscription records resolvable."""
    marker = {"_id": "migration_public_pricing_499"}
    if db.platform_settings.find_one(marker):
        return
    store.plans.update_one({"_id": "pro", "currency": "usd", "custom": {"$ne": True},
                            "price.month": 34900, "price.year": 349000},
                           {"$set": {"price": {"month": 49900, "year": 499000}, "updated_at": db.now()}})
    store.plans.update_one({"_id": "business", "currency": "usd", "custom": {"$ne": True},
                            "price.month": 69900, "price.year": 699000},
                           {"$set": {"active": False, "updated_at": db.now()}})
    db.platform_settings.update_one(marker, {"$setOnInsert": {"at": db.now()}}, upsert=True)


def _migrate_pro_calls():
    """Once: Pro is the plan that connects a visitor to the team, which needs calls on the website and a number to ring
    from. Both used to come only with Business, which isn't sold any more. Limits and words changed by hand are kept."""
    marker = {"_id": "migration_pro_calls"}
    if db.platform_settings.find_one(marker):
        return
    pro = {"_id": "pro", "custom": {"$ne": True}}
    store.plans.update_one(pro, {"$addToSet": {"features": {"$each": ["live_calls", "phone_number", "call_transfer"]}},
                                 "$set": {"updated_at": db.now()}})
    store.plans.update_one({**pro, "limits.call_minutes_per_month": 0}, {"$set": {"limits.call_minutes_per_month": PRO_CALL_MINUTES}})
    store.plans.update_one({**pro, "tagline": "Voice replies, hand-over to your team and your branding"}, {"$set": {"tagline": PRO_TAGLINE}})
    db.platform_settings.update_one(marker, {"$setOnInsert": {"at": db.now()}}, upsert=True)


def seed_defaults():
    _migrate_currency()
    _migrate_calendars()
    _migrate_clone_tagline()
    _migrate_call_transfer()
    _migrate_public_pricing()
    _migrate_pro_calls()
    if store.plans.count_documents({}) == 0:
        now = db.now()
        store.plans.insert_many([{**_complete(p), "created_at": now, "updated_at": now} for p in DEFAULTS])


def get(plan_id):
    if plan_id == "free":
        return FREE_PLAN
    return store.plans.find_one({"_id": plan_id}) if isinstance(plan_id, str) and plan_id else None


# where each provider remembers the price (Polar: product) ids it made per plan: plan.provider_auto.<key>
_AUTO_KEYS = {"stripe": ("stripe",), "paddle": ("paddle", "paddle_live"), "polar": ("polar", "polar_live")}


def for_price(provider, price_id):
    """The plan and interval a provider's price id (Polar: product id) belongs to: what's actually being paid for,
    which a customer can't change, unlike the ids we put in a checkout's metadata. From the ids made on the fly
    (plan.provider_auto.<key>, keyed "<interval>:...") and the ones pasted in the plan editor
    (plan.provider_price_ids.<provider>.month|year). -> (plan_id, interval), or (None, None) for an id that isn't ours."""
    if not isinstance(price_id, str) or not price_id:
        return None, None
    for p in store.plans.find({}, {"provider_auto": 1, "provider_price_ids": 1}):
        pasted = (p.get("provider_price_ids") or {}).get(provider) or {}
        for interval in ("month", "year"):
            if pasted.get(interval) == price_id:
                return p["_id"], interval
        for key in _AUTO_KEYS.get(provider, ()):
            for made, value in ((p.get("provider_auto") or {}).get(key) or {}).items():
                interval = made.split(":", 1)[0]
                if value == price_id and interval in ("month", "year"):
                    return p["_id"], interval
    return None, None


def listed(tenant_id=None):
    """Plans a business can pick: active public plans, plus any custom plan made for this business."""
    q = {"active": True, "$or": [{"custom": {"$ne": True}}] + ([{"tenant_id": tenant_id}] if tenant_id else [])}
    return list(store.plans.find(q).sort([("sort", 1), ("price.month", 1)]))


def sold_features():
    """Features that can be sold now: voice cloning only while it's switched on (config.VOICE_CLONE_ENABLED)."""
    return [f for f in FEATURE_LABELS if f != "voice_clone" or config.VOICE_CLONE_ENABLED]


def public(p):
    sold = set(sold_features())
    return {"id": p["_id"], "name": p["name"], "tagline": p.get("tagline") or "", "price": p["price"],
            "currency": p.get("currency") or DEFAULT_CURRENCY, "prices": p.get("prices") or {}, "features": [f for f in p.get("features") or [] if f in sold],
            "limits": {k: (p.get("limits") or {}).get(k) for k in LIMIT_KEYS},
            "highlighted": bool(p.get("highlighted")), "contact_sales": bool(p.get("contact_sales"))}


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:40]
    if not s:
        raise HTTPException(422, "Give the plan a name")
    base, n = s, 2
    while store.plans.find_one({"_id": s}) or s == "free":
        s, n = f"{base}-{n}", n + 1
    return s


MAX_PRICE = 10_000_000      # $/£100,000 a month or a year: anything above is a typo


def _price(price):
    """{"month", "year"} in whole pence or cents, 0 to MAX_PRICE (422 for anything else, in every currency)."""
    price = price if isinstance(price, dict) else {}
    out = {}
    for k in ("month", "year"):
        v = price.get(k) or 0
        if isinstance(v, bool) or (isinstance(v, float) and v != v):
            raise HTTPException(422, "Prices are whole numbers of pence or cents")
        try:
            out[k] = int(v)
        except (TypeError, ValueError, OverflowError):
            raise HTTPException(422, "Prices are whole numbers of pence or cents")
        if out[k] < 0:
            raise HTTPException(422, "Prices can't be negative")
        if out[k] > MAX_PRICE:
            raise HTTPException(422, f"Prices go up to {MAX_PRICE // 100:,} (in pounds or dollars)")
    return out


def clean(body, partial=False):
    """Validate plan fields from the platform admin. -> dict of fields to store."""
    out = {}
    if "name" in body or not partial:
        out["name"] = (body.get("name") or "").strip()[:60]
        if not out["name"]:
            raise HTTPException(422, "Give the plan a name")
    if "price" in body or not partial:
        out["price"] = _price(body.get("price"))
    if "currency" in body:
        if body["currency"] not in CURRENCIES:
            raise HTTPException(422, "Currency must be usd or gbp")
        out["currency"] = body["currency"]
    if "prices" in body and isinstance(body["prices"], dict):   # optional prices in other currencies
        out["prices"] = {}
        for cur, pr in body["prices"].items():
            if cur not in CURRENCIES or not isinstance(pr, dict) or not (pr.get("month") or pr.get("year")):
                continue
            out["prices"][cur] = _price(pr)
    if "features" in body:
        bad = [f for f in body["features"] or [] if f not in FEATURE_LABELS]
        if bad:
            raise HTTPException(422, f"Unknown feature: {', '.join(bad)}")
        out["features"] = [f for f in FEATURES if f in (body["features"] or [])]
    if "limits" in body:
        out["limits"] = {}
        for k in LIMIT_KEYS:
            v = (body["limits"] or {}).get(k)
            if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
                raise HTTPException(422, f"{LIMIT_LABELS[k]}: use a whole number, or leave empty for unlimited")
            out["limits"][k] = v
    for k in ("tagline",):
        if k in body:
            out[k] = (body[k] or "").strip()[:140]
    for k in ("highlighted", "contact_sales", "active"):
        if k in body:
            out[k] = bool(body[k])
    if "sort" in body:
        try:
            out["sort"] = max(-10_000, min(10_000, int(body["sort"] or 0)))
        except (TypeError, ValueError, OverflowError):
            raise HTTPException(422, "Order: use a whole number")
    if "provider_price_ids" in body and isinstance(body["provider_price_ids"], dict):
        ids = body["provider_price_ids"]
        out["provider_price_ids"] = {p: {i: (str((ids.get(p) or {}).get(i) or "").strip()[:100] or None)
                                         for i in ("month", "year")} for p in ("stripe", "paddle", "polar", "kelviq")}
    return out


def create(body, tenant_id=None):
    fields = clean(body)
    doc = _complete({"_id": slug(body.get("id") or fields["name"]), **fields, "custom": bool(tenant_id), "tenant_id": tenant_id})
    doc["created_at"] = doc["updated_at"] = db.now()
    store.plans.insert_one(doc)
    return doc


def in_use(plan_id):
    return db.tenants.count_documents({"billing.plan_id": plan_id})
