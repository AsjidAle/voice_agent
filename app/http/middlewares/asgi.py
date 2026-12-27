"""ASGI middleware (pure ASGI, no per-request DB work beyond a 30 s cache).

WidgetCORS: CORS headers only for /api/widget/<key>/... and only back to that tenant's allowed
origins (security.origin_allowed). Every other route sends no CORS headers, so other websites can't
call the dashboard API from a browser at all.
SecurityHeaders: nosniff, referrer policy, HSTS on https, and a strict CSP + no framing for the
dashboard.
"""
import logging
import time
from urllib.parse import urlparse

from app.utils import config, security
from app.models import db

_req_log = logging.getLogger("uvicorn.error")

_CACHE_S = 30
_tenants = {}  # public_key -> (fetched_at, tenant subset or None)


def _tenant(key):
    hit = _tenants.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_S:
        return hit[1]
    t = db.tenants.find_one({"public_key": key}, {"domains": 1, "security": 1})
    if len(_tenants) > 10_000:
        _tenants.clear()
    _tenants[key] = (time.monotonic(), t)
    return t


def invalidate_widget_tenant_cache(public_key):
    """Drop one widget tenant from the CORS cache after platform-admin security changes."""
    _tenants.pop(public_key, None)


def _header(scope, name):
    for k, v in scope.get("headers") or []:
        if k == name:
            return v.decode("latin-1")
    return None


class BodyLimit:
    """Refuse oversized request bodies while they arrive, not after they've been read into memory or spooled:
    a Content-Length over the limit gets 413 at once, and a body that streams past it is cut off."""
    LIMITS = [("/api/billing/webhook/", 1024 * 1024), ("/api/admin/voice/clone", 26 * 1024 * 1024),
              ("/api/widget/", 6 * 1024 * 1024), ("/api/twilio/", 1024 * 1024), ("/api/signalwire/", 1024 * 1024),
              ("/api/platform/backups/upload", 4 * 1024 * 1024 * 1024)]   # a whole database backup (platform admin only)
    DEFAULT = 8 * 1024 * 1024

    def __init__(self, app):
        self.app = app

    def _limit(self, path):
        return next((n for prefix, n in self.LIMITS if path.startswith(prefix)), self.DEFAULT)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        limit = self._limit(scope["path"])
        length = _header(scope, b"content-length")
        if length and length.isdigit() and int(length) > limit:
            return await _too_large(send, scope["path"])
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body") or b"")
                if seen > limit:
                    raise _TooLarge()
            return message
        try:
            await self.app(scope, counted, send)
        except _TooLarge:
            try:
                await _too_large(send, scope["path"])
            except RuntimeError:
                pass             # a response had already started


class _TooLarge(Exception):
    pass


async def _too_large(send, path=""):
    from app.http.controllers.base import enveloped        # the dashboard APIs' error shape (app/api/base.py)
    body = b'{"success":false,"message":"Too large"}' if enveloped(path) else b'{"detail":"Too large"}'
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})


def _media_cors(send):
    """/media is public (generated speech, logos; the voice-clone recordings live elsewhere, app/voice/clone.py), and
    the call widget fetch()es each reply's audio from the business's own website: without this header the browser
    blocks it there, so a call works on our dashboard but is silent on every customer site."""
    async def wrapped(message):
        if message["type"] == "http.response.start":
            message["headers"] = list(message.get("headers") or []) + [(b"access-control-allow-origin", b"*")]
        await send(message)
    return wrapped


class WidgetCORS:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/media/") and scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, _media_cors(send))
        if scope["type"] != "http" or not scope["path"].startswith("/api/widget/"):
            return await self.app(scope, receive, send)
        origin = _header(scope, b"origin")
        parts = scope["path"].split("/")
        tenant = _tenant(parts[3]) if origin and len(parts) > 3 else None
        host = security.request_host(origin)
        allowed = bool(tenant) and security.origin_allowed(tenant, host)
        cors = [(b"access-control-allow-origin", origin.encode()), (b"vary", b"Origin"),
                (b"access-control-allow-methods", b"GET, POST, OPTIONS"),
                (b"access-control-allow-headers", b"Content-Type, X-VA-Session"),
                (b"access-control-max-age", b"600")] if allowed else [(b"vary", b"Origin")]

        if scope["method"] == "OPTIONS" and _header(scope, b"access-control-request-method"):
            await send({"type": "http.response.start", "status": 204 if allowed else 403, "headers": cors})
            return await send({"type": "http.response.body", "body": b""})

        async def send_with_cors(message):
            if message["type"] == "http.response.start":
                message["headers"] = list(message.get("headers") or []) + cors
            await send(message)
        await self.app(scope, receive, send_with_cors)


