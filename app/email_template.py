"""The branded HTML layout every email is sent in (app/notify.py adds it next to the plain text).

Emails are still written as plain text everywhere (accounts, leads, handovers, coupons…); this turns that text into
the branded layout, so every email looks the same without each sender knowing about HTML:

    a line that is only a code (4 to 8 digits)       -> a large code box
    a line that is only a link, or "Label: <link>"   -> a button
    two or more "Name: value" lines in a row         -> a details table
    the closing "<brand>" signature line             -> dropped (the footer signs it)

Email clients ignore <style> and SVG, so everything is inline styles, tables and a PNG logo."""
import html
import re

from . import config

ACCENT = "#2563eb"
_URL = re.compile(r"https?://[^\s<>\"]+")
_CODE = re.compile(r"^\s*(\d{4,8})\s*$")
_LABEL_LINK = re.compile(r"^\s*([^:\n]{1,40}):\s*(https?://\S+)\s*$")
_FIELD = re.compile(r"^\s*([A-Za-z][\w /()&'-]{0,32}):\s+(.+)$")


def _site():
    """Where the logo and links point: the public https address of the site."""
    url = (config.PUBLIC_URL or "").rstrip("/")
    return url if url.startswith("https://") else (config.BRAND_URL or url).rstrip("/")


def _button_label(url):
    if "/reset#" in url or "/reset?" in url:
        return "Choose a new password"
    if "#/billing" in url:
        return "Open Plan & billing"
    if "#/conversations" in url or "#/leads" in url:
        return "Open in your dashboard"
    if "/dashboard" in url:
        return "Open your dashboard"
    return "Open link"


def _inline(text):
    """Escape a line and turn bare links into links."""
    out, last = [], 0
    for m in _URL.finditer(text):
        out.append(html.escape(text[last:m.start()]))
        u = m.group(0).rstrip(".,)")
        out.append(f'<a href="{html.escape(u)}" style="color:{ACCENT};text-decoration:underline">{html.escape(u)}</a>')
        out.append(html.escape(m.group(0)[len(u):]))
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def _button(label, url):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:22px 0">'
            f'<tr><td style="border-radius:10px;background:{ACCENT}">'
            f'<a href="{html.escape(url)}" style="display:inline-block;padding:13px 24px;font-size:15px;font-weight:600;'
            f'color:#ffffff;text-decoration:none;border-radius:10px">{html.escape(label)}</a></td></tr></table>')


def _code(code):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:18px 0 22px">'
            f'<tr><td style="padding:14px 26px;border-radius:12px;background:#eef3ff;border:1px solid #d6e2ff;'
            f'font:700 32px/1.2 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;letter-spacing:8px;color:#0f1b3d">'
            f'{html.escape(code)}</td></tr></table>')


def _fields(rows):
    cells = "".join(
        f'<tr><td style="padding:9px 14px 9px 0;color:#5d6878;font-size:13.5px;vertical-align:top;white-space:nowrap;'
        f'border-bottom:1px solid #edf0f5">{html.escape(k)}</td>'
        f'<td style="padding:9px 0;color:#141a22;font-size:14.5px;border-bottom:1px solid #edf0f5">{_inline(v)}</td></tr>'
        for k, v in rows)
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" '
            f'style="margin:6px 0 18px;border-collapse:collapse">{cells}</table>')


def _paragraph(lines):
    return f'<p style="margin:0 0 16px;font-size:15.5px;line-height:1.6;color:#141a22">{"<br>".join(_inline(x) for x in lines)}</p>'


def body_html(body):
    """Plain-text email body -> the HTML that goes inside the card."""
    brand = (config.BRAND_NAME or "").strip()
    lines = (body or "").replace("\r\n", "\n").rstrip().split("\n")
    while lines and lines[-1].strip() in ("", brand):      # the signature: the footer signs it
        lines.pop()
    out, para, i = [], [], 0

    def flush():
        if para:
            out.append(_paragraph(para))
            para.clear()
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        m = _CODE.match(line)
        if m:
            flush()
            out.append(_code(m.group(1)))
            i += 1
            continue
        if _URL.fullmatch(line.strip()):
            flush()
            out.append(_button(_button_label(line.strip()), line.strip()))
            i += 1
            continue
        m = _LABEL_LINK.match(line)
        if m:
            flush()
            out.append(_button(m.group(1).strip(), m.group(2)))
            i += 1
            continue
        run = []
        while i < len(lines) and _FIELD.match(lines[i]) and not _URL.search(lines[i]):
            f = _FIELD.match(lines[i])
            run.append((f.group(1).strip(), f.group(2).strip()))
            i += 1
        if len(run) >= 2:
            flush()
            out.append(_fields(run))
            continue
        if run:                    # a single "Reason: …" line is just text
            para.append(f"{run[0][0]}: {run[0][1]}")
            continue
        para.append(line.strip())
        i += 1
    flush()
    return "".join(out)


def render(subject, body):
    """The whole HTML email: logo header, the card with the message, and the footer."""
    site, brand = _site(), html.escape(config.BRAND_NAME or "")
    preheader = next((x.strip() for x in (body or "").split("\n") if x.strip() and not x.strip().startswith("Hi")), "")[:140]
    support = html.escape(config.SUPPORT_EMAIL or "")
    entity = html.escape(config.LEGAL_ENTITY or config.BRAND_NAME or "")
    address = html.escape(config.LEGAL_ADDRESS or "")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light">
<title>{html.escape(subject or "")}</title></head>
<body style="margin:0;padding:0;background:#f3f5f9;-webkit-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:#f3f5f9">{html.escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f3f5f9">
<tr><td align="center" style="padding:32px 14px">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
    <tr><td style="padding:0 6px 18px">
      <a href="{html.escape(site)}" style="text-decoration:none;color:#0f1b3d">
        <img src="{html.escape(site)}/site/favicon-192.png" width="36" height="36" alt="{brand}" style="display:inline-block;vertical-align:middle;border:0;border-radius:9px">
        <span style="display:inline-block;vertical-align:middle;margin-left:10px;font-size:20px;font-weight:700;letter-spacing:-.01em;color:#0f1b3d">{brand}</span>
      </a></td></tr>
    <tr><td style="background:#ffffff;border-radius:16px;border:1px solid #e3e8f1;padding:32px 30px 18px">
      {body_html(body)}
    </td></tr>
    <tr><td style="padding:22px 8px 0;font-size:12.5px;line-height:1.6;color:#7a8396;text-align:center">
      Questions? Just reply, or email <a href="mailto:{support}" style="color:#5d6878">{support}</a>.<br>
      {entity}{(" · " + address) if address else ""}<br>
      <a href="{html.escape(site)}" style="color:#7a8396">{html.escape(site.replace("https://", ""))}</a> ·
      <a href="{html.escape(site)}/legal/privacy" style="color:#7a8396">Privacy</a>
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""
