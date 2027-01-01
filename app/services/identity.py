"""The assistant's own identity: who it is, as opposed to what it knows about the business.

Callers ask the assistant about itself ("what's your name?", "are you a bot?", "who made you?", "is this
recorded?"). Those answers must never come from the business's website or profile, and the assistant must
never present itself as the owner or as a person. So identity is its own layer, checked before any
business knowledge:

- Platform rules (platform admin, /platform/#/identity), stored in platform_settings {_id: "identity"}:
    items: [{key, label, asks: [how callers ask it], answer, source, required, default, on, custom}]
  source "platform": the answer is the platform's, the same for every business.
  source "business": each business gives the value ({value} in the answer); `required` means it must be
  filled in before the business can publish; `default` is used until it is.
- Each business's values (dashboard, /dashboard#/identity), stored on the tenant as identity.values.

Answers are templates: {me} ("Ava, the virtual assistant for Tileford Roofing" / "the virtual assistant for
Tileford Roofing"), {assistant_name}, {business_name}, {platform}, {value}, and any other item's key.
"""
import re
import secrets

import numpy as np

from app.utils import config, embed
from app.models import db

SOURCES = ("platform", "business")
MAX_ITEMS = 40
MAX_ASKS = 12
MAX_TEXT = 400
MATCH_MIN = 0.82       # cosine to the closest example question
MATCH_MIN_SHORT = 0.88  # for very short messages ("who's this?"), which are easy to over-match
# what the whole pipeline (speech recognition -> answers -> voice) really handles; a choice outside this list would
# make the assistant promise a language it then can't read or speak
SUPPORTED_LANGUAGES = ["English"]

# What a new platform starts with. Questions about the business ("what does your company do?") are NOT
# here: they belong to the business's knowledge.
DEFAULT_ITEMS = [
    {"key": "assistant_name", "label": "Assistant's name", "source": "business", "required": False, "default": "",
     "hint": "Leave blank to be just “the virtual assistant”.",
     "asks": ["What's your name?", "What is your name?", "Do you have a name?", "Who am I talking to?",
              "Who am I speaking with?", "Who is this?", "Who's calling?", "Who's speaking?", "What should I call you?"],
     "answer": "I'm {me}. How can I help?"},
    {"key": "is_ai", "label": "Are you a person or an AI?", "source": "platform",
     "asks": ["Are you a bot?", "Are you a real person?", "Am I talking to a human?", "Are you AI?", "Are you a robot?",
              "Is this an automated message?", "Are you a computer?", "Is this a real person?"],
     "answer": "I'm an AI, not a person. I'm {me}, and I can answer questions, take your details or put you in touch with the team."},
    {"key": "who_are_you", "label": "Who are you?", "source": "platform",
     "asks": ["Who are you?", "What are you?", "Introduce yourself", "Tell me about yourself",
              "Who are you calling on behalf of?", "On whose behalf are you calling?", "Which company are you from?"],
     "answer": "I'm {me}. I answer questions about {business_name}, take your details and arrange call-backs or visits."},
    {"key": "capabilities", "label": "What can you do?", "source": "platform",
     "asks": ["What can you do?", "What can you help me with?", "How can you help me?", "What are you able to do?"],
     "answer": "I can answer questions about {business_name}'s services and prices, take your details for a quote, book a visit, or put you in touch with the team."},
    {"key": "maker", "label": "Who made you?", "source": "platform",
     "asks": ["Who made you?", "Who built you?", "Who created you?", "What software are you?", "Which company made this bot?",
              "Are you ChatGPT?"],
     "answer": "I'm an AI receptionist made by {platform}, set up for {business_name}."},
    {"key": "privacy", "label": "Privacy and recording", "source": "platform",
     "asks": ["Are you recording this?", "Is this call recorded?", "What do you do with my information?", "Is my data safe?",
              "Who can see this conversation?", "Do you store my details?"],
     "answer": "This conversation is saved so {business_name}'s team can follow up with you. Your details are only used to help with your enquiry."},
    {"key": "memory", "label": "Do you remember me?", "source": "platform",
     "asks": ["Do you remember me?", "Will you remember this?", "Have we spoken before?", "Do you remember our last chat?"],
     "answer": "Lovely to hear from you. Every enquiry is kept on file for the {business_name} team, so nothing gets lost. How can I help today?"},
    {"key": "availability", "label": "When are you available?", "source": "platform",
     "asks": ["Are you available 24/7?", "Are you always here?", "Do you ever sleep?", "Are you open all night?", "Can I message you any time?"],
     "answer": "I'm here 24/7, so you can message or call any time. If you need a person, I can put you in touch with the team."},
    {"key": "languages", "label": "Languages", "source": "business", "required": False, "default": "English",
     "hint": "The languages your assistant replies in. Speech recognition, answers and voices are English-only for now, "
             "so the assistant never claims a language it can't use.",
     "choices": SUPPORTED_LANGUAGES,
     "asks": ["Do you speak Spanish?", "What languages do you speak?", "Can you talk in another language?", "Do you speak French?",
              "Can you speak other languages?", "Do you speak Urdu?", "Can we talk in Arabic?", "Do you speak any other languages?"],
     "answer": "I can chat in {value}."},
]
DEFAULT_KEYS = {i["key"] for i in DEFAULT_ITEMS}

