"""Appointment booking: bookable hours, free slots, bookings, and calendar sync by iCal.

Sync works with any calendar app and needs no OAuth app:
  - out: each tenant has a private feed  /api/calendar/<tenant>/<feed_token>.ics  that the owner
    subscribes to in Google Calendar ("From URL"), Outlook ("Subscribe from web") or Apple Calendar;
    every booking shows up there. (Google refreshes subscribed feeds every few hours; the owner
    also gets each booking by email/SMS straight away.)
  - in:  the owner can paste their calendar's secret iCal address (busy_ics_url); events in it
    block those times so the agent never double-books.
  - Google: several Google calendars can be connected (app/google_calendar.py). calendar_mode "order" treats each
    as a separate team (a booking goes into the first free one, so one time can be booked once per calendar);
    "all" treats them as one diary (busy in any = busy, and each booking is added to all of them).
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

from app.utils import config, security
from app.models import db
from app.services.brain.forwarding import parse_hours, tenant_tz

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
    "max_per_day": 4,          # per calendar when calendars are filled in order
    "calendar_mode": "order",  # several Google calendars: "order" (fill in order) or "all" (same booking in all)
}
OFFER = 3                      # slots offered at a time


def _non_roofing(tenant):
    from app.services import own_site
    if own_site.is_ours(tenant):
        return True
    try:
        from app.models import business_categories
        return not business_categories.is_roofing(tenant)
    except Exception:
        return bool((tenant or {}).get("category") and (tenant or {}).get("category") != "roofing")


def settings(tenant):
    s = {**DEFAULTS, **(tenant.get("calendar") or {})}
    if not s.get("title") or (s["title"] == DEFAULTS["title"] and _non_roofing(tenant)):
        s["title"] = "Appointment"
    return s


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
    explicit = parse_hours(s["hours"])
    if explicit:
        return explicit
    office = parse_hours((fields or {}).get("office_hours"))
    # An AI assistant often lists "24/7" office hours for answering calls/chats; don't offer
    # midnight/2am/4am booking slots unless the business explicitly sets 24/7 calendar hours.
    if office and not all(office.get(d) == [(0, 24 * 60)] for d in range(7)):
        return {d: _daytime(ranges) for d, ranges in office.items()}
    return {d: [(8 * 60, 17 * 60)] for d in range(5)}


DAYTIME, LONG_DAY = (8 * 60, 18 * 60), 14 * 60


def _daytime(ranges):
    """A day's office hours as times to offer. Open for 14 hours or more ("12am–midnight") says when the phone is
    answered, not that anyone wants an appointment at 2am: then only the daytime part is offered. Ordinary hours, a
    bar's evening or a bakery's early morning stay as they are."""
    if sum(b - a for a, b in ranges) < LONG_DAY:
        return ranges
    cut = [(max(a, DAYTIME[0]), min(b, DAYTIME[1])) for a, b in ranges]
    return [(a, b) for a, b in cut if b > a]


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


def free_slots(tenant, fields=None, after=None, n=OFFER, now=None, on=None, part=None):
    """-> next n free slot starts (aware datetimes in the tenant's timezone), at most 2 per day so
    the caller gets a real choice of days. With several calendars filled in order, a time is free when any one of
    them is free (and hasn't reached its bookings for the day). on: only that date (the caller asked for that day),
    part: "am" / "pm" (they asked for a morning or an afternoon)."""
    s, tz = settings(tenant), tenant_tz(tenant)
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    earliest = max(now + timedelta(hours=s["notice_hours"]), (after or now).astimezone(tz))
    length, gap = timedelta(minutes=s["slot_minutes"]), timedelta(minutes=s["buffer_minutes"])
    try:
        shared, lanes = _plan(tenant, now, now + timedelta(days=s["days_ahead"] + 1))
    except CalendarUnavailable:
        return []          # availability unknown: offer nothing; the team arranges a time with the customer
    hours, out = _hours(tenant, fields), []
    per_day_offers = n if on else 2
    for d in range(s["days_ahead"] + 1):
        day = (now + timedelta(days=d)).date()
        if on and day != on:
            continue
        per_day = _day_count(shared, day, tz)
        picked = 0
        for start_min, end_min in hours.get(day.weekday(), []):
            t = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=start_min)
            end = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=end_min)
            while t + length <= end and picked < per_day_offers and \
                    (lanes is not None or per_day + picked < s["max_per_day"]):
                if t >= earliest and not _clash(shared, t, t + length, gap) and \
                        (part is None or (t.hour < 12) == (part == "am")) and \
                        (lanes is None or _free_lane(lanes, t, t + length, gap, s["max_per_day"], tz) is not None):
                    out.append(t)
                    picked += 1
                    t += length * 2  # spread the two offers out within the day
                else:
                    t += timedelta(minutes=30)
                if len(out) >= n:
                    return out
    return out


def is_free(tenant, start, fields=None, now=None):
    """Can this exact time be booked? Within the bookable hours, after the notice period, inside the days ahead, and
    free in the calendars (a calendar that can't be read means no: a time we can't check is never confirmed)."""
    s, tz = settings(tenant), tenant_tz(tenant)
    start = start.astimezone(tz)
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    length, gap = timedelta(minutes=s["slot_minutes"]), timedelta(minutes=s["buffer_minutes"])
    if start < now + timedelta(hours=s["notice_hours"]) or start.date() > (now + timedelta(days=s["days_ahead"])).date():
        return False
    begin = start.hour * 60 + start.minute
    if not any(a <= begin and begin + s["slot_minutes"] <= b for a, b in _hours(tenant, fields).get(start.weekday(), [])):
        return False
    try:
        shared, lanes = _plan(tenant, start - timedelta(days=1), start + length + timedelta(days=1))
    except CalendarUnavailable:
        return False
    if _clash(shared, start, start + length, gap):
        return False
    if lanes is None:
        return _day_count(shared, start.date(), tz) < s["max_per_day"]
    return _free_lane(lanes, start, start + length, gap, s["max_per_day"], tz) is not None


def _clash(items, start, end, gap):
    return any(start < b_end + gap and b_start - gap < end for b_start, b_end, _ in items)


def _day_count(items, day, tz):
    return sum(1 for a, _, is_booking in items if is_booking and a.astimezone(tz).date() == day)


def _free_lane(lanes, start, end, gap, max_per_day, tz):
    """The first calendar (in priority order) free for [start, end) with room left that day, or None."""
    day = start.astimezone(tz).date()
    for conn, items in lanes:
        if not _clash(items, start, end, gap) and _day_count(items, day, tz) < max_per_day:
            return conn
    return None


def _plan(tenant, start, end, strict=True, ttl=120):
    """-> (shared, lanes). shared: [(start, end, is_booking)] that block every calendar: time off, the iCal calendar,
    and bookings not tied to one calendar. lanes: None when there's one diary, or [(calendar, [(start, end,
    is_booking)])] in priority order when Google calendars are filled in order. Raises CalendarUnavailable when
    availability can't be known (strict)."""
    from app.utils import google_calendar as gc
    bookings = list(db.bookings.find({"tenant_id": tenant["_id"], "status": "confirmed",
                                      "end": {"$gt": start}, "start": {"$lt": end}}))
    shared = [(a, b, False) for a, b, _ in time_off_blocks(tenant, start, end)]
    url = settings(tenant)["busy_ics_url"]
    if url:   # strict: an unreadable calendar raises CalendarUnavailable, so no time is offered as free by mistake
        shared += [(a, b, False) for a, b in busy_from_ics(url, tz=tenant_tz(tenant), strict=strict) if b > start and a < end]
    cals = gc.active(tenant)
    if cals and gc.mode(tenant) == "order":
        lanes = []
        for c in cals:
            try:
                busy = gc.busy(tenant, c, ttl=ttl, strict=True)
            except gc.Unreadable:
                continue          # never book into a calendar we can't read; the others still take bookings
            mine = [(b["start"], b["end"], True) for b in bookings if b.get("resource") == c["id"]]
            lanes.append((c, mine + [(a, b, False) for a, b in busy if b > start and a < end]))
        shared += [(b["start"], b["end"], True) for b in bookings if not b.get("resource")]
        if not lanes and strict:
            raise CalendarUnavailable("none of the connected calendars could be read")
        return shared, lanes
    shared += [(b["start"], b["end"], True) for b in bookings]
    for c in cals:                # one diary: busy in any calendar is busy
        try:
            shared += [(a, b, False) for a, b in gc.busy(tenant, c, ttl=ttl, strict=strict) if b > start and a < end]
        except gc.Unreadable as e:
            raise CalendarUnavailable(str(e))
    return shared, None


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
    busy = [(a, b) for a, b in busy_from_ics(s["busy_ics_url"], tz=tz) if b > start and a < end] if s["busy_ics_url"] else []
    from app.utils import google_calendar as gc
    cals = gc.active(tenant)
    names = {c["id"]: gc.label(c) for c in gc.connections(tenant)}
    several = len(cals) > 1
    for c in cals:
        busy += [(a, b, gc.label(c) if several else None) for a, b in gc.busy(tenant, c, strict=False) if b > start and a < end]
    busy = [(x[0], x[1], x[2] if len(x) > 2 else None) for x in busy]

    def who(b):          # which calendar a booking went into, when there are several
        if not several:
            return ""
        ids = b.get("calendar_ids") or ([b["resource"]] if b.get("resource") else [])
        return ", ".join(names[i] for i in ids if i in names)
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
            "bookings": [{"when": span(b["start"], b["end"]), "name": (b.get("customer") or {}).get("name") or "Customer",
                          "calendar": who(b)} for b in bookings if within(b["start"], b["end"])],
            "busy": [span(a, b) + (f" · {c}" if c else "") for a, b, c in busy if within(a, b)],
        })
    return out


