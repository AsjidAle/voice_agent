"""Appointment booking: bookable hours, free slots, bookings, and calendar sync by iCal.

Sync works with any calendar app and needs no OAuth app:
  - out: each tenant has a private feed  /api/calendar/<tenant>/<feed_token>.ics  that the owner
    subscribes to in Google Calendar ("From URL"), Outlook ("Subscribe from web") or Apple Calendar;
    every booking shows up there. (Google refreshes subscribed feeds every few hours; the owner
    also gets each booking by email/SMS straight away.)
  - in:  the owner can paste their calendar's secret iCal address (busy_ics_url); events in it
    block those times so the agent never double-books.
Two-way Google/Microsoft API sync needs an OAuth app per provider and is the next step.
"""
import logging
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from . import config, db, security
from .brain.forwarding import parse_hours, tenant_tz

log = logging.getLogger(__name__)

DEFAULTS = {
    "enabled": False,
    "title": "Roof inspection",
    "slot_minutes": 60,
    "buffer_minutes": 30,      # travel time kept free between bookings
    "notice_hours": 12,        # earliest booking from now
    "days_ahead": 14,
    "hours": None,             # "Mon-Fri 8am-5pm"; None = the profile's office hours (older setting)
    "weekly": None,            # {"0": [["08:00", "12:00"], ["13:00", "17:00"]], ...}, 0 = Monday; wins over hours
    "time_off": [],            # [{id, date, end_date, all_day, start, end, note}] in the tenant's timezone
    "busy_ics_url": None,
    "max_per_day": 4,
}
OFFER = 3                      # slots offered at a time


def settings(tenant):
    return {**DEFAULTS, **(tenant.get("calendar") or {})}


def enabled(tenant):
    return bool(settings(tenant)["enabled"])


def feed_token(tenant):
    """Secret part of the tenant's iCal feed url, created on first use."""
    tok = (tenant.get("calendar") or {}).get("feed_token")
    if not tok:
        tok = "cal_" + secrets.token_urlsafe(18)
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"calendar.feed_token": tok}})
        tenant.setdefault("calendar", {})["feed_token"] = tok
    return tok


def feed_url(tenant):
    return f"{config.PUBLIC_URL}/api/calendar/{tenant['_id']}/{feed_token(tenant)}.ics"


# ---------- availability ----------

def _hours(tenant, fields):
    s = settings(tenant)
    if s["weekly"] is not None:
        return weekly_minutes(s["weekly"])
    return parse_hours(s["hours"]) or parse_hours((fields or {}).get("office_hours")) or \
        {d: [(8 * 60, 17 * 60)] for d in range(5)}


def hm(text):
    """'08:30' -> 510; '24:00' -> 1440."""
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def weekly_minutes(weekly):
    """{"0": [["08:00", "12:00"]]} -> {0: [(480, 720)]}, ranges sorted."""
    return {int(d): sorted((hm(a), hm(b)) for a, b in ranges) for d, ranges in (weekly or {}).items() if ranges}


def weekly_from_hours(hours):
    """{0: [(480, 1020)]} -> {"0": [["08:00", "17:00"]], ...} for all 7 days (empty = closed)."""
    fmt = lambda m: f"{m // 60:02d}:{m % 60:02d}"
    return {str(d): [[fmt(a), fmt(b)] for a, b in sorted((hours or {}).get(d, []))] for d in range(7)}


def time_off_blocks(tenant, start=None, end=None, entries=None):
    """The owner's time off as (start, end, entry) in UTC, overlapping [start, end) when given."""
    tz, out = tenant_tz(tenant), []
    for t in settings(tenant)["time_off"] if entries is None else entries:
        first = datetime.strptime(t["date"], "%Y-%m-%d").date()
        last = datetime.strptime(t.get("end_date") or t["date"], "%Y-%m-%d").date()
        if t.get("all_day", True):
            a = datetime.combine(first, datetime.min.time(), tz)
            b = datetime.combine(last + timedelta(days=1), datetime.min.time(), tz)
            pairs = [(a, b)]
        else:  # the same hours on each day of the range
            pairs = [(datetime.combine(first + timedelta(days=i), datetime.min.time(), tz) + timedelta(minutes=hm(t["start"])),
                      datetime.combine(first + timedelta(days=i), datetime.min.time(), tz) + timedelta(minutes=hm(t["end"])))
                     for i in range((last - first).days + 1)]
        out += [(a.astimezone(timezone.utc), b.astimezone(timezone.utc), t) for a, b in pairs
                if (end is None or a < end) and (start is None or b > start)]
    return out


