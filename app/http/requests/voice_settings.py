"""Request schemas for voice and tone settings routes."""
from typing import Literal

from pydantic import BaseModel, Field

from app.services.voice import tts


class VoiceIn(BaseModel):
    voice: str | None = None
    speed: float | None = Field(None, ge=tts.SPEEDS[0], le=tts.SPEEDS[1])
    tone: Literal["friendly", "professional", "calm", "upbeat"] | None = None