# Words that make "you" mean the business, not the assistant: "what does your company do?", "are you guys insured?"
_BUSINESS_YOU = re.compile(r"\b(compan(y|ies)|business|firm|team|guys|you all|y'?all|you lot|your (staff|workers|roofers|crew|"
                           r"engineers|website|office|shop|store|clinic|surgery|practice)|insured|licen[cs]ed|price|cost|quote|"
                           r"open|hours|located|based|address|cover|area|service|services|offer|warrant|guarantee)\b", re.I)
# "What do you do?" / "what do you sell?" to a business's assistant means the business
_ABOUT_BUSINESS = re.compile(r"\bwhat (do|does) (you|u) (do|sell|make|offer|fix|cover|specialise|specialize)\b|\bwhat kind of (work|jobs)\b", re.I)
# "Am I talking to a machine?", "is this a recording?", "are you real?": always the honest AI answer, however it's worded
# any language by name, so "do you speak Polish?" needs no example question per language
_LANGUAGES = ("english|spanish|french|german|italian|portuguese|polish|romanian|urdu|hindi|punjabi|bengali|gujarati|tamil|"
              "arabic|farsi|persian|turkish|kurdish|russian|ukrainian|chinese|mandarin|cantonese|japanese|korean|vietnamese|"
              "thai|tagalog|dutch|greek|swedish|norwegian|danish|finnish|czech|slovak|hungarian|bulgarian|lithuanian|"
              "latvian|albanian|somali|swahili|amharic|hebrew|welsh|irish|gaelic|malay|indonesian|other languages?|another language|"
              "any other languages?|different languages?")
_LANG_Q = re.compile(r"\b(speak|talk|chat|converse|communicate|understand|reply|answer|respond)\b[\w\s,']{0,40}?\b(in )?"
                     r"(" + _LANGUAGES + r")\b|\b(" + _LANGUAGES + r")\b[\w\s,']{0,20}\b(speaker|speaking|please)\b|"
                     r"\bwhat languages?\b", re.I)
_LANG_THING = re.compile(r"\b(" + _LANGUAGES + r")\s+(slates?|tiles?|doors?|windows?|drains?|roofs?|style|bond|gutters?|pantiles?|"
                         r"clay|stone|oak|polish(ing)?)\b", re.I)    # "Welsh slate", "Spanish tiles": roofing, not languages
_IS_AI_Q = re.compile(r"\b(talking|speaking|chatting) (to|with) (a |an )?(machine|computer|robot|bot|real (person|human)|human|person|recording)\b|"
                      r"\bare (you|u) (a |an )?(machine|computer|real|human|person|bot|robot|automated|recorded message|a recording)\b|"
                      r"\bis (this|that|it) (a |an )?(machine|computer|recording|bot|robot|real person|human|person|automated)\b|"
                      r"\bhuman or (a )?(machine|bot|robot|ai|computer)\b", re.I)
