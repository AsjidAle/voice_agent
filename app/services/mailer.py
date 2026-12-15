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

from app.utils import config, email_template, security
from app.models import db

templates = db.db["mail_templates"]
contacts = db.db["mail_contacts"]
campaigns = db.db["mail_campaigns"]
messages = db.db["mail_messages"]
inbound = db.db["inbound_emails"]

PROVIDERS = ("brevo", "resend")
FREE_ALLOWANCE = {"brevo": 300, "resend": 100}
# subscribed: asked to hear from us (opted in); prospect: a business we found ourselves (cold, e.g. Google Maps)
STATUSES = ("subscribed", "prospect", "unsubscribed", "bounced", "complained")
EMAILABLE = ("subscribed", "prospect")
# where a contact came from (a preset key, or the admin's own words)
LEAD_SOURCES = {"google_maps": "Google Maps", "website": "Their website", "referral": "Referral", "social": "Social media",
                "ads": "Their ads (Meta, Google)", "directory": "Directory (Checkatrade, Yelp…)", "event": "Event", "import": "Import",
                "manual": "Added by me", "other": "Other"}
CHECKS = ("valid", "risky", "invalid", "unknown")
STAGES = ("lead", "contacted", "demo_sent", "replied", "booked", "won", "lost")
MARKETS = ("US", "UK")
SUPPRESSED = ("unsubscribed", "bounced", "complained")
EMAIL_RE = re.compile(r"^[^@\s<>\"',;]{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,24}$")
MAX_ATTEMPTS, BACKOFF = 4, [60, 600, 3600]
LEASE = timedelta(minutes=2)
PACE_S = 0.6                     # between sends: Resend allows 2 requests a second
BLOCK_TYPES = ("heading", "text", "image", "button", "buttons", "video", "columns", "divider", "spacer", "html")
VAR_RE = re.compile(r"\{\{\s*([a-z_]+)\s*(?:\|([^}]*))?\}\}")

DEFAULT_SETTINGS = {
    "from_name": config.BRAND_NAME or "Reyoz",
    "senders": ["news@reyoz.com", "hello@reyoz.com", "notify@reyoz.com"],
    "reply_to": "",
    # what each service may send per day for campaigns and one-off emails; the rest is kept for the app's own emails
    "caps": {"brevo": 250, "resend": 80},
    # services switched off here (their key stays on the server): nothing goes out through them, the app's own
    # emails included (app/notify.py), and whatever was queued for one goes out through the other
    "off": [],
    "footer": f"You're receiving this email from {config.BRAND_NAME or 'Reyoz'}. "
              "If you'd rather not hear from us, you can unsubscribe at any time.",
}


class MailError(ValueError):
    """A problem the admin can fix (bad address, empty template…), shown as is."""


def ensure_indexes():
    contacts.create_index([("tags", ASCENDING)])
    contacts.create_index([("status", ASCENDING)])
    contacts.create_index([("stage", ASCENDING)])
    contacts.create_index([("market", ASCENDING)])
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
    if "off" in new:
        off = [p for p in PROVIDERS if p in (new["off"] or [])]
        if any(has_key().values()) and not any(has_key()[p] and p not in off for p in PROVIDERS):
            raise MailError("Keep at least one service on: the app's own emails (sign-in codes, alerts) need one")
        cur["off"] = off
    db.platform_settings.update_one({"_id": "mailer"}, {"$set": {**cur, "updated_at": db.now()}}, upsert=True)
    return settings()


def has_key():
    """Services whose API key is on the server."""
    return {"brevo": bool(config.BREVO_API_KEY), "resend": bool(config.RESEND_API_KEY)}


def configured(st=None):
    """Services that can send: the key is on the server and they aren't switched off in Settings."""
    off = (st or settings()).get("off") or []
    return {p: ok and p not in off for p, ok in has_key().items()}


def route(provider, st=None):
    """The service to send through: the one asked for, or the other one while it's switched off or has no key."""
    on = configured(st)
    if on.get(provider):
        return provider
    return next((p for p in PROVIDERS if on[p]), provider)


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


_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
FONTS = {"system": "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif",
         "arial": "Arial,Helvetica,sans-serif", "helvetica": "'Helvetica Neue',Helvetica,Arial,sans-serif",
         "verdana": "Verdana,Geneva,sans-serif", "trebuchet": "'Trebuchet MS',Tahoma,sans-serif",
         "georgia": "Georgia,'Times New Roman',serif", "times": "'Times New Roman',Times,serif"}
# the same design as our own emails (app/email_template.py): the logo centred on a light grey page, a white card
DEFAULT_STYLE = {"layout": "designed", "bg": "#f4f5f7", "card": "#ffffff", "text": "#3d4657", "heading": "#0b1220",
                 "accent": "#2563eb", "button_text": "#ffffff", "link": "#2563eb", "font": "system", "header": "plain",
                 "header_bg": "#0a1129", "logo_url": "", "logo_width": 140, "radius": 4}


def _uploaded(v):
    return bool(re.fullmatch(r"/media/mail/[0-9a-f]{40}\.(png|jpg|gif|webp)", v or ""))


def _img_ok(v):
    return _uploaded(v) or _url_ok(v, allow_empty=False)


def _num(v, lo, hi, default):
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else default


def _pick(v, options, default):
    return v if v in options else default


def clean_style(st):
    st = st if isinstance(st, dict) else {}
    out = dict(DEFAULT_STYLE)
    for k in ("bg", "card", "text", "heading", "accent", "button_text", "link", "header_bg"):
        if _COLOR.match(str(st.get(k) or "")):
            out[k] = st[k].lower()
    out["layout"] = _pick(st.get("layout"), ("designed", "personal"), "designed")
    out["font"] = _pick(st.get("font"), FONTS, "system")
    out["header"] = _pick(st.get("header"), ("plain", "brand", "logo", "none"), "plain")
    logo = str(st.get("logo_url") or "").strip()
    if logo and not _img_ok(logo):
        raise MailError("The logo must be an uploaded image or an https:// address")
    out["logo_url"] = logo
    out["logo_width"] = _num(st.get("logo_width"), 40, 300, 140)
    out["radius"] = _num(st.get("radius"), 0, 24, DEFAULT_STYLE["radius"])
    return out


def _common(b, c):
    if _COLOR.match(str(b.get("bg") or "")):
        c["bg"] = b["bg"].lower()
    c["align"] = _pick(b.get("align"), ("left", "center", "right"), c.get("align") or "left")
    c["pad"] = _num(b.get("pad"), 0, 60, 0)
    return c


