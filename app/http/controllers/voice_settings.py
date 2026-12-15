"""Voice & tone settings routes."""
from fastapi import Depends

from app.http.requests.voice_settings import VoiceIn
from app.services.voice import settings as voice_settings_service
from app.services.voice.settings import catalog, greeting_text  # noqa: F401
from app.utils.auth import tenant_for_admin


# ---------- routes ----------

def get_voice(tenant=Depends(tenant_for_admin)):
    return voice_settings_service.view(tenant)


def put_voice(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    return voice_settings_service.update_voice(tenant, body.voice, body.speed, body.tone)


async def preview(body: VoiceIn, tenant=Depends(tenant_for_admin)):
    return await voice_settings_service.preview_voice(tenant, body.voice, body.speed, body.tone)
