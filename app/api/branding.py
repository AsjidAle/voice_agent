"""Branding kit: widget colour, logo, assistant name, launcher style and position.

Stored at tenants.branding (shape in app/main.py). Logos live at
DATA_DIR/media/<tenant_id>/brand/<sha1>.<ext> and are served by the /media static mount.
"""
import base64
import hashlib
import logging
import re
from collections import Counter
from typing import Literal
from urllib.parse import unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from fastapi import Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field as PField, field_validator

from .base import ApiRouter, invalid_input
from .. import config, db, security
from ..auth import tenant_for_admin

router = ApiRouter()
log = logging.getLogger(__name__)

MEDIA_DIR = config.DATA_DIR / "media"
MAX_LOGO_BYTES = 1024 * 1024
# theme: "site" = match the page's own background, "auto" = the visitor's device setting, or fixed
DEFAULTS = {"color": "#1f6feb", "logo_url": None, "assistant_name": None,
            "launcher": "icon", "position": "right", "theme": "site"}
_KEYS = ("color", "text_color", "logo_url", "assistant_name", "launcher", "position", "theme", "attention")
# The chat button's attention effect: an animation around it (ripple rings, a soft pulse, or the button floating) and a
# short message in a bubble above it, in the business's own colours. Visitors who ask for less motion see no animation.
ATTENTION_DEFAULTS = {"animate": True, "style": "ripple", "message_on": True, "message": "Have a question? Chat with us.",
                      "text_color": "#1b1f24", "bg_color": "#ffffff"}
ATTENTION_STYLES = ("ripple", "pulse", "float")
MESSAGE_MAX = 80
HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
# WordPress prints its default palette (pale pink, vivid red, ...) on every site: not brand colours
WP_PRESET_RE = re.compile(r"--wp--preset--[\w-]+\s*:[^;]*;?")
RGB_RE = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")


# ---------- colour ----------

def normalise_color(value):
    """'#ABC' / '#aabbcc' -> '#aabbcc'; anything else -> None."""
    m = re.fullmatch(r"\s*#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\s*", value or "")
    if not m:
        return None
    h = m.group(1).lower()
    return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _luminance(color):
    """WCAG relative luminance of '#rrggbb'."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def text_color_for(color):
    """White or near-black text, whichever contrasts more with the background colour."""
    return "#ffffff" if contrast(color, "#ffffff") >= contrast(color, "#111111") else "#111111"


def is_greyish(color):
    """True for whites, blacks and greys, which make poor brand colours for a launcher."""
    r, g, b = _rgb(color)
    return max(r, g, b) - min(r, g, b) < 40 or max(r, g, b) < 30


def parse_css_color(value):
    """Hex or rgb() from a CSS value -> '#rrggbb' or None."""
    value = value or ""
    m = HEX_RE.search(value)
    if m:
        return normalise_color(m.group(0))
    m = RGB_RE.search(value)
    if m and all(int(x) <= 255 for x in m.groups()):
        return "#" + "".join(f"{int(x):02x}" for x in m.groups())
    return None


# ---------- stored branding ----------

def branding_of(tenant):
    """The tenant's branding with defaults filled in and text_color computed."""
    b = {**DEFAULTS, **(tenant.get("branding") or {})}
    b["color"] = normalise_color(b.get("color")) or DEFAULTS["color"]
    b["text_color"] = text_color_for(b["color"])
    from .. import identity                       # one name for Branding and Your assistant › Identity
    b["assistant_name"] = identity.assistant_name(tenant) or None
    b["attention"] = attention_of(b.get("attention"))
    return {k: b.get(k) for k in _KEYS}


def attention_of(saved):
    """The attention settings with defaults filled in; anything unusable falls back to its default."""
    a = {**ATTENTION_DEFAULTS, **(saved if isinstance(saved, dict) else {})}
    out = dict(ATTENTION_DEFAULTS)
    out["animate"] = bool(a["animate"])
    out["message_on"] = bool(a["message_on"])
    if a["style"] in ATTENTION_STYLES:
        out["style"] = a["style"]
    if isinstance(a["message"], str):
        out["message"] = " ".join(a["message"].split())[:MESSAGE_MAX]
    for k in ("text_color", "bg_color"):
        out[k] = normalise_color(a[k] if isinstance(a[k], str) else "") or ATTENTION_DEFAULTS[k]
    if not out["message"]:
        out["message_on"] = False
    return out


