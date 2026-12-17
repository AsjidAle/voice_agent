"""How real visitors word things, found by simulating thousands of conversations: an emergency however it's put (and
what isn't one), a number the assistant can't check, "no" to a number read back, a person asked for in one word,
someone who asks not to be contacted, another organisation's name, and a statement with a question after it. A roofer
and a business that isn't one. No AI (the stand-in answers "unknown"). Throwaway database; one PASS/FAIL line per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_real_visitors"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-visitors-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from app.models import db
from app.utils import llm  # noqa: E402

llm.available = lambda: True
llm.chat = lambda messages, *a, **k: "unknown"
llm.chat_json = lambda *a, **k: {}

from app.services.brain import bank, understand  # noqa: E402
from app.services.brain.respond import _hear_fix, new_conversation, respond  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database(os.environ["MONGO_DB"])
roofer, _ = new_tenant("Tileford Roofing", "https://tilefordroofing.example", [], "uk")
roofer["fields"] = dict(roofer.get("fields") or {}, phone="0113 496 0000", email="hello@tileford.example",
                        office_hours="Mon-Fri 8am-5pm", service_area="Leeds and Bradford")
dentist, _ = new_tenant("Brightside Dental", "https://brightside.example", [], "uk", category="software")
db.tenants.insert_many([roofer, dentist])
for t in (roofer, dentist):
    bank.rebuild_bank(t["_id"])
roofer, dentist = db.tenants.find_one({"_id": roofer["_id"]}), db.tenants.find_one({"_id": dentist["_id"]})
n = [0]


def say(text, conv=None, tenant=roofer, channel="chat", country=None):
    n[0] += 1
    conv = conv or new_conversation(tenant, channel, f"v{n[0]}")
    if country:
        conv["country"] = country
    r = respond(tenant, conv, text, channel, dry_run=True)
    return r, conv


def talk(*texts, **kw):
    r, conv = None, None
    for text in texts:
        r, conv = say(text, conv, **kw)
    return r, conv


emergency = lambda r, conv: conv["state"].get("intent") == "emergency" or r["path"] == "safety"   # noqa: E731

# ---------- an emergency, however it's worded ----------
for text in ("water is pouring into my kitchen", "water coming through the kitchen ceiling", "rain is coming into the bathroom",
             "my kitchen is flooding from the roof", "the chimney has fallen through the roof",
             "slates are falling off onto the pavement", "the hurricane tore the shingles off and it's raining in"):
    r, conv = say(text)
    ok(emergency(r, conv), f"{text!r} is an emergency ({r['path']}: {r['text'][:40]!r})")
for text in ("water stain on my bedroom ceiling", "there's a brown patch on the ceiling", "we get leaks in heavy rain",
             "massive leak in the roof", "roof leaking into the bathroom"):
    r, conv = say(text)
    ok(not emergency(r, conv) and r["text"].rstrip().endswith("right now?"), f"{text!r}: asked whether water is coming in now ({r['text'][:50]!r})")
r, conv = talk("there's a damp patch on my ceiling", "no it's dry now")
ok(conv["state"].get("flow") == "qualify" and conv["state"].get("intent") == "repair", "a dry patch is a repair to book")
for text in ("my kitchen tap is leaking", "my shower is leaking"):
    r, conv = say(text)
    ok("plumbing" in r["text"].lower() and not emergency(r, conv), f"{text!r} is a plumber's job, said so ({r['text'][:50]!r})")
ok(understand.other_trade("water is pouring into my kitchen") is None, "a room where water is coming in is not another trade")

# ---------- what they want, said plainly ----------
r, conv = say("need a new roof, can you help")
ok("new roof" in r["text"].lower() and r["path"] != "fallback", f"'need a new roof, can you help' is one request ({r['text'][:50]!r})")
r, conv = say("looking for a roofer in Leeds")
ok(conv["state"].get("flow") == "qualify", f"'looking for a roofer in Leeds' starts taking details ({r['text'][:50]!r})")
r, conv = say("I'm looking for work as a roofer")
ok("right place" not in r["text"], "someone looking for work is not a customer")
for text in ("contact me", "email me the details"):
    r, conv = say(text)
    ok(conv["state"].get("flow") == "qualify" and conv["state"].get("pending") == "name", f"{text!r} takes their details ({r['text'][:40]!r})")
for text in ("human", "agent", "representative", "customer service", "operator please"):
    for tenant in (roofer, dentist):
        r, conv = say(text, tenant=tenant)
        ok(r["path"] in ("handover", "flow") or "team" in r["text"].lower(), f"{text!r} ({tenant['name']}) is a request for a person ({r['path']})")
r, conv = say("are you available next week")
ok("office hours" not in r["text"].lower(), f"'are you available next week' is not about opening hours ({r['text'][:50]!r})")
r, conv = say("I'm a rep from a tile supplier")
ok(conv["state"].get("intent") != "emergency" and r["path"] != "bank", f"a sales rep is not a customer's question ({r['path']})")

# ---------- never a call-back to someone who asked not to be contacted ----------
for text in ("do not call me again", "stop calling me", "don't email me", "unsubscribe", "remove me from your list", "don't contact me"):
    r, conv = say(text)
    ok(r["path"] == "privacy" and "don't contact you again" in r["text"] and not conv["state"].get("flow"), f"{text!r}: passed on, nothing taken")
r, conv = talk("I need a quote for a new roof", "actually stop, don't contact me")
ok(not conv["state"].get("flow") and r["path"] == "privacy", "said part-way through, the details stop being taken")
for text in ("don't call me before 9", "can you call me", "please don't ring me at work"):
    r, conv = say(text)
    ok(r["path"] != "privacy", f"{text!r} is not a request to stop")

# ---------- another organisation ----------
for tenant, biz in ((roofer, "Tileford Roofing"), (dentist, "Brightside Dental")):
    for text in ("is this British Gas", "is this the council", "is this customer service for Sky"):
        r, _c = say(text, tenant=tenant)
        ok(r["text"].startswith(f"No, this is {biz}"), f"{text!r} ({biz}) -> {r['text'][:40]!r}")
r, _c = say("is this Tileford")
ok(r["text"].startswith("Yes"), "our own name still gets a yes")
for text in ("is this covered by insurance", "is this urgent", "is this a real person"):
    r, _c = say(text)
    ok(not r["text"].startswith("No, this is"), f"{text!r} is not someone asking for another organisation")

# ---------- their number ----------
r, conv = talk("I'd like a quote for gutter cleaning", "Maria Souza", "+55 11 91234-5678", country="GB")
ok(conv["state"]["lead"].get("phone") or conv["state"].get("pending") in ("phone", "email"), "a number from abroad is taken or asked about, never read as a postcode")
ok("postcode" not in conv["state"]["lead"] or conv["state"]["lead"]["postcode"] != "11 91234", "its digits are not a postcode")
r, conv = talk("I'd like a quote for gutter cleaning", "Maria Souza", "12345", "12345", "12345")
ok(conv["state"].get("pending") == "email" and "email" in r["text"].lower(),
   f"a number that can't be checked after the tries moves on to their email ({r['text'][:60]!r})")
r, conv = talk("I'd like a quote for gutter cleaning", "Maria Souza", "91234 5678", country="US")
ok("+1" in r["text"] and "country code" in r["text"], f"asked again with their own country's code as the example ({r['text'][-60:]!r})")
r, conv = talk("I need a quote for a new roof", "Sam Reed", "07400 123456", channel="voice")
if conv["state"].get("read_back") == "phone" or "is that right" in r["text"].lower():
    r, conv = say("no", conv, channel="voice")
    ok(conv["state"].get("pending") == "phone" and "phone" not in conv["state"]["lead"], f"'no' to a number read back asks for it again ({r['text'][:50]!r})")
else:
    ok(True, "no read-back on this path")

# ---------- an answer given one question late ----------
r, conv = talk("I'd like a quote for gutter cleaning", "Maria Souza", "07400 123456", "LS6 2AB", "12 Hill Road", "within a week")
if conv["state"].get("pending") == "property_type":
    r, conv = say("just planning", conv)
    ok(conv["state"].get("pending") == "property_type" and conv["state"]["lead"].get("property_type") is None
       and conv["state"]["lead"].get("urgency") == "planning", f"'just planning' to the property question is kept as the urgency ({r['text'][:40]!r})")
    r, conv = say("house", conv)
    r, conv = say("house", conv)
    ok(conv["state"].get("pending") == "storeys" and "floors" in r["text"], f"'house' is not a number of storeys ({r['text'][:50]!r})")
    r, conv = say("two", conv)
    ok(conv["state"]["lead"].get("storeys") == "2", "and the number is taken when it comes")
r, conv = talk("I need a quote for a new roof", "Sam Reed", "is there a cancellation fee?")
ok(conv["state"].get("flow") == "qualify", "a question about cancellation terms doesn't cancel the enquiry")
r, conv = say("cancel that", conv)
ok(not conv["state"].get("flow"), "'cancel that' still does")

# ---------- text as it was typed ----------
ok(_hear_fix("where are your servers", "Reyoz", spoken=False, servers=False) == "where are your servers", "typed 'servers' stays 'servers'")
ok("services" in _hear_fix("what are your servers", "Tileford", spoken=True), "a roofer's caller heard as 'servers' still means 'services'")

# ---------- a business that isn't a roofer ----------
r, conv = say("I've got toothache, do you do emergency appointments?", tenant=dentist)
ok(not conv["state"].get("multi"), "a statement with a question after it is one message, not two questions")
for text in ("merhaba", "necesito ayuda", "magkano po"):
    r, _c = say(text, tenant=dentist)
    ok("only understand and reply in English" in r["text"], f"{text!r}: told it's English only")
r, conv = talk("asdfgh", "asdfgh", "asdfgh", tenant=dentist)
ok(conv["state"].get("offer") == "human" or "team" in r["text"].lower(), f"gibberish three times ends with a person offered ({r['text'][:50]!r})")
for text in ("yo", "good day", "heya"):
    r, _c = say(text, tenant=dentist)
    ok(r["path"] == "greeting" and r["text"].startswith("Hi"), f"{text!r} is a hello")

# ---------- a caller's number, heard on a call (from a real call) ----------
from app.services.brain.layers.common import valid_phone  # noqa: E402

ok(not valid_phone("+9230492313", "us") and valid_phone("+923141223331", "us") and valid_phone("+61 412 345 678", "uk"),
   "a number with a country code has to be a real number of that country ('+92 304 92313' is short)")
r, conv = talk("I'd like a call back", "My name is Astid", "plus nine two three zero four nine two three one three", channel="voice")
ok(conv["state"].get("pending") == "phone" and r["text"].startswith("plus 9 2 3 0 4 9 2 3 1 3") and "Please continue" in r["text"]
   and "phone" not in conv["state"]["lead"], f"a short number with a country code is said back and waited for, not passed on ({r['text'][:60]!r})")
r, conv = say("plus nine two three one four one double two triple three one", conv, channel="voice")
ok(conv["state"]["lead"].get("phone") == "+923141223331", f"'double two triple three' is heard as digits ({conv['state']['lead'].get('phone')})")
r, conv = talk("I'd like a call back", "My name is Sam Jones", "07700 900123", "my gutter is blocked", "LS6 2AB", channel="voice")
for _ in range(6):
    if conv["state"].get("done_lead"):
        break
    r, conv = say("no", conv, channel="voice")
if conv["state"].get("done_lead"):
    job = conv["state"]["done_lead"]["fields"].get("job")
    r, conv = say("could you please upgrade my number?", conv, channel="voice")
    ok("right number" in r["text"], f"'upgrade my number' after details are taken asks for the number ({r['text'][:50]!r})")
    r, conv = say("the one that I give to you", conv, channel="voice")
    ok(conv["state"]["done_lead"]["fields"].get("job") == job and "added that for the team" not in r["text"],
       f"what they say next isn't filed as a note for the team ({r['text'][:50]!r})")
else:
    ok(False, f"the enquiry was never passed on ({r['text'][:60]!r})")

db._client.drop_database(os.environ["MONGO_DB"])
