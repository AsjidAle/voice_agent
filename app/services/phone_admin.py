"""The platform's telephony provider accounts (Twilio and SignalWire, saved encrypted; .env is the fallback) and numbers.

The platform admin uses one provider or both at once (set_providers). With both, each number stays with the provider
whose account it's in: a business's calls, transfers and call backs go through its number's provider, new numbers
come from the default provider first, and the admin's own calls go out through the From number's provider.

Numbers go to businesses automatically: when a business turns on phone calls, it gets the first free number for its
country (give_number). The platform admin can move a number to another business, free it, or keep it for the
platform's own use (assign_number). A number is never given out automatically when it's kept, or when its calls
already go somewhere else in the provider (a TwiML/LaML Bin, a SIP phone, another app): someone set it up by hand for that.
How each business's calls are handled is the business's own setting (app/api/telephony.py)."""
import re

from pymongo.errors import DuplicateKeyError

from app.models import db
from app.http.controllers.base import ApiError, NotFound
from app.http.controllers import twilio
from app.utils.common import audit, find_or_404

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


def _numbers(prov, owners, hook):
    """The provider's numbers with who has each, or None when the provider refused."""
    numbers = twilio.list_numbers(provider=prov)
    if numbers is None:
        return None
    reserved = _reserved(prov)
    return [{**n, "provider": prov, "connected": n["voice_url"] == hook, "business": owners.get(n["number"]),
             "kept": n["number"] in reserved, "elsewhere": _elsewhere(n, hook)} for n in numbers]


def businesses_on(prov):
    """How many businesses have a number from this provider (a number saved without its provider is the default's)."""
    q = {"telephony.phone_number": {"$gt": ""}}
    if prov == twilio.active_provider():
        q["$or"] = [{"telephony.provider": prov}, {"telephony.provider": {"$exists": False}}, {"telephony.provider": None}]
    else:
        q["telephony.provider"] = prov
    return db.tenants.count_documents(q)


def view():
    active = twilio.active_provider()
    enabled = twilio.enabled_providers()
    tw_doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    sw_doc = db.platform_settings.find_one({"_id": "signalwire"}) or {}
    tw_v = _twilio_view(tw_doc)
    sw_v = _signalwire_view(sw_doc)
    views = {"twilio": tw_v, "signalwire": sw_v}
    act_v = views[active]
    owners = _owners()
    numbers, unreachable = [], []
    for prov in enabled:                      # every number of every provider in use, the default's first
        if not views[prov]["configured"]:
            continue
        got = _numbers(prov, owners, views[prov]["webhook_url"])
        if got is None:
            unreachable.append(prov)
        else:
            numbers += got
    numbers.sort(key=lambda n: n["provider"] != active)
    for prov, v in views.items():
        v["enabled"] = prov in enabled
        v["businesses"] = businesses_on(prov)
    any_on = any(views[p]["configured"] for p in enabled)
    return {
        "provider": active,                   # the default: new numbers and the admin's calls
        "default": active,
        "enabled": enabled,
        "providers": views,
        "configured": any_on,
        "source": act_v["source"],
        "account_sid": tw_v["account_sid"] if active == "twilio" else sw_v["project_id"],
        "token_hint": act_v["token_hint"],
        "account_name": act_v["account_name"],
        "webhook_url": act_v["webhook_url"],
        "status_callback_url": act_v["status_callback_url"],
        "unreachable": unreachable,
        "numbers": None if any_on and unreachable and not numbers else numbers if any_on else None,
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


def set_providers(enabled, default, admin):
    """Use Twilio, SignalWire or both at once; `default` is where new numbers come from and what the admin's calls use.
    A provider can't be turned off while businesses still have its numbers: their calls would stop."""
    on = [p for p in twilio.PROVIDERS if p in (enabled or [])]
    if not on:
        raise ApiError("Choose at least one provider", 422)
    if default not in on:
        raise ApiError("The default provider has to be one you use", 422)
    for p in on:
        if not twilio.configured(p):
            raise ApiError(f"Connect {PROVIDER_NAMES[p]} first before using it.", 409)
    before = {"enabled": twilio.enabled_providers(), "default": twilio.active_provider()}
    for p in before["enabled"]:
        n = businesses_on(p) if p not in on else 0
        if n:
            raise ApiError(f"{n} {'business has' if n == 1 else 'businesses have'} a {PROVIDER_NAMES[p]} number. "
                           f"Move {'it' if n == 1 else 'them'} to a {PROVIDER_NAMES[[x for x in on][0]]} number first, "
                           f"or keep {PROVIDER_NAMES[p]} in use.", 409)
    # numbers saved without their provider belonged to the old default: pin them before the default changes
    db.tenants.update_many({"telephony.phone_number": {"$gt": ""}, "$or": [
        {"telephony.provider": {"$exists": False}}, {"telephony.provider": None}]},
        {"$set": {"telephony.provider": before["default"]}})
    db.platform_settings.update_one({"_id": "telephony"}, {"$set": {
        "enabled": on, "default": default, "active": default, "updated_at": db.now(), "updated_by": admin["_id"]}},
        upsert=True)
    twilio.forget_creds()
    audit(admin, "telephony.providers", ",".join(on), {"default": default, "from": before})
    return view()


def switch_provider(provider, admin):
    """Use only this provider ('twilio' | 'signalwire'), as before both could be used at once. Saved credentials for
    both are kept."""
    p = (provider or "").strip().lower()
    if p not in twilio.PROVIDERS:
        raise ApiError("Unknown telephony provider", 422)
    if not twilio.configured(p):
        raise ApiError(f"Connect {PROVIDER_NAMES[p]} first before switching to it.", 409)
    return set_providers([p], p, admin)


def provider_for_number(number, wanted=""):
    """The provider to place a call from `number` with: the one asked for (when it's in use and connected), else the
    one whose account has the number, else the default."""
    on = [p for p in twilio.enabled_providers() if twilio.configured(p)]
    if wanted in on:
        return wanted
    if len(on) > 1:
        owner = next((t for t in db.tenants.find({"telephony.phone_number": number}, {"telephony": 1}).limit(1)), None)
        if owner and twilio.provider_for(owner) in on:
            return twilio.provider_for(owner)
        for p in on:
            if any(n["number"] == number for n in (twilio.list_numbers(provider=p) or [])):
                return p
    return twilio.active_provider()


def _connect(tenant_id):
    ok = twilio.connect_number(db.tenants.find_one({"_id": tenant_id}))
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"telephony.webhooks_set": bool(ok)}})
    return ok


