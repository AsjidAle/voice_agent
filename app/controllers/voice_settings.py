"""Voice & tone settings routes."""
from typing import Literal

from fastapi import Depends
from pydantic import BaseModel, Field

from app.services.voice import settings as voice_settings_service
from app.services.voice.settings import catalog, greeting_text  # noqa: F401
from app.services.voice import tts
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

class VoiceIn(BaseModel):
    voice: str | None = None
    speed: float | None = Field(None, ge=tts.SPEEDS[0], le=tts.SPEEDS[1])
    tone: Literal["friendly", "professional", "calm", "upbeat"] | None = None


# ---------- routes ----------

def get_voice(tenant=Depends(tenant_for_admin)):
    return voice_settings_service.view(tenant)


def put_voice(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    return voice_settings_service.update_voice(tenant, body.voice, body.speed, body.tone)


async def preview(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    return await voice_settings_service.preview_voice(tenant, body.voice, body.speed, body.tone)
