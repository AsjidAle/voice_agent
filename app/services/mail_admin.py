"""Platform admin email management service: templates, contacts, campaigns, logs, inbox, webhooks, and unsubscribe."""
import hmac
import html
import json
import os
import re

from app.http.controllers.base import ApiError, NotFound
from app.models import db
from app.services import mailer
from app.utils import config, email_template
from app.utils.common import audit

_UNSUB_GIF = bytes.fromhex(
    "47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b"
)
_MID_RE = re.compile(r"mm_[A-Za-z0-9]{1,30}")


def _env(name):
    return os.environ.get(name, "")


def _json(value):
    return mailer.to_json(value)


def _raise_mail_error(exc):
    raise ApiError(str(exc), 422) from exc


# ---------- overview & settings ----------

def overview_view():
    from app.utils import object_storage

    st = mailer.settings()
    base = (config.PUBLIC_URL or "").rstrip("/")

    usage = {}
    for provider in mailer.PROVIDERS:
        usage[provider] = {
            "today": mailer.used_today(provider),
            "cap": st["caps"][provider],
            "free": mailer.FREE_ALLOWANCE[provider],
        }

    return {
        "configured": mailer.configured(st),
        "keys": mailer.has_key(),
        "settings": st,
        "sender_domains": sorted(mailer.sender_domains()),
        "usage": usage,
        "webhooks": {
            "resend": f"{base}/api/mail/webhooks/resend",
            "brevo": f"{base}/api/mail/webhooks/brevo/<BREVO_WEBHOOK_TOKEN>",
            "inbound": f"{base}/api/mail/inbound",
        },
        "webhooks_ready": {
            "resend": bool(_env("RESEND_WEBHOOK_SECRET")),
            "brevo": bool(_env("BREVO_WEBHOOK_TOKEN")),
            "inbound": bool(_env("INBOUND_EMAIL_SECRET")),
        },
        "storage": object_storage.active(),
        "counts": {
            "contacts": mailer.contacts.count_documents({}),
            "subscribed": mailer.contacts.count_documents({"status": "subscribed"}),
            "templates": mailer.templates.count_documents({}),
            "unread": mailer.inbound.count_documents({"read": False}),
        },
    }


