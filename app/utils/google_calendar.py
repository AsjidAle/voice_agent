"""Google Calendar: several connected calendars per business (OAuth 2.0 + Calendar REST API v3).

Each connection is one Google account's main calendar, kept in tenant.google_calendars (a list, in priority order):
    {id, email, label, enabled, connected, error, access_token, refresh_token, expires_at, connected_at}
How many a business may connect is the plan's "google_calendars" limit (empty = 1; per-business overrides in the
platform admin). Only the first `limit` connected and switched-on calendars are used (active()).

How bookings use them is the business's calendar.calendar_mode (app/booking.py):
  - "order": each calendar is a separate team or crew. A booking goes into the first calendar (in priority order)
    that is free at that time, so two customers can book the same hour when two calendars are free.
  - "all": one team. A time is free only when every calendar is free, and each booking is added to all of them.

Busy times are read with events.list (covered by the calendar.events scope we already ask for), cached briefly, and
a calendar that can't be read is never treated as free.
"""
import hashlib
import hmac
import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

import httpx

from app.utils import config, security
from app.models import db

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",   # the account's name: each calendar is named after its person
    "openid",
]

_AUTH_BASE = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
_CALENDAR_BASE = "https://www.googleapis.com/calendar/v3"

HARD_MAX = 20                 # never more than this many calendars per business, whatever the plan says
MODES = ("order", "all")
WINDOW_DAYS = 62              # busy times are read for this window (booking looks at most 60 days ahead)
STALE_OK_S = 6 * 3600         # after a failed read, the last good copy is trusted this long

free_seen = {}                # connection id -> events marked "Free" in the last read (they don't block time)
_busy_cache = {}              # connection id -> {"checked", "events" | None, "good_at", "error", "window"}
_busy_lock = threading.Lock()


class Unreadable(Exception):
    """A calendar's busy times couldn't be read and there's no recent good copy."""


def is_configured() -> bool:
    """True if Google OAuth credentials (CLIENT_ID and CLIENT_SECRET) are configured on the server."""
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


# ---------- connections ----------

def limit(tenant) -> int:
    """How many Google calendars this business may use: the plan's limit (empty = 1), at most HARD_MAX."""
    from app.services.billing import entitlements
    over = (entitlements.billing_of(tenant).get("overrides") or {}).get("limits") or {}
    if "google_calendars" in over and over["google_calendars"] is None:
        return HARD_MAX                     # "unlimited" typed in this business's overrides
    n = entitlements.limits(tenant).get("google_calendars")
    return max(0, min(HARD_MAX, 1 if n is None else int(n)))


def connections(tenant) -> list:
    """Every connected calendar in priority order (first = primary), including switched-off ones."""
    return list((tenant or {}).get("google_calendars") or [])


def active(tenant) -> list:
    """The calendars bookings use: connected, switched on, and within the plan's limit (the first ones win)."""
    on = [c for c in connections(tenant) if c.get("connected") and c.get("refresh_token") and c.get("enabled", True)]
    return on[:limit(tenant)]


def is_connected(tenant) -> bool:
    """True if at least one calendar is in use for bookings."""
    return bool(active(tenant))


def mode(tenant) -> str:
    m = ((tenant or {}).get("calendar") or {}).get("calendar_mode")
    return m if m in MODES else "order"


def find(tenant, conn_id):
    return next((c for c in connections(tenant) if c.get("id") == conn_id), None)


def name_from_email(email) -> str:
    """'dave.smith@x.com' -> 'Dave Smith', 'crew3@x.com' -> 'Crew 3': a readable name when Google gives none."""
    local = (email or "").split("@")[0].split("+")[0]
    words = [w for w in re.split(r"[._\-]+", re.sub(r"(?<=[a-zA-Z])(?=\d)", " ", local)) if w]
    words = [p for w in words for p in w.split()]
    return " ".join(w.capitalize() for w in words)[:60] or "Google Calendar"


def label(conn) -> str:
    """The calendar's name: what the business called it, else the Google account's name, else one made from the email.
    (Calendars connected before names existed have the email as their label: that counts as not named.)"""
    conn = conn or {}
    own = conn.get("label")
    if own and own != conn.get("email"):
        return own
    return conn.get("name") or name_from_email(conn.get("email"))


