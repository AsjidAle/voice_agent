"""What came in: leads (and their pipeline), conversations, calls and the notifications sent about them."""
import logging
import re

from app.models import db
from app.services.voice import recording
from app.http.controllers.base import Forbidden
from app.utils.common import out, owned

log = logging.getLogger(__name__)


def _with_status(lead):
    lead.setdefault("status", "new")
    return lead


LEAD_STATUSES = ("new", "retry", "contacted", "quoted", "won", "lost")   # retry: tried, couldn't reach them


def list_leads(tenant):
    items = [_with_status(lead) for lead in db.leads.find({"tenant_id": tenant["_id"]}).sort("created_at", -1).limit(500)]
    return {"leads": out(items), "statuses": list(LEAD_STATUSES)}


def update_lead(tenant, lead_id, status, note, role, user_id):
    """Move a lead along the pipeline and/or add a note (kept with who-said-when, newest last)."""
    owned(db.leads, lead_id, tenant)
    if status and role == "rep":
        raise Forbidden("Ask a manager or the owner to change a lead's status.")
    change = {}
    if status:
        change["$set"] = {"status": status, "status_at": db.now()}
    if note and note.strip():
        change["$push"] = {"notes": {"text": note.strip(), "at": db.now(), "by": user_id}}
    if change:
        db.leads.update_one({"_id": lead_id}, change)
    return out(_with_status(db.leads.find_one({"_id": lead_id})))


def list_conversations(tenant):
    items = list(db.conversations.find({"tenant_id": tenant["_id"]}).sort("updated_at", -1).limit(300))
    recorded = set(db.db.calls.distinct("conversation_id", {"tenant_id": tenant["_id"], "recordings.0": {"$exists": True},
                                                             "conversation_id": {"$in": [c["_id"] for c in items]}}))
    result = []
    for c in items:
        msgs = c.get("messages") or []
        first_user = next((m["text"] for m in msgs if m.get("role") == "user"), "")
        paths = {}
        for m in msgs:
            if m.get("role") != "user" and m.get("path"):
                paths[m["path"]] = paths.get(m["path"], 0) + 1
        last = msgs[-1] if msgs else {}
        result.append({"_id": c["_id"], "channel": c.get("channel"), "outcome": c.get("outcome"),
                       "lead_id": c.get("lead_id"), "messages": len(msgs), "preview": first_user[:140],
                       "last": {"role": last.get("role"), "text": (last.get("text") or "")[:140]},
                       "turns": sum(1 for m in msgs if m.get("role") == "user"), "paths": paths,
                       "name": ((c.get("state") or {}).get("lead") or {}).get("name"),
                       "privacy_request": (c.get("privacy_request") or {}).get("status") == "open",
                       "recorded": c["_id"] in recorded,
                       "created_at": c.get("created_at"), "updated_at": c.get("updated_at")})
    return {"conversations": out(result)}


def get_conversation(tenant, conversation_id):
    """The conversation, with the recordings of its calls (oldest first) to play back."""
    conv = out(owned(db.conversations, conversation_id, tenant))
    calls = db.db.calls.find({"tenant_id": tenant["_id"], "conversation_id": conversation_id, "recordings.0": {"$exists": True}},
                             {"recordings": 1, "started_at": 1}).sort("started_at", 1)
    conv["recordings"] = out([{"url": recording.link(r["file"]), "seconds": r.get("seconds"), "call_started_at": c.get("started_at")}
                              for c in calls for r in c.get("recordings") or []])
    return conv


