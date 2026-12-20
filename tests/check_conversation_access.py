"""Real HTTP authorization and inbox ordering regression against disposable MongoDB."""
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

os.environ.update(MONGO_DB="va_test_conversation_" + uuid4().hex, VOICE_WARM="0", DEMO_ENABLED="0",
                  SESSION_SECRET="disposable-conversation-test-secret")
scratch = tempfile.TemporaryDirectory(prefix="va-conversation-test-")
os.environ["DATA_DIR"] = scratch.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app
from app.models import db
from app.services import accounts, tenants, handover


def run():
    tenant, legacy = tenants.new_tenant("Conversation checks", "", [], "uk")
    db.tenants.insert_one(tenant)
    now = db.now()
    client = TestClient(app)
    tokens = {"legacy": legacy}
    users = {}
    for role in ("owner", "manager", "rep", "super"):
        user = accounts.create_user(role + "@example.test", platform_admin=role == "super")
        accounts.users.update_one({"_id": user["_id"]}, {"$set": {"email_verified": True, "must_change_password": False}})
        accounts.add_member(tenant["_id"], user["_id"], "owner" if role == "super" else role)
        users[role] = user
        tokens[role] = accounts.new_session(user["_id"], tenant["_id"], mfa=True)
    tokens["super-no-mfa"] = accounts.new_session(users["super"]["_id"], tenant["_id"])
    tokens["view-as"] = accounts.new_session(users["owner"]["_id"], tenant["_id"],
        impersonated_by=users["super"]["_id"], impersonated_role="owner")

    def get(url, role="owner", status=200):
        r = client.get(url, headers={"Authorization": "Bearer " + tokens[role]})
        assert r.status_code == status, (url, r.status_code, r.text)
        return r.json().get("data")

    def seed(key, hours, waiting=None, response=None, status="waiting"):
        at = now-timedelta(hours=hours)
        messages = [{"role": "user", "text": "Question " + key, "at": at},
                    {"role": "agent", "text": "Answer", "at": at, "path": "greeting", "layer": "private-layer", "decision": {"reason": "private"}}]
        if response is not None:
            messages.append({"role": "human", "text": "Business response", "at": now-timedelta(hours=response)})
        updated = max(m["at"] for m in messages)
        db.conversations.insert_one({"_id": key, "tenant_id": tenant["_id"], "channel": "chat", "created_at": at,
            "updated_at": updated, "state": {"lead": {"name": key}, "internal": "hidden"}, "messages": messages})
        if waiting is not None:
            db.handovers.insert_one({"_id": "ho-"+key, "tenant_id": tenant["_id"], "conversation_id": key,
                "status": status, "created_at": now-timedelta(hours=waiting), "open": status != "closed"})

    seed("latest", 1)
    seed("waiting-short", 20, waiting=2)
    seed("waiting-long", 48, waiting=24)
    seed("responded-new", 72, waiting=36, response=3, status="active")
    seed("responded-old", 96, waiting=48, response=10, status="closed")
    # An active handover with a new customer message waits from that message, not its original request.
    at = now-timedelta(hours=4)
    db.conversations.update_one({"_id": "responded-new"}, {"$set": {"updated_at": at},
        "$push": {"messages": {"role": "user", "text": "Middle searchable needle", "at": now-timedelta(hours=2)}}})
    db.conversations.update_one({"_id": "responded-new"}, {"$set": {"updated_at": now-timedelta(hours=2)}})
    expected = {"all": ["latest", "responded-new", "responded-old", "waiting-short", "waiting-long"],
        "newest": ["latest", "responded-new", "responded-old", "waiting-short", "waiting-long"],
        "oldest": ["waiting-long", "waiting-short", "responded-old", "responded-new", "latest"],
        "needs_response": ["responded-new", "waiting-short", "waiting-long"],
        "longest_waiting": ["waiting-long", "responded-new", "waiting-short"],
        "recently_responded": ["responded-new", "responded-old"]}
    for option, ids in expected.items():
        rows = get("/api/admin/conversations?sort_by=" + option)["conversations"]
        assert [c["_id"] for c in rows] == ids, (option, rows)
    get("/api/admin/conversations?sort_by=bad", status=422)
    assert [c["_id"] for c in get("/api/admin/conversations?q=searchable&sort_by=needs_response")["conversations"]] == ["responded-new"]
    assert get("/api/admin/conversations?q=nomatch")["conversations"] == []
    assert get("/api/admin/conversations?q=.*")["conversations"] == []  # search is literal
    assert client.get("/api/admin/conversations").status_code == 401
    for role in tokens:
        allowed = role in ("super", "view-as")
        assert get("/api/admin/me", role)["conversation_diagnostics"] is allowed
        rows = get("/api/admin/conversations?diagnostics=true", role)["conversations"]
        assert ("paths" in rows[0]) is allowed
        conv = get("/api/admin/conversations/latest?diagnostics=true", role)
        assert ("path" in conv["messages"][1]) is allowed
        assert ("layer" in conv["messages"][1]) is allowed
        assert ("decision" in conv["messages"][1]) is allowed
        assert ("internal" in conv["state"]) is allowed
        assert conv["messages"][1]["at"] and conv["messages"][1]["text"] == "Answer"
        messages = get("/api/admin/handover/ho-waiting-long/messages", role)["messages"]
        assert ("path" in messages[1]) is allowed
        queue = get("/api/admin/handover?status=waiting", role)["items"]
        assert all(("path" in item["last_message"]) is allowed for item in queue)
    # Alternate transcript API must not reveal the same diagnostic fields.
    db.calls.insert_one({"_id": "test-call", "tenant_id": tenant["_id"], "conversation_id": "latest",
                         "started_at": now-timedelta(minutes=20), "ended_at": now, "duration_s": 120,
                         "recordings": [{"file": "fixture.wav", "seconds": 120}]})
    for role in ("owner", "super"):
        detail = get("/api/admin/conversations/latest", role)
        assert len(detail["recordings"]) == 1 and detail["recordings"][0]["seconds"] == 120
        assert next(c for c in get("/api/admin/conversations", role)["conversations"] if c["_id"] == "latest")["recorded"] is True
        calls = get("/api/admin/calls", role)["calls"]
        assert ("path" in calls[0]["transcript"][1]) is (role == "super")
    # Every mode sorts the whole tenant before limiting, and search is also before that limit.
    bulk = [{"_id": "bulk-"+str(i), "tenant_id": tenant["_id"], "updated_at": now,
             "created_at": now, "messages": [{"role": "user", "text": "Bulk", "at": now}]} for i in range(305)]
    db.conversations.insert_many(bulk)
    assert get("/api/admin/conversations?sort_by=longest_waiting")["conversations"][0]["_id"] == "waiting-long"
    assert len(get("/api/admin/conversations")["conversations"]) == 300
    assert len(get("/api/admin/conversations?q=waiting-long")["conversations"]) == 1
    db.conversations.delete_many({"_id": {"$in": [c["_id"] for c in bulk]}})
    other, _ = tenants.new_tenant("Other tenant", "", [], "uk")
    db.conversations.insert_one({"_id": "foreign", "tenant_id": other["_id"], "updated_at": now, "messages": [{"role": "user", "text": "secret"}]})
    assert "foreign" not in [c["_id"] for c in get("/api/admin/conversations")["conversations"]]
    get("/api/admin/conversations/foreign", status=404)
    # A real human reply clears the needs-response filter, and sets the response ordering.
    ho = db.handovers.find_one({"_id": "ho-waiting-long"})
    handover.human_message(tenant, ho, users["owner"]["_id"], "Reply now")
    assert "waiting-long" not in [c["_id"] for c in get("/api/admin/conversations?sort_by=needs_response")["conversations"]]
    assert get("/api/admin/conversations?sort_by=recently_responded")["conversations"][0]["_id"] == "waiting-long"
    print("PASS role/MFA/impersonation authorization, diagnostic redaction, six modes, search, human replies and tenant isolation", flush=True)
    return client, tenant, tokens, users


if __name__ == "__main__":
    try:
        run()
    finally:
        db._client.drop_database(os.environ["MONGO_DB"])
        db._client.close()
        scratch.cleanup()
