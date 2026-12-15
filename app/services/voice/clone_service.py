"""Voice cloning dashboard service: script generation, consent verification, enrollment, preview, and deletion."""
import difflib
import hashlib
import random
import re
import threading
import time
import traceback
from datetime import timedelta

from starlette.concurrency import run_in_threadpool

from app.http.controllers.base import ApiError, invalid_input
from app.models import db
from app.services.brain.bank import profile_fields
from app.services.voice import audio_cache, clone, settings as voice_settings_service, stt, tts
from app.utils import config, security

SCRIPT_TTL = timedelta(minutes=15)
MAX_UPLOAD = 25 * 1024 * 1024
UPLOADS_PER_HOUR = 5

PARAGRAPH = {
    "uk": (
        "Hello, and thanks for calling. We look after roofs, gutters, chimneys and flat roofs right across "
        "the area. If you've spotted a leak, a few slipped tiles, or water coming through the ceiling after "
        "heavy rain, don't worry, we can usually get someone out within forty-eight hours. A gutter clean "
        "takes about two hours, and a full survey of a three-bedroom house starts from ninety-five pounds. "
        "We fit new slate and tile roofs, repair lead flashing, replace soffits and fascias, and seal "
        "skylights so they stay dry all winter. Would you like a free quote, or is this an emergency? Just "
        "tell me your name, your phone number and your postcode, and I'll pass the details straight to the "
        "team. Thank you for your patience, we really do appreciate it."
    ),
    "us": (
        "Hi, and thanks for calling. We take care of roofs, gutters, chimneys and flat roofs all across the "
        "area. If you've noticed a leak, a few missing shingles, or water coming through the ceiling after a "
        "big storm, don't worry, we can usually get someone out within forty-eight hours. A gutter cleaning "
        "takes about two hours, and a full inspection of a three-bedroom house starts at ninety-five "
        "dollars. We install new asphalt and metal roofs, repair flashing, replace soffits and fascia, and "
        "seal skylights so they stay dry all winter. Would you like a free estimate, or is this an "
        "emergency? Just tell me your name, your phone number and your zip code, and I'll pass the details "
        "straight to the team. Thank you for your patience, we really do appreciate it."
    ),
}
CONSENT = "I, {name}, agree that {business} may use a copy of my voice for its virtual assistant."
NAME_PLACEHOLDER = "(say your full name)"

WORDS = [
    "apple", "river", "garden", "pencil", "orange", "window", "rabbit", "yellow",
    "blanket", "candle", "guitar", "mountain", "pepper", "forest", "island", "ladder",
    "marble", "pocket", "silver", "tiger", "violin", "wallet", "castle", "dragon",
    "jacket", "lemon", "monkey", "parrot", "rocket", "tomato", "velvet", "walnut",
    "zebra", "cookie", "dolphin", "engine", "feather", "magnet", "pillow", "turtle",
]

MIN_CONSENT = 0.8
MIN_WORD = 0.75
MIN_OVERLAP = 0.7

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen"
).split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _require_enabled():
    if not config.VOICE_CLONE_ENABLED:
        raise ApiError("Voice cloning isn't available.", 404)


