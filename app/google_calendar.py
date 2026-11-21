"""Google Calendar integration via Google OAuth 2.0 & Calendar REST API v3.

Features:
- Connect business Google Calendar with 1-click OAuth consent.
- Automatically inserts bookings made by voice/chat assistant into primary Google Calendar.
- Updates calendar events when booking/lead details are finalized.
- Automatically deletes calendar events when an appointment is cancelled.
- Direct link to open the event in Google Calendar from the dashboard.
- Real-time FreeBusy querying so busy times on Google Calendar block assistant booking slots.
"""
import hashlib
import hmac
import logging
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from . import config, db, security

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid",
]

_AUTH_BASE = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
_CALENDAR_BASE = "https://www.googleapis.com/calendar/v3"

_freebusy_cache = {}  # (tenant_id, t_min_iso, t_max_iso) -> {"checked": t, "events": [(start, end)]}
_freebusy_lock = threading.Lock()


def is_configured() -> bool:
    """True if Google OAuth credentials (CLIENT_ID and CLIENT_SECRET) are configured on server."""
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


def is_connected(tenant: dict) -> bool:
    """True if the tenant has an active, authorized Google Calendar connection."""
    gc = (tenant or {}).get("google_calendar") or {}
    return bool(gc.get("connected") and gc.get("refresh_token"))


def get_redirect_uri() -> str:
    """Callback URL registered in Google Cloud Console Credentials."""
    return f"{config.PUBLIC_URL.rstrip('/')}/api/admin/calendar/google/callback"


def make_auth_state(tenant_id: str) -> str:
    """Generate tamper-proof HMAC-signed state for OAuth CSRF protection (valid 15 minutes)."""
    ts = int(time.time())
    msg = f"{tenant_id}:{ts}"
    key = security._master()
    sig = hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{tenant_id}:{ts}:{sig}"


def verify_auth_state(state: str) -> str | None:
    """Verify state HMAC signature and freshness; returns tenant_id or None if invalid/expired."""
    try:
        parts = state.split(":")
        if len(parts) != 3:
            return None
        tenant_id, ts_str, sig = parts
        ts = int(ts_str)
        if abs(time.time() - ts) > 900:  # 15 minutes max
            return None
        msg = f"{tenant_id}:{ts}"
        key = security._master()
        expected = hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(sig, expected):
            return None
        return tenant_id
    except Exception as e:
        log.warning("invalid google oauth state: %s", e)
        return None


def build_auth_url(tenant_id: str) -> str:
    """Generate the full Google OAuth 2.0 authorization URL."""
    state = make_auth_state(tenant_id)
    params = {
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": get_redirect_uri(),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",  # Ensures refresh_token is always returned
        "state": state,
    }
    return f"{_AUTH_BASE}?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    """Exchange authorization code for access_token, refresh_token and expires_in."""
    r = httpx.post(
        _TOKEN_URL,
        data={
            "code": code,
            "client_id": config.GOOGLE_CLIENT_ID,
            "client_secret": config.GOOGLE_CLIENT_SECRET,
            "redirect_uri": get_redirect_uri(),
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    if not r.is_success:
        log.error("Google token exchange failed (%s): %s", r.status_code, r.text)
        raise ValueError(f"Google authorization failed: {r.text[:200]}")
    return r.json()


def get_user_info(access_token: str) -> dict:
    """Fetch user's email and profile details using OAuth access token."""
    r = httpx.get(_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=10)
    if not r.is_success:
        return {}
    return r.json()


def get_calendar_details(access_token: str, calendar_id: str = "primary") -> dict:
    """Fetch metadata for primary calendar."""
    r = httpx.get(
        f"{_CALENDAR_BASE}/calendars/{calendar_id}",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    if not r.is_success:
        return {}
    return r.json()


def get_valid_access_token(tenant: dict) -> str | None:
    """Return a valid access token for tenant, refreshing it automatically if expired."""
    gc = (tenant or {}).get("google_calendar") or {}
    if not gc.get("connected") or not gc.get("refresh_token"):
        return None

    now = time.time()
    # If access token is still fresh (with 120s buffer), reuse it
    if gc.get("access_token") and gc.get("expires_at", 0) > now + 120:
        return gc["access_token"]

    # Refresh token
    refresh_tok = gc.get("refresh_token")
    try:
        r = httpx.post(
            _TOKEN_URL,
            data={
                "client_id": config.GOOGLE_CLIENT_ID,
                "client_secret": config.GOOGLE_CLIENT_SECRET,
                "refresh_token": refresh_tok,
                "grant_type": "refresh_token",
            },
            timeout=12,
        )
        if not r.is_success:
            err_data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            err_code = err_data.get("error", "")
            log.warning("Google token refresh failed for tenant %s: %s", tenant.get("_id"), r.text[:200])
            # If user revoked access or token invalid, mark disconnected
            if err_code in ("invalid_grant", "unauthorized_client"):
                db.tenants.update_one(
                    {"_id": tenant["_id"]},
                    {"$set": {"google_calendar.connected": False, "google_calendar.error": "Access was revoked"}},
                )
            return None

        tokens = r.json()
        new_access = tokens["access_token"]
        expires_in = int(tokens.get("expires_in", 3600))
        update_doc = {
            "google_calendar.access_token": new_access,
            "google_calendar.expires_at": now + expires_in,
            "google_calendar.connected": True,
        }
        if tokens.get("refresh_token"):
            update_doc["google_calendar.refresh_token"] = tokens["refresh_token"]

        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update_doc})
        gc["access_token"] = new_access
        gc["expires_at"] = now + expires_in
        return new_access
    except Exception as e:
        log.warning("Google token refresh exception for tenant %s: %s", tenant.get("_id"), e)
        return None


