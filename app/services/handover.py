"""Hand a conversation over to a person on the team (docs/handover.md).

A handover is opened when the forwarding rules say "forward" or the visitor asks for a human. The owner
is told at once (outbox email + SMS). While it is `waiting` the assistant says one line and then stays
quiet (unless it is taking details, e.g. an emergency); once a team member claims it (`active`) the
assistant never replies in that conversation: visitor messages are only stored for the human. Releasing
or closing it hands the conversation back to the assistant. One open handover per conversation.
"""
import re
from datetime import datetime

from app.utils import config
from app.models import db
from app.services import notify
from app.utils.common import try_import

OPEN = ("waiting", "active")
WAIT_S = 180          # nobody has claimed it after this long: the assistant carries on helping
MAX_TEXT = 2000

WAITING_LINE = "Of course. I'm getting someone from the team for you now. You can keep typing here, or tap Call to ring us."
WAITING_LINE_FLOW = "I've asked someone from the team to join you."
RESUMED_LINE = "Sorry, nobody from the team is free just yet. I'll keep helping in the meantime."
BACK_LINE = "You're back with the virtual assistant. Is there anything else I can help with?"


def has_feature(tenant, feature):
    """Plan check (app/billing/entitlements.py) when billing exists; otherwise every plan has it."""
    fn = getattr(try_import("app.services.billing.entitlements"), "has_feature", None)
    if fn is None:
        return True
    try:
        return bool(fn(tenant, feature))
    except Exception:
        return True  # a billing bug must not stop customers reaching a person


def enabled(tenant):
    return has_feature(tenant, "human_handover")


def open_for(conversation_id):
    return db.handovers.find_one({"conversation_id": conversation_id, "status": {"$in": list(OPEN)}})


def conversation_link(conversation_id):
    return f"{config.PUBLIC_URL.rstrip('/')}/dashboard#/conversations/{conversation_id}"


def _customer(conv):
    lead = (conv.get("state") or {}).get("lead") or {}
    return {"name": lead.get("name"), "phone": lead.get("phone")}


# ---------- lifecycle ----------

def start(tenant, conv, channel, reason, to_number=None, urgent=False, fields=None):
    """Open a handover for this conversation (or return the open one). -> (doc, created: bool)."""
    existing = open_for(conv["_id"])
    if existing:
        return existing, False
    now = db.now()
    doc = {"_id": db.new_id("ho"), "tenant_id": tenant["_id"], "conversation_id": conv["_id"], "channel": channel,
           "status": "waiting", "reason": reason or "", "to_number": to_number, "urgent": bool(urgent),
           "customer": _customer(conv), "created_at": now, "claimed_at": None, "claimed_by": None,
           "claimed_by_name": None, "closed_at": None, "closed_reason": None, "last_customer_at": now,
           "ai_resumed": False, "callback_at": None, "open": True}
    try:
        db.handovers.insert_one(doc)
    except Exception:  # the unique index on open handovers: someone else just opened one
        found = open_for(conv["_id"])
        if found:
            return found, False
        raise
    _notify_owner(tenant, doc, conv, fields)
    return doc, True


def _notify_owner(tenant, ho, conv, fields=None):
    if fields is None:
        from app.services.brain.bank import profile_fields
        fields = profile_fields(tenant["_id"])
    who = " ".join(x for x in (ho["customer"].get("name"), ho["customer"].get("phone")) if x) or "A website visitor"
    said = [m["text"] for m in conv.get("messages") or [] if m.get("role") == "user"]
    link = conversation_link(conv["_id"])
    if ho["urgent"]:
        subject = f"URGENT: {who} needs the team now ({ho['reason'] or 'emergency'})"
    else:
        subject = f"{who} wants to talk to the team"
    body = (f"{subject}\nReason: {ho['reason'] or '-'}\nChannel: {ho['channel']}\n"
            + (f"Last message: {said[-1][:300]}\n" if said else "")
            + f"\nReply now: {link}\n")
    from app.utils import email_template
    page = email_template.handover(fields.get("business_name") or tenant.get("name") or "your business", who,
                                   ho["reason"] or "Asked for a person",
                                   {"voice": "Phone call", "web_call": "Website call"}.get(ho["channel"], "Website chat"),
                                   said[-1][:300] if said else None, link, ho["urgent"])
    notify.send(tenant, "email", fields.get("email"), subject, body, html=page, conversation_id=conv["_id"])
    to = (fields.get("on_call_phone") if ho["urgent"] else None) or fields.get("phone")
    if to:
        notify.send(tenant, "sms", to, subject, f"{subject}. Reply: {link}", conversation_id=conv["_id"])


def _agent_name(tenant, user_id):
    """'Sam' for a team member (first name), None for the legacy dashboard key."""
    if not user_id:
        return None
    u = db.db.users.find_one({"_id": user_id}, {"name": 1, "email": 1}) or {}
    name = (u.get("name") or "").strip().split(" ")[0]
    return name or None


def _set(ho, update, expect=None, unset=None):
    """Atomic status change; -> new doc or None when the handover moved on meanwhile."""
    q = {"_id": ho["_id"]}
    if expect:
        q["status"] = {"$in": list(expect)}
    change = {"$set": update, **({"$unset": {k: "" for k in unset}} if unset else {})}
    return db.handovers.find_one_and_update(q, change, return_document=True)


def claim(tenant, ho, user_id):
    """waiting -> active. Claiming your own again is fine; someone else's is refused (None)."""
    if ho["status"] == "active":
        return ho if ho.get("claimed_by") == user_id else None
    return _set(ho, {"status": "active", "claimed_at": db.now(), "claimed_by": user_id,
                     "claimed_by_name": _agent_name(tenant, user_id)}, expect=("waiting",))


