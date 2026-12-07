"""Platform admin › Email: templates, contacts, campaigns, one-off emails, the sent log, received mail (app/mailer.py).
Also the public endpoints: the unsubscribe page, delivery webhooks from Brevo and Resend, and received mail from the
Cloudflare Email Worker."""
import hmac
import html
import json
import re
from typing import Any

from fastapi import Body, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse

from .base import ApiRouter
from .. import config, db, mailer
from ..auth import platform_admin
from ..services.common import audit

router = ApiRouter()
P = "/api/platform/mail"


def _err(e):
    raise HTTPException(422, str(e))


def J(x):
    return mailer.to_json(x)


# ---------- overview and settings ----------

@router.get(f"{P}/overview")
def overview(user=Depends(platform_admin)):
    st = mailer.settings()
    base = (config.PUBLIC_URL or "").rstrip("/")
    return {"configured": mailer.configured(st), "keys": mailer.has_key(), "settings": st, "sender_domains": sorted(mailer.sender_domains()),
            "usage": {p: {"today": mailer.used_today(p), "cap": st["caps"][p], "free": mailer.FREE_ALLOWANCE[p]} for p in mailer.PROVIDERS},
            "webhooks": {"resend": f"{base}/api/mail/webhooks/resend", "brevo": f"{base}/api/mail/webhooks/brevo/<BREVO_WEBHOOK_TOKEN>",
                         "inbound": f"{base}/api/mail/inbound"},
            "webhooks_ready": {"resend": bool(config_env("RESEND_WEBHOOK_SECRET")), "brevo": bool(config_env("BREVO_WEBHOOK_TOKEN")),
                               "inbound": bool(config_env("INBOUND_EMAIL_SECRET"))},
            "storage": __import__("app.object_storage", fromlist=["object_storage"]).active(),
            "counts": {"contacts": mailer.contacts.count_documents({}), "subscribed": mailer.contacts.count_documents({"status": "subscribed"}),
                       "templates": mailer.templates.count_documents({}), "unread": mailer.inbound.count_documents({"read": False})}}


def config_env(name):
    import os
    return os.environ.get(name, "")


