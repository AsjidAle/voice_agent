"""Branding kit service: widget colors, logos, assistant name, launcher options, and website detection."""
import base64
import hashlib
import logging
import re
from collections import Counter
from urllib.parse import unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.http.controllers.base import ApiError, invalid_input
from app.models import db
from app.utils import config, security

log = logging.getLogger(__name__)

MEDIA_DIR = config.DATA_DIR / "media"
MAX_LOGO_BYTES = 1024 * 1024

DEFAULTS = {
    "color": "#1f6feb",
    "logo_url": None,
    "avatar_url": None,
    "assistant_name": None,
    "launcher": "icon",
    "position": "right",
    "theme": "site",
}

_BRANDING_KEYS = (
    "color",
    "text_color",
    "logo_url",
    "avatar_url",
    "assistant_name",
    "launcher",
    "position",
    "theme",
    "attention",
)

ATTENTION_DEFAULTS = {
    "animate": True,
    "style": "ripple",
    "message_on": True,
    "message": "Have a question? Chat with us.",
    "text_color": "#1b1f24",
    "bg_color": "#ffffff",
}
ATTENTION_STYLES = ("ripple", "pulse", "float", "glow", "bounce")
MESSAGE_MAX = 80

HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
WP_PRESET_RE = re.compile(r"--wp--preset--[\w-]+\s*:[^;]*;?")
RGB_RE = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")
BRAND_VAR_RE = re.compile(r"--[\w-]*(primary|brand|accent)[\w-]*\s*:\s*(#[0-9a-fA-F]{3,6}\b|rgba?\([^)]*\))")


# ---------- colour helpers ----------

