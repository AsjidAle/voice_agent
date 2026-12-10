"""Twilio phone numbers (optional; off unless TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN are set). docs/handover.md

    caller -> Twilio number -> POST /api/twilio/voice (signed) -> TwiML <Connect><Stream>
           -> WS /api/twilio/stream/{tenant}: 8 kHz mu-law frames <-> the live-call pipeline in app/voice/call.py
              (VAD -> Parakeet STT -> brain, channel "phone" -> Kokoro TTS -> mu-law back)
    forward -> REST: update the live call with <Say> + <Dial timeout> to the first number of the ring plan
            -> (call screening) the team member hears who's calling and presses 1 to take it (/api/twilio/whisper),
               so a personal voicemail never "answers" the customer
            -> POST /api/twilio/dial-status: answered = done; otherwise the next number / round of the ring plan,
               and when nobody is free: back to the assistant, which promises a call back within office hours and
               takes the details (or voicemail, if the business prefers)
            -> POST /api/twilio/recording: the voicemail link goes to the owner
    missed calls -> the business's own number forwards unanswered calls here; the assistant opens with
               "Sorry we missed you" (ForwardedFrom, or every call when the business says so)
    widget "Call me now" -> REST: ring the team first, then <Dial> the customer's number from the chat

Every webhook is checked against X-Twilio-Signature (HMAC-SHA1 of the URL + sorted POST params with the
auth token); the media stream carries a short-lived HMAC token instead (WebSockets aren't signed the same way).

The Twilio account: the platform admin's (Platform -> Phone calls, stored with the auth token encrypted), else
TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN from the server's .env.
"""
import asyncio
import base64
import hashlib
import hmac
import json
import re
import time
import traceback
from functools import lru_cache
from urllib.parse import urlencode
from xml.sax.saxutils import escape, quoteattr

import httpx
import numpy as np
import soundfile as sf
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from .. import config, db, handover, notify, security, transfers
from . import audio_cache, call as live, phone, tts
from . import call_settings
from . import recording as call_recording   # not "recording": that name is the voicemail webhook below

router = APIRouter()

API = "https://api.twilio.com/2010-04-01"
PROVIDERS = ("twilio", "signalwire")
_HOST_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
TOKEN_S = 120             # the stream must start within this long of the webhook
MAX_WS_TEXT = 64 * 1024   # one Twilio media frame is ~250 bytes of JSON
CHUNK = 8000              # mu-law bytes per outgoing media message (1 s)
VOICEMAIL_S = 120

NOT_IN_SERVICE = "Sorry, this number isn't taking calls right now. Please try again later."
BUSY = "We're very busy right now. Please leave your name, number and a short message after the tone."
NO_ANSWER = "Sorry, nobody could answer just now. Please leave your name, number and a short message after the tone."
STILL_TRYING = "Thanks for holding. I'm still trying to reach someone for you."
NEXT_PERSON = "Let me try someone else on the team."
MISSED_GREETING = ("Thanks for calling {business_name}, and sorry we couldn't get to the phone. I'm the virtual assistant, "
                   "and I can help with most things or take your details for the team. How can I help?")
FLOW_DEFAULT = {"ring_numbers": [], "ring_mode": "in_turn", "ring_seconds": 20, "rounds": 2, "screening": True,
                "fallback": "ai_callback", "callback_within_minutes": 60, "callback_promise": "",
                "missed_calls": False, "business_number": "", "missed_greeting": ""}
VOICEMAIL_THANKS = "Thanks, we've got your message and will call you back. Goodbye."


# ---------- settings ----------

_creds = {"at": 0.0, "v": None}
_sw_creds = {"at": 0.0, "v": None}
_active = {"at": 0.0, "v": None}   # the platform's telephony choice: {"enabled": [...], "default": ...}


def normalize_space_url(raw):
    """Strip scheme/trailing slash and validate a SignalWire Space hostname (e.g. my-space.signalwire.com)."""
    s = re.sub(r"^https?://", "", (raw or "").strip(), flags=re.IGNORECASE).rstrip("/").lower()
    return s if _HOST_RE.fullmatch(s) else None


def valid_project_id(raw):
    return bool(_UUID_RE.fullmatch((raw or "").strip()))


def _fernet():
    from cryptography.fernet import Fernet
    from .. import security
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(security._master() + b"|twilio").digest()))


def seal(secret):
    return _fernet().encrypt(secret.encode()).decode()


def _unseal(sealed):
    if not sealed:
        return None
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except Exception:            # another machine's secret (SESSION_SECRET differs): fall back to .env
        return None


def creds():
    """(account_sid, auth_token): the platform admin's saved Twilio account, else the server's .env. Cached 30 s."""
    if _creds["v"] is None or time.time() - _creds["at"] > 30:
        doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
        sid, token = doc.get("account_sid"), _unseal(doc.get("auth_token_sealed"))
        _creds.update(at=time.time(), v=(sid, token) if sid and token else (config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN))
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
    """The platform admin's saved choice: {"enabled": [providers in use] or None (not chosen), "default": provider or
    None}. Older settings saved one "active" provider: that one is in use and the default."""
    if _active["v"] is None or time.time() - _active["at"] > 30:
        doc = db.platform_settings.find_one({"_id": "telephony"}) or {}
        enabled = [p for p in PROVIDERS if p in (doc.get("enabled") or [])] if doc.get("enabled") is not None else None
        default = doc.get("default") if doc.get("default") in PROVIDERS else doc.get("active") if doc.get("active") in PROVIDERS else None
        if enabled is None and default:
            enabled = [default]
        _active.update(at=time.time(), v={"enabled": enabled, "default": default})
    return _active["v"]


def _inferred():
    """No choice saved: Twilio when its keys are there, else SignalWire when its keys are, else Twilio."""
    if configured("twilio"):
        return "twilio"
    return "signalwire" if configured("signalwire") else "twilio"


def enabled_providers():
    """The providers in use: one of them or both, as the platform admin chose (with nothing chosen: the connected
    one, Twilio first)."""
    c = _choice()
    return list(c["enabled"]) if c["enabled"] else [_inferred()]


