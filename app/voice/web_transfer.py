"""A website call put through to a person on the team's own phone, while the visitor stays on the website.

When the assistant says "forward" on a browser call (app/voice/call.py) and the business has a phone number here
(twilio.ready), the visitor is put on hold and the team is rung with the business's ring plan (app/voice/twilio.py:
the forwarding rule's number, then the backups; one at a time or all together; the rounds and ring time set on the
Phone number page). Whoever picks up hears who is waiting and presses 1 (call screening, when it's on); then their
phone and the visitor's browser are joined, live, through a Twilio media stream:

    browser mic (16 kHz PCM, the call's WebSocket) -> 8 kHz mu-law -> Twilio -> the team member's phone
    the team member's phone -> Twilio (8 kHz mu-law) -> 16 kHz PCM -> binary frames on the call's WebSocket

Nobody picks up: the assistant comes back on the same call, promises a call back and takes the details.

The browser's call lives in this process, so the bridge is kept in memory (`_bridges`); Twilio's webhooks and media
stream for the team's leg find it by id. Every webhook is checked twice: Twilio's signature, and our own signature
over (business, bridge) in the query string.
"""
import asyncio
import base64
import hmac
import json
import time
import traceback
from xml.sax.saxutils import quoteattr

import numpy as np
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from .. import db
from . import phone, twilio

router = APIRouter()
_bridges = {}                 # bridge id -> Bridge
ANSWER_S = 25                 # after the ring time: picking up, hearing who it is, pressing 1
STREAM_S = 12                 # from "press 1" to the audio being joined
GONE = "The caller is no longer waiting. Goodbye."
TAKEN = "Someone else has taken this call. Goodbye."
ENDED = ("completed", "busy", "no-answer", "failed", "canceled")