# blob: scripts: the live-call widget loads its mic AudioWorklet from a blob URL (only code already on the page can make one)
_ADMIN_CSP = ("default-src 'self'; script-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
              "media-src 'self' blob:; connect-src 'self'; frame-src 'self'; frame-ancestors 'none'; "
              "base-uri 'none'; form-action 'self'; object-src 'none'")


# the platform admin also previews emails, whose images live on other sites (YouTube thumbnails, websites)
_PLATFORM_CSP = _ADMIN_CSP.replace("img-src 'self' data: blob:", "img-src 'self' data: blob: https:")


def _home_csp():
    """The home page has our own assistant in the corner, loaded from the widget's address when that's its own
    subdomain: its script, its requests and live calls (wss), its logos and audio come from there."""
    w = config.WIDGET_URL
    if w == config.PUBLIC_URL.rstrip("/") or not w.startswith(("https://", "http://")):
        return _ADMIN_CSP
    ws = "wss://" + w.split("://", 1)[1] if w.startswith("https://") else "ws://" + w.split("://", 1)[1]
    return (_ADMIN_CSP.replace("script-src 'self'", f"script-src 'self' {w}")
                      .replace("connect-src 'self'", f"connect-src 'self' {w} {ws}")
                      .replace("img-src 'self'", f"img-src 'self' {w}")
                      .replace("media-src 'self'", f"media-src 'self' {w}"))


def _host(scope):
    """The Host the request was made to, without a port."""
    return (_header(scope, b"host") or "").lower().split(":")[0]


