"""Deleting an answer from the Answer Bank (app/services/answers.py): it leaves every tab of the business (Suggested,
Approved, Hidden) and the assistant, but the record stays in the database marked "deleted" with when, who and what it
was; it can't be edited or deleted again; and rebuilding the starter answers or the website's answers never brings
it back. Throwaway database. One PASS/FAIL line per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_answer_delete"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-answer-delete-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.models import db  # noqa: E402
from app.services.brain import bank  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database("va_test_answer_delete")
client = TestClient(app)
t, token = new_tenant("Tileford Roofing", "https://tilefordroofing.example", ["tilefordroofing.example"], "uk")
db.tenants.insert_one(t)
tid, auth = t["_id"], {"Authorization": "Bearer " + token}


def data(r):
    return r.json().get("data", r.json())


def listed():
    """Every answer id the dashboard shows, over the three tabs and the unfiltered list."""
    ids = set()
    for s in ("suggested", "approved", "hidden", None):
        r = client.get("/api/admin/answers" + (f"?status={s}" if s else ""), headers=auth)
        ids |= {a["_id"] for a in data(r)["answers"]}
    return ids


def live_ids():
    entries, _m, _o = bank._load(tid)
    return {e["_id"] for e in entries}


try:
    # an answer the owner wrote
    r = client.post("/api/admin/answers", headers=auth, json={"questions": ["Do you do free quotes?"], "answer": "Yes, always free."})
    own = data(r)["_id"]
    ok(r.status_code == 200 and own in listed() and own in live_ids(), "an owner's answer is listed and used")
    r = client.delete(f"/api/admin/answers/{own}", headers=auth)
    doc = db.answer_bank.find_one({"_id": own})
    ok(r.status_code == 200 and own not in listed() and own not in live_ids(),
       "deleted: gone from every tab and from what the assistant uses")
    ok(doc is not None and doc["status"] == "deleted" and doc.get("deleted_at") and "deleted_by" in doc
       and doc.get("status_before_delete") == "approved" and doc["answer"] == "Yes, always free.",
       "the record is kept, with when, who (none with the business's API key) and the status it had")
    ok(data(client.get("/api/admin/answers?status=deleted", headers=auth))["answers"] == [],
       "the business can't list deleted answers")
    ok(client.patch(f"/api/admin/answers/{own}", headers=auth, json={"status": "approved"}).status_code == 404
       and client.delete(f"/api/admin/answers/{own}", headers=auth).status_code == 404
       and db.answer_bank.find_one({"_id": own})["status"] == "deleted",
       "a deleted answer can't be brought back by editing or deleted twice")

    # a starter answer (from the industry pack) comes back on rebuild unless it's marked deleted
    bank.rebuild_bank(tid)
    packs = list(db.answer_bank.find({"tenant_id": tid, "source": "pack", "status": {"$in": ["suggested", "approved"]}}))
    ok(len(packs) > 0, f"starter answers were made ({len(packs)})")
    if packs:
        p = packs[0]
        r = client.delete(f"/api/admin/answers/{p['_id']}", headers=auth)
        before = db.answer_bank.count_documents({"tenant_id": tid})
        bank.rebuild_bank(tid)
        same_key = list(db.answer_bank.find({"tenant_id": tid, "template_key": p["template_key"]}))
        ok(r.status_code == 200 and len(same_key) == 1 and same_key[0]["status"] == "deleted"
           and db.answer_bank.count_documents({"tenant_id": tid}) == before and p["_id"] not in listed(),
           "a deleted starter answer stays deleted when the starter answers are rebuilt (not hidden, not recreated)")

    # the website's own questions
    page = [{"question": "Do you offer a payment plan?", "answer": "Yes, over 12 months.", "url": "https://x.example/faq",
             "whole": True, "layer": "pricing"},
            {"question": "Who owns the company?", "answer": "Dave Mills.", "url": "https://x.example/faq",
             "whole": True, "layer": "introduce_owner"}]
    bank.rebuild_site_answers(tid, page)
    site = {d["questions"][0]: d for d in db.answer_bank.find({"tenant_id": tid, "source": "site"})}
    plan = site["Do you offer a payment plan?"]["_id"]
    client.delete(f"/api/admin/answers/{plan}", headers=auth)
    page[0]["answer"] = "Yes, over 24 months now."                  # the website changed its answer
    bank.rebuild_site_answers(tid, page)
    d1 = db.answer_bank.find_one({"_id": plan})
    bank.rebuild_site_answers(tid, page[1:])                       # then took the question off the site
    d2 = db.answer_bank.find_one({"_id": plan})
    ok(d1["status"] == d2["status"] == "deleted" and d1["answer"] == "Yes, over 12 months."
       and db.answer_bank.count_documents({"tenant_id": tid, "source": "site"}) == 2 and plan not in listed(),
       "a deleted website answer stays deleted when the site changes it or drops it")

    # hidden still means hidden: it stays on the Hidden tab, and only Delete takes it off the business
    other = site["Who owns the company?"]["_id"]
    client.patch(f"/api/admin/answers/{other}", headers=auth, json={"status": "hidden"})
    hidden = {a["_id"] for a in data(client.get("/api/admin/answers?status=hidden", headers=auth))["answers"]}
    ok(other in hidden and other not in live_ids(), "Hide keeps it on the Hidden tab, unused")
    client.delete(f"/api/admin/answers/{other}", headers=auth)
    hidden = {a["_id"] for a in data(client.get("/api/admin/answers?status=hidden", headers=auth))["answers"]}
    ok(other not in hidden and db.answer_bank.find_one({"_id": other})["status_before_delete"] == "hidden",
       "deleting from the Hidden tab removes it from that tab too")

    counts = data(client.get("/api/admin/me", headers=auth)).get("counts") or {}
    shown = {s: len(data(client.get(f"/api/admin/answers?status={s}", headers=auth))["answers"])
             for s in ("suggested", "approved", "hidden")}
    ok(all(counts.get(f"answers_{s}") == n for s, n in shown.items()), f"the menu counts match the tabs ({shown})")
finally:
    db._client.drop_database("va_test_answer_delete")