def human_message(tenant, ho, user_id, text):
    """A team member writes to the visitor (claims a waiting handover first). -> (message, ho) or (None, ho)."""
    if ho["status"] == "waiting":
        ho = claim(tenant, ho, user_id) or db.handovers.find_one({"_id": ho["_id"]})
    if not ho or ho["status"] != "active":
        return None, ho
    msg = {"role": "human", "text": text.strip()[:MAX_TEXT], "at": db.now(), "by": user_id,
           "name": ho.get("claimed_by_name")}
    db.conversations.update_one({"_id": ho["conversation_id"]},
                                {"$push": {"messages": msg}, "$set": {"updated_at": msg["at"]}})
    return msg, ho


def end(ho, reason):
    """Release to the assistant ("released"/"visitor") or close ("closed"). -> doc or None if already closed."""
    done = _set(ho, {"status": "closed", "closed_at": db.now(), "closed_reason": reason}, expect=OPEN,
                unset=["open"])
    if done and reason == "released":
        msg = {"role": "agent", "text": BACK_LINE, "path": "released", "at": db.now()}
        db.conversations.update_one({"_id": ho["conversation_id"]},
                                    {"$push": {"messages": msg}, "$set": {"updated_at": msg["at"]}})
    return done


# ---------- the brain's side ----------

def visitor_turn(conv, text):
    """Called by respond() before the assistant answers. -> a quiet Reply when the assistant must not
    reply (handover active, or waiting and not taking details), else None (answer normally;
    `conv["_handover_prefix"]` may hold one line to put first)."""
    ho = open_for(conv["_id"]) if conv.get("_id") else None
    if not ho:
        return None
    db.handovers.update_one({"_id": ho["_id"]}, {"$set": {"last_customer_at": db.now(),
                                                          "customer": _customer(conv)}})
    if ho["status"] == "active":
        return quiet_reply(ho)
    if ho.get("ai_resumed") or (conv.get("state") or {}).get("flow") == "qualify":
        return None
    if (db.now() - ho["created_at"]).total_seconds() >= WAIT_S:
        db.handovers.update_one({"_id": ho["_id"]}, {"$set": {"ai_resumed": True}})
        conv["_handover_prefix"] = RESUMED_LINE
        return None
    return quiet_reply(ho)


def quiet_reply(ho):
    return {"text": "", "path": "handover", "answer_id": None, "sources": [], "actions": [action(ho)],
            "filler": False}


def action(ho):
    """The Reply action telling the widget to show the waiting/active state and start polling."""
    return {"type": "handover", "id": ho["_id"], "status": ho["status"], "number": ho.get("to_number"),
            "since": _iso(ho["created_at"]), "agent": ho.get("claimed_by_name")}


# ---------- views ----------

def _iso(dt):
    return dt.isoformat() if isinstance(dt, datetime) else dt


def parse_after(value):
    """'2026-11-15T10:00:00+00:00' (or ...Z) -> aware datetime, None when missing or unparseable."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace(" ", "+").replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=db.now().tzinfo)


def message_view(m):
    out = {"role": m.get("role"), "text": m.get("text") or "", "at": _iso(m.get("at"))}
    if m.get("path"):
        out["path"] = m["path"]
    if m.get("role") == "human" and m.get("name"):
        out["name"] = m["name"]
    return out


def messages_after(conv, after=None):
    since = parse_after(after) if isinstance(after, str) else after
    msgs = [m for m in conv.get("messages") or [] if m.get("text")]
    if since:
        msgs = [m for m in msgs if isinstance(m.get("at"), datetime) and m["at"] > since]
    return msgs[-200:]


def item(ho, conv=None):
    """Owner-dashboard shape of one handover."""
    conv = conv or db.conversations.find_one({"_id": ho["conversation_id"]}, {"messages": {"$slice": -1}}) or {}
    last = next((m for m in reversed(conv.get("messages") or []) if m.get("text")), None)
    return {"id": ho["_id"], "conversation_id": ho["conversation_id"], "channel": ho.get("channel"),
            "status": ho["status"], "reason": ho.get("reason"), "urgent": bool(ho.get("urgent")),
            "to_number": ho.get("to_number"), "customer": ho.get("customer") or {"name": None, "phone": None},
            "last_message": message_view(last) if last else None, "waiting_since": _iso(ho["created_at"]),
            "claimed_at": _iso(ho.get("claimed_at")), "claimed_by_name": ho.get("claimed_by_name"),
            "closed_at": _iso(ho.get("closed_at")), "closed_reason": ho.get("closed_reason")}


def counts(tenant_id):
    return {s: db.handovers.count_documents({"tenant_id": tenant_id, "status": s}) for s in OPEN}


_PHONE_CLEAN = re.compile(r"[^\d+]")


def dial_number(raw, region="uk"):
    """'01234 567 890' -> '+441234567890' (E.164) for tel: links and Twilio, or None."""
    s = _PHONE_CLEAN.sub("", raw or "")
    if not s:
        return None
    if s.startswith("+"):
        return s if 8 <= len(s) <= 16 else None
    if s.startswith("00"):
        return "+" + s[2:]
    if region == "us":
        d = s[1:] if len(s) == 11 and s[0] == "1" else s
        return "+1" + d if len(d) == 10 else None
    if s.startswith("44") and len(s) in (11, 12):
        return "+" + s
    return "+44" + s[1:] if s.startswith("0") and len(s) in (10, 11) else None
