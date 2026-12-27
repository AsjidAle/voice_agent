"""Protection for the public widget API and the server itself.

Layers (each cheap, together they hold):
  1. Origin allowlist: the widget answers only pages on the owner's websites (+ optional subdomains,
     optional localhost for testing). Requests with no Origin/Referer are refused. CORS headers are
     only ever sent back to an allowed origin (see main.WidgetCORS).
  2. Session tokens: /config issues a short-lived HMAC token bound to the tenant and the page's host;
     chat, voice and calls must present it. Scripts that skip the widget get nothing.
  3. Rate limits per client IP (and per tenant) on every widget endpoint, failed dashboard logins and
     sign-ups; daily caps per tenant on messages, voice turns and call minutes.
  4. Safe outbound fetching: the crawler, logo detection and calendar reads refuse private, loopback
     and cloud-metadata addresses (server-side request forgery), also after redirects.
  5. Dashboard keys are stored only as SHA-256 hashes and can be rotated.
Origin headers can be forged by non-browser clients, so 1-2 stop other websites and casual scripts;
3 is what bounds the damage from a determined one.
"""
import hashlib
import hmac
import ipaddress
import os
import re
import secrets
import socket
import threading
import time
from datetime import timedelta, timezone
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

from app.utils import config
from app.models import db

# ---------- settings ----------

DEFAULTS = {
    "allow_subdomains": False,     # also allow shop.example.com when example.com is listed
    "allow_localhost": None,       # None = on; only where the server allows it (config.ALLOW_LOCALHOST), else always off
    "daily_messages": 3000,        # chat messages + voice turns per day across all visitors
    "daily_call_minutes": 300,
    "calls_at_once": 3,
    # IP-based credit protection caps (anti-DDoS & anti-drain):
    "ip_daily_messages": 50,       # max messages/turns a single IP may consume per day
    "ip_hourly_messages": 25,      # max messages/turns a single IP may consume per hour
    "ip_daily_call_minutes": 10,   # max live call minutes a single IP may consume per day
    "ip_daily_calls": 3,           # max live calls a single IP may initiate per day
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def settings(tenant):
    """Owner-editable security settings (never includes the session secret). Testing on localhost exists only where
    the server allows it (config.ALLOW_LOCALHOST, on in development): in production it's off for every business,
    whatever one chose before, and the dashboard doesn't offer it (a localhost page also skips the paid-plan check)."""
    s = {**DEFAULTS, **{k: v for k, v in (tenant.get("security") or {}).items() if k in DEFAULTS}}
    if not config.ALLOW_LOCALHOST:
        s["allow_localhost"] = False
    elif s["allow_localhost"] is None:
        s["allow_localhost"] = True
    return s


# ---------- 1. origins ----------

def request_host(origin, referer=None):
    """Host of the page making the request, from Origin (or Referer as a fallback)."""
    for value in (origin, referer):
        host = (urlparse(value or "").hostname or "").lower().rstrip(".")
        if host:
            return host
    return ""


def own_host():
    """The app's own host name (its dashboard and test playground)."""
    return (urlparse(config.PUBLIC_URL).hostname or "").lower()


def origin_allowed(tenant, host):
    if not host:
        return False
    s = settings(tenant)
    if host in LOCAL_HOSTS:
        return bool(s["allow_localhost"])
    if host == own_host():
        return True  # our own dashboard playground and demo page
    demo = tenant.get("security") or {}
    demo_host = request_host(demo.get("demo_origin"))
    demo_expires = demo.get("demo_origin_expires_at")
    if demo_host == host and demo_expires and demo_expires > db.now():
        return True  # temporary, platform-admin-granted origin for a recorded demo
    domains = [d.lower() for d in tenant.get("domains") or []]
    if host in domains:
        return True
    return bool(s["allow_subdomains"]) and any(host.endswith("." + d) for d in domains)


def check_origin(tenant, origin, referer, ip, path):
    host = request_host(origin, referer)
    if not origin_allowed(tenant, host):
        log_event(tenant["_id"], "origin_blocked", host or "(none)", ip, path)
        if not host:
            raise HTTPException(403, "Requests must come from the business's website")
        raise HTTPException(403, "This agent is not enabled on this website")
    return host


# ---------- 2. session tokens ----------

# Each tenant has its own random session secret (tenants.security.session_secret); the signing key is
# HMAC(master, tenant secret). So a token only ever works for its own business, one business's
# sessions can be reset alone, and a database leak alone can't forge tokens (the master isn't in it).
# The tenant doc is already loaded by the request and keys are cached, so this costs one HMAC.

def _master():
    """SESSION_SECRET from the environment, else a random one kept in DATA_DIR so restarts keep sessions."""
    if config.SESSION_SECRET:
        return config.SESSION_SECRET.encode()
    path = config.DATA_DIR / ".session_secret"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48))
        os.chmod(path, 0o600)
    return path.read_text().strip().encode()


