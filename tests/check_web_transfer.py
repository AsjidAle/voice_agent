"""A website visitor put through to the team's phone (app/voice/web_transfer.py). In the chat, asking for a person
gets the offer of a call on the website unless the business said it's on the chat (Call forwarding -> "I'm available
to chat") or its phones can't be rung; a call started from that offer goes straight to ringing; the visitor holds
while the ring plan is tried; whoever presses 1 is joined both ways (browser 16 kHz PCM <-> Twilio 8 kHz mu-law);
nobody answering brings the assistant back. Twilio is a stand-in. Throwaway database. One PASS/FAIL line per check."""
import asyncio
import base64
import json
import os
import re
import sys
import tempfile
import time

os.environ["MONGO_DB"] = "va_test_web_transfer"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-web-transfer-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", CALL_FOR_ALL_PLANS="1")
sys.path.insert(0, os.getcwd())

import httpx  # noqa: E402
import numpy as np  # noqa: E402
from app.models import db
from app.services import handover  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402
from app.http.controllers import call as webcall  # noqa: E402
from app.http.controllers import twilio, web_transfer  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database("va_test_web_transfer")
OWNER, BACKUP, OURS = "+12145550101", "+12145550102", "+12145550100"
t, _token = new_tenant("Tileford Roofing", "https://tilefordroofing.example", ["tilefordroofing.example"], "us")
t.update(billing={"overrides": {"features_add": ["human_handover", "phone_number", "live_calls", "call_transfer"]}}, telephony={"phone_number": OURS, "enabled": True,
                                    "flow": {"ring_numbers": [BACKUP], "ring_seconds": 5, "rounds": 1, "screening": True}},
         forwarding={"numbers": {"owner": OWNER},
                     "rules": [{"intents": ["human"], "when": "any", "action": "forward", "to": "owner", "reason": "Asked for a person"}]})
db.tenants.insert_one(t)

# ---------- Twilio, faked ----------
dialled, hung = [], []
twilio.creds = lambda: ("ACx", "tok")
twilio.public_url = lambda p, **q: "https://x.test" + p + ("?" + "&".join(f"{k}={v}" for k, v in q.items()) if q else "")


def fake_api(path, data=None, method="POST", account=None, provider=None):
    if path == "/Calls.json":
        dialled.append(data)
        return {"sid": f"CA{len(dialled)}"}
    hung.append(path.split("/")[2].split(".")[0])
    return {}


async def fake_form(request):
    return {k: str(v) for k, v in (await request.form()).items()}

twilio._api = fake_api
twilio.verified_form = web_transfer.twilio.verified_form = fake_form
ok(twilio.ready(t), "the business has a phone number here: its team can be rung")


# ---------- the chat: a call is offered when the team isn't on the chat ----------
def ask(tenant, text="Can I talk to a real person please?"):
    conv = new_conversation(tenant, "chat", "v1")
    r = respond(tenant, conv, text, "chat", False)
    return r, conv

r, conv = ask(t)
types = [a["type"] for a in r.get("actions") or []]
ok("call_offer" in types and "handover" not in types and conv["state"].get("call_offer") == OWNER and "Call the team" in r["text"],
   f"asking for a person in the chat: a call on the website is offered, no chat handover ({types}: {r['text']!r})")
ev = db.forward_events.find_one({"conversation_id": conv["_id"]})
ok(bool(ev) and "call offered" in ev["reason"], "the decision is on record as a call offered")

r2, c2 = ask({**t, "forwarding": {**t["forwarding"], "live_chat": True}})
types2 = [a["type"] for a in r2.get("actions") or []]
ok("handover" in types2 and "call_offer" not in types2, f'"I\'m available to chat" on: the chat is handed to the team as before ({types2})')
once = {**t, "forwarding": {"numbers": {"office": OWNER}, "rules": [{"intents": ["human"], "when": "any", "action": "forward", "to": "office",
                                                                     "min_human_requests": 2, "reason": "Asked twice"}]}}
import app.services.brain.forwarding as fwd  # noqa: E402
hours = fwd.in_office_hours
fwd.in_office_hours = lambda *a, **k: True
r5, c5 = ask(once)
fwd.in_office_hours = lambda *a, **k: False
r6, c6 = ask(once)
fwd.in_office_hours = hours
ok(c5["state"].get("call_offer") == OWNER and not c6["state"].get("call_offer"),
   "the offer doesn't wait for a second request in office hours; out of hours with no rule to ring, it isn't made")
