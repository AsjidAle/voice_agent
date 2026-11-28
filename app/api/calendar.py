"""Calendar & bookings: owner settings, booking list, and the private iCal feed calendar apps subscribe to."""
import re
from datetime import date, datetime
from typing import Literal

from fastapi import Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import booking, db
from ..auth import tenant_for_admin
from ..brain.bank import profile_fields
from ..brain.forwarding import format_hours, parse_hours, tenant_tz

router = ApiRouter()


class CalendarIn(BaseModel):
    enabled: bool | None = None
    title: str | None = Field(None, max_length=60)
    slot_minutes: Literal[30, 45, 60, 90, 120] | None = None
    buffer_minutes: int | None = Field(None, ge=0, le=240)
    notice_hours: int | None = Field(None, ge=0, le=168)
    days_ahead: int | None = Field(None, ge=1, le=60)
    max_per_day: int | None = Field(None, ge=1, le=20)
    hours: str | None = Field(None, max_length=200)
    busy_ics_url: str | None = Field(None, max_length=1000)
    weekly: dict[Literal["0", "1", "2", "3", "4", "5", "6"], list[tuple[str, str]]] | None = None
    use_office_hours: bool | None = None      # true: forget the weekly hours, follow the profile again
    calendar_mode: Literal["order", "all"] | None = None   # several Google calendars: fill in order, or all at once


class GoogleCalIn(BaseModel):
    enabled: bool | None = None
    label: str | None = Field(None, max_length=60)


class GoogleOrderIn(BaseModel):
    ids: list[str] = Field(..., max_length=50)


class TimeOffIn(BaseModel):
    date: date
    end_date: date | None = None
    all_day: bool = True
    start: str | None = None
    end: str | None = None
    note: str = Field("", max_length=80)


_HM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")
MAX_RANGES = 6


def _clean_weekly(weekly):
    """Validate HH:MM ranges, sort them and refuse overlaps, so the agent never offers a bad slot."""
    out = {}
    for d in map(str, range(7)):
        ranges = sorted(weekly.get(d) or [])
        if len(ranges) > MAX_RANGES:
            raise HTTPException(422, f"Up to {MAX_RANGES} time ranges per day")
        for a, b in ranges:
            if not (_HM.match(a) and _HM.match(b)) or booking.hm(a) >= booking.hm(b):
                raise HTTPException(422, f"{DAY_NAMES[int(d)]}: each range must end after it starts")
        for (_, b1), (a2, _) in zip(ranges, ranges[1:]):
            if booking.hm(a2) < booking.hm(b1):
                raise HTTPException(422, f"{DAY_NAMES[int(d)]}: two time ranges overlap")
        out[d] = [[a, b] for a, b in ranges]
    return out


def _today(tenant):
    return datetime.now(tenant_tz(tenant)).date()


DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _view(tenant):
    s = booking.settings(tenant)
    fields = profile_fields(tenant["_id"])
    slots = booking.free_slots(tenant, fields, n=6) if s["enabled"] else []
    today = _today(tenant).isoformat()
    from .. import google_calendar
    return {**{k: v for k, v in s.items() if k not in ("feed_token", "time_off")},
            "weekly": s["weekly"] or booking.weekly_from_hours(booking._hours(tenant, fields)),
            "weekly_custom": s["weekly"] is not None,
            "timezone": str(tenant_tz(tenant)),
            "time_off": sorted((t for t in s["time_off"] or [] if (t.get("end_date") or t["date"]) >= today),
                               key=lambda t: (t["date"], t.get("start") or "")),
            "feed_url": booking.feed_url(tenant),
            "hours_used": s["hours"] or fields.get("office_hours") or "Mon-Fri 8am-5pm",
            "next_slots": [booking.label(tenant, t) for t in slots],
            "google": google_calendar.public(tenant)}


@router.get("/api/admin/calendar")
def get_calendar(tenant=Depends(tenant_for_admin)):
    return _view(tenant)