def clean_blocks(blocks):
    if not isinstance(blocks, list) or len(blocks) > 80:
        raise MailError("A template can have up to 80 blocks")
    out = []
    for b in blocks:
        if not isinstance(b, dict) or b.get("type") not in BLOCK_TYPES:
            raise MailError("Unknown block in the template")
        t = b["type"]
        c = {"type": t}
        if t == "heading":
            c["text"] = _clean(b.get("text"), 300)
            c["size"] = _pick(b.get("size"), ("large", "medium", "small"), "large")
            if _COLOR.match(str(b.get("color") or "")):
                c["color"] = b["color"].lower()
        elif t == "text":
            c["text"] = str(b.get("text") or "").replace("\r\n", "\n")[:8000]
            c["size"] = _pick(b.get("size"), ("small", "normal", "large"), "normal")
            if _COLOR.match(str(b.get("color") or "")):
                c["color"] = b["color"].lower()
        elif t in ("image", "video"):
            c["url"] = str(b.get("url") or "").strip()
            c["link"] = str(b.get("link") or "").strip()
            c["thumbnail"] = str(b.get("thumbnail") or "").strip()
            if t == "image" and not _img_ok(c["url"]):
                raise MailError("An image block needs an image (upload one or paste its https:// address)")
            if t == "video" and not _url_ok(c["url"], allow_empty=False):
                raise MailError("A video block needs the video's https:// address (YouTube, Vimeo, your website…)")
            if c["link"] and not _url_ok(c["link"]):
                raise MailError("An image's link must start with https://")
            if c["thumbnail"] and not _img_ok(c["thumbnail"]):
                raise MailError("A video thumbnail must be an uploaded image or an https:// address")
            c["poster"] = str(b.get("poster") or "") if _img_ok(str(b.get("poster") or "")) else ""
            c["poster_src"] = str(b.get("poster_src") or "")[:2000]
            c["alt"] = _clean(b.get("alt"), 200)
            c["caption"] = _clean(b.get("caption"), 300)
            c["width"] = _num(b.get("width"), 10, 100, 100)
            c["round"] = bool(b.get("round", True))
            c["align"] = "center"
        elif t in ("button", "buttons"):
            items = b.get("items") if t == "buttons" else [{"label": b.get("label"), "url": b.get("url")}]
            if not isinstance(items, list) or not 1 <= len(items) <= 4:
                raise MailError("A button row can have 1 to 4 buttons")
            c["type"], c["items"] = "buttons", []
            for it in items:
                it = it if isinstance(it, dict) else {}
                url = str(it.get("url") or "").strip()
                if not _url_ok(url, allow_empty=False):
                    raise MailError("Every button needs a link starting with https://")
                item = {"label": _clean(it.get("label"), 60) or "Find out more", "url": url,
                        "style": _pick(it.get("style"), ("solid", "outline"), "solid")}
                if _COLOR.match(str(it.get("color") or "")):
                    item["color"] = it["color"].lower()
                c["items"].append(item)
            c["align"] = "center" if t == "button" else None
        elif t == "columns":
            c["image"] = str(b.get("image") or "").strip()
            if c["image"] and not _img_ok(c["image"]):
                raise MailError("The image beside the text must be uploaded or an https:// address")
            c["link"] = str(b.get("link") or "").strip()
            if c["link"] and not _url_ok(c["link"]):
                raise MailError("The image link must start with https://")
            c["side"] = _pick(b.get("side"), ("left", "right"), "left")
            c["heading"] = _clean(b.get("heading"), 200)
            c["text"] = str(b.get("text") or "")[:3000]
            c["button_label"] = _clean(b.get("button_label"), 60)
            c["button_url"] = str(b.get("button_url") or "").strip()
            if c["button_label"] and not _url_ok(c["button_url"], allow_empty=False):
                raise MailError("The button beside the image needs a link starting with https://")
        elif t == "divider":
            c["color"] = b["color"].lower() if _COLOR.match(str(b.get("color") or "")) else "#e6eaf1"
            c["thickness"] = _num(b.get("thickness"), 1, 6, 1)
        elif t == "spacer":
            c["height"] = _num(b.get("height"), 4, 160, 24)
        elif t == "html":
            c["html"] = str(b.get("html") or "")[:50_000]
        out.append(_common(b, c))
    return out


def clean_template(body):
    mode = body.get("mode") if body.get("mode") in ("blocks", "html") else "blocks"
    t = {"name": _clean(body.get("name"), 100), "subject": _clean(body.get("subject"), 200),
         "preheader": _clean(body.get("preheader"), 200), "label": _clean(body.get("label"), 30), "mode": mode,
         "style": clean_style(body.get("style"))}
    if not t["name"]:
        raise MailError("Give the template a name")
    if mode == "blocks":
        t["blocks"], t["html"] = clean_blocks(body.get("blocks") or []), ""
        for b in t["blocks"]:
            if b["type"] == "video":
                _video_poster(b)
    else:
        t["html"], t["blocks"] = str(body.get("html") or "")[:300_000], []
        if not t["html"].strip():
            raise MailError("Paste the email's HTML")
    return t


def snapshot(t):
    return {k: t.get(k) for k in ("name", "subject", "preheader", "label", "mode", "blocks", "html", "style")}


def _vars_for(email, name="", business="", extra=None):
    name = (name or "").strip()
    v = {"email": email, "name": name, "first_name": name.split(" ")[0] if name else "", "business": (business or "").strip()}
    v.update({k: str(x) for k, x in (extra or {}).items() if re.fullmatch(r"[a-z_]{1,30}", k) and x})
    return v


def fill(text, vars_, escape=False):
    """{{first_name}} / {{first_name|there}} (a fallback when the contact has no value)."""
    def rep(m):
        v = vars_.get(m.group(1)) or (m.group(2) or "").strip()
        return htmllib.escape(v) if escape else v
    return VAR_RE.sub(rep, str(text or ""))


# ---------- video thumbnails with a play button ----------

def _youtube_thumb(url):
    m = re.search(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})", url or "")
    return f"https://img.youtube.com/vi/{m.group(1)}/hqdefault.jpg" if m else ""


def _vimeo_thumb(url):
    if not re.match(r"^https?://(www\.|player\.)?vimeo\.com/", url or ""):
        return ""
    try:
        r = httpx.get("https://vimeo.com/api/oembed.json", params={"url": url, "width": 640}, timeout=6)
        return str(r.json().get("thumbnail_url") or "") if r.status_code == 200 else ""
    except (httpx.HTTPError, ValueError):
        return ""


def _fetch_image(src):
    """Bytes of a thumbnail we may fetch: our own uploads (on this server, R2 or S3), YouTube and Vimeo images only
    (never any address)."""
    from urllib.parse import urlparse
    from app.utils import object_storage
    if _uploaded(src):
        doc = db.media_files.find_one({"_id": src})
        return bytes(doc["data"]) if doc else None
    host = (urlparse(src).hostname or "").lower()
    if not (src.startswith("https://") and host in {"img.youtube.com", "i.ytimg.com", "i.vimeocdn.com"} | object_storage.public_hosts()):
        return None
    try:
        r = httpx.get(src, timeout=8, follow_redirects=False)
        return r.content if r.status_code == 200 and len(r.content) < 5_000_000 else None
    except httpx.HTTPError:
        return None