def active_provider():
    """The default provider: where new numbers come from and what the admin's calls use unless a number says
    otherwise. 'twilio' or 'signalwire'."""
    c, on = _choice(), enabled_providers()
    if c["default"] in on:
        return c["default"]
    return next((p for p in on if configured(p)), on[0])


def provider_for(tenant):
    """The provider that owns this business's number: its calls, transfers, voicemail and call backs all go through it,
    whichever provider is the default."""
    p = ((tenant or {}).get("telephony") or {}).get("provider")
    return p if p in PROVIDERS and (tenant.get("telephony") or {}).get("phone_number") else active_provider()


def path_provider(path):
    """Which provider a webhook came from, by its URL. /api/twilio/ is Twilio while Twilio is in use; with only
    SignalWire in use, /api/twilio/ URLs set up earlier are SignalWire's (older numbers kept the twilio path)."""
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
    """Are this provider's keys there? With no provider: is any provider in use connected?"""
    if provider is None:
        return any(configured(p) for p in enabled_providers())
    p = provider
    if p == "signalwire":
        sw = signalwire_creds()
        return bool(sw["space_url"] and sw["project_id"] and sw["api_token"])
    sid, token = creds()
    return bool(sid and token)


def settings(tenant):
    t = tenant.get("telephony") or {}
    return {"provider": provider_for(tenant), "phone_number": t.get("phone_number"), "enabled": bool(t.get("enabled"))}


def flow(tenant):
    """The business's call handling: who to ring and how, and what happens when nobody answers."""
    saved = (tenant.get("telephony") or {}).get("flow") or {}
    out = {**FLOW_DEFAULT, **{k: v for k, v in saved.items() if k in FLOW_DEFAULT}}
    if "ring_seconds" not in saved:           # older setting on the Call forwarding page
        out["ring_seconds"] = int((tenant.get("forwarding") or {}).get("no_answer_seconds") or 20)
    return out


def ready(tenant):
    """Telephony keys on the server, an enabled number on this business, and a plan that includes it."""
    s = settings(tenant)
    return s["provider"] in enabled_providers() and configured(s["provider"]) and s["enabled"] and bool(s["phone_number"]) \
        and handover.has_feature(tenant, "phone_number")


def public_url(path, **query):
    q = urlencode({k: v for k, v in query.items() if v is not None})
    return config.PUBLIC_URL.rstrip("/") + path + (f"?{q}" if q else "")


def webhook_prefix(provider=None):
    return "/api/signalwire" if (provider or active_provider()) == "signalwire" else "/api/twilio"


def webhook_url(provider=None):
    return public_url(f"{webhook_prefix(provider)}/voice")


def status_callback_url(provider=None):
    return public_url(f"{webhook_prefix(provider)}/status")


# ---------- signatures ----------

def _internal_secret(provider=None):
    p = provider or active_provider()
    if p == "signalwire":
        sw = signalwire_creds()
        return sw["signing_key"] or sw["api_token"] or ""
    return creds()[1] or ""