def format_event_body(tenant: dict, booking: dict) -> dict:
    """Format Google Calendar event JSON payload from booking document."""
    c = booking.get("customer") or {}
    name = c.get("name") or "Customer"
    title = booking.get("title") or "Appointment"
    summary = f"{title}: {name}"

    desc_lines = [
        f"Appointment: {title}",
        f"Customer: {name}",
    ]
    if c.get("phone"):
        desc_lines.append(f"Phone: {c['phone']}")
    if c.get("email"):
        desc_lines.append(f"Email: {c['email']}")
    if c.get("job"):
        desc_lines.append(f"Job / Notes: {c['job']}")
    if c.get("address"):
        desc_lines.append(f"Address: {c['address']}")
    if c.get("postcode"):
        desc_lines.append(f"Postcode: {c['postcode']}")

    desc_lines.append("")
    desc_lines.append("Booked automatically by your AI Voice Assistant.")
    if booking.get("conversation_id"):
        desc_lines.append(f"Conversation: {config.PUBLIC_URL}/dashboard#/conversations/{booking['conversation_id']}")

    location = ", ".join(x for x in (c.get("address"), c.get("postcode")) if x)

    # Format datetime as ISO 8601 UTC string
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    start_dt = booking["start"] if booking["start"].tzinfo else booking["start"].replace(tzinfo=timezone.utc)
    end_dt = booking["end"] if booking["end"].tzinfo else booking["end"].replace(tzinfo=timezone.utc)

    body = {
        "summary": summary,
        "description": "\n".join(desc_lines),
        "start": {"dateTime": start_dt.astimezone(timezone.utc).strftime(fmt)},
        "end": {"dateTime": end_dt.astimezone(timezone.utc).strftime(fmt)},
        "reminders": {"useDefault": True},
    }
    if location:
        body["location"] = location

    # If customer email is provided, optionally add attendee
    email = c.get("email")
    if email and "@" in email and "." in email:
        body["attendees"] = [{"email": email, "displayName": name}]

    return body


def create_calendar_event(tenant: dict, booking: dict) -> dict | None:
    """Create a new event in tenant's primary Google Calendar."""
    access_token = get_valid_access_token(tenant)
    if not access_token:
        return None

    body = format_event_body(tenant, booking)
    try:
        r = httpx.post(
            f"{_CALENDAR_BASE}/calendars/primary/events",
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
            timeout=15,
        )
        if not r.is_success:
            log.error("Google Calendar event creation failed (%s): %s", r.status_code, r.text)
            return None

        event = r.json()
        ev_id = event.get("id")
        html_link = event.get("htmlLink")
        if ev_id:
            db.bookings.update_one(
                {"_id": booking["_id"]},
                {"$set": {
                    "google_event_id": ev_id,
                    "google_event_link": html_link,
                    "google_synced_at": db.now(),
                }},
            )
            booking["google_event_id"] = ev_id
            booking["google_event_link"] = html_link
        log.info("Created Google Calendar event %s for booking %s", ev_id, booking.get("_id"))
        return event
    except Exception as e:
        log.error("Exception creating Google Calendar event for booking %s: %s", booking.get("_id"), e)
        return None


def update_calendar_event(tenant: dict, booking: dict) -> dict | None:
    """Update existing Google Calendar event or create one if not yet created."""
    ev_id = booking.get("google_event_id")
    if not ev_id:
        return create_calendar_event(tenant, booking)

    access_token = get_valid_access_token(tenant)
    if not access_token:
        return None

    body = format_event_body(tenant, booking)
    try:
        r = httpx.patch(
            f"{_CALENDAR_BASE}/calendars/primary/events/{ev_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
            timeout=15,
        )
        if r.status_code in (404, 410):
            # Event was deleted in Google Calendar: recreate it
            return create_calendar_event(tenant, booking)
        if not r.is_success:
            log.error("Google Calendar event update failed (%s): %s", r.status_code, r.text)
            return None

        event = r.json()
        db.bookings.update_one({"_id": booking["_id"]}, {"$set": {"google_synced_at": db.now()}})
        log.info("Updated Google Calendar event %s for booking %s", ev_id, booking.get("_id"))
        return event
    except Exception as e:
        log.error("Exception updating Google Calendar event for booking %s: %s", booking.get("_id"), e)
        return None


