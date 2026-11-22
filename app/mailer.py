"""Email campaigns and one-off emails from the platform admin (Email section), sent through Brevo or Resend.

    templates   mail_templates   designed from blocks (heading, text, image, button, video, divider, spacer) or raw HTML
    contacts    mail_contacts    _id = lower-case email; tags; status subscribed | unsubscribed | bounced | complained
    campaigns   mail_campaigns   a template sent to contacts with chosen tags, through one service, at most N a day
    messages    mail_messages    one per recipient: queued -> sending -> sent -> delivered / opened / clicked
                                                                          -> bounced / complained / failed
    inbox       inbound_emails   copies of mail received at @reyoz.com addresses (Cloudflare Email Worker)

The sending worker runs in the app process like the notification worker (app/notify.py), with the same atomic
claim, so two copies never send the same message. It respects:
  - each service's daily allowance (Brevo 300, Resend 100 on the free plans), counting the app's own emails too,
    and keeping a reserve so campaigns can never use up what sign-up codes and lead alerts need;
  - each campaign's own daily limit (warm-up);
  - the suppression list: unsubscribed, bounced and complained contacts are never emailed again.

Every campaign email carries an unsubscribe link and one-click unsubscribe headers (required by Gmail and Yahoo
for bulk senders). Delivery events (delivered, bounced, complained, opened, clicked) arrive by webhook.

Video can't play inside email anywhere that matters, so a video block is a thumbnail that opens the video."""
import base64
import hashlib
import hmac
import html as htmllib
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from email.utils import formataddr, parseaddr

import httpx
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from . import config, db, email_template, security

templates = db.db["mail_templates"]
contacts = db.db["mail_contacts"]
campaigns = db.db["mail_campaigns"]
messages = db.db["mail_messages"]
inbound = db.db["inbound_emails"]

PROVIDERS = ("brevo", "resend")
FREE_ALLOWANCE = {"brevo": 300, "resend": 100}
STATUSES = ("subscribed", "unsubscribed", "bounced", "complained")
SUPPRESSED = ("unsubscribed", "bounced", "complained")
EMAIL_RE = re.compile(r"^[^@\s<>\"',;]{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,24}$")
MAX_ATTEMPTS, BACKOFF = 4, [60, 600, 3600]
LEASE = timedelta(minutes=2)
PACE_S = 0.6                     # between sends: Resend allows 2 requests a second
BLOCK_TYPES = ("heading", "text", "image", "button", "video", "divider", "spacer")
VAR_RE = re.compile(r"\{\{\s*([a-z_]+)\s*(?:\|([^}]*))?\}\}")

DEFAULT_SETTINGS = {
    "from_name": config.BRAND_NAME or "Reyoz",
    "senders": ["news@reyoz.com", "hello@reyoz.com", "notify@reyoz.com"],
    "reply_to": "",
    # what each service may send per day for campaigns and one-off emails; the rest is kept for the app's own emails
    "caps": {"brevo": 250, "resend": 80},
    "footer": f"You're receiving this email from {config.BRAND_NAME or 'Reyoz'}. "
              "If you'd rather not hear from us, you can unsubscribe at any time.",
}


class MailError(ValueError):
    """A problem the admin can fix (bad address, empty template…), shown as is."""


def ensure_indexes():
    contacts.create_index([("tags", ASCENDING)])
    contacts.create_index([("status", ASCENDING)])
    messages.create_index([("status", ASCENDING), ("next_at", ASCENDING)])
    messages.create_index([("campaign_id", ASCENDING), ("to", ASCENDING)])
    messages.create_index([("provider_id", ASCENDING)], sparse=True)
    messages.create_index([("created_at", DESCENDING)])
    messages.create_index([("to", ASCENDING), ("sent_at", DESCENDING)])
    inbound.create_index([("received_at", DESCENDING)])


# ---------- settings ----------

def settings():
    doc = db.platform_settings.find_one({"_id": "mailer"}) or {}
    out = {**DEFAULT_SETTINGS, **{k: v for k, v in doc.items() if k in DEFAULT_SETTINGS}}
    out["caps"] = {**DEFAULT_SETTINGS["caps"], **(doc.get("caps") or {})}
    return out


def sender_domains():
    return {a.split("@")[1].lower() for a in [config.SMTP_FROM, config.RESEND_FROM] if a and "@" in a} or {"reyoz.com"}


def check_sender(addr):
    addr = (addr or "").strip().lower()
    if not EMAIL_RE.match(addr) or addr.split("@")[1] not in sender_domains():
        raise MailError(f"Send from an address on {', '.join(sorted(sender_domains()))} (the domain verified with Brevo and Resend)")
    return addr