def signature(url, params, secret=None):
    key = creds()[1] if secret is None else secret
    data = url + "".join(f"{k}{v}" for k, v in sorted(params.items()))
    mac = hmac.new(key.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(mac).decode()


def signalwire_signature(url, raw_body, signing_key=None, algo="sha256"):
    """Compute SignalWire HMAC signature (hex) over url + raw_body using the project's Signing Key."""
    key = signalwire_creds()["signing_key"] if signing_key is None else signing_key
    body = raw_body.encode() if isinstance(raw_body, str) else (raw_body or b"")
    digest = hashlib.sha256 if algo == "sha256" else hashlib.sha1
    return hmac.new(key.encode(), url.encode() + body, digest).hexdigest()


def _valid_signalwire_sig(request, urls, raw_body, params, secret):
    if not secret:
        return False
    body = raw_body or b""
    sha256_sig = request.headers.get("x-signalwire-sha256-signature", "").strip()
    if sha256_sig and any(hmac.compare_digest(sha256_sig.lower(), signalwire_signature(u, body, secret, "sha256")) for u in urls):
        return True
    sw_sig = request.headers.get("x-signalwire-signature", "").strip()
    if sw_sig:
        if len(sw_sig) == 64 and any(hmac.compare_digest(sw_sig.lower(), signalwire_signature(u, body, secret, "sha256")) for u in urls):
            return True
        if len(sw_sig) == 40 and any(hmac.compare_digest(sw_sig.lower(), signalwire_signature(u, body, secret, "sha1")) for u in urls):
            return True
        if any(hmac.compare_digest(sw_sig, signature(u, params, secret)) for u in urls):
            return True
        if any(hmac.compare_digest(
            sw_sig, base64.b64encode(hmac.new(secret.encode(), u.encode() + body, hashlib.sha256).digest()).decode()
        ) for u in urls):
            return True
    tw_sig = request.headers.get("x-twilio-signature", "").strip()
    if tw_sig and any(hmac.compare_digest(tw_sig, signature(u, params, secret)) for u in urls):
        return True
    return False


async def verified_form(request: Request):
    """POST params of a genuine Twilio or SignalWire webhook, else 403. The URL signed is our public one
    (behind a proxy request.url may say http://), so both are tried."""
    prov = path_provider(request.url.path)
    if not configured(prov):
        raise HTTPException(404, "Not found")
    raw_body = await request.body()
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    q = request.url.query
    urls = {config.PUBLIC_URL.rstrip("/") + request.url.path + (f"?{q}" if q else ""), str(request.url)}
    if prov == "signalwire":
        ok = _valid_signalwire_sig(request, urls, raw_body, params, signalwire_creds().get("signing_key"))
    else:
        got = request.headers.get("x-twilio-signature", "")
        secret = creds()[1]
        ok = bool(secret and got and any(hmac.compare_digest(got, signature(u, params, secret)) for u in urls))
    if not ok:
        security.log_event(prov, "bad_signature", request.url.path, security.client_ip(request), request.url.path)
        raise HTTPException(403, "Invalid signature")
    return params


def stream_token(tenant_id, call_sid, exp=None, provider=None):
    exp = exp or int(time.time()) + TOKEN_S
    mac = hmac.new(_internal_secret(provider).encode(), f"{tenant_id}|{call_sid}|{exp}".encode(), hashlib.sha256)
    return f"{exp}.{mac.hexdigest()[:40]}"


def check_stream_token(tenant_id, call_sid, token, provider=None):
    try:
        exp, _ = (token or "").split(".", 1)
        return int(exp) > time.time() and hmac.compare_digest(token, stream_token(tenant_id, call_sid, int(exp), provider=provider))
    except ValueError:
        return False


def link_token(*parts, provider=None):
    """Signs our own callback query strings (tenant, conversation) so they can't be swapped."""
    return hmac.new(_internal_secret(provider).encode(), "|".join(map(str, parts)).encode(), hashlib.sha256).hexdigest()[:24]


# ---------- REST ----------

def _api_target(account=None, provider=None):
    if isinstance(account, dict):
        space = normalize_space_url(account.get("space_url"))
        pid, tok = (account.get("project_id") or "").strip(), (account.get("api_token") or "").strip()
        if not (space and pid and tok):
            return None, None, None, "signalwire"
        return f"https://{space}/api/laml/2010-04-01", pid, tok, "signalwire"
    if isinstance(account, (tuple, list)):
        sid, token = account
        return (API, sid, token, "twilio") if sid and token else (None, None, None, "twilio")
    prov = provider or active_provider()
    if prov == "signalwire":
        sw = signalwire_creds()
        space = normalize_space_url(sw["space_url"])
        if not (space and sw["project_id"] and sw["api_token"]):
            return None, None, None, "signalwire"
        return f"https://{space}/api/laml/2010-04-01", sw["project_id"], sw["api_token"], "signalwire"
    sid, token = creds()
    return (API, sid, token, "twilio") if sid and token else (None, None, None, "twilio")


def _api_result(path, data=None, method="POST", account=None, provider=None):
    """Call the Twilio or SignalWire Compatibility REST API. -> (JSON dict or None, error message or None)."""
    base, sid, token, prov = _api_target(account=account, provider=provider)
    if not base:
        return None, "Telephony provider isn't configured"
    try:
        with httpx.Client(timeout=10, auth=(sid, token)) as c:
            r = c.request(method, f"{base}/Accounts/{sid}{path}", data=data if method == "POST" else None,
                          params=data if method == "GET" else None)
        if r.status_code >= 400:
            print(f"[{prov}] {path.split('/')[1]} failed: HTTP {r.status_code} {r.text[:200]}")
            msg = ""
            try:
                body = r.json()
                msg = (body.get("message") or body.get("error") or "").strip()
            except ValueError:
                msg = r.text[:160].strip()
            return None, f"{'SignalWire' if prov == 'signalwire' else 'Twilio'} HTTP {r.status_code}" + (f": {msg}" if msg else "")
        return r.json(), None
    except (httpx.HTTPError, ValueError) as e:
        print(f"[{prov}] {path.split('/')[1]} failed: {type(e).__name__}")
        return None, f"{'SignalWire' if prov == 'signalwire' else 'Twilio'} request failed ({type(e).__name__})"


def _api(path, data=None, method="POST", account=None, provider=None):
    """Call the Twilio or SignalWire Compatibility REST API. -> JSON dict or None (errors are logged without secrets)."""
    res, _err = _api_result(path, data=data, method=method, account=account, provider=provider)
    return res


def list_numbers(account=None, provider=None):
    """The phone numbers in the provider's account (default: the default provider): [{sid, number, name, voice_url,
    routed}], or None if refused. routed: the number's calls go to a TwiML/LaML App or SIP trunk instead of a voice URL."""
    res = _api("/IncomingPhoneNumbers.json", {"PageSize": 200}, method="GET", account=account, provider=provider)
    if res is None:
        return None
    return [{"sid": n.get("sid"), "number": n.get("phone_number"), "name": n.get("friendly_name"),
             "voice_url": n.get("voice_url") or "", "routed": bool(n.get("voice_application_sid") or n.get("trunk_sid"))}
            for n in res.get("incoming_phone_numbers") or []]


def check_account(sid, token):
    """-> (ok, account name or Twilio's reason). Used before saving new details."""
    try:
        with httpx.Client(timeout=10, auth=(sid, token)) as c:
            r = c.get(f"{API}/Accounts/{sid}.json")
    except httpx.HTTPError as e:
        return False, f"Couldn't reach Twilio ({type(e).__name__})"
    if r.status_code == 401:
        return False, "Twilio didn't accept that Account SID and Auth Token"
    if r.status_code >= 400:
        return False, f"Twilio said HTTP {r.status_code}"
    body = r.json()
    if body.get("status") != "active":
        return False, f"That Twilio account is {body.get('status') or 'not active'}"
    return True, body.get("friendly_name") or sid


def check_signalwire_account(space_url, project_id, api_token):
    """-> (ok, project name or SignalWire's reason). Used before saving new SignalWire details."""
    space = normalize_space_url(space_url)
    if not space:
        return False, "Enter a valid SignalWire Space URL, e.g. your-space.signalwire.com"
    try:
        with httpx.Client(timeout=10, auth=(project_id, api_token)) as c:
            r = c.get(f"https://{space}/api/laml/2010-04-01/Accounts/{project_id}.json")
    except httpx.HTTPError as e:
        return False, f"Couldn't reach SignalWire ({type(e).__name__})"
    if r.status_code in (401, 403):
        return False, "SignalWire didn't accept that Project ID and API Token"
    if r.status_code == 404:
        return False, "SignalWire didn't find that Project ID on that Space URL"
    if r.status_code >= 400:
        return False, f"SignalWire said HTTP {r.status_code}"
    try:
        body = r.json()
    except ValueError:
        return False, "SignalWire returned an unexpected response"
    if body.get("status") and body.get("status") != "active":
        return False, f"That SignalWire project is {body.get('status')}"
    return True, body.get("friendly_name") or space


def connect_raw_number(number, provider=None):
    """Point a phone number in the provider's account at this server's voice webhook and status callback."""
    prov = provider or active_provider()
    match = next((n for n in (list_numbers(provider=prov) or []) if n["number"] == number), None)
    if not match:
        return False
    res = _api(f"/IncomingPhoneNumbers/{match['sid']}.json", {
        "VoiceUrl": webhook_url(prov), "VoiceMethod": "POST",
        "StatusCallback": status_callback_url(prov), "StatusCallbackMethod": "POST"}, provider=prov)
    return res is not None


def connect_number(tenant):
    """Point the business's phone number at this server (voice webhook and status callback). -> True if done."""
    return connect_raw_number(settings(tenant).get("phone_number"), provider=provider_for(tenant))


def twiml(*verbs):
    return '<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(verbs) + "</Response>"


def say(text, tenant=None):
    voice = "Polly.Amy" if (tenant or {}).get("region", "uk") != "us" else "Polly.Joanna"
    return f"<Say voice={quoteattr(voice)}>{escape(call_settings.say_words(text))}</Say>"   # "SaaS" said "sass" here too


def _xml(body):
    return Response(body, media_type="application/xml")


def _with_notice(xml, tenant):
    """Twilio says the recording notice first, before the caller reaches the assistant or voicemail (calls are
    recorded: app/voice/recording.py). The platform admin can switch it off or reword it."""
    text = call_recording.phone_notice()
    if text and "{business_name}" in text:
        try:
            name = audio_cache._fields(tenant).get("business_name") or tenant.get("name") or ""
        except Exception:      # noqa: BLE001 - the notice must never stop a call being answered
            name = tenant.get("name") or ""
        text = " ".join(text.replace("{business_name}", name).split())
    return xml.replace("<Response>", "<Response>" + say(text, tenant), 1) if text else xml


def voicemail(tenant, conv_id, text):
    prov = provider_for(tenant)
    action = public_url(f"{webhook_prefix(prov)}/recording", tenant=tenant["_id"], conv=conv_id,
                        sig=link_token(tenant["_id"], conv_id, provider=prov))
    return twiml(say(text, tenant), f'<Record maxLength="{VOICEMAIL_S}" playBeep="true" action={quoteattr(action)} '
                                    f'method="POST"/>', say(VOICEMAIL_THANKS, tenant), "<Hangup/>")


# ---------- the ring plan: who to ring, how, and what happens when nobody answers ----------

def ring_plan(tenant, first):
    """-> the numbers to ring, in order: the forwarding rule's number first, then the business's backups. Never the
    assistant's own number, nor the business number that forwards its missed calls here: either would ring straight
    back into this call."""
    f, region = flow(tenant), tenant.get("region") or "uk"
    blocked = {settings(tenant).get("phone_number")}
    if f["missed_calls"] and f["business_number"]:
        blocked.add(handover.dial_number(f["business_number"], region))
    out = []
    for n in [first] + list(f["ring_numbers"] or []):
        d = handover.dial_number(n, region) if n else None
        if d and d not in blocked and d not in out:
            out.append(d)
    return out


def attempts(tenant, plan):
    """How many times the plan rings: each number once per round, or everyone together once per round."""
    f = flow(tenant)
    rounds = max(1, min(3, int(f["rounds"] or 1)))
    return rounds if f["ring_mode"] == "all_at_once" else rounds * max(1, len(plan))


def dial_twiml(tenant, conv_id, call_sid, plan, attempt, lead_in):
    """Attempt `attempt` of the plan: <Say> then <Dial> (one number, or all of them at once), with call screening."""
    f, s, tid = flow(tenant), settings(tenant), tenant["_id"]
    prov = s["provider"]
    prefix = webhook_prefix(prov)
    numbers = plan if f["ring_mode"] == "all_at_once" else [plan[attempt % len(plan)]]
    action = public_url(f"{prefix}/dial-status", tenant=tid, conv=conv_id, n=attempt,
                        sig=link_token(tid, conv_id, attempt, provider=prov))
    screen = ""
    if f["screening"]:
        url = public_url(f"{prefix}/whisper", tenant=tid, conv=conv_id, parent=call_sid, n=attempt,
                         sig=link_token(tid, conv_id, call_sid, attempt, provider=prov))
        screen = f" url={quoteattr(url)} method=\"POST\""
    secs = max(5, min(60, int(f["ring_seconds"] or 20)))
    return twiml(say(lead_in, tenant) if lead_in else "",
                 f'<Dial timeout="{secs}" callerId={quoteattr(s["phone_number"] or "")} action={quoteattr(action)} method="POST">'
                 + "".join(f"<Number{screen}>{escape(n)}</Number>" for n in numbers) + "</Dial>")


def transfer(tenant, conv, call_sid, to, no_answer_s=None, text="Please hold."):
    """Swap the live call's TwiML for the first ring of the plan. -> True if the provider accepted it. (no_answer_s: the
    forwarding rule's ring time, kept for older callers; the business's ring plan now sets it.)"""
    plan = ring_plan(tenant, to)
    if not plan or not transfers.allowed(tenant):      # app/transfers.py: off for this business or for everyone
        return False
    db.calls.update_one({"call_sid": call_sid, "tenant_id": tenant["_id"]},
                        {"$set": {"ring_plan": plan, "dial_accepted": None}})
    return _api(f"/Calls/{call_sid}.json", {"Twiml": dial_twiml(tenant, conv["_id"], call_sid, plan, 0, text)},
                provider=provider_for(tenant)) is not None


def resume_twiml(tenant, conv_id, call_sid, caller):
    """Nobody on the team could take it: reconnect the caller to the assistant, on the same conversation."""
    prov = provider_for(tenant)
    stream = public_url(f"{webhook_prefix(prov)}/stream/{tenant['_id']}").replace("https://", "wss://").replace("http://", "ws://")
    params = {"token": stream_token(tenant["_id"], call_sid, provider=prov), "from": caller or "", "conv": conv_id,
              "resume": "no_answer"}
    return twiml("<Connect><Stream url=" + quoteattr(stream) + ">"
                 + "".join(f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in params.items())
                 + "</Stream></Connect>", "<Hangup/>")


def bridge(tenant, conv, team_number, customer_number):
    """Callback bridge: ring the team; when they answer, dial the customer. -> True if the call started."""
    if not transfers.allowed(tenant):
        return False
    s = settings(tenant)
    lead = (conv.get("state") or {}).get("lead") or {}
    who = lead.get("name") or "a customer"
    body = twiml(say(f"Website call back for {who}. Connecting you now.", tenant),
                 f'<Dial timeout="30" callerId={quoteattr(s["phone_number"])}><Number>{escape(customer_number)}</Number></Dial>')
    res = _api("/Calls.json", {"To": team_number, "From": s["phone_number"], "Twiml": body,
                               "StatusCallback": status_callback_url(s["provider"])}, provider=s["provider"])
    if not res:
        return False
    db.calls.insert_one({"_id": db.new_id("call"), "tenant_id": tenant["_id"], "conversation_id": conv["_id"],
                         "visitor_id": None, "channel": "phone_bridge", "call_sid": res.get("sid"),
                         "started_at": db.now(), "ended_at": None, "duration_s": 0, "turns": 0, "end_reason": None,
                         "first_message_index": len(conv.get("messages") or []), "lead_id": conv.get("lead_id"),
                         "booking_id": None, "forwarded": True, "to": team_number})
    _log_forward(tenant, conv["_id"], "forward", team_number, "Callback bridge from the website", "callback_bridge")
    return True


def _log_forward(tenant, conv_id, decision, to, reason, how):
    db.forward_events.insert_one({"_id": db.new_id("fw"), "tenant_id": tenant["_id"], "conversation_id": conv_id,
                                  "intent": "human", "decision": decision, "to": to, "reason": reason,
                                  "via": how, "at": db.now(), "executed_at": db.now()})


# ---------- audio: 8 kHz mu-law <-> the pipeline's PCM ----------

def _ulaw_table():
    t = np.zeros(256, dtype=np.int16)
    for i in range(256):
        u = ~i & 0xFF
        mag = ((((u & 0x0F) << 3) + 0x84) << ((u >> 4) & 7)) - 0x84
        t[i] = -mag if u & 0x80 else mag
    return t


ULAW = _ulaw_table()


def ulaw_decode(data):
    return ULAW[np.frombuffer(data, dtype=np.uint8)]


def ulaw_encode(pcm16):
    """G.711 mu-law, bit-exact with audioop.lin2ulaw (14-bit, as Sun's reference code)."""
    x = pcm16.astype(np.int32) >> 2
    sign = (x < 0).astype(np.int32) << 7
    x = np.minimum(np.minimum(np.abs(x), 8159) + 0x21, 8191)  # loudest samples: the top code
    exp = np.clip(np.floor(np.log2(x)).astype(np.int32) - 5, 0, 7)
    mant = (x >> (exp + 1)) & 0x0F
    return (~(sign | (exp << 4) | mant) & 0xFF).astype(np.uint8).tobytes()


def up_8k_to_16k(pcm, prev=0):
    """Linear interpolation (one new sample between each pair). -> (pcm16 at 16 kHz, last sample)."""
    x = pcm.astype(np.float32)
    mids = (np.concatenate([[prev], x[:-1]]) + x) / 2
    return np.stack([mids, x], axis=1).ravel().astype(np.int16), float(x[-1]) if len(x) else prev


def to_8k(samples, sr):
    """Float/int mono audio at any rate -> int16 at 8 kHz (box-filter decimation, interp otherwise)."""
    x = samples.astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr % 8000 == 0 and sr > 8000:
        n = sr // 8000
        x = x[: len(x) // n * n].reshape(-1, n).mean(axis=1)
    elif sr != 8000:
        x = np.interp(np.arange(0, len(x), sr / 8000), np.arange(len(x)), x)
    if np.abs(x).max(initial=0) <= 1.0:
        x = x * 32767
    return np.clip(x, -32768, 32767).astype(np.int16)


@lru_cache(maxsize=256)
def ulaw_for_url(url):
    """/media/... or private audio url (made by the TTS) -> 8 kHz mu-law bytes."""
    path = tts.path_for_url(url)
    samples, sr = sf.read(str(path), dtype="int16")
    return ulaw_encode(to_8k(samples, sr))


# ---------- the phone call ----------

class PhoneCall(live.Call):
    """The browser call's turn-taking, brain and TTS, speaking Twilio Media Streams instead."""

    def __init__(self, ws, tenant, conv, stream_sid, call_sid, max_s, opening=None):
        super().__init__(ws, tenant, conv)
        self.stream_sid, self.call_sid, self.max_s = stream_sid, call_sid, max_s
        self.prev, self.channel = 0.0, "phone"
        self.opening = opening          # None: the usual greeting; "missed": sorry we missed you; "no_answer": back from ringing

    async def greet(self):
        if not self.opening:
            return await super().greet()
        if self.opening == "no_answer":   # the brain says it and starts taking details (saved by the brain)
            from ..brain import forwarding
            from ..brain.respond import resume_after_no_answer
            promise = await run_in_threadpool(forwarding.callback_promise, self.tenant, None, flow(self.tenant))
            text = await run_in_threadpool(resume_after_no_answer, self.tenant, self.conv, promise)
        else:
            fields = await run_in_threadpool(audio_cache._fields, self.tenant)
            biz = fields.get("business_name") or self.tenant.get("name") or "us"
            text = (flow(self.tenant)["missed_greeting"] or MISSED_GREETING).replace("{business_name}", biz)
            self.conv.setdefault("messages", []).append({"role": "agent", "text": text, "path": "greeting", "at": db.now()})
        await self.send({"type": "agent", "text": text, "path": "greeting", "actions": []})
        parts = [x for x in tts._SENTENCE.split(text) if x.strip()]
        for i, sentence in enumerate(parts):
            await self.play(await self.audio_url(sentence), None, last=i == len(parts) - 1)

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
            for i in range(0, len(data), CHUNK):
                await self._twilio({"event": "media", "streamSid": self.stream_sid,
                                    "media": {"payload": base64.b64encode(data[i:i + CHUNK]).decode()}})
            await self._twilio({"event": "mark", "streamSid": self.stream_sid, "mark": {"name": msg["id"]}})
        elif kind == "stop_audio":
            await self._twilio({"event": "clear", "streamSid": self.stream_sid})
        elif kind in ("end", "busy"):
            self.finish(msg.get("reason") or "hangup")  # closing the stream runs the TwiML's <Hangup/>

    async def receiver(self):
        # self.segmenter, like the browser call: handle() checks it to hear a caller who carries on after a pause
        segmenter = self.segmenter = live.Segmenter(live.SileroStream(live._silero_session()) if live._silero_session()
                                                    else live.EnergyStream())
        try:
            while not self.done.is_set():
                text = await self.ws.receive_text()
                if len(text) > MAX_WS_TEXT:
                    continue
                try:
                    m = json.loads(text)
                except (ValueError, TypeError, RecursionError):
                    continue
                if not isinstance(m, dict):
                    continue
                ev = m.get("event")
                if ev == "media" and (m.get("media") or {}).get("track", "inbound") == "inbound":
                    try:
                        raw = base64.b64decode((m["media"].get("payload") or "")[:MAX_WS_TEXT])
                    except ValueError:
                        continue
                    if raw:
                        pcm, self.prev = up_8k_to_16k(ulaw_decode(raw), self.prev)
                        await self.on_audio(segmenter, pcm.tobytes())
                elif ev == "mark":
                    self.played(str((m.get("mark") or {}).get("name")))
                elif ev == "stop":
                    return self.finish("hangup")
        except (WebSocketDisconnect, RuntimeError):
            self.finish("disconnect")

    async def forward(self, action, turn):
        """Real transfer: the brain's line plays, then Twilio rings the team (the ring plan, then back to the assistant
        or voicemail). Once the team has been tried on this call, a second request becomes a call back instead."""
        to = handover.dial_number(action.get("to"), self.tenant.get("region") or "uk")
        await self.wait_played()
        tried = (self.conv.get("state") or {}).get("rang_team")
        ok = bool(to) and not tried and await run_in_threadpool(transfer, self.tenant, self.conv, self.call_sid, to,
                                                                action.get("no_answer_seconds") or 20)
        if ok:
            self.forwarded = True
            await run_in_threadpool(_mark_forward, self.tenant, self.conv, to)
            self.speaking_turn = False
            return self.finish("forwarded")
        await super().forward(action, turn)  # couldn't dial: take a message as before


def _mark_forward(tenant, conv, to):
    via = "signalwire_dial" if provider_for(tenant) == "signalwire" else "twilio_dial"
    latest = db.forward_events.find_one({"tenant_id": tenant["_id"], "conversation_id": conv["_id"]},
                                        sort=[("at", -1)])
    result = {"executed_at": db.now(), "via": via, "to": to}
    if latest:
        db.forward_events.update_one({"_id": latest["_id"]}, {"$set": result})
    else:
        _log_forward(tenant, conv["_id"], "forward", to, "Transfer", via)
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"outcome": "forwarded", "updated_at": db.now()}})


