"""SignalWire Compatibility API (LaML) support & Twilio <-> SignalWire switching checks.
Throwaway database, mocked HTTP client for SignalWire/Twilio REST APIs. One PASS/FAIL line per check."""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import sys
import tempfile
from urllib.parse import urlencode

os.environ["MONGO_DB"] = "va_test_signalwire"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-signalwire-")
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

db._client.drop_database("va_test_signalwire")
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
        return FakeResp(404, {"message": "Unknown"})


real_httpx_client = twilio.httpx.Client
twilio.httpx.Client = FakeClient

# ---------- 1. Space URL normalization & validation ----------
ok(twilio.normalize_space_url("https://Acme-Voice.SignalWire.com/") == SPACE, "normalizes https:// and trailing slash")
ok(twilio.normalize_space_url("http://acme-voice.signalwire.com") == SPACE, "normalizes http://")
ok(twilio.normalize_space_url("acme-voice.signalwire.com/api") is None, "rejects paths in space URL")
ok(twilio.normalize_space_url("localhost") is None, "rejects single-label hostname")
ok(twilio.valid_project_id(PID) and not twilio.valid_project_id(TW_SID), "UUID validation accepts UUID and rejects Twilio SID")

# ---------- 2. Platform Admin API: configure both, switch back & forth without wiping ----------
boss = {"_id": "u_boss", "email": "boss@example.com", "platform_admin": True}
app.dependency_overrides[platform_api.platform_admin] = lambda: boss

with TestClient(app) as tc:
    # Cannot switch to unconfigured provider
    r_bad_sw = tc.put("/api/platform/telephony/provider", json={"provider": "signalwire"})
    ok(r_bad_sw.status_code == 409, "cannot switch to SignalWire before it is connected")

    # Invalid SignalWire inputs
    r_bad_url = tc.put("/api/platform/signalwire", json={
        "space_url": "bad-host", "project_id": PID, "api_token": API_TOK, "signing_key": SIGN_KEY
    })
    ok(r_bad_url.status_code == 422, "invalid SignalWire space URL returns 422")
    r_bad_pid = tc.put("/api/platform/signalwire", json={
        "space_url": SPACE, "project_id": TW_SID, "api_token": API_TOK, "signing_key": SIGN_KEY
    })
    ok(r_bad_pid.status_code == 422, "invalid SignalWire Project ID (non-UUID) returns 422")

    # Save SignalWire with https:// prefix & trailing slash -> normalized
    r_sw = tc.put("/api/platform/signalwire", json={
        "space_url": f"https://{SPACE}/", "project_id": PID, "api_token": API_TOK, "signing_key": SIGN_KEY
    })
    ok(r_sw.status_code == 200, "saves SignalWire credentials after LaML account check")
    d = r_sw.json()["data"]
    ok(d["provider"] == "signalwire" and d["configured"] and d["providers"]["signalwire"]["space_url"] == SPACE,
       f"SignalWire inferred as active when only SignalWire is configured ({d['provider']})")
    ok(d["webhook_url"] == "https://x.test/api/signalwire/voice" and len(d["numbers"]) == 2,
       "SignalWire numbers listed and webhook URL points to /api/signalwire/voice")
    sw_doc = db.platform_settings.find_one({"_id": "signalwire"})
    ok(sw_doc and sw_doc.get("api_token_sealed") and API_TOK not in str(sw_doc) and SIGN_KEY not in str(sw_doc),
       "SignalWire API token and signing key are stored encrypted")

    # Re-save with blank secrets preserves encrypted secrets
    r_sw2 = tc.put("/api/platform/signalwire", json={
        "space_url": SPACE, "project_id": PID, "api_token": "", "signing_key": ""
    })
    ok(r_sw2.status_code == 200 and r_sw2.json()["data"]["providers"]["signalwire"]["has_signing_key"],
       "blank token/signing_key on update preserves saved secrets")

    # Save Twilio too — SignalWire stays saved!
    r_tw = tc.put("/api/platform/twilio", json={"account_sid": TW_SID, "auth_token": TW_TOK})
    ok(r_tw.status_code == 200, "saves Twilio credentials alongside SignalWire")
    d_tw = r_tw.json()["data"]
    ok(d_tw["providers"]["twilio"]["configured"] and d_tw["providers"]["signalwire"]["configured"],
       "both Twilio and SignalWire remain configured independently")

    # Switch to Twilio and verify Twilio numbers show, then switch back to SignalWire
    sw_to_tw = tc.put("/api/platform/telephony/provider", json={"provider": "twilio"})
    ok(sw_to_tw.status_code == 200 and sw_to_tw.json()["data"]["provider"] == "twilio"
       and sw_to_tw.json()["data"]["numbers"][0]["number"] == "+15551110001",
       "switching to Twilio shows Twilio numbers and webhook URLs")
    tw_to_sw = tc.put("/api/platform/telephony/provider", json={"provider": "signalwire"})
    ok(tw_to_sw.status_code == 200 and tw_to_sw.json()["data"]["provider"] == "signalwire"
       and tw_to_sw.json()["data"]["providers"]["twilio"]["configured"]
       and len(tw_to_sw.json()["data"]["numbers"]) == 2,
       "switching back to SignalWire keeps Twilio saved and restores SignalWire numbers")

    # Remove Twilio credentials -> SignalWire stays intact
    tc.put("/api/platform/twilio", json={"account_sid": "", "auth_token": ""})
    ok(db.platform_settings.find_one({"_id": "twilio"}) is None and twilio.configured("signalwire")
       and not twilio.configured("twilio"),
       "removing Twilio leaves SignalWire credentials untouched")

