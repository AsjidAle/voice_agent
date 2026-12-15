"""Widget service: greeting, quick replies, config payload, install ping, and chat turns."""
from app.http.controllers.base import ApiError
from app.models import business_categories, db
from app.models.industry import roofing_guttering as pack
from app.services import branding as branding_service
from app.services.billing import entitlements
from app.services.brain import bank, guard
from app.services.brain.respond import load_conversation, respond
from app.utils import config, security


def greeting_text(tenant, kind="chat"):
    fields = bank.profile_fields(tenant["_id"])
    region = tenant.get("region") or "uk"
    if not fields.get("business_name") and tenant.get("name"):
        fields["business_name"] = tenant["name"]

    key = kind if fields.get("business_name") else "plain"
    template = pack.tone_line(tenant, "greeting")[key]
    return pack.fill_template(template, fields, region)


def quick_replies(tenant):
    """The questions the widget suggests for the business's category."""
    region = tenant.get("region") or "uk"
    fields = bank.profile_fields(tenant["_id"])
    try:
        questions = business_categories.for_tenant(tenant)["questions"]
    except Exception:  # noqa: BLE001 - a database blip must not stop the widget loading
        questions = pack.QUICK_REPLIES

    out = []
    for raw_question in questions:
        question = pack.fill_template(raw_question, fields, region)
        if question.startswith("Get a ") and fields.get("free_estimate") is True:
            question = question.replace("Get a ", "Get a free ", 1)
        out.append(question)
    return out


def call_enabled(tenant):
    """Live calls need the plan feature 'live_calls' unless enabled for all plans."""
    if not tenant.get("call_enabled", True):
        return False
    return (
        config.CALL_FOR_ALL_PLANS
        or tenant.get("plan") == "premium"
        or entitlements.has_feature(tenant, "live_calls")
    )


def demo_notice(tenant):
    if not tenant.get("demo"):
        return None
    name = tenant.get("name") or "this business"
    return (
        f"Demo: {name} is a sample roofing company, answered by {config.BRAND_NAME}'s "
        "AI receptionist. Ask it what a customer would: prices, areas, booking a visit, a leak."
    )


def powered_by(tenant):
    """Footer attribution under the chat: default, custom text/link, or hidden."""
    footer = tenant.get("widget_footer") or {}
    mode = footer.get("mode") or "default"
    if mode == "hidden":
        return None
    if mode == "custom" and (footer.get("text") or "").strip():
        return {"text": footer["text"].strip(), "url": footer.get("url") or None}
    return {"name": config.BRAND_NAME, "url": config.BRAND_URL}


def config_view(tenant, page_host):
    voice = bool(tenant.get("voice_enabled", True)) and config.KOKORO_MODEL.exists()
    branding = branding_service.branding_of(tenant)

    return {
        "name": tenant.get("name"),
        "greeting": greeting_text(tenant),
        "region": tenant.get("region") or "uk",
        "voice_enabled": voice,
        "call_enabled": voice and call_enabled(tenant),
        "quick_replies": quick_replies(tenant),
        "color": branding["color"],
        "branding": branding,
        "session": security.issue_session(tenant, page_host),
        "session_hours": security.SESSION_HOURS,
        "powered_by": powered_by(tenant),
        "chat_memory_hours": entitlements.chat_memory_hours(tenant),
        "notice": demo_notice(tenant),
    }


def record_install_ping(tenant, page):
    if not tenant.get("install"):
        db.tenants.update_one(
            {"_id": tenant["_id"]},
            {"$set": {"install": {"seen_at": db.now(), "page": (page or "")[:500]}}},
        )
    return {"ok": True}


def handle_chat(tenant, visitor_id, text, conversation_id, client_ip, path, country=None):
    security.check_debounce(tenant, "chat", client_ip, path)
    if not guard.visitor_limiter.allow(f"{tenant['_id']}:{visitor_id}"):
        raise ApiError("Too many messages, please wait a moment.", 429)

    security.use_message(tenant, client_ip, path)
    conv = load_conversation(tenant, conversation_id, "chat", visitor_id)
    if not conv.get("country") and country:
        conv["country"] = country

    reply = respond(tenant, conv, text, "chat")
    return {"conversation_id": conv["_id"], "reply": reply}
