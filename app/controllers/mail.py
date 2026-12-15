"""Platform admin email routes, inbound/delivery webhooks, unsubscribe pages, and open/click tracking."""
from typing import Any

from fastapi import Body, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.services import mail_admin
from app.utils.auth import platform_admin

P = "/api/platform/mail"


# ---------- overview and settings ----------

def overview(user=Depends(platform_admin)):
    return mail_admin.overview_view()


def put_settings(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.save_settings(body, user)


# ---------- templates ----------

def list_templates(user=Depends(platform_admin)):
    return mail_admin.list_templates()


def get_template(tid: str, user=Depends(platform_admin)):
    return mail_admin.get_template(tid)


def template_preview(tid: str, user=Depends(platform_admin)):
    return mail_admin.template_preview(tid)


def duplicate_template(tid: str, user=Depends(platform_admin)):
    return mail_admin.duplicate_template(tid)


def create_template(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.create_template(body, user)


def update_template(tid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.update_template(tid, body)


def delete_template(tid: str, user=Depends(platform_admin)):
    return mail_admin.delete_template(tid, user)


def preview(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.preview_template_payload(body)


async def upload_image(request: Request, user=Depends(platform_admin)):
    return mail_admin.upload_image(await request.body())


# ---------- contacts ----------

def list_contacts(
    q: str = "",
    tag: str = "",
    status: str = "",
    stage: str = "",
    market: str = "",
    source: str = "",
    check: str = "",
    page: int = Query(0, ge=0, le=10_000),
    user=Depends(platform_admin),
):
    return mail_admin.list_contacts(
        q=q,
        tag=tag,
        status=status,
        stage=stage,
        market=market,
        source=source,
        check=check,
        page=page,
    )


def check_contacts(user=Depends(platform_admin)):
    return mail_admin.check_pending_contacts()


def save_contact(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.save_contact(body)


def delete_contact(email: str, user=Depends(platform_admin)):
    return mail_admin.delete_contact(email)


def import_contacts(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.import_contacts(body, user)


# ---------- campaigns ----------

def list_campaigns(user=Depends(platform_admin)):
    return mail_admin.list_campaigns()


def get_campaign(cid: str, user=Depends(platform_admin)):
    return mail_admin.get_campaign(cid)


def create_campaign(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.create_campaign(body, user)


def update_campaign(cid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.update_campaign(cid, body)


def delete_campaign(cid: str, user=Depends(platform_admin)):
    return mail_admin.delete_campaign(cid)


def audience_count(
    tags: str = "",
    match: str = "any",
    who: str = "",
    sources: str = "",
    user=Depends(platform_admin),
):
    return mail_admin.audience_count(tags=tags, match=match, who=who, sources=sources)


def test_campaign(cid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.test_campaign(cid, body)


def campaign_action(cid: str, action: str, user=Depends(platform_admin)):
    return mail_admin.campaign_action(cid, action, user)


# ---------- one-off emails & sent log ----------

def send(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return mail_admin.send_one_off(body, user)


def list_messages(
    campaign_id: str = "",
    status: str = "",
    q: str = "",
    page: int = Query(0, ge=0, le=10_000),
    user=Depends(platform_admin),
):
    return mail_admin.list_messages(campaign_id=campaign_id, status=status, q=q, page=page)


def get_message(mid: str, user=Depends(platform_admin)):
    return mail_admin.get_message(mid)


def resend(mid: str, user=Depends(platform_admin)):
    return mail_admin.resend_message(mid)


def system_emails(page: int = Query(0, ge=0, le=10_000), user=Depends(platform_admin)):
    return mail_admin.list_system_emails(page=page)


# ---------- received mail & public webhooks ----------

def list_inbox(
    to: str = "",
    q: str = "",
    unread: bool = False,
    page: int = Query(0, ge=0, le=10_000),
    user=Depends(platform_admin),
):
    return mail_admin.list_inbox(to=to, q=q, unread=unread, page=page)


def get_inbox(iid: str, user=Depends(platform_admin)):
    return mail_admin.get_inbox(iid)


def mark_unread(iid: str, user=Depends(platform_admin)):
    return mail_admin.mark_inbox_unread(iid)


def delete_inbox(iid: str, user=Depends(platform_admin)):
    return mail_admin.delete_inbox(iid)


async def inbound(request: Request):
    return mail_admin.store_inbound_email(
        request.headers.get("authorization", ""),
        await request.body(),
        request.headers.get("x-envelope-to", ""),
        request.headers.get("x-envelope-from", ""),
    )


async def resend_webhook(request: Request):
    return mail_admin.process_resend_webhook(request.headers, await request.body())


async def brevo_webhook(token: str, request: Request):
    return mail_admin.process_brevo_webhook(token, await request.body())


# ---------- public: unsubscribe & tracking ----------

def unsubscribe_page(token: str, m: str = ""):
    return HTMLResponse(mail_admin.render_unsubscribe_page(token, m=m))


def unsubscribe_post(token: str, m: str = ""):
    return HTMLResponse(mail_admin.confirm_unsubscribe(token, m=m))


def track_open(mid: str, request: Request):
    gif = mail_admin.track_open(mid, request.headers.get("user-agent", ""))
    return Response(gif, media_type="image/gif", headers={"Cache-Control": "no-store, max-age=0"})


def track_click(mid: str, i: int):
    target = mail_admin.resolve_click_target(mid, i)
    return RedirectResponse(target, status_code=302)