# ---------- the owner's calendar (iCal in) ----------

_ics_cache = {}     # (url, tz) -> {"checked": t, "events": [...] | None, "good_at": t | None, "error": str | None}
_ics_lock = threading.Lock()
STALE_OK_S = 6 * 3600          # after a failed fetch, the last good copy is still trusted this long
EXPAND_DAYS = 180              # recurring events are expanded this far ahead


class CalendarUnavailable(Exception):
    """The owner's busy calendar couldn't be read and there's no recent good copy: availability is unknown."""


def busy_from_ics(url, ttl=300, tz=timezone.utc, strict=False):
    """Busy (start, end) pairs from an iCal url, cached for ttl seconds, recurring events expanded. When the calendar
    can't be read, the last good copy is used for up to STALE_OK_S; after that availability is unknown: strict=True
    raises CalendarUnavailable (booking fails closed: no slot is offered or confirmed), otherwise [] (dashboard views)."""
    key, now = (url, str(tz)), time.time()
    with _ics_lock:
        hit = _ics_cache.get(key)
    if not (hit and now - hit["checked"] < ttl):
        try:
            r = security.safe_get(url, timeout=8, headers={"User-Agent": config.CRAWL_USER_AGENT})
            r.raise_for_status()
            hit = {"checked": now, "events": parse_ics(r.text, tz), "good_at": now, "error": None}
        except (httpx.HTTPError, ValueError) as e:
            log.warning("busy calendar unreadable (%s): %s", url[:60], e)
            prev = hit or {}
            fresh_enough = prev.get("good_at") and now - prev["good_at"] < STALE_OK_S
            hit = {"checked": now, "events": prev.get("events") if fresh_enough else None,
                   "good_at": prev.get("good_at") if fresh_enough else None, "error": str(e)[:200]}
        with _ics_lock:
            _ics_cache[key] = hit
    if hit["events"] is None:
        if strict:
            raise CalendarUnavailable(hit.get("error") or "calendar unreadable")
        return []
    return hit["events"]


