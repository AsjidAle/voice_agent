"""Platform settings as a file in the repo, so what's set up in the local platform admin reaches production
with a normal deploy, with nothing hard-coded.

    python scripts/platform_config.py export          # local database -> config/platform.json (commit it)
    python scripts/platform_config.py import [--force] # config/platform.json -> this database

On every start the app applies the file too (apply_on_start). A section is applied only when the file's copy
is newer than the one in the database, so changes made later in production's own platform admin are never
overwritten by an older file. --force applies the file regardless.

Covered: the assistant's identity, business-fact topics and the caller/knowledge question rules. Plans are
left out on purpose: they're tied to the payment provider's price IDs, which differ per environment.
Everything goes through each module's own save_policy, so a bad file is rejected the same way a bad edit is.
"""
import datetime as dt
import json
import logging
import os
import pathlib

from app.services import business_facts, identity, questions
from app.models import db

log = logging.getLogger(__name__)
FORMAT = 1
DEFAULT_PATH = pathlib.Path(__file__).resolve().parent.parent.parent / "config" / "platform.json"
SECTIONS = ("identity", "business_facts", "questions")


def _iso(t):
    if not t:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds")


def _parse(s):
    try:
        t = dt.datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _payload(name):
    """-> (updated_at, the settings as the module's save_policy takes them), or (None, None) for the defaults."""
    if name == "identity":
        p = identity.policy()
        return p["updated_at"], {"items": p["items"]}
    if name == "business_facts":
        p = business_facts.policy()
        return p["updated_at"], {"items": p["items"]}
    p = questions.policy()
    return p["updated_at"], {"caller": p["caller"], "knowledge": p["knowledge"]}


def export(path=DEFAULT_PATH):
    out = {"format": FORMAT, "exported_at": _iso(db.now()), "sections": {}}
    for name in SECTIONS:
        at, data = _payload(name)
        # still on the built-in defaults: written as null, so production keeps its own defaults too
        out["sections"][name] = {"updated_at": _iso(at), "data": data} if at else None
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    return out


def _save(name, data):
    if name == "identity":
        identity.save_policy(data.get("items"), "platform_config")
    elif name == "business_facts":
        business_facts.save_policy(data.get("items"), "platform_config")
    else:
        questions.save_policy(data.get("caller"), data.get("knowledge"), "platform_config")


def apply(path=DEFAULT_PATH, force=False):
    """-> {section: "applied" | "kept (database is newer)" | "defaults" | "error: …"}."""
    path = pathlib.Path(path)
    if not path.is_file():
        return {}
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if bundle.get("format") != FORMAT:
        raise ValueError(f"Unknown platform config format: {bundle.get('format')}")
    result = {}
    for name in SECTIONS:
        sec = (bundle.get("sections") or {}).get(name)
        if not sec:
            result[name] = "defaults"
            continue
        file_at = _parse(sec.get("updated_at"))
        db_at, _ = _payload(name)
        db_at = _parse(_iso(db_at)) if db_at else None
        if not force and db_at and file_at and db_at >= file_at:
            result[name] = "up to date" if db_at == file_at else "kept (database is newer)"
            continue
        try:
            _save(name, sec.get("data") or {})
            # stamp it with the file's time, so the file isn't applied again on the next start
            db.platform_settings.update_one({"_id": name}, {"$set": {"updated_at": file_at or db.now()}})
            result[name] = "applied"
        except (ValueError, TypeError) as e:
            result[name] = f"error: {e}"
    return result


def apply_on_start():
    if os.environ.get("PLATFORM_CONFIG_SYNC", "1") != "1":
        return
    try:
        res = apply()
        if any(v == "applied" or v.startswith("error") for v in res.values()):
            log.warning("platform config: %s", res)
    except Exception:   # a broken file must never stop the app starting
        log.exception("platform config: could not apply %s", DEFAULT_PATH)
