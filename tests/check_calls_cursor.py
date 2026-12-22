"""Call pages keep their order when a new call arrives between requests."""
import os
import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

os.environ["MONGO_DB"] = "va_test_calls_cursor_" + uuid4().hex
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import db  # noqa: E402
from app.services import inbox  # noqa: E402


def run():
    tenant = {"_id": "local_cursor_test", "region": "uk"}
    now = db.now()
    db.calls.insert_many([
        {"_id": f"ca_{i:04d}", "tenant_id": tenant["_id"], "conversation_id": f"co_{i:04d}",
         "started_at": now - timedelta(seconds=i), "ended_at": now - timedelta(seconds=i - 5)}
        for i in range(450)
    ])
    db.calls.insert_many([
        {"_id": f"ca_legacy_{i}", "tenant_id": tenant["_id"], "conversation_id": f"co_legacy_{i}",
         "ended_at": now} for i in range(3)
    ])

    first = inbox.list_calls(tenant, limit=200)
    assert len(first["calls"]) == 200 and first["has_more"]
    db.calls.insert_one({"_id": "ca_new", "tenant_id": tenant["_id"], "conversation_id": "co_new",
                         "started_at": now + timedelta(seconds=1), "ended_at": now + timedelta(seconds=6)})

    seen = [call["_id"] for call in first["calls"]]
    page = first
    while page["has_more"]:
        page = inbox.list_calls(tenant, limit=200, **page["next_cursor"])
        seen.extend(call["_id"] for call in page["calls"])

    assert len(seen) == len(set(seen)) == 453
    assert "ca_new" not in seen
    assert seen[:450] == sorted(seen[:450])
    assert seen[-3:] == ["ca_legacy_2", "ca_legacy_1", "ca_legacy_0"]
    print("PASS cursor pagination keeps all 453 ordered calls without duplicates")


try:
    run()
finally:
    db._client.drop_database(os.environ["MONGO_DB"])
