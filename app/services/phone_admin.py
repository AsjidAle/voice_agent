"""The platform's Twilio account (saved encrypted; .env is the fallback) and its numbers.

Numbers go to businesses automatically: when a business turns on phone calls, it gets the first free number for its
country (give_number). The platform admin can move a number to another business, free it, or keep it for the
platform's own use (assign_number). A number is never given out automatically when it's kept, or when its calls
already go somewhere else in Twilio (a TwiML Bin, a SIP phone, another app): someone set it up by hand for that.
How each business's calls are handled is the business's own setting (app/api/telephony.py)."""
import re

from pymongo.errors import DuplicateKeyError

from .. import db
from ..api.base import ApiError, NotFound
from ..voice import twilio
from .common import audit, find_or_404

TWILIO_DEMO = "https://demo.twilio.com/welcome/voice/"   # what a newly bought number answers with
COUNTRY_CODE = {"uk": "+44", "us": "+1"}                   # business region -> the numbers it can get


def _reserved():
    return set((db.platform_settings.find_one({"_id": "twilio"}) or {}).get("reserved") or [])


def _owners():
    return {t["telephony"]["phone_number"]: {"id": t["_id"], "name": t.get("name"), "enabled": bool(t["telephony"].get("enabled"))}
            for t in db.tenants.find({"telephony.phone_number": {"$gt": ""}}, {"name": 1, "telephony": 1})}


def _elsewhere(n, hook):
    """True when the number's calls are set up in Twilio to go somewhere other than this server."""
    return n["routed"] or n["voice_url"] not in ("", hook, TWILIO_DEMO)


def view():
    doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    sid, token = twilio.creds()
    src = "saved" if doc.get("account_sid") and token and sid == doc.get("account_sid") else "env" if sid else None
    numbers = twilio.list_numbers() if sid and token else None
    owners, reserved = _owners(), _reserved()
    hook = twilio.public_url("/api/twilio/voice")
    return {"configured": bool(sid and token), "source": src, "account_sid": sid or "",
            "token_hint": ("•" * 8 + token[-4:]) if token else "", "account_name": doc.get("account_name"),
            "webhook_url": hook, "status_callback_url": twilio.public_url("/api/twilio/status"),
            "numbers": None if numbers is None else [
                {**n, "connected": n["voice_url"] == hook, "business": owners.get(n["number"]),
                 "kept": n["number"] in reserved, "elsewhere": _elsewhere(n, hook)} for n in numbers],
            "businesses": [{"id": t["_id"], "name": t.get("name"), "region": t.get("region") or "uk"} for t in db.tenants.find(
                {"deletion": {"$exists": False}}, {"name": 1, "region": 1}).sort("name", 1).limit(500)]}



def save_account(account_sid, auth_token, admin):
    """Save the Twilio account (checked with Twilio first). The auth token is stored encrypted and never sent back."""
    sid = account_sid.strip()
    if not sid:                                     # remove: back to .env (if set)
        db.platform_settings.delete_one({"_id": "twilio"})
        twilio.forget_creds()
        audit(admin, "twilio.remove", "twilio")
        return view()
    if not re.fullmatch(r"AC[0-9a-fA-F]{32}", sid):
        raise ApiError("The Account SID starts with AC and is 34 characters long", 422)
    doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    token = auth_token.strip() or (twilio._unseal(doc.get("auth_token_sealed")) if doc.get("account_sid") == sid else None)
    if not token:
        raise ApiError("Enter the Auth Token", 422)
    ok, name = twilio.check_account(sid, token)
    if not ok:
        raise ApiError(name, 422)
    db.platform_settings.update_one({"_id": "twilio"}, {"$set": {
        "account_sid": sid, "auth_token_sealed": twilio.seal(token), "account_name": name,
        "updated_at": db.now(), "updated_by": admin["_id"]}}, upsert=True)
    twilio.forget_creds()
    audit(admin, "twilio.save", "twilio", {"account_sid": sid})
    return view()


def _connect(tenant_id):
    ok = twilio.connect_number(db.tenants.find_one({"_id": tenant_id}))
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"telephony.webhooks_set": bool(ok)}})
    return ok


def assign_number(number, tenant_id, admin, keep=False):
    """The admin's override: give a number to a business, free it (tenant_id None: the next business to turn on
    calls may get it), or keep it for the platform's own use (keep: never given to a business, never repointed)."""
    number = number.strip()
    if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
        raise ApiError("Not a phone number", 422)
    if not any(n["number"] == number for n in (twilio.list_numbers() or [])):
        raise NotFound("That number isn't in the Twilio account")
    if tenant_id:
        t = find_or_404(db.tenants, tenant_id, "No such business")
    db.tenants.update_many({"telephony.phone_number": number},
                           {"$set": {"telephony.phone_number": None, "telephony.enabled": False, "telephony.webhooks_set": False}})
    db.platform_settings.update_one({"_id": "twilio"}, {("$addToSet" if keep and not tenant_id else "$pull"): {"reserved": number}},
                                    upsert=True)
    if tenant_id:
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"telephony.provider": "twilio", "telephony.phone_number": number,
                                                          "telephony.enabled": True}})
        if not _connect(t["_id"]):
            raise ApiError("Assigned, but Twilio didn't accept the webhook change. Try again in a moment.", 502)
    audit(admin, "twilio.assign", number, {"tenant_id": tenant_id, "kept": bool(keep and not tenant_id)})
    return view()


def give_number(tenant):
    """Give the business the first free number for its country and point it at this server.
    -> the number, or None when none is free. Free: not another business's, not kept by the platform, and not set
    up in Twilio to go somewhere else. Two businesses can't get the same number (unique index on the number)."""
    numbers = twilio.list_numbers()
    if numbers is None:
        raise ApiError("Couldn't reach Twilio to get you a number. Try again in a moment.", 502)
    hook, taken, kept = twilio.public_url("/api/twilio/voice"), _owners(), _reserved()
    code = COUNTRY_CODE.get(tenant.get("region") or "uk", "+44")
    for n in numbers:
        num = n["number"] or ""
        if not num.startswith(code) or num in taken or num in kept or _elsewhere(n, hook):
            continue
        try:
            got = db.tenants.update_one(
                {"_id": tenant["_id"], "$or": [{"telephony.phone_number": {"$in": [None, ""]}}, {"telephony.phone_number": {"$exists": False}}]},
                {"$set": {"telephony.provider": "twilio", "telephony.phone_number": num}})
        except DuplicateKeyError:            # another business got this one a moment ago: try the next
            continue
        if not got.modified_count:            # this business already has one (two saves at once)
            return (db.tenants.find_one({"_id": tenant["_id"]}, {"telephony": 1}).get("telephony") or {}).get("phone_number")
        _connect(tenant["_id"])
        return num
    return None
