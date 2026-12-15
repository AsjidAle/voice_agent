"""IndexNow submission service: notifies search engines when public pages change."""
import hashlib
import json
import logging
import os
import threading
from urllib.parse import urlparse

import httpx

from app.models import db
from app.utils import config

log = logging.getLogger(__name__)

KEY = os.environ.get("INDEXNOW_KEY") or hashlib.sha256(
    f"indexnow:{config.SESSION_SECRET or config.PUBLIC_URL}".encode()
).hexdigest()[:32]
ENDPOINT = "https://api.indexnow.org/indexnow"


def _public_host():
    parsed = urlparse(config.PUBLIC_URL)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or host in ("localhost", "127.0.0.1") or host.endswith(".local"):
        return None
    return host


def submit(force=False):
    """Send changed pages to IndexNow. -> HTTP status, or None when skipped."""
    host = _public_host()
    if not host or os.environ.get("INDEXNOW", "1") == "0":
        return None

    from app.http.controllers.pages import sitemap_entries

    app_url = config.PUBLIC_URL.rstrip("/")
    entries = sitemap_entries()
    digest = hashlib.sha256(json.dumps([(p, d.isoformat()) for p, d, _, _ in entries]).encode()).hexdigest()

    state = db.db.seo_state.find_one({"_id": "indexnow"}) or {}
    if not force and state.get("digest") == digest:
        return None

    body = {
        "host": host,
        "key": KEY,
        "keyLocation": f"{app_url}/{KEY}.txt",
        "urlList": [app_url + path for path, _, _, _ in entries],
    }
    response = httpx.post(ENDPOINT, json=body, timeout=20)
    if response.status_code in (200, 202):
        db.db.seo_state.update_one(
            {"_id": "indexnow"},
            {"$set": {"digest": digest, "at": db.now(), "count": len(entries)}},
            upsert=True,
        )
        log.info("IndexNow: submitted %d pages", len(entries))
    else:
        log.warning("IndexNow: %s %s", response.status_code, response.text[:200])

    return response.status_code


def submit_in_background():
    def run():
        try:
            submit()
        except Exception as exc:  # noqa: BLE001 - search engines being down must never affect the app
            log.warning("IndexNow: %s", exc)

    threading.Thread(target=run, name="indexnow", daemon=True).start()
