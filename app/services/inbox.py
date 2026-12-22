"""What came in: leads (and their pipeline), conversations, calls and the notifications sent about them."""
from datetime import datetime, timedelta, timezone
import logging
import math
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException

from app.models import db
from app.models.industry import roofing_guttering as pack
from app.services.voice import recording
from app.http.controllers.base import Forbidden
from app.utils.common import out, owned

log = logging.getLogger(__name__)


def _resolve_tz(tenant, tz: str | None = None):
    name = (tz or "").strip() or tenant.get("timezone") or pack.DEFAULT_TZ.get(tenant.get("region") or "uk", "Europe/London")
    try:
        return ZoneInfo(name), name
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone.utc, "UTC"


def _parse_iso_date(raw: str, label: str):
    s = (raw or "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(400, f"Invalid {label}: expected YYYY-MM-DD.")


def _date_bounds(tenant, date_from: str | None = None, date_to: str | None = None, tz: str | None = None):
    if not date_from and not date_to:
        return None
    d_from = _parse_iso_date(date_from, "start date") if date_from else None
    d_to = _parse_iso_date(date_to, "end date") if date_to else None
    if d_from and d_to and d_from > d_to:
        raise HTTPException(400, "Start date must be on or before end date.")
    zone, _ = _resolve_tz(tenant, tz)
    bounds = {}
    if d_from:
        bounds["$gte"] = datetime(d_from.year, d_from.month, d_from.day, 0, 0, 0, tzinfo=zone).astimezone(timezone.utc)
    if d_to:
        next_day = d_to + timedelta(days=1)
        bounds["$lt"] = datetime(next_day.year, next_day.month, next_day.day, 0, 0, 0, tzinfo=zone).astimezone(timezone.utc)
    return bounds


def _with_status(lead):
    lead.setdefault("status", "new")
    return lead


LEAD_STATUSES = ("new", "retry", "contacted", "quoted", "won", "lost")   # retry: tried, couldn't reach them


def list_leads(tenant, date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = 500, offset: int = 0):
    q = {"tenant_id": tenant["_id"]}
    bounds = _date_bounds(tenant, date_from, date_to, tz)
    if bounds:
        q["created_at"] = bounds
    total = db.leads.count_documents(q)
    items = [_with_status(lead) for lead in db.leads.find(q).sort([("created_at", -1), ("_id", -1)]).skip(offset).limit(limit)]

    by_status = {s: 0 for s in LEAD_STATUSES}
    for row in db.leads.aggregate([{"$match": q}, {"$group": {"_id": {"$ifNull": ["$status", "new"]}, "n": {"$sum": 1}}}]):
        st = row["_id"] if row["_id"] in by_status else "new"
        by_status[st] = by_status.get(st, 0) + row["n"]
    emergencies = db.leads.count_documents({**q, "urgency": "emergency", "status": {"$in": ["new", "retry", None]}})
    week_ago = db.now() - timedelta(days=7)
    week_q = dict(q)
    if bounds:
        g = bounds.get("$gte")
        week_bounds = dict(bounds)
        week_bounds["$gte"] = max(g, week_ago) if g else week_ago
        week_q["created_at"] = week_bounds
    else:
        week_q["created_at"] = {"$gte": week_ago}
    this_week = db.leads.count_documents(week_q)

    return {
        "leads": out(items),
        "statuses": list(LEAD_STATUSES),
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
        "counts": {
            "total": total,
            "by_status": by_status,
            "new": by_status["new"],
            "won": by_status["won"],
            "emergencies": emergencies,
            "this_week": this_week,
        },
    }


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


def list_conversations(tenant, sort_by="all", q=""):
    # Compute/filter/sort before the inbox limit: old waiting chats must not be
    # excluded simply because 300 other conversations were recently updated.
    match = {"tenant_id": tenant["_id"]}
    if q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        match["$or"] = [{"state.lead.name": pattern}, {"messages.text": pattern}]
    def role_times(role):
        return {"$map": {"input": {"$filter": {"input": {"$ifNull": ["$messages", []]},
                 "as": "m", "cond": {"$eq": ["$$m.role", role]}}}, "as": "m", "in": "$$m.at"}}
    stages = [
        {"$match": match},
        {"$lookup": {"from": "handovers", "let": {"cid": "$_id"}, "pipeline": [
            {"$match": {"tenant_id": tenant["_id"], "status": {"$in": ["waiting", "active"]},
                         "$expr": {"$eq": ["$conversation_id", "$$cid"]}}},
            {"$sort": {"created_at": -1, "_id": 1}}, {"$limit": 1},
            {"$project": {"status": 1, "created_at": 1}}], "as": "_handover"}},
        {"$set": {"last_business_response_at": {"$max": role_times("human")},
                   "_user_times": role_times("user"),
                   "_handover": {"$arrayElemAt": ["$_handover", 0]},
                   "activity_at": {"$ifNull": ["$updated_at", "$created_at"]}}},
        {"$set": {"_unanswered_at": {"$min": {"$filter": {"input": "$_user_times", "as": "at",
                    "cond": {"$gt": ["$$at", {"$ifNull": ["$last_business_response_at", datetime.min.replace(tzinfo=timezone.utc)]}]}}}}}},
        {"$set": {"needs_response": {"$and": [
            {"$in": ["$_handover.status", ["waiting", "active"]]},
            {"$or": [{"$ne": ["$_unanswered_at", None]},
                      {"$gt": ["$_handover.created_at", {"$ifNull": ["$last_business_response_at", datetime.min.replace(tzinfo=timezone.utc)]}]}]}]}}},
        {"$set": {"waiting_since": {"$cond": ["$needs_response",
            {"$max": ["$_handover.created_at", "$_unanswered_at"]}, None]}}},
        {"$match": {"$or": [{"messages.role": "user"}, {"_handover.status": {"$in": ["waiting", "active"]}}]}}
    ]
    response_filter = {"$match": {"needs_response": True}}
    waiting = next(db.conversations.aggregate([*stages, response_filter, {"$count": "total"}]), {})
    if sort_by in ("needs_response", "longest_waiting"):
        stages.append(response_filter)
    if sort_by == "recently_responded":
        stages.append({"$match": {"last_business_response_at": {"$ne": None}}})
    order = {"waiting_since": 1} if sort_by == "longest_waiting" else (
        {"last_business_response_at": -1} if sort_by == "recently_responded" else {"activity_at": 1 if sort_by == "oldest" else -1})
    stages.extend([{"$sort": {**order, "_id": 1}}, {"$limit": 300}])
    items = list(db.conversations.aggregate(stages, allowDiskUse=True))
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
                       "created_at": c.get("created_at"), "updated_at": c.get("updated_at"),
                       "activity_at": c.get("activity_at"), "needs_response": c.get("needs_response", False),
                       "waiting_since": c.get("waiting_since"),
                       "last_business_response_at": c.get("last_business_response_at")})
    return {"conversations": out(result), "needs_response_count": waiting.get("total", 0)}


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


