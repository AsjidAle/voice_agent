"""Twilio & SignalWire telephony service: credentials, signatures, REST API, TwiML, mu-law audio, and media streams."""
import asyncio
import base64
from functools import lru_cache
import hashlib
import hmac
import json
import re
import sys
import time
import traceback
from urllib.parse import urlencode
from xml.sax.saxutils import escape, quoteattr

import httpx
import numpy as np
import soundfile as sf
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from app.models import db
from app.services import handover, notify, transfers
from app.services.voice import audio_cache, call_settings, live_call as live, phone, recording as call_recording, tts
from app.utils import config, email_template, security

API = "https://api.twilio.com/2010-04-01"
PROVIDERS = ("twilio", "signalwire")
_HOST_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

TOKEN_S = 120
MAX_WS_TEXT = 64 * 1024
CHUNK = 8000
VOICEMAIL_S = 120

NOT_IN_SERVICE = "Sorry, this number isn't taking calls right now. Please try again later."
BUSY = "We're very busy right now. Please leave your name, number and a short message after the tone."
NO_ANSWER = "Sorry, nobody could answer just now. Please leave your name, number and a short message after the tone."
STILL_TRYING = "Thanks for holding. I'm still trying to reach someone for you."
NEXT_PERSON = "Let me try someone else on the team."
MISSED_GREETING = (
    "Thanks for calling {business_name}, and sorry we couldn't get to the phone. I'm the virtual assistant, "
    "and I can help with most things or take your details for the team. How can I help?"
)
FLOW_DEFAULT = {
    "ring_numbers": [],
    "ring_mode": "in_turn",
    "ring_seconds": 20,
    "rounds": 2,
    "screening": True,
    "fallback": "ai_callback",
    "callback_within_minutes": 60,
    "callback_promise": "",
    "missed_calls": False,
    "business_number": "",
    "missed_greeting": "",
}
VOICEMAIL_THANKS = "Thanks, we've got your message and will call you back. Goodbye."

_creds = {"at": 0.0, "v": None}
_sw_creds = {"at": 0.0, "v": None}
_active = {"at": 0.0, "v": None}


def _ctrl(name, default):
    """Honor test overrides patched onto app.http.controllers.twilio."""
    mod = sys.modules.get("app.http.controllers.twilio")
    return getattr(mod, name, default) if mod is not None else default


# ---------- credentials & provider selection ----------

def normalize_space_url(raw):
    """Strip scheme/trailing slash and validate a SignalWire Space hostname."""
    cleaned = re.sub(r"^https?://", "", (raw or "").strip(), flags=re.IGNORECASE).rstrip("/").lower()
    return cleaned if _HOST_RE.fullmatch(cleaned) else None


def valid_project_id(raw):
    return bool(_UUID_RE.fullmatch((raw or "").strip()))


def _fernet():
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(security._master() + b"|twilio").digest())
    return Fernet(key)


def seal(secret):
    return _fernet().encrypt(secret.encode()).decode()


def _unseal(sealed):
    if not sealed:
        return None
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except Exception:
        return None


def creds():
    """(account_sid, auth_token): saved Twilio account, else .env. Cached 30 s."""
    if _creds["v"] is None or time.time() - _creds["at"] > 30:
        doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
        sid = doc.get("account_sid")
        token = _unseal(doc.get("auth_token_sealed"))
        value = (sid, token) if (sid and token) else (config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)
        _creds.update(at=time.time(), v=value)
    return _creds["v"]


def signalwire_creds():
    """{space_url, project_id, api_token, signing_key}: saved SignalWire account, else .env. Cached 30 s."""
    if _sw_creds["v"] is None or time.time() - _sw_creds["at"] > 30:
        doc = db.platform_settings.find_one({"_id": "signalwire"}) or {}
        space = normalize_space_url(doc.get("space_url"))
        pid = (doc.get("project_id") or "").strip()
        tok = _unseal(doc.get("api_token_sealed"))
        skey = _unseal(doc.get("signing_key_sealed"))

        if space and pid and tok:
            val = {"space_url": space, "project_id": pid, "api_token": tok, "signing_key": skey or ""}
        else:
            val = {
                "space_url": normalize_space_url(config.SIGNALWIRE_SPACE_URL) or "",
                "project_id": (config.SIGNALWIRE_PROJECT_ID or "").strip(),
                "api_token": (config.SIGNALWIRE_API_TOKEN or "").strip(),
                "signing_key": (config.SIGNALWIRE_SIGNING_KEY or "").strip(),
            }
        _sw_creds.update(at=time.time(), v=val)
    return _sw_creds["v"]


def _choice():
    if _active["v"] is None or time.time() - _active["at"] > 30:
        doc = db.platform_settings.find_one({"_id": "telephony"}) or {}
        enabled = [p for p in PROVIDERS if p in (doc.get("enabled") or [])] if doc.get("enabled") is not None else None
        if doc.get("default") in PROVIDERS:
            default = doc.get("default")
        elif doc.get("active") in PROVIDERS:
            default = doc.get("active")
        else:
            default = None

        if enabled is None and default:
            enabled = [default]
        _active.update(at=time.time(), v={"enabled": enabled, "default": default})
    return _active["v"]


def _inferred():
    if configured("twilio"):
        return "twilio"
    return "signalwire" if configured("signalwire") else "twilio"


def enabled_providers():
    choice = _choice()
    return list(choice["enabled"]) if choice["enabled"] else [_inferred()]


def active_provider():
    choice = _choice()
    on = enabled_providers()
    if choice["default"] in on:
        return choice["default"]
    return next((p for p in on if configured(p)), on[0])


def provider_for(tenant):
    prov = ((tenant or {}).get("telephony") or {}).get("provider")
    has_number = bool(((tenant or {}).get("telephony") or {}).get("phone_number"))
    if prov in PROVIDERS and has_number:
        return prov
    return active_provider()