class Bridge:
    def __init__(self, call):
        self.id = db.new_id("wt")
        self.call, self.tenant = call, call.tenant
        self.legs = {}                    # the team's call sid -> "ringing" | "answered" | "ended"
        self.accepted = None              # the sid that took the call
        self.stream, self.stream_sid = None, None
        self.lock = asyncio.Lock()
        self.changed = asyncio.Event()
        self.closed = asyncio.Event()

    def mark(self, sid, state):
        if state == "ended" or self.legs.get(sid) != "ended":
            self.legs[sid] = state
        if state == "ended" and sid == self.accepted:
            self.closed.set()
        self.changed.set()

    async def from_browser(self, data):
        """The visitor's microphone -> the team member's phone."""
        if self.stream is None or self.closed.is_set():
            return
        pcm = np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2")
        half = pcm[: len(pcm) // 2 * 2].astype(np.int32).reshape(-1, 2).mean(axis=1).astype(np.int16)      # 16 kHz -> 8 kHz
        payload = base64.b64encode(twilio.ulaw_encode(half)).decode() if len(half) else ""
        if not payload:
            return
        try:
            async with self.lock:
                await self.stream.send_text(json.dumps({"event": "media", "streamSid": self.stream_sid,
                                                        "media": {"payload": payload}}))
        except Exception:
            self.closed.set()


def _hang_up(bridge, sid):
    """Stop a team phone ringing, or end its call. Once: Twilio's own "it ended" may come later or not at all."""
    if bridge.legs.get(sid) == "ended":
        return
    bridge.legs[sid] = "ended"
    twilio._api(f"/Calls/{sid}.json", {"Status": "completed"}, provider=twilio.provider_for(bridge.tenant))


def _dial(bridge, number, attempt, seconds):
    tid = bridge.tenant["_id"]
    prov = twilio.provider_for(bridge.tenant)     # the provider that owns the business's number rings the team
    prefix = twilio.webhook_prefix(prov)
    answer = twilio.public_url(f"{prefix}/web-answer", tenant=tid, b=bridge.id, n=attempt,
                               sig=twilio.link_token(tid, bridge.id, attempt, provider=prov))
    status = twilio.public_url(f"{prefix}/web-leg", tenant=tid, b=bridge.id,
                               sig=twilio.link_token(tid, bridge.id, provider=prov))
    res = twilio._api("/Calls.json", {"To": number, "From": twilio.settings(bridge.tenant)["phone_number"], "Url": answer,
                                      "Method": "POST", "Timeout": seconds, "StatusCallback": status,
                                      "StatusCallbackEvent": "completed", "TimeLimit": 3600}, provider=prov)
    return (res or {}).get("sid")


async def ring(call, to):
    """Hold the visitor and ring the team. -> "connected" (they talked; it's over) | "no_answer" | "failed" (nothing
    could be rung: the caller carries on as before) | "hangup" (the visitor left)."""
    tenant = call.tenant
    plan = await run_in_threadpool(twilio.ring_plan, tenant, to)
    if not plan:
        return "failed"
    f = twilio.flow(tenant)
    seconds = max(5, min(60, int(f["ring_seconds"] or 20)))
    bridge = Bridge(call)
    _bridges[bridge.id] = bridge
    call.bridge = bridge
    rung = False
    try:
        await call.send({"type": "hold", "status": "ringing"})
        for attempt in range(twilio.attempts(tenant, plan)):
            if call.done.is_set():
                return "hangup"
            numbers = plan if f["ring_mode"] == "all_at_once" else [plan[attempt % len(plan)]]
            sids = [s for s in await asyncio.gather(*[run_in_threadpool(_dial, bridge, n, attempt, seconds) for n in numbers]) if s]
            if not sids:
                continue
            rung = True
            for s in sids:
                bridge.legs.setdefault(s, "ringing")
            deadline = time.monotonic() + seconds + ANSWER_S
            while (not bridge.accepted and not call.done.is_set() and time.monotonic() < deadline
                   and any(bridge.legs.get(s) != "ended" for s in sids)):
                bridge.changed.clear()
                try:
                    await asyncio.wait_for(bridge.changed.wait(), 1)
                except asyncio.TimeoutError:
                    pass
            for s in sids:                                   # the others stop ringing
                if s != bridge.accepted and bridge.legs.get(s) != "ended":
                    await run_in_threadpool(_hang_up, bridge, s)
            if bridge.accepted:
                break
        if call.done.is_set():
            return "hangup"
        if not bridge.accepted:
            return "no_answer" if rung else "failed"
        deadline = time.monotonic() + STREAM_S
        while bridge.stream is None and not bridge.closed.is_set() and not call.done.is_set() and time.monotonic() < deadline:
            await asyncio.sleep(0.1)
        if bridge.stream is None:
            return "hangup" if call.done.is_set() else "no_answer"
        await call.send({"type": "hold", "status": "connected"})
        call.forwarded = True
        await run_in_threadpool(twilio._mark_forward, tenant, call.conv, plan[0])
        done = asyncio.ensure_future(call.done.wait())
        closed = asyncio.ensure_future(bridge.closed.wait())
        await asyncio.wait({done, closed}, return_when=asyncio.FIRST_COMPLETED)
        for t in (done, closed):
            t.cancel()
        return "connected"
    finally:
        call.bridge = None
        _bridges.pop(bridge.id, None)
        bridge.closed.set()
        if bridge.accepted and bridge.legs.get(bridge.accepted) != "ended":
            await run_in_threadpool(_hang_up, bridge, bridge.accepted)
        for s, state in list(bridge.legs.items()):
            if s != bridge.accepted and state != "ended":
                await run_in_threadpool(_hang_up, bridge, s)


# ---------- provider webhooks for the team's leg ----------

def _bridge(request, *signed):
    q = request.query_params
    prov = twilio._req_provider(request)
    tid, bid = q.get("tenant", ""), q.get("b", "")
    want = twilio.link_token(tid, bid, *[q.get(k) for k in signed], provider=prov)
    if not hmac.compare_digest(q.get("sig", ""), want):
        raise HTTPException(403, "Bad signature")
    return _bridges.get(bid), tid, bid


def _bye(text, tenant=None):
    return twilio._xml(twilio.twiml(twilio.say(text, tenant), "<Hangup/>"))


def _join(bridge, sid, prov=None):
    """This team member takes the call: their phone's audio comes to us as a media stream."""
    if bridge.accepted and bridge.accepted != sid:
        return _bye(TAKEN, bridge.tenant)
    bridge.accepted = sid
    bridge.mark(sid, "answered")
    tid = bridge.tenant["_id"]
    url = twilio.public_url(f"{twilio.webhook_prefix(prov)}/web-bridge/{tid}").replace("https://", "wss://").replace("http://", "ws://")
    params = {"token": twilio.stream_token(tid, sid, provider=prov), "bridge": bridge.id}
    return twilio._xml(twilio.twiml(
        twilio.say("Connecting you now.", bridge.tenant), "<Connect><Stream url=" + quoteattr(url) + ">"
        + "".join(f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in params.items())
        + "</Stream></Connect>", "<Hangup/>"))


@router.post("/api/twilio/web-answer")
@router.post("/api/signalwire/web-answer")
async def web_answer(request: Request):
    """A team member picked up. With call screening they hear who's waiting and press 1; without it they're joined."""
    p = await twilio.verified_form(request)
    prov = twilio._req_provider(request)
    bridge, tid, bid = _bridge(request, "n")
    sid = p.get("CallSid", "")
    if not bridge or bridge.call.done.is_set() or (bridge.accepted and bridge.accepted != sid):
        return _bye(TAKEN if bridge and bridge.accepted else GONE, bridge.tenant if bridge else None)
    bridge.mark(sid, "answered")
    if not twilio.flow(bridge.tenant)["screening"]:
        return _join(bridge, sid, prov=prov)
    n = request.query_params.get("n")
    accept = twilio.public_url(f"{twilio.webhook_prefix(prov)}/web-accept", tenant=tid, b=bid, n=n,
                               sig=twilio.link_token(tid, bid, n, provider=prov))
    summary = phone.whisper_summary(bridge.call.conv).rstrip(".?! ")
    return twilio._xml(twilio.twiml(
        f'<Gather numDigits="1" timeout="8" action={quoteattr(accept)} method="POST">',
        twilio.say(f"A visitor on your website is waiting to talk to you. {summary}. Press 1 to take the call.", bridge.tenant),
        "</Gather>", twilio.say("No problem, I'll try someone else.", bridge.tenant), "<Hangup/>"))


@router.post("/api/twilio/web-accept")
@router.post("/api/signalwire/web-accept")
async def web_accept(request: Request):
    p = await twilio.verified_form(request)
    prov = twilio._req_provider(request)
    bridge, _tid, _bid = _bridge(request, "n")
    if not bridge or bridge.call.done.is_set():
        return _bye(GONE, bridge.tenant if bridge else None)
    if p.get("Digits") != "1":
        return _bye("No problem, I'll try someone else.", bridge.tenant)
    return _join(bridge, p.get("CallSid", ""), prov=prov)


@router.post("/api/twilio/web-leg")
@router.post("/api/signalwire/web-leg")
async def web_leg(request: Request):
    """Status callback of a team leg: it ended (no answer, busy, hung up)."""
    p = await twilio.verified_form(request)
    bridge, _tid, _bid = _bridge(request)
    if bridge and p.get("CallStatus") in ENDED:
        bridge.mark(p.get("CallSid", ""), "ended")
    return twilio._xml(twilio.twiml())


@router.websocket("/api/twilio/web-bridge/{tenant_id}")
@router.websocket("/api/signalwire/web-bridge/{tenant_id}")
async def web_bridge(ws: WebSocket, tenant_id: str):
    """The team member's audio. Everything they say goes to the visitor's browser; the other way is from_browser."""
    await ws.accept()
    prov = twilio._ws_provider(ws)
    try:
        start = await twilio._start_event(ws) if twilio.configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None
    custom = (start or {}).get("customParameters") or {}
    sid = (start or {}).get("callSid", "")
    bridge = _bridges.get(custom.get("bridge") or "")
    if (not start or not bridge or bridge.tenant["_id"] != tenant_id or bridge.accepted != sid
            or not twilio.check_stream_token(tenant_id, sid, custom.get("token"), provider=prov)):
        return await ws.close(code=4403)
    bridge.stream_sid, bridge.stream = start.get("streamSid", ""), ws
    prev = 0.0
    try:
        while not bridge.closed.is_set():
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
                if raw:
                    pcm, prev = twilio.up_8k_to_16k(twilio.ulaw_decode(raw), prev)
                    await bridge.call.send_bytes(pcm.tobytes())
            elif ev == "stop":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        bridge.mark(sid, "ended")
        try:
            await ws.close()
        except Exception:
            pass