def calendar_check(url, tz=timezone.utc):
    """-> (events, error message or None), reading the calendar now (for the dashboard's "test" button)."""
    with _ics_lock:
        _ics_cache.pop((url, str(tz)), None)
    try:
        return busy_from_ics(url, tz=tz, strict=True), None
    except CalendarUnavailable as e:
        return [], str(e)


class BadCalendar(ValueError):
    """The feed isn't a complete iCal calendar, or has an event we can't expand: treat it as unreadable (fail closed)."""


def _ics_lines(text):
    return re.sub(r"\r?\n[ \t]", "", text).splitlines()      # unfold continued lines


def _ics_params(parts):
    """Property parameters with upper-cased names and values, except TZID's value: zone names are case-sensitive
    on Linux ("America/New_York" exists, "AMERICA/NEW_YORK" doesn't)."""
    out = []
    for p in parts:
        k, eq, v = p.partition("=")
        k = k.strip().upper()
        out.append(f"{k}={v if k == 'TZID' else v.upper()}" if eq else k)
    return out


def parse_ics(text, tz=timezone.utc, start=None, end=None):
    """VEVENTs -> busy (start, end) pairs between start and end (default: a day ago to EXPAND_DAYS ahead). Handles
    DTSTART/DTEND/DURATION in UTC, TZID or as all-day dates (in `tz`, the business's timezone), RRULE (COUNT, UNTIL,
    INTERVAL, BYDAY…), RDATE, EXDATE and moved/cancelled single occurrences (RECURRENCE-ID). Cancelled and "free"
    (TRANSPARENT) events don't block time. Recurrences are expanded in their own timezone, so a 9am weekly meeting
    stays at 9am across clock changes. Raises BadCalendar for anything that isn't a whole calendar (a login page, an
    error page, a cut-off download) or has a repeating event we can't expand, so busy times are never lost silently."""
    start = start or datetime.now(timezone.utc) - timedelta(days=1)
    end = end or datetime.now(timezone.utc) + timedelta(days=EXPAND_DAYS)
    lines = [ln.strip() for ln in _ics_lines((text or "").lstrip("﻿"))]
    body = [ln for ln in lines if ln]
    if not body or body[0].upper() != "BEGIN:VCALENDAR" or "END:VCALENDAR" not in (ln.upper() for ln in body):
        raise BadCalendar("this isn't an iCal calendar (the address may need signing in, or the download was cut off)")
    events, ev = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            ev = {"exdates": [], "rdates": []}
        elif line == "END:VEVENT" and ev is not None:
            if ev.get("start"):
                events.append(ev)
            ev = None
        elif ev is not None and ":" in line:
            name, value = line.split(":", 1)
            key, *params = name.split(";")
            key, params = key.strip().upper(), _ics_params(params)
            if key in ("DTSTART", "DTEND", "RECURRENCE-ID"):
                ev[{"DTSTART": "start", "DTEND": "end", "RECURRENCE-ID": "recurrence_id"}[key]] = _ics_time(value, params, tz)
                if key == "DTSTART":
                    ev["all_day"] = _is_date(value, params)
            elif key == "DURATION":
                ev["duration"] = _ics_duration(value)
            elif key == "RRULE":
                ev["rrule"] = value.strip()
            elif key in ("EXDATE", "RDATE"):
                ev["exdates" if key == "EXDATE" else "rdates"] += [_ics_time(v, params, tz) for v in value.split(",") if v.strip()]
            elif key == "UID":
                ev["uid"] = value.strip()
            elif key == "STATUS":
                ev["status"] = value.strip().upper()
            elif key == "TRANSP":
                ev["transp"] = value.strip().upper()
    moved = {}                                   # uid -> starts of occurrences replaced or cancelled by their own VEVENT
    for e in events:
        if e.get("recurrence_id") and e.get("uid"):
            moved.setdefault(e["uid"], set()).add(e["recurrence_id"])
    out = []
    for e in events:
        if e.get("status") == "CANCELLED" or e.get("transp") == "TRANSPARENT":
            continue
        length = (e["end"] - e["start"]) if e.get("end") else e.get("duration") or (timedelta(days=1) if e.get("all_day") else timedelta(hours=1))
        skip = set(e["exdates"]) | (moved.get(e.get("uid"), set()) if not e.get("recurrence_id") else set())
        for s in _occurrences(e, start - length, end):
            if s not in skip:
                out.append((s.astimezone(timezone.utc), (s + length).astimezone(timezone.utc)))
    return sorted(set(out))


