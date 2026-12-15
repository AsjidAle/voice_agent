"""Request schemas for tenant telephony and call-flow settings routes."""
from pydantic import BaseModel, Field


class FlowIn(BaseModel):
    ring_numbers: list[str] = Field(default_factory=list, max_length=5)
    ring_mode: str = "in_turn"
    ring_seconds: int = Field(20, ge=5, le=60)
    rounds: int = Field(2, ge=1, le=3)
    screening: bool = True
    fallback: str = "ai_callback"
    callback_within_minutes: int = Field(60, ge=15, le=480)
    callback_promise: str = Field("", max_length=120)
    missed_calls: bool = False
    business_number: str = Field("", max_length=30)
    missed_greeting: str = Field("", max_length=400)


class TelephonyIn(BaseModel):
    enabled: bool | None = None
    flow: FlowIn | None = None