_MASTER = None
_keys = {}  # (tenant_id, tenant secret) -> signing key
SESSION_HOURS = 12


def _tenant_secret(tenant):
    """The tenant's own secret, created on first use (one write per tenant, ever)."""
    sec = tenant.setdefault("security", {})
    if not sec.get("session_secret"):
        new = secrets.token_urlsafe(32)
        db.tenants.update_one({"_id": tenant["_id"], "security.session_secret": {"$exists": False}},
                              {"$set": {"security.session_secret": new}})
        # another request may have won the race: use whatever is stored
        stored = (db.tenants.find_one({"_id": tenant["_id"]}, {"security.session_secret": 1}) or {})
        sec["session_secret"] = (stored.get("security") or {}).get("session_secret") or new
    return sec["session_secret"]


def _key(tenant):
    global _MASTER
    ts = _tenant_secret(tenant)
    k = _keys.get((tenant["_id"], ts))
    if k is None:
        _MASTER = _MASTER or _master()
        k = hmac.new(_MASTER, ts.encode(), hashlib.sha256).digest()
        if len(_keys) > 50_000:
            _keys.clear()
        _keys[(tenant["_id"], ts)] = k
    return k


def _sign(tenant, host, exp):
    return hmac.new(_key(tenant), f"{host}|{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def issue_session(tenant, host):
    exp = int(time.time()) + SESSION_HOURS * 3600
    return f"{exp}.{_sign(tenant, host, exp)}"


def check_session(tenant, host, token, ip, path):
    try:
        exp, sig = (token or "").split(".", 1)
        valid = int(exp) > time.time() and hmac.compare_digest(sig, _sign(tenant, host, exp))
    except ValueError:
        valid = False
    if not valid:
        log_event(tenant["_id"], "bad_session", host, ip, path)
        raise HTTPException(401, "session_expired")


def rotate_session_secret(tenant_id):
    """New secret for one business: every visitor's session for it ends (the widget renews silently)."""
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"security.session_secret": secrets.token_urlsafe(32)}})


# ---------- 3. rate limits and daily caps ----------

class Limiter:
    """In-memory token buckets keyed by string. Per process: fine for one app server; use Redis when
    there are several behind a load balancer."""

    def __init__(self):
        self._b, self._lock = {}, threading.Lock()

    def allow(self, key, per_minute, burst=None):
        cap = burst or max(per_minute, 1)
        now = time.monotonic()
        with self._lock:
            tokens, at = self._b.get(key, (cap, now))
            tokens = min(cap, tokens + (now - at) * per_minute / 60)
            ok = tokens >= 1
            self._b[key] = (tokens - 1 if ok else tokens, now)
            if len(self._b) > 100_000:
                self._b.clear()  # crude memory bound under attack
            return ok


limiter = Limiter()

# requests per minute per client IP (and per tenant, across all IPs)
LIMITS = {
    "config": (30, 2000), "ping": (6, 2000), "chat": (10, 1200), "voice": (6, 600),
    "greeting": (15, 1000), "call": (4, 120),   # hanging up and calling straight back must work; call slots + minutes cap the cost
    "listen": (60, 4000),  # live transcript while a visitor records a voice message: about one a second
    "poll": (30, 6000),   # handover updates: the widget asks every ~2.5 s, only while a person is involved
}


