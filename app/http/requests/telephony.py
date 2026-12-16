"""Request schemas for tenant telephony and call-flow settings routes."""
from pydantic import BaseModel, Field, field_validator, model_validator

from app.http.requests import clean_spaces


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

    @field_validator("ring_mode")
    @classmethod
    def _validate_ring_mode(cls, value: str) -> str:
        if value not in ("in_turn", "all_at_once"):
            raise ValueError("Choose to ring your team one at a time or all together")
        return value

    @field_validator("fallback")
    @classmethod
    def _validate_fallback(cls, value: str) -> str:
        if value not in ("ai_callback", "voicemail"):
            raise ValueError("Choose what happens when nobody answers")
        return value

    @field_validator("callback_promise")
    @classmethod
    def _clean_callback_promise(cls, value: str) -> str:
        return clean_spaces(value).rstrip(".")

    @field_validator("missed_greeting")
    @classmethod
    def _clean_missed_greeting(cls, value: str) -> str:
        return clean_spaces(value)

    @field_validator("business_number")
    @classmethod
    def _clean_business_number(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _require_business_number_for_missed_calls(self) -> "FlowIn":
        if self.missed_calls and not self.business_number:
            raise ValueError("Add the main number your customers call, so we know which calls are missed calls")
        return self


class TelephonyIn(BaseModel):
    enabled: bool | None = None
    flow: FlowIn | None = None
