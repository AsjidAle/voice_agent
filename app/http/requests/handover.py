"""Request schemas for handover queue and widget callback routes."""
from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank
from app.services import handover


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=handover.MAX_TEXT)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        return require_non_blank(value, "Please type a message")


class VisitorIn(BaseModel):
    visitor_id: str = Field(min_length=1, max_length=100)

    @field_validator("visitor_id")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        return require_non_blank(value, "visitor_id is required.")
