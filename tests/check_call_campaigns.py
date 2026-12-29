"""Platform Admin call campaign checks: contacts, voicemail drops, Google Places import and the parallel dialer
(first person to answer goes to the admin, ringing lines are cancelled, voicemails wait for Drop voicemail).
Throwaway database, mocked provider and Google HTTP, signed webhooks. One PASS/FAIL line per check."""
import io
import json
import os
import sys
import tempfile
import time
import wave
from urllib.parse import urlparse

os.environ["MONGO_DB"] = "va_test_call_campaigns"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-campaigns-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  CALL_FOR_ALL_PLANS="1", PUBLIC_URL="https://x.test", GOOGLE_PLACES_API_KEY="")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402

from app.http.controllers import platform as platform_api  # noqa: E402
from app.http.controllers import twilio  # noqa: E402
from app.main import app  # noqa: E402
from app.models import db  # noqa: E402
from app.services import admin_dialer, mailer  # noqa: E402
from app.services.campaign_dialer_service import campaign_dialer_service as dialer  # noqa: E402
from app.utils import auth  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (None if c else sys.exit(1))  # noqa: E731

db._client.drop_database("va_test_call_campaigns")
db.ensure_indexes()
twilio.forget_creds()

TW_SID = "AC" + "c3" * 16
TW_TOK = "tw_tok_campaigns_3456"
FROM = "+14409043909"
FAIL_TO = "+12145550666"
posted = []
seq = {"n": 0}
places_pages = []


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

    def post(self, url, json=None, headers=None):
        posted.append(("POST", url, json, headers))
        if "places.googleapis.com" in url:
            if headers.get("X-Goog-Api-Key") != "AIza-test-key":
                return FakeResp(403, {"error": {"message": "API key not valid"}})
            return FakeResp(200, places_pages.pop(0) if places_pages else {"places": []})
        return FakeResp(404, {})

    def request(self, method, url, data=None, params=None):
        posted.append((method, url, data or params, None))
        if url.endswith(f"/Accounts/{TW_SID}.json"):
            return FakeResp(200, {"sid": TW_SID, "friendly_name": "Twilio", "status": "active"})
        if url.endswith("/IncomingPhoneNumbers.json"):
            return FakeResp(200, {"incoming_phone_numbers": [
                {"sid": "N1", "phone_number": FROM, "friendly_name": "Main", "voice_url": "",
                 "voice_application_sid": None, "trunk_sid": None}]})
        if url.endswith("/Calls.json") and method == "POST":
            if (data or {}).get("To") == FAIL_TO:
                return FakeResp(400, {"message": "Permission to call this number is not enabled"})
            seq["n"] += 1
            return FakeResp(201, {"sid": f"CA_cmp_{seq['n']}"})
        if "/Calls/" in url and method == "POST":
            return FakeResp(200, {"sid": url.rsplit("/", 1)[-1].replace(".json", ""), "status": "completed"})
        return FakeResp(404, {"message": "Not found"})


twilio.httpx.Client = FakeClient
boss = {"_id": "u_boss", "email": "boss@example.com", "platform_admin": True}
app.dependency_overrides[platform_api.platform_admin] = lambda: boss
app.dependency_overrides[auth.platform_admin] = lambda: boss


def wav_bytes(seconds=1.0):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x10\x00" * int(8000 * seconds))
    return buf.getvalue()


def data(r):
    return r.json()["data"]


def calls_placed():
    return [x for x in posted if x[1].endswith("/Calls.json") and x[0] == "POST"]


def hook(url, form):
    u = urlparse(url)
    sig = twilio.signature(url, form, secret=TW_TOK)
    return tc.post(f"{u.path}?{u.query}", data=form, headers={"X-Twilio-Signature": sig})


def wait_for(pred, seconds=3.0):
    end = time.time() + seconds
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.02)
    return pred()


def contact_by_phone(cid, phone):
    return next(c for c in data(tc.get(f"/api/platform/campaigns/{cid}/contacts"))["contacts"] if c["phone"] == phone)