def save_settings(body, user):
    try:
        saved = mailer.save_settings(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    changed = {k: body.get(k) for k in ("senders", "caps", "off") if k in body}
    audit(user, "mail.settings", "mailer", changed)
    return saved


# ---------- templates ----------

def list_templates():
    rows = list(
        mailer.templates.find({}, {"name": 1, "subject": 1, "mode": 1, "updated_at": 1}).sort("updated_at", -1)
    )
    return {"templates": _json(rows)}


def get_template(tid):
    template = mailer.templates.find_one({"_id": tid})
    if not template:
        raise NotFound("Template not found")
    return _json(template)


def template_preview(tid):
    template = mailer.templates.find_one({"_id": tid})
    if not template:
        raise NotFound("Template not found")

    vars_map = mailer._vars_for("alex@example.com", "Alex Morgan", "Morgan Roofing")
    subject, html_doc, _ = mailer.render(mailer.snapshot(template), vars_map)
    return {
        "subject": subject,
        "html": html_doc.replace(email_template.site() + "/media/", "/media/"),
    }


def duplicate_template(tid):
    template = mailer.templates.find_one({"_id": tid})
    if not template:
        raise NotFound("Template not found")

    now = db.now()
    template.update(
        _id=db.new_id("mt"),
        name=(template.get("name") or "Template")[:90] + " (copy)",
        created_at=now,
        updated_at=now,
    )
    mailer.templates.insert_one(template)
    return _json(template)


def create_template(body, user):
    try:
        template = mailer.clean_template(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    now = db.now()
    template.update(_id=db.new_id("mt"), created_at=now, updated_at=now)
    mailer.templates.insert_one(template)
    audit(user, "mail.template.create", template["_id"], {"name": template["name"]})
    return _json(template)


def update_template(tid, body):
    try:
        template = mailer.clean_template(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    result = mailer.templates.update_one({"_id": tid}, {"$set": {**template, "updated_at": db.now()}})
    if not result.matched_count:
        raise NotFound("Template not found")

    return get_template(tid)


def delete_template(tid, user):
    if mailer.campaigns.find_one({"template_id": tid, "status": "draft"}):
        raise ApiError("A draft campaign uses this template. Change or delete the campaign first.", 409)

    mailer.templates.delete_one({"_id": tid})
    audit(user, "mail.template.delete", tid)
    return {"ok": True}


def preview_template_payload(body):
    try:
        cleaned = mailer.clean_template({**body, "name": body.get("name") or "Preview"})
        snap = mailer.snapshot(cleaned)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    email = mailer.norm_email(body.get("email")) or "alex@example.com"
    contact = mailer.contacts.find_one({"_id": email}) or {"name": "Alex Morgan", "business": "Morgan Roofing"}
    vars_map = mailer._vars_for(email, contact.get("name"), contact.get("business"))
    subject, html_doc, text = mailer.render(snap, vars_map, body.get("unsubscribe", True))

    return {
        "subject": subject,
        "html": html_doc.replace(email_template.site() + "/media/", "/media/"),
        "text": text,
    }


def upload_image(data):
    try:
        url = mailer.store_image(data)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    absolute = url if url.startswith("http") else email_template.site() + url
    return {"url": url, "absolute": absolute}


# ---------- contacts ----------

def _contacts_filter(q, tag, status, stage, market, source, check):
    filt = {}
    if q.strip():
        rx = re.escape(q.strip()[:80])
        filt["$or"] = [
            {"_id": {"$regex": rx, "$options": "i"}},
            {"name": {"$regex": rx, "$options": "i"}},
            {"business": {"$regex": rx, "$options": "i"}},
            {"city": {"$regex": rx, "$options": "i"}},
            {"website": {"$regex": rx, "$options": "i"}},
        ]
    if tag:
        filt["tags"] = tag[:30]
    if status in mailer.STATUSES:
        filt["status"] = status
    if stage and stage in mailer.STAGES:
        filt["stage"] = stage
    if market and market in mailer.MARKETS:
        filt["market"] = market
    if source:
        filt["lead_source"] = source[:40]
    if check in mailer.CHECKS:
        filt["email_check.status"] = check if check != "unknown" else {"$in": ["unknown", None]}
    return filt


def list_contacts(q="", tag="", status="", stage="", market="", source="", check="", page=0):
    filt = _contacts_filter(q, tag, status, stage, market, source, check)
    rows = list(mailer.contacts.find(filt).sort("updated_at", -1).skip(page * 100).limit(100))
    tags = sorted(t for t in mailer.contacts.distinct("tags") if t)
    used_sources = sorted(x for x in mailer.contacts.distinct("lead_source") if x)
    unchecked = mailer.contacts.count_documents(
        {"$or": [{"email_check": {"$exists": False}}, {"email_check.status": "unknown"}]}
    )

    return {
        "contacts": _json(rows),
        "total": mailer.contacts.count_documents(filt),
        "tags": tags,
        "page": page,
        "lead_sources": mailer.LEAD_SOURCES,
        "sources_used": used_sources,
        "unchecked": unchecked,
    }


def check_pending_contacts():
    pending = mailer.contacts.count_documents(
        {"$or": [{"email_check": {"$exists": False}}, {"email_check.status": "unknown"}]}
    )
    mailer.check_pending_later()
    return {"checking": pending}


def save_contact(body):
    try:
        contact = mailer.upsert_contact(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    status = (contact.get("email_check") or {}).get("status")
    if not status or status == "unknown":
        contact["email_check"] = mailer.check_email(contact["_id"])

    return _json(contact)


def delete_contact(email):
    normalized = email.lower()
    contact = mailer.contacts.find_one({"_id": normalized})
    if contact and contact.get("status") in mailer.SUPPRESSED:
        raise ApiError(
            f"{email} is {contact['status']}. Their record is kept so they're never emailed again.",
            409,
        )

    mailer.contacts.delete_one({"_id": normalized})
    return {"ok": True}


def import_contacts(body, user):
    status = body.get("status") if body.get("status") in mailer.EMAILABLE else "prospect"
    lead_source = str(body.get("lead_source") or "").strip()[:40] or None
    skip_duplicates = body.get("skip_duplicates", True) is not False

    try:
        result = mailer.import_csv(
            body.get("csv"),
            body.get("tags"),
            status=status,
            lead_source=lead_source,
            skip_duplicates=skip_duplicates,
        )
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    audit(
        user,
        "mail.contacts.import",
        "contacts",
        {
            "added": result["added"],
            "updated": result["updated"],
            "duplicates": result["duplicate_count"],
        },
    )
    return result


# ---------- campaigns ----------

def _clean_campaign_input(body):
    st = mailer.settings()
    aud_in = body.get("audience") or {}
    who = aud_in.get("who") if aud_in.get("who") in mailer.EMAILABLE else ""

    campaign = {
        "name": mailer._clean(body.get("name"), 120),
        "template_id": str(body.get("template_id") or ""),
        "provider": body.get("provider"),
        "from_email": body.get("from_email") or "",
        "from_name": mailer._clean(body.get("from_name"), 60) or st["from_name"],
        "reply_to": (body.get("reply_to") or "").strip().lower(),
        "audience": {
            "tags": mailer._tags(aud_in.get("tags")),
            "match": "all" if aud_in.get("match") == "all" else "any",
            "who": who,
            "sources": [str(x)[:40] for x in (aud_in.get("sources") or []) if x][:20],
        },
    }
    campaign.update(mailer.clean_tracking(body))

    daily_limit = body.get("daily_limit", 50)
    if not isinstance(daily_limit, int) or isinstance(daily_limit, bool) or not 1 <= daily_limit <= 100_000:
        raise mailer.MailError("The daily limit must be a whole number from 1")
    campaign["daily_limit"] = daily_limit

    if not campaign["name"]:
        raise mailer.MailError("Give the campaign a name")
    if campaign["provider"] not in mailer.PROVIDERS:
        raise mailer.MailError("Choose Brevo or Resend")

    campaign["from_email"] = mailer.check_sender(campaign["from_email"])
    if campaign["reply_to"] and not mailer.EMAIL_RE.match(campaign["reply_to"]):
        raise mailer.MailError("The reply-to address doesn't look right")
    if campaign["template_id"] and not mailer.templates.find_one({"_id": campaign["template_id"]}):
        raise mailer.MailError("That template no longer exists")

    return campaign


def list_campaigns():
    rows = list(mailer.campaigns.find({}, {"snapshot": 0}).sort("created_at", -1).limit(200))
    for campaign in rows:
        campaign["stats"] = mailer.campaign_stats(campaign["_id"])
    return {"campaigns": _json(rows)}


def get_campaign(cid):
    campaign = mailer.campaigns.find_one({"_id": cid}, {"snapshot": 0})
    if not campaign:
        raise NotFound("Campaign not found")

    campaign["stats"] = mailer.campaign_stats(cid)
    campaign["audience_count"] = mailer.contacts.count_documents(mailer.audience_query(campaign.get("audience")))
    if campaign["status"] != "draft":
        campaign["report"] = mailer.campaign_report(cid)
    return _json(campaign)


def create_campaign(body, user):
    try:
        campaign = _clean_campaign_input(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    campaign.update(
        _id=db.new_id("mc"),
        status="draft",
        created_at=db.now(),
        created_by=user.get("email"),
    )
    mailer.campaigns.insert_one(campaign)
    audit(user, "mail.campaign.create", campaign["_id"], {"name": campaign["name"]})
    return get_campaign(campaign["_id"])


def update_campaign(cid, body):
    current = mailer.campaigns.find_one({"_id": cid})
    if not current:
        raise NotFound("Campaign not found")

    if current["status"] != "draft":
        lim = body.get("daily_limit")
        valid_limit = isinstance(lim, int) and not isinstance(lim, bool) and 1 <= lim <= 100_000
        if not valid_limit:
            raise ApiError("Only the daily limit can change once a campaign has started", 409)

        mailer.campaigns.update_one({"_id": cid}, {"$set": {"daily_limit": lim}})
        mailer.messages.update_many(
            {"campaign_id": cid, "status": "queued", "deferred": {"$exists": True}},
            {"$set": {"next_at": db.now()}, "$unset": {"deferred": ""}},
        )
        mailer._wake.set()
        return get_campaign(cid)

    try:
        campaign = _clean_campaign_input(body)
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    mailer.campaigns.update_one({"_id": cid}, {"$set": campaign})
    return get_campaign(cid)


def delete_campaign(cid):
    campaign = mailer.campaigns.find_one({"_id": cid})
    if campaign and campaign["status"] not in ("draft",):
        raise ApiError("Only draft campaigns can be deleted. Cancel it instead, which keeps its record.", 409)

    mailer.campaigns.delete_one({"_id": cid})
    return {"ok": True}


def audience_count(tags="", match="any", who="", sources=""):
    aud = {
        "tags": tags,
        "match": match,
        "who": who,
        "sources": [x for x in sources.split(",") if x],
    }
    return {"count": mailer.contacts.count_documents(mailer.audience_query(aud))}


def test_campaign(cid, body):
    campaign = mailer.campaigns.find_one({"_id": cid})
    template = mailer.templates.find_one({"_id": (campaign or {}).get("template_id")})
    if not campaign or not template:
        raise ApiError("Choose a template for this campaign first", 422)

    snap = mailer.snapshot(template)
    snap["subject"] = "[Test] " + (snap.get("subject") or "")
    try:
        return mailer.send_direct(
            [body.get("to")],
            snap,
            campaign["provider"],
            campaign["from_email"],
            campaign["from_name"],
            campaign.get("reply_to"),
        )
    except mailer.MailError as exc:
        _raise_mail_error(exc)


def campaign_action(cid, action, user):
    try:
        if action == "start":
            count = mailer.start_campaign(cid)
            audit(user, "mail.campaign.start", cid, {"recipients": count})
        elif action in ("pause", "resume", "cancel"):
            mailer.set_campaign_state(cid, action)
            audit(user, f"mail.campaign.{action}", cid)
        else:
            raise NotFound("Unknown action")
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    return get_campaign(cid)


# ---------- one-off emails & sent log ----------

def _reply_headers(mid):
    cleaned = (mid or "").strip()
    if re.fullmatch(r"<[^<>\s]{3,250}>", cleaned):
        return {"In-Reply-To": cleaned, "References": cleaned}
    return None


def send_one_off(body, user):
    to = body.get("to")
    if isinstance(to, str):
        to = [x for x in re.split(r"[,;\s]+", to) if x]

    try:
        if body.get("template_id"):
            template = mailer.templates.find_one({"_id": body["template_id"]})
            if not template:
                raise mailer.MailError("That template no longer exists")
            snap = mailer.snapshot(template)
            if body.get("subject"):
                snap["subject"] = mailer._clean(body["subject"], 200)
        else:
            snap = mailer.snapshot(mailer.clean_template({**body, "name": "One-off"}))

        result = mailer.send_direct(
            to,
            snap,
            body.get("provider"),
            body.get("from_email"),
            body.get("from_name"),
            body.get("reply_to"),
            unsubscribe=body.get("unsubscribe", True) is not False,
            extra_headers=_reply_headers(body.get("in_reply_to")),
            tracking=mailer.clean_tracking(body),
        )
    except mailer.MailError as exc:
        _raise_mail_error(exc)

    audit(
        user,
        "mail.send",
        ",".join(to or [])[:200],
        {"queued": result["queued"], "provider": body.get("provider")},
    )
    return result


def list_messages(campaign_id="", status="", q="", page=0):
    filt = {}
    if campaign_id:
        filt["campaign_id"] = None if campaign_id == "direct" else campaign_id
    if status:
        filt["status"] = status[:20]
    if q.strip():
        filt["to"] = {"$regex": re.escape(q.strip().lower()[:80])}

    rows = list(
        mailer.messages.find(filt, {"snapshot": 0, "vars": 0})
        .sort("created_at", -1)
        .skip(page * 100)
        .limit(100)
    )
    campaign_ids = list({r.get("campaign_id") for r in rows} - {None})
    names = {
        c["_id"]: c["name"]
        for c in mailer.campaigns.find({"_id": {"$in": campaign_ids}}, {"name": 1})
    }
    for row in rows:
        row["campaign_name"] = names.get(row.get("campaign_id"), "")

    return {"messages": _json(rows), "total": mailer.messages.count_documents(filt)}


def get_message(mid):
    message = mailer.messages.find_one({"_id": mid})
    if not message:
        raise NotFound("Email not found")

    view = mailer.message_view(message)
    message.pop("snapshot", None)
    return _json({**message, **view})


def resend_message(mid):
    try:
        return {"id": mailer.resend_message(mid)}
    except mailer.MailError as exc:
        _raise_mail_error(exc)


def list_system_emails(page=0):
    """Outbox emails with verification codes and reset links redacted."""
    rows = list(db.outbox.find({"channel": "email"}, {"html": 0}).sort("at", -1).skip(page * 100).limit(100))
    for row in rows:
        row["subject"] = re.sub(r"\b\d{4,8}\b", "••••••", row.get("subject") or "")
        if row.get("kind") == "account":
            row["body"] = "(An account email: its text isn't shown, because it can hold a sign-in link or code.)"
            continue
        redacted = re.sub(r"\b\d{6}\b", "••••••", (row.get("body") or "")[:2000])
        row["body"] = re.sub(r"(token=|/reset[/?#])\S+", r"\1…", redacted)

    return {
        "emails": _json(rows),
        "total": db.outbox.count_documents({"channel": "email"}),
    }


# ---------- received mail & webhooks ----------

def list_inbox(to="", q="", unread=False, page=0):
    filt = {}
    if to:
        filt["to"] = to.lower()[:200]
    if unread:
        filt["read"] = False
    if q.strip():
        rx = re.escape(q.strip()[:80])
        filt["$or"] = [
            {"from": {"$regex": rx, "$options": "i"}},
            {"subject": {"$regex": rx, "$options": "i"}},
        ]

    rows = list(
        mailer.inbound.find(filt, {"html": 0, "text": 0})
        .sort("received_at", -1)
        .skip(page * 100)
        .limit(100)
    )
    addresses = sorted(a for a in mailer.inbound.distinct("to") if a)
    return {
        "emails": _json(rows),
        "total": mailer.inbound.count_documents(filt),
        "addresses": addresses,
        "unread": mailer.inbound.count_documents({"read": False}),
    }


def get_inbox(iid):
    doc = mailer.inbound.find_one({"_id": iid})
    if not doc:
        raise NotFound("Email not found")
    if not doc.get("read"):
        mailer.inbound.update_one({"_id": iid}, {"$set": {"read": True}})
    return _json(doc)


def mark_inbox_unread(iid):
    mailer.inbound.update_one({"_id": iid}, {"$set": {"read": False}})
    return {"ok": True}


def delete_inbox(iid):
    mailer.inbound.delete_one({"_id": iid})
    return {"ok": True}


def store_inbound_email(auth_header, raw_body, envelope_to, envelope_from):
    secret = _env("INBOUND_EMAIL_SECRET")
    got = (auth_header or "").removeprefix("Bearer ").strip()
    if not secret or not hmac.compare_digest(got, secret):
        raise ApiError("Not allowed", 401)
    if not raw_body or len(raw_body) > mailer.MAX_INBOUND:
        raise ApiError("Too large", 413)

    iid = mailer.store_inbound(raw_body, (envelope_to or "")[:200], (envelope_from or "")[:200])
    return {"ok": True, "id": iid}


def process_resend_webhook(headers, raw_body):
    verified = mailer.verify_svix(
        _env("RESEND_WEBHOOK_SECRET"),
        headers.get("svix-id"),
        headers.get("svix-timestamp"),
        headers.get("svix-signature"),
        raw_body,
    )
    if not verified:
        raise ApiError("Bad signature", 401)

    try:
        evt = json.loads(raw_body)
    except ValueError as exc:
        raise ApiError("Bad JSON", 400) from exc

    kind = mailer.RESEND_EVENTS.get(evt.get("type"))
    if kind:
        email_id = str((evt.get("data") or {}).get("email_id") or "")
        mailer.record_event("resend", email_id, kind)
    return {"ok": True}


def process_brevo_webhook(token, raw_body):
    secret = _env("BREVO_WEBHOOK_TOKEN")
    if not secret or not hmac.compare_digest(token, secret):
        raise ApiError("Not allowed", 401)

    try:
        evt = json.loads(raw_body)
    except ValueError as exc:
        raise ApiError("Bad JSON", 400) from exc

    events = evt if isinstance(evt, list) else [evt]
    for item in events:
        kind = mailer.BREVO_EVENTS.get(str(item.get("event") or ""))
        if kind:
            mid = str(item.get("message-id") or item.get("message_id") or "")
            mailer.record_event("brevo", mid, kind, item.get("email"))
    return {"ok": True}


# ---------- public unsubscribe & tracking ----------

def _render_unsub_page(title, body_html):
    esc = html.escape
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{esc(title)}</title><link rel="icon" href="/site/favicon.svg">
<style>body{{margin:0;background:#f2f4f8;font:16px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#0b1220}}
main{{max-width:460px;margin:12vh auto;padding:32px 28px;background:#fff;border:1px solid #e6eaf1;border-radius:14px}}
h1{{font-size:22px;margin:0 0 10px}}p{{color:#3d4657}}button{{font:600 15px inherit;background:#2563eb;color:#fff;border:0;border-radius:10px;padding:12px 18px;cursor:pointer}}</style>
</head><body><main><h1>{esc(title)}</h1>{body_html}</main></body></html>"""


def render_unsubscribe_page(token, m=""):
    email = mailer.email_from_token(token)
    if not email:
        return _render_unsub_page(
            "Link not recognised",
            "<p>This unsubscribe link isn't valid. Reply to any of our emails and we'll take you off the list.</p>",
        )

    brand = html.escape(config.BRAND_NAME or "us")
    action = f" action=?m={html.escape(m[:40])}" if _MID_RE.fullmatch(m) else ""
    body = (
        f"<p>Stop emails from {brand} to <b>{html.escape(email)}</b>?</p>"
        f'<form method="post"{action}><button type="submit">Unsubscribe</button></form>'
    )
    return _render_unsub_page("Unsubscribe", body)


def confirm_unsubscribe(token, m=""):
    email = mailer.email_from_token(token)
    if not email:
        raise NotFound("Link not recognised")

    mailer.unsubscribe(email, mid=m or None)
    return _render_unsub_page(
        "You're unsubscribed",
        f"<p>We won't send marketing emails to <b>{html.escape(email)}</b> again.</p>",
    )


def track_open(mid, user_agent):
    if _MID_RE.fullmatch(mid):
        try:
            mailer.track_open(mid, (user_agent or "")[:200])
        except Exception:  # noqa: BLE001 - the image must always load
            pass
    return _UNSUB_GIF


def resolve_click_target(mid, index):
    if _MID_RE.fullmatch(mid) and 0 <= index < 200:
        url = mailer.track_click(mid, index)
        if url:
            return url
    return email_template.site()
