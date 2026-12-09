"""Platform Admin outbound dialer checks (browser audio bridge + ring-my-phone bridge, Twilio & SignalWire).
Throwaway database, mocked HTTP client, TestClient WebSocket relay. One PASS/FAIL line per check."""
import base64
import json
import os
import sys
import tempfile
from urllib.parse import parse_qs, urlparse

import numpy as np

os.environ["MONGO_DB"] = "va_test_admin_dialer"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-dialer-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  CALL_FOR_ALL_PLANS="1", PUBLIC_URL="https://x.test")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.api import platform as platform_api  # noqa: E402
from app.main import app  # noqa: E402
from app.voice import admin_dialer, twilio  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (None if c else sys.exit(1))  # noqa: E731

db._client.drop_database("va_test_admin_dialer")
db.ensure_indexes()
twilio.forget_creds()

SPACE = "acme-voice.signalwire.com"
PID = "11111111-2222-3333-4444-555555555555"
API_TOK = "PT_tok_dialer_1234"
SIGN_KEY = "PSK_sign_dialer_5678"
TW_SID = "AC" + "b2" * 16
TW_TOK = "tw_tok_dialer_9012"

posted = []
call_seq = 0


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
        global call_seq
        posted.append((method, url, data or params))
        if url.endswith(f"/Accounts/{PID}.json"):
            return FakeResp(200, {"sid": PID, "friendly_name": "Acme", "status": "active"})
        if url.endswith(f"/Accounts/{TW_SID}.json"):
            return FakeResp(200, {"sid": TW_SID, "friendly_name": "Twilio", "status": "active"})
        if url.endswith("/IncomingPhoneNumbers.json"):
            return FakeResp(200, {"incoming_phone_numbers": [
                {"sid": "N1", "phone_number": "+14409043909", "friendly_name": "US Main", "voice_url": "",
                 "voice_application_sid": None, "trunk_sid": None}
            ]})
        if url.endswith("/Calls.json") and method == "POST":
            call_seq += 1
            return FakeResp(201, {"sid": f"CA_out_{call_seq}"})
        if "/Calls/" in url and method == "POST":
            return FakeResp(200, {"sid": url.rsplit("/", 1)[-1].replace(".json", ""), "status": "completed"})
        return FakeResp(404, {"message": "Not found"})


twilio.httpx.Client = FakeClient
boss = {"_id": "u_boss", "email": "boss@example.com", "platform_admin": True}
app.dependency_overrides[platform_api.platform_admin] = lambda: boss

