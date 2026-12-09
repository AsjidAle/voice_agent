"""Outbound and inbound calls in Platform Admin via Twilio or SignalWire.

Outbound:
- browser: dials `to_number` from `from_number`; when answered, streams audio via `<Connect><Stream>` to/from the
  admin's browser WebSocket (16 kHz mono PCM16 <-> 8 kHz mu-law).
- phone: dials `my_number` from `from_number`; when the admin picks up, `<Dial callerId={from_number}>` connects
  them to `to_number`.

Inbound ("Kept for us" numbers):
- When a number marked "Kept for us" receives a call, `incoming_webhook` rings every open Platform Admin browser
  via `/api/platform/telephony/inbox/ws` and puts the caller on a brief hold. Clicking Answer redirects the caller's
  live leg into `<Connect><Stream>` and bridges two-way audio to the admin's browser.
"""
import asyncio
import base64
import hmac
import json
import re
import secrets
import time
import traceback
from xml.sax.saxutils import escape, quoteattr

import numpy as np
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from .. import db
from ..api.base import ApiError, NotFound
from ..services.common import audit
from . import twilio

router = APIRouter()

_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
_ENDED = ("completed", "busy", "no-answer", "failed", "canceled", "ended")
_HISTORY_MAX = 25
_INBOX_TOKEN_S = 3600
_calls = {}
_by_sid = {}
_history = []
_inbox_clients = {}   # ws -> admin email
_inbox_tokens = {}    # token -> (email, expires_at)


class AdminCall:
    def __init__(self, call_id, provider, from_number, to_number, mode, my_number, admin, direction="outbound"):
        self.id = call_id
        self.provider = provider
        self.direction = direction
        self.from_number = from_number
        self.to_number = to_number
        self.mode = mode
        self.my_number = my_number
        self.admin_email = (admin or {}).get("email") or ""
        self.ws_token = secrets.token_urlsafe(24)
        self.call_sid = ""
        self.stream_sid = ""
        self.status = "initiating"
        self.created_at = time.time()
        self.ended_at = None
        self.ws_browser = None
        self.ws_provider = None
        self.lock = asyncio.Lock()
        self.closed = asyncio.Event()

    def summary(self):
        return {
            "id": self.id,
            "direction": self.direction,
            "provider": self.provider,
            "from_number": self.from_number,
            "to_number": self.to_number,
            "mode": self.mode,
            "my_number": self.my_number,
            "call_sid": self.call_sid,
            "status": self.status,
            "created_at": self.created_at,
            "ended_at": self.ended_at,
        }


def _clean_e164(raw, label):
    n = re.sub(r"[\s().-]", "", (raw or "").strip())
    if not _E164_RE.fullmatch(n):
        raise ApiError(f"{label}: enter a full E.164 phone number, e.g. +14409043909", 422)
    return n


def _remember(call):
    for i, item in enumerate(_history):
        if item["id"] == call.id:
            _history[i] = call.summary()
            return
    _history.insert(0, call.summary())
    del _history[_HISTORY_MAX:]


def _drop_call(call):
    _calls.pop(call.id, None)
    if call.call_sid and _by_sid.get(call.call_sid) is call:
        _by_sid.pop(call.call_sid, None)


def _connect_stream_twiml(call):
    stream_url = twilio.public_url(
        f"{twilio.webhook_prefix(call.provider)}/admin-call-stream/{call.id}"
    ).replace("https://", "wss://").replace("http://", "ws://")
    token = twilio.stream_token("admin", call.id, provider=call.provider)
    return twilio.twiml(
        f"<Connect><Stream url={quoteattr(stream_url)}>"
        f"<Parameter name=\"token\" value={quoteattr(token)}/>"
        f"</Stream></Connect>",
        "<Hangup/>",
    )


async def _notify_browser(call, payload):
    ws = call.ws_browser
    if ws is None:
        return
    try:
        await ws.send_text(json.dumps(payload))
    except Exception:
        pass


async def _broadcast_inbox(payload):
    msg = json.dumps(payload)
    for ws in list(_inbox_clients):
        try:
            await ws.send_text(msg)
        except Exception:
            _inbox_clients.pop(ws, None)


def _hangup_provider(call):
    if call.call_sid and call.status not in _ENDED:
        twilio._api(f"/Calls/{call.call_sid}.json", {"Status": "completed"}, provider=call.provider)


# ---------- Inbox (real-time incoming call alerts for Kept-for-us numbers) ----------

