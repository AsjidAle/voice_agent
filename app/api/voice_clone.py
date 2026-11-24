"""Voice cloning (dashboard): the owner records themself reading a script, and the agent speaks in their voice.

Consent and anti-replay: the script holds a consent sentence naming the speaker and the business plus
4 random words, and expires after 15 minutes. The upload is transcribed (Parakeet) and only accepted
when the consent sentence, the random words and most of the paragraph were actually read, so a clip
of someone else (or an old recording) can't be enrolled. Only the speaker themself may enrol; the
consent record and the original recording are kept as evidence until the clone is deleted.
Engine, storage and quality checks: app/voice/clone.py.
"""
import difflib
import hashlib
import random
import re
import threading
import time
import traceback
from datetime import timedelta

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import db, security
from ..auth import tenant_for_admin
from ..brain.bank import profile_fields
from ..voice import audio_cache, clone, stt, tts
from . import voice_settings

def _installed():
    """501 when the converter models weren't built on this server; the dashboard shows "Coming soon"."""
    if not clone.available():
        raise HTTPException(501, "Voice cloning isn't installed on this server")


router = APIRouter(dependencies=[Depends(_installed)])

SCRIPT_TTL = timedelta(minutes=15)
MAX_UPLOAD = 25 * 1024 * 1024  # ~3 min of wav at 48 kHz; opus is far smaller
UPLOADS_PER_HOUR = 5

PARAGRAPH = {
    "uk": ("Hello, and thanks for calling. We look after roofs, gutters, chimneys and flat roofs right across "
           "the area. If you've spotted a leak, a few slipped tiles, or water coming through the ceiling after "
           "heavy rain, don't worry, we can usually get someone out within forty-eight hours. A gutter clean "
           "takes about two hours, and a full survey of a three-bedroom house starts from ninety-five pounds. "
           "We fit new slate and tile roofs, repair lead flashing, replace soffits and fascias, and seal "
           "skylights so they stay dry all winter. Would you like a free quote, or is this an emergency? Just "
           "tell me your name, your phone number and your postcode, and I'll pass the details straight to the "
           "team. Thank you for your patience, we really do appreciate it."),
    "us": ("Hi, and thanks for calling. We take care of roofs, gutters, chimneys and flat roofs all across the "
           "area. If you've noticed a leak, a few missing shingles, or water coming through the ceiling after a "
           "big storm, don't worry, we can usually get someone out within forty-eight hours. A gutter cleaning "
           "takes about two hours, and a full inspection of a three-bedroom house starts at ninety-five "
           "dollars. We install new asphalt and metal roofs, repair flashing, replace soffits and fascia, and "
           "seal skylights so they stay dry all winter. Would you like a free estimate, or is this an "
           "emergency? Just tell me your name, your phone number and your zip code, and I'll pass the details "
           "straight to the team. Thank you for your patience, we really do appreciate it."),
}
CONSENT = "I, {name}, agree that {business} may use a copy of my voice for its virtual assistant."
NAME_PLACEHOLDER = "(say your full name)"
# common, easy to say, no UK/US spelling differences, not close to any word in the paragraphs
WORDS = ["apple", "river", "garden", "pencil", "orange", "window", "rabbit", "yellow", "blanket", "candle",
         "guitar", "mountain", "pepper", "forest", "island", "ladder", "marble", "pocket", "silver", "tiger",
         "violin", "wallet", "castle", "dragon", "jacket", "lemon", "monkey", "parrot", "rocket", "tomato",
         "velvet", "walnut", "zebra", "cookie", "dolphin", "engine", "feather", "magnet", "pillow", "turtle"]

MIN_CONSENT = 0.8   # share of the consent sentence's words heard in order (the name is checked apart)
MIN_WORD = 0.75     # fuzzy ratio for each random word
MIN_OVERLAP = 0.7   # share of the whole script heard


# ---------- matching the reading to the script ----------

