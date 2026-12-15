"""What the QA audit of December 2026 found (REYOZ_QA_AUDIT_REPORT.md, DEF-01 to DEF-10), each as a check: a rep's
POSTs, deleting a conversation leaves nothing of the customer behind, prices that can't be, the page's scripts and
headers, the widget's install ping, a caller who speaks at once, price wording, cancelling, and empty input.
Throwaway database; prints one PASS/FAIL line per check (tests/run.py)."""
import os
import pathlib
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_qa_audit"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-qa-audit-")
os.environ.update(PUBLIC_SIGNUP="1", VOICE_WARM="0", DEMO_ENABLED="1", LLM_URL="http://127.0.0.1:9/v1",
                  PUBLIC_URL="https://reyoz.example")
for k in ("ADMIN_BOOTSTRAP_TOKEN", "BREVO_API_KEY", "SMTP_URL", "RESEND_API_KEY", "R2_BUCKET"):
    os.environ.pop(k, None)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.utils import auth, embed
from app.models import db
from app.services import demo, notify, pricing  # noqa: E402
from app.main import app  # noqa: E402

db._client.drop_database("va_test_qa_audit")
db.ensure_indexes()
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
c = TestClient(app)
ROOT = pathlib.Path(os.getcwd())

def body(r):
    j = r.json()
    return j.get("data", j) if isinstance(j, dict) else j


# ---------- DEF-01: what a rep may POST ----------
need = auth.needed_role
for path in ("/api/admin/calendar/time-off", "/api/admin/calendar/google/order", "/api/admin/calendar/google/x/disconnect",
             "/api/admin/calendar/google/x/test", "/api/admin/calendar/check", "/api/admin/price-gaps/resolve",
             "/api/admin/coverage", "/api/admin/something/new"):
    ok(need("POST", path) == "manager", f"a rep can't POST {path}")
for path in ("/api/admin/handover/h1/claim", "/api/admin/handover/h1/message", "/api/admin/test/chat",
             "/api/admin/test/reset", "/api/admin/answers"):
    ok(need("POST", path) == "rep", f"a rep can still POST {path}")
ok(need("POST", "/api/admin/team/invite") == "owner" and need("DELETE", "/api/admin/answers/a1") == "owner"
   and need("PUT", "/api/admin/calendar") == "manager" and need("GET", "/api/admin/leads") == "rep",
   "the other roles are as they were (owner: team, delete; manager: changes; rep: reading)")

# through the real route: a rep's session is refused time off, a manager's is taken
from app.services import accounts  # noqa: E402
accounts.ensure_indexes()
r = c.post("/api/tenants", json={"name": "Audit Roofing"})
key = body(r).get("admin_token")
tenant = db.tenants.find_one({"name": "Audit Roofing"})
tid = tenant["_id"]


def member(email, role):
    u = accounts.create_user(email, "Long-Enough-Pass-2026", name=role)
    accounts.users.update_one({"_id": u["_id"]}, {"$set": {"email_verified": True}})
    accounts.memberships.insert_one({"_id": db.new_id("m"), "tenant_id": tid, "user_id": u["_id"], "role": role})
    j = body(c.post("/api/auth/login", json={"email": email, "password": "Long-Enough-Pass-2026"}))
    return {"Authorization": "Bearer " + (j.get("token") or "")}


off = {"date": "2030-12-20", "end_date": "2030-12-25", "all_day": True, "note": "audit"}
rep, mgr = member("rep@example.com", "rep"), member("mgr@example.com", "manager")
r1 = c.post("/api/admin/calendar/time-off", headers=rep, json=off)
r2 = c.post("/api/admin/calendar/time-off", headers=mgr, json=off)
ok(r1.status_code == 403, f"a rep's time off is refused (403), was {r1.status_code}")
ok(r2.status_code == 200, f"a manager's time off is taken (200), was {r2.status_code}")
ok(c.get("/api/admin/leads", headers=rep).status_code == 200, "the rep still reads the leads")

# ---------- DEF-03: prices that can't be ----------
def refused(line):
    try:
        pricing.clean([line])
        return False
    except ValueError:
        return True


base = {"service": "roof_repair", "job": "Fix a leak", "unit": "job"}
ok(refused({**base, "min": -50, "max": -10}), "a negative price range is refused")
ok(refused({**base, "min": -1, "max": 100}), "a negative lowest price is refused")
ok(refused({**base, "min": 100, "max": 1e12}), "an absurd price is refused")
ok(refused({**base, "min": "nan", "max": 100}), "a price that isn't a number is refused")
ok(pricing.clean([{**base, "min": 0, "max": 150}])[0]["max"] == 150, "an ordinary price is kept")
r = c.patch("/api/admin/profile", headers={"Authorization": "Bearer " + key},
          json={"price_book": [{**base, "min": -500, "max": -100}]})
