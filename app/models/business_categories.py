"""Business categories (Platform admin -> Business categories): the kinds of business on the platform (roofers,
software and IT, more later) and, for each, the questions the chat widget suggests to visitors ("I have a leak",
"Book a demo"). Every business has one (tenant.category, set on its page in Platform admin); a business without one,
or whose category was removed, uses the default category.

Questions may use the profile's placeholders, filled per business: {business_name}, {v_quote} ("quote" / "estimate").
One document holds them all: {"_id": "categories", "items": [{key, name, questions}], "default": key}.
"""
import re

from app.models import db
from app.models.industry import roofing_guttering as pack

COLLECTION = "business_categories"
MAX_CATEGORIES = 50
MAX_QUESTIONS = 6
QUESTION_CHARS = 60
NAME_CHARS = 40

OURS = "ours"                # our own business on our own platform (app/own_site.py): never a roofer
ROOFING = "roofing"          # the category the roofing and guttering pack belongs to (keys never change)

DEFAULT_ITEMS = [
    {"key": "roofing", "name": "Roofing & guttering", "questions": list(pack.QUICK_REPLIES)},
    {"key": "software", "name": "Software & IT",
     "questions": ["What do you offer?", "How much does it cost?", "Book a demo", "Talk to someone"]},
]


def _doc():
    doc = db.db[COLLECTION].find_one({"_id": "categories"}) or {}
    items = doc.get("items") or [dict(i, questions=list(i["questions"])) for i in DEFAULT_ITEMS]
    default = doc.get("default") if any(i["key"] == doc.get("default") for i in items) else items[0]["key"]
    return {"items": items, "default": default}


def all_categories():
    """-> {"items": [{key, name, questions}], "default": key}"""
    return _doc()


def for_tenant(tenant):
    """The business's category (the default one when it has none, or its own was removed)."""
    from app.services import own_site
    if own_site.is_ours(tenant):     # our own receptionist on our own website: about the product, whatever it's filed under
        return {"key": OURS, "name": "Our own website", "questions": own_site.quick_replies()}
    d = _doc()
    key = (tenant or {}).get("category")
    return next((i for i in d["items"] if i["key"] == key), None) or next(i for i in d["items"] if i["key"] == d["default"])


def is_roofing(tenant):
    """Leak emergencies, the property questions, roof prices and the roofing wording are for businesses in the roofing
    category (the default one). Any other kind of business gets the plain receptionist: it answers from the
    business's own answers and website, takes a name, a number and what it's about, and never talks about roofs."""
    return for_tenant(tenant)["key"] == ROOFING


def exists(key):
    return any(i["key"] == key for i in _doc()["items"])


def _slug(name, taken):
    base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:30] or "category"
    key, n = base, 2
    while key in taken:
        key, n = f"{base}_{n}", n + 1
    return key


def _clean(v, n):
    return " ".join(str(v or "").split())[:n]


def save(items, default=None, by=None):
    """Replace the list. New categories (no key) get one from their name; keys never change once given, so the
    businesses in a category stay in it when it's renamed. -> all_categories(). Raises ValueError with a message."""
    if not isinstance(items, list) or not items:
        raise ValueError("Keep at least one category.")
    if len(items) > MAX_CATEGORIES:
        raise ValueError(f"Up to {MAX_CATEGORIES} categories.")
    out, keys, names = [], set(), set()
    for raw in items:
        raw = raw if isinstance(raw, dict) else {}
        name = _clean(raw.get("name"), NAME_CHARS)
        if not name:
            raise ValueError("Every category needs a name.")
        if name.lower() in names:
            raise ValueError(f"There are two categories called “{name}”.")
        questions = [q for q in (_clean(q, QUESTION_CHARS) for q in (raw.get("questions") or [])[:MAX_QUESTIONS]) if q]
        if not questions:
            raise ValueError(f"Give “{name}” at least one question.")
        key = str(raw.get("key") or "").strip()
        if not re.fullmatch(r"[a-z0-9_]{1,40}", key) or key in keys:
            key = _slug(name, keys)
        keys.add(key)
        names.add(name.lower())
        out.append({"key": key, "name": name, "questions": list(dict.fromkeys(questions))})
    default = default if default in keys else out[0]["key"]
    db.db[COLLECTION].replace_one({"_id": "categories"}, {"_id": "categories", "items": out, "default": default,
                                                          "updated_at": db.now(), "updated_by": by}, upsert=True)
    return all_categories()


def in_use():
    """-> {category key: number of businesses in it} (a business without one counts in the default)."""
    d = _doc()
    counts = {i["key"]: 0 for i in d["items"]}
    for t in db.tenants.find({"demo": {"$ne": True}}, {"category": 1}):
        key = t.get("category") if t.get("category") in counts else d["default"]
        counts[key] += 1
    return counts


def admin_view():
    return {
        **all_categories(),
        "in_use": in_use(),
        "max_questions": MAX_QUESTIONS,
        "question_chars": QUESTION_CHARS,
        "name_chars": NAME_CHARS,
    }


def save_admin(body, user):
    from fastapi import HTTPException

    body = body if isinstance(body, dict) else {}
    try:
        save(body.get("items"), body.get("default"), by=(user or {}).get("email"))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return admin_view()