# ---------- 3. Tenant telephony API + system_checks reflect active provider ----------
t, admin_token = new_tenant("Apex Roofing", "https://apex.example", ["apex.example"], "us")
t["billing"] = {"overrides": {"features_add": ["human_handover", "phone_number", "live_calls", "call_transfer"]}}
t["forwarding"] = {"numbers": {"owner": "+12145550199"},
                   "rules": [{"intents": ["human"], "when": "any", "action": "forward", "to": "owner", "reason": "Asked"}]}
db.tenants.insert_one(t)
handover.has_feature = lambda tenant, feat: True

res_tel = telephony.put_telephony(telephony.TelephonyIn(enabled=True), tenant=t)
ok(res_tel["provider"] == "signalwire" and res_tel["phone_number"] == "+15557770001"
   and res_tel["webhook_url"] == "https://x.test/api/signalwire/voice" and res_tel["connected"],
   f"enabling calls on tenant gets a SignalWire number and sets SignalWire webhooks ({res_tel})")

checks = {c["key"]: c for c in system_checks.system_checks()}
ok(checks["phone"]["status"] == "ok" and "SignalWire" in checks["phone"]["detail"] and "phone_signing" not in checks,
   "system_checks reports SignalWire is set up when signing key is present")

# ---------- 4. Webhook signature verification + TwiML/LaML + recording + web_transfer ----------
with TestClient(app) as tc:
    voice_url = "https://x.test/api/signalwire/voice"
    form_data = {"To": "+15557770001", "From": "+12145550100", "CallSid": "CA_sw_in_1"}
    raw_body = urlencode(form_data).encode()

    # 4a. Reject missing / wrong signatures
    ok(tc.post("/api/signalwire/voice", data=form_data).status_code == 403, "missing signature rejected (403)")
    wrong_tw_sig = twilio.signature(voice_url, form_data, secret=API_TOK)
    ok(tc.post("/api/signalwire/voice", data=form_data, headers={"X-Twilio-Signature": wrong_tw_sig}).status_code == 403,
       "X-Twilio-Signature signed with API token instead of signing_key rejected (403)")

    # 4b. Accept X-Twilio-Signature signed with SignalWire signing_key
    compat_sig = twilio.signature(voice_url, form_data, secret=SIGN_KEY)
    r_compat = tc.post("/api/signalwire/voice", data=form_data, headers={"X-Twilio-Signature": compat_sig})
    ok(r_compat.status_code == 200 and f"wss://x.test/api/signalwire/stream/{t['_id']}" in r_compat.text,
       "X-Twilio-Signature signed with SignalWire signing_key accepted and returns <Stream>")

    # 4c. Accept X-SignalWire-Signature (HMAC-SHA256 hex)
    sw_sha256_sig = twilio.signalwire_signature(voice_url, raw_body, SIGN_KEY, "sha256")
    r_sw256 = tc.post("/api/signalwire/voice", content=raw_body,
                      headers={"Content-Type": "application/x-www-form-urlencoded", "X-SignalWire-Signature": sw_sha256_sig})
    ok(r_sw256.status_code == 200 and "<Connect><Stream" in r_sw256.text,
       "X-SignalWire-Signature (HMAC-SHA256 hex) accepted")

    # 4d. Accept X-Signalwire-SHA256-Signature and X-SignalWire-Signature (HMAC-SHA1 hex)
    sw_hdr_256 = tc.post("/api/signalwire/voice", content=raw_body,
                         headers={"Content-Type": "application/x-www-form-urlencoded",
                                  "X-Signalwire-SHA256-Signature": sw_sha256_sig})
    sw_sha1_sig = twilio.signalwire_signature(voice_url, raw_body, SIGN_KEY, "sha1")
    sw_hdr_1 = tc.post("/api/signalwire/voice", content=raw_body,
                       headers={"Content-Type": "application/x-www-form-urlencoded",
                                "X-SignalWire-Signature": sw_sha1_sig})
    ok(sw_hdr_256.status_code == 200 and sw_hdr_1.status_code == 200,
       "X-Signalwire-SHA256-Signature and X-SignalWire-Signature (SHA-1 hex) accepted")

    # 4e. Also works via /api/twilio/voice when SignalWire is active
    tw_alias_url = "https://x.test/api/twilio/voice"
    alias_sig = twilio.signalwire_signature(tw_alias_url, raw_body, SIGN_KEY, "sha256")
    r_alias = tc.post("/api/twilio/voice", content=raw_body,
                      headers={"Content-Type": "application/x-www-form-urlencoded", "X-SignalWire-Signature": alias_sig})
    ok(r_alias.status_code == 200, "/api/twilio/voice also validates SignalWire signature when SignalWire is active")

    # 4f. stream_token, link_token, outbound transfer & bridge work with no Twilio creds
    st_tok = twilio.stream_token(t["_id"], "CA_sw_in_1")
    ok(twilio.check_stream_token(t["_id"], "CA_sw_in_1", st_tok), "stream_token works with only SignalWire configured")
    conv = {"_id": "conv_sw_1", "tenant_id": t["_id"], "state": {"lead": {"name": "Jane"}}}
    db.conversations.insert_one(conv)
    db.calls.insert_one({"_id": "call_sw_1", "tenant_id": t["_id"], "conversation_id": conv["_id"], "call_sid": "CA_sw_in_1"})
    t_fresh = db.tenants.find_one({"_id": t["_id"]})
    ok(twilio.transfer(t_fresh, conv, "CA_sw_in_1", "+12145550199"), "outbound transfer() works with SignalWire")
    ok(twilio.bridge(t_fresh, conv, "+12145550199", "+12145550188"), "outbound bridge() works with SignalWire")
    last_dial = [c for c in calls_log if c[1].endswith("/Calls.json")][-1]
    ok(last_dial[1] == f"https://{SPACE}/api/laml/2010-04-01/Accounts/{PID}/Calls.json"
       and last_dial[3]["StatusCallback"] == "https://x.test/api/signalwire/status",
       "outbound Calls.json hits SignalWire LaML URL with /api/signalwire/status callback")

    # 4g. Recording webhook accepts SignalWire RecordingUrl
    rec_url_path = f"/api/signalwire/recording?tenant={t['_id']}&conv={conv['_id']}&sig={twilio.link_token(t['_id'], conv['_id'])}"
    rec_full = "https://x.test" + rec_url_path
    rec_params = {"RecordingUrl": f"https://{SPACE}/api/laml/2010-04-01/Accounts/{PID}/Recordings/RE123",
                  "RecordingDuration": "12", "From": "+12145550100"}
    rec_sig = twilio.signature(rec_full, rec_params, secret=SIGN_KEY)
    r_rec = tc.post(rec_url_path, data=rec_params, headers={"X-Twilio-Signature": rec_sig})
    conv_after = db.conversations.find_one({"_id": conv["_id"]})
    ok(r_rec.status_code == 200 and any("RE123.mp3" in m["text"] for m in conv_after.get("messages") or []),
       "recording webhook accepts SignalWire RecordingUrl")

    # 4h. web_transfer works via /api/signalwire/web-answer & web-accept
    class FakeWebCall:
        def __init__(self):
            self.tenant, self.conv = t_fresh, conv
            self.done = asyncio.Event()
        async def send(self, evt): pass
        async def send_bytes(self, data): pass

    br = web_transfer.Bridge(FakeWebCall())
    br.legs["CA_wt_1"] = "ringing"
    web_transfer._bridges[br.id] = br
    wa_path = f"/api/signalwire/web-answer?tenant={t['_id']}&b={br.id}&n=0&sig={twilio.link_token(t['_id'], br.id, 0)}"
    wa_params = {"CallSid": "CA_wt_1"}
    wa_raw = urlencode(wa_params).encode()
    wa_sig = twilio.signalwire_signature("https://x.test" + wa_path, wa_raw, SIGN_KEY, "sha256")
    r_wa = tc.post(wa_path, content=wa_raw, headers={"Content-Type": "application/x-www-form-urlencoded",
                                                    "X-SignalWire-Signature": wa_sig})
    ok(r_wa.status_code == 200 and "/api/signalwire/web-accept" in r_wa.text,
       "web_transfer web-answer returns /api/signalwire/web-accept Gather")
    wacc_path = f"/api/signalwire/web-accept?tenant={t['_id']}&b={br.id}&n=0&sig={twilio.link_token(t['_id'], br.id, 0)}"
    wacc_params = {"CallSid": "CA_wt_1", "Digits": "1"}
    wacc_raw = urlencode(wacc_params).encode()
    wacc_sig = twilio.signalwire_signature("https://x.test" + wacc_path, wacc_raw, SIGN_KEY, "sha256")
    r_wacc = tc.post(wacc_path, content=wacc_raw, headers={"Content-Type": "application/x-www-form-urlencoded",
                                                          "X-SignalWire-Signature": wacc_sig})
    ok(r_wacc.status_code == 200 and f"wss://x.test/api/signalwire/web-bridge/{t['_id']}" in r_wacc.text
       and br.accepted == "CA_wt_1",
       "web_transfer web-accept streams to /api/signalwire/web-bridge")
    web_transfer._bridges.clear()