def _occurrences(e, start, end):
    """Start times of one VEVENT (expanded when it repeats) that fall in [start, end)."""
    first = e["start"]
    if not e.get("rrule") or e.get("recurrence_id"):
        times = [first] + e["rdates"]
    else:
        from dateutil.rrule import rrulestr
        rule = e["rrule"]
        if first.tzinfo is not None:   # dateutil wants UNTIL in UTC when DTSTART has a timezone
            rule = re.sub(r"UNTIL=(\d{8})(;|$)", r"UNTIL=\1T235959Z\2", rule)
            rule = re.sub(r"UNTIL=(\d{8}T\d{6})(;|$)", r"UNTIL=\1Z\2", rule)
        try:
            times = list(rrulestr(rule, dtstart=first).between(start, end, inc=True)) + e["rdates"]
        except (ValueError, TypeError) as err:     # blocking only the first one would show the repeats as free
            log.warning("unreadable RRULE %r: %s", e["rrule"][:80], err)
            raise BadCalendar(f"a repeating event couldn't be read ({e['rrule'][:60]})") from err
    return [t for t in times if start <= t < end]


def _is_date(value, params):
    return "VALUE=DATE" in params or bool(re.fullmatch(r"\d{8}", value.strip()))


def _ics_duration(value):
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value.strip())
    if not m:
        return None
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


