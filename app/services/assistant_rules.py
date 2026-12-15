"""The platform's rules for every assistant, set in the platform admin: its identity (what it says about itself,
app/identity.py), the business-fact topics callers ask about (app/business_facts.py) and which caller questions and
profile facts are required (app/questions.py). Each change is checked by its module, audited, and answered with the
rules as they now are."""
from app.services import business_facts, identity, questions
from app.http.controllers.base import invalid_input
from app.models.industry.fields import field_text
from app.utils.common import audit, out


def _changed(admin, action, target, details, view):
    audit(admin, action, target, details)
    return view()


# ---------- the assistant's identity ----------

def identity_view():
    p = identity.policy()
    return out({**p, "is_default": p["updated_at"] is None, "placeholders": ["{me}", "{assistant_name}", "{business_name}", "{platform}", "{value}"]})


def save_identity(items, admin):
    with invalid_input():
        identity.save_policy(items, admin["_id"])
    return _changed(admin, "identity.update", "identity", {"items": [i.get("key") for i in items or []]}, identity_view)


def reset_identity(admin):
    identity.reset_policy()
    return _changed(admin, "identity.reset", "identity", {}, identity_view)


# ---------- business facts: topics callers ask that no profile field covers ----------

def facts_view():
    p = business_facts.policy()
    return out({**p, "is_default": p["updated_at"] is None, "placeholders": ["{value}"]})


def save_facts(items, admin):
    with invalid_input():
        business_facts.save_policy(items, admin["_id"])
    return _changed(admin, "business_facts.update", "business_facts", {"items": [i.get("key") for i in items or []]}, facts_view)


def reset_facts(admin):
    business_facts.reset_policy()
    return _changed(admin, "business_facts.reset", "business_facts", {}, facts_view)


# ---------- caller questions and required facts ----------

def questions_view():
    p = questions.policy()
    return out({
        "caller": [{"key": k, "text": questions.builtin_text(k), "status": s} for k, s in p["caller"].items()],
        "knowledge": [{"key": k, "label": field_text(k, "uk")[0], "status": s} for k, s in p["knowledge"].items()],
        "locked": ["name", "phone"], "updated_at": p["updated_at"]})


def save_questions(caller, knowledge, admin):
    with invalid_input():
        questions.save_policy(caller, knowledge, admin["_id"])
    return _changed(admin, "questions.update", "questions", {"caller": caller, "knowledge": knowledge}, questions_view)
