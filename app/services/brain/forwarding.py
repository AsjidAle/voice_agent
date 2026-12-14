"""Call-forwarding decisions from the tenant's rules (or the industry default) and office hours."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from app.models import db
from app.services import transfers
from app.models.industry import roofing_guttering as pack
from app.services.brain.bank import profile_fields

_LONG = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_DEFAULT_HOURS = {d: [(9 * 60, 17 * 60)] for d in range(5)}
_DAY_RE = r"(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*"
_TIME_RE = r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?"


def _minutes(h, m, ap, default_pm=False):
    h, m = int(h), int(m or 0)
    if ap:
        h = h % 12 + (12 if ap.lower() == "pm" else 0)
    elif default_pm and h < 12:
        h += 12
    return h * 60 + m


def parse_hours(text):
    """'Mon–Fri 8am–5pm, Sat 9am–1pm' -> {weekday: [(start_min, end_min)]}, or None if unparseable."""
    if not text or not isinstance(text, str):
        return None
    t = text.lower().replace("–", "-").replace("—", "-").replace(" to ", "-").replace("midnight", "24:00")
    if re.search(r"24\s*/\s*7|24 hours", t):
        return {d: [(0, 24 * 60)] for d in range(7)}
    out, span = {}, None
    for seg in re.split(r"[,;\n]|\band\b", t):
        days = re.findall(_DAY_RE, seg)
        tm = re.search(_TIME_RE + r"\s*-\s*" + _TIME_RE, seg)
        if not tm or not (days or span or re.search(r"every ?day|daily|7 days|seven days", seg)):
            continue
        start = _minutes(tm.group(1), tm.group(2), tm.group(3))
        end = _minutes(tm.group(4), tm.group(5), tm.group(6), default_pm=not tm.group(6))
        if end <= start:
            continue
        if re.search(r"every ?day|daily|7 days|seven days", seg):
            span = range(7)
        elif days:   # "Mon-Fri 8am-12pm and 1pm-5pm": a range without days belongs to the days before it
            idx = [_DAYS.index(d[:3]) for d in days]
            span = range(idx[0], idx[1] + 1) if re.search(_DAY_RE + r"\s*-\s*" + _DAY_RE, seg) and len(idx) >= 2 else idx
        for d in span:
            out.setdefault(d, []).append((start, end))
    return {d: sorted(r) for d, r in out.items()} or None


_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _clock(m):
    if m >= 24 * 60:
        return "midnight"
    h, mm = divmod(m, 60)
    return f"{h % 12 or 12}{':%02d' % mm if mm else ''}{'am' if h < 12 else 'pm'}"


def format_hours(hours):
    """{weekday: [(start, end)]} -> 'Mon–Fri 8am–12pm and 1pm–5pm, Sat 9am–1pm' (what the assistant says; parse_hours
    reads it back). Days with the same hours in a row are grouped; closed days are left out."""
    key = lambda d: tuple(sorted((hours or {}).get(d) or []))
    if all(key(d) == ((0, 24 * 60),) for d in range(7)):
        return "24/7"
    parts, d = [], 0
    while d < 7:
        k, end = key(d), d
        while end + 1 < 7 and key(end + 1) == k:
            end += 1
        if k:
            days = "Every day" if (d, end) == (0, 6) else _SHORT[d] if end == d else f"{_SHORT[d]}–{_SHORT[end]}"
            parts.append(days + " " + " and ".join(f"{_clock(a)}–{_clock(b)}" for a, b in k))
        d = end + 1
    return ", ".join(parts)


def tenant_tz(tenant):
    return ZoneInfo(tenant.get("timezone") or pack.DEFAULT_TZ.get(tenant.get("region") or "uk", "Europe/London"))


def in_office_hours(tenant, fields, at=None):
    hours = parse_hours(fields.get("office_hours")) or _DEFAULT_HOURS
    local = (at or datetime.now(tenant_tz(tenant))).astimezone(tenant_tz(tenant))
    mins = local.hour * 60 + local.minute
    return any(s <= mins < e for s, e in hours.get(local.weekday(), []))


def callback_promise(tenant, fields=None, flow=None, at=None):
    """When the team will call back, as the assistant says it: "within the hour" in office hours, else when they
    next open ("first thing tomorrow, from 8am", "on Monday from 9am"). The business's own wording wins."""
    flow = flow or {}
    if (flow.get("callback_promise") or "").strip():
        return flow["callback_promise"].strip().rstrip(".")
    fields = fields if fields is not None else profile_fields(tenant["_id"])
    hours = parse_hours(fields.get("office_hours")) or _DEFAULT_HOURS
    tz = tenant_tz(tenant)
    now = (at or datetime.now(tz)).astimezone(tz)
    mins, day = now.hour * 60 + now.minute, now.weekday()
    within = max(15, int(flow.get("callback_within_minutes") or 60))
    for s, e in hours.get(day, []):
        if s <= mins < e:
            if mins + within <= e:
                return "within the hour" if within == 60 else f"within {within // 60} hours" if within % 60 == 0 \
                    else f"within {within} minutes"
            if e - mins >= 15:
                return f"before {_clock(e)} today"
    for ahead in range(0, 8):                     # the next time they open
        d = (day + ahead) % 7
        for s, _e in sorted(hours.get(d, [])):
            if ahead == 0 and s <= mins:
                continue
            if ahead == 0:
                return f"later today, from {_clock(s)}"
            if ahead == 1:
                return f"first thing tomorrow, from {_clock(s)}" if s < 12 * 60 else f"tomorrow from {_clock(s)}"
            return f"on {_LONG[d]} from {_clock(s)}"
    return "as soon as they can"