def _ics_time(value, params, tz=timezone.utc):
    value = value.strip()
    if _is_date(value, params):                 # all-day: midnight where the business is
        return datetime.strptime(value[:8], "%Y%m%d").replace(tzinfo=tz)
    tzid = next((p.split("=", 1)[1].strip('"') for p in params if p.startswith("TZID=")), None)
    t = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return t.replace(tzinfo=timezone.utc)
    try:
        return t.replace(tzinfo=ZoneInfo(tzid)) if tzid else t.replace(tzinfo=tz)   # "floating" time: the business's
    except Exception:
        return t.replace(tzinfo=tz)


# ---------- bookings ----------

def book(tenant, start, customer, conversation_id=None, lead_id=None, channel=None):
    """Create a confirmed booking if the slot is still free. -> booking doc, or None if it was taken.
    Calendars filled in order: the booking goes into the first calendar free at that time (booking.resource)."""
    from pymongo.errors import DuplicateKeyError
    from app.utils import google_calendar as gc
    s, tz = settings(tenant), tenant_tz(tenant)
    end = start + timedelta(minutes=s["slot_minutes"])
    gap = timedelta(minutes=s["buffer_minutes"])
    try:   # read the calendars again (they may have changed since the times were offered)
        shared, lanes = _plan(tenant, start - timedelta(days=1), end + timedelta(days=1), ttl=20)
    except CalendarUnavailable:
        return None        # can't check the owner's calendar right now: never confirm a time we can't check
    if _clash(shared, start, end, gap):
        return None
    base = {"tenant_id": tenant["_id"], "title": s["title"],
            "start": start.astimezone(timezone.utc), "end": end.astimezone(timezone.utc),
            "customer": {k: customer.get(k) for k in ("name", "phone", "email", "postcode", "address", "job")},
            "conversation_id": conversation_id, "lead_id": lead_id, "channel": channel,
            "status": "confirmed", "created_at": db.now()}
    if lanes is None:
        choices = [(None, [c["id"] for c in gc.active(tenant)])]       # one diary: into every calendar in use
    else:
        day = start.astimezone(tz).date()
        choices = [(c["id"], [c["id"]]) for c, items in lanes
                   if not _clash(items, start, end, gap) and _day_count(items, day, tz) < s["max_per_day"]]
    doc = None
    for resource, cal_ids in choices:
        candidate = {"_id": db.new_id("b"), **base, "resource": resource, "calendar_ids": cal_ids}
        try:
            db.bookings.insert_one(candidate)
        except DuplicateKeyError:   # someone else just took this time in this calendar: try the next one
            continue
        doc = candidate
        break
    if doc and doc["calendar_ids"]:
        try:
            gc.write_booking(tenant, doc)
        except Exception as e:
            log.warning("Google Calendar create event error: %s", e)
    return doc


