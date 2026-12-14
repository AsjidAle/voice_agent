"""Reyoz's HTML emails. Each important email has its own design (sign-up code, password reset, new lead, a customer
asking for a person, a discount code); anything else is laid out from its plain text by `render()`.

Every email is built the same way: the Reyoz logo centred on a light grey page, a white card (a picture on top, the
email's label, a headline, the email's own content with links in the brand's blue), and a centred footer that says why
the reader is getting it, with the copyright line and links. The plain text is always sent too. The platform admin's
email designer has the same design (app/mailer.py, header "plain", and the saved "Reyoz notice" template).

Email clients ignore <style> blocks and SVG, so everything is tables, inline styles and a PNG logo, with system fonts."""
import html
import re
from urllib.parse import urlsplit

from app.utils import config

# the site's colours (app/api/landing.py)
NAVY, NAVY2, BLUE, BLUE_DK = "#0a1129", "#111b3a", "#2563eb", "#1d4ed8"
INK, INK2, MUTED, LINE, PAGE = "#0b1220", "#3d4657", "#6b7385", "#e6eaf1", "#f4f5f7"
RADIUS = 4            # the card's corners
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

e = html.escape


def site():
    """The public https address the logo and links use."""
    url = (config.PUBLIC_URL or "").rstrip("/")
    return url if url.startswith("https://") else (config.BRAND_URL or url).rstrip("/")


# ---------- pieces ----------

def _p(text, size=16, color=INK2, margin="0 0 18px", raw=False):
    return (f'<p style="margin:{margin};font:{size}px/1.6 {FONT};color:{color}">'
            f'{text if raw else e(text)}</p>')


def _h1(text):
    return (f'<h1 style="margin:0 0 16px;font:700 24px/1.3 {FONT};letter-spacing:-.3px;color:{INK}">{e(text)}</h1>')


def _button(label, url, secondary=False):
    bg, fg, border = ("#ffffff", INK, f"1px solid {LINE}") if secondary else (BLUE, "#ffffff", f"1px solid {BLUE_DK}")
    return (f'<td style="border-radius:8px;background:{bg};border:{border}">'
            f'<a href="{e(url)}" style="display:inline-block;padding:13px 22px;font:600 15px/1 {FONT};color:{fg};'
            f'text-decoration:none;border-radius:8px;white-space:nowrap">{e(label)}</a></td>')


def _buttons(*items):
    """One or two buttons side by side: _buttons(("Call Sarah", "tel:…"), ("Open lead", url, True))."""
    cells = '<td style="width:10px"></td>'.join(_button(*it) for it in items if it)
    return f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:26px 0 8px"><tr>{cells}</tr></table>'


def _pill(text, fg, bg):
    return (f'<span style="display:inline-block;margin:0 0 16px;padding:5px 10px;border-radius:999px;background:{bg};'
            f'font:700 11px/1 {FONT};letter-spacing:.08em;text-transform:uppercase;color:{fg}">{e(text)}</span>')


def _rows(rows):
    cells = "".join(
        f'<tr><td style="padding:11px 16px 11px 0;width:34%;font:13.5px/1.4 {FONT};color:{MUTED};vertical-align:top;'
        f'border-top:1px solid {LINE}">{e(k)}</td>'
        f'<td style="padding:11px 0;font:500 15px/1.45 {FONT};color:{INK};border-top:1px solid {LINE}">{_linkify(v)}</td></tr>'
        for k, v in rows if v not in (None, ""))
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="margin:8px 0 6px;border-collapse:collapse;border-bottom:1px solid {LINE}">{cells}</table>')


def _quote(text, label=None):
    head = f'<div style="margin:0 0 6px;font:600 12px/1 {FONT};letter-spacing:.06em;text-transform:uppercase;color:{MUTED}">{e(label)}</div>' if label else ""
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 18px">'
            f'<tr><td style="padding:14px 16px;background:#f6f8fc;border-left:3px solid {BLUE};border-radius:0 8px 8px 0">'
            f'{head}<div style="font:15px/1.55 {FONT};color:{INK}">{e(text)}</div></td></tr></table>')


def _note(text):
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:24px 0 0">'
            f'<tr><td style="padding:14px 16px;background:#f6f8fc;border:1px solid {LINE};border-radius:10px;'
            f'font:13.5px/1.55 {FONT};color:{INK2}">{text}</td></tr></table>')


def _fallback_link(url):
    return _p(f'Button not working? Copy this link into your browser:<br>'
              f'<a href="{e(url)}" style="color:{BLUE};word-break:break-all">{e(url)}</a>', size=13, color=MUTED,
              margin="18px 0 0", raw=True)


_URL = re.compile(r"https?://[^\s<>\"]+")