with TestClient(app) as tc:
    # ---------- voicemail recordings ----------
    bad = tc.post("/api/platform/campaigns/voicemails?name=Note", content=b"just some text, not audio" * 100,
                  headers={"Content-Type": "application/octet-stream"})
    ok(bad.status_code == 415, "refuses a voicemail upload that isn't WAV or MP3")
    up = tc.post("/api/platform/campaigns/voicemails?name=Intro%20drop", content=wav_bytes(),
                 headers={"Content-Type": "audio/wav"})
    ok(up.status_code == 200 and data(up)["format"] == "wav" and data(up)["seconds"] == 1.0,
       "stores a WAV voicemail recording and reads its length")
    vm = data(up)
    audio = tc.get(vm["audio_url"])
    ok(audio.status_code == 200 and audio.headers["content-type"].startswith("audio/wav"),
       "the signed voicemail link serves the audio without a login (the provider fetches it)")
    ok(tc.get(vm["audio_url"].replace("sig=", "sig=x")).status_code == 403, "a tampered voicemail link is refused")

    # ---------- campaigns ----------
    r = tc.post("/api/platform/campaigns", json={"name": "Dallas roofers", "from_number": "not-a-number"})
    ok(r.status_code == 422, "rejects a campaign with an invalid From number")
    r = tc.post("/api/platform/campaigns", json={"name": "Dallas roofers", "from_number": "+1 (440) 904-3909",
                                                 "lines": 3, "voicemail_id": vm["id"]})
    ok(r.status_code == 200 and data(r)["from_number"] == FROM and data(r)["lines"] == 3, "creates a campaign")
    cid = data(r)["id"]
    ok(tc.post("/api/platform/campaigns", json={"name": "X", "from_number": FROM, "voicemail_id": "vm_gone"}
               ).status_code == 422, "refuses a voicemail that doesn't exist")

    # ---------- contacts: pasted, from email contacts, do not call ----------
    pasted = "2145550101, Ann Lee, Acme Roofing\n(214) 555-0102\t Bob\n+12145550103\nnot-a-number\n2145550101\n" + FAIL_TO
    r = tc.post(f"/api/platform/campaigns/{cid}/contacts", json={"text": pasted})
    res = data(r)
    ok(res["added"] == 4 and res["invalid_count"] == 1, f"adds pasted numbers, skips bad ones ({res})")
    ok(contact_by_phone(cid, "+12145550101")["name"] == "Ann Lee", "a pasted line keeps its name and business")
    again = data(tc.post(f"/api/platform/campaigns/{cid}/contacts", json={"text": "214-555-0103"}))
    ok(again["added"] == 0 and again["duplicates"] == 1, "a number already in the campaign isn't added twice")

    mailer.contacts.insert_many([
        {"_id": "uk@example.com", "phone": "07700 900123", "market": "UK", "name": "Uma", "tags": ["call"]},
        {"_id": "us@example.com", "phone": "(214) 555-0104", "market": "US", "name": "Vic", "tags": ["call"],
         "details": "Category: Roofer \u00b7 Maps: https://www.google.com/maps/place/?q=place_id:abc"},
        {"_id": "nophone@example.com", "phone": "", "market": "US", "name": "Nia", "tags": ["call"]},
    ])
    r = tc.post(f"/api/platform/campaigns/{cid}/contacts/from-email", json={"tag": "call"})
    ok(r.status_code == 200 and data(r)["added"] == 2, "adds email contacts that have a phone number")
    ok(contact_by_phone(cid, "+447700900123")["email"] == "uk@example.com", "a UK email contact gets its +44 number")
    vic = contact_by_phone(cid, "+12145550104")
    ok(vic["maps_link"] == "https://www.google.com/maps/place/?q=place_id:abc" and "Roofer" in vic["context"],
       "an email contact's Maps link and details come along as call context")

    other = data(tc.post("/api/platform/campaigns", json={"name": "Other", "from_number": FROM}))["id"]
    tc.post(f"/api/platform/campaigns/{other}/contacts", json={"text": "2145550104"})
    dnc = contact_by_phone(other, "+12145550104")
    ok(tc.patch(f"/api/platform/campaigns/{other}/contacts/{dnc['id']}", json={"status": "do_not_call"}).status_code == 200,
       "a number can be marked do not call")
    ok(tc.patch(f"/api/platform/campaigns/{other}/contacts/{dnc['id']}", json={"status": "calling"}).status_code == 422,
       "the dialer-only calling status can't be set by hand")

    # ---------- provider ----------
    ok(tc.post(f"/api/platform/campaigns/{cid}/session/dial", json={}).status_code == 409,
       "refuses to dial before a telephony provider is connected")
    tc.put("/api/platform/twilio", json={"account_sid": TW_SID, "auth_token": TW_TOK})
    tc.put("/api/platform/telephony/provider", json={"provider": "twilio"})

    # ---------- batch 1: voicemail, the first person, a ringing line ----------
    r = tc.post(f"/api/platform/campaigns/{cid}/session/dial", json={"lines": 3})
    ok(r.status_code == 200, "dials a batch of three numbers at once")
    batch = data(r)["batch"]
    lines = {x["phone"]: x for x in batch["lines"]}
    ann = lines["+12145550101"]["contact"]
    ok(ann["maps_link"].startswith("https://www.google.com/maps/search/?api=1&query=Acme+Roofing"),
       "each line carries a Google Maps link to open when it's answered, searched by business name without a saved one")
    ok(set(lines) == {"+12145550101", "+12145550102", "+12145550103"}, "dials the oldest queued numbers first")
    placed = {x[2]["To"]: x[2] for x in calls_placed()}
    first = placed["+12145550101"]
    ok(first["From"] == FROM and first["MachineDetection"] == "DetectMessageEnd"
       and first["StatusCallbackEvent"] == ["ringing", "completed"]
       and "/api/twilio/campaign-line-answer" in first["Url"], "each line is placed with voicemail detection")
    ok(contact_by_phone(cid, "+12145550101")["status"] == "calling", "dialled contacts are marked as being called")
    ok(tc.post(f"/api/platform/campaigns/{cid}/session/dial", json={}).status_code == 409,
       "refuses a second batch while lines are still up")
    ok(tc.delete(f"/api/platform/campaigns/{cid}").status_code == 409, "refuses to delete a campaign while dialling")

    vm_line, live_line, ring_line = (placed[p] for p in ("+12145550101", "+12145550102", "+12145550103"))
    sids = {p: next(x["id"] for x in batch["lines"] if x["phone"] == p) for p in lines}
    r = hook(ring_line["StatusCallback"], {"CallSid": "CA_cmp_3", "CallStatus": "ringing"})
    ok(r.status_code == 200, "takes the ringing status callback")
    bad_link = urlparse(vm_line["Url"])
    forged = tc.post(f"{bad_link.path}?id={sids['+12145550101']}&sig=forged",
                     data={"CallSid": "CA_x", "AnsweredBy": "human"},
                     headers={"X-Twilio-Signature": twilio.signature(
                         f"https://x.test{bad_link.path}?id={sids['+12145550101']}&sig=forged",
                         {"CallSid": "CA_x", "AnsweredBy": "human"}, secret=TW_TOK)})
    ok(forged.status_code == 403, "a webhook with a forged line link is refused")
    unsigned = tc.post(f"{bad_link.path}?{bad_link.query}", data={"CallSid": "CA_x"})
    ok(unsigned.status_code == 403, "a webhook without the provider's signature is refused")

    r = hook(vm_line["Url"], {"CallSid": "CA_cmp_1", "AnsweredBy": "machine_end_beep"})
    ok(r.status_code == 200 and '<Pause length="30"/>' in r.text, "a voicemail waits at the beep for Drop voicemail")
    r = hook(live_line["Url"], {"CallSid": "CA_cmp_2", "AnsweredBy": "human"})
    snap = data(tc.get(f"/api/platform/campaigns/{cid}/session"))["batch"]
    live = next(x for x in snap["lines"] if x["phone"] == "+12145550102")
    ok("<Connect><Stream" in r.text and f"/admin-call-stream/{live['call_id']}" in r.text,
       "the first person to answer is bridged to the admin's browser")
    ok(snap["live_line_id"] == live["id"] and live["state"] == "live" and live["ws_token"],
       "the session hands the browser the live call and its audio token")
    ok(live["call_id"] in admin_dialer._calls, "the live line is a normal admin call (recorded and analysed)")
    ok(wait_for(lambda: any(x[1].endswith("/Calls/CA_cmp_3.json") and x[2] == {"Status": "canceled"} for x in posted)),
       "lines still ringing are cancelled once someone answers")
    vm_state = next(x for x in snap["lines"] if x["phone"] == "+12145550101")["state"]
    ok(vm_state == "voicemail", "the voicemail line keeps waiting while the admin talks")

    r = hook(ring_line["Url"], {"CallSid": "CA_cmp_3", "AnsweredBy": "human"})
    ok("<Say" in r.text and "busy moment" in r.text and "<Hangup/>" in r.text,
       "a person who answers after the admin is busy hears the call-back message")

    r = tc.post(f"/api/platform/campaigns/{cid}/session/lines/{sids['+12145550101']}/drop-voicemail")
    drop = [x for x in posted if x[1].endswith("/Calls/CA_cmp_1.json")][-1][2]["Twiml"]
    ok(r.status_code == 200 and "<Play>https://x.test/api/platform/campaigns/voicemails/" in drop and "<Hangup/>" in drop,
       "Drop voicemail plays the recording on that line, then hangs up")
    play_url = urlparse(drop.split("<Play>", 1)[1].split("</Play>", 1)[0].replace("&amp;", "&"))
    ok(tc.get(f"{play_url.path}?{play_url.query}").status_code == 200, "the provider can fetch the dropped recording")
    ok(tc.post(f"/api/platform/campaigns/{cid}/session/lines/{sids['+12145550101']}/drop-voicemail").status_code == 409,
       "a voicemail can't be dropped twice")

    hook(vm_line["StatusCallback"], {"CallSid": "CA_cmp_1", "CallStatus": "completed"})
    hook(ring_line["StatusCallback"], {"CallSid": "CA_cmp_3", "CallStatus": "completed"})
    hook(live_line["StatusCallback"], {"CallSid": "CA_cmp_2", "CallStatus": "completed"})
    snap = data(tc.get(f"/api/platform/campaigns/{cid}/session"))
    ok(not snap["batch"]["active"], "the batch ends when every line has ended")
    statuses = {p: contact_by_phone(cid, p)["status"] for p in lines}
    ok(statuses == {"+12145550101": "voicemail_left", "+12145550102": "connected", "+12145550103": "abandoned"},
       f"each contact gets how its call ended ({statuses})")
    ok(live["call_id"] not in admin_dialer._calls
       and admin_dialer._col().find_one({"_id": live["call_id"]})["campaign_id"] == cid,
       "the live call is saved in the admin call history with its campaign")
    log = data(tc.get(f"/api/platform/campaigns/{cid}/calls"))["calls"]
    ok(len(log) == 3 and {x["outcome"] for x in log} == {"voicemail_left", "connected", "abandoned"},
       "every dial attempt is in the campaign's call log")

    # ---------- batch 2: a refused number, an admin who left, no answer ----------
    r = tc.post(f"/api/platform/campaigns/{cid}/session/dial", json={"lines": 5})
    batch2 = data(r)["batch"]
    phones2 = {x["phone"] for x in batch2["lines"]}
    ok(phones2 == {FAIL_TO, "+447700900123"}, f"the next batch takes the remaining queued numbers ({sorted(phones2)})")
    ok("+12145550104" not in phones2, "a number marked do not call in any campaign is never dialled")
    failed = next(x for x in batch2["lines"] if x["phone"] == FAIL_TO)
    ok(failed["state"] == "ended" and failed["outcome"] == "failed" and "Permission" in failed["error"],
       "a call the provider refuses ends at once with the provider's reason")
    dialer._batches[cid].last_seen = time.time() - 60
    uk = {x[2]["To"]: x[2] for x in calls_placed()}["+447700900123"]
    r = hook(uk["Url"], {"CallSid": "CA_cmp_4", "AnsweredBy": "human"})
    ok("busy moment" in r.text, "a person isn't bridged when the admin's dialer page has gone away")
    hook(uk["StatusCallback"], {"CallSid": "CA_cmp_4", "CallStatus": "completed"})
    ok(contact_by_phone(cid, "+447700900123")["status"] == "abandoned", "that call counts as abandoned")

    r = tc.post(f"/api/platform/campaigns/{cid}/contacts/requeue", json={"statuses": ["abandoned"]})
    ok(data(r)["requeued"] == 2 and contact_by_phone(cid, FAIL_TO)["status"] == "failed",
       "requeue puts only the chosen results back in the queue")
    r = tc.post(f"/api/platform/campaigns/{cid}/session/dial", json={"lines": 2})
    batch3 = data(r)["batch"]
    ok(len(batch3["lines"]) == 2, "requeued numbers can be dialled again")
    tc.post(f"/api/platform/campaigns/{cid}/session/end")
    snap = data(tc.get(f"/api/platform/campaigns/{cid}/session"))["batch"]
    ended_ok = all(x["state"] in ("abandoning", "ended") for x in snap["lines"])
    ok(ended_ok and wait_for(lambda: sum(1 for x in posted if x[2] == {"Status": "canceled"}) >= 3),
       "End all cancels every line that is still ringing")
    for line in snap["lines"]:
        sent = next(x[2] for x in calls_placed() if x[2]["Url"].find(line["id"]) > 0)
        hook(sent["StatusCallback"], {"CallSid": "CA_any", "CallStatus": "canceled"})
    back = [contact_by_phone(cid, x["phone"])["status"] for x in snap["lines"]]
    ok(back == ["pending", "pending"], "numbers hung up before anyone answered go back in the queue")

    # ---------- Google Places ----------
    r = tc.post("/api/platform/campaigns/places/search", json={"query": "roofers in Dallas TX"})
    ok(r.status_code == 409, "Google search asks for an API key first")
    tc.put("/api/platform/campaigns/places/key", json={"api_key": "AIza-test-key"})
    ok(data(tc.get("/api/platform/campaigns/places"))["saved"], "the Places API key is saved")
    ok("AIza-test-key" not in json.dumps(db.platform_settings.find_one({"_id": "google_places"})),
       "the saved key is encrypted at rest")
    places_pages.extend([
        {"places": [
            {"id": "p1", "displayName": {"text": "Lone Star Roofing"}, "formattedAddress": "1 Main St, Dallas, TX",
             "internationalPhoneNumber": "+1 214-555-0201", "websiteUri": "https://lsr.example",
             "businessStatus": "OPERATIONAL", "rating": 4.8, "userRatingCount": 120,
             "googleMapsUri": "https://maps.google.com/?cid=123"},
            {"id": "p2", "displayName": {"text": "Closed Co"}, "internationalPhoneNumber": "+1 214-555-0202",
             "businessStatus": "CLOSED_PERMANENTLY"}],
         "nextPageToken": "page2"},
        {"places": [{"id": "p3", "displayName": {"text": "No Phone Roofs"}, "businessStatus": "OPERATIONAL"}]},
    ])
    r = tc.post("/api/platform/campaigns/places/search", json={"query": "roofers in Dallas TX", "limit": 40})
    found = data(r)
    ok([x["business"] for x in found["results"]] == ["Lone Star Roofing", "No Phone Roofs"] and found["with_phone"] == 1,
       "search follows Google's next page and skips closed businesses")
    google_req = [x for x in posted if "places.googleapis.com" in x[1]]
    ok(google_req[-1][2]["pageToken"] == "page2" and "internationalPhoneNumber" in google_req[0][3]["X-Goog-FieldMask"]
       and "places.googleMapsUri" in google_req[0][3]["X-Goog-FieldMask"],
       "asks Google only for the fields it needs")
    rows = [{k: x[k] for k in ("phone", "business", "address", "website", "maps_url", "place_id", "category",
                                "rating", "reviews")} for x in found["results"] if x["phone"]]
    r = tc.post(f"/api/platform/campaigns/{cid}/contacts", json={"rows": rows, "source": "google"})
    g = contact_by_phone(cid, "+12145550201")
    ok(data(r)["added"] == 1 and g["source"] == "google" and g["website"] == "https://lsr.example",
       "chosen Google results join the campaign with their details")
    ok(g["maps_link"] == "https://maps.google.com/?cid=123" and g["rating"] == 4.8 and g["reviews"] == 120,
       "a Google result keeps its Maps profile and rating")

    # ---------- CSV import (the Lead Finder extension's "Export everything" columns) ----------
    csv_text = ("\ufeffbusiness,owner_name,owner_email,owner_phone,phone,all_phones,website,address,city,maps_rating,"
                "maps_reviews,maps_category,maps_url,details,duplicate_of,country\n"
                "Tile Pros,Dee,dee@tile.example,,,+1 214 555 0301 +1 214 555 0399,tile.example,9 Elm St,Dallas,4.6,"
                "\"1,204\",Tile contractor,\"https://www.google.com/maps/place/Tile+Pros/@32.7,-96.8\",\"Runs Facebook ads\",,US\n"
                "Tile Pros copy,,,,+1 214 555 0302,,,,,,,,,,Tile Pros,US\n"
                "Shady Co,,,,0207 946 0000,,javascript:alert(1),,London,9,,,https://evil.example/maps/x,,,GB\n")
    r = tc.post(f"/api/platform/campaigns/{other}/contacts", json={"csv": csv_text})
    ok(r.status_code == 200 and data(r)["added"] == 2, f"imports a Lead Finder CSV, skipping its duplicates ({data(r)})")
    tile = contact_by_phone(other, "+12145550301")
    ok(tile["business"] == "Tile Pros" and tile["name"] == "Dee" and tile["email"] == "dee@tile.example"
       and tile["website"] == "https://tile.example" and tile["category"] == "Tile contractor"
       and tile["rating"] == 4.6 and tile["reviews"] == 1204 and tile["source"] == "import"
       and tile["maps_link"] == "https://www.google.com/maps/place/Tile+Pros/@32.7,-96.8"
       and tile["context"] == "Runs Facebook ads", "a CSV row keeps the business's Maps profile, website and context")
    shady = contact_by_phone(other, "+442079460000")
    ok(shady["website"] == "" and shady["rating"] is None and shady["maps_link"].startswith("https://www.google.com/maps/search/"),
       "a CSV can't smuggle in a script link, a non-Google Maps link or an impossible rating")

    # ---------- clean-up rules ----------
    ok(tc.delete(f"/api/platform/campaigns/voicemails/{vm['id']}").status_code == 409,
       "a voicemail a campaign uses can't be deleted")
    ok(tc.delete(f"/api/platform/campaigns/{cid}").status_code == 200
       and db.db["call_campaign_contacts"].count_documents({"campaign_id": cid}) == 0,
       "deleting a campaign removes its contacts")
    ok(tc.delete(f"/api/platform/campaigns/voicemails/{vm['id']}").status_code == 200, "an unused voicemail can be deleted")

    app.dependency_overrides.clear()
    ok(tc.get("/api/platform/campaigns").status_code == 401, "campaigns need a platform admin login")

db._client.drop_database("va_test_call_campaigns")
