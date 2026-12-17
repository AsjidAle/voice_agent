"""HTML block, layout, and footer view renderers for outbound campaign/transactional emails."""
import html as htmllib
import re

from app.resources import render_template
from app.resources.css import email_css
from app.utils import config, email_template

_BULLET = re.compile(r"^\s*([-•*]|\d+[.)])\s+")


def _abs(url: str) -> str:
    cleaned = (url or "").strip()
    if cleaned.startswith("/media/"):
        return email_template.site() + cleaned
    return cleaned


def _md(text, vars_, link_color, fill_fn, url_ok_fn):
    """Format **bold**, *italic*, markdown links, and bare URLs with HTML-escaped text."""
    esc = htmllib.escape
    rendered = fill_fn(text, vars_)
    links = []

    def keep(match):
        url = match.group(2).strip()
        if not url_ok_fn(url, allow_empty=False):
            return match.group(0)
        links.append(
            f'<a href="{esc(url)}" style="color:{link_color};text-decoration:underline">{esc(match.group(1))}</a>'
        )
        return f"\x00{len(links) - 1}\x00"

    rendered = re.sub(r"\[([^\]\n]{1,200})\]\((\S{1,2000}?)\)", keep, rendered)
    rendered = esc(rendered)

    def bare_link(match):
        raw = match.group(1)
        trimmed = raw.rstrip(".,)")
        trail = raw[len(trimmed):]
        return f'<a href="{trimmed}" style="color:{link_color}">{trimmed}</a>{trail}'

    rendered = re.sub(r"(?<![\"'=\w])(https?://[^\s<>\"\x00]+)", bare_link, rendered)
    rendered = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", rendered)
    rendered = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", rendered)
    return re.sub(r"\x00(\d+)\x00", lambda match: links[int(match.group(1))], rendered)


def _paras(text, vars_, style, size, color, align, *, fonts, fill_fn, url_ok_fn):
    font_family = fonts[style["font"]]
    px = {"small": 14, "normal": 16, "large": 18}[size]
    out = []

    for para in [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]:
        lines = para.strip().split("\n")
        if all(_BULLET.match(ln) for ln in lines):
            tag = "ol" if re.match(r"^\s*\d", lines[0]) else "ul"
            items = "".join(
                '<li style="margin:0 0 6px">' + _md(_BULLET.sub("", ln), vars_, style["link"], fill_fn, url_ok_fn) + "</li>"
                for ln in lines
            )
            out.append(
                f'<{tag} style="margin:0 0 18px;padding-left:22px;font:{px}px/1.6 {font_family};'
                f'color:{color};text-align:left">{items}</{tag}>'
            )
        else:
            body_html = "<br>".join(_md(ln, vars_, style["link"], fill_fn, url_ok_fn) for ln in lines)
            out.append(
                f'<p style="margin:0 0 18px;font:{px}px/1.65 {font_family};color:{color};text-align:{align}">'
                f"{body_html}</p>"
            )
    return "".join(out)


def _button_html(item, style, vars_, *, fonts, fill_fn):
    esc = htmllib.escape
    font_family = fonts[style["font"]]
    color = item.get("color") or style["accent"]
    solid = item.get("style") != "outline"
    bg, fg = (color, style["button_text"]) if solid else ("transparent", color)
    radius = min(style["radius"], 12)
    return (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="display:inline-table;margin:4px 6px">'
        f'<tr><td style="border-radius:{radius}px;background:{bg};border:2px solid {color}">'
        f'<a href="{esc(fill_fn(item["url"], vars_))}" target="_blank" style="display:inline-block;padding:12px 24px;'
        f'font:600 15px/1.2 {font_family};color:{fg};text-decoration:none;border-radius:{radius}px">'
        f'{esc(fill_fn(item["label"], vars_))}</a></td></tr></table>'
    )