@router.put("/api/admin/calendar")
def put_calendar(body: CalendarIn, tenant=Depends(tenant_for_admin)):
    changes = body.model_dump(exclude_none=True)
    if changes.pop("use_office_hours", False):
        changes["weekly"] = None
    elif "weekly" in changes:
        changes["weekly"] = _clean_weekly(changes["weekly"])
    if "hours" in changes:
        changes["hours"] = changes["hours"].strip() or None
        if changes["hours"] and not parse_hours(changes["hours"]):
            raise HTTPException(422, "Couldn't read those hours. Try a format like: Mon-Fri 8am-5pm, Sat 9am-12pm")
    if "busy_ics_url" in changes:
        url = changes["busy_ics_url"].strip()
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        if url and not url.startswith(("https://", "http://")):
            raise HTTPException(422, "Paste the full calendar address, starting with https://")
        changes["busy_ics_url"] = url or None
    if changes:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {f"calendar.{k}": v for k, v in changes.items()}})
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/calendar/time-off")
def add_time_off(body: TimeOffIn, tenant=Depends(tenant_for_admin)):
    """Block a day, a range of days, or some hours on those days. Shows in the bookings feed too."""
    end_date = body.end_date or body.date
    if end_date < body.date:
        raise HTTPException(422, "The last day can't be before the first day")
    if (end_date - body.date).days > 366:
        raise HTTPException(422, "Time off can be up to a year at a time")
    if end_date < _today(tenant):
        raise HTTPException(422, "That date has already passed")
    entry = {"id": db.new_id("off"), "date": body.date.isoformat(),
             "end_date": end_date.isoformat() if end_date != body.date else None,
             "all_day": body.all_day, "note": body.note.strip(), "start": None, "end": None}
    if not body.all_day:
        if not (body.start and body.end and _HM.match(body.start) and _HM.match(body.end)) \
                or booking.hm(body.start) >= booking.hm(body.end):
            raise HTTPException(422, "Choose a start and end time, with the end after the start")
        entry.update(start=body.start, end=body.end)
    today = _today(tenant).isoformat()
    kept = [t for t in booking.settings(tenant)["time_off"] or [] if (t.get("end_date") or t["date"]) >= today]
    if len(kept) >= 200:
        raise HTTPException(422, "That's a lot of time off. Remove some old entries first.")
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"calendar.time_off": kept + [entry]}})
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.delete("/api/admin/calendar/time-off/{entry_id}")
def delete_time_off(entry_id: str, tenant=Depends(tenant_for_admin)):
    db.tenants.update_one({"_id": tenant["_id"]}, {"$pull": {"calendar.time_off": {"id": entry_id}}})
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.get("/api/admin/calendar/agenda")
def get_agenda(days: int = 14, tenant=Depends(tenant_for_admin)):
    return {"days": booking.agenda(tenant, profile_fields(tenant["_id"]), max(1, min(days, 42)))}


@router.post("/api/admin/calendar/check")
def check_busy_calendar(tenant=Depends(tenant_for_admin)):
    """Read the owner's calendar now and say how many busy times we can see."""
    url = booking.settings(tenant)["busy_ics_url"]
    if not url:
        raise HTTPException(422, "Add your calendar's secret iCal address first")
    events, error = booking.calendar_check(url, booking.tenant_tz(tenant))
    upcoming = [e for e in events if e[1] > db.now()]
    if error:
        message = ("We couldn't read your calendar, so the assistant won't offer any times until it can. "
                   "Check it's the secret iCal address (it ends in .ics).")
    elif events:
        message = f"Connected: {len(upcoming)} upcoming busy times found (repeating events included)."
    else:
        message = "Connected, but there are no busy times in the next few months."
    return {"events": len(events), "upcoming": len(upcoming), "ok": not error, "message": message}


@router.get("/api/admin/bookings")
def list_bookings(tenant=Depends(tenant_for_admin), include_past: bool = False):
    from .. import google_calendar as gc
    q = {"tenant_id": tenant["_id"]}
    if not include_past:
        q["end"] = {"$gt": db.now()}
    items = list(db.bookings.find(q).sort("start", 1).limit(200))
    names = {c["id"]: gc.label(c) for c in gc.connections(tenant)}
    several = len(names) > 1
    out = []
    for b in items:
        events = b.get("google_events") or {}
        ids = b.get("calendar_ids") or list(events)
        out.append({**{k: v for k, v in b.items() if k not in ("google_events",)},
                    "when": booking.label(tenant, b["start"]), "start": b["start"].isoformat(),
                    "end": b["end"].isoformat(), "created_at": b["created_at"].isoformat(),
                    "google_link": booking.google_link(tenant, b),
                    "google_event_id": b.get("google_event_id") or next((e.get("id") for e in events.values()), None),
                    "google_event_link": b.get("google_event_link"),
                    "calendars": [names[i] for i in ids if i in names] if several else []})
    return {"bookings": out}