def path_provider(path):
    if (path or "").startswith("/api/signalwire/"):
        return "signalwire"
    if "twilio" in enabled_providers() and configured("twilio"):
        return "twilio"
    return active_provider()


def forget_creds():
    _creds.update(at=0.0, v=None)
    _sw_creds.update(at=0.0, v=None)
    _active.update(at=0.0, v=None)


def configured(provider=None):
    if provider is None:
        return any(configured(p) for p in enabled_providers())
    if provider == "signalwire":
        sw = signalwire_creds()
        return bool(sw["space_url"] and sw["project_id"] and sw["api_token"])
    sid, token = _ctrl("creds", creds)()
    return bool(sid and token)


def settings(tenant):
    t = tenant.get("telephony") or {}
    return {
        "provider": provider_for(tenant),
        "phone_number": t.get("phone_number"),
        "enabled": bool(t.get("enabled")),
    }


def flow(tenant):
    saved = (tenant.get("telephony") or {}).get("flow") or {}
    out = {**FLOW_DEFAULT, **{k: v for k, v in saved.items() if k in FLOW_DEFAULT}}
    if "ring_seconds" not in saved:
        out["ring_seconds"] = int((tenant.get("forwarding") or {}).get("no_answer_seconds") or 20)
    return out


def ready(tenant):
    s = settings(tenant)
    return (
        s["provider"] in enabled_providers()
        and configured(s["provider"])
        and s["enabled"]
        and bool(s["phone_number"])
        and handover.has_feature(tenant, "phone_number")
    )


def public_url(path, **query):
    q = urlencode({k: v for k, v in query.items() if v is not None})
    base = config.PUBLIC_URL.rstrip("/")
    return f"{base}{path}?{q}" if q else f"{base}{path}"


def webhook_prefix(provider=None):
    prov = provider or active_provider()
    return "/api/signalwire" if prov == "signalwire" else "/api/twilio"


def webhook_url(provider=None):
    return _ctrl("public_url", public_url)(f"{webhook_prefix(provider)}/voice")


def status_callback_url(provider=None):
    return _ctrl("public_url", public_url)(f"{webhook_prefix(provider)}/status")


# ---------- signatures & tokens ----------

def _internal_secret(provider=None):
    prov = provider or active_provider()
    if prov == "signalwire":
        sw = signalwire_creds()
        return sw["signing_key"] or sw["api_token"] or ""
    return _ctrl("creds", creds)()[1] or ""


