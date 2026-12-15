"""Website-to-phone live transfer service: ring the team and bridge browser PCM16 <-> provider mu-law audio."""
import asyncio
import hmac
import json
import time
import traceback
from xml.sax.saxutils import quoteattr

from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.http.controllers import twilio
from app.models import db
from app.services.voice import phone, telephony

_bridges = {}
ANSWER_S = 25
STREAM_S = 12
GONE = "The caller is no longer waiting. Goodbye."
TAKEN = "Someone else has taken this call. Goodbye."
ENDED = ("completed", "busy", "no-answer", "failed", "canceled")


class Bridge:
    def __init__(self, call):
        self.id = db.new_id("wt")
        self.call = call
        self.tenant = call.tenant
        self.legs = {}
        self.accepted = None
        self.stream = None
        self.stream_sid = None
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
        """Relay the visitor's 16 kHz PCM16 microphone audio to the team member's phone."""
        if self.stream is None or self.closed.is_set():
            return

        payload = telephony.down_16k_to_8k_ulaw_b64(data)
        if not payload:
            return

        try:
            async with self.lock:
                await self.stream.send_text(
                    json.dumps({
                        "event": "media",
                        "streamSid": self.stream_sid,
                        "media": {"payload": payload},
                    })
                )
        except Exception:
            self.closed.set()


def _hang_up(bridge, sid):
    if bridge.legs.get(sid) == "ended":
        return
    bridge.legs[sid] = "ended"
    twilio._api(
        f"/Calls/{sid}.json",
        {"Status": "completed"},
        provider=twilio.provider_for(bridge.tenant),
    )


def _dial(bridge, number, attempt, seconds):
    tid = bridge.tenant["_id"]
    prov = twilio.provider_for(bridge.tenant)
    prefix = twilio.webhook_prefix(prov)

    answer = twilio.public_url(
        f"{prefix}/web-answer",
        tenant=tid,
        b=bridge.id,
        n=attempt,
        sig=twilio.link_token(tid, bridge.id, attempt, provider=prov),
    )
    status = twilio.public_url(
        f"{prefix}/web-leg",
        tenant=tid,
        b=bridge.id,
        sig=twilio.link_token(tid, bridge.id, provider=prov),
    )
    res = twilio._api(
        "/Calls.json",
        {
            "To": number,
            "From": twilio.settings(bridge.tenant)["phone_number"],
            "Url": answer,
            "Method": "POST",
            "Timeout": seconds,
            "StatusCallback": status,
            "StatusCallbackEvent": "completed",
            "TimeLimit": 3600,
        },
        provider=prov,
    )
    return (res or {}).get("sid")


async def _wait_for_answer(bridge, call, sids, seconds):
    deadline = time.monotonic() + seconds + ANSWER_S
    while not bridge.accepted and not call.done.is_set() and time.monotonic() < deadline:
        if not any(bridge.legs.get(sid) != "ended" for sid in sids):
            break
        bridge.changed.clear()
        try:
            await asyncio.wait_for(bridge.changed.wait(), 1)
        except asyncio.TimeoutError:
            pass


async def _hangup_other_legs(bridge, sids):
    for sid in sids:
        if sid != bridge.accepted and bridge.legs.get(sid) != "ended":
            await run_in_threadpool(_hang_up, bridge, sid)


async def _dial_round(bridge, call, numbers, attempt, seconds):
    results = await asyncio.gather(
        *[run_in_threadpool(_dial, bridge, num, attempt, seconds) for num in numbers]
    )
    sids = [sid for sid in results if sid]
    if not sids:
        return False

    for sid in sids:
        bridge.legs.setdefault(sid, "ringing")

    await _wait_for_answer(bridge, call, sids, seconds)
    await _hangup_other_legs(bridge, sids)
    return True


async def _wait_for_stream(bridge, call):
    deadline = time.monotonic() + STREAM_S
    while (
        bridge.stream is None
        and not bridge.closed.is_set()
        and not call.done.is_set()
        and time.monotonic() < deadline
    ):
        await asyncio.sleep(0.1)
    return bridge.stream is not None


async def _relay_until_done(bridge, call):
    done = asyncio.ensure_future(call.done.wait())
    closed = asyncio.ensure_future(bridge.closed.wait())
    await asyncio.wait({done, closed}, return_when=asyncio.FIRST_COMPLETED)
    for task in (done, closed):
        task.cancel()


async def _cleanup_bridge(bridge, call):
    call.bridge = None
    _bridges.pop(bridge.id, None)
    bridge.closed.set()

    if bridge.accepted and bridge.legs.get(bridge.accepted) != "ended":
        await run_in_threadpool(_hang_up, bridge, bridge.accepted)

    for sid, state in list(bridge.legs.items()):
        if sid != bridge.accepted and state != "ended":
            await run_in_threadpool(_hang_up, bridge, sid)


