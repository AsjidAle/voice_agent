"""Which questions the assistant asks callers, and which facts every business must give it.

Two layers:
- Platform rules (the platform admin, /platform/#/questions), stored in platform_settings {_id: "questions"}:
    caller:    built-in caller question key -> "mandatory" | "optional" | "off"
    knowledge: business profile field key   -> "mandatory" | "optional"
  Mandatory caller questions are always asked and can't be skipped by the business. Mandatory knowledge must be
  filled in before a business can publish, so the assistant never has to guess the basics.
- Each business's choices (dashboard, /dashboard#/answers/questions), stored on the tenant as `questions`:
    caller: {key: {"on": bool, "required": bool}}   for the optional built-in questions
    custom: [{"id", "text", "required", "on"}]       their own questions, asked after the built-in ones

"Required" means the assistant explains why it needs the answer and asks once more before accepting
"don't know"; "skippable" accepts it at once. Emergencies and messages keep their own short fixed sets
(industry pack QUALIFY_SETS), so a leak is never slowed down by optional questions.
"""
import re
import secrets

from app.models import business_categories, db
from app.models.industry import roofing_guttering as pack
from app.models.industry.fields import AREA_FIELDS, DERIVED_FIELDS, PROFILE_FIELDS, field_text

CALLER_STATUSES = ("mandatory", "optional", "off")
KNOWLEDGE_STATUSES = ("mandatory", "optional")

# What a new platform starts with. The lead flow's details, in the order they're asked.
CALLER_DEFAULT = {
    "name": "mandatory", "phone": "mandatory", "postcode": "mandatory", "address": "mandatory", "job": "mandatory",
    "urgency": "optional", "property_type": "optional", "storeys": "optional", "insurance": "optional",
    "preferred_time": "optional", "heard_from": "optional",
}
# Facts the assistant gets asked about most; without them it can only say "the team will call you back".
KNOWLEDGE_MANDATORY = ("business_name", "phone", "office_hours", "services_offered",
                       "free_estimate", "emergency_available")
KNOWLEDGE_DEFAULT = {k: ("mandatory" if k in KNOWLEDGE_MANDATORY else "optional") for k in PROFILE_FIELDS
                     if k not in AREA_FIELDS and k not in DERIVED_FIELDS}       # where they work is for the platform admin only
# Asked by default on chat only: calls are kept short unless the business marks these required.
VOICE_SKIP = ("storeys", "heard_from")

# The built-in questions a business that isn't a roofer is asked about: who they are, how to reach them and what it's
# about (its own questions come after). The rest are about a property and a roof.
GENERAL_CALLER = ("name", "phone", "job", "preferred_time", "heard_from")
GENERAL_TEXT = {"job": "What would you like the team to help you with?",
                "preferred_time": "When's a good time for the team to contact you?"}

MAX_CUSTOM = 10
MAX_TEXT = 200
CUSTOM_PREFIX = "c_"


def policy():
    """-> {"caller": {...}, "knowledge": {...}}: the saved platform rules over the defaults."""
    doc = db.platform_settings.find_one({"_id": "questions"}) or {}
    caller = {k: (doc.get("caller") or {}).get(k, v) for k, v in CALLER_DEFAULT.items()}
    knowledge = {k: (doc.get("knowledge") or {}).get(k, v) for k, v in KNOWLEDGE_DEFAULT.items()}
    return {"caller": caller, "knowledge": knowledge, "updated_at": doc.get("updated_at")}


def save_policy(caller, knowledge, user_id=None):
    """Validate and store the platform rules. -> the new policy. Raises ValueError on bad input."""
    current = policy()
    caller = {**current["caller"], **(caller or {})}
    knowledge = {**current["knowledge"], **(knowledge or {})}
    bad = [k for k in caller if k not in CALLER_DEFAULT] + [k for k in knowledge if k not in PROFILE_FIELDS]
    if bad:
        raise ValueError(f"Unknown questions: {', '.join(bad)}")
    if any(v not in CALLER_STATUSES for v in caller.values()) or any(v not in KNOWLEDGE_STATUSES for v in knowledge.values()):
        raise ValueError("Each question must be mandatory, optional or off (facts: mandatory or optional)")
    for key in ("name", "phone"):
        if caller[key] != "mandatory":
            raise ValueError("Name and phone number must stay mandatory, or the team can't call anyone back")
    db.platform_settings.update_one({"_id": "questions"}, {"$set": {
        "caller": caller, "knowledge": knowledge, "updated_at": db.now(), "updated_by": user_id}}, upsert=True)
    return policy()


