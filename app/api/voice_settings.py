"""Voice & tone settings: Kokoro voice (accent + gender) or the owner's cloned voice ("clone", see
app/api/voice_clone.py), speaking speed, and the assistant's tone."""
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .base import ApiRouter
from .. import db, security
from ..auth import tenant_for_admin
from ..brain.bank import profile_fields
from ..industry import roofing_guttering as pack
from ..voice import audio_cache, tts

router = ApiRouter()

# Kokoro's English voices. Quality grades from the Kokoro voice notes: the "recommended" ones sound
# most natural; the rest are fine for variety.
_RECOMMENDED = {"af_heart", "af_bella", "af_nicole", "bf_emma", "bf_isabella", "bm_george", "bm_fable",
                "am_michael", "am_fenrir", "am_puck"}
_SKIP = {"am_santa"}  # novelty voice


def catalog():
    try:
        ids = sorted(v for v in tts._get().get_voices() if v[:2] in ("af", "am", "bf", "bm") and v not in _SKIP)
    except Exception:
        ids = sorted(_RECOMMENDED)
    return [{"id": v, "name": v.split("_", 1)[1].capitalize(),
             "accent": "British" if v[0] == "b" else "American",
             "gender": "Female" if v[1] == "f" else "Male",
             "recommended": v in _RECOMMENDED} for v in ids]


class VoiceIn(BaseModel):
    voice: str | None = None
    speed: float | None = Field(None, ge=tts.SPEEDS[0], le=tts.SPEEDS[1])
    tone: Literal["friendly", "professional", "calm", "upbeat"] | None = None


def _check_voice(voice, tenant):
    """-> the value to store: a Kokoro id, or "clone:<id>" for "clone"."""
    if not voice:
        return None
    if voice == "clone":
        from .. import config
        if not config.VOICE_CLONE_ENABLED:
            raise HTTPException(409, "Voice cloning isn't available. Please choose one of the voices.")
        doc = db.voice_clones.find_one({"tenant_id": tenant["_id"], "status": "ready"}, sort=[("created_at", -1)])
        if not doc:
            raise HTTPException(409, "Your voice copy isn't ready yet.")
        return f"clone:{doc['_id']}"
    if voice not in {v["id"] for v in catalog()}:
        raise HTTPException(422, "Unknown voice")
    return voice


def _view(tenant):
    from .. import config
    voice = tenant.get("voice") or tts.DEFAULT_VOICE.get(tenant.get("region") or "uk")
    if voice.startswith("clone:") and not config.VOICE_CLONE_ENABLED:
        voice = tts.DEFAULT_VOICE.get(tenant.get("region") or "uk")
    return {"voice": "clone" if voice.startswith("clone:") else voice, "clone_enabled": config.VOICE_CLONE_ENABLED,
            "speed": tenant.get("voice_speed") or 1.0, "tone": pack.tone_of(tenant),
            "speed_range": list(tts.SPEEDS), "voices": catalog(),
            "clone_ready": config.VOICE_CLONE_ENABLED and bool(db.voice_clones.find_one({"tenant_id": tenant["_id"], "status": "ready"}, {"_id": 1})),
            "tones": [{"id": k, "label": t["label"], "about": t["about"]} for k, t in pack.TONES.items()]}


@router.get("/api/admin/voice")
def get_voice(tenant=Depends(tenant_for_admin)):
    return _view(tenant)


@router.put("/api/admin/voice")
def put_voice(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    voice = _check_voice(body.voice, tenant)
    changes = {k: v for k, v in {"voice": voice, "voice_speed": body.speed, "tone": body.tone}.items()
               if v is not None}
    if changes:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": changes})
    tenant = db.tenants.find_one({"_id": tenant["_id"]})
    out = _view(tenant)
    # re-record answers in the new voice/speed/tone in the background, so live replies stay instant
    out["job_id"] = audio_cache.record_bank(tenant["_id"]) if changes else None
    return out


@router.post("/api/admin/voice/preview")
async def preview(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    """Hear the greeting in a voice/speed/tone before saving. Cached, so replaying is free."""
    if not security.limiter.allow(f"preview:{tenant['_id']}", 20):
        raise HTTPException(429, "Too many previews, please wait a moment.")
    voice = _check_voice(body.voice, tenant)
    trial = {**tenant, "tone": body.tone or tenant.get("tone"),
             "voice": voice or tenant.get("voice"), "voice_speed": body.speed or tenant.get("voice_speed")}
    text = greeting_text(trial)
    url = await run_in_threadpool(tts.save, tenant["_id"], tts.voice_for(trial), text)
    return {"text": text, "url": url}


def greeting_text(tenant):
    """The voice greeting in the tenant's tone, as the agent would say it."""
    fields = profile_fields(tenant["_id"]) or {}
    if not fields.get("business_name") and tenant.get("name"):
        fields["business_name"] = tenant["name"]
    key = "voice" if fields.get("business_name") else "plain"
    return pack.fill_template(pack.tone_line(tenant, "greeting")[key], fields, tenant.get("region") or "uk")
