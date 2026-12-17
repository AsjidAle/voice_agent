"""Request schemas for voice and tone settings routes."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.voice import settings as voice_settings_service, tts


class VoiceIn(BaseModel):
    voice: str | None = None
    speed: float | None = Field(None, ge=tts.SPEEDS[0], le=tts.SPEEDS[1])
    tone: Literal["friendly", "professional", "calm", "upbeat"] | None = None

    @field_validator("voice")
    @classmethod
    def _validate_voice(cls, value: str | None) -> str | None:
        if not value:
            return None
        if value != "clone" and value not in {item["id"] for item in voice_settings_service.catalog()}:
            raise ValueError("Unknown voice")
        return value