def save_settings(new):
    cur = settings()
    if "from_name" in new:
        cur["from_name"] = _clean(new["from_name"], 60) or DEFAULT_SETTINGS["from_name"]
    if "senders" in new:
        if not isinstance(new["senders"], list) or len(new["senders"]) > 20:
            raise MailError("Up to 20 sender addresses")
        cur["senders"] = list(dict.fromkeys(check_sender(s) for s in new["senders"] if str(s).strip()))
    if "reply_to" in new:
        r = (new["reply_to"] or "").strip().lower()
        if r and not EMAIL_RE.match(r):
            raise MailError("The reply-to address doesn't look right")
        cur["reply_to"] = r
    if "footer" in new:
        cur["footer"] = _clean(new["footer"], 400) or DEFAULT_SETTINGS["footer"]
    if "caps" in new:
        caps = dict(cur["caps"])
        for p in PROVIDERS:
            if p in (new["caps"] or {}):
                v = new["caps"][p]
                if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 1_000_000:
                    raise MailError("Daily limits must be whole numbers")
                caps[p] = v
        cur["caps"] = caps
    db.platform_settings.update_one({"_id": "mailer"}, {"$set": {**cur, "updated_at": db.now()}}, upsert=True)
    return settings()


def configured():
    return {"brevo": bool(config.BREVO_API_KEY), "resend": bool(config.RESEND_API_KEY)}


def _day_start(t=None):
    t = t or db.now()
    return t.replace(hour=0, minute=0, second=0, microsecond=0)


def _tomorrow():
    return _day_start() + timedelta(days=1, minutes=5)


def used_today(provider):
    """Emails this service sent today (UTC): campaigns, one-off emails and the app's own emails."""
    start = _day_start()
    n = messages.count_documents({"provider": provider, "sent_at": {"$gte": start}})
    return n + db.outbox.count_documents({"via": provider, "sent_at": {"$gte": start}})


# ---------- templates ----------

def _clean(s, n):
    return re.sub(r"[ \t]+", " ", str(s or "")).strip()[:n]


def _url_ok(u, allow_empty=True):
    u = (u or "").strip()
    if not u:
        return allow_empty
    return bool(re.match(r"^(https?://|mailto:|tel:)[^\s<>\"]+$", u, re.I)) and len(u) <= 2000


def clean_blocks(blocks):
    if not isinstance(blocks, list) or len(blocks) > 60:
        raise MailError("A template can have up to 60 blocks")
    out = []
    for b in blocks:
        if not isinstance(b, dict) or b.get("type") not in BLOCK_TYPES:
            raise MailError("Unknown block in the template")
        t = b["type"]
        c = {"type": t}
        if t == "heading":
            c["text"] = _clean(b.get("text"), 200)
        elif t == "text":
            c["text"] = str(b.get("text") or "").replace("\r\n", "\n")[:5000]
        elif t in ("image", "video"):
            for k in ("url", "link", "thumbnail"):
                v = str(b.get(k) or "").strip()
                uploaded = k in ("url", "thumbnail") and re.fullmatch(r"/media/mail/[0-9a-f]{40}\.(png|jpg|gif|webp)", v)
                if v and not uploaded and not _url_ok(v):
                    raise MailError(f"The {t} block's {'address' if k == 'url' else k} must start with https://")
                c[k] = v
            if t == "image" and not c.get("url"):
                raise MailError("An image block needs an image (upload one or paste its address)")
            if t == "video" and not c.get("url"):
                raise MailError("A video block needs the video's address (YouTube, Vimeo, your website…)")
            c["alt"] = _clean(b.get("alt"), 200)
            c["caption"] = _clean(b.get("caption"), 200)
            w = b.get("width", 100)
            c["width"] = w if isinstance(w, int) and not isinstance(w, bool) and 20 <= w <= 100 else 100
        elif t == "button":
            c["label"] = _clean(b.get("label"), 60) or "Find out more"
            c["url"] = str(b.get("url") or "").strip()
            if not _url_ok(c["url"], allow_empty=False):
                raise MailError("A button needs a link starting with https://")
        elif t == "spacer":
            hgt = b.get("height", 24)
            c["height"] = hgt if isinstance(hgt, int) and not isinstance(hgt, bool) and 4 <= hgt <= 120 else 24
        out.append(c)
    return out


def clean_template(body):
    mode = body.get("mode") if body.get("mode") in ("blocks", "html") else "blocks"
    t = {"name": _clean(body.get("name"), 100), "subject": _clean(body.get("subject"), 200),
         "preheader": _clean(body.get("preheader"), 200), "label": _clean(body.get("label"), 30), "mode": mode}
    if not t["name"]:
        raise MailError("Give the template a name")
    if mode == "blocks":
        t["blocks"], t["html"] = clean_blocks(body.get("blocks") or []), ""
    else:
        t["html"], t["blocks"] = str(body.get("html") or "")[:300_000], []
        if not t["html"].strip():
            raise MailError("Paste the email's HTML")
    return t


def snapshot(t):
    return {k: t.get(k) for k in ("name", "subject", "preheader", "label", "mode", "blocks", "html")}


