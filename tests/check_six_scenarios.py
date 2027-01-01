"""The six things the product promises, from a visitor's first message to what the business receives. Run this before a
demo or a release: if one fails, the pitch isn't true.

    1. a question is answered correctly          4. an after-hours visitor books
    2. a hot lead rings the team's phone         5. an unknown question is offered a person
    3. nobody answers, so it books               6. a lead is saved and the team is alerted

Visitors talk through the widget's own web API, to a business on the real Pro plan: a plan that stops including what a
promise needs fails here. The phone company and the mail service are stand-ins, so this can't tell you that a real phone
rings: try that once by hand after changing numbers or provider. Throwaway database. One PASS/FAIL line per check."""
import asyncio
import hashlib
import hmac
import json
import os
import sys
import tempfile
import types

os.environ.update(MONGO_DB="va_test_six_scenarios", DATA_DIR=tempfile.mkdtemp(prefix="va-six-"), VOICE_WARM="0", DEMO_ENABLED="0",
                  MAIL_WORKER="off", LOCAL_TESTING="1", LLM_URL="http://127.0.0.1:9/v1", BREVO_API_KEY="", RESEND_API_KEY="", SMTP_URL="")
os.environ.pop("CALL_FOR_ALL_PLANS", None)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.http.controllers import call as webcall, twilio, web_transfer  # noqa: E402
from app.models import db, plans  # noqa: E402
from app.services import demo, knowledge, notify, webhook, widget  # noqa: E402
from app.services.brain import forwarding  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402
from app.services.voice import telephony  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database("va_test_six_scenarios")
plans.seed_defaults()
OFFICE, ON_CALL = "+12145550101", "+12145550102"
SITE = "https://summitroofing.example"

# ---------- the stand-ins ----------
dialled, texts, hooks = [], [], []
HOOK, SECRET = "https://crm.example/hook", "s3cret"


def phone_company(path, data=None, method="POST", account=None, provider=None):
    if path == "/Calls.json":
        dialled.append(data["To"])
        return {"sid": f"CA{len(dialled)}"}
    return {}


def text_company(path, data=None, method="POST", account=None, provider=None):
    texts.append(data)
    return {"sid": "SM1"}, None

twilio.creds = lambda: ("ACx", "tok")
twilio.public_url = lambda p, **q: "https://x.test" + p
twilio._api, twilio._api_result = phone_company, text_company


class Crm:
    """Where the business's webhooks arrive: only a correctly signed one counts."""
    @staticmethod
    def post(url, content=None, headers=None, **k):
        good = "sha256=" + hmac.new(SECRET.encode(), content, hashlib.sha256).hexdigest()
        if url == HOOK and headers["X-Reyoz-Signature"] == good:
            hooks.append(json.loads(content))
        return types.SimpleNamespace(status_code=200)

webhook.httpx = Crm
webhook.threading = types.SimpleNamespace(Thread=lambda target, args, daemon: types.SimpleNamespace(start=lambda: target(*args)))
office_open = [True]
forwarding.in_office_hours = lambda *a, **k: office_open[0]
web = TestClient(app, client=("127.0.0.1", 50000))      # from this computer: no wait between messages


def business(name, **profile):
    """A paying Pro customer with a phone number, a calendar and the standard forwarding rules."""
    t, _ = new_tenant(name, SITE, ["summitroofing.example"], "us")
    t.update(billing={"plan_id": "pro", "status": "active"}, verified=True, webhooks=[{"url": HOOK, "secret": SECRET}], calendar={"enabled": True, "hours": "Mon-Fri 8am-5pm"},
             telephony={"phone_number": f"+1214555020{db.tenants.count_documents({})}", "enabled": True,
                        "flow": {"ring_numbers": [], "ring_seconds": 5, "rounds": 1}}, **profile.pop("tenant", {}))
    db.tenants.insert_one(t)
    fields = {"business_name": name, "phone": OFFICE, "on_call_phone": ON_CALL, "email": "owner@summitroofing.example",
              "office_hours": "Mon-Fri 8am-5pm", **profile}
    db.profiles.insert_one({"_id": t["_id"], "review": [], "fields": {k: {"value": v, "origin": "owner_edit", "pinned": True} for k, v in fields.items()}})
    knowledge.refresh_bank(t["_id"])
    db.answer_bank.update_many({"tenant_id": t["_id"], "status": "suggested"}, {"$set": {"status": "approved"}})
    knowledge.invalidate(t["_id"])
    return t