class DebounceGuard:
    """In-memory timestamp tracker to enforce minimum pacing between consecutive requests from the same IP.
    Protects against automated rapid-fire clickers, script loops, and burst flooding."""

    def __init__(self):
        self._last = {}
        self._lock = threading.Lock()

    def allow(self, key: str, min_interval_seconds: float) -> bool:
        now = time.monotonic()
        with self._lock:
            last_time = self._last.get(key, 0.0)
            if now - last_time < min_interval_seconds:
                return False
            self._last[key] = now
            if len(self._last) > 100_000:
                cutoff = now - 60.0
                self._last = {k: v for k, v in self._last.items() if v >= cutoff}
            return True


debounce = DebounceGuard()
CHAT_DEBOUNCE_S = 1.0     # min 1.0s between chat messages / voice turns from the same IP
CALL_DEBOUNCE_S = 3.0     # min 3s between call attempts from the same IP (double clicks, scripted loops)


def unlimited(ip):
    """LOCAL_TESTING (app/config.py) and the request comes from this computer: skip rate limits and daily caps."""
    if not config.LOCAL_TESTING or not ip:
        return False
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return ip == "localhost"


def check_debounce(tenant, kind, ip, path, min_interval=None):
    """Refuse requests arriving faster than min_interval from the same IP.
    Rejection happens BEFORE any credit is deducted, DB queries occur, or models are called."""
    if unlimited(ip):
        return
    interval = min_interval or (CALL_DEBOUNCE_S if kind == "call" else CHAT_DEBOUNCE_S)
    key = f"{kind}:{tenant['_id']}:{ip}"
    if not debounce.allow(key, interval):
        log_event(tenant["_id"], "debounced", kind, ip, path)
        raise HTTPException(429, "Too many requests, please slow down and wait a moment.")


