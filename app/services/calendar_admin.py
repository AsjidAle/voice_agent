"""Calendar, time-off, bookings, Google Calendar connections, and office-hours admin service."""
import re
from datetime import datetime
from urllib.parse import urlencode

from app.http.controllers.base import ApiError, NotFound
from app.models import db
from app.services import booking
from app.services.brain.bank import profile_fields
from app.services.brain.forwarding import format_hours, parse_hours, tenant_tz
from app.services.knowledge import refresh_bank
from app.services.profile import owner_field
from app.utils import google_calendar as gc

_HM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")
MAX_RANGES = 6
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _today(tenant):
    return datetime.now(tenant_tz(tenant)).date()


def _fresh_tenant(tenant):
    return db.tenants.find_one({"_id": tenant["_id"]})


def _active_time_off(tenant):
    today = _today(tenant).isoformat()
    entries = booking.settings(tenant)["time_off"] or []
    kept = [t for t in entries if (t.get("end_date") or t["date"]) >= today]
    return sorted(kept, key=lambda t: (t["date"], t.get("start") or ""))


def clean_weekly(weekly):
    """Validate HH:MM ranges per weekday, sort them, and reject overlaps."""
    cleaned = {}
    for day_idx in range(7):
        day_key = str(day_idx)
        day_name = DAY_NAMES[day_idx]
        ranges = sorted(weekly.get(day_key) or [])

        if len(ranges) > MAX_RANGES:
            raise ApiError(f"Up to {MAX_RANGES} time ranges per day", 422)

        for start, end in ranges:
            if not (_HM_RE.match(start) and _HM_RE.match(end)) or booking.hm(start) >= booking.hm(end):
                raise ApiError(f"{day_name}: each range must end after it starts", 422)

        for (_, prev_end), (next_start, _) in zip(ranges, ranges[1:]):
            if booking.hm(next_start) < booking.hm(prev_end):
                raise ApiError(f"{day_name}: two time ranges overlap", 422)

        cleaned[day_key] = [[start, end] for start, end in ranges]
    return cleaned


def calendar_view(tenant):
    s = booking.settings(tenant)
    fields = profile_fields(tenant["_id"])
    slots = booking.free_slots(tenant, fields, n=6) if s["enabled"] else []
    base = {k: v for k, v in s.items() if k not in ("feed_token", "time_off")}

    return {
        **base,
        "weekly": s["weekly"] or booking.weekly_from_hours(booking._hours(tenant, fields)),
        "weekly_custom": s["weekly"] is not None,
        "timezone": str(tenant_tz(tenant)),
        "time_off": _active_time_off(tenant),
        "feed_url": booking.feed_url(tenant),
        "hours_used": s["hours"] or fields.get("office_hours") or "Mon-Fri 8am-5pm",
        "next_slots": [booking.label(tenant, t) for t in slots],
        "google": gc.public(tenant),
    }


def _clean_busy_ics_url(raw_url):
    url = raw_url.strip()
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if url and not url.startswith(("https://", "http://")):
        raise ApiError("Paste the full calendar address, starting with https://", 422)
    return url or None


def update_calendar(tenant, changes):
    if changes.pop("use_office_hours", False):
        changes["weekly"] = None
    elif "weekly" in changes:
        changes["weekly"] = clean_weekly(changes["weekly"])

    if "hours" in changes:
        cleaned_hours = changes["hours"].strip() or None
        if cleaned_hours and not parse_hours(cleaned_hours):
            raise ApiError("Couldn't read those hours. Try a format like: Mon-Fri 8am-5pm, Sat 9am-12pm", 422)
        changes["hours"] = cleaned_hours

    if "busy_ics_url" in changes:
        changes["busy_ics_url"] = _clean_busy_ics_url(changes["busy_ics_url"])

    if changes:
        db.tenants.update_one(
            {"_id": tenant["_id"]},
            {"$set": {f"calendar.{k}": v for k, v in changes.items()}},
        )

    return calendar_view(_fresh_tenant(tenant))