def normalise_color(value):
    """'#ABC' / '#aabbcc' -> '#aabbcc'; anything else -> None."""
    match = re.fullmatch(r"\s*#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\s*", value or "")
    if not match:
        return None

    hex_part = match.group(1).lower()
    if len(hex_part) == 3:
        hex_part = "".join(ch * 2 for ch in hex_part)
    return "#" + hex_part


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _linearize_channel(channel):
    value = channel / 255
    if value <= 0.03928:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _luminance(color):
    """WCAG relative luminance of '#rrggbb'."""
    r, g, b = (_linearize_channel(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    lighter, darker = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def text_color_for(color):
    """White or near-black text, whichever contrasts more with the background colour."""
    if contrast(color, "#ffffff") >= contrast(color, "#111111"):
        return "#ffffff"
    return "#111111"


def is_greyish(color):
    """True for whites, blacks and greys, which make poor brand colours for a launcher."""
    r, g, b = _rgb(color)
    spread = max(r, g, b) - min(r, g, b)
    return spread < 40 or max(r, g, b) < 30


def parse_css_color(value):
    """Hex or rgb() from a CSS value -> '#rrggbb' or None."""
    text = value or ""

    hex_match = HEX_RE.search(text)
    if hex_match:
        return normalise_color(hex_match.group(0))

    rgb_match = RGB_RE.search(text)
    if rgb_match and all(int(ch) <= 255 for ch in rgb_match.groups()):
        return "#" + "".join(f"{int(ch):02x}" for ch in rgb_match.groups())

    return None


# ---------- stored branding ----------

def attention_of(saved):
    """Fill defaults for the launcher attention effect, discarding unusable values."""
    source = saved if isinstance(saved, dict) else {}
    merged = {**ATTENTION_DEFAULTS, **source}

    out = dict(ATTENTION_DEFAULTS)
    out["animate"] = bool(merged["animate"])
    out["message_on"] = bool(merged["message_on"])

    if merged["style"] in ATTENTION_STYLES:
        out["style"] = merged["style"]

    if isinstance(merged["message"], str):
        out["message"] = " ".join(merged["message"].split())[:MESSAGE_MAX]

    for key in ("text_color", "bg_color"):
        raw_val = merged[key] if isinstance(merged[key], str) else ""
        out[key] = normalise_color(raw_val) or ATTENTION_DEFAULTS[key]

    if not out["message"]:
        out["message_on"] = False

    return out


def branding_of(tenant):
    """The tenant's branding with defaults filled in and text_color computed."""
    from app.services import identity

    saved = tenant.get("branding") or {}
    merged = {**DEFAULTS, **saved}
    merged["color"] = normalise_color(merged.get("color")) or DEFAULTS["color"]
    merged["text_color"] = text_color_for(merged["color"])
    merged["assistant_name"] = identity.assistant_name(tenant) or None
    merged["attention"] = attention_of(merged.get("attention"))

    return {k: merged.get(k) for k in _BRANDING_KEYS}


def _save_branding(tenant_id, branding):
    fields = {f"branding.{key}": value for key, value in branding.items() if key != "assistant_name"}
    db.tenants.update_one({"_id": tenant_id}, {"$set": fields})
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


def _webp_size(data):
    chunk = data[12:16]
    if chunk == b"VP8X":
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return width, height
    if chunk == b"VP8 ":
        width = int.from_bytes(data[26:28], "little") & 0x3FFF
        height = int.from_bytes(data[28:30], "little") & 0x3FFF
        return width, height
    if chunk == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None


def _jpg_size(data):
    offset = 2
    while offset + 9 < len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        marker = data[offset + 1]
        length = int.from_bytes(data[offset + 2:offset + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height = int.from_bytes(data[offset + 5:offset + 7], "big")
            width = int.from_bytes(data[offset + 7:offset + 9], "big")
            return width, height
        offset += 2 + length
    return None


def image_size(data, ext):
    """(width, height) for PNG/JPEG/WEBP, or None if it can't be read cheaply."""
    try:
        if ext == "png":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if ext == "webp":
            return _webp_size(data)
        if ext == "jpg":
            return _jpg_size(data)
    except (IndexError, ValueError):
        return None
    return None


def brand_dir(tenant_id):
    return MEDIA_DIR / tenant_id / "brand"


def store_logo(tenant_id, data):
    """Validate and save image bytes content-addressed. -> url."""
    from bson import Binary

    if len(data) > MAX_LOGO_BYTES:
        raise ApiError("That image is over 1 MB. Please use a smaller PNG, JPG or WEBP.", 413)

    ext = sniff_image(data)
    if not ext:
        raise ApiError("Please upload a PNG, JPG or WEBP image (SVG and ICO aren't supported).", 415)

    name = f"{hashlib.sha1(data).hexdigest()}.{ext}"
    folder = brand_dir(tenant_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)

    url = f"/media/{tenant_id}/brand/{name}"
    db.media_files.update_one(
        {"_id": url},
        {"$set": {"tenant_id": tenant_id, "data": Binary(data), "at": db.now()}},
        upsert=True,
    )
    return url


def logo_path(tenant_id, url):
    """Local file path for a logo url of this tenant, or None if invalid."""
    prefix = f"/media/{tenant_id}/brand/"
    name = (url or "").removeprefix(prefix)
    if not url or not url.startswith(prefix) or not re.fullmatch(r"[0-9a-f]{40}\.(png|jpg|webp)", name):
        return None
    return brand_dir(tenant_id) / name


def prune_logos(tenant_id, *keep_urls):
    """Delete brand files other than the selected launcher and avatar images."""
    keep = {logo_path(tenant_id, url) for url in keep_urls if url}
    folder = brand_dir(tenant_id)
    if not folder.is_dir():
        return

    for file_path in folder.iterdir():
        if file_path.is_file() and file_path not in keep:
            file_path.unlink(missing_ok=True)

    db.media_files.delete_many({
        "tenant_id": tenant_id,
        "_id": {"$regex": "^/media/[^/]+/brand/", "$nin": [url for url in keep_urls if url]},
    })


def restore_media():
    """On startup: restore any logo whose file is missing from MongoDB."""
    restored = 0
    for doc in db.media_files.find({}):
        rel = doc["_id"].removeprefix("/media/")
        path = MEDIA_DIR / rel
        if ".." in rel or path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes(doc["data"]))
        restored += 1
    return restored


# ---------- branding updates ----------

def update_branding(tenant, body):
    tid = tenant["_id"]
    current = branding_of(tenant)
    logo = current["logo_url"]
    avatar = current["avatar_url"]

    if "logo_url" in body.model_fields_set:
        logo = body.logo_url or None
        if logo and logo != current["logo_url"]:
            path = logo_path(tid, logo)
            if not path or not path.is_file():
                raise ApiError("That logo isn't available any more. Please upload it again.", 422)

    if body.attention and body.attention.message_on and not body.attention.message:
        raise ApiError("Write the message to show above the chat button, or turn the message off.", 422)

    if "assistant_name" in body.model_fields_set:
        incoming_name = (body.assistant_name or "").strip() or None
        existing_name = (current.get("assistant_name") or "").strip() or None
        if incoming_name != existing_name:
            raise ApiError("Only platform admins can change the assistant's name.", 403)

    launcher = body.launcher if logo else "icon"
    if "avatar_url" in body.model_fields_set:
        avatar = body.avatar_url or None
        if avatar and avatar != current["avatar_url"]:
            path = logo_path(tid, avatar)
            if not path or not path.is_file():
                raise ApiError("That avatar isn't available any more. Please upload it again.", 422)

    attention_payload = body.attention.model_dump() if body.attention else current["attention"]
    branding = {
        "color": body.color,
        "text_color": text_color_for(body.color),
        "logo_url": logo,
        "avatar_url": avatar,
        "assistant_name": current.get("assistant_name"),
        "launcher": launcher,
        "position": body.position,
        "theme": body.theme,
        "attention": attention_of(attention_payload),
    }

    _save_branding(tid, branding)
    prune_logos(tid, logo, avatar)
    return branding


def save_uploaded_logo(tenant, data):
    url = store_logo(tenant["_id"], data)
    branding = {**branding_of(tenant), "logo_url": url, "launcher": "logo"}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], url, branding.get("avatar_url"))
    return branding


def remove_logo(tenant):
    branding = {**branding_of(tenant), "logo_url": None, "launcher": "icon"}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], branding.get("avatar_url"))
    return branding