def _tenant_for_number(number):
    return db.tenants.find_one({"telephony.phone_number": number, "telephony.enabled": True})


def _limits(tenant):
    """-> None if a call can probably start, else why not. A quick check when the call rings; the slot and minutes
    are claimed for real (atomically) when the audio stream connects, in media_stream."""
    if tenant.get("suspended"):
        return "suspended"
    if live._active >= live.CALL_SLOTS or live._by_tenant.get(tenant["_id"], 0) >= security.settings(tenant)["calls_at_once"]:
        return "busy"
    if security.call_minutes_left(tenant) * 60 < security.MIN_CALL_S:
        return "minutes"
    return None


def _resumed(tenant, call_sid, custom):
    """-> (conversation, call id) for a call coming back from ringing the team, or None. The conversation must be
    the one this very call (call_sid, inside the signed stream token) was on."""
    doc = db.calls.find_one({"tenant_id": tenant["_id"], "call_sid": call_sid, "conversation_id": custom.get("conv")})
    conv = doc and db.conversations.find_one({"_id": doc["conversation_id"], "tenant_id": tenant["_id"]})
    return (conv, doc["_id"], doc.get("started_at") or db.now()) if conv else None


def _phone_conversation(tenant, caller):
    from ..brain.respond import _phone_key, business_contacts, new_conversation, valid_phone
    conv = new_conversation(tenant, "phone", f"tel:{caller}"[:100])
    region = tenant.get("region") or "uk"
    # caller id from the business's own country is kept the way it's dialled there; any other stays international
    # ("+44 7700 900123" ringing a US business is never "07700 900123", which isn't a number there)
    home = "+1" if region == "us" else "+44"
    national = caller if not caller.startswith(home) else caller[2:] if home == "+1" else "0" + caller[3:]
    ours = caller and _phone_key(national, region) in business_contacts(tenant, region=region)["phones"]
    if caller and valid_phone(national, region) and not ours:   # a call from the business's own line: ask instead
        conv["state"]["lead"]["phone"] = national  # caller id: the brain won't need to ask
    db.conversations.insert_one(conv)
    return conv


