"""Twilio and SignalWire in use at the same time: each business's number keeps its own provider for calls,
transfers and webhooks; new numbers come from the default first. Throwaway database, mocked provider APIs."""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import sys
import tempfile
from urllib.parse import urlencode

os.environ["MONGO_DB"] = "va_test_two_providers"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-two-providers-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  CALL_FOR_ALL_PLANS="1", PUBLIC_URL="https://x.test")
sys.path.insert(0, os.getcwd())

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.utils import config
from app.models import db
from app.services import handover  # noqa: E402
from app.http.controllers import platform as platform_api, telephony  # noqa: E402
from app.main import app  # noqa: E402
from app.services import phone_admin as pa, system_checks  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402
from app.http.controllers import twilio, web_transfer  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (None if c else sys.exit(1))  # noqa: E731

db._client.drop_database("va_test_two_providers")
db.ensure_indexes()
twilio.forget_creds()

SPACE = "acme-voice.signalwire.com"
PID = "11111111-2222-3333-4444-555555555555"
API_TOK = "PT_secret_api_token_1234"
SIGN_KEY = "PSK_secret_signing_key_9876"
TW_SID = "AC" + "a1" * 16
TW_TOK = "tw_secret_auth_token_5678"

# ---------- fake HTTP transport for Twilio + SignalWire REST calls ----------
calls_log = []
sw_numbers = [
    {"sid": "sw-num-1", "phone_number": "+15557770001", "friendly_name": "Main US", "voice_url": "",
     "voice_application_sid": None, "trunk_sid": None},
    {"sid": "sw-num-2", "phone_number": "+441137770002", "friendly_name": "Main UK", "voice_url": "",
     "voice_application_sid": None, "trunk_sid": None},
]
tw_numbers = [
    {"sid": "PN1", "phone_number": "+15551110001", "friendly_name": "Twilio US", "voice_url": "",
     "voice_application_sid": None, "trunk_sid": None},
]


class FakeResp:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class FakeClient:
    def __init__(self, timeout=10, auth=None):
        self.auth = auth

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def request(self, method, url, data=None, params=None):
        calls_log.append((method, url, self.auth, data or params))
        if url.startswith(f"https://{SPACE}/api/laml/2010-04-01/Accounts/{PID}"):
            if self.auth != (PID, API_TOK):
                return FakeResp(401, {"message": "Unauthorized"})
            if url.endswith(f"/Accounts/{PID}.json"):
                return FakeResp(200, {"sid": PID, "friendly_name": "Acme Space", "status": "active"})
            if url.endswith("/IncomingPhoneNumbers.json"):
                return FakeResp(200, {"incoming_phone_numbers": [dict(n) for n in sw_numbers]})
            if "/IncomingPhoneNumbers/" in url and method == "POST":
                sid = url.rsplit("/", 1)[-1].replace(".json", "")
                for n in sw_numbers:
                    if n["sid"] == sid:
                        n["voice_url"] = (data or {}).get("VoiceUrl", "")
                        return FakeResp(200, dict(n))
                return FakeResp(404, {"message": "Not found"})
            if url.endswith("/Calls.json") and method == "POST":
                return FakeResp(201, {"sid": "CA_sw_out_1"})
            if "/Calls/" in url and method == "POST":
                return FakeResp(200, {"sid": url.rsplit("/", 1)[-1].replace(".json", "")})
        if url.startswith(f"https://api.twilio.com/2010-04-01/Accounts/{TW_SID}"):
            if self.auth != (TW_SID, TW_TOK):
                return FakeResp(401, {"message": "Unauthorized"})
            if url.endswith(f"/Accounts/{TW_SID}.json"):
                return FakeResp(200, {"sid": TW_SID, "friendly_name": "Twilio Biz", "status": "active"})
            if url.endswith("/IncomingPhoneNumbers.json"):
                return FakeResp(200, {"incoming_phone_numbers": [dict(n) for n in tw_numbers]})
            if "/IncomingPhoneNumbers/" in url and method == "POST":
                sid = url.rsplit("/", 1)[-1].replace(".json", "")
                for n in tw_numbers:
                    if n["sid"] == sid:
                        n["voice_url"] = (data or {}).get("VoiceUrl", "")
                        return FakeResp(200, dict(n))
            if url.endswith("/Calls.json") and method == "POST":
                return FakeResp(201, {"sid": "CA_tw_out_1"})
            if "/Calls/" in url and method == "POST":
                return FakeResp(200, {"sid": url.rsplit("/", 1)[-1].replace(".json", "")})
        return FakeResp(404, {"message": "Unknown"})