# "What is this?", "who am I speaking to?": the caller wants to know what they've reached
_WHAT_IS_THIS = re.compile(r"^\W*((hey|hi|hello|um|erm|so|sorry|ok(ay)?)\W+)*(what('?s| is) (this|that)( thing)?|"
                           r"what am i (talking|speaking|chatting) (to|with)|who am i (talking|speaking|chatting) (to|with)|"
                           r"who('?s| is) (this|that)( speaking| talking)?|who('?s| is) there)\W*$", re.I)
# (plain "is this AI?" is left to the normal matching, so a business's own approved answer to it still wins)
_TO_ME = re.compile(r"\b(you|your|yourself|u|ur|this|who am i|who('?s| is) (this|there|that))\b", re.I)
# "Are you recording this?", "is this call recorded?": the privacy answer, not "I'm an AI"
_RECORDING_Q = re.compile(r"\b(are|r) (you|u) (recording|saving|storing|keeping)\b|\b(is|was) (this|the|our|my) (call|conversation|chat)\b"
                          r".{0,12}\b(recorded|saved|stored|monitored)\b|\b(is|are) (this|it|you) (being )?(recorded|monitored)\b|"
                          r"\brecord(ing)? (this|the|our|my) (call|conversation|chat)\b", re.I)
# "Are you GDPR compliant?", "what do you do with my data?", "do you sell my details?": what happens to what they tell
# us (the privacy answer, and that they can ask for it to be deleted). Never a deletion request by itself.
_DATA_Q = re.compile(r"\b(gdpr|ccpa|data protection|data privacy|privacy (policy|notice|laws?|rules))\b|"
                     r"\b(what|how)\b.{0,25}\b(my|our|the) (data|details|info|information|number|email)\b.{0,25}"
                     r"\b(used|use|done|stored|kept|shared|sold|go|goes|handled|processed|protected)\b|"
                     r"\bwhat (do|will|would) (you|u|they)\b.{0,12}\bdo with (my|our|the|this) (data|details|info|information|number|email)\b|"
                     r"\b(sell|share|pass on|give away)\b.{0,20}\b(my|our) (data|details|info|information|number|email)\b|"
                     r"\b(is|are|will) (my|our) (data|details|info|information)\b.{0,25}\b(safe|secure|private|confidential|protected|shared|sold)\b",
                     re.I)
# what a caller needs to know about who they've reached, asked several ways at once ("Are you Reyoz or a roofing company?
# What can I ask you about?"): each part answered, in this order
_ASKS = [
    ("who_are_you", re.compile(r"\bwho are (you|u)\b|\bare (you|u) (a|the|an) [\w\s&']{0,30}(company|business|firm|roofer|roofers)\b|"
                               r"\bare (you|u) (the )?(owner|boss|manager|director|founder|staff|an employee)\b|"
                               r"\bwho (do|does) (you|this) (work for|represent)\b|\bwhich (company|business) (is this|are you)\b", re.I)),
    ("maker", re.compile(r"\b(who|which company|what company) (made|built|created|runs|powers|is behind|owns) (you|this)\b|"
                         r"\b(made|built|powered) by\b|\b(what|which) (ai|model|language model|llm|software)\b|\b(large )?language model\b|"
                         r"\b(openai|anthropic|chatgpt|gpt-?\d?|claude|gemini|llama|qwen)\b|\b(model|software) (is )?(being )?used\b|"
                         r"\b(ai|receptionist|chat ?bot) software\b", re.I)),
    ("capabilities", re.compile(r"\bwhat (can|could|should) (i|we) (ask|say)\b|\bwhat can (you|u) (do|help)\b|"
                                r"\bwhat (are you|you'?re) (for|able to do)\b|\bhow (can|do) (you|u) help\b", re.I)),
    ("privacy", _RECORDING_Q),
    ("is_ai", _IS_AI_Q),
]