# ---------- webhooks ----------

def _req_provider(request):
    return path_provider(request.url.path)


@router.post("/api/twilio/voice")
@router.post("/api/signalwire/voice")
async def voice_webhook(request: Request):
    p = await verified_form(request)
    prov = _req_provider(request)
    to_num = re.sub(r"[\s().-]", "", p.get("To", ""))
    tenant = await run_in_threadpool(_tenant_for_number, p.get("To", ""))
    if not tenant:
        from ..services import phone_admin
        from . import admin_dialer
        if to_num and to_num in await run_in_threadpool(phone_admin._reserved, prov):
            return _xml(await admin_dialer.incoming_webhook(p, prov))
    if not tenant or not ready(tenant) or tenant.get("suspended"):
        return _xml(twiml(say(NOT_IN_SERVICE, tenant), "<Hangup/>"))
    call_sid = p.get("CallSid", "")
    if _limits(tenant):
        conv = await run_in_threadpool(_phone_conversation, tenant, p.get("From", ""))
        return _xml(_with_notice(voicemail(tenant, conv["_id"], BUSY), tenant))
    prefix = webhook_prefix(prov)
    stream = public_url(f"{prefix}/stream/{tenant['_id']}").replace("https://", "wss://").replace("http://", "ws://")
    params = {"token": stream_token(tenant["_id"], call_sid, provider=prov), "from": p.get("From", "")}
    if flow(tenant)["missed_calls"] or p.get("ForwardedFrom"):   # their own line forwarded it: nobody picked up
        params["opening"] = "missed"
    return _xml(_with_notice(twiml(f"<Connect><Stream url={quoteattr(stream)}>"
                                   + "".join(f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in params.items())
                                   + "</Stream></Connect>", "<Hangup/>"), tenant))