def play_poster(data):
    """A thumbnail with a play button drawn on it (email apps can't play video; this tells people to click)."""
    import io
    from PIL import Image, ImageDraw
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.width > 1200:
        im = im.resize((1200, int(im.height * 1200 / im.width)))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = max(28, min(im.width, im.height) // 7)
    cx, cy = im.width // 2, im.height // 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(0, 0, 0, 150), outline=(255, 255, 255, 230), width=max(3, r // 12))
    t = r * 0.45
    d.polygon([(cx - t * 0.7, cy - t), (cx - t * 0.7, cy + t), (cx + t, cy)], fill=(255, 255, 255, 245))
    out = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=86, optimize=True)
    return buf.getvalue()


def _video_poster(b):
    """Set b["poster"]: the thumbnail (uploaded, or YouTube's / Vimeo's own) with a play button. Cached by source."""
    src = b.get("thumbnail") or _youtube_thumb(b["url"])
    if not src and b.get("poster_src") == b["url"] and b.get("poster"):
        return
    src = src or _vimeo_thumb(b["url"])
    if not src:
        b["poster"] = ""
        return
    if b.get("poster") and b.get("poster_src") == src:
        return
    cached = db.db["mail_posters"].find_one({"_id": src})
    if cached:
        b["poster"], b["poster_src"] = cached["url"], src
        return
    data = _fetch_image(src)
    if not data:
        b["poster"], b["poster_src"] = "", ""
        return
    try:
        url = store_image(play_poster(data))
    except Exception:      # noqa: BLE001 - a bad image just means no play button
        b["poster"], b["poster_src"] = "", ""
        return
    db.db["mail_posters"].update_one({"_id": src}, {"$set": {"url": url, "at": db.now()}}, upsert=True)
    b["poster"], b["poster_src"] = url, src


# ---------- rendering ----------

def _abs(url):
    u = (url or "").strip()
    return email_template.site() + u if u.startswith("/media/") else u


def _md(text, vars_, link_color):
    """Text block formatting: **bold**, *italic*, [label](https://…), bare links, line breaks; values escaped."""
    E = htmllib.escape
    s = fill(text, vars_)
    links = []

    def keep(m):
        url = m.group(2).strip()
        if not _url_ok(url, allow_empty=False):
            return m.group(0)
        links.append(f'<a href="{E(url)}" style="color:{link_color};text-decoration:underline">{E(m.group(1))}</a>')
        return f"\x00{len(links) - 1}\x00"
    s = re.sub(r"\[([^\]\n]{1,200})\]\((\S{1,2000}?)\)", keep, s)
    s = E(s)
    s = re.sub(r"(?<![\"'=\w])(https?://[^\s<>\"\x00]+)",
               lambda m: f'<a href="{m.group(1).rstrip(".,)")}" style="color:{link_color}">{m.group(1).rstrip(".,)")}</a>{m.group(1)[len(m.group(1).rstrip(".,)")):]}', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], s)
    return s


_BULLET = re.compile(r"^\s*([-•*]|\d+[.)])\s+")


def _paras(text, vars_, st, size, color, align):
    F = FONTS[st["font"]]
    px = {"small": 14, "normal": 16, "large": 18}[size]
    out = []
    for para in [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]:
        lines = para.strip().split("\n")
        if all(_BULLET.match(ln) for ln in lines):
            tag = "ol" if re.match(r"^\s*\d", lines[0]) else "ul"
            items = "".join('<li style="margin:0 0 6px">' + _md(_BULLET.sub("", ln), vars_, st["link"]) + "</li>" for ln in lines)
            out.append(f'<{tag} style="margin:0 0 18px;padding-left:22px;font:{px}px/1.6 {F};color:{color};text-align:left">{items}</{tag}>')
        else:
            html_ = "<br>".join(_md(ln, vars_, st["link"]) for ln in lines)
            out.append(f'<p style="margin:0 0 18px;font:{px}px/1.65 {F};color:{color};text-align:{align}">{html_}</p>')
    return "".join(out)


def _button_html(it, st, vars_):
    E, F = htmllib.escape, FONTS[st["font"]]
    color = it.get("color") or st["accent"]
    solid = it.get("style") != "outline"
    bg, fg = (color, st["button_text"]) if solid else ("transparent", color)
    r = min(st["radius"], 12)
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="display:inline-table;margin:4px 6px">'
            f'<tr><td style="border-radius:{r}px;background:{bg};border:2px solid {color}">'
            f'<a href="{E(fill(it["url"], vars_))}" target="_blank" style="display:inline-block;padding:12px 24px;font:600 15px/1.2 {F};'
            f'color:{fg};text-decoration:none;border-radius:{r}px">{E(fill(it["label"], vars_))}</a></td></tr></table>')


def _media_html(b, st, vars_):
    E = htmllib.escape
    t = b["type"]
    if t == "video":
        src = b.get("poster") or b.get("thumbnail") or _youtube_thumb(b["url"])
        link = b["url"]
    else:
        src, link = b["url"], b.get("link")
    w = b.get("width", 100)
    radius = st["radius"] if b.get("round", True) else 0
    alt = E(fill(b.get("alt") or b.get("caption") or ("Play the video" if t == "video" else ""), vars_))
    if src:
        img = (f'<img src="{E(_abs(src))}" alt="{alt}" width="{int(528 * w / 100)}" style="display:block;width:{w}%;max-width:100%;'
               f'height:auto;border:0;border-radius:{radius}px;margin:0 auto">')
    else:
        img = (f'<div style="background:{st["header_bg"]};border-radius:{radius}px;padding:60px 0;text-align:center;'
               f'font:600 17px {FONTS[st["font"]]};color:#fff">&#9654;&nbsp; Play the video</div>')
    if link:
        img = f'<a href="{E(fill(link, vars_))}" target="_blank" style="text-decoration:none">{img}</a>'
    cap = fill(b.get("caption") or ("Watch the video" if t == "video" else ""), vars_)
    cap_html = ""
    if cap:
        inner = (f'<a href="{E(fill(link, vars_))}" style="color:{st["link"]};text-decoration:none;font-weight:600">&#9654;&nbsp;{E(cap)}</a>'
                 if t == "video" else E(cap))
        cap_html = f'<div style="font:13.5px/1.5 {FONTS[st["font"]]};color:{email_template.MUTED};margin-top:10px;text-align:center">{inner}</div>'
    return f'<div style="margin:2px 0 22px;text-align:center">{img}{cap_html}</div>'


