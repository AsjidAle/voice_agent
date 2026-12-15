"""Website-to-phone transfer webhook and WebSocket routes."""
from fastapi import Request, WebSocket

from app.http.controllers import twilio  # noqa: F401 - kept for test monkeypatching
from app.services.voice import web_transfer as web_transfer_service
from app.services.voice.web_transfer import (  # noqa: F401 - re-exported for callers/tests
    ANSWER_S,
    ENDED,
    GONE,
    STREAM_S,
    TAKEN,
    Bridge,
    _bridges,
    ring,
)


async def web_answer(request: Request):
    return await web_transfer_service.handle_web_answer(request)


async def web_accept(request: Request):
    return await web_transfer_service.handle_web_accept(request)


async def web_leg(request: Request):
    return await web_transfer_service.handle_web_leg(request)


async def web_bridge(ws: WebSocket, tenant_id: str):
    await web_transfer_service.run_web_bridge(ws, tenant_id)
