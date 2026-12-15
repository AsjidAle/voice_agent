"""Request schemas for owner test playground routes."""
from pydantic import BaseModel, Field


class TestIn(BaseModel):
    session_id: str | None = Field(None, max_length=40)
    text: str = Field(min_length=1, max_length=2000)
    channel: str = Field("chat", pattern="^(chat|voice)$")


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)
