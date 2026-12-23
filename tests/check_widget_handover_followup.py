"""Focused widget restore and human handover regression against disposable MongoDB."""
import os
import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

os.environ.update(MONGO_DB="va_test_widget_followup_" + uuid4().hex, VOICE_WARM="0", DEMO_ENABLED="0",
                  SESSION_SECRET="disposable-widget-followup-secret")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import db
from app.services import handover, tenants, widget


def run():
    tenant, _ = tenants.new_tenant("Widget follow-up", "", [], "uk")
    tenant["_id"] = "tenant-widget-followup"
    db.tenants.insert_one(tenant)
    visitor = "visitor-one"
    now = db.now()
    db.conversations.insert_one({
        "_id": "conversation-one", "tenant_id": tenant["_id"], "visitor_id": visitor,
        "channel": "chat", "created_at": now, "updated_at": now,
        "messages": [{"role": "user", "text": "Hello", "at": now},
                     {"role": "agent", "text": "Hi there", "at": now}],
    })

    original_memory = widget.entitlements.chat_memory_hours
    original_enabled = handover.enabled
    original_notify = handover._notify_owner
    widget.entitlements.chat_memory_hours = lambda _tenant: 1
    handover.enabled = lambda _tenant: True
    handover._notify_owner = lambda *args, **kwargs: None
    try:
        restored = widget.restore_chat(tenant, visitor, "conversation-one")
        assert [m["role"] for m in restored["messages"]] == ["user", "agent"]
        assert widget.restore_chat(tenant, "another-visitor", "conversation-one")
    except Exception as exc:
        # A mismatched visitor must not receive the transcript.
        assert getattr(exc, "status_code", None) == 404
    else:
        raise AssertionError("conversation was exposed to another visitor")

    ho = handover.start_owner_handover(tenant, "conversation-one", "receptionist-one", "owner")
    assert ho["status"] == "active"
    assert db.handovers.find_one({"conversation_id": "conversation-one"})["status"] == "active"
    handover.human_message(tenant, db.handovers.find_one({"conversation_id": "conversation-one"}),
                           "receptionist-one", "A person is here")
    handover.end(db.handovers.find_one({"conversation_id": "conversation-one"}), "closed")
    assert db.handovers.find_one({"conversation_id": "conversation-one"})["status"] == "closed"

    db.conversations.update_one({"_id": "conversation-one"}, {"$set": {"updated_at": now - timedelta(hours=2)}})
    try:
        widget.restore_chat(tenant, visitor, "conversation-one")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 404
    else:
        raise AssertionError("expired conversation was restored")
    print("PASS server-authoritative restore, visitor isolation, expiry and receptionist handover", flush=True)


if __name__ == "__main__":
    try:
        run()
    finally:
        db._client.drop_database(os.environ["MONGO_DB"])
        db._client.close()