_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen " \
        "sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _num_words(n):
    """48 -> "forty eight" (0..9999), so "48 hours" from the STT matches the script's words."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _num_words(n % 100))
    return _num_words(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + _num_words(n % 1000))


def words(text):
    text = re.sub(r"[’']", "", (text or "").lower())
    text = re.sub(r"\d+", lambda m: f" {_num_words(int(m.group()))} " if len(m.group()) <= 4 else m.group(), text)
    return re.findall(r"[a-z0-9]+", text)


def _matched(expected, heard):
    """Words of `expected` found in order in `heard`."""
    sm = difflib.SequenceMatcher(None, expected, heard, autojunk=False)
    return sum(b.size for b in sm.get_matching_blocks())


def _phrase_score(phrase, heard):
    """Best match of a short phrase anywhere in the transcript, 0..1, compared letter by letter so
    split or merged words ("AntiAqua Roofing" heard as "anti-aquaroofing") still count."""
    if not phrase:
        return 1.0
    target, n, best = "".join(phrase), len(phrase), 0.0
    for i in range(0, max(1, len(heard) - n + 3)):
        for k in range(max(1, n - 3), n + 4):
            best = max(best, difflib.SequenceMatcher(None, target, "".join(heard[i: i + k]), autojunk=False).ratio())
    return best


def _fuzzy_in(word, heard, min_ratio=MIN_WORD):
    return any(difflib.SequenceMatcher(None, word, h).ratio() >= min_ratio for h in heard)


def verify_reading(script, transcript, speaker_name):
    """-> (ok, reason, details). Reasons are shown to the owner as-is."""
    heard = words(transcript)
    consent_words = words(CONSENT.format(name="", business=script["business_name"]))
    consent = _phrase_score(consent_words, heard)
    name_parts = [w for w in words(speaker_name) if len(w) > 1]
    name_heard = bool(name_parts) and all(_fuzzy_in(w, heard, 0.6) for w in name_parts)
    missing = [w for w in script["words"] if not _fuzzy_in(w, heard)]
    expected = words(script["paragraph"]) + consent_words + words("Today's words are " + " ".join(script["words"]))
    overlap = _matched(expected, heard) / max(1, len(expected))
    details = {"consent_score": round(consent, 2), "name_heard": name_heard, "missing_words": missing,
               "overlap": round(overlap, 2)}
    if len(heard) < 0.4 * len(expected):
        return False, "We only heard part of the script. Please read the whole thing, start to finish.", details
    if consent < MIN_CONSENT:
        return False, ("We couldn't hear the consent sentence (\"I, your name, agree that...\"). "
                       "Please read it clearly, it's needed before we can copy a voice."), details
    if missing:
        return False, (f"We didn't hear today's words ({', '.join(missing)}). Please read the script "
                       "on screen exactly, including the words at the end."), details
    if overlap < MIN_OVERLAP:
        return False, ("The recording doesn't match the script closely enough. Please read it again, "
                       "word for word, in a quiet room."), details
    return True, None, details


# ---------- views ----------

def _business(tenant):
    fields = profile_fields(tenant["_id"]) or {}
    return fields.get("business_name") or tenant.get("name") or "this business"


def view(doc):
    if not doc:
        return {"status": "none"}
    return {"status": doc["status"], "id": doc["_id"], "speaker_name": doc.get("speaker_name"),
            "created_at": doc["created_at"].isoformat(), "seconds": doc.get("seconds"),
            "message": doc.get("message"), "quality": doc.get("quality") or {"score": None, "notes": []},
            "engine": doc.get("engine")}


def latest(tenant_id):
    return db.voice_clones.find_one({"tenant_id": tenant_id}, sort=[("created_at", -1)])


def ready_clone(tenant_id):
    return db.voice_clones.find_one({"tenant_id": tenant_id, "status": "ready"}, sort=[("created_at", -1)])


# ---------- routes ----------

def _require_enabled():
    from .. import config
    if not config.VOICE_CLONE_ENABLED:
        raise HTTPException(404, "Voice cloning isn't available.")


@router.post("/api/admin/voice/clone/script")
def new_script(body: dict | None = Body(None), tenant=Depends(tenant_for_admin)):
    _require_enabled()
    """Optional body {"speaker_name"} puts the name in the consent sentence; otherwise the speaker says it."""
    if not security.limiter.allow(f"clone-script:{tenant['_id']}", 10):
        raise HTTPException(429, "Too many scripts, please wait a moment.")
    name = " ".join(str((body or {}).get("speaker_name") or "").split())[:80]
    region = tenant.get("region") if tenant.get("region") in PARAGRAPH else "uk"
    business = _business(tenant)
    picked = random.SystemRandom().sample(WORDS, 4)
    consent = CONSENT.format(name=name or NAME_PLACEHOLDER, business=business)
    text = f"{PARAGRAPH[region]}\n\n{consent}\n\nToday's words are: {', '.join(picked[:3])} and {picked[3]}."
    now = db.now()
    doc = {"_id": db.new_id("vs"), "tenant_id": tenant["_id"], "text": text, "paragraph": PARAGRAPH[region],
           "words": picked, "business_name": business, "speaker_name": name or None, "created_at": now,
           "expires_at": now + SCRIPT_TTL, "used_at": None}
    db.voice_scripts.insert_one(doc)
    return {"script_id": doc["_id"], "text": text, "expires_at": doc["expires_at"].isoformat()}


@router.post("/api/admin/voice/clone")
async def upload(request: Request, audio: UploadFile = File(...), script_id: str = Form(...),
                 speaker_name: str = Form(""), consent: str = Form(""), tenant=Depends(tenant_for_admin)):
    _require_enabled()
    tid = tenant["_id"]
    speaker_name = " ".join(speaker_name.split())[:80]
    if consent.strip().lower() != "true":
        raise HTTPException(422, "Please tick the box to confirm this is your own voice and you agree to it being copied.")
    if not speaker_name:
        raise HTTPException(422, "Please enter the name of the person speaking.")
    if not security.limiter.allow(f"clone-upload:{tid}", UPLOADS_PER_HOUR / 60, burst=UPLOADS_PER_HOUR):
        raise HTTPException(429, "That's a lot of recordings in a short time. Please try again in an hour.")
    script = db.voice_scripts.find_one({"_id": script_id, "tenant_id": tid})
    if not script or script.get("used_at"):
        raise HTTPException(422, "That script isn't valid any more. Please start a new recording.")
    if script["expires_at"] < db.now():
        raise HTTPException(422, "That script has expired (they last 15 minutes). Please start a new recording.")
    if script.get("speaker_name") and words(script["speaker_name"]) != words(speaker_name):
        raise HTTPException(422, "The speaker's name doesn't match the name in the script.")
    data = await audio.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That recording is too large. Please keep it under 3 minutes.")
    try:
        sample = await run_in_threadpool(clone.analyse, data, audio.content_type or "")
    except ValueError as e:
        raise HTTPException(422, str(e))
    transcript = await run_in_threadpool(stt.transcribe, data, audio.content_type or "")
    ok, reason, details = verify_reading(script, transcript, speaker_name)
    if not ok:
        security.log_event(tid, "voice_clone_rejected", reason, security.client_ip(request), request.url.path)
        raise HTTPException(422, reason)
    if not db.voice_scripts.find_one_and_update({"_id": script_id, "used_at": None}, {"$set": {"used_at": db.now()}}):
        raise HTTPException(422, "That script was already used. Please start a new recording.")
    now = db.now()
    doc = {"_id": clone.new_id(), "tenant_id": tid, "status": "processing", "speaker_name": speaker_name,
           "created_at": now, "seconds": sample["seconds"], "quality": sample["quality"], "engine": clone.active_engine(),
           "message": "Learning your voice. This takes a minute or two.",
           "consent": {"speaker_name": speaker_name, "script_id": script_id, "script_text": script["text"],
                       "transcript": transcript, "checks": details, "recorded_at": now,
                       "ip": security.client_ip(request), "user_agent": request.headers.get("user-agent", "")[:300],
                       "audio_sha256": hashlib.sha256(data).hexdigest(), "audio_bytes": len(data),
                       "audio_mime": audio.content_type or ""}}
    db.voice_clones.insert_one(doc)
    ref_txt = script.get("paragraph") or script.get("text")
    threading.Thread(target=_enroll, args=(tid, doc["_id"], data, audio.content_type or "", ref_txt),
                     daemon=True, name=f"clone-{doc['_id']}").start()
    return view(doc)


def _enroll(tenant_id, clone_id, data, mime, reference_text=None):
    """Background: build the voice, then swap it in for any older clone."""
    try:
        clone.enroll(tenant_id, data, clone_id=clone_id, mime=mime, region=_region(tenant_id), reference_text=reference_text)
        clone.warm()  # load the converter now so the first preview is quick
    except Exception:
        traceback.print_exc()
        clone.delete(tenant_id, clone_id)
        db.voice_clones.update_one({"_id": clone_id}, {"$set": {
            "status": "failed", "message": "Sorry, we couldn't learn this voice. Please try recording again."}})
        return
    db.voice_clones.update_one({"_id": clone_id}, {"$set": {"status": "ready", "ready_at": db.now(),
                                                           "message": "Your voice is ready."}})
    tenant = db.tenants.find_one({"_id": tenant_id}) or {}
    if (tenant.get("voice") or "").startswith("clone:"):
        # already speaking as the old clone: move to the new one before the old one's files go
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"voice": f"clone:{clone_id}"}})
        audio_cache.record_bank(tenant_id)
    for old in db.voice_clones.find({"tenant_id": tenant_id, "_id": {"$ne": clone_id}}):
        _remove(tenant_id, old["_id"])


def _region(tenant_id):
    return (db.tenants.find_one({"_id": tenant_id}, {"region": 1}) or {}).get("region") or "uk"


def _remove(tenant_id, clone_id):
    """Delete a clone's files, its pre-recorded audio and its doc."""
    clone.delete(tenant_id, clone_id)
    prefix = f"clone:{clone_id}"
    for a in db.answer_bank.find({"tenant_id": tenant_id, "audio": {"$exists": True}}, {"audio": 1}):
        keys = [k for k in (a.get("audio") or {}) if k == prefix or k.startswith(prefix + "~")]
        if keys:
            db.answer_bank.update_one({"_id": a["_id"]}, {"$unset": {f"audio.{k}": "" for k in keys}})
    db.voice_clones.delete_one({"_id": clone_id})


