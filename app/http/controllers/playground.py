"""Test playground routes for the owner."""
from fastapi import Depends

from app.http.requests.playground import ResetSessionIn, SpeakIn, TestIn
from app.services import playground as playground_service
from app.utils.auth import tenant_for_admin


# ---------- routes ----------

def test_start(tenant=Depends(tenant_for_admin)):
    return playground_service.start_view(tenant)


def test_chat(body: TestIn, tenant=Depends(tenant_for_admin)):
    return playground_service.run_chat(tenant, body.session_id, body.text, body.channel)


def test_reset(body: ResetSessionIn | None = None, tenant=Depends(tenant_for_admin)):
    return playground_service.reset_session(tenant, body.session_id if body else None)


async def test_speak(body: SpeakIn, tenant=Depends(tenant_for_admin)):
    return await playground_service.speak_reply(tenant, body.text)
