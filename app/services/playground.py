"""Owner test playground service: in-memory dry-run chat sessions and speech preview."""
import threading
import time

from app.http.controllers.base import ApiError
from app.models import db
from app.models.industry.fields import PROFILE_FIELDS
from app.services import widget as widget_service
from app.services.brain import bank
from app.services.brain.respond import new_conversation, respond
from app.utils import config

TTL = 3600
MAX_SESSIONS = 500
_sessions = {}
_lock = threading.Lock()


def _prune_expired(now):
    expired = [sid for sid, (_, _, used) in _sessions.items() if now - used > TTL]
    for sid in expired:
        del _sessions[sid]


def _get_or_create_session(tenant, session_id, channel):
    now = time.time()
    with _lock:
        _prune_expired(now)
        hit = _sessions.get(session_id or "")
        if hit and hit[0] == tenant["_id"]:
            conv = hit[1]
        else:
            if len(_sessions) >= MAX_SESSIONS:
                oldest = min(_sessions, key=lambda sid: _sessions[sid][2])
                del _sessions[oldest]
            conv = new_conversation(tenant, channel, "owner-test")
            session_id = db.new_id("pt")

        _sessions[session_id] = (tenant["_id"], conv, now)
    return session_id, conv


def _sources(tenant_id, ids, fields):
    """Map chunk ids to page passages and profile keys to business facts."""
    chunk_ids = [i for i in ids if isinstance(i, str) and i not in PROFILE_FIELDS]
    chunks = {
        c["_id"]: c
        for c in db.chunks.find(
            {"tenant_id": tenant_id, "_id": {"$in": chunk_ids}},
            {"page_url": 1, "text": 1, "title": 1},
        )
    }

    out = []
    for item_id in ids:
        if item_id in PROFILE_FIELDS:
            val = fields.get(item_id)
            if isinstance(val, list):
                formatted = ", ".join(map(str, val))
            elif val is None:
                formatted = None
            else:
                formatted = str(val)
            out.append({
                "kind": "fact",
                "key": item_id,
                "label": PROFILE_FIELDS[item_id][0],
                "value": formatted,
            })
        elif item_id in chunks:
            chunk = chunks[item_id]
            out.append({
                "kind": "page",
                "url": chunk.get("page_url"),
                "title": chunk.get("title"),
                "text": (chunk.get("text") or "")[:240],
            })
    return out


def start_view(tenant):
    return {
        "greeting": widget_service.greeting_text(tenant),
        "quick_replies": widget_service.quick_replies(tenant),
        "voice": config.KOKORO_MODEL.exists(),
        "published": bool(tenant.get("kb_version")),
    }


def run_chat(tenant, session_id, text, channel):
    sid, conv = _get_or_create_session(tenant, session_id, channel)
    started = time.perf_counter()
    reply = respond(tenant, conv, text, channel, dry_run=True)
    elapsed_ms = round((time.perf_counter() - started) * 1000)

    answer = None
    if reply.get("answer_id"):
        doc = db.answer_bank.find_one(
            {"_id": reply["answer_id"], "tenant_id": tenant["_id"]},
            {"questions": 1, "status": 1},
        )
        if doc:
            answer = {
                "id": doc["_id"],
                "question": (doc.get("questions") or [""])[0],
                "status": doc.get("status"),
            }

    fields = bank.profile_fields(tenant["_id"])
    return {
        "session_id": sid,
        "ms": elapsed_ms,
        "answer": answer,
        "reply": {k: reply.get(k) for k in ("text", "path", "actions")},
        "sources": _sources(tenant["_id"], reply.get("sources") or [], fields),
    }


def reset_session(tenant, session_id):
    sid = str(session_id or "")
    with _lock:
        hit = _sessions.get(sid)
        if hit and hit[0] == tenant["_id"]:
            del _sessions[sid]
    return {"ok": True}


async def speak_reply(tenant, text):
    if not config.KOKORO_MODEL.exists():
        raise ApiError("Voice isn't installed on this server", 501)

    from app.http.controllers.voice import Busy, _audio

    try:
        return {"audio_url": await _audio(tenant, text)}
    except Busy as exc:
        raise ApiError("The voice is busy, try again in a moment", 503) from exc
