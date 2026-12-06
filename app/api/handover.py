"""Handover to a person: the owner's live queue and the widget's side of it (app/handover.py).

Owner routes go through tenant_for_admin (any role may work the queue: ROLE_RULES); widget routes keep
the origin + session checks and rate limits of tenant_for_widget and must match the visitor's id.
"""
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import db, handover
from ..auth import tenant_for_admin, tenant_for_widget
from ..brain.bank import profile_fields

router = ApiRouter()


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=handover.MAX_TEXT)


class VisitorIn(BaseModel):
    visitor_id: str = Field(min_length=1, max_length=100)


def _owned(ho_id, tenant):
    ho = db.handovers.find_one({"_id": ho_id, "tenant_id": tenant["_id"]})
    if not ho:
        raise HTTPException(404, "Not found")
    return ho


def _taken(ho, request):
    """Someone else claimed it: only the owner may step in (and so takes it over)."""
    mine = ho.get("claimed_by") == request.state.user_id
    if ho["status"] == "active" and not mine:
        if request.state.role != "owner":
            raise HTTPException(409, f"{ho.get('claimed_by_name') or 'Someone else'} is already handling this chat.")
        return True
    return False


def _closed(ho):
    if ho["status"] == "closed":
        raise HTTPException(409, "This chat has already been handed back.")


# ---------- owner ----------