def mint_inbox_token(admin):
    now = time.time()
    for k in [k for k, (_e, exp) in _inbox_tokens.items() if exp < now]:
        _inbox_tokens.pop(k, None)
    tok = secrets.token_urlsafe(24)
    _inbox_tokens[tok] = ((admin or {}).get("email") or "admin", now + _INBOX_TOKEN_S)
    ringing = [c.summary() for c in _calls.values() if c.direction == "inbound" and c.status == "ringing" and not c.closed.is_set()]
    return {"token": tok, "ringing": ringing, "history": list_history()}


@router.websocket("/api/platform/telephony/inbox/ws")
async def admin_inbox_ws(ws: WebSocket):
    await ws.accept()
    tok = ws.query_params.get("token", "")
    info = _inbox_tokens.get(tok)
    if not info or info[1] < time.time():
        _inbox_tokens.pop(tok, None)
        return await ws.close(code=4403)
    _inbox_clients[ws] = info[0]
    ringing = [c.summary() for c in _calls.values() if c.direction == "inbound" and c.status == "ringing" and not c.closed.is_set()]
    try:
        await ws.send_text(json.dumps({"type": "snapshot", "ringing": ringing}))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text('{"type":"pong"}')
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        _inbox_clients.pop(ws, None)


async def incoming_webhook(p, prov):
    """Handle an inbound call to a 'Kept for us' number: ring Platform Admin browsers if online."""
    from_num = (p.get("From") or "Unknown").strip()
    to_num = re.sub(r"[\s().-]", "", p.get("To") or "")
    call_sid = (p.get("CallSid") or "").strip()
    if not _inbox_clients:
        return twilio.twiml(
            twilio.say("Sorry, nobody is available to take your call right now. Please try again later."),
            "<Hangup/>",
        )
    cid = db.new_id("ac")
    call = AdminCall(cid, prov, from_num, to_num, "browser", "", None, direction="inbound")
    call.call_sid = call_sid
    call.status = "ringing"
    _calls[cid] = call
    if call_sid:
        _by_sid[call_sid] = call
    _remember(call)
    await _broadcast_inbox({"type": "incoming_call", "call": call.summary()})
    return twilio.twiml(
        twilio.say("Connecting you now, please hold."),
        '<Pause length="25"/>',
        twilio.say("Sorry, nobody could answer right now. Please try again later."),
        "<Hangup/>",
    )


def answer_inbound(call_id, admin):
    call = _calls.get(call_id)
    if not call or call.direction != "inbound" or call.closed.is_set() or call.status in _ENDED:
        raise NotFound("That incoming call is no longer ringing")
    res = twilio._api(
        f"/Calls/{call.call_sid}.json",
        {"Twiml": _connect_stream_twiml(call)},
        provider=call.provider,
    )
    if not res:
        raise ApiError("Couldn't connect that incoming call right now", 502)
    call.status = "connected"
    call.admin_email = (admin or {}).get("email") or call.admin_email
    _remember(call)
    audit(admin, "phone.inbound_answer", call.from_number, {"to": call.to_number, "provider": call.provider, "id": call.id})
    return {**call.summary(), "ws_token": call.ws_token}


async def on_provider_status(call_sid, status):
    call = _by_sid.get(call_sid)
    if not call:
        return
    st = (status or "").strip().lower()
    if st in _ENDED:
        call.status = st
        call.ended_at = call.ended_at or time.time()
        call.closed.set()
        _remember(call)
        _drop_call(call)
        await _notify_browser(call, {"type": "status", "status": st})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": st})


# ---------- Outbound & shared call controls ----------

def start_call(from_number, to_number, mode, my_number, admin):
    if not twilio.configured():
        raise ApiError("Connect Twilio or SignalWire first before making calls", 409)
    if mode not in ("browser", "phone"):
        raise ApiError("Choose either browser or phone call mode", 422)
    from_e164 = _clean_e164(from_number, "From number")
    to_e164 = _clean_e164(to_number, "To number")
    my_e164 = _clean_e164(my_number, "Your phone number") if mode == "phone" else ""
    if mode == "phone" and my_e164 == to_e164:
        raise ApiError("Your phone number and destination number cannot be the same", 422)

    prov = twilio.active_provider()
    cid = db.new_id("ac")
    call = AdminCall(cid, prov, from_e164, to_e164, mode, my_e164, admin, direction="outbound")
    _calls[cid] = call

    prefix = twilio.webhook_prefix(prov)
    sig = twilio.link_token("admin", cid, provider=prov)
    answer_path = f"{prefix}/admin-call-answer" if mode == "browser" else f"{prefix}/admin-bridge-answer"
    answer_url = twilio.public_url(answer_path, id=cid, sig=sig)
    status_url = twilio.public_url(f"{prefix}/admin-call-status", id=cid, sig=sig)

    res, api_err = twilio._api_result("/Calls.json", {
        "To": to_e164 if mode == "browser" else my_e164,
        "From": from_e164,
        "Url": answer_url,
        "Method": "POST",
        "StatusCallback": status_url,
        "StatusCallbackMethod": "POST",
        "StatusCallbackEvent": "completed",
        "TimeLimit": 3600,
    }, provider=prov)
    if not res or not res.get("sid"):
        _drop_call(call)
        call.status = "failed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        hint = " (If calling an international number like +92, make sure International Services / Geographic Permissions are enabled on your account.)" if not to_e164.startswith("+1") else ""
        raise ApiError(
            (api_err or "The telephony provider couldn't place that call.") + hint,
            502,
        )

    call.call_sid = res["sid"]
    _by_sid[call.call_sid] = call
    call.status = "ringing"
    _remember(call)
    audit(admin, "phone.outbound_call", to_e164, {"from": from_e164, "mode": mode, "provider": prov, "id": cid})
    return {**call.summary(), "ws_token": call.ws_token}


