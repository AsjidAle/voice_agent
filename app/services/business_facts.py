"""Business facts beyond the structured profile: questions callers really ask that no profile field covers
("how big is your team?", "who owns the company?", "do you use subcontractors?").

Same design as app/identity.py, so the platform grows its knowledge without code changes:
- Platform topics (platform admin, /platform/#/facts), stored in platform_settings {_id: "business_facts"}:
    items: [{key, label, asks: [how callers ask it], answer (with {value}), missing, hint, required, on}]
  Topics are data: add, reword or switch them off in the platform admin; they sync to production with the
  platform config bundle (app/platform_config.py).
- Each business's answers, stored on the tenant as facts.values (dashboard: Business profile › More about you).

When a caller asks a topic the business hasn't answered, the assistant says so plainly (the topic's `missing`
line), never guesses, and the question lands in the business's Caller questions list tagged with the topic,
so they can answer it once.
"""
import re

import numpy as np

from app.models import db
from app.utils import embed
from app.services.identity import _clean_item

MATCH_MIN = 0.80
MATCH_MIN_SHORT = 0.86
MARGIN = 0.02            # the best topic must beat the runner-up by this much, or it's ambiguous

DEFAULT_ITEMS = [
    {"key": "team_size", "label": "Team size", "hint": "e.g. 8 people, including 5 roofers",
     "asks": ["How big is your team?", "How many people work for you?", "How many staff do you have?",
              "What's the size of your team?", "How many employees do you have?", "Is it just you or a team?",
              "How many workers will come?"],
     "answer": "We're a team of {value}.", "missing": "The team will happily tell you who'll be looking after your job and how many people will come out."},
    {"key": "track_record", "label": "Experience and jobs done", "hint": "e.g. Over 3,000 roofs since 2007, mostly around Leeds",
     "asks": ["How many jobs have you done?", "How many roofs have you completed?",
              "How many customers have you had?", "Have you done many jobs like mine?", "How many projects have you completed so far?"],
     "answer": "{value}", "missing": "The team will gladly talk you through the work they've done and share examples of similar jobs."},
    {"key": "owner", "label": "Who runs the business", "hint": "e.g. Dave Mills, who started it in 2007",
     "asks": ["Who owns the company?", "Who's the owner?", "Who runs the business?", "Who's the boss?",
              "Who started the company?", "Is it a family business?"],
     "answer": "The business is run by {value}.",
     "missing": "I'll make sure you reach the right person for that. Could you tell me a little about what you need help with?"},
    {"key": "subcontractors", "label": "Do you use subcontractors?", "hint": "e.g. No, all our work is done by our own team",
     "asks": ["Do you use subcontractors?", "Will your own team do the work?", "Do you subcontract the work?",
              "Is the work done by your own staff?"],
     "answer": "{value}", "missing": "The team can tell you exactly who'll be carrying out your work."},
    {"key": "background_checks", "label": "Staff checks and ID", "hint": "e.g. All our staff are DBS checked and carry ID",
     "asks": ["Are your workers DBS checked?", "Are your staff background checked?", "Will your workers carry ID?",
              "Are your people vetted?"],
     "answer": "{value}", "missing": "The team can confirm exactly how everyone who comes to your property is checked."},
    {"key": "waste_removal", "label": "Taking away old materials", "hint": "e.g. Yes, we take everything away and recycle what we can",
     "asks": ["Do you take away the old materials?", "Will you remove the rubbish?", "Do you take the waste away?",
              "Do I need a skip?"],
     "answer": "{value}", "missing": "The team can confirm exactly how old materials will be cleared away after your job."},
    {"key": "premises", "label": "Visiting your office", "hint": "e.g. We work from home, so there's no showroom, but we come to you",
     "asks": ["Can I visit your office?", "Do you have a showroom?", "Can I come and see you?", "Do you have a shop I can visit?"],
     "answer": "{value}", "missing": "The team can let you know the best way to meet them in person."},
    {"key": "company_number", "label": "Company registration number", "hint": "e.g. 01234567",
     "asks": ["What's your company number?", "Are you a registered company?", "What's your company registration number?",
              "Are you a limited company?"],
     "answer": "Our company registration number is {value}.", "missing": "The team can give you the full company registration details."},
]
DEFAULT_KEYS = {i["key"] for i in DEFAULT_ITEMS}
_cache = {"version": None}