with TestClient(app) as tc:
    # 1. Requires configured provider
    r0 = tc.post("/api/platform/telephony/call", json={
        "from_number": "+14409043909", "to_number": "+12145550199", "mode": "browser"
    })
    ok(r0.status_code == 409, "refuses call when no telephony provider is configured")

    # Configure SignalWire
    tc.put("/api/platform/signalwire", json={
        "space_url": SPACE, "project_id": PID, "api_token": API_TOK, "signing_key": SIGN_KEY
    })

    # 2. Validates E.164 & phone-mode requirements
    r_bad_num = tc.post("/api/platform/telephony/call", json={
        "from_number": "not-a-number", "to_number": "+12145550199", "mode": "browser"
    })
    ok(r_bad_num.status_code == 422, "rejects invalid From number (422)")
    r_bad_phone = tc.post("/api/platform/telephony/call", json={
        "from_number": "+14409043909", "to_number": "+12145550199", "mode": "phone", "my_number": "+12145550199"
    })
    ok(r_bad_phone.status_code == 422, "rejects phone mode when my_number equals to_number")

    # 3. Browser mode outbound call + SignalWire answer + bidirectional audio relay
    r_call = tc.post("/api/platform/telephony/call", json={
        "from_number": "+1 (440) 904-3909", "to_number": "+12145550199", "mode": "browser"
    })
    ok(r_call.status_code == 200, "starts browser-mode outbound call on SignalWire")
    c = r_call.json()["data"]
    cid, ws_tok = c["id"], c["ws_token"]
    ok(c["from_number"] == "+14409043909" and c["status"] == "ringing" and ws_tok, "returns cleaned From number, ringing status, and ws_token")

    call_post = [x for x in posted if x[1].endswith("/Calls.json")][-1]
    ok(call_post[2]["From"] == "+14409043909" and call_post[2]["To"] == "+12145550199"
       and "/api/signalwire/admin-call-answer" in call_post[2]["Url"],
       "Calls.json receives chosen From number and SignalWire admin-call-answer URL")

    # Simulate SignalWire answering -> returns <Connect><Stream>
    ans_u = urlparse(call_post[2]["Url"])
    ans_path = f"{ans_u.path}?{ans_u.query}"
    ans_form = {"CallSid": c["call_sid"], "CallStatus": "in-progress"}
    ans_sig = twilio.signature(call_post[2]["Url"], ans_form, secret=SIGN_KEY)
    r_ans = tc.post(ans_path, data=ans_form, headers={"X-Twilio-Signature": ans_sig})
    ok(r_ans.status_code == 200 and f"wss://x.test/api/signalwire/admin-call-stream/{cid}" in r_ans.text,
       "admin-call-answer returns SignalWire <Connect><Stream> LaML")

    # Extract stream token from LaML
    tok_marker = 'name="token" value="'
    st_tok = r_ans.text.split(tok_marker, 1)[1].split('"', 1)[0]

    # Invalid browser WS token rejected
    bad_closed = False
    try:
        with tc.websocket_connect(f"/api/platform/telephony/call/{cid}/ws?token=wrong") as ws_bad:
            ws_bad.receive_text()
    except Exception:
        bad_closed = True
    ok(bad_closed, "browser WebSocket rejects wrong ws_token")

    # Connect browser WS + provider stream WS and relay audio both ways
    with tc.websocket_connect(f"/api/platform/telephony/call/{cid}/ws?token={ws_tok}") as ws_b:
        status_evt = json.loads(ws_b.receive_text())
        ok(status_evt["type"] == "status" and status_evt["status"] == "connected", "browser WS receives connected status")
        with tc.websocket_connect(f"/api/signalwire/admin-call-stream/{cid}") as ws_p:
            ws_p.send_text(json.dumps({
                "event": "start",
                "start": {"streamSid": "MZ_sw_1", "callSid": c["call_sid"], "customParameters": {"token": st_tok}},
            }))
            # Provider -> browser: 80 bytes of 8 kHz mu-law -> 320 bytes of 16 kHz PCM16
            ulaw_in = base64.b64encode(twilio.ulaw_encode(np.full(80, 1200, dtype=np.int16))).decode()
            ws_p.send_text(json.dumps({"event": "media", "media": {"track": "inbound", "payload": ulaw_in}}))
            pcm_out = ws_b.receive_bytes()
            ok(len(pcm_out) == 320, f"callee 8 kHz mu-law reaches browser as 16 kHz PCM16 ({len(pcm_out)} bytes)")

            # Browser -> provider: 320 bytes of 16 kHz PCM16 -> 80 samples mu-law
            ws_b.send_bytes(np.full(160, 1500, dtype=np.int16).tobytes())
            relayed = json.loads(ws_p.receive_text())
            ok(relayed["event"] == "media" and relayed["streamSid"] == "MZ_sw_1"
               and len(base64.b64decode(relayed["media"]["payload"])) == 80,
               "browser 16 kHz PCM16 reaches SignalWire as 8 kHz mu-law")

    # History & hangup check
    hist = tc.get("/api/platform/telephony/calls").json()["data"]["calls"]
    ok(len(hist) == 1 and hist[0]["id"] == cid, "outbound call recorded in admin history")

    # 4. Phone-bridge mode on Twilio (switch provider to Twilio)
    tc.put("/api/platform/twilio", json={"account_sid": TW_SID, "auth_token": TW_TOK})
    tc.put("/api/platform/telephony/provider", json={"provider": "twilio"})

    r_ph = tc.post("/api/platform/telephony/call", json={
        "from_number": "+14409043909", "to_number": "+12145550199", "mode": "phone", "my_number": "+14405550101"
    })
    ok(r_ph.status_code == 200, "starts phone-bridge outbound call on Twilio")
    c_ph = r_ph.json()["data"]
    ph_post = [x for x in posted if x[1].endswith("/Calls.json")][-1]
    ok(ph_post[2]["To"] == "+14405550101" and ph_post[2]["From"] == "+14409043909"
       and "/api/twilio/admin-bridge-answer" in ph_post[2]["Url"],
       "phone-bridge dials admin's own phone first using chosen From number")

    br_u = urlparse(ph_post[2]["Url"])
    br_path = f"{br_u.path}?{br_u.query}"
    br_form = {"CallSid": c_ph["call_sid"], "CallStatus": "in-progress"}
    br_sig = twilio.signature(ph_post[2]["Url"], br_form, secret=TW_TOK)
    r_br = tc.post(br_path, data=br_form, headers={"X-Twilio-Signature": br_sig})
    ok(r_br.status_code == 200 and 'callerId="+14409043909"' in r_br.text and "<Number>+12145550199</Number>" in r_br.text,
       "admin-bridge-answer returns <Dial callerId=from_number><Number>to_number</Number></Dial>")

    # Hang up active phone-bridge call
    r_hang = tc.post(f"/api/platform/telephony/call/{c_ph['id']}/hangup")
    ok(r_hang.status_code == 200 and r_hang.json()["data"]["status"] == "ended", "hangup ends call via provider REST API")

db._client.drop_database("va_test_admin_dialer")
