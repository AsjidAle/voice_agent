"""Twilio & SignalWire webhook and Media Stream routes."""
import httpx  # noqa: F401 - kept so tests can patch twilio.httpx.Client
from fastapi import Request, WebSocket

from app.services.voice import audio_cache, telephony  # noqa: F401 - audio_cache kept for test monkeypatching
from app.services.voice.telephony import (  # noqa: F401 - re-exported for callers/tests
    API,
    BUSY,
    CHUNK,
    FLOW_DEFAULT,
    MAX_WS_TEXT,
    MISSED_GREETING,
    NEXT_PERSON,
    NOT_IN_SERVICE,
    NO_ANSWER,
    PROVIDERS,
    STILL_TRYING,
    TOKEN_S,
    ULAW,
    VOICEMAIL_S,
    VOICEMAIL_THANKS,
    PhoneCall,
    _api,
    _api_result,
    _api_target,
    _mark_forward,
    _req_provider,
    _start_event,
    _unseal,
    _valid_recording_url,
    _with_notice,
    _ws_provider,
    _xml,
    active_provider,
    attempts,
    bridge,
    check_account,
    check_signalwire_account,
    check_stream_token,
    configured,
    connect_number,
    connect_raw_number,
    creds,
    dial_twiml,
    enabled_providers,
    flow,
    forget_creds,
    link_token,
    list_numbers,
    normalize_space_url,
    path_provider,
    provider_for,
    public_url,
    ready,
    resume_twiml,
    ring_plan,
    say,
    seal,
    settings,
    signalwire_creds,
    signalwire_signature,
    signature,
    status_callback_url,
    stream_token,
    to_8k,
    transfer,
    twiml,
    ulaw_decode,
    ulaw_encode,
    ulaw_for_url,
    up_8k_to_16k,
    valid_project_id,
    verified_form,
    voicemail,
    webhook_prefix,
    webhook_url,
)


async def voice_webhook(request: Request):
    return await telephony.handle_voice_webhook(request)


async def dial_status(request: Request):
    return await telephony.handle_dial_status(request)


async def whisper(request: Request):
    return await telephony.handle_whisper(request)


async def whisper_accept(request: Request):
    return await telephony.handle_whisper_accept(request)


async def recording(request: Request):
    return await telephony.handle_recording(request)


async def call_status(request: Request):
    return await telephony.handle_call_status(request)


async def media_stream(ws: WebSocket, tenant_id: str):
    await telephony.run_media_stream(ws, tenant_id)