keep = ("years_in_business", "service_area", "services_offered", "services_not_offered", "free_estimate", "insured", "emergency_available")
roofer = business("Summit Roofing", **{k: demo.PROFILE[k] for k in keep if k in demo.PROFILE})
agency = business("Summit Studio", tenant={"category": "software"})         # not a trade


class Visitor:
    """Somebody on the website, typing into the widget."""
    n = 0

    def __init__(self, tenant):
        Visitor.n += 1
        self.t, self.id, self.conv, self.replies = tenant, f"visitor-{Visitor.n}", None, []
        cfg = web.get(f"/api/widget/{tenant['public_key']}/config", headers={"Origin": SITE})
        self.config, self.headers = cfg.json(), {"Origin": SITE, "X-VA-Session": cfg.json().get("session", "")}

    def say(self, text):
        r = web.post(f"/api/widget/{self.t['public_key']}/chat", headers=self.headers,
                     json={"visitor_id": self.id, "text": text, "conversation_id": self.conv})
        assert r.status_code == 200, (r.status_code, r.text[:300])
        self.conv = r.json()["conversation_id"]
        self.replies.append(r.json()["reply"])
        return self.replies[-1]

    def doc(self):
        return db.conversations.find_one({"_id": self.conv})


ANSWERS = {"name": "Dana Cole", "phone": "214 555 0177", "postcode": "75201", "address": "12 Elm Street, Dallas", "job": "the whole roof",
           "urgency": "this month", "property_type": "house", "storeys": "2", "insurance": "no", "heard_from": "Facebook", "email": "dana@example.com"}


def give_details(say, state, last, most=16):
    """Answer whatever is asked until nothing is. A visitor takes the first time they're offered. -> what was asked"""
    asked = []
    for _ in range(most):
        st = state()
        if st.get("flow") != "qualify" or not st.get("pending"):
            return asked, last
        asked.append(st["pending"])
        last = say(ANSWERS.get(st["pending"], "the first one please"))
    return asked, last


def booked(conv_id):
    return db.bookings.find_one({"conversation_id": conv_id})


kinds = lambda r: [a["type"] for a in r.get("actions") or []]   # noqa: E731

# ---------- the plan itself ----------
v = Visitor(roofer)
ok(twilio.ready(roofer) and widget.call_enabled(roofer) and bool(v.config.get("session")),
   "a Pro customer has what the promises need: calls on the website and a number to ring the team from")

db.platform_settings.delete_one({"_id": "migration_pro_calls"})      # a Pro plan saved before calls were part of it
old = {"features": ["chat", "booking", "human_handover"], "tagline": "Ours", "limits.call_minutes_per_month": 0}
db.db.plans.update_one({"_id": "pro"}, {"$set": old})
plans.seed_defaults()
pro = db.db.plans.find_one({"_id": "pro"})
ok({"live_calls", "phone_number", "call_transfer"} <= set(pro["features"]) and pro["tagline"] == "Ours"
   and pro["limits"]["call_minutes_per_month"] == plans.PRO_CALL_MINUTES, "a Pro plan saved earlier gets them too, and keeps its own wording")
db.db.plans.update_one({"_id": "pro"}, {"$pull": {"features": "live_calls"}})
plans.seed_defaults()
ok("live_calls" not in db.db.plans.find_one({"_id": "pro"})["features"], "once: taking one off the plan later sticks")
db.db.plans.update_one({"_id": "pro"}, {"$addToSet": {"features": "live_calls"}})