def add_time_off(tenant, start_date, end_date, all_day, start_time, end_time, note):
    """Block a day, date range, or hours on those days."""
    effective_end = end_date or start_date
    if effective_end < start_date:
        raise ApiError("The last day can't be before the first day", 422)
    if (effective_end - start_date).days > 366:
        raise ApiError("Time off can be up to a year at a time", 422)
    if effective_end < _today(tenant):
        raise ApiError("That date has already passed", 422)

    entry = {
        "id": db.new_id("off"),
        "date": start_date.isoformat(),
        "end_date": effective_end.isoformat() if effective_end != start_date else None,
        "all_day": all_day,
        "note": (note or "").strip(),
        "start": None,
        "end": None,
    }

    if not all_day:
        valid_times = bool(
            start_time
            and end_time
            and _HM_RE.match(start_time)
            and _HM_RE.match(end_time)
            and booking.hm(start_time) < booking.hm(end_time)
        )
        if not valid_times:
            raise ApiError("Choose a start and end time, with the end after the start", 422)
        entry["start"] = start_time
        entry["end"] = end_time

    kept = _active_time_off(tenant)
    if len(kept) >= 200:
        raise ApiError("That's a lot of time off. Remove some old entries first.", 422)

    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"calendar.time_off": kept + [entry]}})
    return calendar_view(_fresh_tenant(tenant))


def delete_time_off(tenant, entry_id):
    db.tenants.update_one({"_id": tenant["_id"]}, {"$pull": {"calendar.time_off": {"id": entry_id}}})
    return calendar_view(_fresh_tenant(tenant))


def get_agenda(tenant, days=14):
    clamped_days = max(1, min(days, 42))
    return {"days": booking.agenda(tenant, profile_fields(tenant["_id"]), clamped_days)}


def check_busy_calendar(tenant):
    url = booking.settings(tenant)["busy_ics_url"]
    if not url:
        raise ApiError("Add your calendar's secret iCal address first", 422)

    events, error = booking.calendar_check(url, booking.tenant_tz(tenant))
    upcoming = [e for e in events if e[1] > db.now()]

    if error:
        message = (
            "We couldn't read your calendar, so the assistant won't offer any times until it can. "
            "Check it's the secret iCal address (it ends in .ics)."
        )
    elif events:
        message = f"Connected: {len(upcoming)} upcoming busy times found (repeating events included)."
    else:
        message = "Connected, but there are no busy times in the next few months."

    return {
        "events": len(events),
        "upcoming": len(upcoming),
        "ok": not error,
        "message": message,
    }


def list_bookings(tenant, include_past=False):
    query = {"tenant_id": tenant["_id"]}
    if not include_past:
        query["end"] = {"$gt": db.now()}

    items = list(db.bookings.find(query).sort("start", 1).limit(200))
    names = {c["id"]: gc.label(c) for c in gc.connections(tenant)}
    several = len(names) > 1

    bookings = []
    for item in items:
        events = item.get("google_events") or {}
        ids = item.get("calendar_ids") or list(events)
        base = {k: v for k, v in item.items() if k != "google_events"}
        bookings.append({
            **base,
            "when": booking.label(tenant, item["start"]),
            "start": item["start"].isoformat(),
            "end": item["end"].isoformat(),
            "created_at": item["created_at"].isoformat(),
            "google_link": booking.google_link(tenant, item),
            "google_event_id": item.get("google_event_id") or next((e.get("id") for e in events.values()), None),
            "google_event_link": item.get("google_event_link"),
            "calendars": [names[i] for i in ids if i in names] if several else [],
        })

    return {"bookings": bookings}


def cancel_booking(tenant, booking_id):
    if not booking.cancel(tenant["_id"], booking_id):
        raise NotFound("Booking not found or already cancelled")
    return {"ok": True}


# ---------- Google Calendar ----------

def _calendar_tab_url(**params):
    return "/dashboard#/calendar?tab=calendars&" + urlencode(params)