def public(tenant) -> dict:
    """What the dashboard shows: no tokens."""
    lim, used = limit(tenant), {c["id"] for c in active(tenant)}
    out = []
    for i, c in enumerate(connections(tenant)):
        ready = bool(c.get("connected") and c.get("refresh_token"))
        out.append({"id": c["id"], "email": c.get("email"), "label": label(c), "enabled": c.get("enabled", True),
                    "default_label": c.get("name") or name_from_email(c.get("email")),
                    "connected": ready, "error": c.get("error"),
                    "in_use": c["id"] in used,
                    "over_limit": ready and c.get("enabled", True) and c["id"] not in used,
                    "connected_at": c["connected_at"].isoformat() if isinstance(c.get("connected_at"), datetime) else None,
                    "position": i + 1})
    return {"supported": is_configured(), "limit": lim, "mode": mode(tenant), "calendars": out,
            "can_add": is_configured() and len(connections(tenant)) < lim, "upgrade": _upgrade(tenant, lim)}


def _upgrade(tenant, lim):
    """The cheapest plan with booking and more Google calendars than this business has: {name, calendars} or None."""
    try:
        from app.models import plans
        best = None
        for p in plans.listed(tenant["_id"]):
            n = (p.get("limits") or {}).get("google_calendars")
            n = 1 if n is None else n
            if "booking" in (p.get("features") or []) and n > lim and not p.get("contact_sales"):
                price = (p.get("price") or {}).get("month") or 0
                if best is None or price < best[0]:
                    best = (price, {"name": p["name"], "calendars": min(n, HARD_MAX)})
        return best[1] if best else None
    except Exception:
        return None


def migrate_legacy():
    """Businesses connected before several calendars were possible: tenant.google_calendar (one) becomes the first
    entry of tenant.google_calendars, and its bookings' event ids move to booking.google_events."""
    for t in db.tenants.find({"google_calendar": {"$exists": True}}, {"google_calendar": 1, "google_calendars": 1}):
        gc = t.get("google_calendar") or {}
        if not gc.get("refresh_token"):
            db.tenants.update_one({"_id": t["_id"]}, {"$unset": {"google_calendar": 1}})
            continue
        conn = {"id": db.new_id("gcal"), "email": gc.get("email"), "label": None,
                "enabled": True, "connected": bool(gc.get("connected")), "error": gc.get("error"),
                "access_token": gc.get("access_token"), "refresh_token": gc.get("refresh_token"),
                "expires_at": gc.get("expires_at") or 0, "connected_at": gc.get("connected_at") or db.now()}
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"google_calendars": [conn] + list(t.get("google_calendars") or [])},
                                                  "$unset": {"google_calendar": 1}})
        for b in db.bookings.find({"tenant_id": t["_id"], "google_event_id": {"$ne": None}, "google_events": {"$exists": False}},
                                  {"google_event_id": 1, "google_event_link": 1}):
            db.bookings.update_one({"_id": b["_id"]}, {"$set": {
                f"google_events.{conn['id']}": {"id": b["google_event_id"], "link": b.get("google_event_link")}}})
        log.info("google calendar of %s moved to the list of calendars", t["_id"])


def add_connection(tenant_id, email, tokens, name=None):
    """After Google's consent screen: the same Google account again refreshes its tokens; a new one is added last.
    -> (connection, error message or None)."""
    tenant = db.tenants.find_one({"_id": tenant_id})
    if not tenant:
        return None, "Business not found"
    now = time.time()
    fields = {"connected": True, "error": None, "access_token": tokens["access_token"],
              "expires_at": now + int(tokens.get("expires_in", 3600))}
    if name:
        fields["name"] = name.strip()[:60]
    if tokens.get("refresh_token"):
        fields["refresh_token"] = tokens["refresh_token"]
    same = next((c for c in connections(tenant) if (c.get("email") or "").lower() == (email or "").lower()), None)
    if same:
        db.tenants.update_one({"_id": tenant_id, "google_calendars.id": same["id"]},
                              {"$set": {f"google_calendars.$.{k}": v for k, v in fields.items()}})
        return {**same, **fields}, None
    if not fields.get("refresh_token"):
        return None, "Google didn't give us permission to keep the calendar in step. Please try again."
    if len(connections(tenant)) >= limit(tenant):
        n = limit(tenant)
        return None, f"Your plan includes {n} Google calendar{'s' if n != 1 else ''}. Remove one or upgrade to add more."
    conn = {"id": db.new_id("gcal"), "email": email, "label": None, "enabled": True,
            "connected_at": db.now(), **fields}
    db.tenants.update_one({"_id": tenant_id}, {"$push": {"google_calendars": conn}})
    return conn, None