def _trusted_proxy(ip):
    """A hop we put in front of the app ourselves: private/loopback addresses, or TRUSTED_PROXIES (CIDRs)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if a.is_private or a.is_loopback:
        return True
    return any(a in ipaddress.ip_network(n.strip(), strict=False) for n in config.TRUSTED_PROXIES if n.strip())


def client_country(request):
    """The visitor's country ("GB", "IN") from the edge's header (Cloudflare's CF-IPCountry), or None: no header, an
    unknown location ("XX") or Tor ("T1"). Only a hint for reading a phone number written the way it's dialled at
    home; nothing is allowed or refused by it."""
    v = (request.headers.get("cf-ipcountry") or "").strip().upper()
    return v if re.fullmatch(r"[A-Z]{2}", v) and v not in ("XX", "T1") else None


def client_ip_from_scope(scope):
    """Resolve the visitor's address from an ASGI scope (HTTP or WebSocket).

    Behind a proxy (TRUST_PROXY=1), checks CLIENT_IP_HEADER (e.g. cf-connecting-ip), then X-Forwarded-For from the
    right: each proxy appends the address it saw, so the last hop that isn't one of ours is the client.
    """
    client = scope.get("client")
    peer = client[0] if client else "?"
    if not config.TRUST_PROXY:
        return peer
    headers = {}
    for k, v in scope.get("headers") or []:
        lk = k.lower()
        val = v.decode("latin-1")
        headers[lk] = f"{headers[lk]}, {val}" if lk in headers else val
    if config.CLIENT_IP_HEADER:
        v = (headers.get(config.CLIENT_IP_HEADER.encode("latin-1")) or "").strip()
        if v:
            return v
    xff = headers.get(b"x-forwarded-for") or ""
    hops = [h.strip() for h in xff.split(",") if h.strip()]
    for hop in reversed(hops):
        if not _trusted_proxy(hop):
            return hop
    return hops[0] if hops else peer


def client_ip(request):
    """The visitor's address for rate limits and logging."""
    if hasattr(request, "scope"):
        return client_ip_from_scope(request.scope)
    peer = request.client.host if request.client else "?"
    if not config.TRUST_PROXY:
        return peer
    if config.CLIENT_IP_HEADER:
        v = (request.headers.get(config.CLIENT_IP_HEADER) or "").strip()
        if v:
            return v
    hops = [h.strip() for h in (request.headers.get("x-forwarded-for") or "").split(",") if h.strip()]
    for hop in reversed(hops):
        if not _trusted_proxy(hop):
            return hop
    return hops[0] if hops else peer


def rate_limit(tenant, kind, ip, path):
    if unlimited(ip):
        return
    per_ip, per_tenant = LIMITS.get(kind, (30, 2000))
    if not limiter.allow(f"ip:{kind}:{ip}", per_ip) or not limiter.allow(f"t:{kind}:{tenant['_id']}", per_tenant):
        log_event(tenant["_id"], "rate_limited", kind, ip, path)
        raise HTTPException(429, "Too many requests, please wait a moment.")


def _day():
    return db.now().strftime("%Y-%m-%d")


def usage_today(tenant_id):
    doc = db.usage.find_one({"_id": f"{tenant_id}:{_day()}"}) or {}
    return {"messages": doc.get("messages", 0), "call_seconds": doc.get("call_seconds", 0)}


def ip_usage_today(tenant_id, ip):
    """Usage today for a single IP: messages, call seconds, calls initiated, and hour messages."""
    if not ip:
        return {"messages": 0, "call_seconds": 0, "calls": 0, "hour_messages": 0}
    doc = db.usage_ip.find_one({"_id": f"{tenant_id}:{ip}:{_day()}"}) or {}
    cur_hour = str(db.now().hour)
    return {
        "messages": doc.get("messages", 0),
        "call_seconds": doc.get("call_seconds", 0),
        "calls": doc.get("calls", 0),
        "hour_messages": (doc.get("hours") or {}).get(cur_hour, 0),
    }


def record_call_start(tenant_id, ip):
    """Record a live call started by this IP today."""
    if not ip:
        return
    db.usage_ip.update_one(
        {"_id": f"{tenant_id}:{ip}:{_day()}"},
        {"$inc": {"calls": 1}, "$set": {"last_at": db.now(), "tenant_id": tenant_id, "ip": ip, "day": _day()}},
        upsert=True
    )


def use_message(tenant, ip, path):
    """Count one chat message / voice turn.
    Crucial anti-DDoS / credit protection:
      1. Checks the client IP's daily and hourly message cap first.
      2. If the IP has exceeded its safe quota, refuse with 429 WITHOUT consuming the tenant's daily credit!
      3. Only when within IP limits does it increment the tenant's shared daily quota."""
    if unlimited(ip):
        return
    sec = settings(tenant)
    ip_daily_cap = sec.get("ip_daily_messages", 50)
    ip_hourly_cap = sec.get("ip_hourly_messages", 25)
    cur_hour = str(db.now().hour)
    ip_id = f"{tenant['_id']}:{ip}:{_day()}"

    # Step 1: Check & increment per-IP daily and hourly usage
    ip_doc = db.usage_ip.find_one_and_update(
        {"_id": ip_id},
        {"$inc": {"messages": 1, f"hours.{cur_hour}": 1},
         "$set": {"last_at": db.now(), "tenant_id": tenant["_id"], "ip": ip, "day": _day()}},
        upsert=True,
        return_document=True
    )
    if ip_doc.get("messages", 0) > ip_daily_cap:
        log_event(tenant["_id"], "ip_credit_cap", "messages_day", ip, path)
        raise HTTPException(429, "You have reached the maximum message limit for today. Please contact us directly by phone or email.")
    if (ip_doc.get("hours") or {}).get(cur_hour, 0) > ip_hourly_cap:
        log_event(tenant["_id"], "ip_credit_cap", "messages_hour", ip, path)
        raise HTTPException(429, "You are sending messages very quickly. Please wait a while before continuing.")

    # Step 2: Only after IP checks pass do we consume from the tenant's shared pool
    cap = sec["daily_messages"]
    doc = db.usage.find_one_and_update(
        {"_id": f"{tenant['_id']}:{_day()}"},
        {"$inc": {"messages": 1}, "$setOnInsert": {"tenant_id": tenant["_id"]}},
        upsert=True,
        return_document=True
    )
    if doc["messages"] > cap:
        log_event(tenant["_id"], "daily_cap", "messages", ip, path)
        raise HTTPException(429, "We're very busy right now. Please call or email us directly.")


def call_minutes_left(tenant):
    used = usage_today(tenant["_id"])["call_seconds"]
    return settings(tenant)["daily_call_minutes"] - used / 60


def add_call_seconds(tenant_id, seconds, ip=None):
    sec_int = int(seconds)
    db.usage.update_one({"_id": f"{tenant_id}:{_day()}"},
                        {"$inc": {"call_seconds": sec_int}, "$setOnInsert": {"tenant_id": tenant_id}}, upsert=True)
    if ip:
        db.usage_ip.update_one({"_id": f"{tenant_id}:{ip}:{_day()}"},
                               {"$inc": {"call_seconds": sec_int},
                                "$set": {"last_at": db.now(), "tenant_id": tenant_id, "ip": ip, "day": _day()}},
                               upsert=True)


# ---------- 3b. call slots and minutes, claimed atomically (browser and phone calls, any number of workers) ----------
# call_leases {_id: tenant_id, v: version, leases: [{id, started_at, ends_by, expires_at}]}. A call claims a lease with a
# compare-and-set on v, so two calls arriving together can never both take the last slot or the same minutes. A lease
# lasts until the call's own time limit (+ a margin), so one left by a crashed worker frees itself.
LEASE_MARGIN_S = 120
MIN_CALL_S = 30


def reserve_call(tenant, lease_id, max_s, ignore_minutes=False):
    """-> (seconds this call may last, None) or (0, "busy" | "minutes"). The seconds already promised to the
    business's other live calls are set aside, so a one-minute balance can't fund several long calls."""
    from pymongo.errors import DuplicateKeyError
    tid, cap = tenant["_id"], settings(tenant)["calls_at_once"]
    for _ in range(8):
        now = db.now()
        doc = db.call_leases.find_one({"_id": tid}) or {"v": 0, "leases": [], "_new": True}
        live = [lease for lease in doc.get("leases") or [] if _aware(lease["expires_at"]) > now]
        if len(live) >= cap:
            return 0, "busy"
        promised = sum(max(0.0, (_aware(lease["ends_by"]) - now).total_seconds()) for lease in live)
        allow = float(max_s) if ignore_minutes else min(float(max_s), call_minutes_left(tenant) * 60 - promised)
        if allow < MIN_CALL_S:
            return 0, "minutes"
        lease = {"id": lease_id, "started_at": now, "ends_by": now + timedelta(seconds=allow),
                 "expires_at": now + timedelta(seconds=allow + LEASE_MARGIN_S)}
        try:
            res = db.call_leases.update_one({"_id": tid, "v": doc.get("v", 0)},
                                            {"$set": {"leases": live + [lease]}, "$inc": {"v": 1}}, upsert=bool(doc.get("_new")))
        except DuplicateKeyError:          # another call created the document first: read it again
            continue
        if res.modified_count or res.upserted_id is not None:
            return allow, None
    return 0, "busy"                       # lost the race repeatedly: treat as busy rather than over-admit


def release_call(tenant_id, lease_id):
    db.call_leases.update_one({"_id": tenant_id}, {"$pull": {"leases": {"id": lease_id}}, "$inc": {"v": 1}})


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- 4. safe outbound fetching ----------

_BLOCKED_HOSTS = {"metadata.google.internal", "metadata"}


def _public_ip(ip):
    a = ipaddress.ip_address(ip)
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved
                or a.is_unspecified or (a.version == 6 and a.ipv4_mapped and not _public_ip(str(a.ipv4_mapped))))