# "If the business hasn't answered" wording we've since improved ("I'm not sure", "I don't have that to hand").
# A saved line still matching one of these follows the current default; a line the admin rewrote is kept.
_OLD_GENERIC = ["I don't have that to hand, I'm afraid.", "I don't have that to hand.", "I'm not sure about that one, I'm afraid.",
                "I'm not sure about that one."]
RETIRED_MISSING = {
    "team_size": ["I don't have the exact size of the team to hand, I'm afraid."],
    "track_record": ["I don't have exact numbers to hand, I'm afraid, but the team can tell you more."],
    "owner": ["Could you please let me know the issue, so I can assist you better"],
    "background_checks": ["I don't have the details of staff checks to hand, I'm afraid."],
}


def _same(a, b):
    return re.sub(r"[^a-z0-9{}]", "", str(a).lower()) == re.sub(r"[^a-z0-9{}]", "", str(b).lower())


def _upgrade(item):
    key, now = item.get("key"), next((d for d in DEFAULT_ITEMS if d["key"] == item.get("key")), None)
    if now and any(_same(item.get("missing"), old) for old in RETIRED_MISSING.get(key, []) + _OLD_GENERIC):
        return {**item, "missing": now["missing"]}
    return item


def _fresh(item):
    item = _upgrade(item)
    out = {"label": "", "asks": [], "answer": "{value}", "missing": "The team can tell you more about that.", "hint": "",
           "required": False, "on": True, "source": "business", "custom": item.get("key") not in DEFAULT_KEYS}
    out.update(item)
    out["source"] = "business"          # always the business's own answer
    return out


def policy():
    doc = db.platform_settings.find_one({"_id": "business_facts"}) or {}
    return {"items": [_fresh(i) for i in (doc.get("items") or DEFAULT_ITEMS)], "updated_at": doc.get("updated_at")}


def save_policy(items, user_id=None):
    """Validate and store the platform's topics. Raises ValueError with a plain reason."""
    if not isinstance(items, list):
        raise ValueError("Send a list of topics")
    if len(items) > 60:
        raise ValueError("Up to 60 topics")
    seen, clean = set(), []
    for raw in items:
        raw = {**(raw or {}), "source": "business"}
        if "{value}" not in str(raw.get("answer") or ""):
            raw["answer"] = "{value}"
        c = _clean_item(raw, seen)
        c["missing"] = re.sub(r"\s+", " ", str(raw.get("missing") or "")).strip()[:300] or "I don't have that to hand, I'm afraid."
        c.pop("choices", None)
        c.pop("default", None)
        clean.append(c)
    db.platform_settings.update_one({"_id": "business_facts"}, {"$set": {"items": clean, "updated_at": db.now(), "updated_by": user_id}},
                                    upsert=True)
    _cache["version"] = None
    return policy()


def reset_policy():
    db.platform_settings.delete_one({"_id": "business_facts"})
    _cache["version"] = None
    return policy()


# ---------- a business's answers ----------

def values(tenant):
    return ((tenant or {}).get("facts") or {}).get("values") or {}


def business_view(tenant):
    vals = values(tenant)
    items = [i for i in policy()["items"] if i["on"]]
    gaps = _asked_counts(tenant)
    return {"items": [{"key": i["key"], "label": i["label"], "hint": i["hint"], "required": i["required"], "example": i["asks"][0],
                       "value": vals.get(i["key"], ""), "asked": gaps.get(i["key"], 0)} for i in items],
            "missing": missing(tenant)}


