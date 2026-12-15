"""Widget voice turn service: STT, TTS caching/synthesis, warming, private audio, and retention sweep."""
import os
import threading
import time
import traceback

import anyio
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from app.models import db
from app.services.brain import hearing
from app.services.voice import audio_cache, recording, stt, tts
from app.utils import security

SLOTS = int(os.environ.get("VOICE_SLOTS", str(max(1, (os.cpu_count() or 1) // tts.THREADS))))
QUEUE_LIMIT = int(os.environ.get("VOICE_QUEUE_LIMIT", str(SLOTS * 2)))
MAX_UPLOAD = 5 * 1024 * 1024

_slots = anyio.Semaphore(SLOTS)
_pending = 0


class Busy(Exception):
    pass


def _warm():
    """Load STT/TTS models and backfill per-sentence recordings in the background."""
    mods = [stt, tts]
    if db.tenants.find_one({"voice": {"$regex": "^clone:"}}, {"_id": 1}):
        from app.services.voice import clone
        mods.append(clone)

    for mod in mods:
        try:
            mod.warm()
        except Exception:
            traceback.print_exc()

    try:
        from app.services.brain import bank

        for tenant in db.tenants.find({}):
            bank.match(tenant["_id"], "warm up")
            count = audio_cache.record_call_lines(tenant)
            if count:
                print(f"[voice] recorded {count} call lines for {tenant['_id']}")
    except Exception:
        traceback.print_exc()


def start_warm():
    """Called from the app's lifespan; VOICE_WARM=0 skips it."""
    if os.environ.get("VOICE_WARM", "1") == "1":
        threading.Thread(target=_warm, daemon=True, name="voice-warm").start()


def start_private_sweeper():
    """Hourly retention sweep for private audio and call recordings."""
    def loop():
        while True:
            try:
                tts.sweep_private()
                recording.sweep()
                recording.upload_pending()
            except Exception:
                traceback.print_exc()
            time.sleep(3600)

    threading.Thread(target=loop, name="private-audio-sweep", daemon=True).start()


async def _cpu(fn, *args):
    """Run blocking CPU work in a worker thread bounded by SLOTS; raise Busy if the queue is full."""
    global _pending
    if _pending >= SLOTS + QUEUE_LIMIT:
        raise Busy

    _pending += 1
    try:
        async with _slots:
            return await run_in_threadpool(fn, *args)
    finally:
        _pending -= 1


def _reply(text, path="fallback"):
    return {
        "text": text,
        "path": path,
        "answer_id": None,
        "sources": [],
        "actions": [],
        "filler": False,
    }


def _conversation(tenant, conversation_id, visitor_id):
    if conversation_id:
        conv = db.conversations.find_one({
            "_id": conversation_id,
            "tenant_id": tenant["_id"],
            "visitor_id": visitor_id,
        })
        if conv:
            return conv

    now = db.now()
    conv = {
        "_id": db.new_id("c"),
        "tenant_id": tenant["_id"],
        "channel": "voice",
        "visitor_id": visitor_id,
        "messages": [],
        "state": {"flow": None, "lead": {}, "asked": [], "fallbacks": 0, "human_requests": 0},
        "lead_id": None,
        "outcome": None,
        "created_at": now,
        "updated_at": now,
    }
    db.conversations.insert_one(conv)
    return conv


async def _audio(tenant, text, conv=None):
    """Return cached audio URL or synthesize and store audio (private when reading back personal details)."""
    voice = tts.voice_for(tenant)
    lead = ((conv or {}).get("state") or {}).get("lead") or {}

    if conv and tts.is_personal(text, lead):
        return await _cpu(tts.save_private, tenant, conv["_id"], voice, text)

    url = tts.cached_audio(tenant["_id"], text, voice=voice)
    if url:
        return url
    return await _cpu(tts.save, tenant["_id"], voice, text)


def _fixed(tenant, name):
    """(text, url|None) for a fixed line without synthesizing."""
    texts = audio_cache.fixed_lines(tenant)[name]
    url = audio_cache.fixed_audio(tenant)[name]
    if url is None:
        audio_cache.ensure_fixed(tenant)
        return texts[0], None

    voice = tts.voice_for(tenant)
    text = next((t for t in texts if tts.url_for(tenant["_id"], voice, t) == url), texts[0])
    return text, url


async def transcribe_live(tenant, audio_file):
    data = await audio_file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        return {"transcript": ""}

    try:
        transcript = await _cpu(stt.transcribe, data, audio_file.content_type or "")
    except (Busy, ValueError):
        transcript = ""

    return {"transcript": hearing.for_tenant(transcript or "", tenant)}


async def transcribe_only(tenant, audio_file):
    data = await audio_file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        return {"transcript": ""}

    try:
        transcript = await _cpu(stt.transcribe, data, audio_file.content_type or "")
    except Busy as exc:
        raise HTTPException(503, "We're very busy right now. Please type your message instead.") from exc
    except ValueError:
        transcript = ""

    return {"transcript": hearing.for_tenant(transcript or "", tenant)}


async def handle_voice_turn(tenant, audio_file, conversation_id, visitor_id_raw, client_ip, path):
    from app.services.brain.respond import respond

    visitor_id = (visitor_id_raw or "").strip()
    if not visitor_id or len(visitor_id) > 100:
        raise HTTPException(422, "visitor_id is required.")

    security.check_debounce(tenant, "voice", client_ip, path)
    security.use_message(tenant, client_ip, path)

    data = await audio_file.read(MAX_UPLOAD + 1)
    conv = await run_in_threadpool(_conversation, tenant, conversation_id, visitor_id)
    out = {"conversation_id": conv["_id"]}

    try:
        if len(data) > MAX_UPLOAD:
            transcript = ""
        else:
            transcript = await _cpu(stt.transcribe, data, audio_file.content_type or "")
    except Busy:
        text, url = _fixed(tenant, "storm")
        return {**out, "transcript": "", "reply": _reply(text), "audio_url": url, "busy": True}
    except ValueError:
        transcript = ""

    transcript = hearing.for_tenant(transcript, tenant)
    if not transcript:
        text, url = _fixed(tenant, "repeat")
        return {**out, "transcript": "", "reply": _reply(text), "audio_url": url}

    try:
        reply = await run_in_threadpool(respond, tenant, conv, transcript, "voice")
    except Exception:
        traceback.print_exc()
        text, url = _fixed(tenant, "fallback")
        return {**out, "transcript": transcript, "reply": _reply(text), "audio_url": url}

    out.update(transcript=transcript, reply=reply, audio_url=None)
    try:
        if reply.get("text"):
            out["audio_url"] = await _audio(tenant, reply["text"], conv)
    except Busy:
        out["audio_url"] = None

    if reply.get("filler"):
        out["filler_url"] = audio_cache.fixed_audio(tenant)["filler"]

    return out


def private_audio_path(key, rel, expires, sig):
    tenant = db.tenants.find_one({"public_key": key}, {"_id": 1})
    valid_rel = bool(tenant and rel.startswith(tenant["_id"] + "/"))
    path = tts.check_private(rel, expires, sig) if valid_rel else None
    if not path:
        raise HTTPException(404, "Not found")
    return path


def recording_file_path(tenant_id, name, exp, sig):
    path = recording.file_for(f"{tenant_id}/{name}", exp, sig)
    if not path:
        raise HTTPException(404, "This recording link has expired. Open the call again.")
    return path


async def greeting_view(tenant):
    text = audio_cache.fixed_lines(tenant)["greeting"][0]
    try:
        url = await _audio(tenant, text)
    except Busy:
        url = None

    audio_cache.ensure_fixed(tenant)
    return {
        "text": text,
        "audio_url": url,
        "filler_url": audio_cache.fixed_audio(tenant).get("filler"),
    }