def delete_conversation(tenant, conversation_id, user_id):
    """A customer's deletion request (the assistant records one when asked, app/brain/respond.py forget_me): remove the
    conversation and everything kept from it: its leads, handovers, routing events, notification copies, and its
    calls with their recordings. A
    booking keeps its time slot (so it isn't double-booked) but loses the customer's details. Manager or owner."""
    conv = owned(db.conversations, conversation_id, tenant)
    tid = tenant["_id"]
    lead_ids = [d["_id"] for d in db.leads.find({"tenant_id": tid, "conversation_id": conversation_id}, {"_id": 1})]
    if conv.get("lead_id") and conv["lead_id"] not in lead_ids:
        lead_ids.append(conv["lead_id"])
    # the customer's own phone numbers and email addresses (the lead's, the caller's): a notification sent TO one of
    # them, or one filed before copies carried the conversation's id, is found by it
    contacts = set()
    for lead in db.leads.find({"tenant_id": tid, "_id": {"$in": lead_ids}}, {"fields": 1}):
        f = lead.get("fields") or {}
        contacts |= {str(f.get(k)).strip() for k in ("phone", "phone_e164", "email") if f.get(k)}
    for c in db.calls.find({"tenant_id": tid, "conversation_id": conversation_id}, {"caller": 1}):
        if c.get("caller"):
            contacts.add(str(c["caller"]).strip())
    contacts = sorted(x for x in contacts if len(x) >= 6 and x not in ("not given", "not sure"))
    mine = [{"conversation_id": conversation_id}, {"body": {"$regex": re.escape(conversation_id)}}]
    if contacts:
        mine.append({"to": {"$in": contacts}})
    recordings = 0
    try:
        from app.services.voice import recording
        recordings = recording.delete_for_conversation(tid, conversation_id)   # before the calls go: it reads them
    except Exception:
        log.exception("couldn't delete call recordings for %s", conversation_id)
    removed = {
        "leads": db.leads.delete_many({"tenant_id": tid, "_id": {"$in": lead_ids}}).deleted_count,
        "handovers": db.handovers.delete_many({"tenant_id": tid, "conversation_id": conversation_id}).deleted_count,
        "forward_events": db.forward_events.delete_many({"tenant_id": tid, "conversation_id": conversation_id}).deleted_count,
        "notifications": db.outbox.delete_many({"tenant_id": tid, "$or": mine}).deleted_count,
        "recordings": recordings,
        "calls": db.calls.delete_many({"tenant_id": tid, "conversation_id": conversation_id}).deleted_count,   # the caller's number
    }
    db.bookings.update_many({"tenant_id": tid, "$or": [{"conversation_id": conversation_id}, {"lead_id": {"$in": lead_ids}}]},
                            {"$set": {"customer": {}, "lead_id": None, "conversation_id": None, "anonymised_at": db.now()}})
    db.unanswered.update_many({"tenant_id": tid, "conversation_ids": conversation_id}, {"$pull": {"conversation_ids": conversation_id}})
    db.conversations.delete_one({"_id": conversation_id, "tenant_id": tid})
    try:
        from app.services.voice import tts
        tts.delete_private(tid, conversation_id)       # spoken replies that read back their details
    except Exception:
        log.exception("couldn't delete private audio for %s", conversation_id)
    log.info("conversation %s deleted for %s by %s (%s)", conversation_id, tid, user_id, removed)
    return {"ok": True, "deleted": conversation_id, "removed": removed}


def list_calls(tenant):
    """Call log: live browser calls (calls collection) plus their caller, outcome and transcript."""
    calls = list(db.db.calls.find({"tenant_id": tenant["_id"]}).sort("started_at", -1).limit(200))
    convs = {c["_id"]: c for c in db.conversations.find(
        {"_id": {"$in": [c["conversation_id"] for c in calls]}}, {"messages": 1, "lead_id": 1, "outcome": 1, "state": 1})}
    lead_ids = [c.get("lead_id") or (convs.get(c["conversation_id"]) or {}).get("lead_id") for c in calls]
    leads = {l["_id"]: l for l in db.leads.find({"_id": {"$in": [x for x in lead_ids if x]}})}
    result = []
    for c, lead_id in zip(calls, lead_ids):
        conv = convs.get(c["conversation_id"]) or {}
        msgs = (conv.get("messages") or [])[c.get("first_message_index") or 0:]
        lead = leads.get(lead_id) or {}
        fields = lead.get("fields") or (conv.get("state") or {}).get("lead") or {}
        ended = c.get("ended_at")
        duration = c.get("duration_s")
        if duration is None and c.get("started_at"):
            duration = int(((ended or db.now()) - c["started_at"]).total_seconds())
        result.append({
            "_id": c["_id"], "conversation_id": c["conversation_id"], "started_at": c.get("started_at"),
            "ended_at": ended, "live": ended is None, "duration_s": duration, "turns": c.get("turns"),
            "end_reason": c.get("end_reason"), "caller": fields.get("name"), "phone": fields.get("phone"),
            "outcome": "booked" if c.get("booking_id") else "forwarded" if c.get("forwarded")
            else "lead" if lead_id else conv.get("outcome"),
            "summary": lead.get("summary"), "urgency": lead.get("urgency"),
            "first_question": next((m["text"] for m in msgs if m.get("role") == "user"), ""),
            "recordings": [{"url": recording.link(r["file"]), "seconds": r.get("seconds")} for r in c.get("recordings") or []],
            "transcript": [{"role": m.get("role"), "text": m.get("text"), "path": m.get("path"), "at": m.get("at")}
                           for m in msgs[:200]]})
    return {"calls": out(result)}


def list_outbox(tenant):
    # never account mail (sign-up codes, password resets): it can hold a sign-in link (app/notify.py send)
    items = db.outbox.find({"tenant_id": tenant["_id"], "kind": {"$ne": "account"}}).sort("at", -1).limit(100)
    return {"outbox": out(list(items))}