async def ring(call, to):
    """Hold the visitor and ring the team. -> 'connected' | 'no_answer' | 'failed' | 'hangup'."""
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
            if await _dial_round(bridge, call, numbers, attempt, seconds):
                rung = True
            if bridge.accepted:
                break

        if call.done.is_set():
            return "hangup"
        if not bridge.accepted:
            return "no_answer" if rung else "failed"

        if not await _wait_for_stream(bridge, call):
            return "hangup" if call.done.is_set() else "no_answer"

        await call.send({"type": "hold", "status": "connected"})
        call.forwarded = True
        await run_in_threadpool(twilio._mark_forward, tenant, call.conv, plan[0])
        await _relay_until_done(bridge, call)
        return "connected"
    finally:
        await _cleanup_bridge(bridge, call)


# ---------- provider webhooks for the team's leg ----------

def _verify_bridge_link(request: Request, *signed):
    q = request.query_params
    prov = twilio._req_provider(request)
    tid = q.get("tenant", "")
    bid = q.get("b", "")
    want = twilio.link_token(tid, bid, *[q.get(k) for k in signed], provider=prov)
    if not hmac.compare_digest(q.get("sig", ""), want):
        raise HTTPException(403, "Bad signature")
    return _bridges.get(bid), tid, bid


def _bye(text, tenant=None):
    return twilio._xml(twilio.twiml(twilio.say(text, tenant), "<Hangup/>"))


def _join(bridge, sid, prov=None):
    if bridge.accepted and bridge.accepted != sid:
        return _bye(TAKEN, bridge.tenant)

    bridge.accepted = sid
    bridge.mark(sid, "answered")
    tid = bridge.tenant["_id"]
    url = twilio.public_url(
        f"{twilio.webhook_prefix(prov)}/web-bridge/{tid}"
    ).replace("https://", "wss://").replace("http://", "ws://")

    params = {
        "token": twilio.stream_token(tid, sid, provider=prov),
        "bridge": bridge.id,
    }
    return twilio._xml(
        telephony._stream_twiml(
            url,
            params,
            lead_in_say=twilio.say("Connecting you now.", bridge.tenant),
        )
    )


async def handle_web_answer(request: Request):
    params = await twilio.verified_form(request)
    prov = twilio._req_provider(request)
    bridge, tid, bid = _verify_bridge_link(request, "n")
    sid = params.get("CallSid", "")

    if not bridge or bridge.call.done.is_set() or (bridge.accepted and bridge.accepted != sid):
        msg = TAKEN if (bridge and bridge.accepted) else GONE
        return _bye(msg, bridge.tenant if bridge else None)

    bridge.mark(sid, "answered")
    if not twilio.flow(bridge.tenant)["screening"]:
        return _join(bridge, sid, prov=prov)

    n = request.query_params.get("n")
    accept = twilio.public_url(
        f"{twilio.webhook_prefix(prov)}/web-accept",
        tenant=tid,
        b=bid,
        n=n,
        sig=twilio.link_token(tid, bid, n, provider=prov),
    )
    summary = phone.whisper_summary(bridge.call.conv).rstrip(".?! ")
    return twilio._xml(
        twilio.twiml(
            f'<Gather numDigits="1" timeout="8" action={quoteattr(accept)} method="POST">',
            twilio.say(
                f"A visitor on your website is waiting to talk to you. {summary}. Press 1 to take the call.",
                bridge.tenant,
            ),
            "</Gather>",
            twilio.say("No problem, I'll try someone else.", bridge.tenant),
            "<Hangup/>",
        )
    )


async def handle_web_accept(request: Request):
    params = await twilio.verified_form(request)
    prov = twilio._req_provider(request)
    bridge, _tid, _bid = _verify_bridge_link(request, "n")

    if not bridge or bridge.call.done.is_set():
        return _bye(GONE, bridge.tenant if bridge else None)

    if params.get("Digits") != "1":
        return _bye("No problem, I'll try someone else.", bridge.tenant)

    return _join(bridge, params.get("CallSid", ""), prov=prov)


async def handle_web_leg(request: Request):
    params = await twilio.verified_form(request)
    bridge, _tid, _bid = _verify_bridge_link(request)
    if bridge and params.get("CallStatus") in ENDED:
        bridge.mark(params.get("CallSid", ""), "ended")
    return twilio._xml(twilio.twiml())


async def run_web_bridge(ws: WebSocket, tenant_id: str):
    await ws.accept()
    prov = twilio._ws_provider(ws)
    try:
        start = await twilio._start_event(ws) if twilio.configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None

    custom = (start or {}).get("customParameters") or {}
    sid = (start or {}).get("callSid", "")
    bridge = _bridges.get(custom.get("bridge") or "")

    authorized = (
        start
        and bridge
        and bridge.tenant["_id"] == tenant_id
        and bridge.accepted == sid
        and twilio.check_stream_token(tenant_id, sid, custom.get("token"), provider=prov)
    )
    if not authorized:
        return await ws.close(code=4403)

    bridge.stream_sid = start.get("streamSid", "")
    bridge.stream = ws
    prev = 0.0

    try:
        while not bridge.closed.is_set():
            text = await ws.receive_text()
            ev, payload = telephony.parse_inbound_media_event(text)
            if ev == "media":
                pcm, prev = twilio.up_8k_to_16k(twilio.ulaw_decode(payload), prev)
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
