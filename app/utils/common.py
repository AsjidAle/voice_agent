"""Helpers every service and route uses: making records JSON-safe, tenant-scoped lookups, optional modules and the
platform audit log. One copy each (they used to live in the route files, and _try_import was copied twice)."""
import importlib
from datetime import datetime

from app.models import db
from app.http.controllers.base import NotFound
from app.models import billing_store as store


HIDDEN_KEYS = {"admin_token", "admin_token_hash", "vectors", "vector", "feed_token", "session_secret"}


def out(doc):
    """Make a Mongo doc JSON-safe: ISO datetimes, no secrets or vectors."""
    if isinstance(doc, dict):
        return {k: out(v) for k, v in doc.items() if k not in HIDDEN_KEYS}
    if isinstance(doc, list):
        return [out(v) for v in doc]
    if isinstance(doc, datetime):
        return doc.isoformat()
    return doc


def try_import(path):
    """Import a module that may not exist yet (optional parts of the app); None if missing."""
    try:
        return importlib.import_module(path)
    except ImportError:
        return None


def find_or_404(coll, item_id, what="Not found"):
    """A record by its id, or 404."""
    doc = coll.find_one({"_id": item_id})
    if not doc:
        raise NotFound(what)
    return doc


def owned(coll, item_id, tenant, what="Not found"):
    """A record that belongs to this business, or 404: never another business's, whatever id is sent."""
    doc = coll.find_one({"_id": item_id, "tenant_id": tenant["_id"]})
    if not doc:
        raise NotFound(what)
    return doc


def audit(user, action, target, details=None):
    store.platform_audit.insert_one({"_id": db.new_id("pa"), "at": db.now(), "user_id": user["_id"],
                                     "email": user.get("email"), "action": action, "target": target, "details": details or {}})