def free_slots(tenant, fields=None, after=None, n=OFFER, now=None):
    """-> next n free slot starts (aware datetimes in the tenant's timezone), at most 2 per day so
    the caller gets a real choice of days."""
    s, tz = settings(tenant), tenant_tz(tenant)
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    earliest = max(now + timedelta(hours=s["notice_hours"]), (after or now).astimezone(tz))
    length, gap = timedelta(minutes=s["slot_minutes"]), timedelta(minutes=s["buffer_minutes"])
    taken = _taken(tenant, now, now + timedelta(days=s["days_ahead"] + 1))
    hours, out = _hours(tenant, fields), []
    for d in range(s["days_ahead"] + 1):
        day = (now + timedelta(days=d)).date()
        per_day = sum(1 for b in taken if b[2] and b[0].astimezone(tz).date() == day)
        picked = 0
        for start_min, end_min in hours.get(day.weekday(), []):
            t = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=start_min)
            end = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=end_min)
            while t + length <= end and picked < 2 and per_day + picked < s["max_per_day"]:
                if t >= earliest and not any(t < b_end + gap and b_start - gap < t + length for b_start, b_end, _ in taken):
                    out.append(t)
                    picked += 1
                    t += length * 2  # spread the two offers out within the day
                else:
                    t += timedelta(minutes=30)
                if len(out) >= n:
                    return out
    return out


def _taken(tenant, start, end):
    """-> [(start, end, is_booking)] for confirmed bookings and the owner's busy calendar events."""
    out = [(b["start"], b["end"], True) for b in db.bookings.find(
        {"tenant_id": tenant["_id"], "status": "confirmed", "end": {"$gt": start}, "start": {"$lt": end}})]
    out += [(a, b, False) for a, b, _ in time_off_blocks(tenant, start, end)]
    url = settings(tenant)["busy_ics_url"]
    if url:
        out += [(a, b, False) for a, b in busy_from_ics(url) if b > start and a < end]
    return out


def agenda(tenant, fields=None, days=14):
    """Day by day for the next `days` days: open hours, time off, bookings and busy calendar events,
    so the owner can see exactly what the assistant will and won't offer."""
    s, tz = settings(tenant), tenant_tz(tenant)
    today = datetime.now(tz).date()
    start = datetime.combine(today, datetime.min.time(), tz)
    end = start + timedelta(days=days)
    hours = _hours(tenant, fields)
    bookings = list(db.bookings.find({"tenant_id": tenant["_id"], "status": "confirmed",
                                      "end": {"$gt": start}, "start": {"$lt": end}}))
    off = time_off_blocks(tenant, start, end)
    busy = [(a, b) for a, b in busy_from_ics(s["busy_ics_url"]) if b > start and a < end] if s["busy_ics_url"] else []
    fmt = lambda m: f"{m // 60:02d}:{m % 60:02d}"
    out = []
    for i in range(days):
        day = today + timedelta(days=i)
        d0 = datetime.combine(day, datetime.min.time(), tz)
        d1 = d0 + timedelta(days=1)

        def within(a, b):
            return a < d1 and b > d0

        def span(a, b):  # the part of [a, b) on this day, as "08:00–12:00" or "all day"
            a, b = max(a, d0), min(b, d1)
            if a == d0 and b == d1:
                return "all day"
            return f"{a.astimezone(tz):%H:%M}–{'24:00' if b == d1 else format(b.astimezone(tz), '%H:%M')}"
        out.append({
            "date": day.isoformat(),
            "open": [[fmt(a), fmt(b)] for a, b in hours.get(day.weekday(), [])],
            "time_off": [{"when": span(a, b), "note": t.get("note") or "", "id": t.get("id")} for a, b, t in off if within(a, b)],
            "bookings": [{"when": span(b["start"], b["end"]), "name": (b.get("customer") or {}).get("name") or "Customer"}
                         for b in bookings if within(b["start"], b["end"])],
            "busy": [span(a, b) for a, b in busy if within(a, b)],
        })
    return out


# ---------- the owner's calendar (iCal in) ----------

_ics_cache = {}
_ics_lock = threading.Lock()


def busy_from_ics(url, ttl=300):
    """Busy (start, end) pairs from an iCal url, cached for ttl seconds. Failures count as no events.
    Recurring events (RRULE) are only blocked on their first date in v0.1."""
    with _ics_lock:
        hit = _ics_cache.get(url)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
    try:
        r = security.safe_get(url, timeout=8, headers={"User-Agent": config.CRAWL_USER_AGENT})
        r.raise_for_status()
        events = parse_ics(r.text)
    except (httpx.HTTPError, ValueError) as e:
        log.warning("busy calendar unreadable (%s): %s", url[:60], e)
        events = []
    with _ics_lock:
        _ics_cache[url] = (time.time(), events)
    return events