def _save_branding(tenant_id, branding):
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"branding": branding}})
    return branding


# ---------- logo files ----------

def sniff_image(data):
    """File extension from magic bytes, or None if not PNG/JPEG/WEBP."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def looks_like_svg_or_ico(data):
    head = data[:512].lstrip().lower()
    return head.startswith(b"\x00\x00\x01\x00") or b"<svg" in head or head.startswith(b"<?xml")


def image_size(data, ext):
    """(width, height) for PNG/JPEG/WEBP, or None if it can't be read cheaply."""
    try:
        if ext == "png":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if ext == "webp":
            chunk = data[12:16]
            if chunk == b"VP8X":
                return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
            if chunk == b"VP8 ":
                return int.from_bytes(data[26:28], "little") & 0x3FFF, int.from_bytes(data[28:30], "little") & 0x3FFF
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if ext == "jpg":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
                i += 2 + length
    except (IndexError, ValueError):
        pass
    return None


def brand_dir(tenant_id):
    return MEDIA_DIR / tenant_id / "brand"


def store_logo(tenant_id, data):
    """Validate and save image bytes content-addressed. -> url. Raises HTTPException."""
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(413, "That image is over 1 MB. Please use a smaller PNG, JPG or WEBP.")
    ext = sniff_image(data)
    if not ext:
        raise HTTPException(415, "Please upload a PNG, JPG or WEBP image (SVG and ICO aren't supported).")
    name = f"{hashlib.sha1(data).hexdigest()}.{ext}"
    folder = brand_dir(tenant_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    url = f"/media/{tenant_id}/brand/{name}"
    # a copy in the database: hosts with a throwaway disk (free tiers) wipe files on every restart
    from bson import Binary
    db.media_files.update_one({"_id": url}, {"$set": {"tenant_id": tenant_id, "data": Binary(data), "at": db.now()}}, upsert=True)
    return url


def logo_path(tenant_id, url):
    """Local file for a logo url of this tenant, or None if it isn't one."""
    prefix = f"/media/{tenant_id}/brand/"
    name = (url or "").removeprefix(prefix)
    if not url or not url.startswith(prefix) or not re.fullmatch(r"[0-9a-f]{40}\.(png|jpg|webp)", name):
        return None
    return brand_dir(tenant_id) / name


def prune_logos(tenant_id, keep_url):
    """Delete brand files other than the current logo (old logos and unused suggestions)."""
    keep = logo_path(tenant_id, keep_url)
    folder = brand_dir(tenant_id)
    if not folder.is_dir():
        return
    for f in folder.iterdir():
        if f.is_file() and f != keep:
            f.unlink(missing_ok=True)
    db.media_files.delete_many({"tenant_id": tenant_id, "_id": {"$regex": "^/media/[^/]+/brand/", "$ne": keep_url or ""}})


def restore_media():
    """On startup: put back any logo whose file is missing (the database keeps a copy of each)."""
    n = 0
    for doc in db.media_files.find({}):
        rel = doc["_id"].removeprefix("/media/")
        path = MEDIA_DIR / rel
        if ".." in rel or path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes(doc["data"]))
        n += 1
    return n


# ---------- request models ----------

class AttentionIn(BaseModel):
    animate: bool = ATTENTION_DEFAULTS["animate"]
    style: Literal["ripple", "pulse", "float"] = ATTENTION_DEFAULTS["style"]
    message_on: bool = ATTENTION_DEFAULTS["message_on"]
    message: str = PField(default=ATTENTION_DEFAULTS["message"], max_length=MESSAGE_MAX)
    text_color: str = ATTENTION_DEFAULTS["text_color"]
    bg_color: str = ATTENTION_DEFAULTS["bg_color"]

    @field_validator("message")
    @classmethod
    def _message(cls, v):
        return " ".join(v.split())

    @field_validator("text_color", "bg_color")
    @classmethod
    def _colors(cls, v):
        c = normalise_color(v)
        if not c:
            raise ValueError("Colour must look like #1f6feb")
        return c


