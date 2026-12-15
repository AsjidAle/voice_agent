"""Widget API routes (public key in the path; Origin checked in auth.tenant_for_widget)."""
from fastapi import Depends, Request
from pydantic import BaseModel, Field, field_validator

from app.services import widget as widget_service
from app.services.brain import bank  # noqa: F401 - kept for test monkeypatching
from app.services.widget import (  # noqa: F401 - re-exported for callers/tests
    call_enabled,
    demo_notice,
    greeting_text,
    powered_by,
    quick_replies,
)
from app.utils import security
from app.utils.auth import tenant_for_widget


# ---------- request models ----------

class PingIn(BaseModel):
    page: str | None = None


class ChatIn(BaseModel):
    conversation_id: str | None = None
    visitor_id: str = Field(min_length=1, max_length=100)
    text: str = Field(max_length=2000)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value):
        if not value.strip():
            raise ValueError("Please type a message.")
        return value


# ---------- routes ----------

def widget_config(request: Request, tenant=Depends(tenant_for_widget)):
    return widget_service.config_view(tenant, request.state.page_host)


def widget_ping(body: PingIn, tenant=Depends(tenant_for_widget)):
    return widget_service.record_install_ping(tenant, body.page)


def widget_chat(body: ChatIn, request: Request, tenant=Depends(tenant_for_widget)):
    return widget_service.handle_chat(
        tenant,
        body.visitor_id,
        body.text,
        body.conversation_id,
        security.client_ip(request),
        request.url.path,
        country=security.client_country(request),
    )
