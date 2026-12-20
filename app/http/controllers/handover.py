"""Handover to a person: owner live queue and widget polling/callback routes."""
from fastapi import Depends, Request

from app.http.requests.handover import TextIn, VisitorIn
from app.services import handover
from app.utils.auth import tenant_for_admin, tenant_for_widget, conversation_diagnostics
from app.utils.conversation_views import conversation_view


# ---------- owner ----------

def list_handovers(request: Request, status: str | None = None, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.list_owner_handovers(tenant, status=status), conversation_diagnostics(request))


def claim(ho_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.claim_handover(tenant, ho_id, request.state.user_id, request.state.role), conversation_diagnostics(request))


def message(ho_id: str, body: TextIn, request: Request, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.post_human_message(tenant, ho_id, request.state.user_id, request.state.role, body.text), conversation_diagnostics(request))


def release(ho_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.end_owner_handover(tenant, ho_id, "released"), conversation_diagnostics(request))


def close(ho_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.end_owner_handover(tenant, ho_id, "closed"), conversation_diagnostics(request))


def messages(ho_id: str, request: Request, after: str | None = None, tenant=Depends(tenant_for_admin)):
    return conversation_view(handover.owner_messages(tenant, ho_id, after=after), conversation_diagnostics(request))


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