# ---------- 1. a question is answered correctly ----------
r = v.say("How long have you been in business?")
ok("18" in r["text"] and r["path"] != "fallback", f"1. a question is answered from the business's own facts ({r['text'][:80]!r})")
r = v.say("Do you do solar panels?")
ok("don't do solar" in r["text"].lower() or "no, we don't" in r["text"].lower(), f"1. and work they don't do gets a plain no ({r['text'][:80]!r})")

# ---------- 2. a hot lead rings the phone ----------
hot = Visitor(roofer)
r = hot.say("I need a new roof")
ok("call_offer" in kinds(r) and "Call the team" in r["text"] and hot.doc()["state"].get("call_offer") == OFFICE,
   f"2. 'I need a new roof' in the chat is offered the team straight away, not a form ({r['text'][:80]!r})")
quote = Visitor(agency)
r = quote.say("I'd like a quote please")
ok("call_offer" in kinds(r), f"2. so is someone asking any other kind of business for a quote ({r['text'][:80]!r})")
book = Visitor(agency)
r = book.say("I'd like to book an appointment")
ok("call_offer" not in kinds(r) and book.doc()["state"].get("flow") == "qualify", "2. but someone asking to be booked in is booked in")
off = {**roofer, "forwarding": {**roofer["forwarding"], "live_hot_leads": False}}
r = respond(off, new_conversation(off, "chat", "v-off"), "I need a new roof", "chat", True)
ok(not kinds(r), "2. with hot leads switched off in Call forwarding, it isn't offered")
spoken = new_conversation(roofer, "voice", "v-spoken")
r = respond(roofer, spoken, "I need a new roof", "voice", False)
ok("forward" in kinds(r) and "putting you through" in r["text"], f"2. said on a call, they're put through there and then ({r['text'][:80]!r})")
asked = new_conversation(roofer, "voice", "v-asked")
r = respond(roofer, asked, "Can I speak to someone?", "voice", False)
ok("forward" in kinds(r), "2. asking for a person on a call gets one the first time")
# a business that saved the old rule (wait for a second request): never "I can't connect you" when it can
waits = {**roofer, "forwarding": {**roofer["forwarding"], "rules": [
    {**x, "min_human_requests": 2} if x["intents"] == ["human"] else x for x in roofer["forwarding"]["rules"]]}}
twice = new_conversation(waits, "voice", "v-twice")
r1, r2 = (respond(waits, twice, x, "voice", False) for x in ("Can I speak to someone?", "yes please"))
ok("forward" not in kinds(r1) and "Shall I connect you now" in r1["text"] and "forward" in kinds(r2),
   f"2. a rule that waits for a second request offers it honestly, and a yes connects them ({r1['text'][:50]!r})")
guess = new_conversation(roofer, "voice", "v-guess")
r = respond(roofer, guess, "Can you read my number back?", "voice", False)
ok("forward" not in kinds(r), f"2. something that only sounds a bit like asking for a person never rings a phone by itself ({r['text'][:60]!r})")


class WebCall(webcall.Call):
    """The website call the "Call the team" button starts, without a browser or a voice."""
    def __init__(self, tenant, conv):
        self.tenant, self.conv, self.channel = tenant, conv, "voice"
        self.done, self.ending, self.speaking_turn = asyncio.Event(), False, False
        self.said, self.sent, self.ended = [], [], None
        self.segmenter, self.bridge, self.forwarded = None, None, False

    async def say_line(self, text, path): self.said.append(text)
    async def send(self, evt): self.sent.append(evt)
    async def wait_played(self): pass
    async def play(self, *a, **k): return None
    async def audio_url(self, text): self.said.append(text); return "u"
    async def end(self, reason): self.ended = reason


