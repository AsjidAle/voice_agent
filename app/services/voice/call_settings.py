"""Platform-wide call settings (Platform admin -> Voice calls).

- When the caller goes quiet: after `first_s` seconds of silence the assistant checks in ("Are you still there?"),
  up to `checks` times, `between_s` apart, then says the goodbye line and ends the call. Any sound from the caller
  starts the count again. Browser and phone calls alike (app/voice/call.py watchdog).
- Pronunciations: words the voice says wrongly ("SaaS" read as "saa-s") and how to say them instead ("sass"). Only the
  spoken audio changes; the words shown on screen and saved in the transcript stay as written. A word in capitals
  ("IT", "CRM") only matches in capitals, so "it" is never read as "I T"; any other word matches in any case.

Read on every sentence spoken, so the settings are kept in memory for CACHE_S (a change reaches every call within that).
"""
import re
import threading
import time

from app.models import db

COLLECTION = "voice_call_settings"
CACHE_S = 15

PROMPTS = ["Are you still there?",
           "I'm sorry, I can't hear anything. If you're still there, please say something.",
           "Hello? I'm still here whenever you're ready."]
GOODBYE = ("I haven't heard anything for a little while, so I'll end the call here. "
           "Thank you for calling, and please call back any time. Goodbye.")
PRONUNCIATIONS = [{"word": "SaaS", "say": "sass"}, {"word": "PaaS", "say": "pass"}, {"word": "IaaS", "say": "eye-as"},
                  {"word": "B2B", "say": "B to B"}, {"word": "B2C", "say": "B to C"},
                  {"word": "24/7", "say": "twenty-four seven"}, {"word": "e.g.", "say": "for example"},
                  {"word": "i.e.", "say": "that is"}]
DEFAULTS = {"silence_first_s": 10, "silence_between_s": 10, "silence_checks": 2, "silence_prompts": PROMPTS[:2],
            "silence_goodbye": GOODBYE, "pronunciations": PRONUNCIATIONS}
LIMITS = {"silence_first_s": (5, 120), "silence_between_s": (5, 60), "silence_checks": (1, 5)}
MAX_PRONUNCIATIONS = 300

_MONTHS = {
    "jan": "January", "feb": "February", "mar": "March", "apr": "April",
    "jun": "June", "jul": "July", "aug": "August", "sep": "September",
    "sept": "September", "oct": "October", "nov": "November", "dec": "December",
}
_DAYS = {
    "mon": "Monday", "tue": "Tuesday", "tues": "Tuesday", "wed": "Wednesday",
    "thu": "Thursday", "thur": "Thursday", "thurs": "Thursday",
    "fri": "Friday", "sat": "Saturday", "sun": "Sunday",
}
_M_PAT = "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec"
_M_FULL = "January|February|March|April|May|June|July|August|September|October|November|December"
_D_PAT = "Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri|Sat|Sun"
_DAY_NUM = r"(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"

