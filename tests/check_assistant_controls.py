"""Disposable HTTP checks for Assistant name permissions, persistence and voice preview settings."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.update(MONGO_DB="va_test_assistant_"+uuid4().hex, VOICE_WARM="0", DEMO_ENABLED="0",
                  SESSION_SECRET="disposable-assistant-control-test")
scratch = tempfile.TemporaryDirectory(prefix="va-assistant-test-")
os.environ["DATA_DIR"] = scratch.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app
from app.models import db
from app.models.industry import roofing_guttering as pack
from app.services import accounts, identity, tenants, widget
from app.services.voice import settings, tts, audio_cache
from app.utils import config

VOICES = [{"id": "am_fenrir", "name": "Fenrir", "accent": "American", "gender": "Male", "recommended": True},
          {"id": "bf_emma", "name": "Emma", "accent": "British", "gender": "Female", "recommended": True}]
samples = []
def synth(tid, spec, text):
    samples.append({"tenant": tid, "spec": spec, "text": text})
    return "/test-audio/sample-"+str(len(samples))+".wav"

patchers = [patch.object(settings, "catalog", return_value=VOICES), patch.object(tts, "save", side_effect=synth),
            patch.object(audio_cache, "record_bank", return_value=None)]
for patcher in patchers: patcher.start()


def run():
    tenant, legacy = tenants.new_tenant("Review business", "", [], "uk")
    tenant.update(voice="am_fenrir", voice_speed=1.0, tone="friendly")
    db.tenants.insert_one(tenant)
    client = TestClient(app)
    tokens = {"legacy": legacy}
    users = {}
    for role in ("owner", "manager", "rep", "super"):
        user = accounts.create_user(role+"@example.test", platform_admin=role == "super")
        accounts.users.update_one({"_id": user["_id"]}, {"$set": {"email_verified": True, "must_change_password": False}})
        accounts.add_member(tenant["_id"], user["_id"], "rep" if role == "super" else role)
        users[role] = user
        tokens[role] = accounts.new_session(user["_id"], tenant["_id"], mfa=True)
    tokens["super-no-mfa"] = accounts.new_session(users["super"]["_id"], tenant["_id"])
    tokens["view-as-rep"] = accounts.new_session(users["rep"]["_id"], tenant["_id"],
        impersonated_by=users["super"]["_id"], impersonated_role="rep")
    # A platform operator's name access is independent of their business membership role.
    response = client.put("/api/admin/identity", headers={"Authorization": "Bearer "+tokens["super"]},
                          json={"values": {"assistant_name": "Ava"}})
    assert response.status_code == 200, response.text
    # Voice settings retain the existing manager/owner role requirement.
    accounts.memberships.update_one({"tenant_id": tenant["_id"], "user_id": users["super"]["_id"]}, {"$set": {"role": "owner"}})

    def request(method, url, role="owner", body=None, status=200):
        r = client.request(method, url, headers={"Authorization": "Bearer "+tokens[role]}, json=body)
        assert r.status_code == status, (method, url, role, r.status_code, r.text)
        return r.json().get("data")

    for role in tokens:
        allowed = role in ("super", "view-as-rep")
        assert request("GET", "/api/admin/identity", role)["can_edit_assistant_name"] is allowed
        request("PUT", "/api/admin/identity", role, {"values": {"assistant_name": "Ava"}}, status=200 if allowed else 403)
    # Name permissions remain platform-level even while viewing a rep account.
    result = request("PUT", "/api/admin/identity", "view-as-rep", {"values": {"assistant_name": "  Mira  "}})
    assert result["assistant_name"] == "Mira" and result["can_edit_assistant_name"] is True
    request("PUT", "/api/admin/identity", "super", {"values": {"assistant_name": "123"}}, status=422)
    request("PUT", "/api/admin/identity", "super", {"values": {"assistant_name": "A"*41}}, status=422)
    request("PUT", "/api/admin/identity", "owner", {"values": {"assistant_name": "Bad", "languages": "English"}}, status=403)
    assert request("GET", "/api/admin/identity")["assistant_name"] == "Mira"
    request("PUT", "/api/admin/identity", "manager", {"values": {}})
    request("PUT", "/api/admin/identity", "rep", {"values": {}}, status=403)
    fresh = db.tenants.find_one({"_id": tenant["_id"]})
    assert fresh["identity"]["values"]["assistant_name"] == fresh["branding"]["assistant_name"] == "Mira"
    assert "Mira" in widget.greeting_text(fresh)
    assert "Mira" in settings.greeting_text(fresh)
    assert "Mira" in pack.tone_line(fresh, "greeting")["voice"]
    name_item = next(i for i in identity.policy()["items"] if i["key"] == "assistant_name")
    assert "Mira" in identity.render(name_item, fresh)
    for speed in (0.85, 1.0, 1.2):
        preview = request("POST", "/api/admin/voice/preview", "owner", {"voice": "am_fenrir", "speed": speed, "tone": "friendly"})
        assert "Mira" in preview["text"]
        assert tts.parse_spec(samples[-1]["spec"])[1] == speed
        assert db.tenants.find_one({"_id": tenant["_id"]})["voice_speed"] == 1.0
    request("PUT", "/api/admin/voice", "owner", {"speed": 1.2})
    assert request("GET", "/api/admin/voice")["speed"] == 1.2
    request("PUT", "/api/admin/voice", "owner", {"speed": 2}, status=422)
    request("PUT", "/api/admin/voice", "rep", {"speed": 1.1}, status=403)
    with patch.object(config, "VOICE_CLONE_ENABLED", True):
        db.voice_clones.insert_one({"_id": "review-clone", "tenant_id": tenant["_id"], "status": "ready", "created_at": db.now()})
        request("POST", "/api/admin/voice/preview", "owner", {"voice": "clone", "speed": 1.1, "tone": "professional"})
        assert samples[-1]["spec"] == "clone:review-clone~110"
    db.voice_clones.delete_many({"tenant_id": tenant["_id"]})
    # Revoked operators cannot retain name-edit privileges through a view-as token.
    accounts.users.update_one({"_id": users["super"]["_id"]}, {"$set": {"platform_admin": False}})
    request("PUT", "/api/admin/identity", "super", {"values": {"assistant_name": "Bad"}}, status=403)
    request("GET", "/api/admin/identity", "view-as-rep", status=401)
    accounts.users.update_one({"_id": users["super"]["_id"]}, {"$set": {"platform_admin": True}})
    assert client.put("/api/admin/identity", json={"values": {"assistant_name": "Bad"}}).status_code == 401
    print("PASS Super Admin/MFA/impersonation/business restrictions, atomic name persistence, shared greetings/identity, unsaved stock/clone preview speeds and voice saving", flush=True)
    return client, tenant, tokens


def cleanup():
    db._client.drop_database(os.environ["MONGO_DB"])
    db._client.close()
    for patcher in reversed(patchers): patcher.stop()
    scratch.cleanup()


if __name__ == "__main__":
    try: run()
    finally: cleanup()