async def press_call(conv_id, tenant, picked_up):
    """Press the button: the team's phone rings, and somebody presses 1 or it rings out. -> the call"""
    webcall.CONNECT_MIN_S = 0.1
    call = WebCall(tenant, db.conversations.find_one({"_id": conv_id}))
    before = len(dialled)
    task = asyncio.ensure_future(call.start_transfer())
    for _ in range(250):
        if len(dialled) > before and call.bridge:
            break
        await asyncio.sleep(0.02)
    bridge = call.bridge
    if picked_up:
        bridge.accepted = f"CA{len(dialled)}"
        stream = Phone(bridge, tenant)
        await asyncio.wait_for(web_transfer.web_bridge(stream, tenant["_id"]), 5)
    else:
        from httpx import ASGITransport, AsyncClient
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://x.test") as http:
            await http.post(f"/api/twilio/web-leg?tenant={tenant['_id']}&b={bridge.id}&sig={twilio.link_token(tenant['_id'], bridge.id)}",
                            data={"CallSid": f"CA{len(dialled)}", "CallStatus": "no-answer"})
    await asyncio.wait_for(task, 10)
    return call


class Phone:
    """The team member's phone: connects, says nothing, hangs up."""
    def __init__(self, bridge, tenant):
        sid = bridge.accepted
        self.lines = [{"event": "connected"},
                      {"event": "start", "start": {"callSid": sid, "streamSid": "MZ1", "customParameters": {
                          "bridge": bridge.id, "token": twilio.stream_token(tenant["_id"], sid)}}}, {"event": "stop"}]

    async def accept(self): pass
    async def receive_text(self): return json.dumps(self.lines.pop(0))
    async def send_text(self, text): pass
    async def close(self, code=1000): pass


async def signed(request):
    return {k: str(x) for k, x in (await request.form()).items()}
twilio.verified_form = web_transfer.twilio.verified_form = signed

call = asyncio.run(press_call(hot.conv, roofer, picked_up=True))
ok(dialled == [OFFICE] and {"type": "hold", "status": "connected"} in call.sent and call.ended == "forwarded",
   f"2. pressing Call the team rings the office and they're connected ({dialled})")

# ---------- 3. nobody answers, so it books ----------
missed = Visitor(roofer)
missed.say("I need a new roof")
call = asyncio.run(press_call(missed.conv, roofer, picked_up=False))
said = " ".join(call.said)
ok("call" in said and "name" in said and call.ended is None and call.conv["state"].get("rang_team"),
   f"3. nobody picks up: the assistant is back on the call and asks for their details ({said[-90:]!r})")
asked, last = give_details(lambda text: respond(roofer, call.conv, text, "voice", False), lambda: call.conv["state"], None)
b = booked(missed.conv)
ok(b is not None and "booked" in kinds(last or {}), f"3. and the visit is booked ({b and b['start']}, asked for {asked})")
lead = db.leads.find_one({"conversation_id": missed.conv}) or {}
ok("new roof" in str((lead.get("fields") or {}).get("job")), f"3. with what they wanted in the first place on the lead ({(lead.get('fields') or {}).get('job')!r})")
r = respond(roofer, call.conv, "I need a new roof", "voice", False)
ok("forward" not in kinds(r), "3. and the team isn't rung again in that conversation")

# ---------- 4. an after-hours visitor books ----------
office_open[0] = False
late = Visitor(roofer)
rang = len(dialled)
r = late.say("I need a new roof")
ok("call_offer" not in kinds(r), f"4. after hours nobody's phone is offered ({r['text'][:80]!r})")
if late.doc()["state"].get("flow") != "qualify":
    r = late.say("yes please")
