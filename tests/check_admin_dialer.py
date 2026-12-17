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

from app.models import db  # noqa: E402
from app.http.controllers import platform as platform_api  # noqa: E402
from app.main import app  # noqa: E402
from app.http.controllers import admin_dialer, twilio  # noqa: E402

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
            if (data or {}).get("To") == "+923310000001":
                return FakeResp(400, {"message": "Permission to call +92 not enabled"})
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

    # 5. Kept-for-us inbound calls -> browser inbox + answer + SignalWire Base64 HMAC-SHA1 signature
    tc.put("/api/platform/telephony/provider", json={"provider": "signalwire"})
    r_keep = tc.post("/api/platform/telephony/assign", json={"number": "+14409043909", "tenant_id": None, "keep": True})
    ok(r_keep.status_code == 200, "marks +14409043909 as Kept for us")
    keep_post = [x for x in posted if "/IncomingPhoneNumbers/" in x[1]][-1]
    ok(keep_post[2]["VoiceUrl"] == "https://x.test/api/signalwire/voice", "Kept-for-us number is pointed at /api/signalwire/voice")

    in_form = {"CallSid": "CA_sw_in_kept_1", "From": "+12145550188", "To": "+14409043909"}
    in_sig = twilio.signature("https://x.test/api/signalwire/voice", in_form, secret=SIGN_KEY)

    # No admin browser online -> polite unavailable message
    r_no_admin = tc.post("/api/signalwire/voice", data=in_form, headers={"X-SignalWire-Signature": in_sig})
    ok(r_no_admin.status_code == 200 and "nobody is available" in r_no_admin.text,
       "X-SignalWire-Signature (Base64 HMAC-SHA1) accepted; no admin online returns unavailable message")

    # Admin browser listening on inbox WS -> rings browser & holds caller -> Answer connects stream
    inbox = tc.get("/api/platform/telephony/inbox").json()["data"]
    with tc.websocket_connect(f"/api/platform/telephony/inbox/ws?token={inbox['token']}") as ws_in:
        snap = json.loads(ws_in.receive_text())
        ok(snap["type"] == "snapshot", "inbox WS sends initial snapshot")

        r_ring = tc.post("/api/signalwire/voice", data=in_form, headers={"X-SignalWire-Signature": in_sig})
        ok(r_ring.status_code == 200 and '<Pause length="25"' in r_ring.text,
           "inbound call to Kept-for-us puts caller on hold while ringing admin browser")

        evt = json.loads(ws_in.receive_text())
        ok(evt["type"] == "incoming_call" and evt["call"]["from_number"] == "+12145550188",
           "inbox WS receives incoming_call event")
        in_id = evt["call"]["id"]

        # Answer in browser -> redirects caller leg into <Connect><Stream>
        r_ans_in = tc.post(f"/api/platform/telephony/call/{in_id}/answer")
        ok(r_ans_in.status_code == 200 and r_ans_in.json()["data"]["status"] == "connected",
           "answering inbound call updates live call and returns ws_token")
        in_ws_tok = r_ans_in.json()["data"]["ws_token"]
        upd_post = [x for x in posted if x[1].endswith(f"/Calls/{in_form['CallSid']}.json")][-1]
        ok("<Connect><Stream" in upd_post[2]["Twiml"], "answer_inbound sends <Connect><Stream> Twiml to SignalWire")
        in_st_tok = upd_post[2]["Twiml"].split('name="token" value="', 1)[1].split('"', 1)[0]

        with tc.websocket_connect(f"/api/platform/telephony/call/{in_id}/ws?token={in_ws_tok}") as ws_b2:
            st_msg = json.loads(ws_b2.receive_text())
            ok(st_msg["status"] == "connected", "inbound browser WS receives connected status")
            with tc.websocket_connect(f"/api/signalwire/admin-call-stream/{in_id}") as ws_p2:
                ws_p2.send_text(json.dumps({
                    "event": "start",
                    "start": {"streamSid": "MZ_sw_in_2", "callSid": in_form["CallSid"], "customParameters": {"token": in_st_tok}},
                }))
                ulaw_in2 = base64.b64encode(twilio.ulaw_encode(np.full(80, 900, dtype=np.int16))).decode()
                ws_p2.send_text(json.dumps({"event": "media", "media": {"track": "inbound", "payload": ulaw_in2}}))
                ok(len(ws_b2.receive_bytes()) == 320, "inbound caller audio reaches admin browser as 16 kHz PCM16")

    # Caller hangs up while ringing -> inbox WS notified
    with tc.websocket_connect(f"/api/platform/telephony/inbox/ws?token={inbox['token']}") as ws_in2:
        ws_in2.receive_text()
        in_form2 = {"CallSid": "CA_sw_in_kept_2", "From": "+12145550199", "To": "+14409043909"}
        sig2 = twilio.signature("https://x.test/api/signalwire/voice", in_form2, secret=SIGN_KEY)
        tc.post("/api/signalwire/voice", data=in_form2, headers={"X-SignalWire-Signature": sig2})
        ev_ring = json.loads(ws_in2.receive_text())
        st_form = {"CallSid": "CA_sw_in_kept_2", "CallStatus": "canceled"}
        st_sig = twilio.signature("https://x.test/api/signalwire/status", st_form, secret=SIGN_KEY)
        r_st = tc.post("/api/signalwire/status", data=st_form, headers={"X-SignalWire-Signature": st_sig})
        ev_done = json.loads(ws_in2.receive_text())
        ok(r_st.status_code == 200 and ev_done["type"] == "incoming_handled" and ev_done["id"] == ev_ring["call"]["id"],
           "caller hangup while ringing clears incoming call popup")

    # 6. Provider HTTP error details + international hint surfaced
    r_intl = tc.post("/api/platform/telephony/call", json={
        "from_number": "+14409043909", "to_number": "+923310000001", "mode": "browser"
    })
    ok(r_intl.status_code == 502 and "SignalWire HTTP 400: Permission to call +92 not enabled" in r_intl.text
       and "Geographic Permissions" in r_intl.text,
       "502 surfaces exact SignalWire error message and international Geographic Permissions hint")

    # 7. Contact-linked calls, stereo recording, signed audio playback, and AI strategy/notes extraction
    from app.utils import llm
    from app.services import mailer
    from app.services.voice import stt
    mailer.upsert_contact({"email": "julie@auniva.co", "name": "Julie Anderson", "business": "Auniva Roofing", "phone": "+12145550199"})
    r_cc = tc.post("/api/platform/telephony/call", json={
        "from_number": "+14409043909", "to_number": "+12145550199", "mode": "browser",
        "contact_email": "julie@auniva.co", "contact_name": "Julie Anderson", "business": "Auniva Roofing",
    })
    ok(r_cc.status_code == 200 and r_cc.json()["data"]["contact_email"] == "julie@auniva.co",
       "contact call stores contact_email on the call record")
    cc_id = r_cc.json()["data"]["id"]
    tc.post(f"/api/platform/telephony/call/{cc_id}/hangup")

    # Mock STT + LLM and run stereo recording save + analysis
    class FakeStt:
        def recognize(self, pcm, sample_rate=16000):
            return "We miss after-hours roofing calls and want pricing tomorrow."
    stt._get = lambda: FakeStt()
    llm.available = lambda: True
    llm.chat_json = lambda *a, **kw: {
        "summary": "Julie misses after-hours roofing calls and wants pricing tomorrow.",
        "extracted_notes": "- Misses after-hours leads\n- Wants pricing follow-up tomorrow",
        "strategy": "Send the after-hours missed-call ROI demo and book a 10-minute pricing walkthrough tomorrow morning.",
        "suggested_stage": "demo_sent",
    }

    t_tone = np.linspace(0, 1.0, 16000, endpoint=False)
    loud = (np.sin(2 * np.pi * 440 * t_tone) * 12000).astype(np.int16).tobytes()
    # Simulate jittered 20 ms TCP bursts + small delays on remote track (must not sum/clip or drop out)
    burst_chunks = []
    for idx in range(50):
        chunk = loud[idx * 640:(idx + 1) * 640]
        # 3 packets arrive in a 1ms burst, then a 40ms gap before next burst
        burst_at = 0.1 + (idx // 3) * 0.06 + (idx % 3) * 0.001
        burst_chunks.append((burst_at, chunk))
    placed, total_s = admin_dialer._place_chunks(burst_chunks)
    mixed = admin_dialer._mix_chunks(burst_chunks, total_s, placements=placed)
    active = mixed[int(0.1 * 16000):int(0.1 * 16000) + 16000]
    ok(int(np.abs(active).max()) <= 12500 and all(np.abs(active[i:i + 160]).max() > 3000 for i in range(160, len(active) - 160, 160)),
       "jittered 20 ms remote bursts play continuously without clipping or silent dropouts")
    admin_dialer._save_browser_recording(cc_id, burst_chunks, [(1.2, loud)])

    contact_calls = tc.get("/api/platform/telephony/calls?contact_email=julie@auniva.co").json()["data"]["calls"]
    ok(len(contact_calls) == 1 and contact_calls[0]["has_recording"] and contact_calls[0]["analysis_status"] == "ready",
       "contact-filtered call list returns recorded and analyzed call")
    cc = contact_calls[0]
    ok(cc["strategy"].startswith("Send the after-hours") and "Misses after-hours" in cc["extracted_notes"]
       and cc["suggested_stage"] == "demo_sent" and "[Lead]" in cc["transcript"] and "[You]" in cc["transcript"],
       "stereo transcription and LLM strategy/notes extraction saved on call")

    r_aud = tc.get(cc["recording_url"])
    ok(r_aud.status_code == 200 and len(r_aud.content) > 500, "signed recording URL streams saved audio")
    r_bad_aud = tc.get(f"/api/platform/telephony/call/{cc_id}/audio?exp=9999999999&sig=bad")
    ok(r_bad_aud.status_code == 403, "tampered recording signature rejected (403)")

    r_re = tc.post(f"/api/platform/telephony/call/{cc_id}/analyze")
    ok(r_re.status_code == 200 and r_re.json()["data"]["analysis_status"] == "ready",
       "re-analyze endpoint re-runs transcription and strategy extraction")

db._client.drop_database("va_test_admin_dialer")