def get_call(call_id):
    call = _calls.get(call_id)
    if call:
        return call.summary()
    for item in _history:
        if item["id"] == call_id:
            return item
    raise NotFound("Call not found")


def list_history():
    return list(_history)


async def hangup_call_async(call_id, admin=None):
    call = _calls.get(call_id)
    if not call:
        for item in _history:
            if item["id"] == call_id:
                return item
        raise NotFound("Call not found")
    await run_in_threadpool(_hangup_provider, call)
    if call.status not in _ENDED:
        call.status = "ended"
    call.ended_at = call.ended_at or time.time()
    call.closed.set()
    _remember(call)
    _drop_call(call)
    await _notify_browser(call, {"type": "status", "status": call.status})
    await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


def hangup_call(call_id, admin=None):
    call = _calls.get(call_id)
    if not call:
        for item in _history:
            if item["id"] == call_id:
                return item
        raise NotFound("Call not found")
    _hangup_provider(call)
    if call.status not in _ENDED:
        call.status = "ended"
    call.ended_at = call.ended_at or time.time()
    call.closed.set()
    _remember(call)
    _drop_call(call)
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


def _check_admin_link(request):
    q = request.query_params
    prov = twilio._req_provider(request)
    cid = q.get("id", "")
    want = twilio.link_token("admin", cid, provider=prov)
    if not cid or not hmac.compare_digest(q.get("sig", ""), want):
        raise HTTPException(403, "Invalid link")
    return _calls.get(cid), cid, prov


# ---------- Provider webhooks ----------

@router.post("/api/twilio/admin-call-answer")
@router.post("/api/signalwire/admin-call-answer")
async def admin_call_answer(request: Request):
    """Browser mode: remote party answered; connect their audio stream to the admin's browser WS."""
    await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if not call or call.closed.is_set():
        return twilio._xml(twilio.twiml("<Hangup/>"))
    call.status = "connected"
    _remember(call)
    await _notify_browser(call, {"type": "status", "status": "connected"})
    return twilio._xml(_connect_stream_twiml(call))


@router.post("/api/twilio/admin-bridge-answer")
@router.post("/api/signalwire/admin-bridge-answer")
async def admin_bridge_answer(request: Request):
    """Phone mode: admin picked up their phone; dial the destination using `from_number` as callerId."""
    await twilio.verified_form(request)
    call, cid, prov = _check_admin_link(request)
    if not call or call.closed.is_set():
        return twilio._xml(twilio.twiml("<Hangup/>"))
    call.status = "dialing_callee"
    _remember(call)
    done_url = twilio.public_url(
        f"{twilio.webhook_prefix(prov)}/admin-bridge-done",
        id=cid,
        sig=twilio.link_token("admin", cid, provider=prov),
    )
    return twilio._xml(twilio.twiml(
        twilio.say("Connecting your call now."),
        f'<Dial callerId={quoteattr(call.from_number)} timeout="30" action={quoteattr(done_url)} method="POST">'
        f"<Number>{escape(call.to_number)}</Number></Dial>",
        "<Hangup/>",
    ))


@router.post("/api/twilio/admin-bridge-done")
@router.post("/api/signalwire/admin-bridge-done")
async def admin_bridge_done(request: Request):
    p = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        ds = (p.get("DialCallStatus") or "").strip().lower()
        call.status = ds if ds in _ENDED else "completed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        _drop_call(call)
    return twilio._xml(twilio.twiml("<Hangup/>"))