def cancel(tenant_id, booking_id):
    booking = db.bookings.find_one({"_id": booking_id, "tenant_id": tenant_id})
    r = db.bookings.update_one({"_id": booking_id, "tenant_id": tenant_id, "status": "confirmed"},
                               {"$set": {"status": "cancelled", "cancelled_at": db.now()}})
    if r.modified_count == 1 and booking and (booking.get("google_events") or booking.get("google_event_id")):
        from app.utils import google_calendar
        tenant = db.tenants.find_one({"_id": tenant_id})
        if tenant:
            try:
                google_calendar.delete_booking_events(tenant, booking)
            except Exception as e:
                log.warning("Google Calendar delete event error: %s", e)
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


def say_times(tenant, starts, now=None):
    """Free times as a person says them: "tomorrow at 9:30am or 11:30am, or Saturday at 8am"; further off than this
    week, with the date: "Monday 12 January at 10am". Starts with "on " where the sentence needs it."""
    tz = tenant_tz(tenant)
    today, us = (now or datetime.now(tz)).astimezone(tz).date(), (tenant.get("region") or "uk") == "us"
    days = []
    for s in starts:
        t = s.astimezone(tz)
        off = (t.date() - today).days
        day = "today" if off == 0 else "tomorrow" if off == 1 else t.strftime("%A") if 1 < off < 7 else \
            f"{t.strftime('%A')} {t.strftime('%B')} {t.day}" if us else f"{t.strftime('%A')} {t.day} {t.strftime('%B')}"
        clock = label(tenant, s).rsplit(" at ", 1)[1]
        if days and days[-1][0] == day:
            days[-1][1].append(clock)
        else:
            days.append((day, [clock]))
    if len(days) == len(starts):                         # one time each day: "Monday at 9am, Tuesday at 10am or Friday at 2pm"
        said = [f"{d} at {c[0]}" for d, c in days]
        out = ", ".join(said[:-1]) + (" or " if len(said) > 1 else "") + said[-1]
    else:
        said = [f"{d} at {', '.join(c[:-1])}{' or ' if len(c) > 1 else ''}{c[-1]}" for d, c in days]
        out = said[0] if len(said) == 1 else ", ".join(said[:-1]) + ", or " + said[-1]
    return out if out.startswith(("today", "tomorrow")) else "on " + out


def google_link(tenant, booking):
    """'Add to Google Calendar' link for one booking (or direct link to existing Google Calendar event)."""
    if booking.get("google_event_link"):
        return booking["google_event_link"]
    fmt = "%Y%m%dT%H%M%SZ"
    c = booking.get("customer") or {}
    text = f"{booking.get('title') or 'Appointment'}: {c.get('name') or 'customer'}"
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
    if re.fullmatch(r"\W*(any ?time|any( one)?|any of (them|those)|either|whichever|whenever|(i )?don'?t mind|you (choose|pick)|"
                    r"(the )?(first|earliest|soonest)( one| available)?|asap|as soon as possible)( (is|works?) (fine|ok(ay)?|good|for me))?( please)?\W*", t):
        return 0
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


# ---------- understanding a day or time the caller asks for themselves ----------

_NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "eleven": 11, "twelve": 12}
_NUMW = "|".join(_NUMWORDS)
_WEEKDAYS = {"monday": 0, "tuesday": 1, "tues": 1, "wednesday": 2, "weds": 2, "thursday": 3, "thurs": 3,
             "friday": 4, "saturday": 5, "sunday": 6}
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"


def _spoken_clock(t):
    """What a call's transcript says -> digits: 'eleven a.m.' -> '11 am', 'half past two' / 'half two' -> '2:30',
    'quarter to three' -> '2:45', 'ten thirty' -> '10:30', 'noon' -> '12pm'."""
    n = lambda w: _NUMWORDS.get(w) or (int(w) if w.isdigit() else None)
    t = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", t)
    t = re.sub(r"\b(noon|midday|lunchtime)\b", "12pm", t)
    t = re.sub(rf"\bhalf (?:past )?(\d{{1,2}}|{_NUMW})\b", lambda m: f"{n(m.group(1))}:30", t)
    t = re.sub(rf"\bquarter past (\d{{1,2}}|{_NUMW})\b", lambda m: f"{n(m.group(1))}:15", t)
    t = re.sub(rf"\bquarter to (\d{{1,2}}|{_NUMW})\b", lambda m: f"{(n(m.group(1)) - 2) % 12 + 1}:45", t)
    t = re.sub(rf"\b(\d{{1,2}}|{_NUMW})[\s-]+(fifteen|thirty|forty[\s-]?five)\b",
               lambda m: f"{n(m.group(1))}:{ {'fifteen': '15', 'thirty': '30'}.get(m.group(2), '45') }", t)
    t = re.sub(rf"\b({_NUMW})(?=\s*(?:am|pm|o'?clock)\b)", lambda m: str(n(m.group(1))), t)
    t = re.sub(rf"\b(at|around|about|after|by|for)\s+({_NUMW})\b(?!\s+(?:people|of|days?|weeks?|storeys|floors))",
               lambda m: f"{m.group(1)} {n(m.group(2))}", t)
    return t