def save_uploaded_avatar(tenant, data):
    url = store_logo(tenant["_id"], data)
    branding = {**branding_of(tenant), "avatar_url": url}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], branding.get("logo_url"), url)
    return branding


def remove_avatar(tenant):
    branding = {**branding_of(tenant), "avatar_url": None}
    _save_branding(tenant["_id"], branding)
    prune_logos(tenant["_id"], branding.get("logo_url"))
    return branding


# ---------- website detection ----------

def _client():
    return security.safe_client(
        headers={"User-Agent": config.CRAWL_USER_AGENT},
        timeout=15,
        follow_redirects=True,
    )


def fetch_homepage(client, website):
    """-> (html, final_url). Raises ApiError with an owner-friendly message."""
    try:
        response = client.get(website)
    except httpx.ConnectError as exc:
        raise ApiError("We couldn't reach your website. Check the address in Settings.", 502) from exc
    except httpx.TimeoutException as exc:
        raise ApiError("Your website took too long to answer. Please try again later.", 502) from exc
    except httpx.HTTPError as exc:
        raise ApiError("We couldn't load your website just now. Please try again later.", 502) from exc

    if response.status_code in (401, 403, 429):
        raise ApiError(
            "Your website blocked our request, so we can't read your colours and logo. Pick them by hand below.",
            502,
        )
    if response.status_code >= 400:
        raise ApiError(
            f"Your website answered with an error ({response.status_code}). Pick your colours by hand below.",
            502,
        )

    return response.text, str(response.url)


def hex_colors(text):
    """All hex colours in a CSS string, normalised."""
    colors = []
    for match in HEX_RE.finditer(text or ""):
        colour = normalise_color(match.group(0))
        if colour:
            colors.append(colour)
    return colors


def find_color(soup):
    """-> (colour, note) or (None, None)."""
    meta_targets = (
        ("theme-color", "Colour from theme-color"),
        ("msapplication-tilecolor", "Colour from the Windows tile colour"),
    )
    for name, note in meta_targets:
        metas = soup.find_all("meta", attrs={"name": lambda v, n=name: v and v.lower() == n})
        for meta in metas:
            colour = parse_css_color(meta.get("content"))
            if colour and not is_greyish(colour):
                return colour, note

    counts = Counter()
    for style in soup.find_all("style"):
        counts.update(hex_colors(WP_PRESET_RE.sub("", style.get_text())))

    selector = (
        "header [style], nav [style], header[style], nav[style], button[style], "
        "[class*=btn][style], [class*=button][style]"
    )
    for el in soup.select(selector):
        for colour in hex_colors(el.get("style", "")):
            counts[colour] += 2

    for colour, _ in counts.most_common():
        if not is_greyish(colour):
            return colour, "Colour from your site's styles (most used)"

    return None, None


def color_from_stylesheets(client, soup, base):
    """Fallback: brand-named CSS variables in up to 3 of the site's own stylesheets."""
    host = urlparse(base).hostname
    hrefs = []
    for link in soup.find_all("link", href=True):
        rels = [r.lower() for r in (link.get("rel") or [])]
        if "stylesheet" not in rels:
            continue
        url = urljoin(base, link["href"])
        if urlparse(url).hostname == host:
            hrefs.append(url)

    def _sheet_priority(url):
        if "elementor/css/post-" in url:
            return 0
        if re.search(r"custom|global|style\.css", url):
            return 1
        return 2

    hrefs.sort(key=_sheet_priority)

    for url in hrefs[:3]:
        css = download(client, url, limit=400_000)
        if not css:
            continue
        for match in BRAND_VAR_RE.finditer(css.decode("utf-8", "ignore")):
            colour = parse_css_color(match.group(2))
            if colour and not is_greyish(colour):
                return colour

    return None


def _placeholder_url(src):
    """Real image url hidden in a lazy-loader's SVG placeholder (ShortPixel's data-u), or None."""
    if not src.startswith("data:image/svg+xml;base64,"):
        return None
    try:
        encoded = src.split(",", 1)[1][:4000] + "=="
        svg = base64.b64decode(encoded).decode("utf-8", "ignore")
    except ValueError:
        return None
    match = re.search(r'data-u="([^"]+)"', svg)
    return unquote(match.group(1)) if match else None