class BrandingIn(BaseModel):
    color: str = DEFAULTS["color"]
    logo_url: str | None = None
    assistant_name: str | None = PField(default=None, max_length=40)
    launcher: Literal["icon", "logo"] = "icon"
    position: Literal["right", "left"] = "right"
    theme: Literal["site", "auto", "light", "dark"] = "site"
    text_color: str | None = None   # ignored: always computed from color
    attention: AttentionIn | None = None   # left out: the saved settings stay as they are

    @field_validator("color")
    @classmethod
    def _color(cls, v):
        c = normalise_color(v)
        if not c:
            raise ValueError("Colour must look like #1f6feb")
        return c


# ---------- routes ----------

@router.get("/api/admin/branding")
def get_branding(tenant=Depends(tenant_for_admin)):
    return branding_of(tenant)


@router.put("/api/admin/branding")
def put_branding(body: BrandingIn, tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    current = branding_of(tenant)
    if "assistant_name" in body.model_fields_set:
        requested = (body.assistant_name or "").strip() or None
        if requested != current["assistant_name"]:
            raise HTTPException(403, "Only platform admins can change the assistant's name.")
    logo = current["logo_url"]
    if "logo_url" in body.model_fields_set:
        logo = body.logo_url or None
        if logo and logo != current["logo_url"]:
            path = logo_path(tid, logo)
            if not path or not path.is_file():
                raise HTTPException(422, "That logo isn't available any more. Please upload it again.")
    if body.attention and body.attention.message_on and not body.attention.message:
        raise HTTPException(422, "Write the message to show above the chat button, or turn the message off.")
    launcher = body.launcher if logo else "icon"
    branding = {"color": body.color, "text_color": text_color_for(body.color), "logo_url": logo,
                "assistant_name": current["assistant_name"],
                "launcher": launcher, "position": body.position, "theme": body.theme,
                "attention": attention_of(body.attention.model_dump()) if body.attention else current["attention"]}
    _save_branding(tid, branding)
    prune_logos(tid, logo)
    return branding


@router.post("/api/admin/branding/logo")
def upload_logo(file: UploadFile = File(...), tenant=Depends(tenant_for_admin)):
    data = file.file.read(MAX_LOGO_BYTES + 1)
    url = store_logo(tenant["_id"], data)
    branding = {**branding_of(tenant), "logo_url": url}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], url)
    return branding


@router.delete("/api/admin/branding/logo")
def delete_logo(tenant=Depends(tenant_for_admin)):
    branding = {**branding_of(tenant), "logo_url": None, "launcher": "icon"}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], None)
    return branding


# ---------- detect from the website ----------

def _client():
    return security.safe_client(headers={"User-Agent": config.CRAWL_USER_AGENT}, timeout=15,
                                follow_redirects=True)


def fetch_homepage(client, website):
    """-> (html, final_url). Raises HTTPException with an owner-friendly message."""
    try:
        r = client.get(website)
    except httpx.ConnectError:
        raise HTTPException(502, "We couldn't reach your website. Check the address in Settings.")
    except httpx.TimeoutException:
        raise HTTPException(502, "Your website took too long to answer. Please try again later.")
    except httpx.HTTPError:
        raise HTTPException(502, "We couldn't load your website just now. Please try again later.")
    if r.status_code in (401, 403, 429):
        raise HTTPException(502, "Your website blocked our request, so we can't read your colours "
                                 "and logo. Pick them by hand below.")
    if r.status_code >= 400:
        raise HTTPException(502, f"Your website answered with an error ({r.status_code}). Pick your colours by hand below.")
    return r.text, str(r.url)


def hex_colors(text):
    """All hex colours in a CSS string, normalised."""
    return [c for c in (normalise_color(m.group(0)) for m in HEX_RE.finditer(text or "")) if c]