@router.post("/api/admin/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, tenant=Depends(tenant_for_admin)):
    if not booking.cancel(tenant["_id"], booking_id):
        raise HTTPException(404, "Booking not found or already cancelled")
    return {"ok": True}


# ---------- Google calendars (several per business, app/google_calendar.py) ----------

def _back(**params):
    from urllib.parse import urlencode
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/dashboard#/calendar?tab=calendars&" + urlencode(params), status_code=302)


@router.get("/api/admin/calendar/google/connect")
def google_calendar_connect(tenant=Depends(tenant_for_admin)):
    from .. import google_calendar as gc
    if not gc.is_configured():
        raise HTTPException(400, "Google Calendar isn't set up on this server yet (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET).")
    if len(gc.connections(tenant)) >= gc.limit(tenant):
        n = gc.limit(tenant)
        raise HTTPException(403, f"Your plan includes {n} Google calendar{'s' if n != 1 else ''}. "
                                 "Remove one, or upgrade to connect more.")
    return {"url": gc.build_auth_url(tenant["_id"])}


@router.get("/api/admin/calendar/google/callback", include_in_schema=False)
def google_calendar_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    from .. import google_calendar as gc
    if error:
        return _back(google_error="Google sign-in was cancelled" if error == "access_denied" else error)
    tenant_id = gc.verify_auth_state(state or "") if code else None
    if not tenant_id:
        return _back(google_error="That sign-in link expired. Please try again.")
    try:
        tokens = gc.exchange_code(code)
        if gc.CALENDAR_SCOPE not in (tokens.get("scope") or gc.CALENDAR_SCOPE).split():
            # Google lets people untick permissions: without this one we can't add bookings or see busy times
            return _back(google_error="Calendar access wasn't allowed. Connect again and tick the box that lets "
                                      "Reyoz see and edit events in your calendars.")
        info = gc.get_user_info(tokens["access_token"])
        email = info.get("email") or "Google account"
        name = info.get("name") or " ".join(x for x in (info.get("given_name"), info.get("family_name")) if x)
    except Exception as e:
        return _back(google_error=str(e)[:120])
    conn, err = gc.add_connection(tenant_id, email, tokens, name=name or None)
    if err:
        return _back(google_error=err)
    gc.forget_busy(conn["id"])
    return _back(google_connected=gc.label(conn))


def _conn_or_404(tenant, conn_id):
    from .. import google_calendar as gc
    conn = gc.find(tenant, conn_id)
    if not conn:
        raise HTTPException(404, "That calendar isn't connected")
    return conn


@router.put("/api/admin/calendar/google/{conn_id}")
def google_calendar_update(conn_id: str, body: GoogleCalIn, tenant=Depends(tenant_for_admin)):
    """Switch one calendar on or off, or rename it (e.g. "Mike's crew")."""
    from .. import google_calendar as gc
    _conn_or_404(tenant, conn_id)
    gc.update_connection(tenant["_id"], conn_id, enabled=body.enabled, label_text=body.label)
    gc.forget_busy(conn_id)
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/calendar/google/order")
def google_calendar_order(body: GoogleOrderIn, tenant=Depends(tenant_for_admin)):
    """Priority order: the first is the primary calendar, then the next, and so on."""
    from .. import google_calendar as gc
    gc.reorder(tenant["_id"], body.ids)
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/calendar/google/{conn_id}/disconnect")
def google_calendar_disconnect(conn_id: str, tenant=Depends(tenant_for_admin)):
    from .. import google_calendar as gc
    _conn_or_404(tenant, conn_id)
    gc.disconnect(tenant["_id"], conn_id)
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/calendar/google/{conn_id}/test")
def google_calendar_test(conn_id: str, tenant=Depends(tenant_for_admin)):
    from .. import google_calendar as gc
    return gc.test_connection(tenant, _conn_or_404(tenant, conn_id))


@router.get("/api/calendar/{tenant_id}/{token}.ics", include_in_schema=False)
def ics_feed(tenant_id: str, token: str):
    tenant = db.tenants.find_one({"_id": tenant_id})
    if not tenant or not token or (tenant.get("calendar") or {}).get("feed_token") != token:
        raise HTTPException(404, "Not found")
    return Response(booking.ics_feed(tenant), media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "private, max-age=300"})


# ---------- office hours (Business profile), shared with online booking ----------

class HoursIn(BaseModel):
    weekly: dict[Literal["0", "1", "2", "3", "4", "5", "6"], list[tuple[str, str]]]
    use_for_bookings: bool = True


def _hours_view(tenant):
    fields = profile_fields(tenant["_id"])
    text = fields.get("office_hours") or ""
    parsed = parse_hours(text) if isinstance(text, str) else None
    cal = booking.settings(tenant)
    return {"office_hours": text, "parsed": bool(parsed),
            "weekly": booking.weekly_from_hours(parsed or {}),
            "bookings_follow": cal["weekly"] is None and not cal.get("hours"),
            "timezone": str(tenant_tz(tenant))}


@router.get("/api/admin/hours")
def get_hours(tenant=Depends(tenant_for_admin)):
    return _hours_view(tenant)


@router.put("/api/admin/hours")
def put_hours(body: HoursIn, tenant=Depends(tenant_for_admin)):
    """Save office hours from the weekly editor: stored as readable text in the profile (what the assistant
    says and call forwarding uses); optionally online booking follows them too."""
    weekly = _clean_weekly(body.weekly)
    text = format_hours(booking.weekly_minutes(weekly))
    from ..services.profile import owner_field
    from ..services.knowledge import refresh_bank
    db.profiles.update_one({"_id": tenant["_id"]}, {"$set": {"fields.office_hours": owner_field(text or None),
                                                            "updated_at": db.now()},
                                                   "$pull": {"review": {"key": "office_hours"}}}, upsert=True)
    if body.use_for_bookings:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"calendar.weekly": None, "calendar.hours": None}})
    refresh_bank(tenant["_id"])   # answers that quote the hours
    return _hours_view(db.tenants.find_one({"_id": tenant["_id"]}))
