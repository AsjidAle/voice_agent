"""The platform's telephony provider accounts (Twilio and SignalWire, saved encrypted; .env is the fallback) and numbers.

Numbers go to businesses automatically: when a business turns on phone calls, it gets the first free number for its
country (give_number). The platform admin can move a number to another business, free it, or keep it for the
platform's own use (assign_number). A number is never given out automatically when it's kept, or when its calls
already go somewhere else in the provider (a TwiML/LaML Bin, a SIP phone, another app): someone set it up by hand for that.
How each business's calls are handled is the business's own setting (app/api/telephony.py)."""
import re

from pymongo.errors import DuplicateKeyError

from .. import db
from ..api.base import ApiError, NotFound
from ..voice import twilio
from .common import audit, find_or_404

TWILIO_DEMO = "https://demo.twilio.com/welcome/voice/"   # what a newly bought Twilio number answers with
COUNTRY_CODE = {"uk": "+44", "us": "+1"}                   # business region -> the numbers it can get
PROVIDER_NAMES = {"twilio": "Twilio", "signalwire": "SignalWire"}


def _reserved(provider=None):
    prov = provider or twilio.active_provider()
    return set((db.platform_settings.find_one({"_id": prov}) or {}).get("reserved") or [])


def _owners():
    return {t["telephony"]["phone_number"]: {"id": t["_id"], "name": t.get("name"), "enabled": bool(t["telephony"].get("enabled"))}
            for t in db.tenants.find({"telephony.phone_number": {"$gt": ""}}, {"name": 1, "telephony": 1})}


def _elsewhere(n, hook):
    """True when the number's calls are set up in the provider to go somewhere other than this server."""
    return n["routed"] or n["voice_url"] not in ("", hook, TWILIO_DEMO)


def _twilio_view(doc):
    sid, token = twilio.creds()
    complete = bool(sid and token)
    src = "saved" if doc.get("account_sid") and token and sid == doc.get("account_sid") else "env" if complete else None
    return {
        "configured": complete,
        "source": src,
        "account_sid": sid or "",
        "token_hint": ("•" * 8 + token[-4:]) if token else "",
        "account_name": doc.get("account_name"),
        "webhook_url": twilio.webhook_url("twilio"),
        "status_callback_url": twilio.status_callback_url("twilio"),
    }


def _signalwire_view(doc):
    sw = twilio.signalwire_creds()
    complete = bool(sw["space_url"] and sw["project_id"] and sw["api_token"])
    saved = bool(doc.get("space_url") and doc.get("project_id") and sw["project_id"] == doc.get("project_id") and complete)
    src = "saved" if saved else "env" if complete else None
    skey = sw["signing_key"]
    return {
        "configured": complete,
        "source": src,
        "space_url": sw["space_url"] or "",
        "project_id": sw["project_id"] or "",
        "token_hint": ("•" * 8 + sw["api_token"][-4:]) if sw["api_token"] else "",
        "signing_key_hint": ("•" * 8 + skey[-4:]) if skey else "",
        "has_signing_key": bool(skey),
        "account_name": doc.get("account_name"),
        "webhook_url": twilio.webhook_url("signalwire"),
        "status_callback_url": twilio.status_callback_url("signalwire"),
    }


def view():
    active = twilio.active_provider()
    tw_doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    sw_doc = db.platform_settings.find_one({"_id": "signalwire"}) or {}
    tw_v = _twilio_view(tw_doc)
    sw_v = _signalwire_view(sw_doc)
    act_v = sw_v if active == "signalwire" else tw_v
    numbers = twilio.list_numbers() if act_v["configured"] else None
    owners, reserved = _owners(), _reserved(active)
    hook = act_v["webhook_url"]
    return {
        "provider": active,
        "providers": {"twilio": tw_v, "signalwire": sw_v},
        "configured": act_v["configured"],
        "source": act_v["source"],
        "account_sid": tw_v["account_sid"] if active == "twilio" else sw_v["project_id"],
        "token_hint": act_v["token_hint"],
        "account_name": act_v["account_name"],
        "webhook_url": hook,
        "status_callback_url": act_v["status_callback_url"],
        "numbers": None if numbers is None else [
            {**n, "connected": n["voice_url"] == hook, "business": owners.get(n["number"]),
             "kept": n["number"] in reserved, "elsewhere": _elsewhere(n, hook)} for n in numbers],
        "businesses": [{"id": t["_id"], "name": t.get("name"), "region": t.get("region") or "uk"} for t in db.tenants.find(
            {"deletion": {"$exists": False}}, {"name": 1, "region": 1}).sort("name", 1).limit(500)],
    }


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