def _linkify(text):
    out, last = [], 0
    for m in _URL.finditer(str(text)):
        u = m.group(0).rstrip(".,)")
        out += [e(str(text)[last:m.start()]), f'<a href="{e(u)}" style="color:{BLUE}">{e(u)}</a>', e(m.group(0)[len(u):])]
        last = m.end()
    out.append(e(str(text)[last:]))
    return "".join(out)


# ---------- the frame ----------

HERO_W = 200          # the picture at the top of the card, as shown (the file is twice that, for sharp screens)


def hero_url():
    return f"{site()}/site/email-hero.png"


def logo_row(font=FONT):
    """The Reyoz mark and name, centred above the card."""
    s, brand = site(), e(config.BRAND_NAME or "Reyoz")
    return (f'<a href="{e(s)}" style="text-decoration:none"><img src="{e(s)}/site/favicon-192.png" width="32" height="32" alt="" '
            f'style="display:inline-block;vertical-align:middle;border:0;border-radius:8px"><span style="display:inline-block;'
            f'vertical-align:middle;margin-left:10px;font:700 21px/1 {font};letter-spacing:-.3px;color:{INK}">{brand}</span></a>')


def hero_html():
    # inside a link: Gmail puts a "download" button over any picture that isn't one
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" '
            f'style="padding:0 0 26px"><a href="{e(site())}" style="text-decoration:none;cursor:default">'
            f'<img src="{e(hero_url())}" width="{HERO_W}" alt="" style="display:block;width:{HERO_W}px;'
            f'max-width:60%;height:auto;border:0"></a></td></tr></table>')


def legal_lines():
    """'Copyright © 2026 Reyoz' and the registered address, for the foot of every email."""
    from datetime import datetime, timezone
    entity, address = e(config.LEGAL_ENTITY or config.BRAND_NAME or ""), e(config.LEGAL_ADDRESS or "")
    return f"Copyright &copy; {datetime.now(timezone.utc).year} {entity}." + (f"<br>{address}" if address else "")


def layout(label, preheader, inner, reason, hero=True, number=None):
    """The whole email around `inner`: the logo, a white card (a picture on top unless `hero` is off, then the
    email's `label` and its content) on a light grey page, and a centred footer with `reason`. `number`: the
    account's customer number, top right of the card."""
    s, brand = site(), e(config.BRAND_NAME or "Reyoz")
    support = e(config.SUPPORT_EMAIL or "")
    link = f"color:{MUTED};text-decoration:none"
    eyebrow = (f'<div style="margin:0 0 10px;font:600 11px/1 {FONT};letter-spacing:.12em;text-transform:uppercase;color:{BLUE}">'
               f'{e(label)}</div>') if label and hero else ""     # a lead or a waiting customer carries its own coloured tag
    customer = (f'<div style="margin:0 0 22px;font:13px/1.4 {FONT};color:{MUTED};text-align:right">Your customer number: '
                f'<span style="color:{INK2}">{e(number)}</span></div>') if number else ""
    return f"""<!doctype html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="x-apple-disable-message-reformatting">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>{brand}</title>
<style>@media (max-width:480px){{.card{{padding:30px 22px 28px!important}}h1{{font-size:22px!important}}}}</style></head>
<body style="margin:0;padding:0;background:{PAGE};-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%">
<div style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;mso-hide:all">{e(preheader)}&#8199;&#65279;&#847;&#8199;&#65279;&#847;&#8199;&#65279;&#847;&#8199;&#65279;&#847;</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{PAGE}">
<tr><td align="center" style="padding:30px 12px 40px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px">
  <tr><td align="center" style="padding:0 0 22px">{logo_row()}</td></tr>
  <tr><td class="card" style="background:#ffffff;border-radius:{RADIUS}px;padding:40px 40px 38px;text-align:left">
    {customer}{hero_html() if hero else ""}{eyebrow}{inner}
  </td></tr>
  <tr><td style="padding:26px 16px 0;font:12.5px/1.7 {FONT};color:{MUTED};text-align:center">
    {e(reason)}<br><br>
    {legal_lines()}<br><br>
    <a href="{e(s)}" style="{link}">{e(s.replace("https://", ""))}</a> &nbsp;|&nbsp;
    <a href="mailto:{support}" style="{link}">Support</a> &nbsp;|&nbsp;
    <a href="{e(s)}/legal/privacy" style="{link}">Privacy</a>
  </td></tr>
</table></td></tr></table></body></html>"""


# ---------- the designed emails ----------