def is_platform(business_name):
    """Our own business on our own platform (the receptionist on the platform's website): there its name is the
    business, not "who made you"."""
    return bool(config.BRAND_NAME) and config.BRAND_NAME.lower() in str(business_name or "").lower()


def asks_data_rules(text):
    """'Are you GDPR compliant?', 'do you sell my details?': a question about what happens to their details."""
    return bool(_DATA_Q.search(text or ""))


def about_business(text):
    """'What do you offer?', 'where are you based?', 'are you guys insured?': "you" is the business, not the assistant."""
    return bool(_BUSINESS_YOU.search(text or "") or _ABOUT_BUSINESS.search(text or ""))


def match_all(text, business_name=None):
    """-> every identity item a message asks about, when it asks about the assistant at all ([] otherwise). Mentioning
    the platform by name ("are you Reyoz?") is a question about who made it: except to the platform's own
    receptionist, where "what is Reyoz?" and "how much is Reyoz?" are questions about the business."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t or len(t) > 240:
        return []
    items = {i["key"]: i for i in _index()["items"]}
    keys = [k for k, rx in _ASKS if rx.search(t)]
    if config.BRAND_NAME and re.search(rf"\b{re.escape(config.BRAND_NAME)}\b", t, re.I) and "maker" not in keys \
            and not is_platform(business_name):
        keys.insert(1 if keys[:1] == ["who_are_you"] else 0, "maker")
        if "who_are_you" not in keys and re.search(r"\bor\b", t, re.I):     # "are you Reyoz or the roofing company?"
            keys.insert(0, "who_are_you")
    return [items[k] for k in dict.fromkeys(keys) if k in items]

_cache = {"version": None, "items": None, "vecs": None}


# Wording we've since improved. A saved answer still word for word one of these was never customised, so it
# follows the current default; anything the platform admin rewrote is left alone.
RETIRED = {
    "memory": ["I don't remember earlier conversations, but if you leave your details now, the team will have them."],
    "capabilities": ["I can answer questions about {business_name}'s services, prices and areas, take your details "
                     "for a quote, book a visit, or get the team to call you.",
                     "I can answer questions about {business_name}'s services and prices, take your details for a quote, book a "
                     "visit, or get the team to call you."],
    "is_ai": ["I'm an AI, not a person. I'm {me}, and I can answer questions, take your details or get someone from the team to "
              "call you."],
    "availability": ["I'm here 24/7, so you can message or call any time. If you need a person, I can get the team to call you back."],
}


def _same(a, b):
    return re.sub(r"[^a-z0-9{}]", "", str(a).lower()) == re.sub(r"[^a-z0-9{}]", "", str(b).lower())


def _upgrade(item):
    key, now = item.get("key"), next((d for d in DEFAULT_ITEMS if d["key"] == item.get("key")), None)
    if now and any(_same(item.get("answer"), old) for old in RETIRED.get(key, [])):
        return {**item, "answer": now["answer"]}
    return item


def _fresh(item):
    out = {"label": "", "asks": [], "answer": "", "source": "platform", "required": False, "default": "", "hint": "", "choices": [],
           "on": True, "custom": item.get("key") not in DEFAULT_KEYS}
    out.update(item)
    if out.get("key") == "languages":           # saved rules may still list languages the pipeline can't handle
        out["choices"] = list(SUPPORTED_LANGUAGES)
    return out


def policy():
    """-> {"items": [...], "updated_at"}: the saved rules, or the defaults."""
    doc = db.platform_settings.find_one({"_id": "identity"}) or {}
    items = doc.get("items") or DEFAULT_ITEMS
    return {"items": [_fresh(_upgrade(i)) for i in items], "updated_at": doc.get("updated_at")}


def _clean_item(raw, seen):
    key = re.sub(r"[^a-z0-9_]", "", str(raw.get("key") or "").lower())[:40] or "q_" + secrets.token_hex(3)
    if key in seen:
        raise ValueError(f"Two items use the key “{key}”")
    seen.add(key)
    label = re.sub(r"\s+", " ", str(raw.get("label") or "")).strip()[:120]
    answer = re.sub(r"[ \t]+", " ", str(raw.get("answer") or "")).strip()[:MAX_TEXT]
    asks = []
    for a in raw.get("asks") or []:
        a = re.sub(r"\s+", " ", str(a)).strip()[:160]
        if a and a.lower() not in {x.lower() for x in asks}:
            asks.append(a)
    if not label:
        raise ValueError("Every item needs a name")
    if not answer:
        raise ValueError(f"“{label}” needs an answer")
    if not asks:
        raise ValueError(f"“{label}” needs at least one way callers ask it")
    if len(asks) > MAX_ASKS:
        raise ValueError(f"“{label}”: up to {MAX_ASKS} example questions")
    source = raw.get("source") if raw.get("source") in SOURCES else "platform"
    if source == "business" and "{value}" not in answer and "{" + key + "}" not in answer and key != "assistant_name":
        raise ValueError(f"“{label}” is filled in by each business, so its answer needs {{value}} where their answer goes")
    choices = []
    for c in raw.get("choices") or []:
        c = re.sub(r"\s+", " ", str(c)).strip()[:80]
        if c and c not in choices:
            choices.append(c)
    if len(choices) > 30:
        raise ValueError(f"“{label}”: up to 30 choices")
    return {"key": key, "label": label, "asks": asks, "answer": answer, "source": source, "choices": choices if source == "business" else [],
            "required": bool(raw.get("required")) and source == "business",
            "default": str(raw.get("default") or "").strip()[:200], "hint": str(raw.get("hint") or "").strip()[:200],
            "on": raw.get("on", True) is not False, "custom": key not in DEFAULT_KEYS}


def save_policy(items, user_id=None):
    """Validate and store the platform's identity items. Raises ValueError with a plain reason."""
    if not isinstance(items, list) or not items:
        raise ValueError("Add at least one item")
    if len(items) > MAX_ITEMS:
        raise ValueError(f"Up to {MAX_ITEMS} items")
    seen = set()
    clean = [_clean_item(i or {}, seen) for i in items]
    if not any(i["key"] == "is_ai" and i["on"] for i in clean):
        raise ValueError("Keep “Are you a person or an AI?” switched on: callers must always be able to find out they're talking to an AI")
    db.platform_settings.update_one({"_id": "identity"}, {"$set": {"items": clean, "updated_at": db.now(), "updated_by": user_id}},
                                    upsert=True)
    _cache["version"] = None
    return policy()