def find_color(soup):
    """-> (colour, note) or (None, None)."""
    for name, note in (("theme-color", "Colour from theme-color"),
                       ("msapplication-tilecolor", "Colour from the Windows tile colour")):
        for meta in soup.find_all("meta", attrs={"name": lambda v, n=name: v and v.lower() == n}):
            c = parse_css_color(meta.get("content"))
            if c and not is_greyish(c):
                return c, note
    counts = Counter()
    for style in soup.find_all("style"):
        counts.update(hex_colors(WP_PRESET_RE.sub("", style.get_text())))
    for el in soup.select("header [style], nav [style], header[style], nav[style], button[style], "
                          "[class*=btn][style], [class*=button][style]"):
        # inline styles on visible brand elements count double
        for c in hex_colors(el.get("style", "")):
            counts[c] += 2
    for c, _ in counts.most_common():
        if not is_greyish(c):
            return c, "Colour from your site's styles (most used)"
    return None, None


# CSS variables themes use for the main brand colour, e.g. Elementor's --e-global-color-primary
BRAND_VAR_RE = re.compile(r"--[\w-]*(primary|brand|accent)[\w-]*\s*:\s*(#[0-9a-fA-F]{3,6}\b|rgba?\([^)]*\))")


def color_from_stylesheets(client, soup, base):
    """Fallback: brand-named CSS variables in up to 3 of the site's own stylesheets. -> colour|None."""
    host = urlparse(base).hostname
    hrefs = [urljoin(base, l["href"]) for l in soup.find_all("link", href=True)
             if "stylesheet" in [r.lower() for r in (l.get("rel") or [])]]
    # theme/builder settings files are the likeliest place for the palette
    hrefs = [u for u in hrefs if urlparse(u).hostname == host]
    hrefs.sort(key=lambda u: 0 if "elementor/css/post-" in u else 1 if re.search(r"custom|global|style\.css", u) else 2)
    for url in hrefs[:3]:
        css = download(client, url, limit=400_000)
        if not css:
            continue
        for m in BRAND_VAR_RE.finditer(css.decode("utf-8", "ignore")):
            c = parse_css_color(m.group(2))
            if c and not is_greyish(c):
                return c
    return None


def _placeholder_url(src):
    """Real image url hidden in a lazy-loader's SVG placeholder (ShortPixel's data-u), or None."""
    if not src.startswith("data:image/svg+xml;base64,"):
        return None
    try:
        svg = base64.b64decode(src.split(",", 1)[1][:4000] + "==").decode("utf-8", "ignore")
    except ValueError:
        return None
    m = re.search(r'data-u="([^"]+)"', svg)
    return unquote(m.group(1)) if m else None


def _img_src(img):
    for attr in ("src", "data-src", "data-lazy-src", "data-original"):
        v = (img.get(attr) or "").strip()
        if v and not v.startswith("data:"):
            return v
        if v and _placeholder_url(v):
            return _placeholder_url(v)
    srcset = (img.get("srcset") or img.get("data-srcset") or "").strip()
    return srcset.split(",")[0].split()[0] if srcset else None


def _mentions_logo(tag):
    text = " ".join([" ".join(tag.get("class") or []), tag.get("id") or "", tag.get("alt") or "",
                     (_img_src(tag) or "") if tag.name == "img" else ""]).lower()
    return "logo" in text


def same_site(url, site_host):
    """True if the image is on the site's own host, or a CDN url that names it (e.g. ShortPixel)."""
    bare = site_host.removeprefix("www.")
    if not bare:
        return False
    return (urlparse(url).hostname or "").removeprefix("www.") == bare or bare in urlparse(url).path