r3, c3 = ask({**t, "telephony": {}})
types3 = [a["type"] for a in r3.get("actions") or []]
ok("call_offer" not in types3, f"no phone number here: no call is offered ({types3})")
r4, c4 = ask({**t, "call_enabled": False})
ok("call_offer" not in [a["type"] for a in r4.get("actions") or []], "calls switched off for the widget: no call is offered")

# a website call, a rule that forwards, but nobody can be rung from here (no phone number on the plan, no hand-over):
# never "I'll put you through now" followed at once by "nobody's free", however often they ask (seen on 5 Dec 2026)
stuck = {**t, "billing": {"overrides": {"features_add": ["call_transfer"]}}}
ok(not twilio.ready(stuck), "a plan without the phone number: the team can't be rung from here")
vc = new_conversation(stuck, "voice", "v-stuck")
said = [respond(stuck, vc, q, "voice", False) for q in ("Can I talk to a real person please?", "Connect me to a human.",
                                                        "Is nobody available?")]
ok(not any("transfer you now" in r["text"] for r in said)
   and not any(a["type"] == "forward" for r in said for a in r.get("actions") or [])
   and "unable to connect you" in said[0]["text"],
   f"asking for a person when nobody can be rung: told so honestly, no transfer is tried ({[r['text'][:60] for r in said]})")
ev = db.forward_events.find_one({"conversation_id": vc["_id"]}, sort=[("at", -1)])
ok(ev and ev["decision"] == "message" and "nobody could be rung" in ev["reason"], f"and on record why ({ev and ev['reason']})")

# the only team number is the assistant's own (never rung: it would ring back into the call), with hand-over on:
# not "I'll put you through now" and then "tap the button to call them" on that same number (seen on 5 Dec 2026)
own = {**t, "telephony": {**t["telephony"], "flow": {**t["telephony"]["flow"], "ring_numbers": []}},
       "forwarding": {"numbers": {"owner": OURS}, "rules": [{"intents": ["human"], "when": "any", "action": "forward",
                                                             "to": "owner", "reason": "Asked for a person"}]}}
vo = new_conversation(own, "voice", "v-own")
r = respond(own, vo, "Can I talk to a real person please?", "voice", False)
ok(twilio.ready(own) and not twilio.ring_plan(own, OURS) and "transfer you now" not in r["text"]
   and not any(a["type"] in ("forward", "handover") for a in r.get("actions") or []),
   f"only the assistant's own number to ring: told it can't be done now, nothing tried ({r['text'][:60]!r})")

# ---------- an AI-only receptionist (app/transfers.py): the plan without "Transfer calls to the team", or transfers
# switched off for everyone in the platform admin (e.g. while Twilio won't let calls out). Never offers, promises or
# tries a transfer: asked for a person, it says the team will call back and takes the details ----------
from app.services import transfers  # noqa: E402
from app.http.controllers import platform as platform_api  # noqa: E402
from app.models import plans as plans_mod  # noqa: E402

NO_TRANSFER = ("transfer you", "connect you", "connecting you", "tap", "Call the team", "unable to connect you")


def no_transfer(tenant, label):
    vc = new_conversation(tenant, "voice", "v-" + label)
    said = [respond(tenant, vc, q, "voice", False) for q in ("Can I talk to a real person please?", "Connect me to a human.")]
    acts = [a["type"] for r in said for a in r.get("actions") or []]
    ok(not any(w in r["text"] for r in said for w in NO_TRANSFER) and not set(acts) & {"forward", "handover", "call_offer"}
       and re.search(r"\b(ring|call) you\b", said[0]["text"]) and vc["state"].get("flow"),
       f"{label}: asked for a person on a call, the team will call back and the details are taken, no transfer "
       f"mentioned or tried ({[r['text'][:70] for r in said]}, {acts})")
    return vc


ai_only = {**t, "billing": {"overrides": {"features_add": ["human_handover", "phone_number", "live_calls"]}}}
ok(transfers.allowed(t) and not transfers.allowed(ai_only) and transfers.why_not(ai_only) == "transfers aren't part of this plan",
   "a plan without call_transfer: transfers aren't allowed (with it, they are)")
va = no_transfer(ai_only, "a plan without transfers")
ev = db.forward_events.find_one({"conversation_id": va["_id"]}, sort=[("at", -1)])
ok(ev and ev["decision"] == "message" and "aren't part of this plan" in ev["reason"], f"and on record why ({ev and ev['reason']})")
ok(fwd.decide(ai_only, "human", va)["decision"] == "message" and fwd.decide(t, "human", va)["decision"] == "forward",
   "a forwarding rule that would put the caller through is a call back instead")
