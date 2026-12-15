import os, sys, threading
os.environ["MONGO_DB"] = "va_test_phone_pool"
sys.path.insert(0, os.getcwd())
from app.models import db
assert db.db.name == "va_test_phone_pool", db.db.name
db._client.drop_database("va_test_phone_pool")
db.ensure_indexes()
from app.http.controllers import twilio
from app.services import phone_admin as pa
from app.http.controllers.base import ApiError
from app.http.controllers import telephony
HOOK = "https://x.test/api/twilio/voice"
twilio.public_url = lambda p, **q: "https://x.test" + p
connected = []
twilio.connect_number = lambda t: connected.append(t["telephony"]["phone_number"]) or True
twilio.creds = lambda: ("ACx", "tok")
NUMS = [
  {"sid": "1", "number": "+18149043909", "name": "support", "voice_url": "https://handler.twilio.com/twiml/EH586", "routed": False},  # Linphone bin
  {"sid": "2", "number": "+15550000001", "name": "", "voice_url": "https://demo.twilio.com/welcome/voice/", "routed": False},      # new
  {"sid": "3", "number": "+15550000002", "name": "", "voice_url": "", "routed": True},                                              # sip trunk
  {"sid": "4", "number": "+15550000003", "name": "", "voice_url": HOOK, "routed": False},                                           # ours, freed
  {"sid": "5", "number": "+441130000001", "name": "", "voice_url": "", "routed": False},                                            # UK free
]
twilio.list_numbers = lambda account=None, provider=None: [dict(n) for n in NUMS]
admin = {"_id": "u1", "email": "a@x"}
def mk(i, region): db.tenants.insert_one({"_id": i, "name": i, "region": region, "public_key": i}); return db.tenants.find_one({"_id": i})
def num(i): return (db.tenants.find_one({"_id": i}).get("telephony") or {}).get("phone_number")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)

a, b, c, uk = mk("us_a", "us"), mk("us_b", "us"), mk("us_c", "us"), mk("uk_a", "uk")
ok(pa.give_number(a) == "+15550000001", "US business gets the new (demo URL) number, not the Linphone one")
ok(pa.give_number(a) == "+15550000001", "asking again keeps the same number")
ok(pa.give_number(b) == "+15550000003", "second US business gets our freed number; SIP-trunk one skipped")
ok(pa.give_number(c) is None, "third US business: none free (Linphone + trunk never auto-given)")
ok(pa.give_number(uk) == "+441130000001", "UK business gets the +44 number")

# admin: keep, free, move
pa.assign_number("+15550000003", None, admin, keep=True)
ok(num("us_b") is None and "+15550000003" in pa._reserved(), "admin keeps a number: taken off the business, marked kept")
ok(pa.give_number(c) is None, "kept number is not given out")
pa.assign_number("+15550000003", None, admin)
ok("+15550000003" not in pa._reserved(), "admin frees it: no longer kept")
ok(pa.give_number(c) == "+15550000003", "freed number goes to the next business")
pa.assign_number("+15550000003", "us_b", admin)
ok(num("us_b") == "+15550000003" and num("us_c") is None, "admin moves a number from one business to another")
pa.assign_number("+15550000003", "us_b", admin)
ok(num("us_b") == "+15550000003", "re-saving the same assignment works (unique index ok)")
pa.assign_number("+18149043909", None, admin, keep=True)
v = {n["number"]: n for n in pa.view()["numbers"]}
ok(v["+18149043909"]["kept"] and v["+18149043909"]["elsewhere"] and not v["+15550000001"]["elsewhere"], "view: support line shows kept + elsewhere")

# unique index: a second business can't hold the same number
from pymongo.errors import DuplicateKeyError
try:
    db.tenants.update_one({"_id": "us_c"}, {"$set": {"telephony.phone_number": "+15550000001"}}); ok(False, "unique index")
except DuplicateKeyError: ok(True, "unique index blocks two businesses on one number")

# race: two new businesses, one free number
db.tenants.update_many({}, {"$set": {"telephony.phone_number": None}})
NUMS[:] = [NUMS[1]]
r1, r2 = mk("race1", "us"), mk("race2", "us"); out = {}
ts = [threading.Thread(target=lambda t=t: out.__setitem__(t["_id"], pa.give_number(t))) for t in (r1, r2)]
[t.start() for t in ts]; [t.join() for t in ts]
ok(sorted(map(str, out.values())) == ["+15550000001", "None"], f"race: exactly one gets it {out}")

# owner API: no number field, enabling auto-gives, none free -> notice + switch off
from app.services import handover; handover.has_feature = lambda t, f: True
d = telephony.put_telephony(telephony.TelephonyIn(enabled=True), tenant=mk("api1", "us"))
ok(d["notice"] and not d["enabled"] and not d["phone_number"], "owner turns on with none free: switch off + notice")
NUMS.append({"sid": "9", "number": "+15550000009", "name": "", "voice_url": "", "routed": False})
d = telephony.put_telephony(telephony.TelephonyIn(enabled=True), tenant=db.tenants.find_one({"_id": "api1"}))
ok(d["enabled"] and d["phone_number"] == "+15550000009" and d["notice"] is None, "owner turns on: gets a number, enabled")
x = telephony.TelephonyIn.model_validate({"phone_number": "+18149043909", "enabled": True})
ok(not hasattr(x, "phone_number"), "owner can't send a phone_number any more (ignored)")
db._client.drop_database("va_test_phone_pool")
