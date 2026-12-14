"""What the public landing page needs from the database, kept as a snapshot so page views never touch Mongo.

The database stays the source of truth. A snapshot (the listed plans in each currency, the feature labels, the
demo assistant's key and our own assistant's, config.SITE_AGENT_KEY, while that business is here) is written to
DATA_DIR/cache/landing.json and held in memory:

- refresh() reads the database once and rewrites the file atomically. It runs at startup, right after a platform
  admin creates, edits or deletes a plan, and in the background at most every REFRESH_S seconds as a safety net.
- get() never queries the database on a request: it returns the in-memory copy, picking up a newer file written by
  another app process (checked at most every CHECK_S seconds). Only if there is no snapshot at all (first start,
  file deleted) does it build one, once, behind a lock.
- If the database is down, the last good snapshot keeps being served; a failed refresh never clears it.

A flood of requests to "/" therefore costs at most one database read per REFRESH_S, however many requests arrive.
"""
import json
import logging
import os
import threading
import time

from app.utils import config

log = logging.getLogger(__name__)

FILE = config.DATA_DIR / "cache" / "landing.json"
CURRENCIES = ("usd", "gbp")
REFRESH_S = 600     # background safety net for changes made outside the platform admin
CHECK_S = 30        # how often a request may stat() the file for a newer version

_lock = threading.Lock()
_snap = None        # {"version": float, "plans": {cur: [...]}, "labels": {...}, "demo_key": str|None,
                    #  "site_key": str|None, "built_at": float}
_checked = 0.0
_refreshing = False


def _site_key():
    """Our own assistant's key (config.SITE_AGENT_KEY), only while that business is in this database and not suspended:
    elsewhere (development, tests, a deleted business) the pages carry no widget that can't load."""
    from app.models import db
    key = config.SITE_AGENT_KEY
    t = db.tenants.find_one({"public_key": key}, {"suspended": 1}) if key else None
    return key if t and not t.get("suspended") else None


def _build():
    """Read the database. -> snapshot dict (raises if the database can't be reached)."""
    from app.models import plans as P
    from app.services import demo
    listed = P.listed()
    return {"version": time.time(), "built_at": time.time(),
            "plans": {cur: [P.public(P.localise(p, cur)) for p in listed] for cur in CURRENCIES},
            "labels": dict(P.FEATURE_LABELS), "demo_key": demo.public_key(), "site_key": _site_key()}


def _write(snap):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, default=str))
    os.replace(tmp, FILE)      # atomic: readers see the old file or the new one, never half of one


def _read_file():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return None


def refresh():
    """Rebuild from the database and save. Keeps the old snapshot if the database is unavailable. -> bool."""
    global _snap, _checked
    try:
        snap = _build()
    except Exception:
        log.exception("Landing snapshot: couldn't read the database; keeping the last snapshot")
        return False
    try:
        _write(snap)
        snap["written_at"] = FILE.stat().st_mtime
    except OSError:
        log.exception("Landing snapshot: couldn't write %s; serving from memory", FILE)
    with _lock:
        _snap, _checked = snap, time.time()
    return True


def refresh_in_background():
    """Single-flight background refresh (never blocks a request)."""
    global _refreshing
    with _lock:
        if _refreshing:
            return
        _refreshing = True

    def run():
        global _refreshing
        try:
            refresh()
        finally:
            with _lock:
                _refreshing = False
    threading.Thread(target=run, name="landing-snapshot", daemon=True).start()


def get():
    """-> the snapshot. No database access unless there has never been one."""
    global _snap, _checked
    now = time.time()
    snap = _snap
    if snap is not None and now - _checked < CHECK_S:
        pass
    else:
        with _lock:
            _checked = now
        try:
            mtime = FILE.stat().st_mtime
        except OSError:
            mtime = None
        if mtime and (snap is None or mtime > snap.get("written_at", 0)):
            disk = _read_file()
            if disk:
                disk["written_at"] = mtime
                with _lock:
                    _snap = snap = disk
        if snap is None:
            with _lock:                 # first ever request with no file: build once, others wait for it
                if _snap is None:
                    try:
                        s = _build()
                        _write(s)
                        s["written_at"] = time.time()
                        _snap = s
                    except Exception:
                        log.exception("Landing snapshot: no snapshot and no database")
                        _snap = {"version": 0, "built_at": 0, "plans": {}, "labels": {}, "demo_key": None}
                snap = _snap
    if now - (snap.get("built_at") or 0) > REFRESH_S:
        refresh_in_background()
    return snap


def plans_for(currency):
    snap = get()
    cur = currency if currency in CURRENCIES else "usd"
    return snap.get("plans", {}).get(cur) or [], snap.get("labels") or {}