def parse_ics(text):
    """Minimal VEVENT reader: DTSTART/DTEND as UTC, TZID or all-day dates; skips cancelled/free events."""
    lines = re.sub(r"\r?\n[ \t]", "", text).splitlines()  # unfold
    events, ev = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            ev = {}
        elif line == "END:VEVENT" and ev is not None:
            if ev.get("start") and ev.get("status") != "CANCELLED" and ev.get("transp") != "TRANSPARENT":
                events.append((ev["start"], ev.get("end") or ev["start"] + timedelta(hours=1)))
            ev = None
        elif ev is not None and ":" in line:
            name, value = line.split(":", 1)
            key, *params = name.split(";")
            if key in ("DTSTART", "DTEND"):
                ev["start" if key == "DTSTART" else "end"] = _ics_time(value, params)
            elif key == "STATUS":
                ev["status"] = value.strip().upper()
            elif key == "TRANSP":
                ev["transp"] = value.strip().upper()
    return events


def _ics_time(value, params):
    value = value.strip()
    if "VALUE=DATE" in params or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").replace(tzinfo=timezone.utc)
    tzid = next((p.split("=", 1)[1] for p in params if p.startswith("TZID=")), None)
    t = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return t.replace(tzinfo=timezone.utc)
    try:
        return t.replace(tzinfo=ZoneInfo(tzid)) if tzid else t.replace(tzinfo=timezone.utc)
    except Exception:
        return t.replace(tzinfo=timezone.utc)


# ---------- bookings ----------

def book(tenant, start, customer, conversation_id=None, lead_id=None, channel=None):
    """Create a confirmed booking if the slot is still free. -> booking doc, or None if it was taken."""
    s = settings(tenant)
    end = start + timedelta(minutes=s["slot_minutes"])
    gap = timedelta(minutes=s["buffer_minutes"])
    if any(start < b + gap and a - gap < end for a, b, _ in _taken(tenant, start - timedelta(days=1), end + timedelta(days=1))):
        return None
    doc = {"_id": db.new_id("b"), "tenant_id": tenant["_id"], "title": s["title"],
           "start": start.astimezone(timezone.utc), "end": end.astimezone(timezone.utc),
           "customer": {k: customer.get(k) for k in ("name", "phone", "email", "postcode", "address", "job")},
           "conversation_id": conversation_id, "lead_id": lead_id, "channel": channel,
           "status": "confirmed", "created_at": db.now()}
    try:
        db.bookings.insert_one(doc)
    except Exception:  # unique (tenant, start) index: someone else just took it
        return None
    return doc


def cancel(tenant_id, booking_id):
    r = db.bookings.update_one({"_id": booking_id, "tenant_id": tenant_id, "status": "confirmed"},
                               {"$set": {"status": "cancelled", "cancelled_at": db.now()}})
    return r.modified_count == 1


def label(tenant, start):
    """'Tue 18 Nov at 10am' in the tenant's timezone."""
    t = start.astimezone(tenant_tz(tenant))
    # built by hand: "%-I"/"%-d" (no leading zero) don't exist on Windows
    hour = t.hour % 12 or 12
    clock = f"{hour}{'am' if t.hour < 12 else 'pm'}" if t.minute == 0 else f"{hour}:{t.minute:02d}{'am' if t.hour < 12 else 'pm'}"
    day = f"{t.strftime('%a')} {t.day} {t.strftime('%b')}" if (tenant.get("region") or "uk") != "us" \
        else f"{t.strftime('%a')} {t.strftime('%b')} {t.day}"
    return f"{day} at {clock}"


def google_link(tenant, booking):
    """'Add to Google Calendar' link for one booking (works without any API setup)."""
    fmt = "%Y%m%dT%H%M%SZ"
    c = booking["customer"]
    text = f"{booking['title']}: {c.get('name') or 'customer'}"
    details = "\n".join(f"{k}: {v}" for k, v in c.items() if v)
    where = ", ".join(x for x in (c.get("address"), c.get("postcode")) if x)
    return ("https://calendar.google.com/calendar/render?action=TEMPLATE"
            f"&text={quote(text)}&dates={booking['start'].strftime(fmt)}/{booking['end'].strftime(fmt)}"
            f"&details={quote(details)}&location={quote(where)}")