def _vars_for(email, name="", business="", extra=None):
    name = (name or "").strip()
    v = {"email": email, "name": name, "first_name": name.split(" ")[0] if name else "", "business": (business or "").strip()}
    v.update({k: str(x) for k, x in (extra or {}).items() if re.fullmatch(r"[a-z_]{1,30}", k)})
    return v


def fill(text, vars_, escape=False):
    """{{first_name}} / {{first_name|there}} (a fallback when the contact has no value)."""
    def rep(m):
        v = vars_.get(m.group(1)) or (m.group(2) or "").strip()
        return htmllib.escape(v) if escape else v
    return VAR_RE.sub(rep, str(text or ""))


def _youtube_thumb(url):
    m = re.search(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([\w-]{11})", url or "")
    return f"https://img.youtube.com/vi/{m.group(1)}/hqdefault.jpg" if m else ""


def _abs(url):
    u = (url or "").strip()
    return email_template.site() + u if u.startswith("/media/") else u


def _inline(text, vars_):
    """Text block: escape, **bold**, links, line breaks."""
    s = email_template._linkify(fill(text, vars_))
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return s.replace("\n", "<br>")


def _render_block(b, vars_):
    E, F = htmllib.escape, email_template.FONT
    t = b["type"]
    if t == "heading":
        return email_template._h1(fill(b.get("text"), vars_)) if b.get("text") else ""
    if t == "text":
        paras = [p for p in re.split(r"\n\s*\n", b.get("text") or "") if p.strip()]
        return "".join(email_template._p(_inline(p.strip(), vars_), raw=True) for p in paras)
    if t == "button":
        return email_template._buttons((fill(b["label"], vars_), fill(b["url"], vars_)))
    if t == "divider":
        return f'<div style="height:1px;background:{email_template.LINE};margin:8px 0 26px;line-height:1px;font-size:1px">&nbsp;</div>'
    if t == "spacer":
        return f'<div style="height:{b.get("height", 24)}px;line-height:1px;font-size:1px">&nbsp;</div>'
    if t in ("image", "video"):
        src = _abs(b.get("thumbnail") or _youtube_thumb(b.get("url")) if t == "video" else b.get("url"))
        link = fill(b.get("url") if t == "video" else b.get("link"), vars_)
        w = b.get("width", 100)
        alt = E(b.get("alt") or (b.get("caption") or ("Watch the video" if t == "video" else "")))
        if src:
            img = (f'<img src="{E(src)}" alt="{alt}" width="{int(528 * w / 100)}" style="display:block;width:{w}%;max-width:100%;'
                   f'height:auto;border:0;border-radius:10px;margin:0 auto">')
        else:   # a video with no thumbnail: a plain panel to click
            img = (f'<div style="background:{email_template.NAVY};border-radius:10px;padding:56px 0;text-align:center;'
                   f'font:600 16px {F};color:#fff">&#9654;&nbsp; Watch the video</div>')
        if link:
            img = f'<a href="{E(link)}" target="_blank" style="text-decoration:none">{img}</a>'
        cap = b.get("caption") or ""
        if t == "video":
            cap = cap or "Watch the video"
            cap_html = f'<a href="{E(link)}" style="color:{email_template.BLUE};text-decoration:none;font-weight:600">&#9654;&nbsp;{E(fill(cap, vars_))}</a>'
        else:
            cap_html = E(fill(cap, vars_))
        return (f'<div style="margin:4px 0 22px;text-align:center">{img}'
                + (f'<div style="font:13.5px/1.5 {F};color:{email_template.MUTED};margin-top:10px">{cap_html}</div>' if cap else "")
                + "</div>")
    return ""


def _text_block(b, vars_):
    t = b["type"]
    if t in ("heading", "text"):
        return fill(b.get("text"), vars_).replace("**", "").strip()
    if t == "button":
        return f"{fill(b['label'], vars_)}: {fill(b['url'], vars_)}"
    if t == "video":
        return f"{fill(b.get('caption') or 'Watch the video', vars_)}: {fill(b['url'], vars_)}"
    if t == "image" and b.get("link"):
        return f"{b.get('alt') or 'Link'}: {fill(b['link'], vars_)}"
    return ""


def unsub_token(email):
    e = base64.urlsafe_b64encode(email.lower().encode()).decode().rstrip("=")
    sig = hmac.new(security._master(), b"unsub:" + email.lower().encode(), hashlib.sha256).hexdigest()[:24]
    return f"{e}.{sig}"


def email_from_token(token):
    try:
        e, sig = token.split(".", 1)
        email = base64.urlsafe_b64decode(e + "=" * (-len(e) % 4)).decode()
    except (ValueError, UnicodeDecodeError):
        return None
    return email if hmac.compare_digest(unsub_token(email), f"{e}.{sig}") else None


def unsub_url(email):
    return f"{email_template.site()}/u/{unsub_token(email)}"


def render(snap, vars_, unsubscribe=True):
    """-> (subject, html, text) for one recipient."""
    st = settings()
    url = unsub_url(vars_["email"]) if unsubscribe else ""
    vars_ = {**vars_, "unsubscribe_url": url}
    subject = fill(snap.get("subject"), vars_) or "(no subject)"
    footer = st["footer"]
    if snap.get("mode") == "html":
        body = fill(snap.get("html"), vars_, escape=True)
        text = re.sub(r"\n{3,}", "\n\n", re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</tr>", "\n", body)))
        text = htmllib.unescape(text).strip()
        if unsubscribe and "/u/" not in body:
            foot = (f'<div style="font:12px/1.6 {email_template.FONT};color:{email_template.MUTED};text-align:center;padding:20px 12px">'
                    f'{htmllib.escape(footer)} <a href="{htmllib.escape(url)}" style="color:{email_template.INK2}">Unsubscribe</a></div>')
            body = re.sub(r"(?i)</body>", foot + "</body>", body, count=1) if re.search(r"(?i)</body>", body) else body + foot
        html = body
    else:
        blocks = snap.get("blocks") or []
        inner = "".join(_render_block(b, vars_) for b in blocks)
        preheader = fill(snap.get("preheader"), vars_) or next((fill(b.get("text"), vars_)[:140] for b in blocks if b["type"] == "text"), subject)
        reason = footer if unsubscribe else f"Sent by {config.BRAND_NAME or 'Reyoz'}."
        html = email_template.layout(fill(snap.get("label"), vars_), preheader, inner, reason)
        if unsubscribe:   # the layout escapes its footer text, so the link goes in after it
            html = html.replace("<br>\n    <a href=\"mailto:",
                                f' <a href="{htmllib.escape(url)}" style="color:{email_template.INK2}">Unsubscribe</a><br>\n    <a href="mailto:', 1)
        text = "\n\n".join(x for x in (_text_block(b, vars_) for b in blocks) if x)
    if unsubscribe:
        text += f"\n\n—\n{footer}\nUnsubscribe: {url}"
    return subject, html, text.strip()


# ---------- contacts ----------

def norm_email(e):
    e = (e or "").strip().strip("<>").lower()
    return e if EMAIL_RE.match(e) else None


def _tags(v):
    if isinstance(v, str):
        v = re.split(r"[;,|]", v)
    return sorted({re.sub(r"\s+", "-", str(t).strip().lower())[:30] for t in (v or []) if str(t).strip()})[:20]


def upsert_contact(c, source="manual"):
    email = norm_email(c.get("email"))
    if not email:
        raise MailError(f"Not an email address: {str(c.get('email'))[:80]}")
    now = db.now()
    st = c.get("status")
    upd = {"name": _clean(c.get("name"), 100), "business": _clean(c.get("business"), 120), "tags": _tags(c.get("tags")),
           "notes": _clean(c.get("notes"), 1000), "updated_at": now}
    if st in STATUSES:
        upd["status"] = st
    contacts.update_one({"_id": email}, {"$set": upd, "$setOnInsert": {"created_at": now, "source": source,
                        **({} if st in STATUSES else {"status": "subscribed"})}}, upsert=True)
    return contacts.find_one({"_id": email})


def import_csv(text, add_tags=None):
    """Lines of `email, name, business, tags` (a header row is skipped; tags separated by ; or |)."""
    import csv
    import io
    rows = list(csv.reader(io.StringIO(str(text or "")[:2_000_000])))
    if len(rows) > 5001:
        raise MailError("Up to 5,000 contacts at a time")
    added, updated, bad = 0, 0, []
    for r in rows:
        if not r or not "".join(r).strip():
            continue
        email = norm_email(r[0])
        if not email:
            if r[0].strip().lower() not in ("email", "e-mail", "email address"):
                bad.append(r[0][:80])
            continue
        existed = contacts.find_one({"_id": email}, {"tags": 1})
        tags = _tags((r[3] if len(r) > 3 else "")) + _tags(add_tags)
        if existed:
            tags = sorted(set(tags) | set(existed.get("tags") or []))
        upsert_contact({"email": email, "name": r[1] if len(r) > 1 else "", "business": r[2] if len(r) > 2 else "",
                        "tags": tags, "notes": (existed or {}).get("notes", "")}, source="import")
        updated += bool(existed)
        added += not existed
    return {"added": added, "updated": updated, "invalid": bad[:50], "invalid_count": len(bad)}


def audience_query(audience):
    q = {"status": "subscribed"}
    tags = _tags((audience or {}).get("tags"))
    if tags:
        q["tags"] = {"$all" if (audience or {}).get("match") == "all" else "$in": tags}
    return q


# ---------- queueing ----------

def _message(to, name, business, provider, sender, from_name, reply_to, campaign_id=None, snap=None, unsubscribe=True, extra=None):
    now = db.now()
    return {"_id": db.new_id("mm"), "campaign_id": campaign_id, "to": to, "vars": _vars_for(to, name, business, extra),
            "snapshot": snap, "unsubscribe": unsubscribe, "provider": provider, "from_email": sender, "from_name": from_name,
            "reply_to": reply_to, "status": "queued", "attempts": 0, "next_at": now, "created_at": now, "events": []}


def _check_provider(p):
    if p not in PROVIDERS:
        raise MailError("Choose Brevo or Resend")
    if not configured()[p]:
        raise MailError(f"{p.title()} isn't set up on this server (its API key is missing)")
    return p


def send_direct(to_list, snap, provider, sender, from_name=None, reply_to=None, unsubscribe=True, extra_headers=None):
    """One-off email to up to 50 addresses. -> {queued, skipped}."""
    _check_provider(provider)
    sender = check_sender(sender)
    st = settings()
    if not (snap.get("subject") or "").strip():
        raise MailError("Add a subject")
    if not isinstance(to_list, list) or not to_list or len(to_list) > 50:
        raise MailError("Send to between 1 and 50 addresses at a time")
    emails = []
    for raw in to_list:   # check every address first, so a typo never leaves half the list sent
        email = norm_email(raw)
        if not email:
            raise MailError(f"Not an email address: {str(raw)[:80]}")
        emails.append(email)
    queued, skipped = [], []
    for email in dict.fromkeys(emails):
        c = contacts.find_one({"_id": email}) or {}
        if c.get("status") in SUPPRESSED:
            skipped.append({"email": email, "reason": c["status"]})
            continue
        m = _message(email, c.get("name", ""), c.get("business", ""), provider, sender, from_name or st["from_name"],
                     reply_to or st["reply_to"], snap=snap, unsubscribe=unsubscribe)
        if extra_headers:
            m["headers"] = extra_headers
        messages.insert_one(m)
        queued.append(m["_id"])
    _wake.set()
    return {"queued": len(queued), "ids": queued, "skipped": skipped}


def start_campaign(cid):
    c = campaigns.find_one({"_id": cid})
    if not c:
        raise MailError("Campaign not found")
    if c["status"] != "draft":
        raise MailError("This campaign has already been started")
    _check_provider(c["provider"])
    check_sender(c["from_email"])
    t = templates.find_one({"_id": c.get("template_id")})
    if not t:
        raise MailError("Choose a template for this campaign")
    snap = snapshot(t)
    if not (snap.get("subject") or "").strip():
        raise MailError("The template has no subject")
    now, total = db.now(), 0
    batch = []
    for ct in contacts.find(audience_query(c.get("audience")), {"name": 1, "business": 1}):
        batch.append(_message(ct["_id"], ct.get("name"), ct.get("business"), c["provider"], c["from_email"], c["from_name"],
                              c.get("reply_to") or "", campaign_id=cid))
        total += 1
        if len(batch) >= 500:
            messages.insert_many(batch)
            batch = []
    if batch:
        messages.insert_many(batch)
    if not total:
        raise MailError("No subscribed contacts match this campaign's tags")
    campaigns.update_one({"_id": cid}, {"$set": {"status": "sending", "snapshot": snap, "started_at": now, "total": total}})
    _wake.set()
    return total


def set_campaign_state(cid, action):
    c = campaigns.find_one({"_id": cid})
    if not c:
        raise MailError("Campaign not found")
    if action == "pause" and c["status"] == "sending":
        messages.update_many({"campaign_id": cid, "status": "queued"}, {"$set": {"status": "held"}})
        campaigns.update_one({"_id": cid}, {"$set": {"status": "paused"}})
    elif action == "resume" and c["status"] == "paused":
        messages.update_many({"campaign_id": cid, "status": "held"}, {"$set": {"status": "queued", "next_at": db.now()}})
        campaigns.update_one({"_id": cid}, {"$set": {"status": "sending"}})
        _wake.set()
    elif action == "cancel" and c["status"] in ("sending", "paused"):
        messages.update_many({"campaign_id": cid, "status": {"$in": ["queued", "held"]}}, {"$set": {"status": "cancelled"}})
        campaigns.update_one({"_id": cid}, {"$set": {"status": "cancelled", "finished_at": db.now()}})
    else:
        raise MailError(f"Can't {action} a campaign that is {c['status']}")


def campaign_stats(cid):
    rows = messages.aggregate([{"$match": {"campaign_id": cid}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    by = {r["_id"]: r["n"] for r in rows}
    opened = messages.count_documents({"campaign_id": cid, "opened_at": {"$exists": True}})
    clicked = messages.count_documents({"campaign_id": cid, "clicked_at": {"$exists": True}})
    replied = messages.count_documents({"campaign_id": cid, "replied_at": {"$exists": True}})
    sent = sum(by.get(s, 0) for s in ("sent", "delivered", "opened", "clicked", "bounced", "complained"))
    return {"by_status": by, "sent": sent, "waiting": by.get("queued", 0) + by.get("held", 0) + by.get("sending", 0),
            "delivered": sum(by.get(s, 0) for s in ("delivered", "opened", "clicked")), "opened": opened, "clicked": clicked,
            "replied": replied, "bounced": by.get("bounced", 0), "complained": by.get("complained", 0),
            "failed": by.get("failed", 0), "skipped": by.get("skipped", 0)}


def resend_message(mid):
    m = messages.find_one({"_id": mid})
    if not m:
        raise MailError("Email not found")
    c = contacts.find_one({"_id": m["to"]}) or {}
    if c.get("status") in SUPPRESSED:
        raise MailError(f"{m['to']} is {c['status']}: they won't be emailed again")
    snap = m.get("snapshot") or (campaigns.find_one({"_id": m.get("campaign_id")}) or {}).get("snapshot")
    if not snap:
        raise MailError("This email's content is no longer available")
    _check_provider(m["provider"])
    copy = _message(m["to"], m["vars"].get("name"), m["vars"].get("business"), m["provider"], m["from_email"], m["from_name"],
                    m.get("reply_to"), snap=snap, unsubscribe=m.get("unsubscribe", True))
    copy["resent_from"] = mid
    messages.insert_one(copy)
    _wake.set()
    return copy["_id"]


def message_view(m):
    snap = m.get("snapshot") or (campaigns.find_one({"_id": m.get("campaign_id")}) or {}).get("snapshot") or {}
    subject, html, text = render(snap, m["vars"], m.get("unsubscribe", True)) if snap else (m.get("subject", ""), "", "")
    return {"subject": subject, "html": html, "text": text}


# ---------- the services ----------

class Permanent(Exception):
    pass


def provider_send(provider, sender, from_name, to, subject, html, text, reply_to=None, headers=None):
    """-> the service's message id. Raises Permanent (won't work if retried) or another error (retry)."""
    if provider == "brevo":
        payload = {"sender": {"name": from_name, "email": sender}, "to": [{"email": to}], "subject": subject,
                   "htmlContent": html, "textContent": text}
        if reply_to:
            payload["replyTo"] = {"email": reply_to}
        if headers:
            payload["headers"] = headers
        r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=20,
                       headers={"api-key": config.BREVO_API_KEY, "accept": "application/json"})
        key = "messageId"
    else:
        payload = {"from": formataddr((from_name, sender)), "to": [to], "subject": subject, "html": html, "text": text}
        if reply_to:
            payload["reply_to"] = reply_to
        if headers:
            payload["headers"] = headers
        r = httpx.post("https://api.resend.com/emails", json=payload, timeout=20,
                       headers={"Authorization": f"Bearer {config.RESEND_API_KEY}"})
        key = "id"
    if r.status_code >= 300:
        err = f"{provider.title()} {r.status_code}: {r.text[:300]}"
        raise (Permanent if 400 <= r.status_code < 500 and r.status_code != 429 else RuntimeError)(err)
    try:
        return str(r.json().get(key) or "")
    except ValueError:
        return ""


# ---------- the worker ----------

_wake, _stop = threading.Event(), threading.Event()
_thread = None


def _claim():
    now = db.now()
    return messages.find_one_and_update(
        {"$or": [{"status": "queued", "next_at": {"$lte": now}}, {"status": "sending", "lease_until": {"$lt": now}}]},
        {"$set": {"status": "sending", "lease_until": now + LEASE}, "$inc": {"attempts": 1}},
        sort=[("next_at", 1)], return_document=ReturnDocument.AFTER)


def _defer(q, why):
    messages.update_many({**q, "status": {"$in": ["queued", "sending"]}},
                         {"$set": {"status": "queued", "next_at": _tomorrow(), "deferred": why, "lease_until": None}})


def deliver(m):
    """Send one claimed message. -> True if it went out."""
    st = settings()
    p = m["provider"]
    c = contacts.find_one({"_id": m["to"]}) or {}
    if c.get("status") in SUPPRESSED:
        messages.update_one({"_id": m["_id"]}, {"$set": {"status": "skipped", "error": f"Contact is {c['status']}", "lease_until": None}})
        return False
    camp = campaigns.find_one({"_id": m["campaign_id"]}) if m.get("campaign_id") else None
    if camp and camp["status"] not in ("sending",):
        messages.update_one({"_id": m["_id"]}, {"$set": {"status": "held" if camp["status"] == "paused" else "cancelled", "lease_until": None}})
        return False
    if used_today(p) >= st["caps"].get(p, 0):
        _defer({"provider": p}, f"{p.title()}'s daily limit for campaigns reached ({st['caps'].get(p)})")
        return False
    if camp and camp.get("daily_limit"):
        if messages.count_documents({"campaign_id": camp["_id"], "sent_at": {"$gte": _day_start()}}) >= camp["daily_limit"]:
            _defer({"campaign_id": camp["_id"]}, f"Campaign's daily limit reached ({camp['daily_limit']})")
            return False
    snap = m.get("snapshot") or (camp or {}).get("snapshot")
    try:
        subject, html, text = render(snap, m["vars"], m.get("unsubscribe", True))
        headers = dict(m.get("headers") or {})
        if m.get("unsubscribe", True):
            url = unsub_url(m["to"])
            headers["List-Unsubscribe"] = f"<{url}>"
            headers["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        pid = provider_send(p, m["from_email"], m["from_name"], m["to"], subject, html, text, m.get("reply_to") or None, headers)
    except Exception as e:      # noqa: BLE001 - never leave a message "sending"
        final = isinstance(e, Permanent) or m.get("attempts", 1) >= MAX_ATTEMPTS
        upd = {"status": "failed" if final else "queued", "error": str(e)[:500], "lease_until": None}
        if not final:
            upd["next_at"] = db.now() + timedelta(seconds=BACKOFF[min(m.get("attempts", 1), len(BACKOFF)) - 1])
        messages.update_one({"_id": m["_id"]}, {"$set": upd})
        return False
    now = db.now()
    messages.update_one({"_id": m["_id"]}, {"$set": {"status": "sent", "sent_at": now, "subject": subject, "provider_id": pid,
                                                     "lease_until": None}, "$unset": {"error": "", "deferred": ""}})
    contacts.update_one({"_id": m["to"]}, {"$set": {"last_sent_at": now}})
    if camp and not messages.count_documents({"campaign_id": camp["_id"], "status": {"$in": ["queued", "held", "sending"]}}):
        campaigns.update_one({"_id": camp["_id"], "status": "sending"}, {"$set": {"status": "done", "finished_at": now}})
    return True


def work_once():
    n = 0
    while not _stop.is_set():
        m = _claim()
        if not m:
            break
        if deliver(m):
            n += 1
            _stop.wait(PACE_S)
    return n


def run_forever():
    while not _stop.is_set():
        try:
            work_once()
        except Exception as e:      # noqa: BLE001 - a database blip must not end the worker
            print(f"[mailer] worker error: {e}")
            _stop.wait(10)
        _wake.wait(15)
        _wake.clear()


def start():
    import os
    global _thread
    if os.environ.get("MAIL_WORKER", "thread") != "thread" or (_thread and _thread.is_alive()):
        return
    try:
        ensure_indexes()
    except Exception as e:      # noqa: BLE001
        print(f"[mailer] indexes: {e}")
    _stop.clear()
    _thread = threading.Thread(target=run_forever, name="mailer", daemon=True)
    _thread.start()


def stop(timeout=5):
    _stop.set()
    _wake.set()
    if _thread:
        _thread.join(timeout)


# ---------- delivery events (webhooks) ----------

_RANK = {"queued": 0, "sending": 0, "sent": 1, "delivered": 2, "opened": 3, "clicked": 4}
_FINAL = ("bounced", "complained", "failed")


def record_event(provider, provider_id, kind, email=None, at=None):
    """kind: delivered | opened | clicked | bounced | complained | delayed | unsubscribed."""
    if not provider_id:
        return False
    pid = provider_id.strip()
    m = messages.find_one({"provider": provider, "provider_id": {"$in": [pid, pid.strip("<>"), f"<{pid.strip('<>')}>"]}})
    if not m:
        return False
    at = at or db.now()
    upd, push = {}, {"events": {"$each": [{"type": kind, "at": at}], "$slice": -30}}
    if kind == "opened":
        upd.setdefault("opened_at", m.get("opened_at") or at)
    if kind == "clicked":
        upd["clicked_at"] = m.get("clicked_at") or at
        upd.setdefault("opened_at", m.get("opened_at") or at)
    if kind in ("bounced", "complained"):
        upd["status"] = kind
        contacts.update_one({"_id": m["to"]}, {"$set": {"status": kind, "updated_at": at},
                                               "$setOnInsert": {"tags": [], "name": "", "business": "", "created_at": at,
                                                                "source": "suppressed"}}, upsert=True)
    elif kind == "unsubscribed":
        unsubscribe(m["to"], how=f"{provider} unsubscribe")
    elif kind in _RANK and m["status"] not in _FINAL and _RANK.get(kind, 0) > _RANK.get(m["status"], 0):
        upd["status"] = kind
    messages.update_one({"_id": m["_id"]}, {"$set": upd, "$push": push} if upd else {"$push": push})
    return True


def verify_svix(secret, msg_id, timestamp, signature_header, body: bytes):
    """Resend signs webhooks the Svix way: HMAC-SHA256 of "id.timestamp.body" with the base64 secret after whsec_."""
    if not (secret and msg_id and timestamp and signature_header):
        return False
    try:
        if abs(time.time() - int(timestamp)) > 300:
            return False
        key = base64.b64decode(secret.split("_", 1)[1] if secret.startswith("whsec_") else secret)
    except (ValueError, TypeError):
        return False
    expected = base64.b64encode(hmac.new(key, f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256).digest()).decode()
    return any(hmac.compare_digest(expected, part.split(",", 1)[1]) for part in signature_header.split() if "," in part)


RESEND_EVENTS = {"email.delivered": "delivered", "email.opened": "opened", "email.clicked": "clicked", "email.bounced": "bounced",
                 "email.complained": "complained", "email.delivery_delayed": "delayed"}
BREVO_EVENTS = {"delivered": "delivered", "opened": "opened", "unique_opened": "opened", "click": "clicked",
                "hard_bounce": "bounced", "invalid_email": "bounced", "blocked": "bounced", "spam": "complained",
                "complaint": "complained", "unsubscribed": "unsubscribed", "soft_bounce": "delayed", "deferred": "delayed"}


# ---------- unsubscribe ----------

def unsubscribe(email, how="link"):
    email = norm_email(email)
    if not email:
        return False
    now = db.now()
    c = contacts.find_one({"_id": email})
    if c and c.get("status") in ("bounced", "complained"):
        return True
    contacts.update_one({"_id": email}, {"$set": {"status": "unsubscribed", "unsubscribed_at": now, "unsubscribed_how": how,
                                                  "updated_at": now},
                                         "$setOnInsert": {"tags": [], "name": "", "business": "", "created_at": now, "source": "unsubscribe"}},
                        upsert=True)
    messages.update_many({"to": email, "status": {"$in": ["queued", "held"]}}, {"$set": {"status": "skipped", "error": "Unsubscribed"}})
    return True


# ---------- received mail (Cloudflare Email Worker -> /api/mail/inbound) ----------

MAX_INBOUND = 15 * 1024 * 1024


def store_inbound(raw: bytes, envelope_to="", envelope_from=""):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    def addr(h):
        return parseaddr(str(msg.get(h) or ""))[1].lower()
    text_part = msg.get_body(preferencelist=("plain",))
    html_part = msg.get_body(preferencelist=("html",))
    def content(part):
        try:
            return part.get_content() if part else ""
        except (LookupError, ValueError):
            return part.get_payload(decode=True).decode("utf-8", "replace") if part else ""
    atts = [{"filename": a.get_filename() or "attachment", "type": a.get_content_type(),
             "size": len(a.get_payload(decode=True) or b"")} for a in msg.iter_attachments()][:30]
    sender = (envelope_from or addr("from") or "").lower()
    doc = {"_id": db.new_id("in"), "to": (envelope_to or addr("to")).lower(), "from": sender,
           "from_name": parseaddr(str(msg.get("from") or ""))[0][:120], "subject": str(msg.get("subject") or "")[:300],
           "text": content(text_part)[:200_000], "html": content(html_part)[:500_000], "attachments": atts,
           "message_id": str(msg.get("message-id") or "")[:300], "in_reply_to": str(msg.get("in-reply-to") or "")[:300],
           "date": str(msg.get("date") or "")[:80], "received_at": db.now(), "read": False, "size": len(raw)}
    inbound.insert_one(doc)
    # a reply to something we sent them: mark the latest email to that address as replied
    last = messages.find_one({"to": sender, "sent_at": {"$gte": db.now() - timedelta(days=90)}}, sort=[("sent_at", -1)])
    if last:
        messages.update_one({"_id": last["_id"]}, {"$set": {"replied_at": doc["received_at"]}})
    return doc["_id"]


# ---------- images for templates ----------

def store_image(data: bytes):
    """-> the image's address: on Cloudflare R2 when it's set up (app/r2.py), else /media/mail/<sha1>.<ext> on this
    server with a copy in the database (Render's disk is wiped on restart)."""
    from bson import Binary
    from .api.branding import MEDIA_DIR
    if len(data) > 3 * 1024 * 1024:
        raise MailError("Images can be up to 3 MB. Emails load faster with images under 500 KB.")
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        ext = "png"
    elif data[:3] == b"\xff\xd8\xff":
        ext = "jpg"
    elif data[:6] in (b"GIF87a", b"GIF89a"):
        ext = "gif"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ext = "webp"
    else:
        raise MailError("Upload a PNG, JPG, GIF or WEBP image")
    name = f"{hashlib.sha1(data).hexdigest()}.{ext}"
    from . import r2
    if r2.configured():   # Cloudflare R2: public, permanent, off the app server and its database
        return r2.put(f"mail/{name}", data, {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}[ext])
    folder = MEDIA_DIR / "mail"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    url = f"/media/mail/{name}"
    db.media_files.update_one({"_id": url}, {"$set": {"tenant_id": "mail", "data": Binary(data), "at": db.now()}}, upsert=True)
    return url


def to_json(doc):
    """JSON-safe copy (dates as ISO strings)."""
    if isinstance(doc, dict):
        return {k: to_json(v) for k, v in doc.items()}
    if isinstance(doc, list):
        return [to_json(v) for v in doc]
    if isinstance(doc, datetime):
        return (doc if doc.tzinfo else doc.replace(tzinfo=timezone.utc)).isoformat()
    return doc