def save_signalwire(space_url, project_id, api_token, signing_key, admin):
    """Save the SignalWire account (checked via LaML API first). Secrets are stored encrypted and never sent back."""
    raw_space, pid = (space_url or "").strip(), (project_id or "").strip()
    if not raw_space and not pid:
        db.platform_settings.delete_one({"_id": "signalwire"})
        twilio.forget_creds()
        audit(admin, "signalwire.remove", "signalwire")
        return view()
    space = twilio.normalize_space_url(raw_space)
    if not space:
        raise ApiError("Enter a valid SignalWire Space URL, e.g. your-space.signalwire.com", 422)
    if not twilio.valid_project_id(pid):
        raise ApiError("Enter a valid SignalWire Project ID (UUID)", 422)
    doc = db.platform_settings.find_one({"_id": "signalwire"}) or {}
    same = doc.get("project_id") == pid
    token = (api_token or "").strip() or (twilio._unseal(doc.get("api_token_sealed")) if same else None)
    if not token:
        raise ApiError("Enter the API Token", 422)
    skey = (signing_key or "").strip() or (twilio._unseal(doc.get("signing_key_sealed")) if same else "")
    ok, name = twilio.check_signalwire_account(space, pid, token)
    if not ok:
        raise ApiError(name, 422)
    update = {
        "space_url": space,
        "project_id": pid,
        "api_token_sealed": twilio.seal(token),
        "account_name": name,
        "updated_at": db.now(),
        "updated_by": admin["_id"],
    }
    if skey:
        update["signing_key_sealed"] = twilio.seal(skey)
    elif not same:
        update["signing_key_sealed"] = None
    db.platform_settings.update_one({"_id": "signalwire"}, {"$set": update}, upsert=True)
    twilio.forget_creds()
    audit(admin, "signalwire.save", "signalwire", {"space_url": space, "project_id": pid})
    return view()


def switch_provider(provider, admin):
    """Switch the active telephony provider ('twilio' | 'signalwire'). Saved credentials for both are preserved."""
    p = (provider or "").strip().lower()
    if p not in twilio.PROVIDERS:
        raise ApiError("Unknown telephony provider", 422)
    if not twilio.configured(p):
        raise ApiError(f"Connect {PROVIDER_NAMES[p]} first before switching to it.", 409)
    before = twilio.active_provider()
    db.platform_settings.update_one({"_id": "telephony"}, {"$set": {
        "active": p, "updated_at": db.now(), "updated_by": admin["_id"]}}, upsert=True)
    twilio.forget_creds()
    audit(admin, "telephony.provider", p, {"from": before})
    return view()


def _connect(tenant_id):
    ok = twilio.connect_number(db.tenants.find_one({"_id": tenant_id}))
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"telephony.webhooks_set": bool(ok)}})
    return ok


def assign_number(number, tenant_id, admin, keep=False):
    """The admin's override: give a number to a business, free it (tenant_id None: the next business to turn on
    calls may get it), or keep it for the platform's own use (keep: never given to a business, never repointed)."""
    number = number.strip()
    prov = twilio.active_provider()
    label = PROVIDER_NAMES.get(prov, "Twilio")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
        raise ApiError("Not a phone number", 422)
    nums = twilio.list_numbers() or []
    match = next((n for n in nums if n["number"] == number), None)
    if not match:
        raise NotFound(f"That number isn't in the {label} account")
    if tenant_id:
        t = find_or_404(db.tenants, tenant_id, "No such business")
    db.tenants.update_many({"telephony.phone_number": number},
                           {"$set": {"telephony.phone_number": None, "telephony.enabled": False, "telephony.webhooks_set": False}})
    db.platform_settings.update_one({"_id": prov}, {("$addToSet" if keep and not tenant_id else "$pull"): {"reserved": number}},
                                    upsert=True)
    if tenant_id:
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"telephony.provider": prov, "telephony.phone_number": number,
                                                          "telephony.enabled": True}})
        if not _connect(t["_id"]):
            raise ApiError(f"Assigned, but {label} didn't accept the webhook change. Try again in a moment.", 502)
    elif keep and not _elsewhere(match, twilio.webhook_url(prov)):
        twilio.connect_raw_number(number, provider=prov)
    audit(admin, f"{prov}.assign", number, {"tenant_id": tenant_id, "kept": bool(keep and not tenant_id)})
    return view()


def give_number(tenant):
    """Give the business the first free number for its country and point it at this server.
    -> the number, or None when none is free. Free: not another business's, not kept by the platform, and not set
    up in the provider to go somewhere else. Two businesses can't get the same number (unique index on the number)."""
    prov = twilio.active_provider()
    label = PROVIDER_NAMES.get(prov, "Twilio")
    numbers = twilio.list_numbers()
    if numbers is None:
        raise ApiError(f"Couldn't reach {label} to get you a number. Try again in a moment.", 502)
    hook, taken, kept = twilio.webhook_url(prov), _owners(), _reserved(prov)
    code = COUNTRY_CODE.get(tenant.get("region") or "uk", "+44")
    for n in numbers:
        num = n["number"] or ""
        if not num.startswith(code) or num in taken or num in kept or _elsewhere(n, hook):
            continue
        try:
            got = db.tenants.update_one(
                {"_id": tenant["_id"], "$or": [{"telephony.phone_number": {"$in": [None, ""]}}, {"telephony.phone_number": {"$exists": False}}]},
                {"$set": {"telephony.provider": prov, "telephony.phone_number": num}})
        except DuplicateKeyError:            # another business got this one a moment ago: try the next
            continue
        if not got.modified_count:            # this business already has one (two saves at once)
            return (db.tenants.find_one({"_id": tenant["_id"]}, {"telephony": 1}).get("telephony") or {}).get("phone_number")
        _connect(tenant["_id"])
        return num
    return None