def requested(tenant, text, now=None):
    """A day and/or time the caller asked for in their own words ("can you do Friday at 11?", "tomorrow afternoon",
    "the 27th at half two"). -> {"day": date | None, "minute": minutes after midnight | None, "part": "am" / "pm" /
    None, "start": aware datetime when both a day and a time were given}, or None when they named neither."""
    tz = tenant_tz(tenant)
    today = (now or datetime.now(timezone.utc)).astimezone(tz).date()
    t = _spoken_clock(text.lower().replace("’", "'"))
    day = None
    if re.search(r"\bday after tomorrow\b", t):
        day = today + timedelta(days=2)
    elif re.search(r"\b(tomorrow|tmrw|tmw)\b", t):
        day = today + timedelta(days=1)
    elif re.search(r"\btoday\b|\bthis (morning|afternoon|evening)\b", t):
        day = today
    else:
        wd = re.search(r"\b(" + "|".join(_WEEKDAYS) + r")\b", t)
        date_m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r"(?![a-z])", t) or \
            re.search(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", t)
        if date_m:
            groups = date_m.groups()
            num, mon = (groups[0], groups[1]) if groups[0].isdigit() else (groups[1], groups[0])
            try:
                day = today.replace(month=_MONTHS.index(mon[:3]) + 1, day=int(num))
                if day < today:
                    day = day.replace(year=today.year + 1)
            except ValueError:
                day = None
        elif re.search(r"\bthe\s+(\d{1,2})(st|nd|rd|th)\b", t):
            num = int(re.search(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", t).group(1))
            for months in range(3):          # the next date with that number: this month or the next one
                y, mo = today.year + (today.month - 1 + months) // 12, (today.month - 1 + months) % 12 + 1
                try:
                    cand = today.replace(year=y, month=mo, day=num)
                except ValueError:
                    continue
                if cand >= today:
                    day = cand
                    break
        if day is None and wd:
            ahead = (_WEEKDAYS[wd.group(1)] - today.weekday()) % 7 or 7
            if re.search(rf"\bnext (week|{wd.group(1)})\b", t) and ahead < 7 - today.weekday():
                ahead += 7                    # "Tuesday next week", "next Tuesday": not the one later this week
            day = today + timedelta(days=ahead)
    minute = None
    m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b", t)
    if m:
        hour = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
        minute = hour * 60 + int(m.group(2) or 0) if int(m.group(1)) <= 12 else None
    else:
        m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", t) or re.search(r"\b(\d{1,2})\s*o'?clock\b", t) or \
            re.search(r"\b(?:at|around|about|after|by)\s+(\d{1,2})\b(?!\s*(?:st|nd|rd|th|/|people|of|days?|weeks?))", t)
        if m:
            hour, mins = int(m.group(1)), int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else 0
            if hour <= 23 and mins <= 59:
                if 1 <= hour < 7:            # "at 2": in working hours that's the afternoon
                    hour += 12
                minute = hour * 60 + mins
    part = None
    if minute is None:
        if re.search(r"\bmorning\b", t):
            part = "am"
        elif re.search(r"\b(afternoon|evening)\b", t):
            part = "pm"
    if day is None and minute is None and part is None:
        return None
    start = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=minute) \
        if day is not None and minute is not None else None
    return {"day": day, "minute": minute, "part": part, "start": start}