@router.put(f"{P}/settings")
def put_settings(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        st = mailer.save_settings(body)
    except mailer.MailError as e:
        _err(e)
    audit(user, "mail.settings", "mailer", {k: body.get(k) for k in ("senders", "caps", "off") if k in body})
    return st


# ---------- templates ----------

@router.get(f"{P}/templates")
def list_templates(user=Depends(platform_admin)):
    return {"templates": J(list(mailer.templates.find({}, {"name": 1, "subject": 1, "mode": 1, "updated_at": 1}).sort("updated_at", -1)))}


@router.get(f"{P}/templates/{{tid}}")
def get_template(tid: str, user=Depends(platform_admin)):
    t = mailer.templates.find_one({"_id": tid})
    if not t:
        raise HTTPException(404, "Template not found")
    return J(t)


@router.get(f"{P}/templates/{{tid}}/preview")
def template_preview(tid: str, user=Depends(platform_admin)):
    """The saved template for a sample contact, for gallery thumbnails."""
    t = mailer.templates.find_one({"_id": tid})
    if not t:
        raise HTTPException(404, "Template not found")
    from .. import email_template
    subject, html_, _ = mailer.render(mailer.snapshot(t), mailer._vars_for("alex@example.com", "Alex Morgan", "Morgan Roofing"))
    return {"subject": subject, "html": html_.replace(email_template.site() + "/media/", "/media/")}


@router.post(f"{P}/templates/{{tid}}/duplicate")
def duplicate_template(tid: str, user=Depends(platform_admin)):
    t = mailer.templates.find_one({"_id": tid})
    if not t:
        raise HTTPException(404, "Template not found")
    t.update(_id=db.new_id("mt"), name=(t.get("name") or "Template")[:90] + " (copy)", created_at=db.now(), updated_at=db.now())
    mailer.templates.insert_one(t)
    return J(t)


@router.post(f"{P}/templates")
def create_template(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        t = mailer.clean_template(body)
    except mailer.MailError as e:
        _err(e)
    t.update(_id=db.new_id("mt"), created_at=db.now(), updated_at=db.now())
    mailer.templates.insert_one(t)
    audit(user, "mail.template.create", t["_id"], {"name": t["name"]})
    return J(t)


@router.put(f"{P}/templates/{{tid}}")
def update_template(tid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        t = mailer.clean_template(body)
    except mailer.MailError as e:
        _err(e)
    r = mailer.templates.update_one({"_id": tid}, {"$set": {**t, "updated_at": db.now()}})
    if not r.matched_count:
        raise HTTPException(404, "Template not found")
    return get_template(tid, user)


@router.delete(f"{P}/templates/{{tid}}")
def delete_template(tid: str, user=Depends(platform_admin)):
    if mailer.campaigns.find_one({"template_id": tid, "status": "draft"}):
        raise HTTPException(409, "A draft campaign uses this template. Change or delete the campaign first.")
    mailer.templates.delete_one({"_id": tid})
    audit(user, "mail.template.delete", tid)
    return {"ok": True}


@router.post(f"{P}/preview")
def preview(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    """Render a template (saved or being edited) for a sample or real contact."""
    try:
        snap = mailer.snapshot(mailer.clean_template({**body, "name": body.get("name") or "Preview"}))
    except mailer.MailError as e:
        _err(e)
    email = mailer.norm_email(body.get("email")) or "alex@example.com"
    c = mailer.contacts.find_one({"_id": email}) or {"name": "Alex Morgan", "business": "Morgan Roofing"}
    subject, html_, text = mailer.render(snap, mailer._vars_for(email, c.get("name"), c.get("business")), body.get("unsubscribe", True))
    from .. import email_template
    # uploaded images are addressed on the public site in the email; the preview loads them from this server
    return {"subject": subject, "html": html_.replace(email_template.site() + "/media/", "/media/"), "text": text}


@router.post(f"{P}/images")
async def upload_image(request: Request, user=Depends(platform_admin)):
    data = await request.body()
    try:
        url = mailer.store_image(data)
    except mailer.MailError as e:
        _err(e)
    from .. import email_template
    return {"url": url, "absolute": url if url.startswith("http") else email_template.site() + url}


# ---------- contacts ----------

@router.get(f"{P}/contacts")
def list_contacts(q: str = "", tag: str = "", status: str = "", stage: str = "", market: str = "", source: str = "",
                  check: str = "", page: int = Query(0, ge=0, le=10_000), user=Depends(platform_admin)):
    f = {}
    if q.strip():
        rx = re.escape(q.strip()[:80])
        f["$or"] = [{"_id": {"$regex": rx, "$options": "i"}}, {"name": {"$regex": rx, "$options": "i"}},
                    {"business": {"$regex": rx, "$options": "i"}}, {"city": {"$regex": rx, "$options": "i"}},
                    {"website": {"$regex": rx, "$options": "i"}}]
    if tag:
        f["tags"] = tag[:30]
    if status in mailer.STATUSES:
        f["status"] = status
    if stage and stage in mailer.STAGES:
        f["stage"] = stage
    if market and market in mailer.MARKETS:
        f["market"] = market
    if source:
        f["lead_source"] = source[:40]
    if check in mailer.CHECKS:
        f["email_check.status"] = check if check != "unknown" else {"$in": ["unknown", None]}
    rows = list(mailer.contacts.find(f).sort("updated_at", -1).skip(page * 100).limit(100))
    tags = sorted(t for t in mailer.contacts.distinct("tags") if t)
    used = [x for x in mailer.contacts.distinct("lead_source") if x]
    return {"contacts": J(rows), "total": mailer.contacts.count_documents(f), "tags": tags, "page": page,
            "lead_sources": mailer.LEAD_SOURCES, "sources_used": sorted(used),
            "unchecked": mailer.contacts.count_documents({"$or": [{"email_check": {"$exists": False}}, {"email_check.status": "unknown"}]})}


@router.post(f"{P}/contacts/check")
def check_contacts(user=Depends(platform_admin)):
    """Check every contact's address that hasn't been checked yet (in the background)."""
    n = mailer.contacts.count_documents({"$or": [{"email_check": {"$exists": False}}, {"email_check.status": "unknown"}]})
    mailer.check_pending_later()
    return {"checking": n}


@router.put(f"{P}/contacts")
def save_contact(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        c = mailer.upsert_contact(body)
    except mailer.MailError as e:
        _err(e)
    if not (c.get("email_check") or {}).get("status") or c["email_check"]["status"] == "unknown":
        c["email_check"] = mailer.check_email(c["_id"])      # one address: check it now (a fraction of a second)
    return J(c)


@router.delete(f"{P}/contacts/{{email}}")
def delete_contact(email: str, user=Depends(platform_admin)):
    c = mailer.contacts.find_one({"_id": email.lower()})
    if c and c.get("status") in mailer.SUPPRESSED:
        # keep the record: deleting it would let a later import email them again
        raise HTTPException(409, f"{email} is {c['status']}. Their record is kept so they're never emailed again.")
    mailer.contacts.delete_one({"_id": email.lower()})
    return {"ok": True}


@router.post(f"{P}/contacts/import")
def import_contacts(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        r = mailer.import_csv(body.get("csv"), body.get("tags"),
                              status=body.get("status") if body.get("status") in mailer.EMAILABLE else "prospect",
                              lead_source=(str(body.get("lead_source") or "").strip()[:40] or None),
                              skip_duplicates=body.get("skip_duplicates", True) is not False)
    except mailer.MailError as e:
        _err(e)
    audit(user, "mail.contacts.import", "contacts", {"added": r["added"], "updated": r["updated"],
                                                     "duplicates": r["duplicate_count"]})
    return r


# ---------- campaigns ----------

def _campaign_in(body, existing=None):
    st = mailer.settings()
    c = {"name": mailer._clean(body.get("name"), 120), "template_id": str(body.get("template_id") or ""),
         "provider": body.get("provider"), "from_email": body.get("from_email") or "", "from_name": mailer._clean(body.get("from_name"), 60) or st["from_name"],
         "reply_to": (body.get("reply_to") or "").strip().lower(),
         "audience": {"tags": mailer._tags((body.get("audience") or {}).get("tags")),
                      "match": "all" if (body.get("audience") or {}).get("match") == "all" else "any",
                      # opted in only, prospects only, or both; optionally only some lead sources
                      "who": (body.get("audience") or {}).get("who") if (body.get("audience") or {}).get("who") in mailer.EMAILABLE else "",
                      "sources": [str(x)[:40] for x in ((body.get("audience") or {}).get("sources") or []) if x][:20]}}
    c.update(mailer.clean_tracking(body))
    lim = body.get("daily_limit", 50)
    if not isinstance(lim, int) or isinstance(lim, bool) or not 1 <= lim <= 100_000:
        raise mailer.MailError("The daily limit must be a whole number from 1")
    c["daily_limit"] = lim
    if not c["name"]:
        raise mailer.MailError("Give the campaign a name")
    if c["provider"] not in mailer.PROVIDERS:
        raise mailer.MailError("Choose Brevo or Resend")
    c["from_email"] = mailer.check_sender(c["from_email"])
    if c["reply_to"] and not mailer.EMAIL_RE.match(c["reply_to"]):
        raise mailer.MailError("The reply-to address doesn't look right")
    if c["template_id"] and not mailer.templates.find_one({"_id": c["template_id"]}):
        raise mailer.MailError("That template no longer exists")
    return c


@router.get(f"{P}/campaigns")
def list_campaigns(user=Depends(platform_admin)):
    rows = list(mailer.campaigns.find({}, {"snapshot": 0}).sort("created_at", -1).limit(200))
    for c in rows:
        c["stats"] = mailer.campaign_stats(c["_id"])
    return {"campaigns": J(rows)}


@router.get(f"{P}/campaigns/{{cid}}")
def get_campaign(cid: str, user=Depends(platform_admin)):
    c = mailer.campaigns.find_one({"_id": cid}, {"snapshot": 0})
    if not c:
        raise HTTPException(404, "Campaign not found")
    c["stats"] = mailer.campaign_stats(cid)
    c["audience_count"] = mailer.contacts.count_documents(mailer.audience_query(c.get("audience")))
    if c["status"] != "draft":
        c["report"] = mailer.campaign_report(cid)
    return J(c)


@router.post(f"{P}/campaigns")
def create_campaign(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    try:
        c = _campaign_in(body)
    except mailer.MailError as e:
        _err(e)
    c.update(_id=db.new_id("mc"), status="draft", created_at=db.now(), created_by=user.get("email"))
    mailer.campaigns.insert_one(c)
    audit(user, "mail.campaign.create", c["_id"], {"name": c["name"]})
    return get_campaign(c["_id"], user)


@router.put(f"{P}/campaigns/{{cid}}")
def update_campaign(cid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    cur = mailer.campaigns.find_one({"_id": cid})
    if not cur:
        raise HTTPException(404, "Campaign not found")
    if cur["status"] != "draft":
        lim = body.get("daily_limit")   # a running campaign can still be sped up or slowed down
        if isinstance(lim, int) and not isinstance(lim, bool) and 1 <= lim <= 100_000:
            mailer.campaigns.update_one({"_id": cid}, {"$set": {"daily_limit": lim}})
            mailer.messages.update_many({"campaign_id": cid, "status": "queued", "deferred": {"$exists": True}},
                                        {"$set": {"next_at": db.now()}, "$unset": {"deferred": ""}})
            mailer._wake.set()
            return get_campaign(cid, user)
        raise HTTPException(409, "Only the daily limit can change once a campaign has started")
    try:
        c = _campaign_in(body)
    except mailer.MailError as e:
        _err(e)
    mailer.campaigns.update_one({"_id": cid}, {"$set": c})
    return get_campaign(cid, user)


@router.delete(f"{P}/campaigns/{{cid}}")
def delete_campaign(cid: str, user=Depends(platform_admin)):
    c = mailer.campaigns.find_one({"_id": cid})
    if c and c["status"] not in ("draft",):
        raise HTTPException(409, "Only draft campaigns can be deleted. Cancel it instead, which keeps its record.")
    mailer.campaigns.delete_one({"_id": cid})
    return {"ok": True}


@router.get(f"{P}/audience")
def audience_count(tags: str = "", match: str = "any", who: str = "", sources: str = "", user=Depends(platform_admin)):
    aud = {"tags": tags, "match": match, "who": who, "sources": [x for x in sources.split(",") if x]}
    return {"count": mailer.contacts.count_documents(mailer.audience_query(aud))}


@router.post(f"{P}/campaigns/{{cid}}/test")
def test_campaign(cid: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    c = mailer.campaigns.find_one({"_id": cid})
    t = mailer.templates.find_one({"_id": (c or {}).get("template_id")})
    if not c or not t:
        raise HTTPException(422, "Choose a template for this campaign first")
    snap = mailer.snapshot(t)
    snap["subject"] = "[Test] " + (snap.get("subject") or "")
    try:
        return mailer.send_direct([body.get("to")], snap, c["provider"], c["from_email"], c["from_name"], c.get("reply_to"))
    except mailer.MailError as e:
        _err(e)


@router.post(f"{P}/campaigns/{{cid}}/{{action}}")
def campaign_action(cid: str, action: str, user=Depends(platform_admin)):
    try:
        if action == "start":
            n = mailer.start_campaign(cid)
            audit(user, "mail.campaign.start", cid, {"recipients": n})
        elif action in ("pause", "resume", "cancel"):
            mailer.set_campaign_state(cid, action)
            audit(user, f"mail.campaign.{action}", cid)
        else:
            raise HTTPException(404, "Unknown action")
    except mailer.MailError as e:
        _err(e)
    return get_campaign(cid, user)


# ---------- one-off emails ----------

@router.post(f"{P}/send")
def send(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    to = body.get("to")
    if isinstance(to, str):
        to = [x for x in re.split(r"[,;\s]+", to) if x]
    try:
        if body.get("template_id"):
            t = mailer.templates.find_one({"_id": body["template_id"]})
            if not t:
                raise mailer.MailError("That template no longer exists")
            snap = mailer.snapshot(t)
            if body.get("subject"):
                snap["subject"] = mailer._clean(body["subject"], 200)
        else:
            snap = mailer.snapshot(mailer.clean_template({**body, "name": "One-off"}))
        r = mailer.send_direct(to, snap, body.get("provider"), body.get("from_email"), body.get("from_name"),
                               body.get("reply_to"), unsubscribe=body.get("unsubscribe", True) is not False,
                               extra_headers=_reply_headers(body.get("in_reply_to")), tracking=mailer.clean_tracking(body))
    except mailer.MailError as e:
        _err(e)
    audit(user, "mail.send", ",".join(to or [])[:200], {"queued": r["queued"], "provider": body.get("provider")})
    return r


def _reply_headers(mid):
    mid = (mid or "").strip()
    return {"In-Reply-To": mid, "References": mid} if re.fullmatch(r"<[^<>\s]{3,250}>", mid) else None


# ---------- the sent log ----------

@router.get(f"{P}/messages")
def list_messages(campaign_id: str = "", status: str = "", q: str = "", page: int = Query(0, ge=0, le=10_000),
                  user=Depends(platform_admin)):
    f = {}
    if campaign_id:
        f["campaign_id"] = None if campaign_id == "direct" else campaign_id
    if status:
        f["status"] = status[:20]
    if q.strip():
        f["to"] = {"$regex": re.escape(q.strip().lower()[:80])}
    rows = list(mailer.messages.find(f, {"snapshot": 0, "vars": 0}).sort("created_at", -1).skip(page * 100).limit(100))
    names = {c["_id"]: c["name"] for c in mailer.campaigns.find({"_id": {"$in": list({r.get("campaign_id") for r in rows} - {None})}}, {"name": 1})}
    for r in rows:
        r["campaign_name"] = names.get(r.get("campaign_id"), "")
    return {"messages": J(rows), "total": mailer.messages.count_documents(f)}


@router.get(f"{P}/messages/{{mid}}")
def get_message(mid: str, user=Depends(platform_admin)):
    m = mailer.messages.find_one({"_id": mid})
    if not m:
        raise HTTPException(404, "Email not found")
    view = mailer.message_view(m)
    m.pop("snapshot", None)
    return J({**m, **view})


@router.post(f"{P}/messages/{{mid}}/resend")
def resend(mid: str, user=Depends(platform_admin)):
    try:
        return {"id": mailer.resend_message(mid)}
    except mailer.MailError as e:
        _err(e)


@router.get(f"{P}/system")
def system_emails(page: int = Query(0, ge=0, le=10_000), user=Depends(platform_admin)):
    """The app's own emails (sign-up codes, lead alerts…) from the notification queue. Codes are hidden."""
    rows = list(db.outbox.find({"channel": "email"}, {"html": 0}).sort("at", -1).skip(page * 100).limit(100))
    for r in rows:
        r["subject"] = re.sub(r"\b\d{4,8}\b", "••••••", r.get("subject") or "")
        if r.get("kind") == "account":      # resets, sign-up codes, setup links: may hold a sign-in link or code
            r["body"] = "(An account email: its text isn't shown, because it can hold a sign-in link or code.)"
            continue
        r["body"] = re.sub(r"\b\d{6}\b", "••••••", (r.get("body") or "")[:2000])
        r["body"] = re.sub(r"(token=|/reset[/?#])\S+", r"\1…", r["body"])
    return {"emails": J(rows), "total": db.outbox.count_documents({"channel": "email"})}


# ---------- received mail ----------

@router.get(f"{P}/inbox")
def list_inbox(to: str = "", q: str = "", unread: bool = False, page: int = Query(0, ge=0, le=10_000), user=Depends(platform_admin)):
    f = {}
    if to:
        f["to"] = to.lower()[:200]
    if unread:
        f["read"] = False
    if q.strip():
        rx = re.escape(q.strip()[:80])
        f["$or"] = [{"from": {"$regex": rx, "$options": "i"}}, {"subject": {"$regex": rx, "$options": "i"}}]
    rows = list(mailer.inbound.find(f, {"html": 0, "text": 0}).sort("received_at", -1).skip(page * 100).limit(100))
    return {"emails": J(rows), "total": mailer.inbound.count_documents(f), "addresses": sorted(a for a in mailer.inbound.distinct("to") if a),
            "unread": mailer.inbound.count_documents({"read": False})}


@router.get(f"{P}/inbox/{{iid}}")
def get_inbox(iid: str, user=Depends(platform_admin)):
    d = mailer.inbound.find_one({"_id": iid})
    if not d:
        raise HTTPException(404, "Email not found")
    if not d.get("read"):
        mailer.inbound.update_one({"_id": iid}, {"$set": {"read": True}})
    return J(d)


@router.post(f"{P}/inbox/{{iid}}/unread")
def mark_unread(iid: str, user=Depends(platform_admin)):
    mailer.inbound.update_one({"_id": iid}, {"$set": {"read": False}})
    return {"ok": True}


@router.delete(f"{P}/inbox/{{iid}}")
def delete_inbox(iid: str, user=Depends(platform_admin)):
    mailer.inbound.delete_one({"_id": iid})
    return {"ok": True}


# ---------- public: received mail from the Cloudflare Email Worker ----------

@router.post("/api/mail/inbound")
async def inbound(request: Request):
    secret = config_env("INBOUND_EMAIL_SECRET")
    got = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secret or not hmac.compare_digest(got, secret):
        raise HTTPException(401, "Not allowed")
    raw = await request.body()
    if not raw or len(raw) > mailer.MAX_INBOUND:
        raise HTTPException(413, "Too large")
    iid = mailer.store_inbound(raw, request.headers.get("x-envelope-to", "")[:200], request.headers.get("x-envelope-from", "")[:200])
    return {"ok": True, "id": iid}


# ---------- public: delivery events ----------

@router.post("/api/mail/webhooks/resend")
async def resend_webhook(request: Request):
    body = await request.body()
    h = request.headers
    if not mailer.verify_svix(config_env("RESEND_WEBHOOK_SECRET"), h.get("svix-id"), h.get("svix-timestamp"), h.get("svix-signature"), body):
        raise HTTPException(401, "Bad signature")
    try:
        evt = json.loads(body)
    except ValueError:
        raise HTTPException(400, "Bad JSON")
    kind = mailer.RESEND_EVENTS.get(evt.get("type"))
    if kind:
        mailer.record_event("resend", str((evt.get("data") or {}).get("email_id") or ""), kind)
    return {"ok": True}


@router.post("/api/mail/webhooks/brevo/{token}")
async def brevo_webhook(token: str, request: Request):
    secret = config_env("BREVO_WEBHOOK_TOKEN")
    if not secret or not hmac.compare_digest(token, secret):
        raise HTTPException(401, "Not allowed")
    try:
        evt = json.loads(await request.body())
    except ValueError:
        raise HTTPException(400, "Bad JSON")
    for e in evt if isinstance(evt, list) else [evt]:
        kind = mailer.BREVO_EVENTS.get(str(e.get("event") or ""))
        if kind:
            mailer.record_event("brevo", str(e.get("message-id") or e.get("message_id") or ""), kind, e.get("email"))
    return {"ok": True}


# ---------- public: unsubscribe ----------

def _page(title, body):
    e = html.escape
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{e(title)}</title><link rel="icon" href="/site/favicon.svg">
<style>body{{margin:0;background:#f2f4f8;font:16px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#0b1220}}
main{{max-width:460px;margin:12vh auto;padding:32px 28px;background:#fff;border:1px solid #e6eaf1;border-radius:14px}}
h1{{font-size:22px;margin:0 0 10px}}p{{color:#3d4657}}button{{font:600 15px inherit;background:#2563eb;color:#fff;border:0;border-radius:10px;padding:12px 18px;cursor:pointer}}</style>
</head><body><main><h1>{e(title)}</h1>{body}</main></body></html>""")


@router.get("/u/{token}", include_in_schema=False)
def unsubscribe_page(token: str, m: str = ""):
    email = mailer.email_from_token(token)
    if not email:
        return _page("Link not recognised", "<p>This unsubscribe link isn't valid. Reply to any of our emails and we'll take you off the list.</p>")
    # a button rather than unsubscribing on open: mail scanners open links and would unsubscribe people by mistake
    return _page("Unsubscribe", f"<p>Stop emails from {html.escape(config.BRAND_NAME or 'us')} to <b>{html.escape(email)}</b>?</p>"
                 f'<form method="post"{f" action=?m={html.escape(m[:40])}" if re.fullmatch(r"mm_[A-Za-z0-9]{1,30}", m) else ""}><button type="submit">Unsubscribe</button></form>')


@router.post("/u/{token}", include_in_schema=False)
def unsubscribe_post(token: str, m: str = ""):
    """The button above, and one-click unsubscribe from Gmail / Yahoo (List-Unsubscribe-Post)."""
    email = mailer.email_from_token(token)
    if not email:
        raise HTTPException(404, "Link not recognised")
    mailer.unsubscribe(email, mid=m or None)
    return _page("You're unsubscribed", f"<p>We won't send marketing emails to <b>{html.escape(email)}</b> again.</p>")


# ---------- public: our own open and click tracking ----------

_GIF = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")


@router.get("/t/o/{mid}.gif", include_in_schema=False)
def track_open(mid: str, request: Request):
    from fastapi.responses import Response
    if re.fullmatch(r"mm_[A-Za-z0-9]{1,30}", mid):
        try:
            mailer.track_open(mid, request.headers.get("user-agent", "")[:200])
        except Exception:      # noqa: BLE001 - the image must always load
            pass
    return Response(_GIF, media_type="image/gif", headers={"Cache-Control": "no-store, max-age=0"})


@router.get("/t/c/{mid}/{i}", include_in_schema=False)
def track_click(mid: str, i: int):
    from fastapi.responses import RedirectResponse
    from .. import email_template
    url = mailer.track_click(mid, i) if re.fullmatch(r"mm_[A-Za-z0-9]{1,30}", mid) and 0 <= i < 200 else None
    # only ever to a link we put in that email ourselves: never an open redirect
    return RedirectResponse(url or email_template.site(), status_code=302)