ok(fwd.decide(ai_only, "human", {"channel": "chat"})["decision"] == "forward",
   "the chat keeps its hand-over to a person in the chat (that's not a transfer)")
r7, c7 = ask(ai_only)
ok("call_offer" not in [a["type"] for a in r7.get("actions") or []] and not c7["state"].get("call_offer"),
   "in the chat, no call to the team is offered")
r8, c8 = ask({**ai_only, "forwarding": {**t["forwarding"], "live_chat": True}})
ok("handover" in [a["type"] for a in r8.get("actions") or []], '"I\'m available to chat" still hands the chat to the team')
fake = type("C", (), {"tenant": ai_only, "conv": {"_id": "c-x", "state": {"call_offer": OWNER}}})()
n_dialled = len(dialled)
ok(not asyncio.run(webcall.Call.ring_team(fake, {"to": OWNER}, None)) and not asyncio.run(webcall.Call.start_transfer(fake))
   and not twilio.transfer(ai_only, {"_id": "c-x"}, "CAx", OWNER)
   and not twilio.bridge(ai_only, {"_id": "c-x"}, OWNER, "+12145550199") and len(dialled) == n_dialled,
   "and nothing rings the team: the website call, the phone transfer, the chat's call, the call-me-now bridge")

transfers.set_platform(False, by="test")
ok(not transfers.allowed(t) and transfers.why_not(t) == "transfers are off for everyone", "the platform switch off: nobody's assistant transfers")
vp = no_transfer(t, "transfers off for everyone")
ev = db.forward_events.find_one({"conversation_id": vp["_id"]}, sort=[("at", -1)])
ok(ev and "off for everyone" in ev["reason"], f"and on record why ({ev and ev['reason']})")
transfers.set_platform(True, by="test")
ok(transfers.allowed(t), "switched back on: the plan decides again")

# the platform admin's switch (Phone calls -> Transfers)
boss = {"_id": "u_boss", "email": "boss@example.com", "platform_admin": True}
app.dependency_overrides[platform_api.platform_admin] = lambda: boss
plans_mod.seed_defaults()
with __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(app) as tc:
    g = tc.get("/api/platform/transfers").json()["data"]
    by = {p["id"]: p["on"] for p in g["plans"]}
    ok(g["settings"]["enabled"] and g["label"] == "Transfer calls to the team" and by.get("pro") and not by.get("starter"),
       f"the platform admin sees the switch and which plans can transfer ({by})")
    off = tc.put("/api/platform/transfers", json={"enabled": False}).json()["data"]
    ok(not off["settings"]["enabled"] and off["settings"]["updated_by"] == "boss@example.com" and not transfers.allowed(t)
       and db.db.platform_audit.find_one({"action": "transfers.platform", "target": "off"}),
       "turned off there: off for everyone at once, and in the audit log")
    tc.put("/api/platform/transfers", json={"enabled": True})
    ok(transfers.allowed(t), "turned back on")
app.dependency_overrides.clear()

# the one-time move to the new feature: whatever could put callers through before keeps doing so
db.platform_settings.delete_one({"_id": "migration_call_transfer"})
db.db.plans.insert_one({"_id": "old_pro", "name": "Old Pro", "features": ["chat", "human_handover"], "active": True})
db.db.plans.insert_one({"_id": "old_basic", "name": "Old Basic", "features": ["chat"], "active": True})
db.tenants.insert_one({"_id": "t_old", "billing": {"overrides": {"features_add": ["phone_number"]}}})
plans_mod._migrate_call_transfer()
ok("call_transfer" in db.db.plans.find_one({"_id": "old_pro"})["features"]
   and "call_transfer" not in db.db.plans.find_one({"_id": "old_basic"})["features"]
   and "call_transfer" in db.tenants.find_one({"_id": "t_old"})["billing"]["overrides"]["features_add"],
   "the move: plans and businesses that had a hand-over or a phone number get call_transfer, others don't")
db.db.plans.update_one({"_id": "old_pro"}, {"$pull": {"features": "call_transfer"}})
plans_mod._migrate_call_transfer()
ok("call_transfer" not in db.db.plans.find_one({"_id": "old_pro"})["features"], "only once: unticking it later sticks")
db.db.plans.delete_many({"_id": {"$in": ["old_pro", "old_basic"]}})
db.tenants.delete_one({"_id": "t_old"})


