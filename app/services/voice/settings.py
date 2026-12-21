"""Voice & tone settings service: Kokoro voice catalog, cloned voice lookup, updates, and preview."""
from starlette.concurrency import run_in_threadpool

from app.http.controllers.base import ApiError
from app.models import db
from app.models.industry import roofing_guttering as pack
from app.services.brain.bank import profile_fields
from app.services.voice import audio_cache, tts
from app.utils import config, security

_RECOMMENDED = {
    "af_heart",
    "af_bella",
    "af_nicole",
    "bf_emma",
    "bf_isabella",
    "bm_george",
    "bm_fable",
    "am_michael",
    "am_fenrir",
    "am_puck",
}
_SKIP = {"am_santa"}


def catalog():
    try:
        ids = sorted(
            v
            for v in tts._get().get_voices()
            if v[:2] in ("af", "am", "bf", "bm") and v not in _SKIP
        )
    except Exception:
        ids = sorted(_RECOMMENDED)

    return [
        {
            "id": voice_id,
            "name": voice_id.split("_", 1)[1].capitalize(),
            "accent": "British" if voice_id[0] == "b" else "American",
            "gender": "Female" if voice_id[1] == "f" else "Male",
            "recommended": voice_id in _RECOMMENDED,
        }
        for voice_id in ids
    ]


def check_voice(voice, tenant):
    """Resolve 'clone' -> stored voice specification; return valid voice id or None."""
    if not voice:
        return None

    if voice == "clone":
        if not config.VOICE_CLONE_ENABLED:
            raise ApiError("Voice cloning isn't available. Please choose one of the voices.", 409)
        doc = db.voice_clones.find_one(
            {"tenant_id": tenant["_id"], "status": "ready"},
            sort=[("created_at", -1)],
        )
        if not doc:
            raise ApiError("Your voice copy isn't ready yet.", 409)
        return f"clone:{doc['_id']}"

    return voice


def greeting_text(tenant, fields=None):
    """The voice greeting in the tenant's tone, as the agent would say it."""
    fields = dict(profile_fields(tenant["_id"]) or {}) if fields is None else dict(fields)
    if not fields.get("business_name") and tenant.get("name"):
        fields["business_name"] = tenant["name"]

    key = "voice" if fields.get("business_name") else "plain"
    template = pack.tone_line(tenant, "greeting")[key]
    return pack.fill_template(template, fields, tenant.get("region") or "uk")


def view(tenant):
    region = tenant.get("region") or "uk"
    voice = tenant.get("voice") or tts.DEFAULT_VOICE.get(region)
    if voice.startswith("clone:") and not config.VOICE_CLONE_ENABLED:
        voice = tts.DEFAULT_VOICE.get(region)

    clone_ready = config.VOICE_CLONE_ENABLED and bool(
        db.voice_clones.find_one({"tenant_id": tenant["_id"], "status": "ready"}, {"_id": 1})
    )

    fields = profile_fields(tenant["_id"]) or {}
    return {
        "voice": "clone" if voice.startswith("clone:") else voice,
        "clone_enabled": config.VOICE_CLONE_ENABLED,
        "speed": tenant.get("voice_speed") or 1.0,
        "tone": pack.tone_of(tenant),
        "speed_range": list(tts.SPEEDS),
        "voices": catalog(),
        "clone_ready": clone_ready,
        "tones": [
            {"id": k, "label": t["label"], "about": t["about"],
             "greeting": greeting_text({**tenant, "tone": k}, fields)}
            for k, t in pack.TONES.items()
        ],
    }


def update_voice(tenant, voice_in, speed, tone):
    voice = check_voice(voice_in, tenant)
    raw_changes = {"voice": voice, "voice_speed": speed, "tone": tone}
    changes = {k: v for k, v in raw_changes.items() if v is not None}

    if changes:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": changes})

    fresh = db.tenants.find_one({"_id": tenant["_id"]})
    result = view(fresh)
    result["job_id"] = audio_cache.record_bank(fresh["_id"]) if changes else None
    return result


async def preview_voice(tenant, voice_in, speed, tone):
    if not security.limiter.allow(f"preview:{tenant['_id']}", 20):
        raise ApiError("Too many previews, please wait a moment.", 429)

    voice = check_voice(voice_in, tenant)
    trial = {
        **tenant,
        "tone": tone or tenant.get("tone"),
        "voice": voice or tenant.get("voice"),
        "voice_speed": speed or tenant.get("voice_speed"),
    }
    text = greeting_text(trial)
    url = await run_in_threadpool(tts.save, tenant["_id"], tts.voice_for(trial), text)
    return {"text": text, "url": url}
