"""The email a business gets about a new lead: every detail under its proper name ("Name", never "name"), in a fixed
order, nothing kept for the system only; where it goes (Dashboard -> Settings: the address the business chose, else its
profile's email) and that it isn't sent once the business turns it off. No AI. Throwaway database; one PASS/FAIL line
per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_lead_emails"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-lead-emails-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from app.models import db
from app.utils import llm
from app.services import questions  # noqa: E402

llm.available = lambda: True
llm.chat = lambda messages, *a, **k: "unknown"
llm.chat_json = lambda *a, **k: {}

from app.http.controllers.base import ApiError  # noqa: E402
from app.services.brain import bank  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402
from app.services import tenants  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database(os.environ["MONGO_DB"])

# ---------- the names of a lead's details ----------
uk, us = {"region": "uk"}, {"region": "us"}
lead = {"job": "Gutter cleaning", "postcode": "LS6 2AB", "phone_e164": "+447700900123", "phone": "07700 900123", "name": "Sam Jones",
        "insurance": False, "preferred_time": "mornings", "email": None, "some_new_detail": "x"}
got = questions.lead_labels(uk, lead)
ok(list(got) == ["Name", "Phone", "Postcode", "Job", "Insurance claim", "Preferred time", "Some new detail"],
   f"details are named properly and in a fixed order ({list(got)})")
ok(got["Insurance claim"] == "No" and "+447700900123" not in got.values(), "a tick reads Yes or No; the dialling form of the number isn't shown")
ok("ZIP code" in questions.lead_labels(us, lead) and "Postcode" not in questions.lead_labels(us, lead), "a US business reads 'ZIP code'")

# ---------- where the email goes ----------
t, _ = new_tenant("Tileford Roofing", "https://tilefordroofing.example", [], "uk")
db.tenants.insert_one(t)
db.profiles.update_one({"_id": t["_id"]}, {"$set": {"fields.email": {"value": "office@tileford.example"},
                                                    "fields.phone": {"value": "0113 496 0000"}}}, upsert=True)
bank.rebuild_bank(t["_id"])
fresh = lambda: db.tenants.find_one({"_id": t["_id"]})   # noqa: E731
n = [0]


def enquiry():
    """A whole enquiry, saved for real -> the emails queued about it."""
    n[0] += 1
    db.outbox.delete_many({})
    tenant = fresh()
    conv = new_conversation(tenant, "chat", f"v{n[0]}")
    r = None
    said = ["I'd like a quote for gutter cleaning", "Sam Jones", "07700 900123", "LS6 2AB", "12 Hill Road"] + ["any time is fine", "no"] * 5
    for text in said:
        r = respond(tenant, conv, text, "chat")
        if os.environ.get("SHOW"):
            print("   ", text, "->", r["text"][:90])
        if conv.get("lead_id"):
            break
    return list(db.outbox.find({"channel": "email"})), conv, r


mails, conv, r = enquiry()
ok(conv.get("lead_id") and len(mails) == 1 and mails[0]["to"] == "office@tileford.example",
   f"a new lead is emailed to the profile's address until the business chooses one ({[m['to'] for m in mails]}; {r['text'][:50]!r})")
if mails:
    body, html = mails[0]["body"], mails[0].get("html") or ""
    ok("Name: Sam Jones" in body and "Phone: 07700 900123" in body and "Postcode: LS6 2AB" in body and "Came in by: Website chat" in body,
       "the text of the email names each detail properly")
    ok("\nname:" not in body and "phone_e164" not in body and ">name<" not in html and "phone_e164" not in html,
       "no detail is under its internal name, in the text or the designed email")
    ok(">Name<" in html and ">Phone<" in html and ">Came in by<" in html, "the designed email has the same names")

tenants.update_settings(fresh(), {"lead_alerts": {"email_on": True, "email": " leads@tileford.example "}})
ok(fresh()["lead_alerts"] == {"email_on": True, "email": "leads@tileford.example"}, "the business chooses the address in Settings")
mails, conv, _r = enquiry()
ok(conv.get("lead_id") and [m["to"] for m in mails] == ["leads@tileford.example"], "the next lead goes to the address it chose")

tenants.update_settings(fresh(), {"lead_alerts": {"email_on": False, "email": "leads@tileford.example"}})
mails, conv, _r = enquiry()
ok(conv.get("lead_id") and not mails and db.leads.count_documents({"_id": conv["lead_id"]}) == 1,
   "switched off: the lead is still saved, and no email is sent")

tenants.update_settings(fresh(), {"lead_alerts": {"email_on": True, "email": ""}})
mails, conv, _r = enquiry()
ok([m["to"] for m in mails] == ["office@tileford.example"], "switched back on with no address: the profile's email again")
from pydantic import ValidationError  # noqa: E402
from app.http.requests.admin import SettingsIn  # noqa: E402
try:
    SettingsIn(lead_alerts={"email_on": True, "email": "not an email"})
    ok(False, "an address that isn't one is refused")
except ValidationError:
    ok(fresh()["lead_alerts"]["email"] == "", "an address that isn't one is refused, and nothing changes")

db._client.drop_database(os.environ["MONGO_DB"])
