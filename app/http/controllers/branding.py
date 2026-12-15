"""Branding kit routes: widget colour, logo, assistant name, launcher style, and website auto-detection."""
from typing import Literal

from fastapi import Depends, File, UploadFile
from pydantic import BaseModel, Field as PField, field_validator

from app.services import branding as branding_service
from app.services.branding import (  # noqa: F401 - re-exported for callers/tests
    ATTENTION_DEFAULTS,
    MAX_LOGO_BYTES,
    MEDIA_DIR,
    MESSAGE_MAX,
    attention_of,
    branding_of,
    restore_media,
)
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

class AttentionIn(BaseModel):
    animate: bool = ATTENTION_DEFAULTS["animate"]
    style: Literal["ripple", "pulse", "float"] = ATTENTION_DEFAULTS["style"]
    message_on: bool = ATTENTION_DEFAULTS["message_on"]
    message: str = PField(default=ATTENTION_DEFAULTS["message"], max_length=MESSAGE_MAX)
    text_color: str = ATTENTION_DEFAULTS["text_color"]
    bg_color: str = ATTENTION_DEFAULTS["bg_color"]

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value):
        return " ".join(value.split())

    @field_validator("text_color", "bg_color")
    @classmethod
    def _validate_colors(cls, value):
        colour = branding_service.normalise_color(value)
        if not colour:
            raise ValueError("Colour must look like #1f6feb")
        return colour


class BrandingIn(BaseModel):
    color: str = branding_service.DEFAULTS["color"]
    logo_url: str | None = None
    assistant_name: str | None = PField(default=None, max_length=40)
    launcher: Literal["icon", "logo"] = "icon"
    position: Literal["right", "left"] = "right"
    theme: Literal["site", "auto", "light", "dark"] = "site"
    text_color: str | None = None
    attention: AttentionIn | None = None

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value):
        colour = branding_service.normalise_color(value)
        if not colour:
            raise ValueError("Colour must look like #1f6feb")
        return colour


# ---------- routes ----------

def get_branding(tenant=Depends(tenant_for_admin)):
    return branding_service.branding_of(tenant)


def put_branding(body: BrandingIn, tenant=Depends(tenant_for_admin)):
    return branding_service.update_branding(tenant, body)


def upload_logo(file: UploadFile = File(...), tenant=Depends(tenant_for_admin)):
    data = file.file.read(MAX_LOGO_BYTES + 1)
    return branding_service.save_uploaded_logo(tenant, data)


def delete_logo(tenant=Depends(tenant_for_admin)):
    return branding_service.remove_logo(tenant)


def detect(tenant=Depends(tenant_for_admin)):
    return branding_service.detect_from_website(tenant)