def verification(name, code, minutes, number=None):
    """The sign-up code, kept plain: a greeting, one sentence, the code on a line of its own in ordinary bold text (what
    Gmail and phones read to offer "Copy code"), and what to do if it wasn't them. No picture, no coloured box."""
    brand = config.BRAND_NAME or "Reyoz"
    support = e(config.SUPPORT_EMAIL or "")
    inner = (_p(f"Hi {name}," if name else "Hello,", color=INK)
             + _p(f"To make sure this email address is yours, please enter the following verification code on the {brand} "
                  f"sign-up screen:", color=INK)
             + f'<p style="margin:6px 0 22px;font:700 26px/1.2 {FONT};letter-spacing:1px;color:{INK}">{e(code)}</p>'
             + _p(f"The code works for {minutes} minutes.", color=INK)
             + _p(f"If you did not try to sign up for {brand}, you can ignore this email: nobody can use the account without "
                  f"this code. We will never ask you for it by phone or email. Questions? Write to "
                  f'<a href="mailto:{support}" style="color:{BLUE}">{support}</a>.', color=INK, margin="0", raw=True))
    return layout("", f"Your {brand} verification code is {code}. It works for {minutes} minutes.", inner,
                  f"You're getting this because this address was used to sign up for {brand}.", hero=False, number=number)


def password_reset(name, email, link, minutes, number=None):
    brand = config.BRAND_NAME or "Reyoz"
    inner = (_h1("Reset your password")
             + _p(f"Hi {name}, we got a request to reset the password for {email}." if name
                  else f"We got a request to reset the password for {email}.")
             + _p(f"Choose a new one with the button below. The link works once, for {minutes} minutes.", margin="0")
             + _buttons(("Choose a new password", link))
             + _fallback_link(link)
             + _note("<b>Didn't ask for this?</b> You can ignore this email: your password hasn't changed. If you keep getting "
                     f"these, tell us at <a href=\"mailto:{e(config.SUPPORT_EMAIL or '')}\" style=\"color:{BLUE}\">"
                     f"{e(config.SUPPORT_EMAIL or '')}</a>."))
    return layout("Security", "Choose a new password. The link works once.", inner,
                  f"You're getting this because someone asked to reset the password for your {brand} account.", number=number)


def new_lead(business, summary, rows, urgent, phone=None, name=None, link=None):
    first = (name or "").split(" ")[0]
    head = (f"{first} needs help now" if first else "A customer needs help now") if urgent else \
           (f"New lead from {first}" if first else "You have a new lead")
    calls = [(f"Call {first}" if first else "Call them", f"tel:{re.sub(r'[^0-9+]', '', phone)}")] if phone else []
    if link:
        calls.append(("Open in dashboard", link, bool(calls)))
    inner = ((_pill("Urgent", "#b42318", "#fdecea") if urgent else _pill("New lead", "#067647", "#e8f6ee"))
             + _h1(head)
             + _quote(summary, "What they need")
             + _rows(rows)
             + (_buttons(*calls) if calls else "")
             + (_p("Urgent jobs are also sent to your on-call number by text.", size=13, color=MUTED, margin="16px 0 0")
                if urgent else ""))
    return layout("Urgent lead" if urgent else "New lead", summary, inner,
                  f"You're getting this because your assistant took a new enquiry for {business}.", hero=False)


def handover(business, who, reason, channel, last_message, link, urgent):
    inner = ((_pill("Urgent", "#b42318", "#fdecea") if urgent else _pill("Waiting for you", "#1d4ed8", "#e8efff"))
             + _h1(f"{who} wants to talk to someone")
             + _p("They asked for a person, so your assistant has paused and told them someone will be with them shortly."
                  if not urgent else "It's urgent. Your assistant has told them someone is on the way to the chat.")
             + (_quote(last_message, "Their last message") if last_message else "")
             + _rows([("Reason", reason), ("Channel", channel)])
             + _buttons(("Reply now", link)))
    return layout("Customer waiting", f"{who} is waiting for a reply.", inner,
                  f"You're getting this because a customer asked for a person on {business}'s assistant.", hero=False)


def call_message(business, who, about, rows, last_words, link, phone=None):
    """A call the team couldn't take: who, what it's about and a link to the conversation (never the transcript)."""
    buttons = [(f"Call {who.split(' ')[0]}" if who != "A caller" else "Call them", f"tel:{re.sub(r'[^0-9+]', '', phone)}")] \
        if phone else []
    buttons.append(("Open the conversation", link, bool(buttons)))
    inner = (_pill("Call back", "#b54708", "#fef0e6")
             + _h1(f"{who} wanted to talk to someone")
             + _p("Nobody could take the call, so your assistant promised a call back and is taking their details. "
                  "Everything they said is in the conversation.")
             + (_quote(about, "What it's about") if about else "")
             + (_quote(last_words, "Their last words") if last_words and last_words != about else "")
             + _rows(rows)
             + _buttons(*buttons))
    return layout("Call back", f"{who} wanted to talk to someone. Open the conversation to call them back.", inner,
                  f"You're getting this because a caller asked for a person on {business}'s assistant.", hero=False)