def _img_src(img):
    for attr in ("src", "data-src", "data-lazy-src", "data-original"):
        val = (img.get(attr) or "").strip()
        if not val:
            continue
        if not val.startswith("data:"):
            return val
        placeholder = _placeholder_url(val)
        if placeholder:
            return placeholder

    srcset = (img.get("srcset") or img.get("data-srcset") or "").strip()
    return srcset.split(",")[0].split()[0] if srcset else None


def _mentions_logo(tag):
    parts = [
        " ".join(tag.get("class") or []),
        tag.get("id") or "",
        tag.get("alt") or "",
        (_img_src(tag) or "") if tag.name == "img" else "",
    ]
    return "logo" in " ".join(parts).lower()


def same_site(url, site_host):
    """True if the image is on the site's own host, or a CDN url that names it."""
    bare = site_host.removeprefix("www.")
    if not bare:
        return False
    parsed = urlparse(url)
    img_host = (parsed.hostname or "").removeprefix("www.")
    return img_host == bare or bare in parsed.path


def logo_candidates(soup, base):
    """-> [(absolute url, where, check_size)] in order of preference."""
    host = urlparse(base).hostname or ""
    tiers = []

    def add_tier(where, urls, check=False):
        absolute = [urljoin(base, u.strip()) for u in urls if u]
        http_urls = [u for u in absolute if urlparse(u).scheme in ("http", "https")]
        http_urls.sort(key=lambda u: not same_site(u, host))
        for url in http_urls:
            tiers.append((url, where, check))

    header_imgs = soup.select("header img, nav img, [role=banner] img, #header img, #masthead img")
    logo_header_urls = [
        _img_src(img)
        for img in header_imgs
        if _mentions_logo(img) or any(_mentions_logo(parent) for parent in list(img.parents)[:3])
    ]
    add_tier("the header image", logo_header_urls)
    add_tier("the first image in your header", [_img_src(header_imgs[0])] if header_imgs else [])
    add_tier("an image named logo", [_img_src(img) for img in soup.find_all("img") if _mentions_logo(img)])

    og_meta = soup.find("meta", attrs={"property": "og:image"})
    add_tier("the share image (og:image)", [og_meta.get("content")] if og_meta else [], check=True)

    links = soup.find_all("link", href=True)
    apple_icons = [
        link["href"]
        for link in links
        if "apple-touch-icon" in " ".join(link.get("rel") or []).lower()
    ]
    add_tier("the Apple touch icon", apple_icons)

    icons = [link for link in links if "icon" in [r.lower() for r in (link.get("rel") or [])]]
    icons.sort(key=lambda l: -max([int(n) for n in re.findall(r"\d+", l.get("sizes") or "")] or [0]))
    add_tier("the site icon", [link["href"] for link in icons])

    seen = set()
    unique = []
    for candidate in tiers:
        if candidate[0] not in seen:
            seen.add(candidate[0])
            unique.append(candidate)
    return unique


def download(client, url, limit=MAX_LOGO_BYTES):
    """Response bytes (at most limit + 1), or None on any network error."""
    try:
        with client.stream("GET", url) as response:
            if response.status_code >= 400:
                return None
            data = b""
            for chunk in response.iter_bytes():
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
            ext_label = path.rsplit(".", 1)[-1].upper()
            notes.append(f"Skipped {where}: {ext_label} files can't be used, upload a PNG instead")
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
        too_large_for_og = (size and max(size) > 800) or (not size and len(data) > 200_000)
        if check_size and too_large_for_og:
            continue

        unique_notes = list(dict.fromkeys(notes))
        return store_logo(tenant_id, data), unique_notes + [f"Logo from {where}"]

    return None, list(dict.fromkeys(notes))


def detect_from_website(tenant):
    website = tenant.get("website")
    if not website:
        raise ApiError("Add your website in Settings first.", 422)

    suggested = branding_of(tenant)
    found = []

    with _client() as client:
        html_doc, final_url = fetch_homepage(client, website)
        soup = BeautifulSoup(html_doc, "lxml")
        base_tag = soup.find("base", href=True)
        base_url = urljoin(final_url, base_tag["href"]) if base_tag else final_url

        color, note = find_color(soup)
        if not color:
            color = color_from_stylesheets(client, soup, base_url)
            note = "Colour from your site's primary colour setting" if color else None

        if color:
            suggested.update(color=color, text_color=text_color_for(color))
            found.append(note)
        else:
            found.append("No brand colour found, kept your current one")

        logo, notes = find_logo(client, tenant["_id"], soup, base_url)
        found.extend(notes)
        if logo:
            suggested["logo_url"] = logo
        elif not any(n.startswith("Skipped") for n in notes):
            found.append("No logo found on your home page")

    return {"suggested": suggested, "found": found}