def ics_feed(tenant):
    """iCal text with the tenant's confirmed bookings and time off from 30 days ago onwards."""
    since = datetime.now(timezone.utc) - timedelta(days=30)
    fmt = "%Y%m%dT%H%M%SZ"
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Voice Agent//Bookings//EN", "CALSCALE:GREGORIAN",
           f"X-WR-CALNAME:{_esc((tenant.get('name') or 'Bookings') + ' bookings')}", "X-PUBLISHED-TTL:PT1H"]
    for b in db.bookings.find({"tenant_id": tenant["_id"], "status": "confirmed", "end": {"$gt": since}}).sort("start", 1):
        c = b["customer"]
        desc = "\\n".join(_esc(f"{k}: {v}") for k, v in c.items() if v)
        where = ", ".join(x for x in (c.get("address"), c.get("postcode")) if x)
        out += ["BEGIN:VEVENT", f"UID:{b['_id']}@voice-agent", f"DTSTAMP:{b['created_at'].strftime(fmt)}",
                f"DTSTART:{b['start'].strftime(fmt)}", f"DTEND:{b['end'].strftime(fmt)}",
                f"SUMMARY:{_esc(b['title'] + ': ' + (c.get('name') or 'customer'))}",
                f"DESCRIPTION:{desc}", f"LOCATION:{_esc(where)}", "END:VEVENT"]
    for t in settings(tenant)["time_off"] or []:
        last = datetime.strptime(t.get("end_date") or t["date"], "%Y-%m-%d").date()
        if last < since.date():
            continue
        summary = "Unavailable" + (": " + t["note"] if t.get("note") else "")
        if t.get("all_day", True):
            first = datetime.strptime(t["date"], "%Y-%m-%d").date()
            out += ["BEGIN:VEVENT", f"UID:{t['id']}@voice-agent", f"DTSTAMP:{since.strftime(fmt)}",
                    f"DTSTART;VALUE=DATE:{first.strftime('%Y%m%d')}",
                    f"DTEND;VALUE=DATE:{(last + timedelta(days=1)).strftime('%Y%m%d')}",
                    f"SUMMARY:{_esc(summary)}", "TRANSP:OPAQUE", "END:VEVENT"]
        else:
            for n, (a, b, _) in enumerate(time_off_blocks(tenant, entries=[t])):
                out += ["BEGIN:VEVENT", f"UID:{t['id']}-{n}@voice-agent", f"DTSTAMP:{since.strftime(fmt)}",
                        f"DTSTART:{a.strftime(fmt)}", f"DTEND:{b.strftime(fmt)}",
                        f"SUMMARY:{_esc(summary)}", "TRANSP:OPAQUE", "END:VEVENT"]
    out.append("END:VCALENDAR")
    return "\r\n".join(out) + "\r\n"


def _esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


# ---------- understanding the caller's choice ----------

# ordinals first: in "the second one", "second" must win over "one"
_ORD = [("first", 0), ("second", 1), ("third", 2), ("1st", 0), ("2nd", 1), ("3rd", 2), ("earliest", 0),
        ("1", 0), ("2", 1), ("3", 2), ("one", 0), ("two", 1), ("three", 2)]
_DAYNAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def pick(tenant, text, slots):
    """Which offered slot did they choose? -> index, "none" (wants other times), or None (unclear)."""
    t = text.lower()
    if re.search(r"\b(none|neither|no(ne)? of (those|them)|other|another|different|later|next week|not (those|then))\b", t):
        return "none"
    if re.search(r"\blast\b", t):
        return len(slots) - 1
    tz = tenant_tz(tenant)
    local = [s.astimezone(tz) for s in slots]
    day = next((i for i, d in enumerate(_DAYNAMES) if re.search(r"\b" + d, t)), None)
    m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?\b", t)
    hour = None
    if m and (m.group(3) or m.group(2) or not re.fullmatch(r"[123]", m.group(1))):
        hour = int(m.group(1)) % 12 + (12 if (m.group(3) == "pm" or (not m.group(3) and int(m.group(1)) < 7)) else 0)
    matches = [i for i, s in enumerate(local)
               if (day is None or s.weekday() == day) and (hour is None or s.hour == hour)]
    if (day is not None or hour is not None) and len(matches) == 1:
        return matches[0]
    if re.search(r"\b(morning|am)\b", t) and day is None and hour is None:
        am = [i for i, s in enumerate(local) if s.hour < 12]
        return am[0] if am else "none"
    if re.search(r"\b(afternoon|pm)\b", t) and day is None and hour is None:
        pm = [i for i, s in enumerate(local) if s.hour >= 12]
        return pm[0] if pm else "none"
    for word, i in _ORD:
        if re.search(r"\b" + re.escape(word) + r"\b", t) and i < len(slots):
            return i
    if re.search(r"\b(yes|yeah|yep|sure|ok(ay)?|that one|sounds good|perfect)\b", t) and len(slots) == 1:
        return 0
    return None
