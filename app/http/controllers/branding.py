"""Branding kit routes: widget colour, logo, assistant name, launcher style, and website auto-detection."""
from fastapi import Depends, File, UploadFile

from app.http.requests.branding import AttentionIn, BrandingIn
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


def upload_avatar(file: UploadFile = File(...), tenant=Depends(tenant_for_admin)):
    data = file.file.read(MAX_LOGO_BYTES + 1)
    return branding_service.save_uploaded_avatar(tenant, data)


def delete_avatar(tenant=Depends(tenant_for_admin)):
    return branding_service.remove_avatar(tenant)


def detect(tenant=Depends(tenant_for_admin)):
    return branding_service.detect_from_website(tenant)