def signature(url, params, secret=None):
    key = _ctrl("creds", creds)()[1] if secret is None else secret
    data = url + "".join(f"{k}{v}" for k, v in sorted(params.items()))
    mac = hmac.new(key.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(mac).decode()


def signalwire_signature(url, raw_body, signing_key=None, algo="sha256"):
    key = signalwire_creds()["signing_key"] if signing_key is None else signing_key
    body = raw_body.encode() if isinstance(raw_body, str) else (raw_body or b"")
    digest = hashlib.sha256 if algo == "sha256" else hashlib.sha1
    return hmac.new(key.encode(), url.encode() + body, digest).hexdigest()


def _valid_signalwire_sig(request, urls, raw_body, params, secret):
    if not secret:
        return False

    body = raw_body or b""
    sha256_sig = request.headers.get("x-signalwire-sha256-signature", "").strip()
    if sha256_sig:
        if any(hmac.compare_digest(sha256_sig.lower(), signalwire_signature(u, body, secret, "sha256")) for u in urls):
            return True

    sw_sig = request.headers.get("x-signalwire-signature", "").strip()
    if sw_sig:
        if len(sw_sig) == 64 and any(
            hmac.compare_digest(sw_sig.lower(), signalwire_signature(u, body, secret, "sha256")) for u in urls
        ):
            return True
        if len(sw_sig) == 40 and any(
            hmac.compare_digest(sw_sig.lower(), signalwire_signature(u, body, secret, "sha1")) for u in urls
        ):
            return True
        if any(hmac.compare_digest(sw_sig, signature(u, params, secret)) for u in urls):
            return True
        if any(
            hmac.compare_digest(
                sw_sig,
                base64.b64encode(hmac.new(secret.encode(), u.encode() + body, hashlib.sha256).digest()).decode(),
            )
            for u in urls
        ):
            return True

    tw_sig = request.headers.get("x-twilio-signature", "").strip()
    return bool(tw_sig and any(hmac.compare_digest(tw_sig, signature(u, params, secret)) for u in urls))


async def verified_form(request: Request):
    """POST params of a genuine Twilio or SignalWire webhook, else 403."""
    prov = path_provider(request.url.path)
    if not configured(prov):
        raise HTTPException(404, "Not found")

    raw_body = await request.body()
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    query = request.url.query
    pub = config.PUBLIC_URL.rstrip("/") + request.url.path + (f"?{query}" if query else "")
    urls = {pub, str(request.url)}

    if prov == "signalwire":
        ok = _valid_signalwire_sig(request, urls, raw_body, params, signalwire_creds().get("signing_key"))
    else:
        got = request.headers.get("x-twilio-signature", "")
        secret = _ctrl("creds", creds)()[1]
        ok = bool(secret and got and any(hmac.compare_digest(got, signature(u, params, secret)) for u in urls))

    if not ok:
        security.log_event(prov, "bad_signature", request.url.path, security.client_ip(request), request.url.path)
        raise HTTPException(403, "Invalid signature")
    return params


def stream_token(tenant_id, call_sid, exp=None, provider=None):
    exp = exp or int(time.time()) + TOKEN_S
    mac = hmac.new(
        _internal_secret(provider).encode(),
        f"{tenant_id}|{call_sid}|{exp}".encode(),
        hashlib.sha256,
    )
    return f"{exp}.{mac.hexdigest()[:40]}"


def check_stream_token(tenant_id, call_sid, token, provider=None):
    try:
        exp, _ = (token or "").split(".", 1)
        expected = stream_token(tenant_id, call_sid, int(exp), provider=provider)
        return int(exp) > time.time() and hmac.compare_digest(token, expected)
    except ValueError:
        return False


def link_token(*parts, provider=None):
    return hmac.new(
        _internal_secret(provider).encode(),
        "|".join(map(str, parts)).encode(),
        hashlib.sha256,
    ).hexdigest()[:24]


# ---------- REST API ----------

def _api_target(account=None, provider=None):
    if isinstance(account, dict):
        space = normalize_space_url(account.get("space_url"))
        pid = (account.get("project_id") or "").strip()
        tok = (account.get("api_token") or "").strip()
        if not (space and pid and tok):
            return None, None, None, "signalwire"
        return f"https://{space}/api/laml/2010-04-01", pid, tok, "signalwire"

    if isinstance(account, (tuple, list)):
        sid, token = account
        return (API, sid, token, "twilio") if (sid and token) else (None, None, None, "twilio")

    prov = provider or active_provider()
    if prov == "signalwire":
        sw = signalwire_creds()
        space = normalize_space_url(sw["space_url"])
        if not (space and sw["project_id"] and sw["api_token"]):
            return None, None, None, "signalwire"
        return f"https://{space}/api/laml/2010-04-01", sw["project_id"], sw["api_token"], "signalwire"

    sid, token = _ctrl("creds", creds)()
    return (API, sid, token, "twilio") if (sid and token) else (None, None, None, "twilio")


def _api_result(path, data=None, method="POST", account=None, provider=None):
    base, sid, token, prov = _api_target(account=account, provider=provider)
    if not base:
        return None, "Telephony provider isn't configured"

    label = "SignalWire" if prov == "signalwire" else "Twilio"
    httpx_mod = _ctrl("httpx", httpx)

    try:
        with httpx_mod.Client(timeout=10, auth=(sid, token)) as client:
            response = client.request(
                method,
                f"{base}/Accounts/{sid}{path}",
                data=data if method == "POST" else None,
                params=data if method == "GET" else None,
            )

        if response.status_code >= 400:
            print(f"[{prov}] {path.split('/')[1]} failed: HTTP {response.status_code} {response.text[:200]}")
            try:
                body = response.json()
                msg = (body.get("message") or body.get("error") or "").strip()
            except ValueError:
                msg = response.text[:160].strip()
            suffix = f": {msg}" if msg else ""
            return None, f"{label} HTTP {response.status_code}{suffix}"

        return response.json(), None
    except (httpx.HTTPError, ValueError) as exc:
        print(f"[{prov}] {path.split('/')[1]} failed: {type(exc).__name__}")
        return None, f"{label} request failed ({type(exc).__name__})"


def _api(path, data=None, method="POST", account=None, provider=None):
    res, _err = _api_result(path, data=data, method=method, account=account, provider=provider)
    return res


def list_numbers(account=None, provider=None):
    res = _ctrl("_api", _api)(
        "/IncomingPhoneNumbers.json",
        {"PageSize": 200},
        method="GET",
        account=account,
        provider=provider,
    )
    if res is None:
        return None

    return [
        {
            "sid": n.get("sid"),
            "number": n.get("phone_number"),
            "name": n.get("friendly_name"),
            "voice_url": n.get("voice_url") or "",
            "routed": bool(n.get("voice_application_sid") or n.get("trunk_sid")),
        }
        for n in (res.get("incoming_phone_numbers") or [])
    ]


def check_account(sid, token):
    httpx_mod = _ctrl("httpx", httpx)
    try:
        with httpx_mod.Client(timeout=10, auth=(sid, token)) as client:
            response = client.get(f"{API}/Accounts/{sid}.json")
    except httpx.HTTPError as exc:
        return False, f"Couldn't reach Twilio ({type(exc).__name__})"

    if response.status_code == 401:
        return False, "Twilio didn't accept that Account SID and Auth Token"
    if response.status_code >= 400:
        return False, f"Twilio said HTTP {response.status_code}"

    body = response.json()
    if body.get("status") != "active":
        return False, f"That Twilio account is {body.get('status') or 'not active'}"
    return True, body.get("friendly_name") or sid


def check_signalwire_account(space_url, project_id, api_token):
    space = normalize_space_url(space_url)
    if not space:
        return False, "Enter a valid SignalWire Space URL, e.g. your-space.signalwire.com"

    httpx_mod = _ctrl("httpx", httpx)
    try:
        with httpx_mod.Client(timeout=10, auth=(project_id, api_token)) as client:
            response = client.get(f"https://{space}/api/laml/2010-04-01/Accounts/{project_id}.json")
    except httpx.HTTPError as exc:
        return False, f"Couldn't reach SignalWire ({type(exc).__name__})"

    if response.status_code in (401, 403):
        return False, "SignalWire didn't accept that Project ID and API Token"
    if response.status_code == 404:
        return False, "SignalWire didn't find that Project ID on that Space URL"
    if response.status_code >= 400:
        return False, f"SignalWire said HTTP {response.status_code}"

    try:
        body = response.json()
    except ValueError:
        return False, "SignalWire returned an unexpected response"

    if body.get("status") and body.get("status") != "active":
        return False, f"That SignalWire project is {body.get('status')}"
    return True, body.get("friendly_name") or space


def connect_raw_number(number, provider=None):
    prov = provider or active_provider()
    numbers = _ctrl("list_numbers", list_numbers)(provider=prov) or []
    match = next((n for n in numbers if n["number"] == number), None)
    if not match:
        return False

    res = _ctrl("_api", _api)(
        f"/IncomingPhoneNumbers/{match['sid']}.json",
        {
            "VoiceUrl": webhook_url(prov),
            "VoiceMethod": "POST",
            "StatusCallback": status_callback_url(prov),
            "StatusCallbackMethod": "POST",
        },
        provider=prov,
    )
    return res is not None


def connect_number(tenant):
    return connect_raw_number(settings(tenant).get("phone_number"), provider=provider_for(tenant))


# ---------- TwiML builders ----------

def twiml(*verbs):
    return '<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(verbs) + "</Response>"


def say(text, tenant=None):
    voice = "Polly.Amy" if (tenant or {}).get("region", "uk") != "us" else "Polly.Joanna"
    return f"<Say voice={quoteattr(voice)}>{escape(call_settings.say_words(text))}</Say>"


def _xml(body):
    return Response(body, media_type="application/xml")


def _with_notice(xml, tenant):
    text = call_recording.phone_notice()
    if text and "{business_name}" in text:
        try:
            ac = _ctrl("audio_cache", audio_cache)
            name = ac._fields(tenant).get("business_name") or tenant.get("name") or ""
        except Exception:  # noqa: BLE001
            name = tenant.get("name") or ""
        text = " ".join(text.replace("{business_name}", name).split())

    if not text:
        return xml
    return xml.replace("<Response>", "<Response>" + say(text, tenant), 1)


def voicemail(tenant, conv_id, text):
    prov = provider_for(tenant)
    action = _ctrl("public_url", public_url)(
        f"{webhook_prefix(prov)}/recording",
        tenant=tenant["_id"],
        conv=conv_id,
        sig=link_token(tenant["_id"], conv_id, provider=prov),
    )
    return twiml(
        say(text, tenant),
        f'<Record maxLength="{VOICEMAIL_S}" playBeep="true" action={quoteattr(action)} method="POST"/>',
        say(VOICEMAIL_THANKS, tenant),
        "<Hangup/>",
    )


def _stream_twiml(stream_url, params, lead_in_say=None):
    param_tags = "".join(
        f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>"
        for k, v in params.items()
    )
    verbs = []
    if lead_in_say:
        verbs.append(lead_in_say)
    verbs.append(f"<Connect><Stream url={quoteattr(stream_url)}>{param_tags}</Stream></Connect>")
    verbs.append("<Hangup/>")
    return twiml(*verbs)


# ---------- ring plan & transfers ----------

def ring_plan(tenant, first):
    f = flow(tenant)
    region = tenant.get("region") or "uk"
    blocked = {settings(tenant).get("phone_number")}

    if f["missed_calls"] and f["business_number"]:
        blocked.add(handover.dial_number(f["business_number"], region))

    out = []
    for raw in [first] + list(f["ring_numbers"] or []):
        dialled = handover.dial_number(raw, region) if raw else None
        if dialled and dialled not in blocked and dialled not in out:
            out.append(dialled)
    return out


def attempts(tenant, plan):
    f = flow(tenant)
    rounds = max(1, min(3, int(f["rounds"] or 1)))
    if f["ring_mode"] == "all_at_once":
        return rounds
    return rounds * max(1, len(plan))


def dial_twiml(tenant, conv_id, call_sid, plan, attempt, lead_in):
    f = flow(tenant)
    s = settings(tenant)
    tid = tenant["_id"]
    prov = s["provider"]
    prefix = webhook_prefix(prov)

    numbers = plan if f["ring_mode"] == "all_at_once" else [plan[attempt % len(plan)]]
    pub = _ctrl("public_url", public_url)
    action = pub(
        f"{prefix}/dial-status",
        tenant=tid,
        conv=conv_id,
        n=attempt,
        sig=link_token(tid, conv_id, attempt, provider=prov),
    )

    screen_attr = ""
    if f["screening"]:
        whisper_url = pub(
            f"{prefix}/whisper",
            tenant=tid,
            conv=conv_id,
            parent=call_sid,
            n=attempt,
            sig=link_token(tid, conv_id, call_sid, attempt, provider=prov),
        )
        screen_attr = f' url={quoteattr(whisper_url)} method="POST"'

    secs = max(5, min(60, int(f["ring_seconds"] or 20)))
    caller_id = quoteattr(s["phone_number"] or "")
    number_tags = "".join(f"<Number{screen_attr}>{escape(n)}</Number>" for n in numbers)

    return twiml(
        say(lead_in, tenant) if lead_in else "",
        f'<Dial timeout="{secs}" callerId={caller_id} action={quoteattr(action)} method="POST">{number_tags}</Dial>',
    )


def transfer(tenant, conv, call_sid, to, no_answer_s=None, text="Please hold."):
    plan = ring_plan(tenant, to)
    if not plan or not transfers.allowed(tenant):
        return False

    db.calls.update_one(
        {"call_sid": call_sid, "tenant_id": tenant["_id"]},
        {"$set": {"ring_plan": plan, "dial_accepted": None}},
    )
    res = _ctrl("_api", _api)(
        f"/Calls/{call_sid}.json",
        {"Twiml": dial_twiml(tenant, conv["_id"], call_sid, plan, 0, text)},
        provider=provider_for(tenant),
    )
    return res is not None


def resume_twiml(tenant, conv_id, call_sid, caller):
    prov = provider_for(tenant)
    stream = _ctrl("public_url", public_url)(
        f"{webhook_prefix(prov)}/stream/{tenant['_id']}"
    ).replace("https://", "wss://").replace("http://", "ws://")
    params = {
        "token": stream_token(tenant["_id"], call_sid, provider=prov),
        "from": caller or "",
        "conv": conv_id,
        "resume": "no_answer",
    }
    return _stream_twiml(stream, params)


def bridge(tenant, conv, team_number, customer_number):
    if not transfers.allowed(tenant):
        return False

    s = settings(tenant)
    lead = (conv.get("state") or {}).get("lead") or {}
    who = lead.get("name") or "a customer"
    body = twiml(
        say(f"Website call back for {who}. Connecting you now.", tenant),
        f'<Dial timeout="30" callerId={quoteattr(s["phone_number"])}><Number>{escape(customer_number)}</Number></Dial>',
    )

    res = _ctrl("_api", _api)(
        "/Calls.json",
        {
            "To": team_number,
            "From": s["phone_number"],
            "Twiml": body,
            "StatusCallback": status_callback_url(s["provider"]),
        },
        provider=s["provider"],
    )
    if not res:
        return False

    call_id = db.new_id("call")
    db.calls.insert_one({
        "_id": call_id,
        "tenant_id": tenant["_id"],
        "conversation_id": conv["_id"],
        "visitor_id": None,
        "channel": "phone_bridge",
        "call_sid": res.get("sid"),
        "started_at": db.now(),
        "ended_at": None,
        "duration_s": 0,
        "turns": 0,
        "end_reason": None,
        "first_message_index": len(conv.get("messages") or []),
        "lead_id": conv.get("lead_id"),
        "booking_id": None,
        "forwarded": True,
        "to": team_number,
    })
    try:
        from app.services import webhooks
        webhooks.emit(tenant, "call.created", {"call_id": call_id, "conversation_id": conv["_id"],
                                                 "channel": "phone_bridge", "call_sid": res.get("sid"), "to": team_number})
    except Exception:
        import traceback
        traceback.print_exc()
    _log_forward(tenant, conv["_id"], "forward", team_number, "Callback bridge from the website", "callback_bridge")
    return True


def _log_forward(tenant, conv_id, decision, to, reason, how):
    db.forward_events.insert_one({
        "_id": db.new_id("fw"),
        "tenant_id": tenant["_id"],
        "conversation_id": conv_id,
        "intent": "human",
        "decision": decision,
        "to": to,
        "reason": reason,
        "via": how,
        "at": db.now(),
        "executed_at": db.now(),
    })


# ---------- audio: 8 kHz mu-law <-> 16 kHz PCM ----------

def _ulaw_table():
    table = np.zeros(256, dtype=np.int16)
    for i in range(256):
        u = ~i & 0xFF
        mag = ((((u & 0x0F) << 3) + 0x84) << ((u >> 4) & 7)) - 0x84
        table[i] = -mag if (u & 0x80) else mag
    return table


ULAW = _ulaw_table()


def ulaw_decode(data):
    return ULAW[np.frombuffer(data, dtype=np.uint8)]


def ulaw_encode(pcm16):
    x = pcm16.astype(np.int32) >> 2
    sign = (x < 0).astype(np.int32) << 7
    x = np.minimum(np.minimum(np.abs(x), 8159) + 0x21, 8191)
    exp = np.clip(np.floor(np.log2(x)).astype(np.int32) - 5, 0, 7)
    mant = (x >> (exp + 1)) & 0x0F
    return (~(sign | (exp << 4) | mant) & 0xFF).astype(np.uint8).tobytes()


def up_8k_to_16k(pcm, prev=0):
    x = pcm.astype(np.float32)
    if not len(x):
        return np.zeros(0, dtype=np.int16), prev
    mids = (np.concatenate([[prev], x[:-1]]) + x) / 2
    upsampled = np.stack([mids, x], axis=1).ravel().astype(np.int16)
    return upsampled, float(x[-1])


def down_16k_to_8k_ulaw_b64(pcm16_bytes):
    """Downsample 16 kHz mono PCM16 bytes to 8 kHz base64-encoded mu-law payload."""
    pcm = np.frombuffer(pcm16_bytes[:len(pcm16_bytes) // 2 * 2], dtype="<i2")
    half = pcm[:len(pcm) // 2 * 2].astype(np.int32).reshape(-1, 2).mean(axis=1).astype(np.int16)
    if not len(half):
        return ""
    return base64.b64encode(ulaw_encode(half)).decode()


def parse_inbound_media_event(text):
    """Parse a Twilio/SignalWire Media Streams text frame -> (event, payload_bytes_or_mark_name)."""
    if len(text) > MAX_WS_TEXT:
        return None, None
    try:
        msg = json.loads(text)
    except (ValueError, TypeError, RecursionError):
        return None, None
    if not isinstance(msg, dict):
        return None, None

    ev = msg.get("event")
    if ev == "media":
        media = msg.get("media") or {}
        if media.get("track", "inbound") != "inbound":
            return None, None
        try:
            raw = base64.b64decode((media.get("payload") or "")[:MAX_WS_TEXT])
        except ValueError:
            return None, None
        return ("media", raw) if raw else (None, None)

    if ev == "mark":
        return "mark", str((msg.get("mark") or {}).get("name"))

    if ev == "stop":
        return "stop", None

    return None, None


def to_8k(samples, sr):
    x = samples.astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr % 8000 == 0 and sr > 8000:
        step = sr // 8000
        x = x[:len(x) // step * step].reshape(-1, step).mean(axis=1)
    elif sr != 8000:
        x = np.interp(np.arange(0, len(x), sr / 8000), np.arange(len(x)), x)
    if np.abs(x).max(initial=0) <= 1.0:
        x = x * 32767
    return np.clip(x, -32768, 32767).astype(np.int16)


@lru_cache(maxsize=256)
def ulaw_for_url(url):
    path = tts.path_for_url(url)
    samples, sr = sf.read(str(path), dtype="int16")
    return ulaw_encode(to_8k(samples, sr))


# ---------- phone call session ----------

class PhoneCall(live.Call):
    """Browser call's turn-taking, brain and TTS adapted for Twilio/SignalWire Media Streams."""

    def __init__(self, ws, tenant, conv, stream_sid, call_sid, max_s, opening=None):
        super().__init__(ws, tenant, conv)
        self.stream_sid = stream_sid
        self.call_sid = call_sid
        self.max_s = max_s
        self.prev = 0.0
        self.channel = "phone"
        self.opening = opening

    async def greet(self):
        if not self.opening:
            return await super().greet()

        if self.opening == "no_answer":
            from app.services.brain import forwarding
            from app.services.brain.respond import resume_after_no_answer

            promise = await run_in_threadpool(forwarding.callback_promise, self.tenant, None, flow(self.tenant))
            text = await run_in_threadpool(resume_after_no_answer, self.tenant, self.conv, promise)
        else:
            ac = _ctrl("audio_cache", audio_cache)
            fields = await run_in_threadpool(ac._fields, self.tenant)
            biz = fields.get("business_name") or self.tenant.get("name") or "us"
            template = flow(self.tenant)["missed_greeting"] or MISSED_GREETING
            text = template.replace("{business_name}", biz)
            self.conv.setdefault("messages", []).append({
                "role": "agent",
                "text": text,
                "path": "greeting",
                "at": db.now(),
            })

        await self.send({"type": "agent", "text": text, "path": "greeting", "actions": []})
        parts = [x for x in tts._SENTENCE.split(text) if x.strip()]
        for idx, sentence in enumerate(parts):
            await self.play(await self.audio_url(sentence), None, last=idx == len(parts) - 1)

    async def _twilio(self, obj):
        try:
            async with self.send_lock:
                await self.ws.send_text(json.dumps(obj))
        except Exception:
            self.finish("disconnect")

    async def send(self, msg):
        kind = msg.get("type")
        if kind == "audio":
            try:
                data = await run_in_threadpool(ulaw_for_url, msg["url"])
            except Exception:
                traceback.print_exc()
                return self.played(msg["id"])

            for offset in range(0, len(data), CHUNK):
                payload = base64.b64encode(data[offset:offset + CHUNK]).decode()
                await self._twilio({
                    "event": "media",
                    "streamSid": self.stream_sid,
                    "media": {"payload": payload},
                })
            await self._twilio({"event": "mark", "streamSid": self.stream_sid, "mark": {"name": msg["id"]}})
        elif kind == "stop_audio":
            await self._twilio({"event": "clear", "streamSid": self.stream_sid})
        elif kind in ("end", "busy"):
            self.finish(msg.get("reason") or "hangup")

    async def receiver(self):
        vad = live.SileroStream(live._silero_session()) if live._silero_session() else live.EnergyStream()
        segmenter = live.Segmenter(vad)
        self.segmenter = segmenter

        try:
            while not self.done.is_set():
                text = await self.ws.receive_text()
                ev, payload = parse_inbound_media_event(text)
                if ev == "media":
                    pcm, self.prev = up_8k_to_16k(ulaw_decode(payload), self.prev)
                    await self.on_audio(segmenter, pcm.tobytes())
                elif ev == "mark":
                    self.played(payload)
                elif ev == "stop":
                    return self.finish("hangup")
        except (WebSocketDisconnect, RuntimeError):
            self.finish("disconnect")

    async def forward(self, action, turn):
        to = handover.dial_number(action.get("to"), self.tenant.get("region") or "uk")
        await self.wait_played()
        tried = (self.conv.get("state") or {}).get("rang_team")
        timeout_s = action.get("no_answer_seconds") or 20
        ok = bool(to) and not tried and await run_in_threadpool(
            transfer,
            self.tenant,
            self.conv,
            self.call_sid,
            to,
            timeout_s,
        )
        if ok:
            self.forwarded = True
            await run_in_threadpool(_mark_forward, self.tenant, self.conv, to)
            self.speaking_turn = False
            return self.finish("forwarded")

        await super().forward(action, turn)


# ---------- helpers & webhooks ----------

def _mark_forward(tenant, conv, to):
    via = "signalwire_dial" if provider_for(tenant) == "signalwire" else "twilio_dial"
    latest = db.forward_events.find_one(
        {"tenant_id": tenant["_id"], "conversation_id": conv["_id"]},
        sort=[("at", -1)],
    )
    result = {"executed_at": db.now(), "via": via, "to": to}
    if latest:
        db.forward_events.update_one({"_id": latest["_id"]}, {"$set": result})
    else:
        _log_forward(tenant, conv["_id"], "forward", to, "Transfer", via)
    db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"outcome": "forwarded", "updated_at": db.now()}},
    )


def _tenant_for_number(number):
    return db.tenants.find_one({"telephony.phone_number": number, "telephony.enabled": True})


def _limits(tenant):
    if tenant.get("suspended"):
        return "suspended"
    tenant_calls = live._by_tenant.get(tenant["_id"], 0)
    if live._active >= live.CALL_SLOTS or tenant_calls >= security.settings(tenant)["calls_at_once"]:
        return "busy"
    if security.call_minutes_left(tenant) * 60 < security.MIN_CALL_S:
        return "minutes"
    return None


def _resumed(tenant, call_sid, custom):
    doc = db.calls.find_one({
        "tenant_id": tenant["_id"],
        "call_sid": call_sid,
        "conversation_id": custom.get("conv"),
    })
    conv = doc and db.conversations.find_one({"_id": doc["conversation_id"], "tenant_id": tenant["_id"]})
    if not conv:
        return None
    return conv, doc["_id"], doc.get("started_at") or db.now()


def _phone_conversation(tenant, caller):
    from app.services.brain.respond import _phone_key, business_contacts, new_conversation, valid_phone

    conv = new_conversation(tenant, "phone", f"tel:{caller}"[:100])
    region = tenant.get("region") or "uk"
    home = "+1" if region == "us" else "+44"
    if not caller.startswith(home):
        national = caller
    elif home == "+1":
        national = caller[2:]
    else:
        national = "0" + caller[3:]

    ours = bool(caller) and _phone_key(national, region) in business_contacts(tenant, region=region)["phones"]
    if caller and valid_phone(national, region) and not ours:
        conv["state"]["lead"]["phone"] = national

    db.conversations.insert_one(conv)
    return conv


def _req_provider(request):
    return path_provider(request.url.path)


async def handle_voice_webhook(request: Request):
    params = await _ctrl("verified_form", verified_form)(request)
    prov = _req_provider(request)
    to_num = re.sub(r"[\s().-]", "", params.get("To", ""))
    tenant = await run_in_threadpool(_tenant_for_number, params.get("To", ""))

    if not tenant:
        from app.http.controllers import admin_dialer
        from app.services import phone_admin

        if to_num and to_num in await run_in_threadpool(phone_admin._reserved, prov):
            return _xml(await admin_dialer.incoming_webhook(params, prov))

    if not tenant or not ready(tenant) or tenant.get("suspended"):
        return _xml(twiml(say(NOT_IN_SERVICE, tenant), "<Hangup/>"))

    call_sid = params.get("CallSid", "")
    if _limits(tenant):
        conv = await run_in_threadpool(_phone_conversation, tenant, params.get("From", ""))
        return _xml(_with_notice(voicemail(tenant, conv["_id"], BUSY), tenant))

    stream_url = _ctrl("public_url", public_url)(
        f"{webhook_prefix(prov)}/stream/{tenant['_id']}"
    ).replace("https://", "wss://").replace("http://", "ws://")

    stream_params = {
        "token": stream_token(tenant["_id"], call_sid, provider=prov),
        "from": params.get("From", ""),
    }
    if flow(tenant)["missed_calls"] or params.get("ForwardedFrom"):
        stream_params["opening"] = "missed"

    return _xml(_with_notice(_stream_twiml(stream_url, stream_params), tenant))


def _check_link(request, *more):
    q = request.query_params
    prov = _req_provider(request)
    tid = q.get("tenant", "")
    conv_id = q.get("conv", "")
    expected = link_token(tid, conv_id, *[q.get(k, "") for k in more], provider=prov)
    if not hmac.compare_digest(q.get("sig", ""), expected):
        raise HTTPException(403, "Invalid link")

    tenant = db.tenants.find_one({"_id": tid})
    if not tenant:
        raise HTTPException(404, "Not found")
    return tenant, conv_id


async def handle_dial_status(request: Request):
    params = await _ctrl("verified_form", verified_form)(request)
    attempt = request.query_params.get("n")
    tenant, conv_id = _check_link(request, "n") if attempt is not None else _check_link(request)

    n = int(attempt or 0)
    status = params.get("DialCallStatus", "")
    call_sid = params.get("CallSid", "")
    f = flow(tenant)
    doc = db.calls.find_one({"tenant_id": tenant["_id"], "call_sid": call_sid}) or {}

    answered = status in ("completed", "answered") and (
        not f["screening"] or attempt is None or doc.get("dial_accepted") == n
    )
    latest = db.forward_events.find_one(
        {"tenant_id": tenant["_id"], "conversation_id": conv_id},
        sort=[("at", -1)],
    )
    if latest:
        dial_status_val = status if (answered or status != "completed") else "not accepted"
        db.forward_events.update_one(
            {"_id": latest["_id"]},
            {
                "$set": {
                    "dial_status": dial_status_val,
                    "attempts": n + 1,
                    "decision": "forward" if answered else "message",
                }
            },
        )

    db.calls.update_one(
        {"tenant_id": tenant["_id"], "call_sid": call_sid},
        {"$set": {"forwarded": answered, "dial_status": status, "dial_attempts": n + 1}},
    )

    if answered:
        return _xml(twiml("<Hangup/>"))

    plan = doc.get("ring_plan") or []
    if plan and n + 1 < attempts(tenant, plan):
        new_round = f["ring_mode"] == "all_at_once" or (n + 1) % len(plan) == 0
        prompt = STILL_TRYING if new_round else NEXT_PERSON
        return _xml(dial_twiml(tenant, conv_id, call_sid, plan, n + 1, prompt))

    db.conversations.update_one(
        {"_id": conv_id, "tenant_id": tenant["_id"]},
        {"$set": {"outcome": "message", "state.rang_team": True}},
    )
    if f["fallback"] == "ai_callback" and doc and not _limits(tenant):
        caller = doc.get("from") or params.get("From", "")
        return _xml(resume_twiml(tenant, conv_id, call_sid, caller))
    return _xml(voicemail(tenant, conv_id, NO_ANSWER))


async def handle_whisper(request: Request):
    await _ctrl("verified_form", verified_form)(request)
    prov = _req_provider(request)
    tenant, conv_id = _check_link(request, "parent", "n")
    conv = db.conversations.find_one({"_id": conv_id, "tenant_id": tenant["_id"]}) or {}
    q = request.query_params

    accept_url = _ctrl("public_url", public_url)(
        f"{webhook_prefix(prov)}/whisper-accept",
        tenant=tenant["_id"],
        conv=conv_id,
        parent=q.get("parent"),
        n=q.get("n"),
        sig=link_token(tenant["_id"], conv_id, q.get("parent"), q.get("n"), provider=prov),
    )
    summary = phone.whisper_summary(conv).rstrip(".")
    return _xml(
        twiml(
            f'<Gather numDigits="1" timeout="8" action={quoteattr(accept_url)} method="POST">',
            say(f"A caller from your assistant is waiting. {summary}. Press 1 to take the call.", tenant),
            "</Gather>",
            say("No problem, I'll try someone else.", tenant),
            "<Hangup/>",
        )
    )


async def handle_whisper_accept(request: Request):
    params = await _ctrl("verified_form", verified_form)(request)
    tenant, _conv_id = _check_link(request, "parent", "n")
    q = request.query_params

    if params.get("Digits") == "1":
        db.calls.update_one(
            {"tenant_id": tenant["_id"], "call_sid": q.get("parent")},
            {
                "$set": {
                    "dial_accepted": int(q.get("n") or 0),
                    "accepted_by": params.get("To") or params.get("Called"),
                }
            },
        )
        return _xml(twiml(say("Connecting you now.", tenant)))

    return _xml(twiml(say("No problem, I'll try someone else.", tenant), "<Hangup/>"))


def _valid_recording_url(url, prov):
    if prov == "signalwire":
        space = signalwire_creds().get("space_url")
        return bool(space and url.startswith(f"https://{space}/"))
    return url.startswith("https://api.twilio.com/")


async def handle_recording(request: Request):
    params = await _ctrl("verified_form", verified_form)(request)
    prov = _req_provider(request)
    tenant, conv_id = _check_link(request)

    url = params.get("RecordingUrl", "")
    secs = params.get("RecordingDuration", "0")
    if _valid_recording_url(url, prov):
        rec_url = url if url.endswith((".mp3", ".wav")) else f"{url}.mp3"
        label = "SignalWire" if prov == "signalwire" else "Twilio"
        vm_text = f"[Voicemail, {secs} s] {rec_url}"
        db.conversations.update_one(
            {"_id": conv_id, "tenant_id": tenant["_id"]},
            {
                "$push": {"messages": {"role": "user", "text": vm_text, "path": "voicemail", "at": db.now()}},
                "$set": {"outcome": "message", "updated_at": db.now()},
            },
        )

        ac = _ctrl("audio_cache", audio_cache)
        fields = ac._fields(tenant)
        subj = f"Voicemail from {params.get('From') or 'a caller'} ({secs} s)"
        body = f"Listen: {rec_url} (sign in to {label})\n\nConversation: {handover.conversation_link(conv_id)}"
        notify.send(
            tenant,
            "email",
            fields.get("email"),
            subj,
            body,
            html=email_template.render(subj, body, label="Voicemail"),
        )

    return _xml(twiml(say(VOICEMAIL_THANKS, tenant), "<Hangup/>"))


async def handle_call_status(request: Request):
    params = await _ctrl("verified_form", verified_form)(request)
    status = params.get("CallStatus", "")
    if status in ("completed", "busy", "no-answer", "failed", "canceled"):
        from app.http.controllers import admin_dialer

        await admin_dialer.on_provider_status(params.get("CallSid", ""), status)
        doc = db.calls.find_one({"call_sid": params.get("CallSid")}, {"started_at": 1, "ended_at": 1})
        if doc and not doc.get("ended_at"):
            dur = int(params.get("CallDuration") or 0)
            db.calls.update_one(
                {"_id": doc["_id"]},
                {
                    "$set": {
                        "ended_at": db.now(),
                        "duration_s": dur,
                        "end_reason": "hangup" if status == "completed" else status,
                    }
                },
            )

    return _xml(twiml())


# ---------- media stream WebSocket ----------

async def _start_event(ws):
    for _ in range(3):
        raw = await asyncio.wait_for(ws.receive_text(), 10)
        msg = json.loads(raw[:MAX_WS_TEXT])
        if msg.get("event") == "start":
            return msg.get("start") or {}
    return None


def _ws_provider(ws):
    path = getattr(getattr(ws, "url", None), "path", "") or ""
    return path_provider(path)


async def _admit_media_stream(ws, tenant_id):
    prov = _ws_provider(ws)
    try:
        start = await _start_event(ws) if configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None

    custom = (start or {}).get("customParameters") or {}
    call_sid = (start or {}).get("callSid", "")
    stream_sid = (start or {}).get("streamSid", "")

    tenant = None
    if start and check_stream_token(tenant_id, call_sid, custom.get("token"), provider=prov):
        tenant = await run_in_threadpool(db.tenants.find_one, {"_id": tenant_id})

    if not tenant or not ready(tenant) or tenant.get("suspended") or live._active >= live.CALL_SLOTS:
        await ws.close(code=4403)
        return None

    live._active += 1
    lease = db.new_id("lease")
    try:
        max_s, error = await run_in_threadpool(live.claim_call, tenant, lease, "", ws.url.path)
    except Exception:
        traceback.print_exc()
        max_s, error = 0, "busy"

    if error:
        live._active -= 1
        await ws.close(code=4403)
        return None

    return tenant, call_sid, stream_sid, custom, lease, max_s


async def _cleanup_media_stream(ws, tenant_id, lease, started_at, call, call_id, resumed, first_started):
    live._active -= 1
    live._by_tenant[tenant_id] = max(0, live._by_tenant.get(tenant_id, 1) - 1)
    await run_in_threadpool(security.release_call, tenant_id, lease)
    security.add_call_seconds(tenant_id, (db.now() - started_at).total_seconds())

    if call:
        if call.recorder:
            call.recorder.finish()
        log_started = first_started if resumed else started_at
        await run_in_threadpool(live._log_call, call_id, call, log_started)
    elif call_id:
        db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": db.now(), "end_reason": "error"}})

    try:
        await ws.close()
    except Exception:
        pass


async def run_media_stream(ws: WebSocket, tenant_id: str):
    await ws.accept()
    admitted = await _admit_media_stream(ws, tenant_id)
    if not admitted:
        return

    tenant, call_sid, stream_sid, custom, lease, max_s = admitted
    live._by_tenant[tenant_id] = live._by_tenant.get(tenant_id, 0) + 1

    started_at = db.now()
    call = None
    call_id = None
    resumed = None
    first_started = None

    try:
        resumed = await run_in_threadpool(_resumed, tenant, call_sid, custom) if custom.get("resume") else None
        if resumed:
            conv, call_id, first_started = resumed
            db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": None, "end_reason": None}})
        else:
            conv = await run_in_threadpool(_phone_conversation, tenant, custom.get("from", ""))
            call_id = await run_in_threadpool(live._start_call_doc, conv, conv["visitor_id"], started_at)
            db.calls.update_one(
                {"_id": call_id},
                {"$set": {"channel": "phone", "call_sid": call_sid, "from": custom.get("from") or None}},
            )

        await run_in_threadpool(live._silero_session)
        live._tts_executor()

        opening = "no_answer" if resumed else ("missed" if custom.get("opening") == "missed" else None)
        call = PhoneCall(ws, tenant, conv, stream_sid, call_sid, max_s, opening)
        caller = custom.get("from") or (db.calls.find_one({"_id": call_id}, {"from": 1}) or {}).get("from")
        call.recorder = await run_in_threadpool(call_recording.start, tenant, call_id, "phone", caller)

        tasks = live.supervise(call, (call.receiver, call.worker, call.watchdog))
        await call.greet()

        try:
            await asyncio.wait_for(call.done.wait(), max_s + 60)
        except asyncio.TimeoutError:
            call.finish("time_limit")

        for task in tasks:
            task.cancel()
    finally:
        await _cleanup_media_stream(ws, tenant_id, lease, started_at, call, call_id, resumed, first_started)
