"""Testing on localhost (Security page): only where the server allows it (config.ALLOW_LOCALHOST, on in development).
In production no business's widget answers on a localhost page, even one that switched it on before; the page
offers no switch, and sending it changes nothing while the other settings still save. In development the switch
works both ways. Throwaway database; production-like address. One PASS/FAIL line per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_localhost"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-localhost-")
os.environ.pop("ALLOW_LOCALHOST", None)
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  PUBLIC_URL="https://reyoz.example")      # production: not development, so localhost testing is off
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.utils import config
from app.models import db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
client = TestClient(app)

t, token = new_tenant("Shop", "https://shop.example", ["shop.example", "www.shop.example"], "uk")
t["security"] = {"allow_localhost": True}          # switched on before this change
db.tenants.insert_one(t)
auth = {"Authorization": "Bearer " + token}


def widget_from(origin):
    return client.get(f"/api/widget/{t['public_key']}/config", headers={"Origin": origin}).status_code


def security():
    return client.get("/api/admin/security", headers=auth).json()["data"]


ok(not config.DEV_MODE and not config.ALLOW_LOCALHOST, "production settings: not development, localhost testing off")
ok(widget_from("http://localhost:5173") == 403 and widget_from("http://127.0.0.1:8000") == 403,
   "a localhost page gets no answer, even for a business that switched it on before")
ok(widget_from("https://shop.example") == 402 and widget_from(config.PUBLIC_URL) == 200,
   "its own website still passes the website check (then needs a plan); our dashboard's test chat still works")
s = security()
ok(s["localhost_testing"] is False and s["allow_localhost"] is False, "the Security page gets no switch to offer, and it reads off")
db.tenants.update_one({"_id": t["_id"]}, {"$unset": {"security.allow_localhost": ""}})
r = client.put("/api/admin/security", headers=auth, json={"allow_localhost": True, "allow_subdomains": True})
s2 = r.json()["data"]
ok(r.status_code == 200 and s2["allow_localhost"] is False and s2["allow_subdomains"] is True
   and "allow_localhost" not in db.tenants.find_one({"_id": t["_id"]})["security"]
   and widget_from("http://localhost:5173") == 403,
   "sending it anyway changes nothing (nothing saved for it), and the other settings still save")

config.ALLOW_LOCALHOST = True                      # development (or a test server that allows it)
s = security()
ok(s["localhost_testing"] is True and s["allow_localhost"] is True and widget_from("http://localhost:5173") == 200,
   "in development: the switch is offered, and on, a localhost page gets answers")
client.put("/api/admin/security", headers=auth, json={"allow_localhost": False})
ok(security()["allow_localhost"] is False and widget_from("http://localhost:5173") == 403, "switched off there: refused")
db.tenants.update_one({"_id": t["_id"]}, {"$unset": {"security": ""}})
ok(security()["allow_localhost"] is True, "never set: on in development")

db._client.drop_database("va_test_localhost")
