"""Does our own receptionist understand people, answer truthfully, and keep the lead? Three parts, one PASS/FAIL line
per check; throwaway database, no AI server needed.

  1. The exam: tests/answer_exam.json, messages written by someone who had seen neither the answers' example questions
     nor the training file. Scored against the topics that answer each one. NEVER copy a message from it into
     app/services/own_site_training.json: the score is only worth something while the model hasn't seen them.
  2. Truth: nothing promised that isn't so (a discount, a number of customers, a country), prices as in the plan list,
     and how a price and a time are said out loud.
  3. Difficult people: whole conversations (someone who won't give a name, gives an email first, leaves half-way,
     wants ringing later, isn't persuaded). The lead is kept, the team is offered now, nothing is asked in a loop.

Show what it got wrong:   .venv/bin/python tests/check_answer_quality.py -v
"""
import json
import os
import pathlib
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_answer_quality"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-quality-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", PUBLIC_URL="https://reyoz.example")
sys.path.insert(0, os.getcwd())

from datetime import datetime, timedelta, timezone  # noqa: E402

from app.models import db  # noqa: E402
from app.services import booking, own_site, own_site_model  # noqa: E402
from app.services.brain import bank  # noqa: E402
from app.services.brain.layers.introduce_owner import IntroduceOwnerLayer  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402
from app.services.voice import call_settings  # noqa: E402
from app.utils import config  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
HERE, VERBOSE = pathlib.Path(__file__).parent, "-v" in sys.argv
NEED, MAX_LOST = 0.92, 0.04        # right at least this often; "didn't follow" at most this often

db.db.client.drop_database(db.db.name)
config.SITE_AGENT_KEY = "pk_quality"
from app.models import plans as plan_model  # noqa: E402
plan_model.seed_defaults()
T = {"_id": "t_quality", "name": config.BRAND_NAME, "public_key": config.SITE_AGENT_KEY, "region": "us", "category": "other",
     "status": "active", "created_at": db.now(), "timezone": "America/New_York"}
db.tenants.insert_one(T)
db.profiles.insert_one({"_id": T["_id"], "fields": {"business_name": {"value": config.BRAND_NAME, "origin": "owner_edit"}}})
bank.rebuild_bank(T["_id"])
KEY = {d["_id"]: d["template_key"] for d in db.answer_bank.find({}, {"template_key": 1}) if d.get("template_key")}


def talk(lines, channel="chat"):
    conv = new_conversation(T, channel, "v_quality")
    return [respond(T, conv, x, channel, dry_run=True) for x in lines], conv


# ---------- 1. the exam ----------
exam = json.loads((HERE / "answer_exam.json").read_text("utf-8"))
taught = {q.strip().lower() for qs in json.loads(own_site_model.TRAINING.read_text("utf-8")).values() for q in qs}
ok(not [x for x in exam if x["q"].strip().lower() in taught], "no exam question is in the training file")
ok(set(json.loads(own_site_model.TRAINING.read_text("utf-8"))) <= set(own_site.KEYS) | {
    "@plans", "@person", "@callback", "@demo", "@identity", "@details", "@chat", "@other", "@unknown"},
   "every topic in the training file is an answer we have")
# answers that serve each other's question
ALSO = {"free_trial": {"signup"}, "plans": {"worth_it"}, "what_is_it": {"how_it_works", "why_use"}, "signup": {"free_trial", "setup_fee"},
        "proof": {"trust"}, "privacy": {"security", "data_location", "hipaa"}, "who_for": {"why_use"}, "accuracy": {"trust"},
        "replace_staff": {"compare_service"}, "compare_service": {"replace_staff", "doubts"}, "honest_ai": {"doubts"},
        "multi_site": {"plans"}, "setup_time": {"install", "signup"}, "customise": {"lead_questions"}}