# ---------- the bridge ----------
class FakeCall:
    """What web_transfer needs of app/voice/call.py's Call."""
    def __init__(self, conv):
        self.tenant, self.conv = t, conv
        self.done = asyncio.Event()
        self.sent, self.audio = [], []
        self.bridge, self.forwarded = None, False

    async def send(self, evt):
        self.sent.append(evt)

    async def send_bytes(self, data):
        self.audio.append(data)


class FakeStream:
    """Twilio's media stream for the team member's leg."""
    def __init__(self, sid, bridge_id, token):
        self.q = asyncio.Queue()
        self.out, self.closed = [], None
        for m in ({"event": "connected"},
                  {"event": "start", "start": {"callSid": sid, "streamSid": "MZ1", "customParameters": {"bridge": bridge_id, "token": token}}}):
            self.q.put_nowait(json.dumps(m))

    async def accept(self): pass
    async def receive_text(self): return await self.q.get()
    async def send_text(self, text): self.out.append(json.loads(text))
    async def close(self, code=1000): self.closed = self.closed or code


def url(path, bridge, n=None):
    tid = t["_id"]
    q = f"tenant={tid}&b={bridge.id}" + (f"&n={n}" if n is not None else "")
    return f"{path}?{q}&sig=" + (twilio.link_token(tid, bridge.id, n) if n is not None else twilio.link_token(tid, bridge.id))


async def until(cond, s=5):
    for _ in range(int(s * 50)):
        if cond():
            return True
        await asyncio.sleep(0.02)
    return False