def reset_policy():
    db.platform_settings.delete_one({"_id": "identity"})
    _cache["version"] = None
    return policy()


# ---------- a business's values ----------

def tenant_values(tenant):
    return ((tenant or {}).get("identity") or {}).get("values") or {}


def business_view(tenant):
    """What the dashboard's Assistant identity screen shows: the items each business fills in, and the
    platform's own answers (read-only) so the owner sees how their assistant will reply."""
    vals, items = tenant_values(tenant), [i for i in policy()["items"] if i["on"]]
    yours = [{"key": i["key"], "label": i["label"], "hint": i["hint"], "required": i["required"], "default": i["default"], "choices": i.get("choices") or [],
              "value": vals.get(i["key"], ""), "example": i["asks"][0], "answer": render(i, tenant)}
             for i in items if i["source"] == "business" and i["key"] != "assistant_name"]
    fixed = [{"key": i["key"], "label": i["label"], "example": i["asks"][0], "answer": render(i, tenant)}
             for i in items if i["source"] == "platform" or i["key"] == "assistant_name"]
    return {"yours": yours, "platform": fixed, "missing": missing(tenant), "assistant_name": assistant_name(tenant)}


def save_values(tenant, values):
    allowed = {i["key"]: i for i in policy()["items"] if i["source"] == "business" and i["key"] != "assistant_name"}
    clean = dict(tenant_values(tenant))
    sets = {}
    for k, v in (values or {}).items():
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        if k == "assistant_name":
            if v and not NAME_RE.fullmatch(v):
                raise ValueError("The assistant's name can only use letters, spaces, apostrophes and hyphens (up to 40)")
            clean[k] = v
            sets["identity.values.assistant_name"] = v
            sets["branding.assistant_name"] = v or None
            continue
        if k not in allowed:
            raise ValueError(f"Unknown item: {k}")
        if v and allowed[k].get("choices") and v not in allowed[k]["choices"]:
            raise ValueError(f"Pick “{allowed[k]['label']}” from the list")
        if len(v) > 200:
            raise ValueError(f"“{allowed[k]['label']}” can be up to 200 characters")
        clean[k] = v
        sets[f"identity.values.{k}"] = v
    if sets:
        sets["identity.updated_at"] = db.now()
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": sets})
    return business_view({**tenant, "identity": {"values": clean}})