def update_connection(tenant_id, conn_id, *, enabled=None, label_text=None):
    sets = {}
    if enabled is not None:
        sets["google_calendars.$.enabled"] = bool(enabled)
    if label_text is not None:
        sets["google_calendars.$.label"] = label_text.strip()[:60] or None
    if sets:
        db.tenants.update_one({"_id": tenant_id, "google_calendars.id": conn_id}, {"$set": sets})


def reorder(tenant_id, ids):
    """Put the calendars in this order (first = primary). Ids not given keep their place after the given ones."""
    tenant = db.tenants.find_one({"_id": tenant_id}) or {}
    conns = connections(tenant)
    by_id = {c["id"]: c for c in conns}
    first = [by_id[i] for i in ids if i in by_id]
    rest = [c for c in conns if c["id"] not in set(ids)]
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"google_calendars": first + rest}})


def disconnect(tenant_id, conn_id) -> bool:
    """Remove one calendar and revoke its access. Bookings already in that calendar stay there."""
    tenant = db.tenants.find_one({"_id": tenant_id})
    conn = find(tenant, conn_id)
    if not conn:
        return False
    token = conn.get("refresh_token") or conn.get("access_token")
    if token and not any(c["id"] != conn_id and c.get("refresh_token") == conn.get("refresh_token") for c in connections(tenant)):
        try:
            httpx.post(_REVOKE_URL, params={"token": token}, timeout=8)
        except Exception:
            pass
    db.tenants.update_one({"_id": tenant_id}, {"$pull": {"google_calendars": {"id": conn_id}}})
    with _busy_lock:
        _busy_cache.pop(conn_id, None)
    return True


# ---------- OAuth ----------

def get_redirect_uri() -> str:
    """Callback URL registered in Google Cloud Console Credentials."""
    return f"{config.PUBLIC_URL.rstrip('/')}/api/admin/calendar/google/callback"