def builtin_text(key, region="uk"):
    spec = next(q for q in pack.QUALIFY_FIELDS if q["key"] == key)
    return spec.get(region) or spec["uk"]


# ---------- a business's choices ----------

def tenant_config(tenant):
    q = tenant.get("questions") or {}
    return {"caller": q.get("caller") or {}, "custom": q.get("custom") or []}


def caller_view(tenant):
    """Everything the dashboard's Caller questions screen shows. -> {"builtin": [...], "custom": [...]}."""
    rules, cfg, region = policy()["caller"], tenant_config(tenant), tenant.get("region") or "uk"
    general = not business_categories.is_roofing(tenant)
    builtin = []
    for key, status in rules.items():
        if general and key not in GENERAL_CALLER:
            continue
        mine = cfg["caller"].get(key) or {}
        builtin.append({
            "key": key, "text": (GENERAL_TEXT.get(key) if general else None) or builtin_text(key, region), "policy": status,
            "on": status == "mandatory" or (status == "optional" and mine.get("on", True)),
            "required": status == "mandatory" or bool(mine.get("required")),
            "calls": status == "mandatory" or bool(mine.get("required")) or key not in VOICE_SKIP,
        })
    return {"builtin": builtin, "custom": cfg["custom"], "max_custom": MAX_CUSTOM}


def save_tenant(tenant, caller, custom):
    """Store a business's choices. Mandatory questions can't be switched off or made skippable.
    -> the new caller_view. Raises ValueError on bad input."""
    rules = policy()["caller"]
    out = {}
    for key, v in (caller or {}).items():
        if key not in rules:
            raise ValueError(f"Unknown question: {key}")
        if rules[key] != "optional":
            continue                         # mandatory: always on and required; off: not the business's call
        out[key] = {"on": bool((v or {}).get("on", True)), "required": bool((v or {}).get("required"))}
    if len(custom or []) > MAX_CUSTOM:
        raise ValueError(f"You can add up to {MAX_CUSTOM} of your own questions")
    clean, seen = [], set()
    for c in custom or []:
        text = re.sub(r"\s+", " ", str((c or {}).get("text") or "")).strip()
        if not text:
            continue
        if len(text) > MAX_TEXT:
            raise ValueError(f"Questions can be up to {MAX_TEXT} characters")
        if not text.endswith("?"):
            text += "?"
        cid = str(c.get("id") or "")
        if not re.fullmatch(r"[a-z0-9]{6,16}", cid) or cid in seen:
            cid = secrets.token_hex(4)
        seen.add(cid)
        clean.append({"id": cid, "text": text, "required": bool(c.get("required")), "on": bool(c.get("on", True))})
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"questions": {"caller": out, "custom": clean}}})
    tenant = {**tenant, "questions": {"caller": out, "custom": clean}}
    return caller_view(tenant)


def lead_questions(tenant, voice=False):
    """-> [(key, required)] for taking a lead's details, in order. Custom keys are "c_<id>"."""
    rules, cfg = policy()["caller"], tenant_config(tenant)
    order = pack.QUALIFY_SETS["lead"] + [k for k in rules if k not in pack.QUALIFY_SETS["lead"]]
    general = not business_categories.is_roofing(tenant)
    out = []
    for key in order:
        if general and key not in GENERAL_CALLER:      # no property, postcode or insurance questions outside roofing
            continue
        status = rules.get(key, "off")
        if status == "mandatory":
            out.append((key, True))
        elif status == "optional":
            mine = cfg["caller"].get(key) or {}
            if not mine.get("on", True):
                continue
            required = bool(mine.get("required"))
            if voice and key in VOICE_SKIP and not required:
                continue
            out.append((key, required))
    custom = [(CUSTOM_PREFIX + c["id"], bool(c.get("required"))) for c in cfg["custom"] if c.get("on", True)]
    if custom:   # before the wrap-up questions, so "when suits you" and "how did you hear" stay last
        tail = [i for i, (k, _) in enumerate(out) if k in ("preferred_time", "heard_from")]
        at = tail[0] if tail else len(out)
        out[at:at] = custom
    return out