def _media_html(block, style, vars_, *, fonts, fill_fn, youtube_thumb_fn):
    esc = htmllib.escape
    kind = block["type"]
    if kind == "video":
        src = block.get("poster") or block.get("thumbnail") or youtube_thumb_fn(block["url"])
        link = block["url"]
    else:
        src = block["url"]
        link = block.get("link")

    width = block.get("width", 100)
    radius = style["radius"] if block.get("round", True) else 0
    fallback_alt = "Play the video" if kind == "video" else ""
    alt = esc(fill_fn(block.get("alt") or block.get("caption") or fallback_alt, vars_))

    if src:
        img = (
            f'<img src="{esc(_abs(src))}" alt="{alt}" width="{int(528 * width / 100)}" '
            f'style="display:block;width:{width}%;max-width:100%;height:auto;border:0;border-radius:{radius}px;margin:0 auto">'
        )
    else:
        img = (
            f'<div style="background:{style["header_bg"]};border-radius:{radius}px;padding:60px 0;text-align:center;'
            f'font:600 17px {fonts[style["font"]]};color:#fff">&#9654;&nbsp; Play the video</div>'
        )
    if link:
        img = f'<a href="{esc(fill_fn(link, vars_))}" target="_blank" style="text-decoration:none">{img}</a>'

    cap = fill_fn(block.get("caption") or ("Watch the video" if kind == "video" else ""), vars_)
    cap_html = ""
    if cap:
        inner = (
            f'<a href="{esc(fill_fn(link, vars_))}" style="color:{style["link"]};text-decoration:none;font-weight:600">'
            f"&#9654;&nbsp;{esc(cap)}</a>"
            if kind == "video"
            else esc(cap)
        )
        cap_html = (
            f'<div style="font:13.5px/1.5 {fonts[style["font"]]};color:{email_template.MUTED};'
            f'margin-top:10px;text-align:center">{inner}</div>'
        )
    return f'<div style="margin:2px 0 22px;text-align:center">{img}{cap_html}</div>'


def render_block(block, vars_, style, *, fonts, fill_fn, url_ok_fn, youtube_thumb_fn):
    esc = htmllib.escape
    font_family = fonts[style["font"]]
    kind = block["type"]
    align = block.get("align") or "left"

    if kind == "heading":
        size = {"large": 28, "medium": 22, "small": 18}[block.get("size", "large")]
        html_ = (
            f'<h1 style="margin:0 0 16px;font:700 {size}px/1.25 {font_family};letter-spacing:-.3px;'
            f'color:{block.get("color") or style["heading"]};text-align:{align}">'
            f'{esc(fill_fn(block.get("text"), vars_))}</h1>'
        ) if block.get("text") else ""
    elif kind == "text":
        html_ = _paras(
            block.get("text"),
            vars_,
            style,
            block.get("size", "normal"),
            block.get("color") or style["text"],
            align,
            fonts=fonts,
            fill_fn=fill_fn,
            url_ok_fn=url_ok_fn,
        )
    elif kind == "buttons":
        buttons_html = "".join(
            _button_html(item, style, vars_, fonts=fonts, fill_fn=fill_fn)
            for item in block["items"]
        )
        html_ = f'<div style="margin:6px 0 22px;text-align:{block.get("align") or "center"}">{buttons_html}</div>'
    elif kind in ("image", "video"):
        html_ = _media_html(block, style, vars_, fonts=fonts, fill_fn=fill_fn, youtube_thumb_fn=youtube_thumb_fn)
    elif kind == "columns":
        img = ""
        if block.get("image"):
            img = (
                f'<img src="{esc(_abs(block["image"]))}" alt="" width="240" '
                f'style="display:block;width:100%;max-width:240px;height:auto;border:0;border-radius:{style["radius"]}px">'
            )
            if block.get("link"):
                img = f'<a href="{esc(fill_fn(block["link"], vars_))}" target="_blank">{img}</a>'
        txt = ""
        if block.get("heading"):
            txt += (
                f'<h2 style="margin:0 0 10px;font:700 19px/1.3 {font_family};color:{style["heading"]}">'
                f'{esc(fill_fn(block.get("heading"), vars_))}</h2>'
            )
        txt += _paras(
            block.get("text"),
            vars_,
            style,
            "normal",
            style["text"],
            "left",
            fonts=fonts,
            fill_fn=fill_fn,
            url_ok_fn=url_ok_fn,
        )
        if block.get("button_label"):
            txt += _button_html(
                {"label": block["button_label"], "url": block["button_url"]},
                style,
                vars_,
                fonts=fonts,
                fill_fn=fill_fn,
            )
        cells = [
            f'<td class="col" width="46%" valign="top" style="padding:0 12px 12px 0">{img}</td>',
            f'<td class="col" width="54%" valign="top" style="padding:0 0 12px 12px">{txt}</td>',
        ]
        if block.get("side") == "right":
            cells.reverse()
        html_ = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="margin:0 0 14px"><tr>{"".join(cells)}</tr></table>'
        )
    elif kind == "divider":
        html_ = (
            f'<div style="height:{block.get("thickness", 1)}px;background:{block.get("color", "#e6eaf1")};'
            'margin:8px 0 26px;line-height:1px;font-size:1px">&nbsp;</div>'
        )
    elif kind == "spacer":
        html_ = f'<div style="height:{block.get("height", 24)}px;line-height:1px;font-size:1px">&nbsp;</div>'
    elif kind == "html":
        html_ = fill_fn(block.get("html"), vars_, escape=True)
    else:
        html_ = ""

    if block.get("bg") or block.get("pad"):
        pad = block.get("pad") or 18
        bg_val = block.get("bg") or "transparent"
        html_ = (
            f'<div style="background:{bg_val};padding:{pad}px {pad}px {max(pad - 18, 0)}px;'
            f'border-radius:{min(style["radius"], 12)}px;margin:0 0 18px">{html_}</div>'
        )
    return html_