@router.get("/api/admin/handover")
def list_handovers(status: str | None = None, tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    if status and status not in ("waiting", "active", "closed"):
        raise HTTPException(422, "status must be waiting, active or closed")
    q = {"tenant_id": tid, "status": status or {"$in": list(handover.OPEN)}}
    items = list(db.handovers.find(q).sort("created_at", -1 if status == "closed" else 1).limit(200))
    convs = {c["_id"]: c for c in db.conversations.find({"_id": {"$in": [h["conversation_id"] for h in items]}},
                                                        {"messages": {"$slice": -1}})}
    return {"items": [handover.item(h, convs.get(h["conversation_id"]) or {"messages": []}) for h in items],
            "counts": handover.counts(tid)}


@router.post("/api/admin/handover/{ho_id}/claim")
def claim(ho_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    ho = _owned(ho_id, tenant)
    _closed(ho)
    if _taken(ho, request):
        db.handovers.update_one({"_id": ho_id}, {"$set": {"status": "waiting"}})  # owner takes it over
        ho = {**ho, "status": "waiting"}
    done = handover.claim(tenant, ho, request.state.user_id)
    if not done:
        raise HTTPException(409, "Someone else has just taken this chat.")
    return handover.item(done)


@router.post("/api/admin/handover/{ho_id}/message")
def message(ho_id: str, body: TextIn, request: Request, tenant=Depends(tenant_for_admin)):
    ho = _owned(ho_id, tenant)
    _closed(ho)
    if _taken(ho, request):
        db.handovers.update_one({"_id": ho_id}, {"$set": {"status": "waiting"}})
        ho = {**ho, "status": "waiting"}
    if not body.text.strip():
        raise HTTPException(422, "Please type a message")
    msg, _ = handover.human_message(tenant, ho, request.state.user_id, body.text)
    if not msg:
        raise HTTPException(409, "This chat has already been handed back.")
    return {"message": handover.message_view(msg)}


@router.post("/api/admin/handover/{ho_id}/release")
def release(ho_id: str, tenant=Depends(tenant_for_admin)):
    ho = _owned(ho_id, tenant)
    return handover.item(handover.end(ho, "released") or db.handovers.find_one({"_id": ho_id}))


@router.post("/api/admin/handover/{ho_id}/close")
def close(ho_id: str, tenant=Depends(tenant_for_admin)):
    ho = _owned(ho_id, tenant)
    return handover.item(handover.end(ho, "closed") or db.handovers.find_one({"_id": ho_id}))


@router.get("/api/admin/handover/{ho_id}/messages")
def messages(ho_id: str, after: str | None = None, tenant=Depends(tenant_for_admin)):
    ho = _owned(ho_id, tenant)
    conv = db.conversations.find_one({"_id": ho["conversation_id"], "tenant_id": tenant["_id"]}, {"messages": 1}) or {}
    return {"messages": [handover.message_view(m) for m in handover.messages_after(conv, after)],
            "status": ho["status"]}


# ---------- widget ----------

def _visitor_conv(tenant, conversation_id, visitor_id):
    conv = db.conversations.find_one({"_id": conversation_id, "tenant_id": tenant["_id"], "visitor_id": visitor_id},
                                     {"messages": 1, "state": 1})
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return conv


def _latest(conversation_id):
    return handover.open_for(conversation_id) or db.handovers.find_one(
        {"conversation_id": conversation_id}, sort=[("created_at", -1)])


def _widget_view(tenant, ho):
    if not ho:
        return None
    business = profile_fields(tenant["_id"]).get("business_name") or tenant.get("name")
    agent = ho.get("claimed_by_name")
    return {"id": ho["_id"], "status": ho["status"], "number": ho.get("to_number"),
            "agent": f"{agent} from {business}" if agent and business else agent or (f"{business} team" if business else "The team"),
            "callback": _callback_possible(tenant, ho)}


def _callback_possible(tenant, ho):
    from .. import transfers
    from ..voice import twilio
    return ho["status"] in handover.OPEN and not ho.get("callback_at") and bool(ho.get("to_number")) \
        and bool((ho.get("customer") or {}).get("phone")) and twilio.ready(tenant) and transfers.allowed(tenant)


@router.get("/api/widget/{key}/conversation/{conversation_id}/updates")
def widget_updates(conversation_id: str, visitor_id: str = "", after: str | None = None,
                   tenant=Depends(tenant_for_widget)):
    """Polled by the widget (~2.5 s) only while a handover is waiting or active."""
    conv = _visitor_conv(tenant, conversation_id, visitor_id[:100])
    ho = _latest(conversation_id)
    msgs = [m for m in handover.messages_after(conv, after)
            if m.get("role") == "human" or (m.get("role") == "agent" and m.get("path") == "released")]
    return {"status": ho["status"] if ho else None, "handover": _widget_view(tenant, ho),
            "messages": [handover.message_view(m) for m in msgs], "now": db.now().isoformat()}


@router.post("/api/widget/{key}/conversation/{conversation_id}/release")
def widget_release(conversation_id: str, body: VisitorIn, tenant=Depends(tenant_for_widget)):
    """'Keep chatting with the assistant': the visitor stops waiting for a person."""
    _visitor_conv(tenant, conversation_id, body.visitor_id)
    ho = handover.open_for(conversation_id)
    msg = None
    if ho and handover.end(ho, "visitor"):
        msg = {"role": "agent", "text": "No problem, I'm still here. What can I help with?", "path": "released",
               "at": db.now()}
        db.conversations.update_one({"_id": conversation_id}, {"$push": {"messages": msg},
                                                               "$set": {"updated_at": msg["at"]}})
    return {"status": "closed", "message": handover.message_view(msg) if msg else None}


@router.post("/api/widget/{key}/conversation/{conversation_id}/callback")
def widget_callback(conversation_id: str, body: VisitorIn, tenant=Depends(tenant_for_widget)):
    """'Call me now' (Twilio only): ring the team first, then connect the customer's number from the chat.
    The number is never taken from this request, so the endpoint can't be used to ring strangers."""
    from ..voice import twilio
    conv = _visitor_conv(tenant, conversation_id, body.visitor_id)
    ho = handover.open_for(conversation_id)
    if not ho or not _callback_possible(tenant, ho):
        raise HTTPException(409, "A callback isn't available for this chat.")
    if not db.handovers.find_one_and_update({"_id": ho["_id"], "callback_at": None},
                                            {"$set": {"callback_at": db.now()}}):
        raise HTTPException(409, "We're already calling you.")
    region = tenant.get("region") or "uk"
    customer = handover.dial_number(ho["customer"]["phone"], region)
    if not customer or not twilio.bridge(tenant, conv, ho["to_number"], customer):
        db.handovers.update_one({"_id": ho["_id"]}, {"$set": {"callback_at": None}})
        raise HTTPException(502, "We couldn't start the call. Please tap Call instead.")
    return {"ok": True, "text": "We're calling the team now and will ring you straight after."}
