"""Voice call settings (app/voice/call_settings.py, Platform admin -> Voice calls): words the voice says wrongly are
said as the admin wrote them ("SaaS" -> "sass"), only in the audio, and changing one records only the sentences that use
it again; when the caller goes quiet the assistant checks in the set number of times, then says goodbye and ends the
call, and any sound from the caller starts the count again. A stand-in database and connection, a fake clock: no models."""
import asyncio
import os
import sys
import tempfile
import time as _time

os.environ["MONGO_DB"] = "va_test_callsettings"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-callsettings-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", SESSION_SECRET="test-secret")
sys.path.insert(0, os.getcwd())

from app.http.controllers import call as live  # noqa: E402
from app.services.voice import call_settings as cs  # noqa: E402
from app.services.voice import tts
from app.http.controllers import twilio  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
store = {}


class Coll:
    def find_one(self, q, p=None):
        return store.get("doc")

    def replace_one(self, q, d, upsert=False):
        store["doc"] = d


cs.db.db = {cs.COLLECTION: Coll()}

# ---------- pronunciations ----------
say = cs.say_words
ok(say("We're a SaaS company.") == "We're a sass company." and say("saas and SAAS") == "sass and sass",
   "SaaS is said \"sass\", in any case")
ok(say("Open 24/7, e.g. weekends.") == "Open twenty-four seven, for example weekends." and say("Saasy") == "Saasy",
   "24/7 and e.g. read out; only whole words change")
before = tts.audio_key("af_heart", "We're a SaaS company.")
plain = tts.audio_key("af_heart", "We fix roofs.")
cs.save_settings({"pronunciations": [{"word": "SaaS", "say": "sass"}, {"word": "IT", "say": "I T"}, {"word": "Reyoz", "say": "ray-oz"},
                                     {"word": "x", "say": "x"}, {"word": "", "say": "y"}, {"word": "reyoz", "say": "dup"},
                                     {"word": "a\\b", "say": "c\\1"}]}, by="admin@x")
rows = store["doc"]["pronunciations"]
ok([r["word"] for r in rows] == ["SaaS", "IT", "Reyoz", "a\\b"], f"saved without blanks, no-ops or repeats ({[r['word'] for r in rows]})")
ok(say("IT support, and it works") == "I T support, and it works", "a word in capitals only matches in capitals (\"it\" is left alone)")
ok(say("Call Reyoz") == "Call ray-oz" and say("a\\b") == "c\\1", "the admin's own words, and a backslash is just a backslash")
ok(tts.audio_key("af_heart", "We fix roofs.") == plain and tts.audio_key("af_heart", "Call Reyoz.") != tts.audio_key("af_heart", "Call ray-ozz."),
   "the audio cache follows what's said: sentences without the words keep their recordings")
ok(tts.audio_key("af_heart", "We're a SaaS company.") == before == tts.audio_key("af_heart", "We're a sass company."),
   "same sounds, same recording (and a changed pronunciation is recorded again)")
ok("Call ray-oz" in twilio.say("Call Reyoz", {"region": "us"}), "what Twilio says on phone calls uses the list too")
ok(say("Great, I've booked you in for Mon Dec 14 at 12am.") == "Great, I've booked you in for Monday December 14 at 12am."
   and say("Mon 14 Dec at 12am") == "Monday 14 December at 12am"
   and say("Our office hours are Mon-Fri 8am-5pm, Sat 9am-12pm.") == "Our office hours are Monday to Friday 8am to 5pm, Saturday 9am to 12pm."
   and say("I sat 2 rows back in the sun 3 hours ago") == "I sat 2 rows back in the sun 3 hours ago",
   "abbreviated dates, weekdays and time ranges expand when spoken without altering normal words")
ok(store["doc"]["silence_checks"] == 2 and store["doc"]["updated_by"] == "admin@x", "the other settings keep their defaults")

s = cs.save_settings({"silence_first_s": 1, "silence_between_s": 999, "silence_checks": 9, "silence_prompts": ["  ", ""],
                      "silence_goodbye": " "})
ok(s["silence_first_s"] == 5 and s["silence_between_s"] == 60 and s["silence_checks"] == 5 and s["silence_prompts"] == cs.PROMPTS[:2]
   and s["silence_goodbye"] == cs.GOODBYE, "out-of-range numbers are kept in range; empty lines fall back to the defaults")


# ---------- when the caller goes quiet ----------
class FakeWS:
    def __init__(self):
        self.sent = []

    async def send_json(self, msg):
        self.sent.append(msg)


clock = [1000.0]
class FakeTime:                            # a fake clock for the call only (asyncio keeps the real one)
    def __getattr__(self, name):
        return getattr(_time, name)

    def monotonic(self):
        return clock[0]


live.time = FakeTime()
real_sleep = asyncio.sleep


def new_call():
    c = live.Call(FakeWS(), {"_id": "t_x", "name": "Reyoz", "region": "us", "voice": "af_heart"},
                  {"_id": "c_x", "messages": [], "state": {}})

    async def audio_url(text):
        return f"/media/t_x/{text}.wav"

    async def allowed():
        return True
    c.audio_url, c.still_allowed = audio_url, allowed
    return c


async def run(c, seconds, voice_at=()):
    """Run the watchdog for `seconds` of fake time; the client plays each line in 2 s; the caller speaks at voice_at."""
    log, t0 = [], clock[0]

    async def tick(n):
        clock[0] += 1
        for aid in list(c.outstanding):
            c.played(aid)
        if round(clock[0] - t0) in voice_at:
            c.last_activity, c.checks = clock[0], 0     # what on_audio does when the caller makes a sound
        if clock[0] - t0 >= seconds:
            c.finish("test")
        await real_sleep(0)
    asyncio.sleep = tick
    try:
        await c.watchdog()
    finally:
        asyncio.sleep = real_sleep
    for m in c.ws.sent:
        if m["type"] == "agent":
            log.append((m["path"], m["text"]))
    return log, c.end_reason


cs.save_settings({"silence_first_s": 8, "silence_between_s": 6, "silence_checks": 3,
                  "silence_prompts": ["Are you still there?", "Sorry, I can't hear you."], "silence_goodbye": "Goodbye for now."})
c = new_call()
c.last_activity = clock[0]
log, why = asyncio.run(run(c, 60))
ok([p for p, _ in log] == ["silence_check"] * 3 + ["silence_goodbye"] and why == "silence",
   f"3 check-ins, then the goodbye, then the call ends ({log}, {why})")
ok([t for _, t in log] == ["Are you still there?", "Sorry, I can't hear you.", "Sorry, I can't hear you.", "Goodbye for now."],
   "the lines in order; the last one again when there are more check-ins than lines")
ok(any(m["type"] == "end" and m["reason"] == "silence" for m in c.ws.sent)
   and [m["path"] for m in c.conv["messages"]] == ["silence_check"] * 3 + ["silence_goodbye"], "the client is told, and the transcript keeps the lines")

c = new_call()
c.last_activity = clock[0]
log, why = asyncio.run(run(c, 7))
ok(log == [] and why == "test", "nothing is said before the first wait is up")

c = new_call()
c.last_activity = clock[0]
log, why = asyncio.run(run(c, 22, voice_at={12}))
ok([p for p, _ in log][:1] == ["silence_check"] and why == "test" and len(log) == 2 and log[1][1] == "Are you still there?",
   f"the caller speaks after a check-in: the count starts again from the first line ({log})")
