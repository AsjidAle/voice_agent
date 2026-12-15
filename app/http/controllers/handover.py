"""Handover to a person: owner live queue and widget polling/callback routes."""
from fastapi import Depends, Request
from pydantic import BaseModel, Field

from app.services import handover
from app.utils.auth import tenant_for_admin, tenant_for_widget


# ---------- request models ----------

class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=handover.MAX_TEXT)


class VisitorIn(BaseModel):
    visitor_id: str = Field(min_length=1, max_length=100)


# ---------- owner ----------

def list_handovers(status: str | None = None, tenant=Depends(tenant_for_admin)):
    return handover.list_owner_handovers(tenant, status=status)


def claim(ho_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return handover.claim_handover(tenant, ho_id, request.state.user_id, request.state.role)


def message(ho_id: str, body: TextIn, request: Request, tenant=Depends(tenant_for_admin)):
    return handover.post_human_message(tenant, ho_id, request.state.user_id, request.state.role, body.text)


def release(ho_id: str, tenant=Depends(tenant_for_admin)):
    return handover.end_owner_handover(tenant, ho_id, "released")


def close(ho_id: str, tenant=Depends(tenant_for_admin)):
    return handover.end_owner_handover(tenant, ho_id, "closed")


def messages(ho_id: str, after: str | None = None, tenant=Depends(tenant_for_admin)):
    return handover.owner_messages(tenant, ho_id, after=after)


# ---------- widget ----------

def widget_updates(
    conversation_id: str,
    visitor_id: str = "",
    after: str | None = None,
    tenant=Depends(tenant_for_widget),
):
    """Polled by the widget while a handover is waiting or active."""
    return handover.widget_updates(tenant, conversation_id, visitor_id=visitor_id, after=after)


def widget_release(conversation_id: str, body: VisitorIn, tenant=Depends(tenant_for_widget)):
    """Visitor stops waiting for a person and continues with the assistant."""
    return handover.widget_release(tenant, conversation_id, body.visitor_id)


def widget_callback(conversation_id: str, body: VisitorIn, tenant=Depends(tenant_for_widget)):
    """Bridge a callback to the team and then the customer's stored phone number."""
    return handover.widget_callback(tenant, conversation_id, body.visitor_id)