def delete_calendar_event(tenant: dict, google_event_id: str) -> bool:
    """Delete an event from Google Calendar (used when booking is cancelled)."""
    if not google_event_id:
        return True
    access_token = get_valid_access_token(tenant)
    if not access_token:
        return False

    try:
        r = httpx.delete(
            f"{_CALENDAR_BASE}/calendars/primary/events/{google_event_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        if r.status_code in (204, 404, 410):
            log.info("Deleted Google Calendar event %s", google_event_id)
            return True
        log.warning("Google Calendar delete returned %s: %s", r.status_code, r.text)
        return False
    except Exception as e:
        log.error("Exception deleting Google Calendar event %s: %s", google_event_id, e)
        return False


def sync_booking(tenant: dict, booking_id: str) -> dict | None:
    """Safe wrapper: load booking from DB, sync to Google Calendar if connected."""
    if not is_connected(tenant):
        return None
    try:
        b = db.bookings.find_one({"_id": booking_id, "tenant_id": tenant["_id"]})
        if not b or b.get("status") == "cancelled":
            return None
        if b.get("google_event_id"):
            return update_calendar_event(tenant, b)
        else:
            return create_calendar_event(tenant, b)
    except Exception as e:
        log.warning("sync_booking failed for booking %s: %s", booking_id, e)
        return None


def disconnect(tenant_id: str) -> bool:
    """Disconnect Google Calendar and clear tokens from database."""
    tenant = db.tenants.find_one({"_id": tenant_id})
    if not tenant:
        return False
    gc = tenant.get("google_calendar") or {}
    token = gc.get("access_token") or gc.get("refresh_token")
    if token:
        try:
            httpx.post(_REVOKE_URL, params={"token": token}, timeout=8)
        except Exception:
            pass
    db.tenants.update_one({"_id": tenant_id}, {"$unset": {"google_calendar": 1}})
    return True


def test_connection(tenant: dict) -> dict:
    """Check that Google Calendar connection is active and return primary calendar info."""
    access_token = get_valid_access_token(tenant)
    if not access_token:
        return {"ok": False, "message": "Could not connect to Google Calendar. Please reconnect."}

    cal = get_calendar_details(access_token, "primary")
    if not cal:
        return {"ok": False, "message": "Connected to Google, but primary calendar could not be read."}

    # Fetch next upcoming events to verify event reading
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = httpx.get(
            f"{_CALENDAR_BASE}/calendars/primary/events",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"maxResults": 10, "timeMin": now_iso, "singleEvents": "true", "orderBy": "startTime"},
            timeout=10,
        )
        events_count = len(r.json().get("items", [])) if r.is_success else 0
    except Exception:
        events_count = 0

    return {
        "ok": True,
        "email": (tenant.get("google_calendar") or {}).get("email"),
        "calendar": cal.get("summary") or "Primary Calendar",
        "time_zone": cal.get("timeZone"),
        "upcoming_events": events_count,
        "message": f"Connected to {cal.get('summary') or 'Google Calendar'}. {events_count} upcoming events found.",
    }


def freebusy_from_google(tenant: dict, start: datetime, end: datetime, ttl: int = 180) -> list[tuple[datetime, datetime]]:
    """Query busy intervals from Google Calendar FreeBusy API, cached for ttl seconds."""
    if not is_connected(tenant):
        return []

    access_token = get_valid_access_token(tenant)
    if not access_token:
        return []

    fmt = "%Y-%m-%dT%H:%M:%SZ"
    t_min = start.astimezone(timezone.utc).strftime(fmt)
    t_max = end.astimezone(timezone.utc).strftime(fmt)
    cache_key = (tenant["_id"], t_min, t_max)

    now = time.time()
    with _freebusy_lock:
        hit = _freebusy_cache.get(cache_key)
        if hit and now - hit["checked"] < ttl:
            return hit["events"]

    try:
        r = httpx.post(
            f"{_CALENDAR_BASE}/freeBusy",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "timeMin": t_min,
                "timeMax": t_max,
                "items": [{"id": "primary"}],
            },
            timeout=10,
        )
        if not r.is_success:
            log.warning("Google FreeBusy query failed (%s): %s", r.status_code, r.text[:200])
            return []

        data = r.json()
        busy_items = (data.get("calendars", {}).get("primary", {}).get("busy")) or []
        events = []
        for item in busy_items:
            s_raw, e_raw = item.get("start"), item.get("end")
            if s_raw and e_raw:
                s_dt = datetime.fromisoformat(s_raw.replace("Z", "+00:00")).astimezone(timezone.utc)
                e_dt = datetime.fromisoformat(e_raw.replace("Z", "+00:00")).astimezone(timezone.utc)
                events.append((s_dt, e_dt))

        with _freebusy_lock:
            _freebusy_cache[cache_key] = {"checked": now, "events": events}
            # Limit cache size
            if len(_freebusy_cache) > 500:
                _freebusy_cache.clear()

        return events
    except Exception as e:
        log.warning("Exception querying Google FreeBusy: %s", e)
        return []