def _render_block(b, vars_, st):
    E, F = htmllib.escape, FONTS[st["font"]]
    t = b["type"]
    align = b.get("align") or "left"
    if t == "heading":
        size = {"large": 28, "medium": 22, "small": 18}[b.get("size", "large")]
        html_ = (f'<h1 style="margin:0 0 16px;font:700 {size}px/1.25 {F};letter-spacing:-.3px;color:{b.get("color") or st["heading"]};'
                 f'text-align:{align}">{E(fill(b.get("text"), vars_))}</h1>') if b.get("text") else ""
    elif t == "text":
        html_ = _paras(b.get("text"), vars_, st, b.get("size", "normal"), b.get("color") or st["text"], align)
    elif t == "buttons":
        html_ = f'<div style="margin:6px 0 22px;text-align:{b.get("align") or "center"}">' + "".join(_button_html(i, st, vars_) for i in b["items"]) + "</div>"
    elif t in ("image", "video"):
        html_ = _media_html(b, st, vars_)
    elif t == "columns":
        img = ""
        if b.get("image"):
            img = f'<img src="{E(_abs(b["image"]))}" alt="" width="240" style="display:block;width:100%;max-width:240px;height:auto;border:0;border-radius:{st["radius"]}px">'
            if b.get("link"):
                img = f'<a href="{E(fill(b["link"], vars_))}" target="_blank">{img}</a>'
        txt = ""
        if b.get("heading"):
            txt += f'<h2 style="margin:0 0 10px;font:700 19px/1.3 {F};color:{st["heading"]}">{E(fill(b["heading"], vars_))}</h2>'
        txt += _paras(b.get("text"), vars_, st, "normal", st["text"], "left")
        if b.get("button_label"):
            txt += _button_html({"label": b["button_label"], "url": b["button_url"]}, st, vars_)
        cells = [f'<td class="col" width="46%" valign="top" style="padding:0 12px 12px 0">{img}</td>',
                 f'<td class="col" width="54%" valign="top" style="padding:0 0 12px 12px">{txt}</td>']
        if b.get("side") == "right":
            cells.reverse()
        html_ = f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 14px"><tr>{"".join(cells)}</tr></table>'
    elif t == "divider":
        html_ = f'<div style="height:{b.get("thickness", 1)}px;background:{b.get("color", "#e6eaf1")};margin:8px 0 26px;line-height:1px;font-size:1px">&nbsp;</div>'
    elif t == "spacer":
        html_ = f'<div style="height:{b.get("height", 24)}px;line-height:1px;font-size:1px">&nbsp;</div>'
    elif t == "html":
        html_ = fill(b.get("html"), vars_, escape=True)
    else:
        html_ = ""
    if b.get("bg") or b.get("pad"):
        pad = b.get("pad") or 18
        html_ = f'<div style="background:{b.get("bg") or "transparent"};padding:{pad}px {pad}px {max(pad - 18, 0)}px;border-radius:{min(st["radius"], 12)}px;margin:0 0 18px">{html_}</div>'
    return html_


def _text_block(b, vars_):
    t = b["type"]
    if t == "heading":
        return fill(b.get("text"), vars_).strip()
    if t == "text":
        s = re.sub(r"\[([^\]\n]+)\]\((\S+?)\)", r"\1 (\2)", fill(b.get("text"), vars_))
        return s.replace("**", "").strip()
    if t == "buttons":
        return "\n".join(f"{fill(i['label'], vars_)}: {fill(i['url'], vars_)}" for i in b["items"])
    if t == "video":
        return f"{fill(b.get('caption') or 'Watch the video', vars_)}: {fill(b['url'], vars_)}"
    if t == "image" and b.get("link"):
        return f"{b.get('alt') or 'Link'}: {fill(b['link'], vars_)}"
    if t == "columns":
        parts = [fill(b.get("heading"), vars_), fill(b.get("text"), vars_)]
        if b.get("button_label"):
            parts.append(f"{fill(b['button_label'], vars_)}: {fill(b['button_url'], vars_)}")
        return "\n".join(p for p in parts if p).strip()
    if t == "html":
        return htmllib.unescape(re.sub(r"<[^>]+>", " ", fill(b.get("html"), vars_))).strip()
    return ""


def _layout(st, preheader, inner, footer_html):
    E, F = htmllib.escape, FONTS[st["font"]]
    site = email_template.site()
    brand = E(config.BRAND_NAME or "Reyoz")
    pre = (f'<div style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;mso-hide:all">{E(preheader)}'
           + "&#8199;&#65279;&#847;" * 12 + "</div>") if preheader else ""
    head_css = ('<style>@media (max-width:520px){.card{padding:26px 20px 24px!important}.col{display:block!important;width:100%!important;'
                'padding:0 0 14px!important}h1{font-size:24px!important}}</style>')
    if st["layout"] == "personal":   # looks like a normal email from a person: no frame, no header, no colours
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'{head_css}</head><body style="margin:0;padding:0;background:#ffffff">{pre}'
                f'<div style="max-width:600px;padding:16px;font:15px/1.6 {F};color:#222222">{inner}{footer_html}</div></body></html>')
    r = st["radius"]
    if st["header"] == "plain":      # the Reyoz mark and name, centred above the card
        top, card_r = f'<tr><td align="center" style="padding:0 0 22px">{email_template.logo_row(F)}</td></tr>', f"{r}px"
    elif st["header"] == "brand":
        top = (f'<tr><td style="background:{st["header_bg"]};border-radius:{r}px {r}px 0 0;border-top:3px solid {st["accent"]};padding:20px 28px">'
               f'<a href="{E(site)}" style="text-decoration:none"><img src="{E(site)}/site/favicon-192.png" width="30" height="30" alt="" '
               f'style="display:inline-block;vertical-align:middle;border:0;border-radius:8px"><span style="display:inline-block;vertical-align:middle;'
               f'margin-left:10px;font:700 19px/1 {F};letter-spacing:-.3px;color:#ffffff">{brand}</span></a></td></tr>')
        card_r = f"0 0 {r}px {r}px"
    elif st["header"] == "logo" and st.get("logo_url"):
        top = (f'<tr><td align="center" style="padding:0 0 18px"><img src="{E(_abs(st["logo_url"]))}" width="{st["logo_width"]}" alt="{brand}" '
               f'style="display:block;width:{st["logo_width"]}px;max-width:100%;height:auto;border:0"></td></tr>')
        card_r = f"{r}px"
    else:
        top, card_r = "", f"{r}px"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="x-apple-disable-message-reformatting"><meta name="color-scheme" content="light"><title>{brand}</title>{head_css}</head>