def custom_text(tenant, key):
    """-> the business's own wording for a custom key, or None."""
    cid = key[len(CUSTOM_PREFIX):] if key.startswith(CUSTOM_PREFIX) else None
    return next((c["text"] for c in tenant_config(tenant)["custom"] if c["id"] == cid), None) if cid else None


def is_required(tenant, key, voice=False):
    return dict(lead_questions(tenant, voice)).get(key, False)


# How a lead's details are named and ordered wherever a person reads them (emails, calendar entries): the same
# names as the Leads page in the dashboard. Kept for the system only, never shown: the number in dialling form.
LEAD_LABELS = {"name": "Name", "phone": "Phone", "email": "Email", "postcode": "Postcode", "address": "Address", "job": "Job",
               "property_type": "Property", "storeys": "Storeys", "insurance": "Insurance claim",
               "preferred_time": "Preferred time", "appointment": "Appointment", "heard_from": "Heard about you",
               "urgency": "Urgency", "phone_as_given": "Phone, as given", "email_as_given": "Email, as given",
               "postcode_as_given": "Postcode, as given"}
_LEAD_HIDDEN = {"phone_e164"}


def lead_labels(tenant, lead):
    """A lead's details as people read them, for notifications: {"Name": "Sam Jones", "Phone": "07700 900123", …} in
    a fixed order (who, how to reach them, where, what, then the rest), each with its proper name ("Name", never
    "name"; "ZIP code" for a US business), a business's own questions under their wording, yes/no for ticks."""
    lead = lead or {}
    us = ((tenant or {}).get("region") or "uk") == "us"
    out = {}

    def label(k):
        if k.startswith(CUSTOM_PREFIX):
            return custom_text(tenant, k) or "Your question"
        text = LEAD_LABELS.get(k) or k.replace("_", " ").strip().capitalize()
        return text.replace("Postcode", "ZIP code") if us else text

    def value(v):
        if isinstance(v, bool):
            return "Yes" if v else "No"
        if isinstance(v, (list, tuple)):
            return ", ".join(str(x) for x in v)
        return v
    for k in [k for k in LEAD_LABELS if k in lead] + [k for k in lead if k not in LEAD_LABELS]:
        if k in _LEAD_HIDDEN or k.startswith("_") or lead[k] in (None, ""):
            continue
        name, n = label(k), 2
        while name in out:                      # two of the business's questions with the same wording
            name, n = f"{label(k)} ({n})", n + 1
        out[name] = value(lead[k])
    return out


def lead_alerts(tenant, fields=None):
    """Where the email about a new lead goes (Dashboard -> Settings): -> the address, or None when the business has
    switched these emails off. Until the business chooses one, the email in its profile."""
    a = (tenant or {}).get("lead_alerts") or {}
    if a.get("email_on") is False:
        return None
    return (a.get("email") or "").strip() or (fields or {}).get("email") or None


# ---------- knowledge ----------

def answered(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return True                          # "No" is an answer
    if isinstance(value, (list, dict, str)):
        return bool(value.strip() if isinstance(value, str) else value)
    return True


def knowledge_status(tenant, fields=None):
    """-> {"policy": {key: status}, "missing": [{"key", "label"}]} for the business's mandatory facts."""
    if fields is None:
        doc = db.profiles.find_one({"_id": tenant["_id"]}) or {}
        fields = {k: (v or {}).get("value") for k, v in (doc.get("fields") or {}).items()}
    rules, region = policy()["knowledge"], tenant.get("region") or "uk"
    missing = [{"key": k, "label": field_text(k, region)[0]} for k, s in rules.items()
               if s == "mandatory" and not answered(fields.get(k))]
    return {"policy": rules, "missing": missing}