async def bridge_checks():
    http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://x.test")

    # 1. the owner doesn't pick up, the backup presses 1, they talk, the team member hangs up
    del dialled[:], hung[:]
    call = FakeCall(conv)
    task = asyncio.ensure_future(web_transfer.ring(call, OWNER))
    await until(lambda: len(dialled) == 1)
    b = call.bridge
    ok(call.sent[:1] == [{"type": "hold", "status": "ringing"}] and dialled[0]["To"] == OWNER and dialled[0]["From"] == OURS
       and dialled[0]["Timeout"] == 5, "the visitor is put on hold and the forwarding number rings first, for the set ring time")
    bad = await http.post(f"/api/twilio/web-answer?tenant={t['_id']}&b={b.id}&n=0&sig=nope", data={"CallSid": "CA1"})
    ok(bad.status_code == 403, "a webhook with a wrong signature is refused")
    await http.post(url("/api/twilio/web-leg", b), data={"CallSid": "CA1", "CallStatus": "no-answer"})
    await until(lambda: len(dialled) == 2)
    ok(len(dialled) == 2 and dialled[1]["To"] == BACKUP, "no answer: the next number of the ring plan is rung")
    ans = await http.post(url("/api/twilio/web-answer", b, 1), data={"CallSid": "CA2"})
    ok("<Gather" in ans.text and "visitor on your website" in ans.text and "Press 1" in ans.text and b.accepted is None,
       "whoever picks up hears a website visitor is waiting and is asked to press 1")
    acc = await http.post(url("/api/twilio/web-accept", b, 1), data={"CallSid": "CA2", "Digits": "1"})
    ok("<Stream" in acc.text and "web-bridge" in acc.text and b.accepted == "CA2", "pressing 1 takes the call: their audio is streamed to us")
    late = await http.post(url("/api/twilio/web-answer", b, 0), data={"CallSid": "CA1"})
    ok("Someone else has taken this call" in late.text, "a second phone picking up afterwards is told the call was taken")
    wrong = FakeStream("CA2", b.id, "bad-token")
    await web_transfer.web_bridge(wrong, t["_id"])
    ok(wrong.closed == 4403 and b.stream is None, "a media stream without our token is refused")
    stream = FakeStream("CA2", b.id, twilio.stream_token(t["_id"], "CA2"))
    ws_task = asyncio.ensure_future(web_transfer.web_bridge(stream, t["_id"]))
    await until(lambda: {"type": "hold", "status": "connected"} in call.sent)
    ok({"type": "hold", "status": "connected"} in call.sent and call.forwarded, "the visitor is told they're connected")
    tone = (np.sin(np.arange(160) * 0.5) * 8000).astype(np.int16)
    stream.q.put_nowait(json.dumps({"event": "media", "media": {"track": "inbound", "payload": base64.b64encode(twilio.ulaw_encode(tone)).decode()}}))
    await until(lambda: call.audio)
    got = np.frombuffer(b"".join(call.audio), dtype="<i2")
    ok(len(got) == 320 and abs(int(np.abs(got).max()) - 8000) < 900, f"the team member's voice reaches the browser as 16 kHz PCM ({len(got)} samples)")
    mic = (np.sin(np.arange(640) * 0.25) * 6000).astype("<i2").tobytes()
    await b.from_browser(mic)
    m = stream.out[-1] if stream.out else {}
    back = twilio.ulaw_decode(base64.b64decode((m.get("media") or {}).get("payload", "")))
    ok(m.get("event") == "media" and m.get("streamSid") == "MZ1" and len(back) == 320 and abs(int(np.abs(back).max()) - 6000) < 900,
       f"the visitor's microphone reaches the phone as 8 kHz mu-law ({len(back)} samples)")
    stream.q.put_nowait(json.dumps({"event": "stop"}))
    res = await asyncio.wait_for(task, 5)
    await ws_task
    fe = db.forward_events.find_one({"conversation_id": conv["_id"]}, sort=[("at", -1)])
    ok(res == "connected" and call.bridge is None and not web_transfer._bridges and fe.get("via") == "twilio_dial",
       "the team member hangs up: the transfer is over and on record as put through")
    ok(hung == [], f"no phone is hung up twice or left ringing ({hung})")

    # 2. nobody answers at all
    del dialled[:], hung[:]
    call = FakeCall(conv)
    task = asyncio.ensure_future(web_transfer.ring(call, OWNER))
    for n in (1, 2):
        await until(lambda: len(dialled) == n)
        await http.post(url("/api/twilio/web-leg", call.bridge, None), data={"CallSid": f"CA{n}", "CallStatus": "no-answer"})
    res = await asyncio.wait_for(task, 5)
    ok(res == "no_answer" and len(dialled) == 2 and not web_transfer._bridges, "nobody answers after the whole ring plan: no answer")

    # 3. the visitor hangs up while the phones ring
    del dialled[:], hung[:]
    call = FakeCall(conv)
    task = asyncio.ensure_future(web_transfer.ring(call, OWNER))
    await until(lambda: len(dialled) == 1)
    bid = call.bridge.id
    call.done.set()
    res = await asyncio.wait_for(task, 5)
    ok(res == "hangup" and hung == ["CA1"], f"the visitor leaves while it rings: the team's phone stops ringing ({hung})")
    gone = await http.post(f"/api/twilio/web-answer?tenant={t['_id']}&b={bid}&n=0&sig={twilio.link_token(t['_id'], bid, 0)}", data={"CallSid": "CA1"})
    ok("no longer waiting" in gone.text, "and a team member picking up just then is told the caller has gone")

    # 4. nothing to ring
    del dialled[:]
    solo = FakeCall(conv)
    solo.tenant = {**t, "telephony": {**t["telephony"], "flow": {}}}
    res = await web_transfer.ring(solo, OURS)
    ok(res == "failed" and not dialled, "our own number is never rung back into the call")
    await http.aclose()

asyncio.run(bridge_checks())


# ---------- the call started from the chat's offer ----------
class Probe(webcall.Call):
    def __init__(self, conv, result):
        self.tenant, self.conv, self.channel = t, conv, "voice"
        self.done, self.ending, self.speaking_turn = asyncio.Event(), False, False
        self.said, self.sent, self.ended, self.result = [], [], None, result
        self.segmenter, self.bridge, self.forwarded = None, None, False

    async def say_line(self, text, path): self.said.append(text)
    async def send(self, evt): self.sent.append(evt)
    async def wait_played(self): pass
    async def play(self, *a, **k): return None
    async def audio_url(self, text): self.said.append(text); return "u"
    async def end(self, reason): self.ended = reason