asked, last = give_details(late.say, lambda: late.doc()["state"], r)
b = booked(late.conv)
ok(b is not None and "booked" in kinds(last) and len(dialled) == rang, f"4. and the visit is booked for them ({b and b['start']})")
got = lambda event, conv: [h["data"] for h in hooks if h["event"] == event and (   # noqa: E731
    h["data"].get("conversation_id") == conv or db.bookings.find_one({"_id": h["data"].get("booking_id"), "conversation_id": conv}))]
ok(len(got("booking.created", late.conv)) == 1, "4. and the booking is sent on to the business's other systems")

# ---------- 5. an unknown question is offered a person ----------
office_open[0] = True
lost = Visitor(roofer)
r = lost.say("Do your crews have a favourite baseball team?")
ok(any(w in r["text"].lower() for w in ("call you back", "the team", "contact you")) and "baseball" not in r["text"].lower(),
   f"5. a question it has no answer to isn't guessed at: a person is offered ({r['text'][:110]!r})")
r = lost.say("yes please")
ok(lost.doc()["state"].get("flow") == "qualify" or "call_offer" in kinds(r) or "handover" in kinds(r),
   f"5. and a yes gets one ({r['text'][:80]!r})")

# ---------- 6. a lead is saved and the team is alerted ----------
lead = db.leads.find_one({"conversation_id": late.conv}) or {}
f = lead.get("fields") or {}
ok(f.get("name") == "Dana Cole" and "2145550177" in "".join(c for c in str(f.get("phone")) if c.isdigit()),
   f"6. the lead is saved with a name and a number ({f.get('name')}, {f.get('phone')})")
ok([h["fields"].get("name") for h in got("lead.created", late.conv)] == ["Dana Cole"], "6. and sent on to the business's other systems")
alerts = list(db.outbox.find({"conversation_id": late.conv}))
mail = [m for m in alerts if m["channel"] == "email" and m["to"] == "owner@summitroofing.example" and "Dana" in m["subject"] + m["body"]]
ok(bool(mail), f"6. the owner is emailed about it ({[m['subject'][:60] for m in mail]})")
notify.work_once()
mine = [x for x in texts if "Dana" in x["Body"]]
ok(bool(mine) and all(x["To"] == OFFICE and x["From"] == roofer["telephony"]["phone_number"] for x in mine) and all(len(x["Body"]) <= 320 for x in texts),
   f"6. and the team gets a text, from the business's own number ({mine[0]['Body'][:90] if mine else None!r})")
ok(all("".join(c for c in x["To"] if c.isdigit())[-10:] != "2145550177" for x in texts)
   and db.outbox.count_documents({"channel": "sms", "subject": "Booking confirmed", "status": {"$ne": "logged"}}) == 0,
   "6. texts only ever go to the team, never to the visitor")

# texts: when they can't or shouldn't go out
none = {**roofer, "_id": "t_none", "telephony": {}}
db.outbox.delete_many({})
send = lambda t, to=OFFICE, team=True: db.outbox.find_one({"_id": notify.send(t, "sms", to, "s", "b", team=team)})["status"]   # noqa: E731
ok([send(none), send(roofer, team=False), send(roofer, to=roofer["telephony"]["phone_number"]), send(roofer)] == ["logged"] * 3 + ["queued"],
   "6. no number here, not for the team, or the assistant's own number: kept on record, not sent")
was, notify.TEXTS_A_DAY = notify.TEXTS_A_DAY, 2
ok([send(roofer), send(roofer)] == ["queued", "logged"], "6. and a day's texts for one business are limited")
notify.TEXTS_A_DAY = was
twilio._api_result = lambda *a, **k: (None, "Twilio HTTP 400: The number isn't a mobile")
notify.work_once()
failed = db.outbox.find_one({"channel": "sms", "status": "error"})
ok(bool(failed) and "isn't a mobile" in failed["error"] and not db.outbox.find_one({"channel": "sms", "status": {"$in": ["queued", "sending"]}}),
   "6. a text the phone company refuses is marked failed with the reason, not retried forever")
db._client.drop_database("va_test_six_scenarios")
