"""IndexNow: tell Bing, Yandex, Seznam and others the moment public pages change, instead of waiting for a crawl.
(Bing results also feed ChatGPT search, DuckDuckGo and Yahoo. Google doesn't use IndexNow: it reads the sitemap.)

The key is served at /<key>.txt as the protocol requires. On startup, if the sitemap's pages or dates changed since the
last successful submission, the list is sent once (in the background, never blocking startup). Only on a real public
https address; set INDEXNOW=0 to turn it off.
"""
import hashlib
import json
import logging
import os
import threading
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from . import config, db

log = logging.getLogger(__name__)
router = APIRouter()

KEY = os.environ.get("INDEXNOW_KEY") or hashlib.sha256(
    f"indexnow:{config.SESSION_SECRET or config.PUBLIC_URL}".encode()).hexdigest()[:32]
ENDPOINT = "https://api.indexnow.org/indexnow"


@router.get(f"/{KEY}.txt", response_class=PlainTextResponse, include_in_schema=False)
def key_file():
    return KEY


def _public_host():
    u = urlparse(config.PUBLIC_URL)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host or host in ("localhost", "127.0.0.1") or host.endswith(".local"):
        return None
    return host


def submit(force=False):
    """Send changed pages to IndexNow. -> HTTP status, or None when nothing was sent."""
    host = _public_host()
    if not host or os.environ.get("INDEXNOW", "1") == "0":
        return None
    from .api.pages import sitemap_entries
    app = config.PUBLIC_URL.rstrip("/")
    entries = sitemap_entries()
    digest = hashlib.sha256(json.dumps([(p, d.isoformat()) for p, d, _, _ in entries]).encode()).hexdigest()
    state = db.db.seo_state.find_one({"_id": "indexnow"}) or {}
    if not force and state.get("digest") == digest:
        return None
    body = {"host": host, "key": KEY, "keyLocation": f"{app}/{KEY}.txt", "urlList": [app + p for p, _, _, _ in entries]}
    r = httpx.post(ENDPOINT, json=body, timeout=20)
    if r.status_code in (200, 202):
        db.db.seo_state.update_one({"_id": "indexnow"}, {"$set": {"digest": digest, "at": db.now(), "count": len(entries)}}, upsert=True)
        log.info("IndexNow: submitted %d pages", len(entries))
    else:
        log.warning("IndexNow: %s %s", r.status_code, r.text[:200])
    return r.status_code


def submit_in_background():
    def run():
        try:
            submit()
        except Exception as e:      # noqa: BLE001 - search engines being down must never matter to the app
            log.warning("IndexNow: %s", e)
    threading.Thread(target=run, name="indexnow", daemon=True).start()