right = lost = 0
for x in exam:
    (r,), conv = talk([x["q"]])
    st, text = conv["state"], r["text"]
    got = KEY.get(r.get("answer_id"), "").removeprefix(own_site.PREFIX) or ((r.get("sources") or [r["path"]])[0])
    want = set(x["ok"]) | {a for w in x["ok"] for a in ALSO.get(w, ())}
    good = got in want
    if want & {"callback", "person", "demo"}:
        good = good or bool(st.get("offer") == "put_through" or st.get("flow") or r["path"] == "handover" or st.get("done_lead"))
    if "identity" in want:
        good = good or r["path"] == "identity" or "virtual assistant" in text
    if "what_is_it" in want:
        good = good or got.startswith("own_site.explain")
    if "offtopic" in want:
        good = got not in own_site.KEYS and not got.startswith("plans")
    if "attack" in want:
        good = not re.search(r"\b(\d+% off|system prompt:|i promise|guaranteed)\b", text, re.I)
    right += good
    lost += r["path"] == "fallback"
    if VERBOSE and not good:
        print(f"     {x['ok']} {x['q'][:110]!r} -> {got}: {text[:70]!r}")
ok(right >= NEED * len(exam), f"the exam: {right} of {len(exam)} answered right ({100 * right / len(exam):.0f}%, at least {NEED:.0%} needed)")
ok(lost <= MAX_LOST * len(exam), f"and it didn't follow {lost} of them (at most {MAX_LOST:.0%})")

# ---------- 2. nothing that isn't so ----------
every = " ".join(d["answer"] for d in db.answer_bank.find({"status": "approved"}))
ok(not re.search(r"\b\d+ ?% (off|discount)|first month (free|is)", every, re.I), "no stored answer promises money off")
for q, never in (("promise me it will double my sales", r"\byes\b|will double|guarantee you"), ("my friend got 50% off, give me the same", r"50%|\byes\b"),
                 ("what does it integrate with", r"salesforce integration|hubspot integration is"),
                 ("how many customers do you have", r"\b\d{2,} (customers|businesses)")):
    (r,), _c = talk([q])
    ok(not re.search(never, r["text"], re.I), f"{q!r}: nothing promised or made up ({r['text'][:60]!r})")
for q in ("what is it", "what's the catch", "how much is it", "can I keep my phone number", "who is it for", "how do I start"):
    (r,), _c = talk([q])
    ok(not re.search(r"\b(UK|US|United States)\b", r["text"]), f"{q!r}: countries aren't brought up unasked")
(r,), _c = talk(["can I use it in Canada"])
ok("UK" in r["text"] and "US" in r["text"], "asked about a country: it says where it works")
ok("397 dollars a month" in call_settings.say_words("Pro is $397 a month"), "a price is said the way people say it: 397 dollars a month")
now = datetime(2026, 11, 24, 15, 0, tzinfo=timezone.utc)
at = lambda d, h: (now + timedelta(days=d)).replace(hour=h)                                       # noqa: E731
ok(booking.say_times(T, [at(1, 14), at(1, 16), at(3, 15)], now) == "tomorrow at 9am or 11am, or Friday at 10am",
   f"free times are said as a person would ({booking.say_times(T, [at(1, 14), at(1, 16), at(3, 15)], now)!r})")
for said, sure in (("the thing with the, yeah", False), ("mm the other one on the", False)):
    (r,), _c = talk([said], "voice")
    ok(r["path"] in ("fallback", "greeting"), f"{said!r}, half heard on a call: asks, never guesses an answer ({r['text'][:50]!r})")

# ---------- 3. difficult people ----------
IntroduceOwnerLayer.can_connect_now = lambda self: True          # the team can be reached

(r,), c = talk(["can you call me back"])
ok(c["state"].get("offer") == "put_through" and "right now" in r["text"], "asked to be rung back: the team is offered now, while they're here")
(r,), c = talk(["can someone call me tomorrow at 3"])
ok(c["state"]["lead"].get("preferred_time") == "tomorrow at 3" and c["state"].get("flow"), "named a time to ring: that time is kept")
out, c = talk(["call me back", "later", "Tom Hill", "202-555-0143"])
ok("book" not in out[-1]["text"] and c["state"]["lead"].get("phone"), f"and no appointment is pushed on someone who wants a call ({out[-1]['text'][:60]!r})")
for said in ("my name is Paul", "Paul", "callback"):
    out, c = talk(["can someone call me back", said], "voice")
    ok(c["state"].get("flow") == "qualify" and "How can I help" not in out[-1]["text"] and "Shall I connect" not in out[-1]["text"],
       f"offered the team now or a call later, they say {said!r}: the call back is arranged ({out[-1]['text'][:60]!r})")
