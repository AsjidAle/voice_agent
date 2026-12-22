"""Request schemas for widget branding and launcher style routes."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.http.requests import clean_spaces
from app.services import branding as branding_service, identity as identity_service
from app.services.branding import ATTENTION_DEFAULTS, MESSAGE_MAX


class AttentionIn(BaseModel):
    animate: bool = ATTENTION_DEFAULTS["animate"]
    style: Literal["ripple", "pulse", "float", "glow", "bounce"] = ATTENTION_DEFAULTS["style"]
    message_on: bool = ATTENTION_DEFAULTS["message_on"]
    message: str = Field(default=ATTENTION_DEFAULTS["message"], max_length=MESSAGE_MAX)
    text_color: str = ATTENTION_DEFAULTS["text_color"]
    bg_color: str = ATTENTION_DEFAULTS["bg_color"]

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("text_color", "bg_color")
    @classmethod
    def _validate_colors(cls, value: str) -> str:
        colour = branding_service.normalise_color(value)
        if not colour:
            raise ValueError("Colour must look like #1f6feb")
        return colour

    @model_validator(mode="after")
    def _require_message_when_on(self) -> "AttentionIn":
        if self.message_on and not self.message:
            raise ValueError("Write the message to show above the chat button, or turn the message off.")
        return self


class BrandingIn(BaseModel):
    color: str = branding_service.DEFAULTS["color"]
    logo_url: str | None = None
    avatar_url: str | None = None
    assistant_name: str | None = Field(default=None, max_length=40)
    launcher: Literal["icon", "logo"] = "icon"
    position: Literal["right", "left"] = "right"
    theme: Literal["site", "auto", "light", "dark"] = "site"
    text_color: str | None = None
    attention: AttentionIn | None = None

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value: str) -> str:
        colour = branding_service.normalise_color(value)
        if not colour:
            raise ValueError("Colour must look like #1f6feb")
        return colour

    @field_validator("assistant_name")
    @classmethod
    def _validate_assistant_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = clean_spaces(value)
        if name and not identity_service.NAME_RE.fullmatch(name):
            raise ValueError(
                "The assistant's name can only use letters, spaces, apostrophes and hyphens (up to 40)"
            )
        return name or None