def assign_number(number, tenant_id, admin, keep=False, provider=None):
    """The admin's override: give a number to a business, free it (tenant_id None: the next business to turn on
    calls may get it), or keep it for the platform's own use (keep: never given to a business, never repointed).
    provider: the account the number is in (blank: looked up in every provider in use)."""
    number = number.strip()
    if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
        raise ApiError("Not a phone number", 422)
    on = [p for p in twilio.enabled_providers() if twilio.configured(p)]
    match, prov = None, None
    for p in ([provider] if provider in on else on):
        match = next((n for n in (twilio.list_numbers(provider=p) or []) if n["number"] == number), None)
        if match:
            prov = p
            break
    if not match:
        names = " or ".join(PROVIDER_NAMES[p] for p in ([provider] if provider in on else on)) or "telephony"
        raise NotFound(f"That number isn't in the {names} account")
    label = PROVIDER_NAMES.get(prov, "Twilio")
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
    """Give the business the first free number for its country and point it at this server: from the default
    provider, then from the other one when both are in use. -> the number, or None when none is free. Free: not another
    business's, not kept by the platform, and not set up in the provider to go somewhere else. Two businesses can't get
    the same number (unique index on the number)."""
    default = twilio.active_provider()
    order = [default] + [p for p in twilio.enabled_providers() if p != default]
    order = [p for p in order if twilio.configured(p)]
    reached = False
    for prov in order:
        got = _give_from(tenant, prov)
        if got is not False:
            reached = True
        if got:
            return got
    if order and not reached:
        names = " or ".join(PROVIDER_NAMES[p] for p in order)
        raise ApiError(f"Couldn't reach {names} to get you a number. Try again in a moment.", 502)
    return None


def _give_from(tenant, prov):
    """-> the number given from this provider, None when it has none free, False when it couldn't be reached."""
    numbers = twilio.list_numbers(provider=prov)
    if numbers is None:
        return False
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


# ---------- tenant phone settings ----------