@router.get("/api/admin/voice/clone")
def get_clone(tenant=Depends(tenant_for_admin)):
    from .. import config
    if not config.VOICE_CLONE_ENABLED:
        return {"status": "disabled"}
    return view(latest(tenant["_id"]))


@router.post("/api/admin/voice/clone/preview")
async def preview(tenant=Depends(tenant_for_admin)):
    _require_enabled()
    if not security.limiter.allow(f"preview:{tenant['_id']}", 20):
        raise HTTPException(429, "Too many previews, please wait a moment.")
    doc = ready_clone(tenant["_id"])
    if not doc:
        raise HTTPException(409, "Your voice isn't ready yet.")
    voice = tts.spec(f"clone:{doc['_id']}", tenant.get("voice_speed") or 1.0)
    text = voice_settings.greeting_text(tenant)
    path = tts.media_path(tenant["_id"], voice, text)
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass
    url = await run_in_threadpool(tts.save, tenant["_id"], voice, text)
    ts = int(time.time() * 1000)
    return {"text": text, "url": f"{url}?_t={ts}"}


@router.delete("/api/admin/voice/clone")
def delete_clone(tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    docs = list(db.voice_clones.find({"tenant_id": tid}, {"_id": 1}))
    for d in docs:
        _remove(tid, d["_id"])
    clone.delete_tenant(tid)
    db.voice_scripts.delete_many({"tenant_id": tid})
    job_id = None
    if (tenant.get("voice") or "").startswith("clone:"):
        db.tenants.update_one({"_id": tid}, {"$set": {"voice": tts.DEFAULT_VOICE.get(tenant.get("region"), "bf_emma")}})
        job_id = audio_cache.record_bank(tid)
    return {"status": "none", "deleted": len(docs), "job_id": job_id}
