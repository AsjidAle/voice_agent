"""Account security, through the real HTTP routes: the outbox takeover chain, invitations, login lockouts and
two-step login for platform admins. Throwaway database; prints one PASS/FAIL line per check (tests/run.py)."""
import os
import re
import sys
import tempfile
import time

os.environ["MONGO_DB"] = "va_test_acctsec"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-acctsec-")
os.environ.update(PUBLIC_SIGNUP="1", VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
for k in ("ADMIN_BOOTSTRAP_TOKEN", "PLATFORM_ADMIN_2FA", "BREVO_API_KEY", "SMTP_URL", "RESEND_API_KEY"):
    os.environ.pop(k, None)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.services import accounts, billing, notify
from app.models import db
from app.utils import twofa  # noqa: E402
from app.main import app  # noqa: E402

db._client.drop_database("va_test_acctsec")
db.ensure_indexes()
accounts.ensure_indexes()
billing.ensure_indexes()
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
c = TestClient(app)
PW = "Long-Enough-Pass-2026"


def auth(tok):
    return {"Authorization": "Bearer " + tok}


def login(email, pw=PW):
    return c.post("/api/auth/login", json={"email": email, "password": pw})


def body(r):
    j = r.json()
    return j.get("data", j) if isinstance(j, dict) else j


def msg(r):
    j = r.json()
    return j.get("message") or j.get("detail") or ""


admin = accounts.create_user("boss@example.com", PW, name="Boss", platform_admin=True)
accounts.users.update_one({"_id": admin["_id"]}, {"$set": {"email_verified": True}})

# ---------- 1. the takeover chain: sign up, invite the admin, ask for a reset, read the outbox ----------
r = c.post("/api/tenants", json={"name": "Evil Ltd"})
key = body(r).get("admin_token")
ok(r.status_code in (200, 201) and key and key.startswith("sk_"), "anyone can still sign up and get an owner key")
c.put("/api/admin/team/settings", headers=auth(key), json={"multi_user": True})
r = c.post("/api/admin/team/invite", headers=auth(key), json={"email": "boss@example.com", "role": "rep"})
ok(r.status_code == 200 and "accept" in body(r).get("message", ""), "inviting an existing account: an invitation, not a membership")
ok(not accounts.memberships.find_one({"user_id": admin["_id"]}), "the admin is NOT in the attacker's business")
ok(accounts.invites.count_documents({"user_id": admin["_id"]}) == 1, "the invitation waits for the admin")
c.post("/api/auth/forgot", json={"email": "boss@example.com"})
reset = db.outbox.find_one({"to": "boss@example.com", "subject": {"$regex": "Reset"}})
ok(reset and reset["kind"] == "account" and reset["tenant_id"] is None, "the reset email belongs to no business")
ob = body(c.get("/api/admin/outbox", headers=auth(key)))["outbox"]
ok(not any("/reset" in (m.get("body") or "") for m in ob), f"the attacker's outbox shows no reset link ({len(ob)} messages)")
# an old account email still filed under a business (before this fix): hidden, and detached at start-up
tid = accounts.sessions.database.tenants.find_one({"name": "Evil Ltd"})["_id"]
db.outbox.insert_one({"_id": "ob_old", "tenant_id": tid, "kind": "account", "channel": "email", "to": "boss@example.com",
                      "subject": "Reset", "body": "https://x/reset#OLDTOKEN", "status": "sent", "at": db.now()})
ob = body(c.get("/api/admin/outbox", headers=auth(key)))["outbox"]
ok(not any(m.get("_id") == "ob_old" or m.get("id") == "ob_old" for m in ob), "an old account email filed under the business is hidden")
notify.detach_account_mail()
ok(db.outbox.find_one({"_id": "ob_old"})["tenant_id"] is None, "start-up detaches old account emails from businesses")
from app.http.controllers import mail as mail_api  # noqa: E402
rows = mail_api.system_emails(0, user={"_id": admin["_id"]})["emails"]
ok(all("reset#" not in (x.get("body") or "") for x in rows) and rows, "the platform's email log never shows a reset link")

# ---------- 2. invitations: the person decides ----------
r = login("boss@example.com")
j = body(r)
ok(r.status_code == 200 and not j["orgs"] and len(j["invites"]) == 1 and j["invites"][0]["name"] == "Evil Ltd",
   "at login the admin sees the invitation, and belongs to no business")
tok = j["token"]
inv = j["invites"][0]["id"]
r = c.post(f"/api/auth/invites/{inv}/decline", headers=auth(tok))
ok(r.status_code == 200 and not accounts.invites.find_one({"_id": inv}) and not accounts.memberships.find_one({"user_id": admin["_id"]}),
   "decline: gone, never joined")
friend = accounts.create_user("friend@example.com", PW, name="Friend")
accounts.users.update_one({"_id": friend["_id"]}, {"$set": {"email_verified": True}})
c.post("/api/admin/team/invite", headers=auth(key), json={"email": "friend@example.com", "role": "manager"})
team = body(c.get("/api/admin/team", headers=auth(key)))
ok([i["email"] for i in team["invites"]] == ["friend@example.com"], "the owner's team page lists the invitation")
ftok = body(login("friend@example.com"))["token"]
finv = body(c.get("/api/auth/invites", headers=auth(ftok)))["invites"][0]["id"]
r = c.post(f"/api/auth/invites/{finv}/accept", headers=auth(ftok))
m = accounts.memberships.find_one({"user_id": friend["_id"], "tenant_id": tid})
ok(r.status_code == 200 and m and m["role"] == "manager" and body(r)["tenant_id"] == tid, "accept: joins as manager, this login opens it")
c.post("/api/admin/team/invite", headers=auth(key), json={"email": "boss@example.com", "role": "rep"})
binv = accounts.invites.find_one({"user_id": admin["_id"]})["_id"]
r = c.delete(f"/api/admin/team/invites/{binv}", headers=auth(key))
ok(r.status_code == 200 and not accounts.invites.find_one({"_id": binv}), "the owner can cancel an invitation")
r = c.post(f"/api/auth/invites/{finv}/accept", headers=auth(tok))
ok(r.status_code == 404, "someone else's invitation can't be accepted")
r = c.post("/api/admin/team/invite", headers=auth(key), json={"email": "new.person@example.com", "role": "rep"})
ok(body(r).get("temp_password") and accounts.memberships.find_one({"tenant_id": tid, "user_id": accounts.users.find_one({"email": "new.person@example.com"})["_id"]}),
   "a brand-new email still gets an account and a one-time password, as before")

# ---------- 3. login lockouts: checked before the password ----------
for _ in range(10):
    login("friend@example.com", "wrong-password")
r = login("friend@example.com")
ok(r.status_code == 429, f"after 10 wrong passwords even the right one waits ({r.status_code}: {msg(r)[:60]})")
codes = [login("nobody@example.com", "x").status_code for _ in range(11)]
ok(codes[:10] == [401] * 10 and codes[10] == 429, "an email with no account locks the same way (can't tell who's registered)")
ok(login("new.person@example.com", "wrong").status_code == 401, "another account isn't locked by it")
accounts.password_resets.delete_many({})
c.post("/api/auth/forgot", json={"email": "friend@example.com"})
link = db.outbox.find_one({"to": "friend@example.com", "subject": {"$regex": "Reset"}}, sort=[("at", -1)])["body"]
token = re.search(r"/reset#([\w-]+)", link).group(1)
r = c.post("/api/auth/reset", json={"token": token, "password": PW + "x"})
ok(r.status_code == 200 and login("friend@example.com", PW + "x").status_code == 200, "a password reset lifts the account's lock")

# ---------- 3b. reset emails: limited per email (in the database), registered or not ----------
from datetime import timedelta  # noqa: E402
from app.utils import security  # noqa: E402


def forgot(email):
    security.limiter._b.clear()   # the in-memory per-minute bucket is tested by its own numbers; here the database ones
    return c.post("/api/auth/forgot", json={"email": email})


def resets_to(email):
    return db.outbox.count_documents({"to": email, "subject": {"$regex": "Reset"}})


def age(key, minutes):   # pretend the recorded requests happened `minutes` earlier
    d = accounts.reset_requests.find_one({"_id": key})
    accounts.reset_requests.update_one({"_id": key}, {"$set": {"sent": [t - timedelta(minutes=minutes) for t in d["sent"]]}})


accounts.reset_requests.delete_many({})
before = resets_to("friend@example.com")
r1, r2 = forgot("friend@example.com"), forgot("friend@example.com")
ok(r1.status_code == 200 and r2.status_code == 429 and "moment ago" in msg(r2),
   f"a second reset email within a minute is refused ({r1.status_code}, {r2.status_code}: {msg(r2)[:50]})")
ok(resets_to("friend@example.com") == before + 1, "and only one email went out")
n1, n2 = forgot("ghost@example.com"), forgot("ghost@example.com")
ok((n1.status_code, n2.status_code, msg(n2)) == (r1.status_code, r2.status_code, msg(r2)),
   "an email with no account gets the very same answers (can't tell who's registered)")
ok(not resets_to("ghost@example.com") and not accounts.password_resets.count_documents({}) > 1, "and nothing is sent or stored for it")
fkey = accounts.reset_email_key("friend@example.com")
age(fkey, 2)
ok(forgot("friend@example.com").status_code == 200, "a minute later: another one is fine")
age(fkey, 2)
ok(forgot("friend@example.com").status_code == 200, "a third in the hour is fine")
age(fkey, 2)
r = forgot("Friend@Example.com ")
ok(r.status_code == 429 and "minutes" in msg(r), f"a fourth in the hour is refused, however the email is typed ({msg(r)[-30:]})")
ok(resets_to("friend@example.com") == before + 3, "3 emails in the hour, no more")
age(fkey, 61)
ok(forgot("friend@example.com").status_code == 200, "an hour on, one more")
for _ in range(2):
    age(fkey, 61)
    forgot("friend@example.com")
age(fkey, 61)
r = forgot("friend@example.com")
ok(r.status_code == 429 and "hours" in msg(r), f"6 in a day is the most ({msg(r)[-30:]})")
age(fkey, 24 * 60)
ok(forgot("friend@example.com").status_code == 200, "the next day it's fine again")
accounts.reset_requests.delete_many({})
for i in range(20):
    forgot(f"spray{i}@example.com")
r = forgot("someone.else@example.com")
ok(r.status_code == 429 and "from here" in msg(r), "20 reset requests an hour from one address: that address waits")
accounts.reset_requests.delete_many({})
accounts.password_resets.delete_many({})

from app.utils import login_guard  # noqa: E402
login_guard.failures.delete_many({})
for i in range(30):
    login(f"spray{i}@example.com", "x")
ok(login("new.person@example.com", "whatever").status_code == 429, "30 wrong passwords from one address lock that address")
login_guard.failures.delete_many({})

# ---------- 4. two-step login for platform admins ----------
tok = body(login("boss@example.com"))["token"]
r = c.get("/api/platform/me", headers=auth(tok))
ok(r.status_code == 403 and msg(r) == "two_factor_setup", "password only: the platform admin is closed, asks to set up two-step login")
other = body(login("boss@example.com"))["token"]
r = c.post("/api/auth/2fa/setup", headers=auth(tok))
setup = body(r)
mail = db.outbox.find_one({"to": "boss@example.com", "subject": {"$regex": "setup code"}}, sort=[("at", -1)])
ecode = re.search(r"\b(\d{6})\b", mail["subject"]).group(1)
ok(setup.get("secret") and setup["uri"].startswith("otpauth://totp/") and mail["tenant_id"] is None and mail["kind"] == "account",
   "setup: a key for the app, and a code emailed to the account (in no business's outbox)")
good = twofa.code_at(setup["secret"], int(time.time() // 30))
r = c.post("/api/auth/2fa/setup/finish", headers=auth(tok), json={"email_code": "000000" if ecode != "000000" else "111111", "code": good})
ok(r.status_code == 400 and "email" in msg(r), "a wrong email code: refused (a stolen password alone can't register a phone)")
again = body(c.post("/api/auth/2fa/setup", headers=auth(tok)))       # a second tab, or a second click
mail = db.outbox.find_one({"to": "boss@example.com", "subject": {"$regex": "setup code"}}, sort=[("at", -1)])
ecode = re.search(r"\b(\d{6})\b", mail["subject"]).group(1)
ok(again["secret"] == setup["secret"], "asking again while a setup is open keeps the same key (only the email code is new)")
step_now = int(time.time() // 30)
r = c.post("/api/auth/2fa/setup/finish", headers=auth(tok), json={"email_code": ecode, "code": twofa.code_at(setup["secret"], step_now - 10)})
ok(r.status_code == 400 and "clock is about 5 minutes behind" in msg(r), f"a phone 5 minutes slow: told so, not accepted ({msg(r)[:60]})")
r = c.post("/api/auth/2fa/setup/finish", headers=auth(tok), json={"email_code": ecode, "code": twofa.code_at(twofa.new_secret(), step_now)})
ok(r.status_code == 400 and "different key" in msg(r), "a code from another key: told to add the key again")
r = c.post("/api/auth/2fa/setup/finish", headers=auth(tok), json={"email_code": ecode, "code": good})
ok(r.status_code == 200 and c.get("/api/platform/me", headers=auth(tok)).status_code == 200, "both codes: on, and this login opens the platform admin")
ok(not accounts.sessions.find_one({"_id": __import__("hashlib").sha256(other.encode()).hexdigest()}), "every other login of the admin ended")
tok2 = body(login("boss@example.com"))["token"]
r = c.get("/api/platform/me", headers=auth(tok2))
ok(r.status_code == 403 and msg(r) == "two_factor_required", "a new login: the code is required")
r = c.post("/api/auth/2fa/verify", headers=auth(tok2), json={"code": good})
ok(r.status_code == 400 and "just used" in msg(r), "the code already used for setup can't be used again (and says so)")
nxt = twofa.code_at(setup["secret"], int(time.time() // 30) + 1)
r = c.post("/api/auth/2fa/verify", headers=auth(tok2), json={"code": nxt})
ok(r.status_code == 200 and c.get("/api/platform/me", headers=auth(tok2)).status_code == 200, "the next code: verified, platform admin open")
tok3 = body(login("boss@example.com"))["token"]
codes = [c.post("/api/auth/2fa/verify", headers=auth(tok3), json={"code": "000000"}).status_code for _ in range(6)]
ok(codes[-1] == 429, f"5 wrong codes lock two-step for 15 minutes ({codes})")
ok(c.get("/api/admin/me", headers=auth(key)).status_code == 200, "business owners aren't affected")
os.environ["PLATFORM_ADMIN_2FA"] = "0"
ok(c.get("/api/platform/me", headers=auth(tok3)).status_code == 200, "PLATFORM_ADMIN_2FA=0 switches the requirement off (emergencies)")
os.environ.pop("PLATFORM_ADMIN_2FA")
ok(twofa.reset("boss@example.com") and not accounts.users.find_one({"email": "boss@example.com"}).get("totp_sealed")
   and not accounts.sessions.find_one({"user_id": admin["_id"]}), "the server-side reset turns it off and ends the sessions")
db._client.drop_database("va_test_acctsec")