@router.post("/api/twilio/admin-call-status")
@router.post("/api/signalwire/admin-call-status")
async def admin_call_status(request: Request):
    p = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        st = (p.get("CallStatus") or "").strip().lower()
        if st in _ENDED:
            call.status = st
            call.ended_at = call.ended_at or time.time()
            call.closed.set()
            _remember(call)
            _drop_call(call)
            await _notify_browser(call, {"type": "status", "status": st})
            await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": st})
    return twilio._xml(twilio.twiml())


# ---------- Media stream & browser WebSockets ----------

@router.websocket("/api/twilio/admin-call-stream/{call_id}")
@router.websocket("/api/signalwire/admin-call-stream/{call_id}")
async def admin_call_stream(ws: WebSocket, call_id: str):
    """Provider media stream (8 kHz mu-law) relayed to/from the admin's browser WebSocket (16 kHz PCM16)."""
    await ws.accept()
    prov = twilio._ws_provider(ws)
    try:
        start = await twilio._start_event(ws) if twilio.configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None
    custom = (start or {}).get("customParameters") or {}
    call = _calls.get(call_id)
    if not start or not call or call.closed.is_set() or not twilio.check_stream_token("admin", call_id, custom.get("token"), provider=prov):
        return await ws.close(code=4403)
    call.stream_sid = start.get("streamSid", "")
    call.ws_provider = ws
    if call.status != "connected":
        call.status = "connected"
        _remember(call)
        await _notify_browser(call, {"type": "status", "status": "connected"})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": "connected"})
    prev = 0.0
    try:
        while not call.closed.is_set():
            text = await ws.receive_text()
            if len(text) > twilio.MAX_WS_TEXT:
                continue
            try:
                m = json.loads(text)
            except (ValueError, TypeError, RecursionError):
                continue
            ev = m.get("event") if isinstance(m, dict) else None
            if ev == "media" and (m.get("media") or {}).get("track", "inbound") == "inbound":
                try:
                    raw = base64.b64decode((m["media"].get("payload") or "")[:twilio.MAX_WS_TEXT])
                except ValueError:
                    continue
                if raw and call.ws_browser is not None:
                    pcm, prev = twilio.up_8k_to_16k(twilio.ulaw_decode(raw), prev)
                    try:
                        await call.ws_browser.send_bytes(pcm.tobytes())
                    except Exception:
                        pass
            elif ev == "stop":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_provider is ws:
            call.ws_provider = None
        if call.status not in _ENDED:
            call.status = "completed"
        call.ended_at = call.ended_at or time.time()
        call.closed.set()
        _remember(call)
        _drop_call(call)
        await _notify_browser(call, {"type": "status", "status": call.status})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
        try:
            await ws.close()
        except Exception:
            pass


@router.websocket("/api/platform/telephony/call/{call_id}/ws")
async def admin_browser_ws(ws: WebSocket, call_id: str):
    """Admin browser WebSocket: sends 16 kHz PCM16 mic frames, receives 16 kHz PCM16 callee audio + JSON status."""
    await ws.accept()
    call = _calls.get(call_id)
    token = ws.query_params.get("token", "")
    if not call or call.closed.is_set() or not token or not hmac.compare_digest(token, call.ws_token):
        return await ws.close(code=4403)
    call.ws_browser = ws
    await _notify_browser(call, {"type": "status", "status": call.status})
    try:
        while not call.closed.is_set():
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            data = msg.get("bytes")
            if data and call.ws_provider is not None and call.stream_sid:
                pcm = np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2")
                half = pcm[: len(pcm) // 2 * 2].astype(np.int32).reshape(-1, 2).mean(axis=1).astype(np.int16)
                payload = base64.b64encode(twilio.ulaw_encode(half)).decode() if len(half) else ""
                if payload:
                    try:
                        async with call.lock:
                            await call.ws_provider.send_text(json.dumps({
                                "event": "media",
                                "streamSid": call.stream_sid,
                                "media": {"payload": payload},
                            }))
                    except Exception:
                        break
            elif msg.get("text"):
                try:
                    evt = json.loads(msg["text"])
                except (ValueError, TypeError):
                    evt = {}
                if isinstance(evt, dict) and evt.get("type") == "hangup":
                    await run_in_threadpool(_hangup_provider, call)
                    call.status = "ended"
                    call.ended_at = call.ended_at or time.time()
                    call.closed.set()
                    break
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_browser is ws:
            call.ws_browser = None
        if not call.closed.is_set():
            await run_in_threadpool(_hangup_provider, call)
            if call.status not in _ENDED:
                call.status = "ended"
            call.ended_at = call.ended_at or time.time()
            call.closed.set()
            _remember(call)
            _drop_call(call)
            await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
        try:
            await ws.close()
        except Exception:
            pass
