"""Request schemas for handover queue and widget callback routes."""
from pydantic import BaseModel, Field

from app.services import handover


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=handover.MAX_TEXT)


class VisitorIn(BaseModel):
    visitor_id: str = Field(min_length=1, max_length=100)
