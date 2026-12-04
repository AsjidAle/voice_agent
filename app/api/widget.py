"""Widget API (public key in the path; Origin checked in auth.tenant_for_widget)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from .. import config, db, security
from ..auth import tenant_for_widget
from ..brain import bank, guard
from ..brain.respond import load_conversation, respond
from ..industry import roofing_guttering as pack
from .branding import branding_of

router = APIRouter()


class PingIn(BaseModel):
    page: str | None = None


class ChatIn(BaseModel):
    conversation_id: str | None = None
    visitor_id: str = Field(min_length=1, max_length=100)
    text: str = Field(max_length=2000)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v):       # spaces and line breaks alone aren't a message (they used up the visitor's allowance)
        if not v.strip():
            raise ValueError("Please type a message.")
        return v


def greeting_text(tenant, kind="chat"):
    fields = bank.profile_fields(tenant["_id"])
    region = tenant.get("region") or "uk"
    if not fields.get("business_name") and tenant.get("name"):
        fields["business_name"] = tenant["name"]
    key = kind if fields.get("business_name") else "plain"
    return pack.fill_template(pack.tone_line(tenant, "greeting")[key], fields, region)


def quick_replies(tenant):
    """The questions the widget suggests: those of the business's category (Platform admin -> Business categories)."""
    from .. import business_categories
    region = tenant.get("region") or "uk"
    fields = bank.profile_fields(tenant["_id"])
    try:
        questions = business_categories.for_tenant(tenant)["questions"]
    except Exception:      # noqa: BLE001 - a database blip mustn't stop the widget loading
        questions = pack.QUICK_REPLIES
    out = []
    for q in questions:
        q = pack.fill_template(q, fields, region)
        if q.startswith("Get a ") and fields.get("free_estimate") is True:
            q = q.replace("Get a ", "Get a free ", 1)
        out.append(q)
    return out


def call_enabled(tenant):
    """Live calls need the plan feature "live_calls"; on for every plan while testing (CALL_FOR_ALL_PLANS=1)."""
    if not tenant.get("call_enabled", True):
        return False
    from ..billing.entitlements import has_feature
    return config.CALL_FOR_ALL_PLANS or tenant.get("plan") == "premium" or has_feature(tenant, "live_calls")


@router.get("/api/widget/{key}/config")
def widget_config(request: Request, tenant=Depends(tenant_for_widget)):
    voice = bool(tenant.get("voice_enabled", True)) and config.KOKORO_MODEL.exists()
    branding = branding_of(tenant)
    return {"name": tenant.get("name"), "greeting": greeting_text(tenant), "region": tenant.get("region") or "uk",
            "voice_enabled": voice, "call_enabled": voice and call_enabled(tenant),
            "quick_replies": quick_replies(tenant), "color": branding["color"], "branding": branding,
            # chat, voice and calls must send this back (header X-VA-Session); bound to this website
            "session": security.issue_session(tenant, request.state.page_host),
            "session_hours": security.SESSION_HOURS,
            "powered_by": powered_by(tenant),
            # hours a chat survives a page reload in this visitor's browser (0 = a reload starts a new chat)
            "chat_memory_hours": _memory_hours(tenant),
            # a line above the chat: the platform's demo is a sample business, and says so before the first message
            "notice": demo_notice(tenant)}


def demo_notice(tenant):
    if not tenant.get("demo"):
        return None
    return (f"Demo: {tenant.get('name') or 'this business'} is a sample roofing company, answered by {config.BRAND_NAME}'s "
            "AI receptionist. Ask it what a customer would: prices, areas, booking a visit, a leak.")


def _memory_hours(tenant):
    from ..billing.entitlements import chat_memory_hours
    return chat_memory_hours(tenant)


def powered_by(tenant):
    """The line under the chat. Set per business by the platform admin only (tenant.widget_footer):
    default "Powered by Reyoz", custom text (with an optional link), or hidden (None)."""
    f = tenant.get("widget_footer") or {}
    mode = f.get("mode") or "default"
    if mode == "hidden":
        return None
    if mode == "custom" and (f.get("text") or "").strip():
        return {"text": f["text"].strip(), "url": f.get("url") or None}
    return {"name": config.BRAND_NAME, "url": config.BRAND_URL}


@router.post("/api/widget/{key}/ping")
def widget_ping(body: PingIn, tenant=Depends(tenant_for_widget)):
    if not tenant.get("install"):
        db.tenants.update_one({"_id": tenant["_id"]},
                              {"$set": {"install": {"seen_at": db.now(), "page": (body.page or "")[:500]}}})
    return {"ok": True}


@router.post("/api/widget/{key}/chat")
def widget_chat(body: ChatIn, request: Request, tenant=Depends(tenant_for_widget)):
    ip = security.client_ip(request)
    security.check_debounce(tenant, "chat", ip, request.url.path)
    if not guard.visitor_limiter.allow(f"{tenant['_id']}:{body.visitor_id}"):
        raise HTTPException(429, "Too many messages, please wait a moment.")
    security.use_message(tenant, ip, request.url.path)
    conv = load_conversation(tenant, body.conversation_id, "chat", body.visitor_id)
    if not conv.get("country") and security.client_country(request):
        conv["country"] = security.client_country(request)     # for a phone number written the way it's dialled at home
    reply = respond(tenant, conv, body.text, "chat")
    return {"conversation_id": conv["_id"], "reply": reply}