def save_values(tenant, new):
    allowed = {i["key"]: i for i in policy()["items"]}
    clean = dict(values(tenant))
    for k, v in (new or {}).items():
        if k not in allowed:
            raise ValueError(f"Unknown topic: {k}")
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        if len(v) > 400:
            raise ValueError(f"“{allowed[k]['label']}” can be up to 400 characters")
        if v:
            clean[k] = v
        else:
            clean.pop(k, None)
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"facts.values": clean, "facts.updated_at": db.now()}})
    if clean:   # callers' questions on topics now answered drop off the Unanswered list
        db.unanswered.update_many({"tenant_id": tenant["_id"], "status": "open", "fact_topic": {"$in": list(clean)}},
                                  {"$set": {"status": "answered", "answered_by": "business_facts"}})
    return business_view({**tenant, "facts": {"values": clean}})


def missing(tenant):
    vals = values(tenant)
    return [{"key": i["key"], "label": i["label"]} for i in policy()["items"]
            if i["on"] and i["required"] and not (vals.get(i["key"]) or "").strip()]


def _asked_counts(tenant):
    """How often callers asked each topic the business hasn't answered (from Caller questions)."""
    rows = db.unanswered.aggregate([{"$match": {"tenant_id": tenant["_id"], "fact_topic": {"$exists": True}, "status": "open"}},
                                    {"$group": {"_id": "$fact_topic", "n": {"$sum": {"$ifNull": ["$count", 1]}}}}])
    return {r["_id"]: r["n"] for r in rows}


# ---------- answering ----------

def _index():
    pol = policy()
    version = str(pol.get("updated_at"))
    if _cache.get("version") != version:
        items = [i for i in pol["items"] if i["on"]]
        asks = [(n, a) for n, i in enumerate(items) for a in i["asks"]]
        vecs = embed.embed([a for _, a in asks]) if asks else None
        _cache.update(version=version, items=items, vecs=np.array(vecs) if vecs is not None and len(asks) else None,
                      owners=[n for n, _ in asks], asks=[a.lower().rstrip("?!. ") for _, a in asks])
    return _cache


def match(text, vec=None):
    """-> the topic this message asks about, or None (no close match, or two topics too close to call)."""
    return match_scored(text, vec)[0]


def match_scored(text, vec=None):
    """-> (topic, closeness 0..1) or (None, 0)."""
    item, score = _match(text, vec)
    return (item, score) if item else (None, 0.0)


def _match(text, vec=None):
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t or len(t) > 200:
        return None, 0.0
    idx = _index()
    if not idx["items"] or idx["vecs"] is None:
        return None, 0.0
    low = t.lower().rstrip("?!. ")
    if low in idx["asks"]:
        return idx["items"][idx["owners"][idx["asks"].index(low)]], 1.0
    v = np.asarray(vec if vec is not None else embed.embed_one(t))
    sims = idx["vecs"] @ v / (np.linalg.norm(idx["vecs"], axis=1) * (np.linalg.norm(v) or 1))
    order = np.argsort(-sims)
    best = int(order[0])
    need = MATCH_MIN_SHORT if len(low.split()) <= 3 else MATCH_MIN
    if sims[best] < need:
        return None, 0.0
    other = next((int(j) for j in order[1:] if idx["owners"][int(j)] != idx["owners"][best]), None)
    if other is not None and sims[best] - sims[other] < MARGIN:
        return None, 0.0
    return idx["items"][idx["owners"][best]], float(sims[best])


def get(key):
    return next((i for i in _index()["items"] if i["key"] == key), None)


def answer(item, tenant):
    """-> (text, answered). The business's own answer, or the topic's honest "I don't have that" line."""
    v = (values(tenant).get(item["key"]) or "").strip()
    if not v:
        return item["missing"], False
    text = item["answer"].replace("{value}", v)
    text = text if re.search(r"[.!?]$", text) else text + "."
    return text[:1].upper() + text[1:], True


def save_from_payload(tenant, body):
    from app.http.controllers.base import ApiError, invalid_input

    vals = (body or {}).get("values")
    if not isinstance(vals, dict) or len(vals) > 100:
        raise ApiError("Send your answers as a list of topics and values", 422)

    with invalid_input():
        return save_values(tenant, vals)

