"""Voice API for the widget: one request per user turn (audio in, reply text + audio url out).

CPU work (STT, TTS) runs in the threadpool behind a semaphore of SLOTS concurrent jobs. When more than
QUEUE_LIMIT turns are already waiting, the caller gets the pre-recorded storm-mode line straight away
instead of queueing (docs/roofing-guttering.md §9).
"""
import os
import threading
import traceback

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool
import anyio

from .. import db, security
from ..auth import tenant_for_widget
from ..brain import hearing
from . import audio_cache, stt, tts

router = APIRouter()

SLOTS = int(os.environ.get("VOICE_SLOTS", str(max(1, (os.cpu_count() or 1) // tts.THREADS))))
QUEUE_LIMIT = int(os.environ.get("VOICE_QUEUE_LIMIT", str(SLOTS * 2)))
MAX_UPLOAD = 5 * 1024 * 1024  # ~5 min of opus; a single turn is far smaller

_slots = anyio.Semaphore(SLOTS)
_pending = 0  # turns holding or waiting for a slot; only touched on the event loop


def _warm():
    """Load both models in the background so the first caller doesn't wait ~4 s."""
    mods = [stt, tts]
    if db.tenants.find_one({"voice": {"$regex": "^clone:"}}, {"_id": 1}):
        from . import clone
        mods.append(clone)  # someone speaks in a cloned voice: load the converter too
    for mod in mods:
        try:
            mod.warm()
        except Exception:
            traceback.print_exc()
    # backfill per-sentence recordings for tenants published before call lines existed (quick when up to date)
    try:
        from ..brain import bank
        for tenant in db.tenants.find({}):
            bank.match(tenant["_id"], "warm up")   # load the answer index now, not on the first caller's question
            n = audio_cache.record_call_lines(tenant)
            if n:
                print(f"[voice] recorded {n} call lines for {tenant['_id']}")
    except Exception:
        traceback.print_exc()


def start_warm():
    """Called from the app's lifespan; VOICE_WARM=0 skips it (e.g. for scripts)."""
    if os.environ.get("VOICE_WARM", "1") == "1":
        threading.Thread(target=_warm, daemon=True, name="voice-warm").start()


class Busy(Exception):
    pass


async def _cpu(fn, *args):
    """Run blocking CPU work in a worker thread, bounded by SLOTS; raise Busy if the queue is full."""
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
    return {"text": text, "path": path, "answer_id": None, "sources": [], "actions": [], "filler": False}


def _conversation(tenant, conversation_id, visitor_id):
    conv = conversation_id and db.conversations.find_one({"_id": conversation_id, "tenant_id": tenant["_id"],
                                                          "visitor_id": visitor_id})
    if conv:
        return conv
    now = db.now()
    conv = {"_id": db.new_id("c"), "tenant_id": tenant["_id"], "channel": "voice", "visitor_id": visitor_id,
            "messages": [], "state": {"flow": None, "lead": {}, "asked": [], "fallbacks": 0, "human_requests": 0},
            "lead_id": None, "outcome": None, "created_at": now, "updated_at": now}
    db.conversations.insert_one(conv)
    return conv


async def _audio(tenant, text, conv=None):
    """Pre-recorded url if this exact text exists in the tenant's voice, else synthesize and save. A reply that
    reads back the customer's own details goes to private, signed storage instead (tts.save_private)."""
    voice = tts.voice_for(tenant)
    lead = ((conv or {}).get("state") or {}).get("lead") or {}
    if conv and tts.is_personal(text, lead):
        return await _cpu(tts.save_private, tenant, conv["_id"], voice, text)
    url = tts.cached_audio(tenant["_id"], text, voice=voice)
    return url or await _cpu(tts.save, tenant["_id"], voice, text)


def _fixed(tenant, name):
    """(text, url|None) for a fixed line, never synthesizing (used when we must answer instantly)."""
    texts = audio_cache.fixed_lines(tenant)[name]
    url = audio_cache.fixed_audio(tenant)[name]
    if url is None:
        audio_cache.ensure_fixed(tenant)
        return texts[0], None
    voice = tts.voice_for(tenant)
    text = next((t for t in texts if tts.url_for(tenant["_id"], voice, t) == url), texts[0])
    return text, url


@router.post("/api/widget/{key}/transcribe/live")
async def transcribe_live(key: str, request: Request, audio: UploadFile = File(...)):
    """The words so far, while the visitor is still recording (sent about once a second). Best effort:
    when the server is busy it returns nothing and the final transcript fills in."""
    tenant = tenant_for_widget(request, key)
    data = await audio.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        return {"transcript": ""}
    try:
        transcript = await _cpu(stt.transcribe, data, audio.content_type or "")
    except (Busy, ValueError):
        transcript = ""
    return {"transcript": hearing.for_tenant(transcript or "", tenant)}


@router.post("/api/widget/{key}/transcribe")
async def transcribe_only(key: str, request: Request, audio: UploadFile = File(...)):
    """A voice *message* in the chat: speech to text only. The widget shows the words straight away as the
    visitor's message, then sends them through /chat like typed text, so the reply comes back as text.
    (Spoken replies belong to calls.) Not counted as a message here: the /chat that follows is."""
    tenant = tenant_for_widget(request, key)
    data = await audio.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        return {"transcript": ""}
    try:
        transcript = await _cpu(stt.transcribe, data, audio.content_type or "")
    except Busy:
        raise HTTPException(503, "We're very busy right now. Please type your message instead.")
    except ValueError:
        transcript = ""
    return {"transcript": hearing.for_tenant(transcript or "", tenant)}   # then sent through /chat as typed text


@router.post("/api/widget/{key}/voice")
async def voice_turn(key: str, request: Request, audio: UploadFile = File(...),
                     conversation_id: str | None = Form(None), visitor_id: str = Form("")):
    tenant = tenant_for_widget(request, key)
    visitor_id = visitor_id.strip()
    if not visitor_id or len(visitor_id) > 100:      # the same rule as a typed message (app/api/widget.py ChatIn)
        raise HTTPException(422, "visitor_id is required.")
    ip = security.client_ip(request)
    security.check_debounce(tenant, "voice", ip, request.url.path)
    security.use_message(tenant, ip, request.url.path)
    data = await audio.read(MAX_UPLOAD + 1)
    conv = await run_in_threadpool(_conversation, tenant, conversation_id, visitor_id)
    out = {"conversation_id": conv["_id"]}
    try:
        transcript = "" if len(data) > MAX_UPLOAD else await _cpu(stt.transcribe, data, audio.content_type or "")
    except Busy:
        text, url = _fixed(tenant, "storm")
        return {**out, "transcript": "", "reply": _reply(text), "audio_url": url, "busy": True}
    except ValueError:
        transcript = ""  # undecodable audio: same as not hearing them
    transcript = hearing.for_tenant(transcript, tenant)
    if not transcript:
        text, url = _fixed(tenant, "repeat")
        return {**out, "transcript": "", "reply": _reply(text), "audio_url": url}

    from ..brain.respond import respond
    try:
        reply = await run_in_threadpool(respond, tenant, conv, transcript, "voice")
    except Exception:
        traceback.print_exc()  # a caller hears the fallback rather than silence
        text, url = _fixed(tenant, "fallback")
        return {**out, "transcript": transcript, "reply": _reply(text), "audio_url": url}
    out.update(transcript=transcript, reply=reply, audio_url=None)
    try:
        if reply.get("text"):
            out["audio_url"] = await _audio(tenant, reply["text"], conv)
    except Busy:
        out["audio_url"] = None  # the text still reaches the widget; it can show it
    if reply.get("filler"):
        out["filler_url"] = audio_cache.fixed_audio(tenant)["filler"]
    return out


@router.get("/api/widget/{key}/audio/{rel:path}", include_in_schema=False)
def private_audio(key: str, rel: str, e: str = "", s: str = ""):
    """A reply that reads back a customer's details (tts.save_private): only with a valid, unexpired signature, and
    only for this business's own files."""
    from fastapi.responses import FileResponse
    tenant = db.tenants.find_one({"public_key": key}, {"_id": 1})
    path = tts.check_private(rel, e, s) if tenant and rel.startswith(tenant["_id"] + "/") else None
    if not path:
        raise HTTPException(404, "Not found")
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})


def start_private_sweeper():
    """Retention: private audio is deleted after tts.PRIVATE_HOURS (checked hourly)."""
    def loop():
        import time
        while True:
            try:
                tts.sweep_private()
                from . import recording
                recording.sweep()           # call recordings past their retention (none when kept forever)
                recording.upload_pending()  # copies to R2 that failed, or made before R2 was set up
            except Exception:
                traceback.print_exc()
            time.sleep(3600)
    threading.Thread(target=loop, name="private-audio-sweep", daemon=True).start()


@router.get("/api/recordings/{tenant_id}/{name}")
def recording_file(tenant_id: str, name: str, exp: str = "", sig: str = ""):
    """A call recording, only with a valid, unexpired signature (app/voice/recording.py link(): made for the business's
    own Calls page, which an <audio> tag can't send the login header to)."""
    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    from . import recording
    path = recording.file_for(f"{tenant_id}/{name}", exp, sig)
    if not path:
        raise HTTPException(404, "This recording link has expired. Open the call again.")
    return FileResponse(path, media_type="audio/ogg", headers={"Cache-Control": "private, no-store"})


@router.get("/api/widget/{key}/greeting")
async def greeting(key: str, request: Request):
    tenant = tenant_for_widget(request, key)
    text = audio_cache.fixed_lines(tenant)["greeting"][0]
    try:
        url = await _audio(tenant, text)
    except Busy:
        url = None
    audio_cache.ensure_fixed(tenant)  # so repeat/storm/filler are ready before they're needed
    # the widget plays the filler itself when a reply is slow, since a reply arrives in one response
    return {"text": text, "audio_url": url, "filler_url": audio_cache.fixed_audio(tenant).get("filler")}