def _num_words(n):
    """48 -> 'forty eight' (0..9999) so STT digits match the script words."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        tail = "" if n % 10 == 0 else " " + _ONES[n % 10]
        return _TENS[n // 10] + tail
    if n < 1000:
        tail = "" if n % 100 == 0 else " " + _num_words(n % 100)
        return _ONES[n // 100] + " hundred" + tail
    tail = "" if n % 1000 == 0 else " " + _num_words(n % 1000)
    return _num_words(n // 1000) + " thousand" + tail


def words(text):
    cleaned = re.sub(r"[’']", "", (text or "").lower())
    expanded = re.sub(
        r"\d+",
        lambda m: f" {_num_words(int(m.group()))} " if len(m.group()) <= 4 else m.group(),
        cleaned,
    )
    return re.findall(r"[a-z0-9]+", expanded)


def _matched(expected, heard):
    sm = difflib.SequenceMatcher(None, expected, heard, autojunk=False)
    return sum(block.size for block in sm.get_matching_blocks())


def _phrase_score(phrase, heard):
    if not phrase:
        return 1.0
    target = "".join(phrase)
    n = len(phrase)
    best = 0.0
    for i in range(0, max(1, len(heard) - n + 3)):
        for k in range(max(1, n - 3), n + 4):
            ratio = difflib.SequenceMatcher(None, target, "".join(heard[i:i + k]), autojunk=False).ratio()
            best = max(best, ratio)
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
    expected = (
        words(script["paragraph"])
        + consent_words
        + words("Today's words are " + " ".join(script["words"]))
    )
    overlap = _matched(expected, heard) / max(1, len(expected))
    details = {
        "consent_score": round(consent, 2),
        "name_heard": name_heard,
        "missing_words": missing,
        "overlap": round(overlap, 2),
    }

    if len(heard) < 0.4 * len(expected):
        return False, "We only heard part of the script. Please read the whole thing, start to finish.", details
    if consent < MIN_CONSENT:
        return False, (
            'We couldn\'t hear the consent sentence ("I, your name, agree that..."). '
            "Please read it clearly, it's needed before we can copy a voice."
        ), details
    if missing:
        return False, (
            f"We didn't hear today's words ({', '.join(missing)}). Please read the script "
            "on screen exactly, including the words at the end."
        ), details
    if overlap < MIN_OVERLAP:
        return False, (
            "The recording doesn't match the script closely enough. Please read it again, "
            "word for word, in a quiet room."
        ), details
    return True, None, details


def _business_name(tenant):
    fields = profile_fields(tenant["_id"]) or {}
    return fields.get("business_name") or tenant.get("name") or "this business"


def view(doc):
    if not doc:
        return {"status": "none"}
    return {
        "status": doc["status"],
        "id": doc["_id"],
        "speaker_name": doc.get("speaker_name"),
        "created_at": doc["created_at"].isoformat(),
        "seconds": doc.get("seconds"),
        "message": doc.get("message"),
        "quality": doc.get("quality") or {"score": None, "notes": []},
        "engine": doc.get("engine"),
    }


def latest(tenant_id):
    return db.voice_clones.find_one({"tenant_id": tenant_id}, sort=[("created_at", -1)])


def ready_clone(tenant_id):
    return db.voice_clones.find_one({"tenant_id": tenant_id, "status": "ready"}, sort=[("created_at", -1)])


def create_script(tenant, speaker_name_raw):
    _require_enabled()
    if not security.limiter.allow(f"clone-script:{tenant['_id']}", 10):
        raise ApiError("Too many scripts, please wait a moment.", 429)

    name = " ".join(str(speaker_name_raw or "").split())[:80]
    region = tenant.get("region") if tenant.get("region") in PARAGRAPH else "uk"
    business = _business_name(tenant)
    picked = random.SystemRandom().sample(WORDS, 4)
    consent = CONSENT.format(name=name or NAME_PLACEHOLDER, business=business)
    text = f"{PARAGRAPH[region]}\n\n{consent}\n\nToday's words are: {', '.join(picked[:3])} and {picked[3]}."

    now = db.now()
    doc = {
        "_id": db.new_id("vs"),
        "tenant_id": tenant["_id"],
        "text": text,
        "paragraph": PARAGRAPH[region],
        "words": picked,
        "business_name": business,
        "speaker_name": name or None,
        "created_at": now,
        "expires_at": now + SCRIPT_TTL,
        "used_at": None,
    }
    db.voice_scripts.insert_one(doc)
    return {"script_id": doc["_id"], "text": text, "expires_at": doc["expires_at"].isoformat()}


def _validate_upload_request(tenant_id, script_id, speaker_name, consent):
    if consent.strip().lower() != "true":
        raise ApiError(
            "Please tick the box to confirm this is your own voice and you agree to it being copied.",
            422,
        )
    if not speaker_name:
        raise ApiError("Please enter the name of the person speaking.", 422)
    if not security.limiter.allow(f"clone-upload:{tenant_id}", UPLOADS_PER_HOUR / 60, burst=UPLOADS_PER_HOUR):
        raise ApiError("That's a lot of recordings in a short time. Please try again in an hour.", 429)

    script = db.voice_scripts.find_one({"_id": script_id, "tenant_id": tenant_id})
    if not script or script.get("used_at"):
        raise ApiError("That script isn't valid any more. Please start a new recording.", 422)
    if script["expires_at"] < db.now():
        raise ApiError("That script has expired (they last 15 minutes). Please start a new recording.", 422)
    if script.get("speaker_name") and words(script["speaker_name"]) != words(speaker_name):
        raise ApiError("The speaker's name doesn't match the name in the script.", 422)
    return script


async def upload_recording(tenant, audio_file, script_id, speaker_name_raw, consent, client_ip, path, user_agent):
    _require_enabled()
    tid = tenant["_id"]
    speaker_name = " ".join((speaker_name_raw or "").split())[:80]
    script = _validate_upload_request(tid, script_id, speaker_name, consent)

    data = await audio_file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise ApiError("That recording is too large. Please keep it under 3 minutes.", 413)

    content_type = audio_file.content_type or ""
    with invalid_input():
        sample = await run_in_threadpool(clone.analyse, data, content_type)

    transcript = await run_in_threadpool(stt.transcribe, data, content_type)
    ok, reason, details = verify_reading(script, transcript, speaker_name)
    if not ok:
        security.log_event(tid, "voice_clone_rejected", reason, client_ip, path)
        raise ApiError(reason, 422)

    claimed = db.voice_scripts.find_one_and_update(
        {"_id": script_id, "used_at": None},
        {"$set": {"used_at": db.now()}},
    )
    if not claimed:
        raise ApiError("That script was already used. Please start a new recording.", 422)

    now = db.now()
    doc = {
        "_id": clone.new_id(),
        "tenant_id": tid,
        "status": "processing",
        "speaker_name": speaker_name,
        "created_at": now,
        "seconds": sample["seconds"],
        "quality": sample["quality"],
        "engine": clone.active_engine(),
        "message": "Learning your voice. This takes a minute or two.",
        "consent": {
            "speaker_name": speaker_name,
            "script_id": script_id,
            "script_text": script["text"],
            "transcript": transcript,
            "checks": details,
            "recorded_at": now,
            "ip": client_ip,
            "user_agent": (user_agent or "")[:300],
            "audio_sha256": hashlib.sha256(data).hexdigest(),
            "audio_bytes": len(data),
            "audio_mime": content_type,
        },
    }
    db.voice_clones.insert_one(doc)

    ref_text = script.get("paragraph") or script.get("text")
    threading.Thread(
        target=_enroll,
        args=(tid, doc["_id"], data, content_type, ref_text),
        daemon=True,
        name=f"clone-{doc['_id']}",
    ).start()
    return view(doc)


def _region(tenant_id):
    return (db.tenants.find_one({"_id": tenant_id}, {"region": 1}) or {}).get("region") or "uk"


def _remove(tenant_id, clone_id):
    clone.delete(tenant_id, clone_id)
    prefix = f"clone:{clone_id}"
    for ans in db.answer_bank.find({"tenant_id": tenant_id, "audio": {"$exists": True}}, {"audio": 1}):
        keys = [k for k in (ans.get("audio") or {}) if k == prefix or k.startswith(prefix + "~")]
        if keys:
            db.answer_bank.update_one(
                {"_id": ans["_id"]},
                {"$unset": {f"audio.{k}": "" for k in keys}},
            )
    db.voice_clones.delete_one({"_id": clone_id})


def _enroll(tenant_id, clone_id, data, mime, reference_text=None):
    try:
        clone.enroll(
            tenant_id,
            data,
            clone_id=clone_id,
            mime=mime,
            region=_region(tenant_id),
            reference_text=reference_text,
        )
        clone.warm()
    except Exception:
        traceback.print_exc()
        clone.delete(tenant_id, clone_id)
        db.voice_clones.update_one(
            {"_id": clone_id},
            {"$set": {"status": "failed", "message": "Sorry, we couldn't learn this voice. Please try recording again."}},
        )
        return

    db.voice_clones.update_one(
        {"_id": clone_id},
        {"$set": {"status": "ready", "ready_at": db.now(), "message": "Your voice is ready."}},
    )
    tenant = db.tenants.find_one({"_id": tenant_id}) or {}
    if (tenant.get("voice") or "").startswith("clone:"):
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"voice": f"clone:{clone_id}"}})
        audio_cache.record_bank(tenant_id)

    for old in db.voice_clones.find({"tenant_id": tenant_id, "_id": {"$ne": clone_id}}):
        _remove(tenant_id, old["_id"])


def get_clone_status(tenant):
    if not config.VOICE_CLONE_ENABLED:
        return {"status": "disabled"}
    return view(latest(tenant["_id"]))


async def preview_clone(tenant):
    _require_enabled()
    if not security.limiter.allow(f"preview:{tenant['_id']}", 20):
        raise ApiError("Too many previews, please wait a moment.", 429)

    doc = ready_clone(tenant["_id"])
    if not doc:
        raise ApiError("Your voice isn't ready yet.", 409)

    voice = tts.spec(f"clone:{doc['_id']}", tenant.get("voice_speed") or 1.0)
    text = voice_settings_service.greeting_text(tenant)
    path = tts.media_path(tenant["_id"], voice, text)
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass

    url = await run_in_threadpool(tts.save, tenant["_id"], voice, text)
    ts = int(time.time() * 1000)
    return {"text": text, "url": f"{url}?_t={ts}"}


def delete_clone(tenant):
    tid = tenant["_id"]
    docs = list(db.voice_clones.find({"tenant_id": tid}, {"_id": 1}))
    for doc in docs:
        _remove(tid, doc["_id"])

    clone.delete_tenant(tid)
    db.voice_scripts.delete_many({"tenant_id": tid})

    job_id = None
    if (tenant.get("voice") or "").startswith("clone:"):
        default_voice = tts.DEFAULT_VOICE.get(tenant.get("region"), "bf_emma")
        db.tenants.update_one({"_id": tid}, {"$set": {"voice": default_voice}})
        job_id = audio_cache.record_bank(tid)

    return {"status": "none", "deleted": len(docs), "job_id": job_id}