<body style="margin:0;padding:0;background:{st['bg']};-webkit-text-size-adjust:100%">{pre}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{st['bg']}"><tr><td align="center" style="padding:28px 12px 36px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px">{top}
<tr><td class="card" style="background:{st['card']};border-radius:{card_r};padding:36px 36px 30px;text-align:left">{inner}</td></tr>
<tr><td style="padding:22px 12px 0;font:12.5px/1.65 {F};color:{email_template.MUTED};text-align:center">{footer_html}</td></tr>
</table></td></tr></table></body></html>"""


def _footer(st, url, unsubscribe, personal):
    E = htmllib.escape
    s = settings()
    if personal:
        return (f'<p style="margin:26px 0 0;font-size:12px;color:#8a8f98">{E(s["footer"])} '
                f'<a href="{E(url)}" style="color:#8a8f98">Unsubscribe</a></p>') if unsubscribe else ""
    entity, address = E(config.LEGAL_ENTITY or config.BRAND_NAME or ""), E(config.LEGAL_ADDRESS or "")
    parts = [E(s["footer"]) + (f' <a href="{E(url)}" style="color:{email_template.INK2}">Unsubscribe</a>' if unsubscribe else "")]
    parts.append(f'<a href="{E(email_template.site())}" style="color:{email_template.INK2};text-decoration:none">{E(email_template.site().replace("https://", ""))}</a>')
    parts.append(email_template.legal_lines())
    return "<br>".join(parts)


def render(snap, vars_, unsubscribe=True, unsub_link=None):
    """-> (subject, html, text) for one recipient."""
    st_ = settings()
    url = (unsub_link or unsub_url(vars_["email"])) if unsubscribe else ""
    vars_ = {**vars_, "unsubscribe_url": url}
    subject = fill(snap.get("subject"), vars_) or "(no subject)"
    style = clean_style(snap.get("style"))
    footer = st_["footer"]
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
        inner = "".join(_render_block(b, vars_, style) for b in blocks)
        preheader = fill(snap.get("preheader"), vars_)
        html = _layout(style, preheader, inner, _footer(style, url, unsubscribe, style["layout"] == "personal"))
        text = "\n\n".join(x for x in (_text_block(b, vars_) for b in blocks) if x)
    if unsubscribe:
        text += f"\n\n—\n{footer}\nUnsubscribe: {url}"
    return subject, html, text.strip()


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


def unsub_url(email, mid=None):
    return f"{email_template.site()}/u/{unsub_token(email)}" + (f"?m={mid}" if mid else "")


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
    phone = re.sub(r"[^\d+() -]", "", str(c.get("phone") or ""))[:30].strip()
    website = _clean(c.get("website"), 200)
    city = _clean(c.get("city"), 80)
    market = _clean(c.get("market") or "US", 10).upper()
    if market not in MARKETS:
        market = "US"
    ad_source = _clean(c.get("ad_source"), 60)
    ad_url = _clean(c.get("ad_url"), 500)
    ad_offer = _clean(c.get("ad_offer"), 200)
    lead_source = _clean(c.get("lead_source"), 40)
    if lead_source.lower().replace(" ", "_") in LEAD_SOURCES:
        lead_source = lead_source.lower().replace(" ", "_")
    stage = _clean(c.get("stage") or "lead", 30).lower()
    if stage not in STAGES:
        stage = "lead"
    upd = {"name": _clean(c.get("name"), 100), "business": _clean(c.get("business"), 120), "tags": _tags(c.get("tags")),
           "phone": phone, "details": str(c.get("details") or "").strip()[:2000],
           "notes": _clean(c.get("notes"), 1000), "website": website, "city": city, "market": market,
           "ad_source": ad_source, "ad_url": ad_url, "ad_offer": ad_offer, "stage": stage,
           "updated_at": now}
    if lead_source or "lead_source" in c:
        upd["lead_source"] = lead_source
    if st in STATUSES:
        upd["status"] = st
    contacts.update_one({"_id": email}, {"$set": upd, "$setOnInsert": {"created_at": now, "source": source,
                        **({} if st in STATUSES else {"status": c.get("default_status") if c.get("default_status") in EMAILABLE else "prospect"})}},
                        upsert=True)
    return contacts.find_one({"_id": email})


# ---------- email check: can this address receive mail? ----------

DISPOSABLE = {"mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org", "yopmail.com",
              "trashmail.com", "sharklasers.com", "getnada.com", "dispostable.com", "maildrop.cc", "fakeinbox.com"}
_domain_cache = {}      # domain -> (checked_at, status, reason)


def _check_domain(domain):
    import time as _t
    hit = _domain_cache.get(domain)
    if hit and _t.time() - hit[0] < 6 * 3600:
        return hit[1], hit[2]
    import dns.exception
    import dns.resolver
    r = dns.resolver.Resolver()
    r.lifetime = r.timeout = 4
    try:
        r.resolve(domain, "MX")
        out = ("valid", "Can receive email")
    except dns.resolver.NXDOMAIN:
        out = ("invalid", "This domain doesn't exist")
    except dns.resolver.NoAnswer:
        try:
            r.resolve(domain, "A")
            out = ("risky", "The domain has no mail server listed")
        except Exception:      # noqa: BLE001
            out = ("invalid", "The domain can't receive email")
    except (dns.resolver.NoNameservers, dns.exception.Timeout):
        out = ("unknown", "Couldn't check right now")
    except Exception:      # noqa: BLE001
        out = ("unknown", "Couldn't check right now")
    if out[0] != "unknown":
        _domain_cache[domain] = (_t.time(), *out)
    return out


def check_email(email):
    """-> {"status": valid|risky|invalid|unknown, "reason", "checked_at"} and stores it on the contact."""
    e = norm_email(email)
    if not e:
        res = ("invalid", "Not a valid email address")
    else:
        domain = e.split("@")[1]
        res = ("risky", "A throwaway email service") if domain in DISPOSABLE else _check_domain(domain)
    rec = {"status": res[0], "reason": res[1], "checked_at": db.now()}
    if e:
        contacts.update_one({"_id": e}, {"$set": {"email_check": rec}})
    return rec


_checking = threading.Lock()


def check_pending(limit=5000):
    """Check every contact that hasn't been checked (in a background thread: imports can be large)."""
    if not _checking.acquire(blocking=False):
        return
    try:
        for c in contacts.find({"$or": [{"email_check": {"$exists": False}}, {"email_check.status": "unknown"}]}, {"_id": 1}).limit(limit):
            check_email(c["_id"])
    finally:
        _checking.release()


def check_pending_later():
    threading.Thread(target=check_pending, name="email-check", daemon=True).start()


_COLS = {"email": ("email", "e-mail", "email address", "mail"), "name": ("name", "full name", "contact", "contact name", "first name"),
         "business": ("business", "company", "business name", "organisation", "organization"),
         "tags": ("tags", "tag", "labels", "segment"), "phone": ("phone", "mobile", "telephone", "tel", "phone number", "number"),
         "details": ("details", "business details", "about", "description", "info"), "notes": ("notes", "note", "comments"),
         "website": ("website", "url", "site", "web", "link"),
         "city": ("city", "town", "location", "metro"),
         "market": ("market", "country", "region"),
         "ad_source": ("ad_source", "ad source", "source", "platform"),
         "ad_url": ("ad_url", "ad url", "ad link", "meta ad", "library url", "ad library"),
         "ad_offer": ("ad_offer", "ad offer", "offer", "hook", "angle"),
         "stage": ("stage", "pipeline", "pipeline stage", "lead stage", "status stage"),
         "lead_source": ("lead_source", "lead source", "found on", "found via", "came from")}


