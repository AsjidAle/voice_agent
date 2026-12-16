"""Request schemas for owner test playground routes."""
from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank


class TestIn(BaseModel):
    session_id: str | None = Field(None, max_length=40)
    text: str = Field(min_length=1, max_length=2000)
    channel: str = Field("chat", pattern="^(chat|voice)$")

    @field_validator("session_id")
    @classmethod
    def _clean_session_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        return require_non_blank(value, "Please type a message.")


class ResetSessionIn(BaseModel):
    session_id: str | None = Field(None, max_length=40)

    @field_validator("session_id")
    @classmethod
    def _clean_session_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        return require_non_blank(value, "Please type a message.")
