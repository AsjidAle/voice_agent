"""Call recording (app/voice/recording.py): every browser and phone call is recorded, with the phone caller's place
noted (country, or US state from the area code); Twilio says the notice to phone callers first unless the platform
admin switched it off; the live call only appends bytes and notes events; afterwards the two sides line up as the
caller heard them (replies queue, a barge-in cuts the one playing and drops the rest), into an Opus file; playback
links are signed and expire. No database: settings, calls and files are stand-ins here."""
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SESSION_SECRET", "test-secret")
import numpy as np  # noqa: E402
from app.services.voice import recording as rec  # noqa: E402
from app.http.controllers import twilio  # noqa: E402  (before the stand-in database below)

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731


class FakeDB(dict):            # db.db.calls and db.db["recording_settings"], both ways
    def __getattr__(self, name):
        return self[name]

places = {n: rec.place_of(n) for n in ("+14155550123", "+13055550123", "+12065550123", "+15125550123", "+12125550123",
                                       "+18005550123", "+923001234567", "+442071234567", "+14165550123", "", "garbage")}
ok(places["+14155550123"] == "US-CA" and places["+13055550123"] == "US-FL" and places["+12065550123"] == "US-WA"
   and places["+15125550123"] == "US-TX" and places["+12125550123"] == "US-NY" and places["+923001234567"] == "PK"
   and places["+442071234567"] == "GB" and places["+14165550123"] == "CA" and places["+18005550123"] is None and places[""] is None and places["garbage"] is None,
   f"the caller's place from the number: US state by area code, else the country; toll-free and junk unknown ({places})")

store = {}
rec.db.db = FakeDB({"recording_settings": type("C", (), {"find_one": lambda self, q: store.get("doc"),
                                                         "replace_one": lambda self, q, d, upsert: store.update(doc=d)})()})
biz = {"_id": "t1"}
web, tel, tx = rec.start(biz, "c1", "web_call"), rec.start(biz, "c2", "phone", "+14155550123"), rec.start(biz, "c3", "phone", "+15125550123")
ok(web and web.mode == "silent" and web.place == "browser" and tel and tel.place == "US-CA" and tel.mode == "notice"
   and tx.place == "US-TX", "every call is recorded: browser calls, and phone calls with the caller's place noted (California too)")
ok(rec.start(biz, None, "web_call") is None and rec.start(None, "c1", "web_call") is None, "nothing to record without a call")
s1 = rec.save_settings({"phone_notice": False, "notice_text": "  Calls are   recorded.  ", "retention_days": -5, "junk": 1})
ok(s1 == {"phone_notice": False, "notice_text": "Calls are recorded.", "retention_days": 0} and rec.phone_notice() is None
   and rec.start(biz, "c4", "phone", "+15125550123").mode == "silent", "the notice switched off: settings saved, nothing said")
rec.save_settings({"phone_notice": True, "notice_text": ""})
ok(rec.phone_notice() == rec.NOTICE, "switched back on: the default notice")

xml = twilio._with_notice(twilio.twiml("<Connect><Stream url=\"wss://x\"></Stream></Connect>"), {"region": "us"})
ok(xml.index("<Say") < xml.index("<Connect>") and "may be recorded for quality purposes" in xml,
   "phone: Twilio says the notice before the call reaches the assistant")
rec.save_settings({"phone_notice": False})
ok("<Say" not in twilio._with_notice(twilio.twiml("<Hangup/>"), {}), "and says nothing when it's switched off")

r = rec.Recorder("t1", "c1", "web_call", "silent", "browser")
t = time.perf_counter()
for _ in range(5000):
    r.heard(b"\x01\x00" * 320)          # 5000 frames of 20 ms = 100 s of audio
per_frame_us = (time.perf_counter() - t) / 5000 * 1e6
ok(len(r.caller) == 5000 * 640 and per_frame_us < 20, f"the live call only appends: {per_frame_us:.2f} µs a frame")
r.closed = True
r.heard(b"\x01\x00")
ok(len(r.caller) == 5000 * 640, "nothing is added after the call is handed over")