ok(r.status_code in (400, 422), f"the dashboard refuses a negative price ({r.status_code})")

# ---------- DEF-07: the flat roof line, and a note that repeats the unit ----------
from app.services.brain.layers.common import _service_in  # noqa: E402
book = pricing.clean([{"service": "flat_roofing", "job": "Flat roof EPDM", "unit": "m2", "min": 85, "max": 120,
                       "note": "Per square metre"}])
q = "How much does a flat roof replacement cost?"
ok(_service_in(q) == "flat_roofing", "'a flat roof replacement' is flat roofing, not a re-roof")
ok(_service_in("How much is a roof replacement?") == "reroof", "'a roof replacement' is still a re-roof")
line, _ = pricing.find("t_audit", book, q, embed.embed([q])[0], service=_service_in(q), ask_ai=False)
ok(line is not None and line["job"] == "Flat roof EPDM", "the flat roof price line is found without saying EPDM")
ok(pricing.note_of(book[0]) == "", "a note that only repeats the unit isn't said again")
ok(pricing.note_of({"unit": "m2", "note": "Includes insulation"}) == "Includes insulation", "any other note is kept")
ok(pricing.note_of({"unit": "job", "note": "per square metre"}) == "per square metre", "a note naming another unit is kept")

# ---------- DEF-08: cancelling and not being called ----------
from app.services.brain.respond import new_conversation, respond  # noqa: E402
demo.ensure()
shop = db.tenants.find_one({"_id": "t_reyoz_demo"}) or db.tenants.find_one({"demo": True}) or tenant


def talk(lines, channel="chat"):
    conv = new_conversation(shop, channel, "qa-audit")
    conv["messages"] = []
    return [respond(shop, conv, x, channel, dry_run=True) for x in lines]


out = talk(["I need a quote for gutter cleaning.", "My name is Audit Tester.", "Do not call me. Please cancel this request."])
ok("cancelled" in out[-1]["text"] and out[-1]["path"] == "privacy", "'Do not call me. Please cancel this request.': told it's cancelled")
out = talk(["Do not call me again."])
ok("don't contact you again" in out[-1]["text"], "'Do not call me again' with nothing in hand: no talk of cancelling")
out = talk(["Could you connect me to someone on the team?", "Is anyone in the team available that can take my call?",
            "Perfect.", "Yes.", "Positive?"], "voice")
ok(all(o["path"] == "flow" and "name" in o["text"].lower() for o in out[2:]),
   "'Perfect.' / 'Yes.' / 'Positive?' while a name is asked for: the name is asked for again")

# ---------- DEF-04, DEF-10: the pages' scripts and headers ----------
home = c.get("/")
inline = [s for s in re.findall(r"<script\b([^>]*)>", home.text) if "src=" not in s and "ld+json" not in s]
ok(home.status_code == 200 and not inline, f"the home page has no inline script for its own policy to block ({len(inline)})")
ok("syncAuth" in c.get("/landing.js").text, "the page's own script still swaps 'Sign in' for 'Dashboard'")
for path in ("/industries", "/blog", "/legal", "/legal/privacy", "/no-such-page"):
    r = c.get(path)
    csp = r.headers.get("content-security-policy", "")
    ok("frame-ancestors 'none'" in csp and r.headers.get("x-frame-options") == "DENY",
       f"{path} ({r.status_code}) carries the content policy and can't be framed")
    if "html" in r.headers.get("content-type", ""):
        bad = [s for s in re.findall(r"<script\b([^>]*)>", r.text) if "src=" not in s and "ld+json" not in s]
        ok(not bad, f"{path} has no inline script that policy would block")
r = c.get("/login")
ok(r.headers.get("content-security-policy", "").count("default-src") == 1, "a page that had a policy has exactly one")

# ---------- DEF-05: the install ping ----------
js = (ROOT / "static" / "widget.js").read_text(encoding="utf-8")
ok(re.search(r'data-no-ping"\) && Date\.now\(\) - \(load\("ping", 0\) \|\| 0\) > 86400000', js) is not None
   and 'save("ping", Date.now())' in js, "the widget records an install once a day per browser, not on every page")