def _check_link(p, request, *more):
    """Our own signed callback links: tenant, conversation, and any `more` query values, in order."""
    q = request.query_params
    prov = _req_provider(request)
    tid, conv_id = q.get("tenant", ""), q.get("conv", "")
    if not hmac.compare_digest(q.get("sig", ""), link_token(tid, conv_id, *[q.get(k, "") for k in more], provider=prov)):
        raise HTTPException(403, "Invalid link")
    tenant = db.tenants.find_one({"_id": tid})
    if not tenant:
        raise HTTPException(404, "Not found")
    return tenant, conv_id


@router.post("/api/twilio/dial-status")
@router.post("/api/signalwire/dial-status")
async def dial_status(request: Request):
    """<Dial action>: answered (and accepted, with call screening) -> hang up after. Otherwise the next ring of the
    plan ("Still trying to reach someone for you"); when it's done, back to the assistant for a call back, or voicemail."""
    p = await verified_form(request)
    attempt = request.query_params.get("n")
    tenant, conv_id = _check_link(p, request, "n") if attempt is not None else _check_link(p, request)
    n = int(attempt or 0)
    status, call_sid = p.get("DialCallStatus", ""), p.get("CallSid", "")
    f = flow(tenant)
    doc = db.calls.find_one({"tenant_id": tenant["_id"], "call_sid": call_sid}) or {}
    answered = status in ("completed", "answered") and (not f["screening"] or attempt is None or doc.get("dial_accepted") == n)
    latest = db.forward_events.find_one({"tenant_id": tenant["_id"], "conversation_id": conv_id}, sort=[("at", -1)])
    if latest:
        db.forward_events.update_one({"_id": latest["_id"]}, {"$set": {
            "dial_status": status if answered or status != "completed" else "not accepted", "attempts": n + 1,
            "decision": "forward" if answered else "message"}})
    db.calls.update_one({"tenant_id": tenant["_id"], "call_sid": call_sid},
                        {"$set": {"forwarded": answered, "dial_status": status, "dial_attempts": n + 1}})
    if answered:
        return _xml(twiml("<Hangup/>"))
    plan = doc.get("ring_plan") or []
    if plan and n + 1 < attempts(tenant, plan):
        new_round = f["ring_mode"] == "all_at_once" or (n + 1) % len(plan) == 0
        return _xml(dial_twiml(tenant, conv_id, call_sid, plan, n + 1, STILL_TRYING if new_round else NEXT_PERSON))
    db.conversations.update_one({"_id": conv_id, "tenant_id": tenant["_id"]},
                                {"$set": {"outcome": "message", "state.rang_team": True}})
    if f["fallback"] == "ai_callback" and doc and not _limits(tenant):
        return _xml(resume_twiml(tenant, conv_id, call_sid, doc.get("from") or p.get("From", "")))
    return _xml(voicemail(tenant, conv_id, NO_ANSWER))