# Free mailbox providers: their domain says nothing about which business it is
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.uk", "ymail.com", "hotmail.com", "hotmail.co.uk",
             "outlook.com", "live.com", "live.co.uk", "msn.com", "aol.com", "icloud.com", "me.com", "mac.com",
             "comcast.net", "att.net", "sbcglobal.net", "verizon.net", "bellsouth.net", "cox.net", "charter.net",
             "btinternet.com", "sky.com", "talktalk.net", "virginmedia.com", "protonmail.com", "proton.me", "gmx.com",
             "mail.com", "zoho.com"}
# Not a business's own website (a page on a platform many businesses share)
_SHARED_SITES = {"facebook.com", "m.facebook.com", "fb.com", "fb.me", "instagram.com", "google.com", "maps.google.com",
                 "goo.gl", "g.page", "linktr.ee", "yelp.com", "nextdoor.com", "wa.me", "x.com", "twitter.com",
                 "linkedin.com", "youtube.com", "tiktok.com", "angi.com", "homeadvisor.com", "thumbtack.com",
                 "checkatrade.com", "bark.com", "business.site", "sites.google.com"}


def site_key(url):
    """'https://www.ApexRoofing.com/contact?x=1' -> 'apexroofing.com' (None for a shared platform's page)."""
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", str(url or "").strip().lower()).split("/")[0].split("?")[0].split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    return host if "." in host and host not in _SHARED_SITES else None


def phone_key(phone):
    """The last 10 digits: (214) 555-0199, +1 214-555-0199 and 2145550199 are the same phone (and 020 7946 0000 /
    +44 20 7946 0000)."""
    d = re.sub(r"\D", "", str(phone or ""))
    return d[-10:] if len(d) >= 10 else None


def business_keys(email=None, website=None, phone=None):
    """What says two contacts are the same business: its website (or the domain of a business email address, e.g.
    info@apexroofing.com), or its phone. -> {("website", "apexroofing.com"), ("phone", "2145550199")}"""
    keys = set()
    for s in (site_key(website), site_key((norm_email(email) or "").partition("@")[2])):
        if s and s not in FREE_MAIL:
            keys.add(("website", s))
    p = phone_key(phone)
    if p:
        keys.add(("phone", p))
    return keys


def import_csv(text, add_tags=None, status=None, lead_source=None, skip_duplicates=True):
    """CSV with a header row (columns in any order: email, name, business, phone, details, tags, notes, website, city, market, ad_source, ad_url, ad_offer, stage),
    or without one: email, name, business, tags, phone, details. Tags inside a cell are separated by ; or |.
    The same email updates that contact. skip_duplicates: a new email for a business that's already here (the same
    website, business email domain or phone, in the list or earlier in this file) is skipped and reported."""
    import csv
    import io
    rows = [r for r in csv.reader(io.StringIO(str(text or "")[:3_000_000])) if r and "".join(r).strip()]
    if len(rows) > 5001:
        raise MailError("Up to 5,000 contacts at a time")
    cols = {"email": 0, "name": 1, "business": 2, "tags": 3, "phone": 4, "details": 5}
    if rows and not norm_email(rows[0][0]):
        head = [x.strip().lower() for x in rows[0]]
        found = {k: next((i for i, hname in enumerate(head) if hname in names), None) for k, names in _COLS.items()}
        if found["email"] is not None:
            cols = {k: v for k, v in found.items() if v is not None}
            rows = rows[1:]
    known = {}       # business key -> the contact's email
    if skip_duplicates:
        for c in contacts.find({}, {"website": 1, "phone": 1}):
            for k in business_keys(c["_id"], c.get("website"), c.get("phone")):
                known.setdefault(k, c["_id"])
    added, updated, bad, dups = 0, 0, [], []
    for r in rows:
        def col(k):
            i = cols.get(k)
            return r[i].strip() if i is not None and i < len(r) else ""
        email = norm_email(col("email"))
        if not email:
            bad.append(col("email")[:80] or ",".join(r)[:80])
            continue
        existed = contacts.find_one({"_id": email})
        keys = business_keys(email, col("website"), col("phone")) if skip_duplicates else set()
        if keys and not existed:
            same = next(((k, known[k]) for k in sorted(keys) if known.get(k) and known[k] != email), None)
            if same:
                dups.append({"email": email, "business": col("business")[:80], "same_as": same[1], "by": same[0][0]})
                continue
        tags = _tags(col("tags")) + _tags(add_tags)
        if existed:
            tags = sorted(set(tags) | set(existed.get("tags") or []))
        upsert_contact({"email": email, "name": col("name") or (existed or {}).get("name", ""),
                        "business": col("business") or (existed or {}).get("business", ""), "tags": tags,
                        "phone": col("phone") or (existed or {}).get("phone", ""),
                        "details": col("details") or (existed or {}).get("details", ""),
                        "notes": col("notes") or (existed or {}).get("notes", ""),
                        "website": col("website") or (existed or {}).get("website", ""),
                        "city": col("city") or (existed or {}).get("city", ""),
                        "market": col("market") or (existed or {}).get("market", "US"),
                        "ad_source": col("ad_source") or (existed or {}).get("ad_source", ""),
                        "ad_url": col("ad_url") or (existed or {}).get("ad_url", ""),
                        "ad_offer": col("ad_offer") or (existed or {}).get("ad_offer", ""),
                        "stage": col("stage") or (existed or {}).get("stage", "lead"),
                        "lead_source": col("lead_source") or lead_source or (existed or {}).get("lead_source", ""),
                        "default_status": status}, source="import")
        updated += bool(existed)
        added += not existed
        for k in keys:
            known.setdefault(k, email)
    check_pending_later()      # can each address receive mail? (in the background)
    return {"added": added, "updated": updated, "invalid": bad[:50], "invalid_count": len(bad),
            "duplicates": dups[:50], "duplicate_count": len(dups)}


def audience_query(audience):
    """Contacts a campaign goes to: emailable ones (opted in and/or prospects), never an address that can't receive mail."""
    a = audience or {}
    who = a.get("who") if a.get("who") in EMAILABLE else None
    q = {"status": who or {"$in": list(EMAILABLE)}, "email_check.status": {"$ne": "invalid"}}
    srcs = [x for x in (a.get("sources") or []) if isinstance(x, str)][:20]
    if srcs:
        q["lead_source"] = {"$in": srcs}
    stages = [x for x in (a.get("stages") or []) if x in STAGES]
    if stages:
        q["stage"] = {"$in": stages}
    tags = _tags((audience or {}).get("tags"))
    if tags:
        q["tags"] = {"$all" if (audience or {}).get("match") == "all" else "$in": tags}
    return q


# ---------- queueing ----------

TRACK_DEFAULTS = {"track_opens": True, "track_clicks": True, "utm": True, "bulk_headers": True}


def clean_tracking(body):
    return {k: bool(body.get(k, v)) if isinstance(body.get(k, v), bool) else v for k, v in TRACK_DEFAULTS.items()}