def discount(business, code, description, link, message=None):
    brand = config.BRAND_NAME or "Reyoz"
    inner = (_h1(f"A discount for {business}")
             + (_p(message) if message else _p("Here's a code to use when you choose your plan."))
             + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 4px"><tr>'
               f'<td align="center" style="padding:20px;border:2px dashed #b9cdf7;border-radius:12px;background:#f5f8ff">'
               f'<div style="font:700 26px/1.2 {MONO};letter-spacing:4px;color:{INK}">{e(code)}</div>'
               f'<div style="margin-top:8px;font:14px/1.4 {FONT};color:{INK2}">{e(description)}</div></td></tr></table>'
             + _buttons(("Choose a plan", link))
             + _p("Enter the code on the Plan & billing page when you pick your plan.", size=13, color=MUTED, margin="14px 0 0"))
    return layout("Offer", f"{code}: {description}", inner,
                  f"You're getting this because you own {business} on {brand}.")


# ---------- everything else: laid out from the plain text ----------

_CODE = re.compile(r"^\s*(\d{4,8})\s*$")
_LABEL_LINK = re.compile(r"^\s*([^:\n]{1,40}):\s*(https?://\S+)\s*$")
_FIELD = re.compile(r"^\s*([A-Za-z][\w /()&'-]{0,32}):\s+(.+)$")


# links we put in emails ourselves besides our own site: Google Calendar ("Add to Google Calendar", the event)
_TRUSTED = (("calendar.google.com", ""), ("www.google.com", "/calendar/"))


def _ours(url):
    """May this link be a button? Only our own site's (and Google Calendar's): a button looks like it comes from us,
    so a link a visitor typed (into their name, job or message) must never become one."""
    try:
        u = urlsplit(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if u.scheme != "https" and not (u.scheme == "http" and host in ("localhost", "127.0.0.1")):
        return False
    ours = {(urlsplit(x).hostname or "").lower() for x in (config.PUBLIC_URL, config.BRAND_URL, site()) if x}
    ours = {h[4:] if h.startswith("www.") else h for h in ours if h}
    if any(host == h or host.endswith("." + h) for h in ours):
        return True
    return any(host == h and (u.path or "/").startswith(path) for h, path in _TRUSTED)


def _body(body):
    brand = (config.BRAND_NAME or "").strip()
    lines = (body or "").replace("\r\n", "\n").rstrip().split("\n")
    while lines and lines[-1].strip() in ("", brand):
        lines.pop()
    out, para, i = [], [], 0

    def flush():
        if para:
            out.append(_p("<br>".join(_linkify(x) for x in para), raw=True))
            para.clear()
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush(); i += 1; continue
        m = _CODE.match(line)
        if m:
            flush(); out.append(f'<div style="margin:6px 0 18px;font:700 28px/1 {MONO};letter-spacing:8px;color:{INK}">{e(m.group(1))}</div>')
            i += 1; continue
        m = _LABEL_LINK.match(line) or (_URL.fullmatch(line.strip()) and ("Open", line.strip()))
        if m:
            label, url = (m.group(1).strip(), m.group(2)) if hasattr(m, "group") else m
            if _ours(url):
                flush()
                out.append(_buttons((label, url))); i += 1; continue
            # someone else's link (e.g. one a visitor typed into a booking): an ordinary link showing where it goes,
            # never a branded button
            para.append(line.strip()); i += 1; continue
        run = []
        while i < len(lines) and _FIELD.match(lines[i]) and not _URL.search(lines[i]):
            f = _FIELD.match(lines[i]); run.append((f.group(1).strip(), f.group(2).strip())); i += 1
        if len(run) >= 2:
            flush(); out.append(_rows(run)); continue
        if run:
            para.append(f"{run[0][0]}: {run[0][1]}"); continue
        para.append(line.strip()); i += 1
    flush()
    return "".join(out)


def render(subject, body, label="Update", reason=None, number=None):
    """Any email without its own design: the subject is the headline, the text below it."""
    brand = config.BRAND_NAME or "Reyoz"
    text = (body or "").strip()
    first = text.split("\n", 1)[0].strip()
    if first == (subject or "").strip():         # don't repeat the subject as the first line
        text = text[len(first):].lstrip("\n")
    preheader = next((x.strip() for x in text.split("\n") if x.strip() and not x.startswith("Hi")), subject or "")[:140]
    return layout(label, preheader, _h1(subject or brand) + _body(text),
                  reason or f"You're getting this because of your {brand} account.", number=number)
