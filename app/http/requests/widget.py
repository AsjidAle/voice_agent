"""Request schemas for public widget ping and chat routes."""
from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank


class PingIn(BaseModel):
    page: str | None = None


class ChatIn(BaseModel):
    conversation_id: str | None = None
    visitor_id: str = Field(min_length=1, max_length=100)
    text: str = Field(max_length=2000)

    @field_validator("visitor_id")
    @classmethod
    def _visitor_not_blank(cls, value: str) -> str:
        return require_non_blank(value, "visitor_id is required.")

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please type a message.")
        return value
