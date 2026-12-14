"""The main platform admin (PLATFORM_ADMIN_EMAIL) is set apart from anyone else given platform access: not in the users
list, and nobody else can change its account, its place in a business, or view a business as it. Through the real HTTP
routes. Throwaway database; prints one PASS/FAIL line per check (tests/run.py)."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_owner"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-owner-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", PLATFORM_ADMIN_EMAIL="Boss@Reyoz.example")
for k in ("PLATFORM_ADMIN_2FA", "PLATFORM_ADMIN_PASSWORD"):
    os.environ.pop(k, None)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.services import accounts
from app.models import db  # noqa: E402
from app.main import app  # noqa: E402

db._client.drop_database("va_test_owner")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
c = TestClient(app)


def user(uid, email, admin=False):
    accounts.users.insert_one({"_id": uid, "email": email, "name": uid, "password_hash": accounts.hash_password("Long-Enough-Pass-2026"),
                               "platform_admin": admin, "email_verified": True, "created_at": db.now()})


def auth(uid):     # a platform session with the two-step code entered
    return {"Authorization": "Bearer " + accounts.new_session(uid, mfa=True)}


user("u_boss", "boss@reyoz.example", admin=True)
user("u_temp", "temp@reyoz.example", admin=True)
user("u_amy", "amy@roof.example")
db.tenants.insert_one({"_id": "t_site", "name": "Reyoz", "public_key": "pk_site"})
db.tenants.insert_one({"_id": "t_roof", "name": "Amy Roofing", "public_key": "pk_roof"})
for mid, tid, uid, role in (("m_boss", "t_site", "u_boss", "owner"), ("m_amy2", "t_site", "u_amy", "owner"),
                            ("m_amy", "t_roof", "u_amy", "owner")):
    accounts.memberships.insert_one({"_id": mid, "tenant_id": tid, "user_id": uid, "role": role})
T, B = auth("u_temp"), auth("u_boss")


def token(r):
    d = r.json()
    return (d.get("data") or d)["token"]

for who, h in (("another platform admin", T), ("the main platform admin", B)):
    emails = [u["email"] for u in c.get("/api/platform/users", headers=h).json()["data"]["users"]]
    ok("boss@reyoz.example" not in emails and "temp@reyoz.example" in emails and "amy@roof.example" in emails,
       f"users list for {who}: the main platform admin isn't in it; other platform admins and everyone else are")
ok(c.get("/api/platform/users?q=boss", headers=T).json()["data"]["total"] == 0, "searching for the main platform admin finds nothing")

ok(c.post("/api/platform/users/u_boss/reset-password", headers=T).status_code == 404, "another admin can't reset its password")
ok(c.patch("/api/platform/users/u_boss", json={"platform_admin": False}, headers=T).status_code == 404
   and c.patch("/api/platform/users/u_boss", json={"disabled": True}, headers=T).status_code == 404
   and c.patch("/api/platform/users/u_boss", json={"name": "x"}, headers=T).status_code == 404,
   "nor take its access away, disable it or rename it")
ok(c.get("/api/platform/users/u_boss/deletion", headers=T).status_code == 404
   and c.request("DELETE", "/api/platform/users/u_boss", json={"confirm_email": "boss@reyoz.example", "key": "x", "delete_orgs": False},
                 headers=T).status_code == 404, "nor delete it")
boss = accounts.users.find_one({"_id": "u_boss"})
ok(boss["platform_admin"] and not boss.get("disabled") and not boss.get("must_change_password") and boss["name"] == "u_boss",
   "the main platform admin's account is unchanged")
ok(c.patch("/api/platform/users/u_temp", json={"platform_admin": False}, headers=B).status_code == 200
   and not accounts.users.find_one({"_id": "u_temp"})["platform_admin"], "the main platform admin can take another admin's access away")
accounts.users.update_one({"_id": "u_temp"}, {"$set": {"platform_admin": True}})

r = c.post("/api/platform/impersonate", json={"tenant_id": "t_site", "user_id": "u_boss"}, headers=T)
ok(r.status_code == 403, "another admin can't view a business as the main platform admin")
r = c.post("/api/platform/impersonate", json={"tenant_id": "t_site", "user_id": "u_amy"}, headers=T)
view = {"Authorization": "Bearer " + token(r)} if r.status_code == 200 else {}
ok(r.status_code == 200, "but can view it as someone else in it")
ok(c.patch("/api/admin/team/m_boss", json={"role": "rep"}, headers=view).status_code == 403
   and c.delete("/api/admin/team/m_boss", headers=view).status_code == 403
   and accounts.memberships.find_one({"_id": "m_boss"})["role"] == "owner",
   "viewing as the business, another admin can't change or remove the main platform admin there")
ok(c.patch("/api/platform/orgs/t_site/members/m_boss", json={"role": "rep"}, headers=T).status_code == 403
   and c.delete("/api/platform/orgs/t_site/members/m_boss", headers=T).status_code == 403,
   "nor from the platform admin's business page")
ok(c.patch("/api/platform/orgs/t_site/members/m_boss", json={"role": "manager"}, headers=B).status_code == 200,
   "the main platform admin can change their own place in a business")

me_view = {"Authorization": "Bearer " + token(c.post("/api/platform/impersonate", json={"tenant_id": "t_site", "user_id": "u_boss"},
                                                      headers=B))}
ok(c.get("/api/platform/users", headers=me_view).status_code == 403, "a 'view as' session never opens the platform admin")
db._client.drop_database("va_test_owner")
