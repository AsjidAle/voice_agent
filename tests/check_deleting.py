import os, sys, tempfile
os.environ["MONGO_DB"] = "va_test_delete"; os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-del-")
os.environ.pop("PLATFORM_DELETE_KEY_HASH", None); os.environ["DELETE_GRACE_DAYS"] = "7"; os.environ["PLATFORM_ADMIN_EMAIL"] = "boss@x.com"
sys.path.insert(0, os.getcwd())
from app.models import db
from app.services import accounts, org_deletion
from app.services import organisations as orgs, platform_users as pu
from app.http.controllers.base import ApiError
db._client.drop_database("va_test_delete")
org_deletion._alert = lambda *a, **k: None        # no emails in the test
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
def err(fn, *a, **k):
    try: fn(*a, **k); return None
    except ApiError as e: return (e.status_code, e.detail)
def user(uid, email, admin=False, pw="Correct-Horse-9"):
    accounts.users.insert_one({"_id": uid, "email": email, "password_hash": accounts.hash_password(pw), "platform_admin": admin, "created_at": db.now()})
    return accounts.users.find_one({"_id": uid})
def org(tid, name, members, paying=False):
    db.tenants.insert_one({"_id": tid, "name": name, "public_key": "pk_" + tid, **({"billing": {"subscription_id": "sub_1", "provider": "paddle", "status": "active"}} if paying else {})})
    for i, (uid, role) in enumerate(members):
        accounts.memberships.insert_one({"_id": f"m_{tid}_{i}", "tenant_id": tid, "user_id": uid, "role": role})
    db.conversations.insert_one({"tenant_id": tid, "x": 1}); db.leads.insert_one({"tenant_id": tid, "x": 1})
admin = user("u_admin", "boss@x.com", admin=True)
user("u_a", "a@x.com"); user("u_b", "b@x.com"); user("u_c", "c@x.com"); user("u_d", "d@x.com")
org("t1", "Alpha Roofing", [("u_a", "owner")])
org("t2", "Beta Gutters", [("u_b", "owner"), ("u_c", "member")])
org("t3", "Gamma Ltd", [("u_d", "owner")], paying=True)
ok(org_deletion.confirm_with() == "password", "no deletion key set: confirmed with the admin's password")

# businesses
ok(err(orgs.delete, "t1", "Alpha Roofing", "wrong-pw", admin, "1.1.1.1", now=True)[0] == 403, "wrong password: refused (403)")
ok(err(orgs.delete, "t1", "Alpha", "Correct-Horse-9", admin, "1.1.1.1", now=True)[0] == 422, "name not typed exactly: refused")
ok(err(orgs.delete, "t3", "Gamma Ltd", "Correct-Horse-9", admin, "1.1.1.1", now=True)[0] == 409, "paying subscription: refused")
r = orgs.delete("t1", "Alpha Roofing", "Correct-Horse-9", admin, "1.1.1.1", now=True)
ok(r["erased"] and not db.tenants.find_one({"_id": "t1"}) and not db.conversations.find_one({"tenant_id": "t1"})
   and not accounts.users.find_one({"_id": "u_a"}), "erase now: business, its records and its only member's login are gone")
ok(db.db.platform_audit.find_one({"action": "org.erase", "target": "t1"}) is not None, "audit log: org.erase")
r = orgs.delete("t2", "Beta Gutters", "Correct-Horse-9", admin, "1.1.1.1", now=False)
t2 = db.tenants.find_one({"_id": "t2"})
ok(not r["erased"] and t2["suspended"] and t2["deletion"], "schedule: switched off, kept for the grace period")
ok(err(orgs.erase, "t2", "Beta Gutters", "nope", admin, "1.1.1.1")[0] == 403, "erase early with a wrong password: refused")
orgs.erase("t2", "Beta Gutters", "Correct-Horse-9", admin, "1.1.1.1")
ok(not db.tenants.find_one({"_id": "t2"}) and not accounts.users.find_one({"_id": "u_b"}), "erase a scheduled business now: gone")

# users
db.platform_settings.delete_one({"_id": "delete_key_attempts"})
ok(not accounts.users.find_one({"_id": "u_c"}), "c belonged only to Beta: their login went with it"); user("u_c", "c@x.com")
org("t4", "Delta", [("u_c", "owner"), ("u_d", "member")])          # c: only owner, d stays
org("t5", "Echo", [("u_d", "owner")])                               # d: alone in Echo
p = pu.deletion_preview("u_c")
ok([x["name"] for x in p["needs_owner"]] == ["Delta"] and not p["alone"], f"preview c: only owner of Delta (others remain)")
ok(err(pu.delete, "u_c", "c@x.com", "Correct-Horse-9", False, admin, "1.1.1.1")[0] == 409, "only owner with others: refused")
p = pu.deletion_preview("u_d")
ok(sorted(x["name"] for x in p["alone"]) == ["Echo", "Gamma Ltd"], f"preview d: alone in {[x['name'] for x in p['alone']]}")
ok(err(pu.delete, "u_d", "d@x.com", "Correct-Horse-9", False, admin, "1.1.1.1")[0] == 409, "alone in businesses, no 'also delete': refused")
ok(err(pu.delete, "u_d", "d@x.com", "Correct-Horse-9", True, admin, "1.1.1.1")[0] == 409, "one of them pays: refused")
db.tenants.update_one({"_id": "t3"}, {"$unset": {"billing": ""}})
ok(err(pu.delete, "u_d", "x@x.com", "Correct-Horse-9", True, admin, "1.1.1.1")[0] == 422, "email not typed exactly: refused")
ok(err(pu.delete, "u_admin", "boss@x.com", "Correct-Horse-9", True, admin, "1.1.1.1")[0] == 404, "the main platform admin can't be deleted here")
user("u_admin2", "temp@x.com", admin=True)
ok(err(pu.delete, "u_admin2", "temp@x.com", "Correct-Horse-9", True, accounts.users.find_one({"_id": "u_admin2"}), "1.1.1.1")[0] == 409,
   "deleting yourself: refused")
r = pu.delete("u_d", "D@X.com", "Correct-Horse-9", True, admin, "1.1.1.1")
ok(r["deleted"] and sorted(r["orgs_erased"]) == ["Echo", "Gamma Ltd"] and not accounts.users.find_one({"_id": "u_d"})
   and not accounts.memberships.find_one({"user_id": "u_d"}) and db.tenants.find_one({"_id": "t4"}), "delete d: login, memberships gone; Echo and Gamma erased; Delta kept")
ok(orgs.view("t4")["members"][0]["email"] == "c@x.com", "Delta's people list still works without d")

# lockout after 5 wrong passwords
codes = [err(orgs.delete, "t4", "Delta", "bad", admin, "9.9.9.9", now=True)[0] for _ in range(5)]
ok(codes[-1] == 423 and err(orgs.delete, "t4", "Delta", "Correct-Horse-9", admin, "9.9.9.9", now=True)[0] == 423, f"5 wrong passwords lock deleting for an hour: {codes}")
db._client.drop_database("va_test_delete")