def list_calls(tenant, date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = 200, offset: int = 0, before_at: str | None = None, before_id: str | None = None):
    """Call log: live browser calls (calls collection) plus their caller, outcome and transcript."""
    q = {"tenant_id": tenant["_id"]}
    bounds = _date_bounds(tenant, date_from, date_to, tz)
    if bounds:
        q["started_at"] = bounds
    total = db.db.calls.count_documents(q)
    page_query = dict(q)
    if before_at or before_id:
        if not before_at or not before_id:
            raise HTTPException(400, "Both cursor fields are required.")
        if before_at == "null":
            page_query["started_at"] = None
            page_query["_id"] = {"$lt": before_id}
        else:
            try:
                cursor_time = datetime.fromisoformat(before_at.replace("Z", "+00:00"))
                if cursor_time.tzinfo is None:
                    raise ValueError("Cursor time needs a timezone")
            except ValueError:
                raise HTTPException(400, "Invalid call cursor.")
            page_query["$or"] = [
                {"started_at": {"$lt": cursor_time}},
                {"started_at": cursor_time, "_id": {"$lt": before_id}},
                {"started_at": None},
            ]
    page = list(db.db.calls.find(page_query).sort([("started_at", -1), ("_id", -1)]).skip(offset).limit(limit + 1))
    has_more = len(page) > limit
    calls = page[:limit]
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

    all_meta = list(db.db.calls.find(q, {"conversation_id": 1, "started_at": 1, "ended_at": 1, "duration_s": 1,
                                         "booking_id": 1, "forwarded": 1, "lead_id": 1}))
    conv_ids = [c["conversation_id"] for c in all_meta if not c.get("booking_id") and not c.get("forwarded") and not c.get("lead_id")]
    meta_convs = {c["_id"]: c for c in db.conversations.find({"_id": {"$in": conv_ids}}, {"lead_id": 1, "outcome": 1})} if conv_ids else {}
    by_outcome = {"booked": 0, "lead": 0, "forwarded": 0, "other": 0}
    live_count = 0
    ended_count = 0
    talk_seconds = 0
    for c in all_meta:
        ended = c.get("ended_at")
        if ended is None:
            live_count += 1
        else:
            ended_count += 1
        dur = c.get("duration_s")
        if dur is None and c.get("started_at"):
            dur = int(((ended or db.now()) - c["started_at"]).total_seconds())
        talk_seconds += max(0, dur or 0)
        mc = meta_convs.get(c["conversation_id"]) or {}
        oc = "booked" if c.get("booking_id") else "forwarded" if c.get("forwarded") else "lead" if (c.get("lead_id") or mc.get("lead_id")) else mc.get("outcome")
        if oc in ("booked", "lead", "forwarded"):
            by_outcome[oc] += 1
        else:
            by_outcome["other"] += 1

    return {
        "calls": out(result),
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": has_more,
        "next_cursor": {"before_at": calls[-1]["started_at"].isoformat() if calls[-1].get("started_at") else "null",
                        "before_id": calls[-1]["_id"]} if has_more and calls else None,
        "counts": {
            "total": total,
            "live": live_count,
            "ended": ended_count,
            "talk_seconds": talk_seconds,
            "by_outcome": by_outcome,
            "leads_from_calls": by_outcome["lead"] + by_outcome["booked"],
            "booked": by_outcome["booked"],
        },
    }


def list_outbox(tenant, page: int = 1, page_size: int = 10):
    # never account mail (sign-up codes, password resets): it can hold a sign-in link (app/notify.py send)
    q = {"tenant_id": tenant["_id"], "kind": {"$ne": "account"}}
    total = db.outbox.count_documents(q)
    total_pages = max(1, math.ceil(total / page_size)) if total else 0
    skip = (page - 1) * page_size
    items = list(db.outbox.find(q).sort([("at", -1), ("_id", -1)]).skip(skip).limit(page_size))
    return {
        "outbox": out(items),
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
    }