# ---------- DEF-09: empty input ----------
from app.services.tenants import new_tenant  # noqa: E402
site, _ = new_tenant("Input Roofing", "https://reyoz.example", ["reyoz.example"], "uk")
db.tenants.insert_one(site)
pk = site["public_key"]
origin = {"Origin": "https://reyoz.example"}
origin["X-VA-Session"] = c.get(f"/api/widget/{pk}/config", headers=origin).json()["session"]
r = c.post(f"/api/widget/{pk}/chat", json={"visitor_id": "qa-audit-1", "text": "   \n\t  "}, headers=origin)
ok(r.status_code == 422, f"a message of only spaces is refused (422), was {r.status_code}")
r = c.post(f"/api/widget/{pk}/chat", json={"visitor_id": "", "text": "hello"}, headers=origin)
ok(r.status_code == 422, f"a message with no visitor is refused (422), was {r.status_code}")
r = c.post(f"/api/widget/{pk}/chat", json={"visitor_id": "qa-audit-1", "text": "Do you fix gutters?"}, headers=origin)
ok(r.status_code == 200, f"an ordinary message is still answered (200), was {r.status_code}")
r = c.post(f"/api/widget/{pk}/voice", data={"visitor_id": "  "}, files={"audio": ("a.webm", b"x", "audio/webm")}, headers=origin)
ok(r.status_code == 422, f"a voice message with no visitor is refused (422), was {r.status_code}")

# ---------- DEF-06: a caller who speaks in the call's first half second ----------
from app.http.controllers import call as voice_call  # noqa: E402
g = voice_call.LevelGate()
heard = [g.check(0.05, 0.95, i > 6, False) for i in range(12)]          # clear, loud speech from the first window
ok(all(p == 0.95 for p in heard), "speech from the very first moment of a call is heard, not dropped as warm-up")
g = voice_call.LevelGate()
ok(all(g.check(0.001, 0.2, False, False) == 0.0 for _ in range(12)), "a quiet room at the start still counts as nothing")
g = voice_call.LevelGate()
ok(all(g.check(0.05, 0.95, False, True) == 0.0 for _ in range(12)),
   "the agent's own voice in the first half second is still never taken for the caller")

# ---------- DEF-02: deleting a conversation removes everything kept from it ----------
from app.services import inbox  # noqa: E402
from app.services.voice import recording  # noqa: E402
cid, other = "c_audit_1", "c_audit_2"
now = db.now()
for x in (cid, other):
    db.conversations.insert_one({"_id": x, "tenant_id": tid, "channel": "voice", "visitor_id": "v", "messages": [],
                                 "state": {}, "lead_id": "l_" + x, "created_at": now, "updated_at": now})
    db.leads.insert_one({"_id": "l_" + x, "tenant_id": tid, "conversation_id": x, "created_at": now,
                         "fields": {"name": "Pat", "phone": "07700 900123" if x == cid else "07700 900999",
                                    "email": "pat@example.com" if x == cid else "sam@example.com"}})
    rel = f"{tid}/{x}.ogg"
    (recording.DIR / tid).mkdir(parents=True, exist_ok=True)
    (recording.DIR / rel).write_bytes(b"OggS")
    db.calls.insert_one({"_id": "call_" + x, "tenant_id": tid, "conversation_id": x, "caller": "+447700900123" if x == cid else "+447700900999",
                         "recordings": [{"file": rel}], "started_at": now})
t_now = db.tenants.find_one({"_id": tid})
notify.send(t_now, "email", "owner@example.com", "New lead", "Pat, 07700 900123", conversation_id=cid)
notify.send(t_now, "email", "pat@example.com", "We got your enquiry", "Thanks Pat")                 # to the customer
notify.send(t_now, "email", "owner@example.com", "New lead", "Sam", conversation_id=other)
db.outbox.insert_one({"_id": "ob_old_ref", "tenant_id": tid, "kind": "alert", "channel": "email", "to": "owner@example.com",
                      "subject": "Privacy request", "body": f"Conversation: {cid} (voice)", "status": "sent", "at": now})
removed = inbox.delete_conversation(t_now, cid, "u_test")
ok(not db.conversations.find_one({"_id": cid}) and not db.leads.find_one({"conversation_id": cid}), "the conversation and its lead are gone")
ok(not db.calls.find_one({"conversation_id": cid}), "its call record (the caller's number) is gone")
ok(not (recording.DIR / tid / f"{cid}.ogg").exists(), "its call recording is gone from disk")
left = list(db.outbox.find({"tenant_id": tid}))
ok(not any(m.get("conversation_id") == cid or cid in (m.get("body") or "") or m.get("to") == "pat@example.com"
           or "07700 900123" in (m.get("body") or "") for m in left), "no notification copy about that customer is left")
removed = removed.get("removed", removed)
ok(removed.get("calls") == 1 and removed.get("recordings") == 1 and removed.get("notifications", 0) >= 3,
   f"the dashboard is told what went ({removed})")
ok(db.conversations.find_one({"_id": other}) and db.calls.find_one({"conversation_id": other})
   and (recording.DIR / tid / f"{other}.ogg").exists() and db.outbox.find_one({"conversation_id": other}),
   "another customer's conversation, call, recording and notifications are untouched")

db._client.drop_database("va_test_qa_audit")