SR = rec.SR
lens = {"a": SR * 2, "b": SR * 2, "c": SR}
plan = rec.timeline([("play", 0.0, "a"), ("play", 0.1, "b"), ("stop", 2.5), ("play", 5.0, "c")], lens.__getitem__)
ok(plan == [(0, "a", SR * 2), (SR * 2, "b", SR // 2), (SR * 5, "c", SR)],
   f"replies queue one after another; a barge-in at 2.5 s cuts the one playing; the next starts when sent ({plan})")
plan = rec.timeline([("play", 0.0, "a"), ("play", 0.0, "b"), ("stop", 1.0)], lens.__getitem__)
ok(plan == [(0, "a", SR)], f"a barge-in drops replies that hadn't started ({plan})")

tmp = Path(tempfile.mkdtemp())
rec.DIR = tmp
pushed = []
rec.db.db = FakeDB({"calls": type("C", (), {"find_one": lambda self, q, p=None: {"recordings": [{"file": "x"}] if pushed else []},
                                     "update_one": lambda self, q, u: pushed.append(u),
                                     "find": lambda self, q, p=None: []})()})
tone = (np.sin(np.arange(SR) * 2 * np.pi * 440 / SR) * 8000).astype(np.int16)
rec._clip = lambda url: tone
r = rec.Recorder("t1", "c1", "web_call", "silent", "browser")
r.caller += (np.ones(SR * 3, dtype=np.int16) * 100).tobytes()
r.events = [("play", 0.5, "/media/x.wav")]
entry = rec.save(r)
f = tmp / "t1" / "c1.ogg"
ok(entry and f.is_file() and f.stat().st_size > 1000 and entry["seconds"] == 3.0 and pushed[0]["$push"]["recordings"]["file"] == "t1/c1.ogg"
   and not list((tmp / "t1").glob("*.pcm")), f"saved as Opus, caller and assistant on two channels, recorded on the call ({entry and entry['bytes']} bytes)")
entry2 = rec.save(r)
ok(entry2["file"] == "t1/c1-2.ogg", "a second part of the same call (after ringing the team) doesn't overwrite the first")

url = rec.link("t1/c1.ogg")
q = dict(x.split("=") for x in url.split("?", 1)[1].split("&"))
ok(rec.file_for("t1/c1.ogg", q["exp"], q["sig"]) == f.resolve() and rec.file_for("t1/c1.ogg", q["exp"], "0" * 32) is None
   and rec.file_for("t1/c1.ogg", "1", rec._sig("t1/c1.ogg", 1)) is None and rec.file_for("../../etc/passwd", q["exp"], q["sig"]) is None,
   "playback links: signed, expiring, and only for recordings")
rec.delete_tenant("t1")
ok(not (tmp / "t1").exists(), "erased with the business")

# ---------- the copy in a private R2 bucket ----------
from app.utils import object_storage  # noqa: E402

os.environ.update(RECORDINGS_R2_BUCKET="reyoz-recordings", RECORDINGS_R2_ACCESS_KEY_ID="k", RECORDINGS_R2_SECRET_ACCESS_KEY="s",
                  RECORDINGS_R2_ACCOUNT_ID="acct")
bucket, sent = {}, []


class R:
    def __init__(self, code, content=b""):
        self.status_code, self.content, self.text = code, content, ""


def fake_request(method, provider, s, key, data=b"", extra=None):
    sent.append((method, s["bucket"], key, extra or {}))
    if method == "PUT":
        bucket[key] = data
        return R(200)
    if method == "GET":
        return R(200, bucket[key]) if key in bucket else R(404)
    bucket.pop(key, None)
    return R(204)


object_storage._request = fake_request
calls = {"c9": {"_id": "c9", "tenant_id": "t9", "recordings": []}}


class Calls:
    def find_one(self, q, p=None):
        return calls.get(q.get("_id")) or {}

    def update_one(self, q, u):
        if "$push" in u:
            calls[q["_id"]]["recordings"].append(dict(u["$push"]["recordings"]))
        for c in calls.values():
            for e in c["recordings"]:
                if e["file"] == q.get("recordings.file"):
                    e["r2"] = u["$set"]["recordings.$.r2"]

    def find(self, q, p=None):
        rows = [c for c in calls.values() if q.get("tenant_id") in (None, c["tenant_id"])]
        return type("Cur", (), {"limit": lambda self, n: rows, "__iter__": lambda self: iter(rows)})()


rec.db.db = FakeDB({"calls": Calls(), "recording_settings": type("C", (), {
    "find_one": lambda self, q: store.get("doc"), "replace_one": lambda self, q, d, upsert: store.update(doc=d)})()})
r = rec.Recorder("t9", "c9", "phone", "notice", "US-TX")
r.caller += (np.ones(SR * 2, dtype=np.int16) * 100).tobytes()
entry = rec.save(r)
put = [x for x in sent if x[0] == "PUT"]
ok(put and put[0][1] == "reyoz-recordings" and put[0][2] == "recordings/t9/c9.ogg" and put[0][3].get("Cache-Control") == "private, no-store"
   and bucket["recordings/t9/c9.ogg"] == (tmp / "t9" / "c9.ogg").read_bytes() and calls["c9"]["recordings"][0].get("r2") == "recordings/t9/c9.ogg",
   "each recording is copied to the private recordings bucket (not the public media one) and noted on the call")
calls["c9"]["recordings"][0].pop("r2")
ok(rec.upload_pending() == 1 and calls["c9"]["recordings"][0].get("r2"), "a copy that failed is made by the hourly sweep")
(tmp / "t9" / "c9.ogg").unlink()
u = rec.link("t9/c9.ogg")
q = dict(x.split("=") for x in u.split("?", 1)[1].split("&"))
got = rec.file_for("t9/c9.ogg", q["exp"], q["sig"])
ok(got and got.is_file() and got.read_bytes() == bucket["recordings/t9/c9.ogg"], "missing from the server (a new one): played from R2")
rec.delete_tenant("t9")
ok("recordings/t9/c9.ogg" not in bucket and not (tmp / "t9").exists(), "deleting the business deletes the R2 copy too")
for k in ("RECORDINGS_R2_BUCKET",):
    os.environ.pop(k)
ok(rec.r2() is None and rec.upload_pending() == 0, "without the bucket set: kept on the server only, nothing tried")

rec.save_settings({"phone_notice": True, "notice_text": "Thanks for calling {business_name}. This call may be recorded."})
twilio.audio_cache._fields = lambda t: {"business_name": "Tileford Roofing"}
xml = twilio._with_notice(twilio.twiml("<Connect/>"), {"region": "us", "name": "x"})
ok("Thanks for calling Tileford Roofing. This call may be recorded." in xml, "the notice can name the business: {business_name}")