async def offer_checks():
    webcall.CONNECT_MIN_S = 0.3          # the least ringing time, shortened for the checks
    real = web_transfer.ring
    rang = []

    async def fake_ring(call, to):
        rang.append(to)
        return call.result
    web_transfer.ring = fake_ring
    p = Probe(db.conversations.find_one({"_id": conv["_id"]}) or conv, "connected")
    ok(await p.start_transfer() and p.said == [webcall.TRANSFER_HOLD] and rang == [OWNER] and p.ended == "forwarded",
       f"the call from the offer: no greeting, \"please hold\", the team is rung, and it ends once they've talked ({p.said})")
    fresh = new_conversation(t, "chat", "v9")
    p = Probe(fresh, "connected")
    ok(not await p.start_transfer() and len(rang) == 1, "a call that wasn't offered in the chat is greeted as usual, nobody is rung")
    del rang[:]
    p = Probe(conv, "no_answer")
    done = await p.start_transfer()
    ok(done and p.ended is None and not p.ending and {"type": "hold", "status": "no_answer"} in p.sent
       and len(p.said) > 1 and (p.conv.get("state") or {}).get("rang_team"),
       f"nobody answered: the assistant is back on the same call, promising a call back ({p.said[1:]})")
    p2 = Probe(p.conv, "connected")
    ok(not await p2.start_transfer() and len(rang) == 1, "and the team isn't rung a second time in that conversation")
    web_transfer.ring = real

    # Twilio refuses every dial (say the number's country isn't allowed): the ringing tone still plays for a moment,
    # and the widget is told the hold is over, so the tone never carries on under the assistant
    refused = Probe(new_conversation(t, "voice", "v-refused"), "failed")
    web_transfer.ring = fake_ring
    started = time.monotonic()
    dealt = await refused.ring_team({"type": "forward", "to": OWNER}, None)
    held = time.monotonic() - started
    web_transfer.ring = real
    ok(not dealt and refused.sent == [{"type": "hold", "status": "ringing"}, {"type": "hold", "status": "no_answer"}]
       and held >= 0.3 and not refused.ending,
       f"every dial refused: the ringing tone for at least CONNECT_MIN_S ({held:.2f}s), then it stops ({refused.sent})")

    # the team couldn't be rung, and the conversation has a hand-over open: a business whose phones this call rings
    # gets no "tap the button to call them" (the same people, or the assistant's own number): details for a call back
    tapped = new_conversation(t, "voice", "v-tap")
    db.conversations.insert_one(dict(tapped))
    handover.start(t, tapped, "voice", "Asked for a person", OURS)
    p = Probe(tapped, "failed")
    web_transfer.ring = fake_ring
    await p.forward({"type": "forward", "to": OWNER, "reason": "Asked for a person"}, None)
    web_transfer.ring = real
    ok(not any(e.get("type") == "transfer" for e in p.sent) and webcall.TRANSFER_LINE not in p.said and p.ended is None
       and "name" in " ".join(p.said).lower(),
       f"rung and nobody could be reached: no tap-to-call button, the details are taken ({p.said[-1:]})")

    # a transfer that can't be made at all (nobody to ring, or the dial failed), and no name or number taken yet
    cold = new_conversation(t, "voice", "v-cold")
    db.conversations.insert_one(dict(cold))
    p = Probe(cold, "failed")
    web_transfer.ring = fake_ring
    await p.forward({"type": "forward", "to": None, "reason": "Asked for a person"}, None)
    web_transfer.ring = real
    said = " ".join(p.said)
    ok(p.ended is None and not p.ending and "call" in said.lower() and "name" in said.lower()
       and "passed your details" not in said and (p.conv.get("state") or {}).get("flow") == "qualify",
       f"a transfer that can't be made: the call carries on and asks for the caller's details, never \"I've passed your "
       f"details on\" and goodbye ({p.said})")

asyncio.run(offer_checks())

# ---------- the owner's email when a caller couldn't be put through: short, with a link, never the transcript ----------
from app.services import notify  # noqa: E402
from app.services.voice import phone  # noqa: E402
mails, real_send = [], notify.send
notify.send = lambda tenant, channel, to, subject, body, **k: mails.append((subject, body, k.get("html") or ""))
long = new_conversation(t, "voice", "v-mail")
long["messages"] = [{"role": "user" if i % 2 else "agent", "text": f"line number {i} of the call"} for i in range(12)]
long["messages"][-1] = {"role": "user", "text": "Could you transfer me to someone human?"}
long["state"]["lead"] = {"name": "Sam Carter", "phone": "+12145550199"}
phone._email_call_message(t, long, "Asked for a person twice (nobody could be rung: details taken)")
notify.send = real_send
subject, text, html = mails[0]
ok("Sam Carter" in subject and "/dashboard#/conversations/" + long["_id"] in text and long["_id"] in html,
   f"the email says who and links to the conversation ({subject!r})")
ok("line number" not in text and "line number" not in html and "nobody could be rung" not in html
   and "Asked for a person twice" in html and "Could you transfer me to someone human?" in html and "tel:+12145550199" in html,
   "no transcript, just the reason, their last words and a button to call them back")
db._client.drop_database("va_test_web_transfer")