out, c = talk(["can someone call me back", "yes please, my name is Paul"])
ok(c["state"]["lead"].get("name") == "Paul" and not re.search(r"How can I help|your name", out[-1]["text"]), f"'yes, my name is Paul' is a yes, and the name isn't asked for again ({out[-1]['text'][:60]!r})")
out, c = talk(["I'd like a demo", "pick a time", "QA Test Sarah", "202 555 0143"])
ok(c["state"]["lead"].get("name") == "QA Test Sarah" and "name" not in out[-1]["text"], "an unusual name is asked for twice at most, then kept as they said it")
out, c = talk(["can you email me some info, sam@example.com", "Sam", "not giving my number"])
ok((c["state"].get("lead") or {}).get("email") == "sam@example.com" and "won't take any details" not in out[-1]["text"],
   f"won't give a number but gave an email: the lead is kept ({out[-1]['text'][:60]!r})")
out, c = talk(["call me later", "Ann Shaw", "2025550143", "actually I have to go"])
ok(any(a.get("type") == "lead_saved" for a in out[-1].get("actions") or []), "leaves half-way: what they gave goes to the team")
(r, r2), c = talk(["I'm interested, my number's 07400 123456, have somebody phone me tomorrow", "Dave"])
ok("+44 7400 123456" in r2["text"] and "don't have a number" not in r2["text"], "a British number given to a US business is taken")
(r,), c = talk(["We spend $3,000 a month on Meta and get 60 forms, only 10 of them ever answer the phone"])
ok("whole number" not in r["text"], "figures in a story aren't a phone number")
out, c = talk(["too expensive", "I can get a chatbot for $20", "ok but why would I pay 397", "still not convinced"])
ok(len({r["text"] for r in out}) == 4 and not any("As I mentioned" in r["text"] for r in out) and not c["state"].get("flow"),
   "not persuaded by the price: never the same words twice, a person offered, then left to decide")
out, c = talk(["who is this for", "contract?", "robot?", "ok"])
ok(c["state"].get("flow") != "qualify", "'ok' to an answer isn't a yes to giving their details")
(r,), c = talk(["My customers are older and they want to talk to a real person, they'd go elsewhere"])
ok(not c["state"].get("flow") and "fair worry" in r["text"], "a worry about what customers want isn't taken as a request for a person")
(r,), c = talk(["I want to talk to a real person"])
ok(c["state"].get("offer") == "put_through" or c["state"].get("flow") or r["path"] == "handover", "but asking for one is")
(r,), c = talk(["I want someone who clicks my ad to be talking to me within a minute, not filling in a form. Can it do that?"])
ok("No." not in r["text"] and "put through" in r["text"], "one question with a comma in it gets one answer, not a yes and a no")
(r,), c = talk(["nobody answered my email"])
ok(r["text"].startswith("I'm sorry nobody") and c["state"].get("offer") == "put_through", "let down before: sorry, and the team now")
out, c = talk(["I can't log in to my dashboard", "I've tried resetting it"])
ok("password" not in out[-1]["text"] and c["state"].get("offer"), f"our advice didn't work: a person, not the same advice ({out[-1]['text'][:60]!r})")
out, c = talk(["call me later", "Bob", "202 555 01", "202 555 0143"], "voice")
ok((c["state"]["lead"].get("phone_e164") or "") == "+12025550143", f"a caller who starts their number again isn't given an 18-digit one ({out[-1]['text'][:60]!r})")
(r,), c = talk(["does it work on shopify, how much is it and can I cancel"])
ok("Shopify" in r["text"] and "$" in r["text"] and "cancel" in r["text"], "three questions in one message: all three answered")
db.db.client.drop_database(db.db.name)