def _message(to, name, business, provider, sender, from_name, reply_to, campaign_id=None, snap=None, unsubscribe=True, extra=None,
             tracking=None):
    now = db.now()
    return {"_id": db.new_id("mm"), "campaign_id": campaign_id, "to": to, "vars": _vars_for(to, name, business, extra),
            "snapshot": snap, "unsubscribe": unsubscribe, "provider": provider, "from_email": sender, "from_name": from_name,
            "reply_to": reply_to, "status": "queued", "attempts": 0, "next_at": now, "created_at": now, "events": [],
            "tracking": tracking or dict(TRACK_DEFAULTS)}


def _check_provider(p):
    if p not in PROVIDERS:
        raise MailError("Choose Brevo or Resend")
    if not configured()[p]:
        if has_key()[p]:
            raise MailError(f"{p.title()} is switched off (Email → Settings). Send through the other service.")
        raise MailError(f"{p.title()} isn't set up on this server (its API key is missing)")
    return p


def send_direct(to_list, snap, provider, sender, from_name=None, reply_to=None, unsubscribe=True, extra_headers=None, tracking=None):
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
                     reply_to or st["reply_to"], snap=snap, unsubscribe=unsubscribe, extra={"phone": c.get("phone")},
                     tracking=tracking)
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
    tracking = {k: c.get(k, v) for k, v in TRACK_DEFAULTS.items()}
    for ct in contacts.find(audience_query(c.get("audience")), {"name": 1, "business": 1, "phone": 1}):
        batch.append(_message(ct["_id"], ct.get("name"), ct.get("business"), c["provider"], c["from_email"], c["from_name"],
                              c.get("reply_to") or "", campaign_id=cid, extra={"phone": ct.get("phone")}, tracking=tracking))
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
    opened = messages.count_documents({"campaign_id": cid, "opened_at": {"$type": "date"}})
    clicked = messages.count_documents({"campaign_id": cid, "clicked_at": {"$type": "date"}})
    replied = messages.count_documents({"campaign_id": cid, "replied_at": {"$type": "date"}})
    unsubscribed = messages.count_documents({"campaign_id": cid, "unsubscribed_at": {"$type": "date"}})
    sent = sum(by.get(s, 0) for s in ("sent", "delivered", "opened", "clicked", "bounced", "complained"))
    return {"by_status": by, "sent": sent, "waiting": by.get("queued", 0) + by.get("held", 0) + by.get("sending", 0),
            "delivered": sum(by.get(s, 0) for s in ("delivered", "opened", "clicked")), "opened": opened, "clicked": clicked,
            "replied": replied, "unsubscribed": unsubscribed, "bounced": by.get("bounced", 0), "complained": by.get("complained", 0),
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
    copy = _message(m["to"], m["vars"].get("name"), m["vars"].get("business"), _check_provider(route(m["provider"])), m["from_email"], m["from_name"],
                    m.get("reply_to"), snap=snap, unsubscribe=m.get("unsubscribe", True), extra={"phone": m["vars"].get("phone")},
                    tracking=m.get("tracking"))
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


# ---------- tracking (our own, the same for Brevo and Resend) ----------

_HREF = re.compile(r'href="(https?://[^"]+)"', re.I)


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "email").lower()).strip("-")[:60] or "email"


def _with_utm(url, campaign):
    """Tag links to our own site so website analytics show which email brought the visit."""
    from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
    u = urlparse(htmllib.unescape(url))
    site_host = (urlparse(email_template.site()).hostname or "").removeprefix("www.")
    if not site_host or (u.hostname or "").removeprefix("www.") != site_host or "utm_source" in u.query:
        return url
    q = parse_qsl(u.query, keep_blank_values=True) + [("utm_source", "email"), ("utm_medium", "email"), ("utm_campaign", _slug(campaign))]
    return htmllib.escape(urlunparse(u._replace(query=urlencode(q))))


def track_html(html, mid, tr, campaign, unsub_link):
    """-> (html with tracked links and an open pixel as chosen, [original links]). The unsubscribe link is never touched."""
    site = email_template.site()
    links = []

    def rep(m):
        url = m.group(1)
        if url.startswith(site + "/u/") or url == htmllib.escape(unsub_link) or url.startswith(site + "/t/"):
            return m.group(0)
        if tr.get("utm"):
            url = _with_utm(url, campaign)
        if not tr.get("track_clicks"):
            return f'href="{url}"'
        links.append(htmllib.unescape(url))
        return f'href="{site}/t/c/{mid}/{len(links) - 1}"'
    html = _HREF.sub(rep, html)
    if tr.get("track_opens"):
        pixel = f'<img src="{site}/t/o/{mid}.gif" width="1" height="1" alt="" style="display:block;width:1px;height:1px;border:0;opacity:0">'
        html = re.sub(r"(?i)</body>", pixel + "</body>", html, count=1) if re.search(r"(?i)</body>", html) else html + pixel
    return html, links


def track_open(mid, ua=""):
    m = messages.find_one({"_id": mid}, {"opened_at": 1, "status": 1})
    if not m:
        return
    now = db.now()
    upd = {"$inc": {"opens": 1}, "$set": {"last_open_at": now}}
    if not m.get("opened_at"):
        upd["$set"]["opened_at"] = now
        upd["$push"] = {"events": {"$each": [{"type": "opened", "at": now}], "$slice": -30}}
        if _RANK.get(m.get("status"), 9) < _RANK["opened"]:
            upd["$set"]["status"] = "opened"
    messages.update_one({"_id": mid}, upd)


def track_click(mid, i):
    """-> the link's real address, or None."""
    m = messages.find_one({"_id": mid}, {"links": 1, "status": 1, "clicked_at": 1, "opened_at": 1})
    links = (m or {}).get("links") or []
    if not m or not 0 <= i < len(links):
        return None
    now = db.now()
    st = {"last_click_at": now}
    if not m.get("clicked_at"):
        st["clicked_at"] = now
    if not m.get("opened_at"):
        st["opened_at"] = now          # a click means it was opened, even with images off
    if _RANK.get(m.get("status"), 9) < _RANK["clicked"]:
        st["status"] = "clicked"
    messages.update_one({"_id": mid}, {"$set": st, "$inc": {"clicks": 1},
                                       "$push": {"click_log": {"$each": [{"i": i, "url": links[i], "at": now}], "$slice": -50},
                                                 **({"events": {"$each": [{"type": "clicked", "at": now}], "$slice": -30}} if not m.get("clicked_at") else {})}})
    return links[i]