def logo_candidates(soup, base):
    """-> [(absolute url, where, check_size)] in order of preference.

    Within each source the site's own images come first, so review badges (Google, Checkatrade...)
    sitting in a header don't win over the real logo."""
    host = urlparse(base).hostname or ""
    tiers = []

    def tier(where, urls, check=False):
        absolute = [urljoin(base, u.strip()) for u in urls if u]
        absolute = [u for u in absolute if urlparse(u).scheme in ("http", "https")]
        absolute.sort(key=lambda u: not same_site(u, host))
        tiers.extend((u, where, check) for u in absolute)

    header_imgs = soup.select("header img, nav img, [role=banner] img, #header img, #masthead img")
    tier("the header image", [_img_src(i) for i in header_imgs
                              if _mentions_logo(i) or any(_mentions_logo(p) for p in list(i.parents)[:3])])
    tier("the first image in your header", [_img_src(header_imgs[0])] if header_imgs else [])
    tier("an image named logo", [_img_src(i) for i in soup.find_all("img") if _mentions_logo(i)])
    og = soup.find("meta", attrs={"property": "og:image"})
    tier("the share image (og:image)", [og.get("content")] if og else [], check=True)
    links = soup.find_all("link", href=True)
    tier("the Apple touch icon", [l["href"] for l in links
                                  if "apple-touch-icon" in " ".join(l.get("rel") or []).lower()])
    icons = [l for l in links if "icon" in [r.lower() for r in (l.get("rel") or [])]]
    icons.sort(key=lambda l: -max([int(n) for n in re.findall(r"\d+", l.get("sizes") or "")] or [0]))
    tier("the site icon", [l["href"] for l in icons])
    seen, out = set(), []
    for c in tiers:
        if c[0] not in seen:
            seen.add(c[0])
            out.append(c)
    return out


def download(client, url, limit=MAX_LOGO_BYTES):
    """Response bytes (at most limit + 1), or None on any network error."""
    try:
        with client.stream("GET", url) as r:
            if r.status_code >= 400:
                return None
            data = b""
            for chunk in r.iter_bytes():
                data += chunk
                if len(data) > limit:
                    break
            return data
    except httpx.HTTPError:
        return None


def find_logo(client, tenant_id, soup, base):
    """-> (logo url, notes)."""
    notes = []
    for url, where, check_size in logo_candidates(soup, base)[:8]:
        path = urlparse(url).path.lower()
        if path.endswith((".svg", ".ico")):
            notes.append(f"Skipped {where}: {path.rsplit('.', 1)[-1].upper()} files can't be used, upload a PNG instead")
            continue
        data = download(client, url)
        if not data:
            continue
        if len(data) > MAX_LOGO_BYTES:
            notes.append(f"Skipped {where}: it's over 1 MB")
            continue
        ext = sniff_image(data)
        if not ext:
            if looks_like_svg_or_ico(data):
                notes.append(f"Skipped {where}: SVG and ICO files can't be used, upload a PNG instead")
            continue
        size = image_size(data, ext)
        if check_size and (size and max(size) > 800 or not size and len(data) > 200_000):
            continue   # a big social share picture, not a logo
        return store_logo(tenant_id, data), list(dict.fromkeys(notes)) + [f"Logo from {where}"]
    return None, list(dict.fromkeys(notes))


@router.post("/api/admin/branding/detect")
def detect(tenant=Depends(tenant_for_admin)):
    website = tenant.get("website")
    if not website:
        raise HTTPException(422, "Add your website in Settings first.")
    suggested = branding_of(tenant)
    found = []
    with _client() as client:
        html, final_url = fetch_homepage(client, website)
        soup = BeautifulSoup(html, "lxml")
        base_tag = soup.find("base", href=True)
        base = urljoin(final_url, base_tag["href"]) if base_tag else final_url
        color, note = find_color(soup)
        if not color:
            color = color_from_stylesheets(client, soup, base)
            note = "Colour from your site's primary colour setting" if color else None
        if color:
            suggested.update(color=color, text_color=text_color_for(color))
            found.append(note)
        else:
            found.append("No brand colour found, kept your current one")
        logo, notes = find_logo(client, tenant["_id"], soup, base)
        found.extend(notes)
        if logo:
            suggested["logo_url"] = logo
        elif not any(n.startswith("Skipped") for n in notes):
            found.append("No logo found on your home page")
    return {"suggested": suggested, "found": found}