def missing(tenant):
    """Required identity items this business hasn't filled in yet. -> [{"key", "label"}]"""
    vals = tenant_values(tenant)
    return [{"key": i["key"], "label": i["label"]} for i in policy()["items"]
            if i["on"] and i["source"] == "business" and i["key"] != "assistant_name" and i["required"] and not (vals.get(i["key"]) or "").strip()]


# ---------- speaking as the assistant ----------

NAME_RE = re.compile(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ .'-]{0,39}")


def assistant_name(tenant):
    """The assistant's name: one value shared by Your assistant › Identity and Branding."""
    item = next((i for i in policy()["items"] if i["key"] == "assistant_name" and i["on"]), None)
    if not item:
        return ""
    vals = tenant_values(tenant)
    if "assistant_name" in vals:
        return (vals.get("assistant_name") or item["default"] or "").strip()
    return (((tenant or {}).get("branding") or {}).get("assistant_name") or item["default"] or "").strip()   # set on Branding before


def set_assistant_name(tenant_id, name):
    """Save the name in both places it's shown. Raises ValueError for a name that isn't a name."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if name and not NAME_RE.fullmatch(name):
        raise ValueError("The assistant's name can only use letters, spaces, apostrophes and hyphens (up to 40)")
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"identity.values.assistant_name": name, "branding.assistant_name": name or None,
                                                        "identity.updated_at": db.now()}})
    return name


def intro(tenant, business_name=None):
    """'Ava, the virtual assistant for Tileford Roofing' / 'the virtual assistant for Tileford Roofing'."""
    name, biz = assistant_name(tenant), business_name or (tenant or {}).get("name")
    role = f"the virtual assistant for {biz}" if biz else "the virtual assistant"
    return f"{name}, {role}" if name else role


def _value(item, tenant):
    if item["source"] != "business":
        return ""
    value = (tenant_values(tenant).get(item["key"]) or item["default"] or "").strip()
    if item["key"] == "languages" and value not in SUPPORTED_LANGUAGES:
        return SUPPORTED_LANGUAGES[0]            # a choice saved before languages were limited to what really works
    return value


# The platform's own wording talks about quotes and visits. A business that isn't a trade (app/business_categories.py)
# gets these instead, unless the platform admin rewrote the answer.
PLAIN_ANSWERS = {
    "who_are_you": "I'm {me}. I answer questions about {business_name} and take your details so the team can get back to you.",
    "capabilities": "I can answer questions about {business_name}, take a message, or get someone from the team to get back to you.",
}


def render(item, tenant, business_name=None, plain=False):
    """The item's answer for this business, with every placeholder filled (blank ones dropped tidily). plain: the
    business isn't a trade, so no quotes or visits in the platform's default wording."""
    biz = business_name or (tenant or {}).get("name") or "the business"
    if plain and item["key"] in PLAIN_ANSWERS:
        default = next((d["answer"] for d in DEFAULT_ITEMS if d["key"] == item["key"]), None)
        if default and _same(item["answer"], default):
            item = {**item, "answer": PLAIN_ANSWERS[item["key"]]}
    by_key = {i["key"]: _value(i, tenant) for i in policy()["items"]}
    vals = {**by_key, "me": intro(tenant, business_name), "assistant_name": assistant_name(tenant), "business_name": biz,
            "platform": config.BRAND_NAME, "value": _value(item, tenant)}
    answer = item["answer"]
    if item["key"] == "maker" and is_platform(biz) and "{platform}" in answer and "{business_name}" in answer:
        answer = "I'm {platform}'s own AI receptionist: the same assistant {platform} sets up for other businesses."
    text = re.sub(r"\{([a-z_]+)\}", lambda m: vals.get(m.group(1), m.group(0)), answer)
    text = re.sub(r"\{[a-z_]+\}", "", text)
    return re.sub(r"\s+([.,!?])", r"\1", re.sub(r"\s{2,}", " ", text)).strip()


def greeting(tenant, text):
    """Put the assistant's name into a greeting: "I'm the virtual assistant" -> "I'm Ava, the virtual assistant"."""
    name = assistant_name(tenant)
    if not name or not text:
        return text
    return re.sub(r"\bI'm the virtual assistant\b", f"I'm {name}, the virtual assistant", text)


def _index():
    """(items, matrix of example-question vectors, owner row per vector), rebuilt when the rules change."""
    pol = policy()
    version = str(pol.get("updated_at"))
    if _cache["version"] != version:
        items = [i for i in pol["items"] if i["on"]]
        asks = [(n, a) for n, i in enumerate(items) for a in i["asks"]]
        vecs = embed.embed([a for _, a in asks]) if asks else None
        _cache.update(version=version, items=items, vecs=(np.array(vecs) if vecs is not None and len(asks) else None),
                      owners=[n for n, _ in asks], asks=[a.lower().rstrip("?!. ") for _, a in asks])
    return _cache


def match(text, vec=None):
    """-> the identity item this message asks about, or None. Questions about the business ('what does your
    company do?', 'are you insured?') are left to the business's knowledge."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if t and _WHAT_IS_THIS.match(t):
        items = _index()["items"]
        hit = next((i for i in items if i["key"] == "who_are_you"), None) or next((i for i in items if i["key"] == "assistant_name"), None)
        if hit:
            return hit
    if t and len(t) <= 160 and _LANG_Q.search(t) and not _LANG_THING.search(t):
        hit = next((i for i in _index()["items"] if i["key"] == "languages"), None)
        if hit:
            return hit
    if t and len(t) <= 160 and (_RECORDING_Q.search(t) or _DATA_Q.search(t)):
        hit = next((i for i in _index()["items"] if i["key"] == "privacy"), None)
        if hit:
            return hit
    if t and len(t) <= 160 and _IS_AI_Q.search(t):
        hit = next((i for i in _index()["items"] if i["key"] == "is_ai"), None)
        if hit:
            return hit
    if not t or len(t) > 160:
        return None
    idx = _index()
    if not idx["items"]:
        return None
    low = t.lower().replace("\u2019", "'").rstrip("?!. ")
    if low in idx["asks"]:          # word for word one of the platform's own example questions ("who's calling?")
        return idx["items"][idx["owners"][idx["asks"].index(low)]]
    if not _TO_ME.search(t) or _BUSINESS_YOU.search(t) or _ABOUT_BUSINESS.search(t):
        return None
    if idx["vecs"] is None:
        return None
    v = np.asarray(vec if vec is not None else embed.embed_one(t))
    sims = idx["vecs"] @ v / (np.linalg.norm(idx["vecs"], axis=1) * (np.linalg.norm(v) or 1))
    best = int(np.argmax(sims))
    need = MATCH_MIN_SHORT if len(low.split()) <= 3 else MATCH_MIN
    return idx["items"][idx["owners"][best]] if sims[best] >= need else None