def tenant_team_numbers(tenant):
    """The numbers on the Call forwarding page (on-call, office, sales), for the ring plan."""
    nums = (tenant.get("forwarding") or {}).get("numbers") or {}
    return {k: v for k, v in nums.items() if v}


def tenant_telephony_view(tenant):
    from app.services.brain import forwarding
    from app.services import handover

    s = twilio.settings(tenant)
    f = twilio.flow(tenant)
    prov = s["provider"]

    return {
        "configured": twilio.configured(),
        "enabled": s["enabled"],
        "phone_number": s["phone_number"],
        "provider": prov,
        "webhook_url": twilio.webhook_url(prov),
        "status_callback_url": twilio.status_callback_url(prov),
        "feature": handover.has_feature(tenant, "phone_number"),
        "flow": f,
        "connected": bool((tenant.get("telephony") or {}).get("webhooks_set")),
        "callback_example": forwarding.callback_promise(tenant, None, f),
        "team_numbers": tenant_team_numbers(tenant),
    }


def _clean_tenant_number(raw, region, label):
    from app.services import handover

    cleaned = re.sub(r"[\s()-]", "", raw or "")
    if not cleaned:
        return ""

    dialled = handover.dial_number(cleaned, region)
    if not dialled:
        raise ApiError(f"{label}: enter a full phone number, e.g. +441234567890", 422)
    return dialled


def check_forwarding_loop(tenant, flow, phone_number):
    """Prevent ringing any number that routes straight back to the assistant."""
    from app.services import handover

    region = tenant.get("region") or "uk"
    targets = {handover.dial_number(n, region) for n in flow["ring_numbers"]}
    targets |= {handover.dial_number(n, region) for n in tenant_team_numbers(tenant).values()}
    targets.discard(None)

    if phone_number and phone_number in targets:
        raise ApiError(
            "Your team numbers can't include the assistant's own number: the call would ring the assistant again.",
            422,
        )

    if flow["missed_calls"] and flow["business_number"] and flow["business_number"] in targets:
        raise ApiError(
            "Your main number forwards missed calls to the assistant, so the assistant can't ring "
            "it when someone asks for a person: the call would come straight back. Use a direct "
            "mobile or extension for your team instead.",
            422,
        )


def _clean_flow_payload(tenant, flow_data, phone_number):
    region = tenant.get("region") or "uk"

    if flow_data["ring_mode"] not in ("in_turn", "all_at_once"):
        raise ApiError("Choose to ring your team one at a time or all together", 422)

    if flow_data["fallback"] not in ("ai_callback", "voicemail"):
        raise ApiError("Choose what happens when nobody answers", 422)

    ring_numbers = []
    for raw_number in flow_data["ring_numbers"]:
        cleaned = _clean_tenant_number(raw_number, region, "Team number")
        if cleaned:
            ring_numbers.append(cleaned)
    flow_data["ring_numbers"] = ring_numbers

    flow_data["business_number"] = _clean_tenant_number(flow_data["business_number"], region, "Your main number")
    if flow_data["missed_calls"] and not flow_data["business_number"]:
        raise ApiError("Add the main number your customers call, so we know which calls are missed calls", 422)

    flow_data["callback_promise"] = re.sub(r"\s+", " ", flow_data["callback_promise"]).strip().rstrip(".")
    flow_data["missed_greeting"] = re.sub(r"\s+", " ", flow_data["missed_greeting"]).strip()

    check_forwarding_loop(tenant, flow_data, phone_number)
    return flow_data


def update_tenant_telephony(tenant, enabled=None, flow_data=None):
    from app.services import handover

    update = {}
    phone_number = (tenant.get("telephony") or {}).get("phone_number")

    if enabled is not None:
        if enabled and not handover.has_feature(tenant, "phone_number"):
            raise ApiError("Phone numbers aren't included in your plan.", 402)
        update["telephony.enabled"] = enabled

    if flow_data is not None:
        update["telephony.flow"] = _clean_flow_payload(tenant, flow_data, phone_number)

    notice = None
    if enabled and not phone_number and twilio.configured():
        if not give_number(tenant):
            update["telephony.enabled"] = False
            notice = "No phone numbers are free for your country right now. Contact support and we'll add one."

    if update:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update})

    fresh = db.tenants.find_one({"_id": tenant["_id"]})
    return {**tenant_telephony_view(fresh), "notice": notice}