real_httpx_client = twilio.httpx.Client
twilio.httpx.Client = FakeClient
handover.has_feature = lambda tenant, feat: True
boss = {"_id": "u_boss", "email": "boss@example.com", "platform_admin": True}
app.dependency_overrides[platform_api.platform_admin] = lambda: boss
TW_BASE = f"https://api.twilio.com/2010-04-01/Accounts/{TW_SID}"
SW_BASE = f"https://{SPACE}/api/laml/2010-04-01/Accounts/{PID}"


def last_call_url():
    return [c for c in calls_log if c[0] == "POST" and "/Calls" in c[1]][-1][1]


with TestClient(app) as tc:
    tc.put("/api/platform/twilio", json={"account_sid": TW_SID, "auth_token": TW_TOK})
    tc.put("/api/platform/signalwire", json={"space_url": SPACE, "project_id": PID, "api_token": API_TOK,
                                             "signing_key": SIGN_KEY})
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["signalwire"], "default": "twilio"})
    ok(r.status_code == 422, "the default has to be a provider in use")
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["twilio", "signalwire"], "default": "twilio"})
    d = r.json()["data"]
    ok(r.status_code == 200 and d["enabled"] == ["twilio", "signalwire"] and d["default"] == "twilio",
       "both providers in use, Twilio the default")
    ok(len(d["numbers"]) == 3 and [n["provider"] for n in d["numbers"]] == ["twilio", "signalwire", "signalwire"],
       "numbers from both accounts listed together, each with its provider, the default's first")

# a business gets the default's number; the next one, with none left there, the other provider's
a, _ = new_tenant("Alpha Roofing", "https://alpha.example", ["alpha.example"], "us")
b, _ = new_tenant("Beta Roofing", "https://beta.example", ["beta.example"], "us")
db.tenants.insert_many([a, b])
ra = telephony.put_telephony(telephony.TelephonyIn(enabled=True), tenant=db.tenants.find_one({"_id": a["_id"]}))
rb = telephony.put_telephony(telephony.TelephonyIn(enabled=True), tenant=db.tenants.find_one({"_id": b["_id"]}))
ok(ra["phone_number"] == "+15551110001" and ra["provider"] == "twilio" and ra["webhook_url"].endswith("/api/twilio/voice"),
   f"first business gets the default (Twilio) number ({ra['phone_number']}, {ra['provider']})")
ok(rb["phone_number"] == "+15557770001" and rb["provider"] == "signalwire"
   and rb["webhook_url"].endswith("/api/signalwire/voice") and rb["connected"],
   f"next business gets a SignalWire number when Twilio has none free ({rb['phone_number']}, {rb['provider']})")
A, B = db.tenants.find_one({"_id": a["_id"]}), db.tenants.find_one({"_id": b["_id"]})
ok(twilio.ready(A) and twilio.ready(B), "both businesses take calls at the same time")