@router.post("/api/twilio/whisper")
@router.post("/api/signalwire/whisper")
async def whisper(request: Request):
    """Call screening, heard by the team member who picked up: who it is and "press 1 to take the call". Without
    a 1 (their voicemail answered, or they're busy) the leg hangs up and the next number is tried."""
    p = await verified_form(request)
    prov = _req_provider(request)
    tenant, conv_id = _check_link(p, request, "parent", "n")
    conv = db.conversations.find_one({"_id": conv_id, "tenant_id": tenant["_id"]}) or {}
    q = request.query_params
    accept = public_url(f"{webhook_prefix(prov)}/whisper-accept", tenant=tenant["_id"], conv=conv_id, parent=q.get("parent"),
                        n=q.get("n"), sig=link_token(tenant["_id"], conv_id, q.get("parent"), q.get("n"), provider=prov))
    summary = phone.whisper_summary(conv).rstrip(".")
    return _xml(twiml(f'<Gather numDigits="1" timeout="8" action={quoteattr(accept)} method="POST">',
                      say(f"A caller from your assistant is waiting. {summary}. Press 1 to take the call.", tenant),
                      "</Gather>", say("No problem, I'll try someone else.", tenant), "<Hangup/>"))


@router.post("/api/twilio/whisper-accept")
@router.post("/api/signalwire/whisper-accept")
async def whisper_accept(request: Request):
    """1 = take the call: noted on the call (dial-status checks it), and the empty reply connects them."""
    p = await verified_form(request)
    tenant, conv_id = _check_link(p, request, "parent", "n")
    q = request.query_params
    if p.get("Digits") == "1":
        db.calls.update_one({"tenant_id": tenant["_id"], "call_sid": q.get("parent")},
                            {"$set": {"dial_accepted": int(q.get("n") or 0), "accepted_by": p.get("To") or p.get("Called")}})
        return _xml(twiml(say("Connecting you now.", tenant)))
    return _xml(twiml(say("No problem, I'll try someone else.", tenant), "<Hangup/>"))


