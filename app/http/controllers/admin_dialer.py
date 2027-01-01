"""Platform Admin dialer webhook, audio download, and WebSocket routes."""
from fastapi import Request, WebSocket
from fastapi.responses import FileResponse

from app.services import admin_dialer as admin_dialer_service
from app.services.admin_dialer import (  # noqa: F401 - re-exported for callers/tests
    REC_DIR,
    SR,
    AdminCall,
    _by_sid,
    _calls,
    _inbox_clients,
    _inbox_tokens,
    _mix_chunks,
    _place_chunks,
    _save_browser_recording,
    analyze_call_recording,
    analyze_or_404,
    answer_inbound,
    get_call,
    hangup_call,
    hangup_call_async,
    incoming_webhook,
    list_history,
    mint_inbox_token,
    on_provider_status,
    recording_file_for,
    recording_url,
    start_call,
    valid_recording_sig,
)


async def admin_inbox_ws(ws: WebSocket):
    await admin_dialer_service.run_inbox_ws(ws)


async def admin_call_answer(request: Request):
    return await admin_dialer_service.handle_call_answer(request)


async def admin_bridge_answer(request: Request):
    return await admin_dialer_service.handle_bridge_answer(request)


async def admin_bridge_done(request: Request):
    return await admin_dialer_service.handle_bridge_done(request)


async def admin_call_recording(request: Request):
    return await admin_dialer_service.handle_call_recording(request)


async def admin_call_status(request: Request):
    return await admin_dialer_service.handle_call_status(request)


def get_admin_call_audio(call_id: str, exp: int = 0, sig: str = ""):
    path, media_type = admin_dialer_service.get_audio_file_or_404(call_id, exp=exp, sig=sig)
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, no-store"})


async def admin_call_stream(ws: WebSocket, call_id: str):
    await admin_dialer_service.run_call_stream(ws, call_id)


async def admin_browser_ws(ws: WebSocket, call_id: str):
    await admin_dialer_service.run_browser_ws(ws, call_id)