# each call comes in through its own provider and stays there
with TestClient(app) as tc:
    tw_url = "https://x.test/api/twilio/voice"
    form_a = {"To": "+15551110001", "From": "+12145550100", "CallSid": "CA_a_1"}
    r_a = tc.post("/api/twilio/voice", data=form_a, headers={"X-Twilio-Signature": twilio.signature(tw_url, form_a, TW_TOK)})
    ok(r_a.status_code == 200 and f"wss://x.test/api/twilio/stream/{a['_id']}" in r_a.text,
       "a Twilio call is verified with Twilio's token and streams on the Twilio path")
    sw_url = "https://x.test/api/signalwire/voice"
    form_b = {"To": "+15557770001", "From": "+12145550101", "CallSid": "CA_b_1"}
    raw_b = urlencode(form_b).encode()
    r_b = tc.post("/api/signalwire/voice", content=raw_b, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "X-SignalWire-Signature": twilio.signalwire_signature(sw_url, raw_b, SIGN_KEY, "sha256")})
    ok(r_b.status_code == 200 and f"wss://x.test/api/signalwire/stream/{b['_id']}" in r_b.text,
       "at the same time, a SignalWire call is verified with SignalWire's key and streams on its path")
    r_x = tc.post("/api/twilio/voice", data=form_a, headers={"X-Twilio-Signature": twilio.signature(tw_url, form_a, SIGN_KEY)})
    ok(r_x.status_code == 403, "a Twilio webhook signed with the SignalWire key is refused while Twilio is in use")

for t_, conv_id, sid in ((A, "conv_a", "CA_a_1"), (B, "conv_b", "CA_b_1")):
    db.conversations.insert_one({"_id": conv_id, "tenant_id": t_["_id"], "state": {"lead": {"name": "Jo"}}})
    db.calls.insert_one({"_id": "call_" + conv_id, "tenant_id": t_["_id"], "conversation_id": conv_id, "call_sid": sid})
ok(twilio.transfer(A, {"_id": "conv_a"}, "CA_a_1", "+12145550199") and last_call_url().startswith(TW_BASE),
   "a transfer on the Twilio business's call goes through Twilio")
ok(twilio.transfer(B, {"_id": "conv_b"}, "CA_b_1", "+12145550199") and last_call_url().startswith(SW_BASE),
   "a transfer on the SignalWire business's call goes through SignalWire")
vm = twilio.voicemail(B, "conv_b", "Leave a message")
ok("/api/signalwire/recording" in vm, "voicemail on the SignalWire number records through SignalWire")

# the default changes; numbers stay with their provider
with TestClient(app) as tc:
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["twilio", "signalwire"], "default": "signalwire"})
    ok(r.status_code == 200 and r.json()["data"]["default"] == "signalwire", "SignalWire made the default")
A = db.tenants.find_one({"_id": a["_id"]})
ok(twilio.provider_for(A) == "twilio" and twilio.ready(A)
   and twilio.transfer(A, {"_id": "conv_a"}, "CA_a_1", "+12145550199") and last_call_url().startswith(TW_BASE),
   "the Twilio business stays on Twilio after the default changes")
ok(pa.provider_for_number("+15551110001") == "twilio" and pa.provider_for_number("+441137770002") == "signalwire"
   and pa.provider_for_number("+441137770002", "twilio") == "twilio",
   "the admin's call goes through the From number's provider (or the one chosen)")

# using one again: refused while businesses still have the other's numbers
with TestClient(app) as tc:
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["signalwire"], "default": "signalwire"})
    ok(r.status_code == 409 and "Twilio number" in r.text, "can't stop using Twilio while a business has a Twilio number")
    tc.post("/api/platform/telephony/assign", json={"number": "+15551110001", "tenant_id": None})
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["signalwire"], "default": "signalwire"})
    ok(r.status_code == 200 and r.json()["data"]["enabled"] == ["signalwire"]
       and all(n["provider"] == "signalwire" for n in r.json()["data"]["numbers"]),
       "once its number is freed, SignalWire alone can be used")
checks = {c["key"]: c for c in system_checks.system_checks()}
ok(checks["phone"]["status"] == "ok" and "SignalWire" in checks["phone"]["detail"], "system checks name the provider in use")
with TestClient(app) as tc:
    r = tc.put("/api/platform/telephony/providers", json={"enabled": ["twilio", "signalwire"], "default": "twilio"})
checks = {c["key"]: c for c in system_checks.system_checks()}
ok("Twilio and SignalWire are set up" in checks["phone"]["detail"], "system checks name both when both are in use")

app.dependency_overrides.clear()
twilio.httpx.Client = real_httpx_client
db._client.drop_database("va_test_two_providers")