class WidgetHostOnly:
    """On the widget's own subdomain (config.WIDGET_URL, e.g. agent.reyoz.com) only the widget is served: widget.js,
    widget-call.js, its API and live calls (/api/widget/...), the audio and logos it plays and shows (/media/...) and
    /health. Its home page goes to the website; anything else there is not found. The website, dashboard, admin,
    billing and phone webhooks stay on the app's own address."""
    ALLOWED = ("/api/widget/", "/media/")
    FILES = ("/widget.js", "/widget-call.js", "/health")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        widget_host = (urlparse(config.WIDGET_URL).hostname or "").lower()
        if not widget_host or widget_host == security.own_host() or _host(scope) != widget_host:
            return await self.app(scope, receive, send)
        path = scope["path"]
        if path.startswith(self.ALLOWED) or path in self.FILES:
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        if path == "/robots.txt":     # nothing here for search engines
            body, status, headers = b"User-agent: *\nDisallow: /\n", 200, [(b"content-type", b"text/plain")]
        elif path == "/" and scope["method"] in ("GET", "HEAD"):
            body, status, headers = b"", 302, [(b"location", (config.BRAND_URL or config.PUBLIC_URL).encode())]
        else:
            body, status = b'{"success":false,"message":"Not found","data":null}', 404
            headers = [(b"content-type", b"application/json")]
        await send({"type": "http.response.start", "status": status,
                    "headers": headers + [(b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

# /pay: the admin policy plus Paddle.js and its checkout frame
_PAY_CSP = ("default-src 'self'; script-src 'self' https://cdn.paddle.com https://*.paddle.com; "
            "style-src 'self' 'unsafe-inline' https://*.paddle.com; img-src 'self' data: https://*.paddle.com; "
            "connect-src 'self' https://*.paddle.com; frame-src https://*.paddle.com; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'; object-src 'none'")


class SecurityHeaders:
    def __init__(self, app):
        self.app = app
        self.https = config.PUBLIC_URL.startswith("https://")
        self.home_csp = _home_csp()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        extra = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"strict-origin-when-cross-origin")]
        if self.https:
            extra.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
        if path == "/" or path.startswith(("/admin", "/platform", "/app/", "/login", "/signup", "/reset", "/dashboard")):
            csp = _PLATFORM_CSP if path.startswith("/platform") else self.home_csp if path == "/" else _ADMIN_CSP
            extra += [(b"content-security-policy", csp.encode()),
                      (b"x-frame-options", b"DENY"),
                      (b"permissions-policy", b"microphone=(self), camera=(), geolocation=()")]
            if path != "/":   # the landing page sets its own short public cache (app/api/landing.py)
                # revalidate every load (cheap 304 via ETag) so an update is never hidden by a stale cache
                extra.append((b"cache-control", b"no-cache"))
        elif path == "/pay" or path.startswith("/checkout/"):
            extra += [(b"content-security-policy", _PAY_CSP.encode()), (b"x-frame-options", b"DENY")]
        elif path.startswith("/demo"):
            extra.append((b"content-security-policy", b"frame-ancestors 'self'"))
        elif path.startswith(("/api/admin", "/api/tenants", "/api/platform", "/api/billing")):
            extra.append((b"cache-control", b"no-store"))

        # every other page (guides, blog, legal, unsubscribe) and every "not found" gets the same baseline: found
        # out from the response, since those addresses aren't a fixed list
        open_path = any(k == b"content-security-policy" for k, _ in extra) or path.startswith("/demo")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                more = extra
                if not open_path and not any(k.lower() == b"content-security-policy" for k, _ in headers):
                    ctype = next((v for k, v in headers if k.lower() == b"content-type"), b"")
                    if ctype.startswith(b"text/html") or message.get("status") == 404:
                        more = extra + [(b"content-security-policy", self.home_csp.encode()),
                                        (b"x-frame-options", b"DENY")]
                message["headers"] = headers + more
            await send(message)
        await self.app(scope, receive, send_with_headers)


class HeadAsGet:
    """Answer HEAD like GET, without the body. FastAPI routes only declare GET, so HEAD got 405, and many
    crawlers, SEO checkers, uptime monitors and link previews send HEAD first and give up on a 405."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "HEAD":
            return await self.app(scope, receive, send)
        scope = {**scope, "method": "GET"}

        async def send_headers_only(message):
            if message["type"] == "http.response.body":
                if not message.get("more_body"):
                    await send({"type": "http.response.body", "body": b"", "more_body": False})
                return
            await send(message)    # status and headers (Content-Length stays that of the GET body)

        await self.app(scope, receive, send_headers_only)


class RequestLog:
    """Resolve the real visitor IP onto scope['client'] (for uvicorn access logs too) and log HTTP and WebSocket
    requests with the client IP, including widget requests (/api/widget/...), method, path, status, and latency."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        kind = scope["type"]
        if kind not in ("http", "websocket"):
            return await self.app(scope, receive, send)

        ip = security.client_ip_from_scope(scope)
        client = scope.get("client")
        if config.TRUST_PROXY and ip and ip != "?":
            port = client[1] if client and len(client) > 1 else 0
            scope["client"] = (ip, port)

        path = scope.get("path") or ""
        origin = _header(scope, b"origin")
        t0 = time.monotonic()

        if kind == "websocket":
            extra = f" origin={origin}" if origin else ""
            _req_log.info("[ws] ip=%s CONNECT %s%s", ip, path, extra)
            try:
                return await self.app(scope, receive, send)
            finally:
                ms = int((time.monotonic() - t0) * 1000)
                _req_log.info("[ws] ip=%s CLOSE %s ms=%d", ip, path, ms)

        status = 500

        async def send_logged(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message.get("status", 500)
            await send(message)

        try:
            await self.app(scope, receive, send_logged)
        finally:
            if not (path == "/health" and status == 200):
                ms = int((time.monotonic() - t0) * 1000)
                method = scope.get("method", "?")
                extra = f" origin={origin}" if origin and path.startswith("/api/widget/") else ""
                _req_log.info("[req] ip=%s %s %s status=%s ms=%d%s", ip, method, path, status, ms, extra)