# ---------- 5. .env fallback & missing signing_key check ----------
with TestClient(app) as tc:
    tc.put("/api/platform/signalwire", json={"space_url": "", "project_id": "", "api_token": "", "signing_key": ""})
config.SIGNALWIRE_SPACE_URL = f"https://{SPACE}/"
config.SIGNALWIRE_PROJECT_ID = PID
config.SIGNALWIRE_API_TOKEN = API_TOK
config.SIGNALWIRE_SIGNING_KEY = ""
twilio.forget_creds()
ok(twilio.configured("signalwire") and twilio.signalwire_creds()["space_url"] == SPACE,
   ".env fallback works and normalizes SIGNALWIRE_SPACE_URL")
checks2 = {c["key"]: c for c in system_checks.system_checks()}
ok("phone_signing" in checks2 and checks2["phone_signing"]["status"] == "warn",
   "system_checks warns when SignalWire signing key is missing")
with TestClient(app) as tc:
    # Webhook without signing_key configured must return 403
    r_nokey = tc.post("/api/signalwire/voice", data={"To": "+15557770001"},
                      headers={"X-SignalWire-Signature": "anything"})
    ok(r_nokey.status_code == 403, "webhook rejected (403) when SignalWire signing key is missing")

app.dependency_overrides.clear()
twilio.httpx.Client = real_httpx_client
db._client.drop_database("va_test_signalwire")
