"""Test playground routes for the owner."""
from fastapi import Depends
from pydantic import BaseModel, Field

from app.services import playground as playground_service
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

class TestIn(BaseModel):
    session_id: str | None = Field(None, max_length=40)
    text: str = Field(min_length=1, max_length=2000)
    channel: str = Field("chat", pattern="^(chat|voice)$")


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)


# ---------- routes ----------

def test_start(tenant=Depends(tenant_for_admin)):
    return playground_service.start_view(tenant)


def test_chat(body: TestIn, tenant=Depends(tenant_for_admin)):
    return playground_service.run_chat(tenant, body.session_id, body.text, body.channel)


def test_reset(body: dict, tenant=Depends(tenant_for_admin)):
    return playground_service.reset_session(tenant, (body or {}).get("session_id"))


async def test_speak(body: SpeakIn, tenant=Depends(tenant_for_admin)):
    return await playground_service.speak_reply(tenant, body.text)