def render_footer(footer_text, url, unsubscribe, personal):
    esc = htmllib.escape
    if personal:
        if not unsubscribe:
            return ""
        return (
            f'<p style="margin:26px 0 0;font-size:12px;color:#8a8f98">{esc(footer_text)} '
            f'<a href="{esc(url)}" style="color:#8a8f98">Unsubscribe</a></p>'
        )

    unsub_link = f' <a href="{esc(url)}" style="color:{email_template.INK2}">Unsubscribe</a>' if unsubscribe else ""
    parts = [
        esc(footer_text) + unsub_link,
        (
            f'<a href="{esc(email_template.site())}" style="color:{email_template.INK2};text-decoration:none">'
            f'{esc(email_template.site().replace("https://", ""))}</a>'
        ),
        email_template.legal_lines(),
    ]
    return "<br>".join(parts)


def render_raw_html_footer(footer_text: str, url: str) -> str:
    return (
        f'<div style="font:12px/1.6 {email_template.FONT};color:{email_template.MUTED};text-align:center;padding:20px 12px">'
        f'{htmllib.escape(footer_text)} <a href="{htmllib.escape(url)}" style="color:{email_template.INK2}">Unsubscribe</a></div>'
    )


def render_email_layout(style, preheader, inner, footer_html, *, fonts):
    esc = htmllib.escape
    font_family = fonts[style["font"]]
    site = email_template.site()
    brand = esc(config.BRAND_NAME or "Reyoz")
    pre = (
        f'<div style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;mso-hide:all">{esc(preheader)}'
        + "&#8199;&#65279;&#847;" * 12
        + "</div>"
    ) if preheader else ""
    css = email_css()

    if style["layout"] == "personal":
        return render_template(
            "email_personal.html",
            {
                "CSS": css,
                "PRE": pre,
                "FONT": font_family,
                "INNER": inner,
                "FOOTER_HTML": footer_html,
            },
        ).rstrip("\n")

    radius = style["radius"]
    if style["header"] == "plain":
        top = f'<tr><td align="center" style="padding:0 0 22px">{email_template.logo_row(font_family)}</td></tr>'
        card_r = f"{radius}px"
    elif style["header"] == "brand":
        top = (
            f'<tr><td style="background:{style["header_bg"]};border-radius:{radius}px {radius}px 0 0;'
            f'border-top:3px solid {style["accent"]};padding:20px 28px">'
            f'<a href="{esc(site)}" style="text-decoration:none"><img src="{esc(site)}/site/favicon-192.png" '
            'width="30" height="30" alt="" style="display:inline-block;vertical-align:middle;border:0;border-radius:8px">'
            f'<span style="display:inline-block;vertical-align:middle;margin-left:10px;font:700 19px/1 {font_family};'
            f'letter-spacing:-.3px;color:#ffffff">{brand}</span></a></td></tr>'
        )
        card_r = f"0 0 {radius}px {radius}px"
    elif style["header"] == "logo" and style.get("logo_url"):
        top = (
            f'<tr><td align="center" style="padding:0 0 18px"><img src="{esc(_abs(style["logo_url"]))}" '
            f'width="{style["logo_width"]}" alt="{brand}" '
            f'style="display:block;width:{style["logo_width"]}px;max-width:100%;height:auto;border:0"></td></tr>'
        )
        card_r = f"{radius}px"
    else:
        top = ""
        card_r = f"{radius}px"

    return render_template(
        "email_card.html",
        {
            "BRAND": brand,
            "CSS": css,
            "BG": style["bg"],
            "PRE": pre,
            "TOP": top,
            "CARD": style["card"],
            "CARD_R": card_r,
            "INNER": inner,
            "FONT": font_family,
            "MUTED": email_template.MUTED,
            "FOOTER_HTML": footer_html,
        },
    ).rstrip("\n")