def make_auth_state(tenant_id: str) -> str:
    """Tamper-proof HMAC-signed state for OAuth CSRF protection (valid 15 minutes)."""
    ts = int(time.time())
    msg = f"{tenant_id}:{ts}"
    sig = hmac.new(security._master(), msg.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{tenant_id}:{ts}:{sig}"


def verify_auth_state(state: str) -> str | None:
    """Check the state's signature and age; -> tenant_id or None."""
    try:
        tenant_id, ts_str, sig = state.split(":")
        ts = int(ts_str)
        if abs(time.time() - ts) > 900:
            return None
        expected = hmac.new(security._master(), f"{tenant_id}:{ts}".encode(), hashlib.sha256).hexdigest()[:32]
        return tenant_id if hmac.compare_digest(sig, expected) else None
    except Exception as e:
        log.warning("invalid google oauth state: %s", e)
        return None


def build_auth_url(tenant_id: str) -> str:
    params = {
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": get_redirect_uri(),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",   # a refresh token every time, and a choice of Google account
        "state": make_auth_state(tenant_id),
    }
    return f"{_AUTH_BASE}?{urlencode(params)}"


CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"


def google_problem(r) -> str:
    """Google's error, said plainly (and logged in full)."""
    reason, message = "", ""
    try:
        err = (r.json() or {}).get("error") or {}
        if isinstance(err, dict):
            message = err.get("message") or ""
            reason = ((err.get("errors") or [{}])[0] or {}).get("reason") or err.get("status") or ""
    except ValueError:
        pass
    log.warning("google calendar %s: %s %s", r.status_code, reason, message[:300])
    text = f"{reason} {message}".lower()
    if r.status_code == 401:
        return "Google signed us out of this calendar. Reconnect it."
    if "insufficient" in text or "scope" in text:
        return ("Calendar access wasn't allowed. Reconnect it and, on Google's screen, tick the box that lets Reyoz "
                "see and edit events in your calendars.")
    if "accessnotconfigured" in text or "has not been used" in text or "is disabled" in text:
        return "The Google Calendar API is switched off in Google Cloud. Turn it on (APIs & Services → Library)."
    if "ratelimit" in text.replace(" ", "") or r.status_code == 429:
        return "Google is busy right now. Try again in a minute."
    return f"Google said {r.status_code}{': ' + message[:120] if message else ''}"


def exchange_code(code: str) -> dict:
    r = httpx.post(_TOKEN_URL, data={"code": code, "client_id": config.GOOGLE_CLIENT_ID,
                                     "client_secret": config.GOOGLE_CLIENT_SECRET,
                                     "redirect_uri": get_redirect_uri(), "grant_type": "authorization_code"}, timeout=15)
    if not r.is_success:
        log.error("Google token exchange failed (%s): %s", r.status_code, r.text[:300])
        raise ValueError("Google didn't accept the sign-in. Please try again.")
    return r.json()


def get_user_info(access_token: str) -> dict:
    r = httpx.get(_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=10)
    return r.json() if r.is_success else {}


def get_valid_access_token(tenant, conn) -> str | None:
    """A working access token for this connection, refreshed when it's about to expire."""
    if not conn or not conn.get("connected") or not conn.get("refresh_token"):
        return None
    now = time.time()
    if conn.get("access_token") and (conn.get("expires_at") or 0) > now + 120:
        return conn["access_token"]
    try:
        r = httpx.post(_TOKEN_URL, data={"client_id": config.GOOGLE_CLIENT_ID, "client_secret": config.GOOGLE_CLIENT_SECRET,
                                         "refresh_token": conn["refresh_token"], "grant_type": "refresh_token"}, timeout=12)
        if not r.is_success:
            code = ""
            try:
                code = (r.json() or {}).get("error", "")
            except ValueError:
                pass
            log.warning("Google token refresh failed for %s/%s: %s", tenant.get("_id"), conn["id"], r.text[:200])
            if code in ("invalid_grant", "unauthorized_client"):   # access removed in Google: needs reconnecting
                db.tenants.update_one({"_id": tenant["_id"], "google_calendars.id": conn["id"]},
                                      {"$set": {"google_calendars.$.connected": False,
                                                "google_calendars.$.error": "Access was removed in Google. Reconnect this calendar."}})
                conn["connected"] = False
            return None
        tokens = r.json()
        sets = {"google_calendars.$.access_token": tokens["access_token"],
                "google_calendars.$.expires_at": now + int(tokens.get("expires_in", 3600)),
                "google_calendars.$.error": None}
        if tokens.get("refresh_token"):
            sets["google_calendars.$.refresh_token"] = tokens["refresh_token"]
        db.tenants.update_one({"_id": tenant["_id"], "google_calendars.id": conn["id"]}, {"$set": sets})
        conn["access_token"], conn["expires_at"] = tokens["access_token"], now + int(tokens.get("expires_in", 3600))
        return conn["access_token"]
    except Exception as e:
        log.warning("Google token refresh error for %s/%s: %s", tenant.get("_id"), conn.get("id"), e)
        return None


def _cal_url(conn, path=""):
    return f"{_CALENDAR_BASE}/calendars/{quote(conn.get('calendar_id') or 'primary', safe='')}{path}"


# ---------- busy times ----------

def _parse_time(v, tz):
    """Google's {dateTime} or {date} (all-day, in the business's timezone) -> aware UTC datetime."""
    if v.get("dateTime"):
        return datetime.fromisoformat(v["dateTime"].replace("Z", "+00:00")).astimezone(timezone.utc)
    d = datetime.strptime(v["date"], "%Y-%m-%d")
    return d.replace(tzinfo=tz).astimezone(timezone.utc)


def _read_busy(tenant, conn, tz):
    """All busy times in this calendar for the window, from events.list. Raises on failure."""
    token = get_valid_access_token(tenant, conn)
    if not token:
        raise Unreadable(conn.get("error") or "not connected")
    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    params = {"timeMin": (now - timedelta(days=1)).strftime(fmt), "timeMax": (now + timedelta(days=WINDOW_DAYS)).strftime(fmt),
              "singleEvents": "true", "maxResults": 2500, "showDeleted": "false",
              "fields": "nextPageToken,items(status,transparency,start,end,attendees(self,responseStatus))"}
    out, pages = [], 0
    free_seen[conn["id"]] = 0
    while True:
        r = httpx.get(_cal_url(conn, "/events"), headers={"Authorization": f"Bearer {token}"}, params=params, timeout=12)
        if not r.is_success:
            raise Unreadable(google_problem(r))
        data = r.json()
        for ev in data.get("items") or []:
            if ev.get("status") == "cancelled":
                continue
            if ev.get("transparency") == "transparent":     # "Show as: Free" (Google's default for all-day events)
                free_seen[conn["id"]] = free_seen.get(conn["id"], 0) + 1
                continue
            me = next((a for a in ev.get("attendees") or [] if a.get("self")), None)
            if me and me.get("responseStatus") == "declined":
                continue
            try:
                a, b = _parse_time(ev["start"], tz), _parse_time(ev["end"], tz)
            except (KeyError, ValueError):
                continue
            if b > a:
                out.append((a, b))
        pages += 1
        if not data.get("nextPageToken") or pages >= 5:
            return sorted(out)
        params["pageToken"] = data["nextPageToken"]


def busy(tenant, conn, ttl=120, strict=True):
    """Busy (start, end) pairs for one calendar, cached for ttl seconds. When it can't be read, the last good copy is
    used for up to STALE_OK_S; after that strict=True raises Unreadable, otherwise [] (dashboard views)."""
    from app.services.brain.forwarding import tenant_tz
    tz, now = tenant_tz(tenant), time.time()
    with _busy_lock:
        hit = _busy_cache.get(conn["id"])
    if not (hit and now - hit["checked"] < ttl):
        try:
            hit = {"checked": now, "events": _read_busy(tenant, conn, tz), "good_at": now, "error": None}
        except (Unreadable, httpx.HTTPError, ValueError) as e:
            log.warning("google calendar %s unreadable: %s", conn.get("id"), e)
            prev = hit or {}
            fresh = prev.get("good_at") and now - prev["good_at"] < STALE_OK_S and conn.get("connected")
            hit = {"checked": now, "events": prev.get("events") if fresh else None,
                   "good_at": prev.get("good_at") if fresh else None, "error": str(e)[:200]}
        with _busy_lock:
            _busy_cache[conn["id"]] = hit
            if len(_busy_cache) > 2000:
                _busy_cache.clear()
    if hit["events"] is None:
        if strict:
            raise Unreadable(hit.get("error") or "calendar unreadable")
        return []
    return hit["events"]


def forget_busy(conn_id=None):
    """Drop cached busy times (after adding an event, or when a calendar changes)."""
    with _busy_lock:
        if conn_id:
            _busy_cache.pop(conn_id, None)
        else:
            _busy_cache.clear()


# ---------- events ----------

def format_event_body(tenant, booking) -> dict:
    """The Google Calendar event for a booking."""
    c = booking.get("customer") or {}
    name = c.get("name") or "Customer"
    title = booking.get("title") or "Appointment"
    lines = [f"Appointment: {title}", f"Customer: {name}"]
    for key, word in (("phone", "Phone"), ("email", "Email"), ("job", "Job / notes"), ("address", "Address"), ("postcode", "Postcode")):
        if c.get(key):
            lines.append(f"{word}: {c[key]}")
    lines += ["", f"Booked by your {tenant.get('name') or ''} assistant (Reyoz).".replace("  ", " ")]
    if booking.get("conversation_id"):
        lines.append(f"Conversation: {config.PUBLIC_URL}/dashboard#/conversations/{booking['conversation_id']}")
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    start = booking["start"] if booking["start"].tzinfo else booking["start"].replace(tzinfo=timezone.utc)
    end = booking["end"] if booking["end"].tzinfo else booking["end"].replace(tzinfo=timezone.utc)
    body = {"summary": f"{title}: {name}", "description": "\n".join(lines),
            "start": {"dateTime": start.astimezone(timezone.utc).strftime(fmt)},
            "end": {"dateTime": end.astimezone(timezone.utc).strftime(fmt)},
            "reminders": {"useDefault": True},
            "extendedProperties": {"private": {"reyoz_booking": str(booking["_id"])}}}
    where = ", ".join(x for x in (c.get("address"), c.get("postcode")) if x)
    if where:
        body["location"] = where
    return body


def _save_event(booking, conn, event):
    ev = {"id": event.get("id"), "link": event.get("htmlLink")}
    sets = {f"google_events.{conn['id']}": ev, "google_synced_at": db.now()}
    if not booking.get("google_event_id"):        # the first calendar's event: what older screens and emails link to
        sets.update(google_event_id=ev["id"], google_event_link=ev["link"])
        booking["google_event_id"], booking["google_event_link"] = ev["id"], ev["link"]
    db.bookings.update_one({"_id": booking["_id"]}, {"$set": sets})
    booking.setdefault("google_events", {})[conn["id"]] = ev


def _write_one(tenant, booking, conn):
    """Create or update this booking's event in one calendar. -> event dict or None."""
    token = get_valid_access_token(tenant, conn)
    if not token:
        return None
    body = format_event_body(tenant, booking)
    have = (booking.get("google_events") or {}).get(conn["id"]) or {}
    try:
        if have.get("id"):
            r = httpx.patch(_cal_url(conn, f"/events/{quote(have['id'], safe='')}"),
                            headers={"Authorization": f"Bearer {token}"}, json=body, timeout=15)
            if r.status_code not in (404, 410):
                if not r.is_success:
                    log.error("Google event update failed (%s): %s", r.status_code, r.text[:300])
                    return None
                db.bookings.update_one({"_id": booking["_id"]}, {"$set": {"google_synced_at": db.now()}})
                return r.json()
        r = httpx.post(_cal_url(conn, "/events"), headers={"Authorization": f"Bearer {token}"}, json=body, timeout=15)
        if not r.is_success:
            log.error("Google event create failed (%s): %s", r.status_code, r.text[:300])
            return None
        event = r.json()
        _save_event(booking, conn, event)
        forget_busy(conn["id"])
        return event
    except Exception as e:
        log.error("Google event write error for booking %s: %s", booking.get("_id"), e)
        return None


def targets(tenant, booking) -> list:
    """The calendars this booking belongs in: the one it was assigned to ("order"), or every calendar in use ("all")."""
    ids = booking.get("calendar_ids")
    act = active(tenant)
    if ids:
        return [c for c in act if c["id"] in ids]
    return act if mode(tenant) == "all" else act[:1]


def write_booking(tenant, booking) -> list:
    """Add (or update) the booking in each of its calendars. -> the events written."""
    return [e for e in (_write_one(tenant, booking, c) for c in targets(tenant, booking)) if e]


def delete_booking_events(tenant, booking) -> bool:
    """Remove the booking's events from every calendar it's in (cancelled bookings)."""
    events = dict(booking.get("google_events") or {})
    if booking.get("google_event_id") and not events and connections(tenant):
        events[connections(tenant)[0]["id"]] = {"id": booking["google_event_id"]}
    ok = True
    for conn_id, ev in events.items():
        conn = find(tenant, conn_id)
        token = get_valid_access_token(tenant, conn) if conn else None
        if not token or not ev.get("id"):
            ok = False
            continue
        try:
            r = httpx.delete(_cal_url(conn, f"/events/{quote(ev['id'], safe='')}"),
                             headers={"Authorization": f"Bearer {token}"}, timeout=15)
            ok = ok and r.status_code in (200, 204, 404, 410)
            forget_busy(conn_id)
        except Exception as e:
            log.error("Google event delete error %s: %s", ev.get("id"), e)
            ok = False
    return ok


def sync_booking(tenant, booking_id):
    """Load the booking and bring its calendar events up to date (after the customer's details are complete)."""
    if not is_connected(tenant):
        return None
    try:
        b = db.bookings.find_one({"_id": booking_id, "tenant_id": tenant["_id"]})
        if not b or b.get("status") == "cancelled":
            return None
        return write_booking(tenant, b)
    except Exception as e:
        log.warning("sync_booking failed for booking %s: %s", booking_id, e)
        return None


def test_connection(tenant, conn) -> dict:
    """Read the calendar now: is it reachable, and how many busy times does it have?"""
    forget_busy(conn["id"])
    if not get_valid_access_token(tenant, conn):
        return {"ok": False, "message": f"Couldn't reach {label(conn)}. Reconnect it."}
    try:
        events = busy(tenant, conn, ttl=0)
    except Unreadable as e:
        db.tenants.update_one({"_id": tenant["_id"], "google_calendars.id": conn["id"]},
                              {"$set": {"google_calendars.$.error": str(e)}})
        return {"ok": False, "message": f"{label(conn)}: {e}"}
    db.tenants.update_one({"_id": tenant["_id"], "google_calendars.id": conn["id"]}, {"$set": {"google_calendars.$.error": None}})
    upcoming = [e for e in events if e[1] > datetime.now(timezone.utc)]
    free = free_seen.get(conn["id"], 0)
    note = (f" {free} event{'s are' if free != 1 else ' is'} marked \"Free\" in Google, so {'they don' if free != 1 else 'it doesn'}'t "
            f"block bookings. Set {'them' if free != 1 else 'it'} to \"Busy\" to block that time.") if free else ""
    return {"ok": True, "message": f"{label(conn)} is working: {len(upcoming)} upcoming busy "
                                   f"time{'s' if len(upcoming) != 1 else ''} in the next {WINDOW_DAYS - 2} days.{note}"}
