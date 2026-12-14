"""The website check (Install → "Prove you own the website") can be run again once verified, and each check records
what it finds now: the tag there (still verified, and when), the tag gone after a move or a rebuild (not verified any
more), the home page not opening (nothing changes). The page keeps the tag and a "Check again" button. Throwaway
database; the home page is faked, nothing is fetched. One PASS/FAIL line per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_webcheck"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-webcheck-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.models import db  # noqa: E402
from app.services.ingest import verify  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
client = TestClient(app)
PAGE = {"html": "", "error": None, "then": None}      # what the fake home page does


def fake_homepage(website):
    if PAGE["then"]:
        PAGE["then"]()
    if PAGE["error"]:
        raise PAGE["error"]
    return PAGE["html"]


verify._homepage = fake_homepage


def business(website="https://shop.example"):
    t, token = new_tenant("Shop", website, ["shop.example"], "uk")
    db.tenants.insert_one(t)
    return t, {"Authorization": "Bearer " + token}


def page(tag=None, error=None, then=None):
    PAGE.update(html=f'<html><head><title>Shop</title>{tag or ""}</head><body>Hello</body></html>', error=error, then=then)


def check(auth):
    r = client.post("/api/admin/verify", headers=auth)
    body = r.json()
    return r.status_code, (body.get("data") if r.status_code == 200 else body)


def saved(t):
    return db.tenants.find_one({"_id": t["_id"]}, {"verified": 1, "verified_at": 1})


t, auth = business()
tag = f'<meta name="voice-agent-verify" content="{t["verify_token"]}">'

page(tag)
code, r = check(auth)
first = saved(t).get("verified_at")
ok(code == 200 and r["result"] == "found" and r["verified"] and not r["was_verified"] and first and r["verified_at"],
   "the tag on the home page: verified, with when it was found")
inst = client.get("/api/admin/install", headers=auth).json()["data"]
ok(inst["verified"] and inst["verified_at"] and t["verify_token"] in inst["meta_tag"],
   "the Install page gets the time and still has the tag, for when the website moves")

code, r = check(auth)
ok(code == 200 and r["result"] == "found" and r["was_verified"] and saved(t)["verified_at"] >= first,
   "checking again once verified: still verified, found again")

page(tag, error=httpx.ConnectError("no route to host"))
code, r = check(auth)
ok(code == 200 and r["result"] == "unreachable" and r["verified"] and "didn't answer" in r["message"]
   and "Nothing has changed" in r["message"] and saved(t)["verified"], "a home page that doesn't answer changes nothing")

err = httpx.HTTPStatusError("down", request=httpx.Request("GET", "https://shop.example"),
                            response=httpx.Response(503, request=httpx.Request("GET", "https://shop.example")))
page(tag, error=err)
code, r = check(auth)
ok(code == 200 and r["result"] == "unreachable" and "error 503" in r["message"] and saved(t)["verified"],
   "nor does one that answers with an error (503: the site is down or moving)")

page()      # rebuilt or moved without the tag
code, r = check(auth)
s = saved(t)
ok(code == 200 and r["result"] == "missing" and not r["verified"] and "any more" in r["message"]
   and s["verified"] is False and "verified_at" not in s, "the tag gone (a move, a rebuild): not verified any more, and it says why")

code, r = check(auth)
ok(code == 200 and r["result"] == "missing" and "yet" in r["message"], "not verified and still missing: the first-time message")

code, r = check(auth)
ok(code == 429 and "a lot of checks" in r.get("message", ""), "each check fetches their website: six in a row, then a pause")

t2, auth2 = business()
page(f'<meta name="voice-agent-verify" content="{t2["verify_token"]}">',
     then=lambda: db.tenants.update_one({"_id": t2["_id"]}, {"$set": {"website": "https://other.example", "verified": False}}))
code, r = check(auth2)
ok(code == 200 and r["result"] == "found" and not r["verified"] and not saved(t2)["verified"],
   "the website changed in Settings during a check: the old site's tag doesn't verify the new one")

t3, auth3 = business()
db.tenants.update_one({"_id": t3["_id"]}, {"$unset": {"website": ""}})
code, r = check(auth3)
ok(code == 200 and r["result"] == "no_website" and "Settings" in r["message"], "no website yet: says where to add it")

db._client.drop_database("va_test_webcheck")