_MONTH_DAY = re.compile(rf"\b({_M_PAT})\.?(?=\s+{_DAY_NUM}\b)", re.I)
_DAY_MONTH = re.compile(rf"\b({_DAY_NUM})\s+({_M_PAT})\.?\b", re.I)
_MONTH_YEAR = re.compile(rf"\b({_M_PAT})\.?(?=\s*,?\s*(?:19|20)\d{{2}}\b)", re.I)
_DAY_RANGE = re.compile(rf"\b({_D_PAT})\s*[-–]\s*({_D_PAT})\b", re.I)
_DAY_BEFORE_MONTH_OR_TIME = re.compile(
    rf"\b({_D_PAT})\.?(?=,?\s+(?:{_M_FULL}|\d{{1,2}}(?::\d{{2}})?\s*(?:am|pm))\b)", re.I
)
_DAY_TITLE_BEFORE_NUM = re.compile(rf"\b({_D_PAT})\.?(?=,?\s+{_DAY_NUM}\b)")
_TIME_RANGE = re.compile(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\s*[-–]\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", re.I)

_cache = {"at": 0.0, "s": None, "rules": []}
_lock = threading.Lock()


def _clean(v, n):
    return " ".join(str(v or "").split())[:n]


def _load():
    doc = db.db[COLLECTION].find_one({"_id": "settings"}) or {}
    return {**DEFAULTS, **{k: v for k, v in doc.items() if k in DEFAULTS}}


def _rules(prons):
    """[(compiled pattern, replacement)], longest words first so "FAQs" wins over "FAQ"."""
    out = []
    for p in sorted(prons, key=lambda p: -len(p["word"])):
        w = p["word"]
        flags = 0 if (w.upper() == w and any(c.isalpha() for c in w)) else re.I
        out.append((re.compile(r"(?<![\w])" + re.escape(w) + r"(?![\w])", flags), p["say"]))
    return out


def settings(fresh=False):
    with _lock:
        if fresh or _cache["s"] is None or time.monotonic() - _cache["at"] > CACHE_S:
            try:
                s = _load()
            except Exception:       # noqa: BLE001 - a database blip mustn't stop a call: last known, else defaults
                s = _cache["s"] or dict(DEFAULTS)
            _cache.update(at=time.monotonic(), s=s, rules=_rules(s["pronunciations"]))
        return _cache["s"]


def save_settings(new, by=None):
    s = dict(_load())
    for k, v in (new or {}).items():
        if k in LIMITS:
            lo, hi = LIMITS[k]
            try:
                s[k] = max(lo, min(int(v), hi))
            except (TypeError, ValueError):
                pass
        elif k == "silence_prompts":
            lines = [_clean(x, 200) for x in (v or [])][:5]
            s[k] = [x for x in lines if x] or PROMPTS[:2]
        elif k == "silence_goodbye":
            s[k] = _clean(v, 300) or GOODBYE
        elif k == "pronunciations":
            seen, rows = set(), []
            for p in (v or [])[:MAX_PRONUNCIATIONS]:
                w, say = _clean((p or {}).get("word"), 40), _clean((p or {}).get("say"), 80)
                if w and say and w.lower() != say.lower() and w.lower() not in seen:
                    seen.add(w.lower())
                    rows.append({"word": w, "say": say})
            s[k] = rows
    db.db[COLLECTION].replace_one({"_id": "settings"}, {"_id": "settings", **s, "updated_at": db.now(), "updated_by": by},
                                  upsert=True)
    return settings(fresh=True)


def silence():
    """-> {"first_s", "between_s", "checks", "prompts", "goodbye"} for the call watchdog."""
    s = settings()
    return {"first_s": s["silence_first_s"], "between_s": s["silence_between_s"], "checks": s["silence_checks"],
            "prompts": s["silence_prompts"] or PROMPTS[:2], "goodbye": s["silence_goodbye"] or GOODBYE}


def _expand_dates(text):
    """Expand abbreviated dates, weekdays, and time ranges for speech ("Mon Dec 14" -> "Monday December 14")."""
    text = _MONTH_DAY.sub(lambda m: _MONTHS[m.group(1).lower()], text)
    text = _DAY_MONTH.sub(lambda m: f"{m.group(1)} {_MONTHS[m.group(2).lower()]}", text)
    text = _MONTH_YEAR.sub(lambda m: _MONTHS[m.group(1).lower()], text)
    text = _DAY_RANGE.sub(lambda m: f"{_DAYS[m.group(1).lower()]} to {_DAYS[m.group(2).lower()]}", text)
    text = _DAY_BEFORE_MONTH_OR_TIME.sub(lambda m: _DAYS[m.group(1).lower()], text)
    text = _DAY_TITLE_BEFORE_NUM.sub(lambda m: _DAYS[m.group(1).lower()], text)
    return _TIME_RANGE.sub(lambda m: f"{m.group(1)} to {m.group(2)}", text)


_MONEY = re.compile(r"([$£€])\s?(\d[\d,]*)(?:\.(\d{2}))?(?!\d)(?:\s?(k|million|m|billion|bn)\b)?", re.I)
_UNITS = {"$": ("dollar", "cent"), "£": ("pound", "p"), "€": ("euro", "cent")}
_BIG = {"k": "thousand", "m": "million", "bn": "billion"}


def _say_money(text):
    """"$397 a month" -> "397 dollars a month", "£1.50" -> "1 pound 50": the voice reads a sign before a number out
    loud, as "dollar three hundred and ninety-seven"."""
    def say(m):
        sign, whole, pence, big = m.groups()
        unit, small = _UNITS[sign]
        n = int(whole.replace(",", "") or 0)
        if big:
            return f"{whole}{'.' + pence if pence else ''} {_BIG.get(big.lower(), big.lower())} {unit}s"
        if pence and int(pence) and not n:
            return f"{int(pence)} {'pence' if small == 'p' else small + 's'}"
        return f"{n} {unit}{'' if n == 1 else 's'}" + (f" {int(pence):02d}" if pence and int(pence) else "")
    return _MONEY.sub(say, text)


def say_words(text):
    """The text as the voice should say it: "We're a SaaS company" -> "We're a sass company"."""
    if not text:
        return text
    settings()
    for pat, rep in _cache["rules"]:
        text = pat.sub(lambda m, r=rep: r, text)     # as written: a backslash in it is just a backslash
    return _say_money(_expand_dates(text))


def admin_view():
    return {
        "settings": settings(fresh=True),
        "defaults": DEFAULTS,
        "limits": LIMITS,
        "max_pronunciations": MAX_PRONUNCIATIONS,
    }


def update_admin(body, user):
    from app.utils.common import audit

    saved = save_settings(body, by=user.get("email"))
    audit(
        user,
        "voice_calls.settings",
        f"{saved['silence_checks']} check-ins, {len(saved['pronunciations'])} pronunciations",
    )
    return admin_view()


def preview_spoken(body):
    cleaned = " ".join(str((body or {}).get("text") or "").split())[:500]
    return {"spoken": say_words(cleaned)}

