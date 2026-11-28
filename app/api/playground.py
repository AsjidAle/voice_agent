"""Test playground for the owner: talk to the assistant in test mode and see how each reply was made.

Turns run with dry_run=True, so no leads, bookings, notifications or unanswered questions are saved.
Test conversations live in memory for an hour (they never touch the conversations collection).
"""
import threading
import time

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import config, db
from ..auth import tenant_for_admin
from ..brain import bank
from ..brain.respond import new_conversation, respond
from ..industry.fields import PROFILE_FIELDS
from .widget import greeting_text, quick_replies

router = ApiRouter()

TTL = 3600
MAX_SESSIONS = 500
_sessions = {}            # session_id -> (tenant_id, conversation, last_used)
_lock = threading.Lock()


class TestIn(BaseModel):
    session_id: str | None = Field(None, max_length=40)
    text: str = Field(min_length=1, max_length=2000)
    channel: str = Field("chat", pattern="^(chat|voice)$")


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)


def _session(tenant, session_id, channel):
    now = time.time()
    with _lock:
        for sid in [s for s, (_, _, used) in _sessions.items() if now - used > TTL]:
            del _sessions[sid]
        hit = _sessions.get(session_id or "")
        if hit and hit[0] == tenant["_id"]:
            conv = hit[1]
        else:
            if len(_sessions) >= MAX_SESSIONS:
                del _sessions[min(_sessions, key=lambda s: _sessions[s][2])]
            conv = new_conversation(tenant, channel, "owner-test")
            session_id = db.new_id("pt")
        _sessions[session_id] = (tenant["_id"], conv, now)
    return session_id, conv


def _sources(tenant_id, ids, fields):
    """Chunk ids -> the page and passage; profile keys -> the fact, so the owner sees where a reply came from."""
    out, chunk_ids = [], [i for i in ids if isinstance(i, str) and i not in PROFILE_FIELDS]
    chunks = {c["_id"]: c for c in db.chunks.find({"tenant_id": tenant_id, "_id": {"$in": chunk_ids}},
                                                  {"page_url": 1, "text": 1, "title": 1})}
    for i in ids:
        if i in PROFILE_FIELDS:
            v = fields.get(i)
            out.append({"kind": "fact", "key": i, "label": PROFILE_FIELDS[i][0],
                        "value": ", ".join(map(str, v)) if isinstance(v, list) else (None if v is None else str(v))})
        elif i in chunks:
            c = chunks[i]
            out.append({"kind": "page", "url": c.get("page_url"), "title": c.get("title"), "text": (c.get("text") or "")[:240]})
    return out


@router.get("/api/admin/test/start")
def test_start(tenant=Depends(tenant_for_admin)):
    return {"greeting": greeting_text(tenant), "quick_replies": quick_replies(tenant),
            "voice": config.KOKORO_MODEL.exists(), "published": bool(tenant.get("kb_version"))}


@router.post("/api/admin/test/chat")
def test_chat(body: TestIn, tenant=Depends(tenant_for_admin)):
    session_id, conv = _session(tenant, body.session_id, body.channel)
    started = time.perf_counter()
    reply = respond(tenant, conv, body.text, body.channel, dry_run=True)
    ms = round((time.perf_counter() - started) * 1000)
    answer = None
    if reply.get("answer_id"):
        a = db.answer_bank.find_one({"_id": reply["answer_id"], "tenant_id": tenant["_id"]}, {"questions": 1, "status": 1})
        if a:
            answer = {"id": a["_id"], "question": (a.get("questions") or [""])[0], "status": a.get("status")}
    fields = bank.profile_fields(tenant["_id"])
    return {"session_id": session_id, "ms": ms, "answer": answer,
            "reply": {k: reply.get(k) for k in ("text", "path", "actions")},
            "sources": _sources(tenant["_id"], reply.get("sources") or [], fields)}


@router.post("/api/admin/test/reset")
def test_reset(body: dict, tenant=Depends(tenant_for_admin)):
    with _lock:
        hit = _sessions.get(str(body.get("session_id") or ""))
        if hit and hit[0] == tenant["_id"]:
            del _sessions[body["session_id"]]
    return {"ok": True}


@router.post("/api/admin/test/speak")
async def test_speak(body: SpeakIn, tenant=Depends(tenant_for_admin)):
    """Hear a reply in the assistant's voice (pre-recorded when it exists, otherwise synthesized)."""
    if not config.KOKORO_MODEL.exists():
        raise HTTPException(501, "Voice isn't installed on this server")
    from ..voice.routes import Busy, _audio
    try:
        return {"audio_url": await _audio(tenant, body.text)}
    except Busy:
        raise HTTPException(503, "The voice is busy, try again in a moment")
