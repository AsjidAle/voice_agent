"""Live WebSocket voice call route."""
import time  # noqa: F401 - kept so tests can patch call.time

from fastapi import WebSocket

from app.services.voice import live_call
from app.services.voice.live_call import (  # noqa: F401 - re-exported for callers/tests
    BARGE_MS,
    BARGE_THRESHOLD,
    BUSY_TEXT,
    CALL_SLOTS,
    CONNECT_MIN_S,
    END_SILENCE_MS,
    MAX_CALL_S,
    MIN_SPEECH_MS,
    NO_MINUTES_TEXT,
    RESUME_MAX,
    RESUME_WITHIN_S,
    SR,
    START_MS,
    THRESHOLD,
    TRANSFER_HOLD,
    TRANSFER_LINE,
    WINDOW,
    WINDOW_MS,
    Call,
    EnergyStream,
    LevelGate,
    Segmenter,
    SileroStream,
    _Turn,
    _log_call,
    _silero_session,
    _start_call_doc,
    _tts_executor,
    claim_call,
    supervise,
)


async def call_ws(
    ws: WebSocket,
    key: str,
    visitor_id: str = "",
    conversation_id: str | None = None,
    session: str = "",
    transfer: str = "",
):
    await live_call.run_call_ws(
        ws,
        key,
        visitor_id=visitor_id,
        conversation_id=conversation_id,
        session=session,
        transfer=transfer,
    )
