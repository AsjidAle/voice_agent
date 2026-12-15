"""Voice API routes for the widget and signed audio/recording downloads."""
from fastapi import Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse

from app.services.voice import turn
from app.services.voice.turn import (  # noqa: F401 - re-exported for main, playground, and call
    Busy,
    _audio,
    _fixed,
    _slots,
    start_private_sweeper,
    start_warm,
)
from app.utils import security
from app.utils.auth import tenant_for_widget


async def transcribe_live(
    key: str,
    request: Request,
    audio: UploadFile = File(...),
):
    tenant = tenant_for_widget(request, key)
    return await turn.transcribe_live(tenant, audio)


async def transcribe_only(
    key: str,
    request: Request,
    audio: UploadFile = File(...),
):
    tenant = tenant_for_widget(request, key)
    return await turn.transcribe_only(tenant, audio)


async def voice_turn(
    key: str,
    request: Request,
    audio: UploadFile = File(...),
    conversation_id: str | None = Form(None),
    visitor_id: str = Form(""),
):
    tenant = tenant_for_widget(request, key)
    return await turn.handle_voice_turn(
        tenant,
        audio,
        conversation_id,
        visitor_id,
        security.client_ip(request),
        request.url.path,
    )


def private_audio(key: str, rel: str, e: str = "", s: str = ""):
    path = turn.private_audio_path(key, rel, e, s)
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})


def recording_file(tenant_id: str, name: str, exp: str = "", sig: str = ""):
    path = turn.recording_file_path(tenant_id, name, exp, sig)
    return FileResponse(path, media_type="audio/ogg", headers={"Cache-Control": "private, no-store"})


async def greeting(key: str, request: Request):
    tenant = tenant_for_widget(request, key)
    return await turn.greeting_view(tenant)