def _valid_recording_url(url, prov):
    if prov == "signalwire":
        space = signalwire_creds().get("space_url")
        return bool(space and url.startswith(f"https://{space}/"))
    return url.startswith("https://api.twilio.com/")


@router.post("/api/twilio/recording")
@router.post("/api/signalwire/recording")
async def recording(request: Request):
    """<Record action>: the voicemail goes to the owner (link to the recording) and the transcript."""
    p = await verified_form(request)
    prov = _req_provider(request)
    tenant, conv_id = _check_link(p, request)
    url, secs = p.get("RecordingUrl", ""), p.get("RecordingDuration", "0")
    if _valid_recording_url(url, prov):
        rec_url = url if url.endswith((".mp3", ".wav")) else f"{url}.mp3"
        label = "SignalWire" if prov == "signalwire" else "Twilio"
        text = f"[Voicemail, {secs} s] {rec_url}"
        db.conversations.update_one({"_id": conv_id, "tenant_id": tenant["_id"]}, {
            "$push": {"messages": {"role": "user", "text": text, "path": "voicemail", "at": db.now()}},
            "$set": {"outcome": "message", "updated_at": db.now()}})
        fields = audio_cache._fields(tenant)
        from .. import email_template
        subj = f"Voicemail from {p.get('From') or 'a caller'} ({secs} s)"
        text = f"Listen: {rec_url} (sign in to {label})\n\nConversation: {handover.conversation_link(conv_id)}"
        notify.send(tenant, "email", fields.get("email"), subj, text, html=email_template.render(subj, text, label="Voicemail"))
    return _xml(twiml(say(VOICEMAIL_THANKS, tenant), "<Hangup/>"))


@router.post("/api/twilio/status")
@router.post("/api/signalwire/status")
async def call_status(request: Request):
    """Status callback for every call: keeps the Calls page's duration and end state right."""
    p = await verified_form(request)
    status = p.get("CallStatus", "")
    if status in ("completed", "busy", "no-answer", "failed", "canceled"):
        from . import admin_dialer
        await admin_dialer.on_provider_status(p.get("CallSid", ""), status)
        doc = db.calls.find_one({"call_sid": p.get("CallSid")}, {"started_at": 1, "ended_at": 1})
        if doc and not doc.get("ended_at"):
            dur = int(p.get("CallDuration") or 0)
            db.calls.update_one({"_id": doc["_id"]}, {"$set": {"ended_at": db.now(), "duration_s": dur,
                                                               "end_reason": "hangup" if status == "completed" else status}})
    return _xml(twiml())


# ---------- media stream ----------

async def _start_event(ws):
    """Provider sends "connected" then "start"; anything else first (or nothing for 10 s) ends it."""
    for _ in range(3):
        m = json.loads((await asyncio.wait_for(ws.receive_text(), 10))[:MAX_WS_TEXT])
        if m.get("event") == "start":
            return m.get("start") or {}
    return None


def _ws_provider(ws):
    path = getattr(getattr(ws, "url", None), "path", "") or ""
    return path_provider(path)


@router.websocket("/api/twilio/stream/{tenant_id}")
@router.websocket("/api/signalwire/stream/{tenant_id}")
async def media_stream(ws: WebSocket, tenant_id: str):
    await ws.accept()
    prov = _ws_provider(ws)
    try:
        start = await _start_event(ws) if configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None
    custom = (start or {}).get("customParameters") or {}
    call_sid, stream_sid = (start or {}).get("callSid", ""), (start or {}).get("streamSid", "")
    tenant = start and check_stream_token(tenant_id, call_sid, custom.get("token"), provider=prov) and \
        await run_in_threadpool(db.tenants.find_one, {"_id": tenant_id})
    if not tenant or not ready(tenant) or tenant.get("suspended") or live._active >= live.CALL_SLOTS:
        return await ws.close(code=4403)
    live._active += 1                    # taken with no await since the check above
    lease = db.new_id("lease")
    try:
        max_s, error = await run_in_threadpool(live.claim_call, tenant, lease, "", ws.url.path)
    except Exception:
        traceback.print_exc()
        max_s, error = 0, "busy"
    if error:
        live._active -= 1
        return await ws.close(code=4403)
    live._by_tenant[tenant_id] = live._by_tenant.get(tenant_id, 0) + 1
    started_at, call, call_id, resumed, first_started = db.now(), None, None, None, None
    try:
        resumed = await run_in_threadpool(_resumed, tenant, call_sid, custom) if custom.get("resume") else None
        if resumed:                       # back from ringing the team: same conversation, same entry on the Calls page
            conv, call_id, first_started = resumed
            db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": None, "end_reason": None}})
        else:
            conv = await run_in_threadpool(_phone_conversation, tenant, custom.get("from", ""))
            call_id = await run_in_threadpool(live._start_call_doc, conv, conv["visitor_id"], started_at)
            db.calls.update_one({"_id": call_id}, {"$set": {"channel": "phone", "call_sid": call_sid,
                                                            "from": custom.get("from") or None}})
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
        for t in tasks:
            t.cancel()
    finally:
        live._active -= 1
        live._by_tenant[tenant_id] = max(0, live._by_tenant.get(tenant_id, 1) - 1)
        await run_in_threadpool(security.release_call, tenant_id, lease)
        security.add_call_seconds(tenant_id, (db.now() - started_at).total_seconds())
        if call:   # a resumed call is logged from when it first rang (minutes above count only this part)
            if call.recorder:
                call.recorder.finish()      # saved after the call, in the background
            await run_in_threadpool(live._log_call, call_id, call, first_started if resumed else started_at)
        elif call_id:
            db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": db.now(), "end_reason": "error"}})
        try:
            await ws.close()
        except Exception:
            pass