def campaign_report(cid):
    """Per-link clicks and a day-by-day timeline for one campaign."""
    links = list(messages.aggregate([{"$match": {"campaign_id": cid, "click_log.0": {"$exists": True}}}, {"$unwind": "$click_log"},
                                     {"$group": {"_id": "$click_log.url", "clicks": {"$sum": 1}, "people": {"$addToSet": "$to"}}},
                                     {"$project": {"clicks": 1, "people": {"$size": "$people"}}}, {"$sort": {"clicks": -1}}, {"$limit": 30}]))
    days = {}
    for field, key in (("sent_at", "sent"), ("opened_at", "opened"), ("clicked_at", "clicked"), ("replied_at", "replied")):
        for r in messages.aggregate([{"$match": {"campaign_id": cid, field: {"$exists": True, "$ne": None}}},
                                     {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": f"${field}"}}, "n": {"$sum": 1}}}]):
            days.setdefault(r["_id"], {"day": r["_id"], "sent": 0, "opened": 0, "clicked": 0, "replied": 0})[key] = r["n"]
    return {"links": [{"url": l["_id"], "clicks": l["clicks"], "people": l["people"]} for l in links],
            "timeline": [days[k] for k in sorted(days)]}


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
    p = route(m["provider"], st)       # queued for a service that has since been switched off: the other one sends it
    c = contacts.find_one({"_id": m["to"]}) or {}
    if c.get("status") in SUPPRESSED:
        messages.update_one({"_id": m["_id"]}, {"$set": {"status": "skipped", "error": f"Contact is {c['status']}", "lease_until": None}})
        return False
    if (c.get("email_check") or {}).get("status") == "invalid":     # would bounce and hurt our sending reputation
        messages.update_one({"_id": m["_id"]}, {"$set": {"status": "skipped", "lease_until": None,
                                                         "error": "This address can't receive email (" + (c["email_check"].get("reason") or "invalid") + ")"}})
        return False
    camp = campaigns.find_one({"_id": m["campaign_id"]}) if m.get("campaign_id") else None
    if camp and camp["status"] not in ("sending",):
        messages.update_one({"_id": m["_id"]}, {"$set": {"status": "held" if camp["status"] == "paused" else "cancelled", "lease_until": None}})
        return False
    if used_today(p) >= st["caps"].get(p, 0):
        _defer({"provider": {"$in": sorted({p, m["provider"]})}}, f"{p.title()}'s daily limit for campaigns reached ({st['caps'].get(p)})")
        return False
    if camp and camp.get("daily_limit"):
        if messages.count_documents({"campaign_id": camp["_id"], "sent_at": {"$gte": _day_start()}}) >= camp["daily_limit"]:
            _defer({"campaign_id": camp["_id"]}, f"Campaign's daily limit reached ({camp['daily_limit']})")
            return False
    snap = m.get("snapshot") or (camp or {}).get("snapshot")
    tr = {**TRACK_DEFAULTS, **(m.get("tracking") or {})}
    links = []
    try:
        url = unsub_url(m["to"], m["_id"])
        subject, html, text = render(snap, m["vars"], m.get("unsubscribe", True), unsub_link=url)
        html, links = track_html(html, m["_id"], tr, (camp or {}).get("name") or "email", url)
        headers = dict(m.get("headers") or {})
        if m.get("unsubscribe", True) and tr["bulk_headers"]:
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
    messages.update_one({"_id": m["_id"]}, {"$set": {"status": "sent", "sent_at": now, "subject": subject, "provider_id": pid, "provider": p,
                                                     "links": links, "lease_until": None}, "$unset": {"error": "", "deferred": ""}})
    contacts.update_one({"_id": m["to"]}, {"$set": {"last_sent_at": now}})
    contacts.update_one({"_id": m["to"], "stage": {"$in": ["lead", None]}}, {"$set": {"stage": "contacted"}})   # outreach stage moves on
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


STARTER = "notice_v1"


def starter_template():
    """A saved template in the design of our own emails: logo, picture, a short message with links, the footer.
    Something to duplicate and write over."""
    site = email_template.site()
    return clean_template({
        "name": "Reyoz notice (logo, picture, message)", "subject": "A quick note from Reyoz", "label": "Update",
        "preheader": "A short message from the Reyoz team.", "mode": "blocks", "style": dict(DEFAULT_STYLE),
        "blocks": [
            # linked: Gmail puts a "download" button over any picture that isn't a link
            {"type": "image", "url": email_template.hero_url(), "link": site, "alt": "", "width": 36, "round": False},
            {"type": "text", "text": "Hi {{first_name|there}},"},
            {"type": "text", "text": "Write your message here. Keep it to a few short paragraphs: what happened, what it means "
                                     "for {{business|your business}}, and what to do next."},
            {"type": "text", "text": f"More information is in the [help pages]({site}/guides)."},
            {"type": "text", "text": f"For anything else, reply to this email or visit [{site.replace('https://', '')}]({site})."},
        ]})


def ensure_starter():
    """Put the starter template in once. Deleted later, it stays deleted."""
    marks = db.db["mail_marks"]
    if marks.find_one({"_id": f"starter_{STARTER}"}):
        # the one saved before its picture was a link (Gmail showed a download button over it)
        templates.update_one({"starter": STARTER, "blocks.0.type": "image", "blocks.0.url": email_template.hero_url(),
                              "blocks.0.link": {"$in": ["", None]}}, {"$set": {"blocks.0.link": email_template.site()}})
        return False
    t = starter_template()
    t.update(_id=db.new_id("mt"), created_at=db.now(), updated_at=db.now(), starter=STARTER)
    templates.insert_one(t)
    marks.insert_one({"_id": f"starter_{STARTER}", "at": db.now(), "template_id": t["_id"]})
    return True


def start():
    import os
    global _thread
    if os.environ.get("MAIL_WORKER", "thread") != "thread" or (_thread and _thread.is_alive()):
        return
    try:
        ensure_indexes()
        ensure_starter()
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

def unsubscribe(email, how="link", mid=None):
    email = norm_email(email)
    if not email:
        return False
    if mid:
        messages.update_one({"_id": str(mid)[:40], "to": email, "unsubscribed_at": {"$exists": False}},
                            {"$set": {"unsubscribed_at": db.now()}})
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
    contacts.update_one({"_id": sender, "stage": {"$in": ["lead", "contacted", "demo_sent", None]}}, {"$set": {"stage": "replied"}})
    return doc["_id"]


# ---------- images for templates ----------

def store_image(data: bytes):
    """-> the image's address: in the object storage the platform admin chose (R2 or S3, app/object_storage.py), else
    /media/mail/<sha1>.<ext> on this server with a copy in the database (a server's disk can be wiped)."""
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
    from app.utils import object_storage
    if object_storage.configured():   # R2 or S3: public, permanent, off the app server and its database
        try:
            return object_storage.put(f"mail/{name}", data, IMAGE_TYPES[ext])
        except Exception as e:      # the store is down or its keys were revoked: keep the image on this server instead
            print(f"[mail] object storage upload failed, kept on the server: {e}", flush=True)
    return keep_on_server(name, data)


IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def keep_on_server(name, data: bytes):
    """Save an image for emails on this server as media/mail/<name>, with a copy in the database. -> its address."""
    from bson import Binary
    from app.http.controllers.branding import MEDIA_DIR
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