def google_connect_url(tenant):
    if not gc.is_configured():
        raise ApiError(
            "Google Calendar isn't set up on this server yet (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET).",
            400,
        )

    limit = gc.limit(tenant)
    if len(gc.connections(tenant)) >= limit:
        suffix = "s" if limit != 1 else ""
        raise ApiError(
            f"Your plan includes {limit} Google calendar{suffix}. Remove one, or upgrade to connect more.",
            403,
        )

    return {"url": gc.build_auth_url(tenant["_id"])}


def google_callback_redirect(code=None, state=None, error=None):
    if error:
        message = "Google sign-in was cancelled" if error == "access_denied" else error
        return _calendar_tab_url(google_error=message)

    tenant_id = gc.verify_auth_state(state or "") if code else None
    if not tenant_id:
        return _calendar_tab_url(google_error="That sign-in link expired. Please try again.")

    try:
        tokens = gc.exchange_code(code)
        scopes = (tokens.get("scope") or gc.CALENDAR_SCOPE).split()
        if gc.CALENDAR_SCOPE not in scopes:
            return _calendar_tab_url(
                google_error=(
                    "Calendar access wasn't allowed. Connect again and tick the box that lets "
                    "Reyoz see and edit events in your calendars."
                )
            )

        info = gc.get_user_info(tokens["access_token"])
        email = info.get("email") or "Google account"
        name = info.get("name") or " ".join(
            part for part in (info.get("given_name"), info.get("family_name")) if part
        )
    except Exception as exc:
        return _calendar_tab_url(google_error=str(exc)[:120])

    conn, err = gc.add_connection(tenant_id, email, tokens, name=name or None)
    if err:
        return _calendar_tab_url(google_error=err)

    gc.forget_busy(conn["id"])
    return _calendar_tab_url(google_connected=gc.label(conn))


def _conn_or_404(tenant, conn_id):
    conn = gc.find(tenant, conn_id)
    if not conn:
        raise NotFound("That calendar isn't connected")
    return conn


def google_update(tenant, conn_id, enabled=None, label=None):
    _conn_or_404(tenant, conn_id)
    gc.update_connection(tenant["_id"], conn_id, enabled=enabled, label_text=label)
    gc.forget_busy(conn_id)
    return calendar_view(_fresh_tenant(tenant))


def google_reorder(tenant, ids):
    gc.reorder(tenant["_id"], ids)
    return calendar_view(_fresh_tenant(tenant))


def google_disconnect(tenant, conn_id):
    _conn_or_404(tenant, conn_id)
    gc.disconnect(tenant["_id"], conn_id)
    return calendar_view(_fresh_tenant(tenant))


def google_test(tenant, conn_id):
    return gc.test_connection(tenant, _conn_or_404(tenant, conn_id))


def ics_feed_text(tenant_id, token):
    tenant = db.tenants.find_one({"_id": tenant_id})
    feed_token = (tenant or {}).get("calendar", {}).get("feed_token")
    if not tenant or not token or feed_token != token:
        raise NotFound("Not found")
    return booking.ics_feed(tenant)


# ---------- office hours ----------

def hours_view(tenant):
    fields = profile_fields(tenant["_id"])
    text = fields.get("office_hours") or ""
    parsed = parse_hours(text) if isinstance(text, str) else None
    cal = booking.settings(tenant)

    return {
        "office_hours": text,
        "parsed": bool(parsed),
        "weekly": booking.weekly_from_hours(parsed or {}),
        "bookings_follow": cal["weekly"] is None and not cal.get("hours"),
        "timezone": str(tenant_tz(tenant)),
    }


def update_hours(tenant, weekly, use_for_bookings=True):
    cleaned = clean_weekly(weekly)
    text = format_hours(booking.weekly_minutes(cleaned))

    db.profiles.update_one(
        {"_id": tenant["_id"]},
        {
            "$set": {"fields.office_hours": owner_field(text or None), "updated_at": db.now()},
            "$pull": {"review": {"key": "office_hours"}},
        },
        upsert=True,
    )

    if use_for_bookings:
        db.tenants.update_one(
            {"_id": tenant["_id"]},
            {"$set": {"calendar.weekly": None, "calendar.hours": None}},
        )

    refresh_bank(tenant["_id"])
    return hours_view(_fresh_tenant(tenant))