def _number(rules, fields, to):
    num = (rules.get("numbers") or {}).get(to or "")
    if num:
        return num
    if to == "on_call":
        return fields.get("on_call_phone") or fields.get("phone")
    return fields.get("phone")


def decide(tenant, intent, conversation, at=None, fields=None):
    """-> {"decision": "forward"|"message"|"none", "to": number|None, "reason": str}."""
    rules = tenant.get("forwarding") or pack.FORWARDING_DEFAULT
    fields = fields if fields is not None else profile_fields(tenant["_id"])
    hours = in_office_hours(tenant, fields, at)
    human_requests = ((conversation or {}).get("state") or {}).get("human_requests", 0)
    for rule in rules.get("rules") or []:
        if rule.get("enabled", True) is False:
            continue
        if intent not in rule.get("intents", []) and "*" not in rule.get("intents", []):
            continue
        when = rule.get("when", "any")
        if (when == "office_hours" and not hours) or (when == "after_hours" and hours):
            continue
        if human_requests < rule.get("min_human_requests", 0):
            continue
        if rule.get("action") == "forward":
            # an AI-only receptionist (app/transfers.py): a call is never put through, the team calls back (a chat
            # still gets its hand-over to a person in the chat, which is human_handover, not a transfer)
            off = transfers.why_not(tenant) if (conversation or {}).get("channel") != "chat" else None
            if off:
                return {"decision": "message", "to": None, "reason": f"{rule.get('reason', '')} ({off}: call back)"}
            to = _number(rules, fields, rule.get("to"))
            if not to:
                return {"decision": "message", "to": None, "reason": rule.get("reason", "") + " (no number set)"}
            return {"decision": "forward", "to": to, "reason": rule.get("reason", "")}
        return {"decision": rule.get("action", "message"), "to": None, "reason": rule.get("reason", "")}
    return {"decision": "none", "to": None, "reason": "No rule matched"}


def record(tenant, conversation, intent, result, dry_run=False):
    if dry_run:
        return
    db.forward_events.insert_one({"_id": db.new_id("fw"), "tenant_id": tenant["_id"],
                                  "conversation_id": (conversation or {}).get("_id"), "intent": intent,
                                  "decision": result["decision"], "to": result["to"],
                                  "reason": result["reason"], "at": db.now()})