def check_public_url(url):
    """Refuse URLs that point inside our network. Raises httpx.ConnectError like a failed fetch would."""
    u = httpx.URL(url)
    host = (u.host or "").lower()
    if u.scheme not in ("http", "https") or not host or host in _BLOCKED_HOSTS:
        raise httpx.ConnectError(f"Blocked address: {url}")
    if config.ALLOW_PRIVATE_FETCH:
        return
    if u.port not in (None, 80, 443, 8080, 8443):
        raise httpx.ConnectError(f"Blocked port: {u.port}")
    infos = _resolve(host, u.port or (443 if u.scheme == "https" else 80))
    if not infos or not all(_public_ip(info[4][0]) for info in infos):
        raise httpx.ConnectError(f"Blocked private address: {host}")


def _resolve(host, port, tries=3):
    """getaddrinfo with a couple of retries: one failed DNS lookup (a new domain, a DNS change, a resolver
    blip) shouldn't make a real website look like it doesn't exist."""
    for attempt in range(tries):
        try:
            return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except socket.gaierror as e:
            if attempt == tries - 1:
                raise httpx.ConnectError(f"[Errno 8] nodename nor servname provided, or not known: {host}") from e
            time.sleep(0.5 * 3 ** attempt)   # 0.5 s, then 1.5 s


