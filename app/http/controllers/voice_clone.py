"""Voice cloning dashboard routes."""
from fastapi import Body, Depends, File, Form, Request, UploadFile

from app.services.voice import clone_service
from app.services.voice.clone_service import (  # noqa: F401
    CONSENT,
    PARAGRAPH,
    WORDS,
    verify_reading,
    words,
)
from app.utils import security
from app.utils.auth import tenant_for_admin


def new_script(body: dict | None = Body(None), tenant=Depends(tenant_for_admin)):
    return clone_service.create_script(tenant, (body or {}).get("speaker_name"))


async def upload(
    request: Request,
    audio: UploadFile = File(...),
    script_id: str = Form(...),
    speaker_name: str = Form(""),
    consent: str = Form(""),
    tenant=Depends(tenant_for_admin),
):
    return await clone_service.upload_recording(
        tenant,
        audio,
        script_id,
        speaker_name,
        consent,
        security.client_ip(request),
        request.url.path,
        request.headers.get("user-agent", ""),
    )


def get_clone(tenant=Depends(tenant_for_admin)):
    return clone_service.get_clone_status(tenant)


async def preview(tenant=Depends(tenant_for_admin)):
    return await clone_service.preview_clone(tenant)


def delete_clone(tenant=Depends(tenant_for_admin)):
    return clone_service.delete_clone(tenant)