def _guard(request):
    check_public_url(str(request.url))


class _PinnedBackend:
    """httpcore network backend that resolves the host itself, refuses it unless every address is public, and then
    connects to that very address. Checking a name and letting the HTTP library look it up again would leave a gap
    (DNS rebinding: public on the check, private on the connect). TLS still verifies the certificate against the
    host name, because httpcore sends the original host as SNI after the TCP connect, and the Host header is unchanged."""

    def __init__(self):
        import httpcore
        self._inner = httpcore.SyncBackend()

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        import httpcore
        if config.ALLOW_PRIVATE_FETCH:
            return self._inner.connect_tcp(host, port, timeout, local_address, socket_options)
        try:
            infos = _resolve(host, port)
        except httpx.ConnectError as e:
            raise httpcore.ConnectError(str(e)) from e
        addrs = [info[4][0] for info in infos]
        if not addrs or not all(_public_ip(a) for a in addrs):
            raise httpcore.ConnectError(f"Blocked private address: {host}")
        last = None
        for addr in dict.fromkeys(addrs):              # the checked addresses only, in resolver order
            try:
                return self._inner.connect_tcp(addr, port, timeout, local_address, socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as e:
                last = e
        raise last

    def connect_unix_socket(self, *a, **k):
        import httpcore
        raise httpcore.ConnectError("Unix sockets are not allowed")

    def sleep(self, seconds):
        return self._inner.sleep(seconds)


def safe_client(**kwargs):
    """httpx.Client that checks every request, redirects included, against check_public_url, and connects only to
    the addresses it checked (_PinnedBackend). Proxies from the environment are ignored: they would connect for us."""
    hooks = kwargs.pop("event_hooks", {})
    hooks["request"] = list(hooks.get("request", [])) + [_guard]
    transport = httpx.HTTPTransport(retries=0)
    transport._pool._network_backend = _PinnedBackend()
    return httpx.Client(event_hooks=hooks, transport=transport, trust_env=False, **kwargs)


def safe_get(url, **kwargs):
    with safe_client(timeout=kwargs.pop("timeout", 15), follow_redirects=kwargs.pop("follow_redirects", True),
                     headers=kwargs.pop("headers", None)) as c:
        return c.get(url, **kwargs)


# ---------- 5. dashboard keys ----------

def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_admin_token():
    """-> (token shown once, hash stored)."""
    token = "sk_" + secrets.token_urlsafe(32)
    return token, hash_token(token)


def migrate_plain_tokens():
    """Older tenants stored the dashboard key itself; keep only its hash."""
    if "admin_token_1" in db.tenants.index_information():
        db.tenants.drop_index("admin_token_1")  # unique on the plain key: would clash once it's unset
    for t in db.tenants.find({"admin_token": {"$exists": True}}, {"admin_token": 1}):
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"admin_token_hash": hash_token(t["admin_token"])},
                                                 "$unset": {"admin_token": ""}})


def check_login_attempts(ip):
    if not limiter.allow(f"login_fail:{ip}", 20):
        raise HTTPException(429, "Too many attempts. Try again in a minute.")


# ---------- blocked-request log (shown on the dashboard Security page) ----------

def log_event(tenant_id, kind, detail, ip, path):
    """Aggregate per (tenant, kind, detail) per day so an attack can't flood the database."""
    try:
        db.security_events.update_one(
            {"_id": f"{tenant_id}:{_day()}:{kind}:{detail}"[:300]},
            {"$inc": {"count": 1}, "$set": {"last_at": db.now(), "last_ip": ip, "last_path": path},
             "$setOnInsert": {"tenant_id": tenant_id, "kind": kind, "detail": detail, "day": _day(),
                              "first_at": db.now()}},
            upsert=True)
    except Exception:
        pass  # logging must never break a request


def recent_events(tenant_id, days=7):
    since = (db.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    return list(db.security_events.find({"tenant_id": tenant_id, "day": {"$gte": since}}).sort("last_at", -1).limit(100))
