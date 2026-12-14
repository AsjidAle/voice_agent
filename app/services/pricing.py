"""The price book: what a business charges, job by job, and how the assistant finds the right line.

A line is {"id", "service", "job", "min", "max", "unit", "property", "note"}:
    service   a SERVICES key ("roof_repair"), the owner's own service name, or "" for anything else
    job       what the price is for, in the owner's words ("Replace slipped tiles")
    min, max  numbers; either may be empty ("from £1,200", "up to £500")
    unit      job | m2 | sqft | metre | foot | hour | day | item
    property  optional: what the price assumes ("semi", "bungalow")
    note      optional: "including scaffolding", "depending on materials"

Finding a line (find): the caller's words are compared with every line by meaning (the same embedding model as
the Answer Bank) plus shared words, so "repoint my chimney" finds "Chimney repointing". A specific thing the caller
names ("conservatory", "velux") must be in the line, so a conservatory roof never gets the new-roof price. When two
lines are close, the local AI picks from that short list or says none. The answer is then built from the line as
the owner wrote it (app/brain/respond.py price_book_reply): never written by the AI, never stretched to fit a unit
or a property the line isn't for.

Older profiles have only price_ranges ({service: "£80 to £150 for a typical semi"}); lines() reads those as one
line per service, and saving a price book writes price_ranges back so everything that reads it keeps working.
"""
import hashlib
import json
import re
import secrets

import numpy as np

from app.utils import embed, llm
from app.models.industry import roofing_guttering as pack
from app.models.industry.fields import SERVICES

UNITS = {"job": ("per job", ""), "m2": ("per square metre", " per square metre"), "sqft": ("per square foot", " per square foot"),
         "metre": ("per metre", " per metre"), "foot": ("per foot", " per foot"), "hour": ("per hour", " an hour"),
         "day": ("per day", " a day"), "item": ("each", " each")}
EXACT = 0.82          # meaning + shared words: at or above this, the line is the one asked about
MAYBE = 0.68          # between MAYBE and EXACT: the local AI picks from the closest few, or none
MAX_LINES = 120

_STOP = set("""a an the is are was be do does did to for of on in at my our your me i we you it its this that these those
how much what whats what's would will could can cost costs price prices pricing charge charges roughly about around
approx approximately usually typically per and or with from just get have has need want like please quote estimate
ballpark much rate rates fee fees""".split())
_UNIT_ASKED = [("m2", r"\b(per|a|each|by the)\s+(square\s+met(re|er)s?|sq\.?\s?m|m2|m²|sqm)\b|\bsquare met(re|er)\b"),
               ("sqft", r"\b(per|a|each|by the)\s+(square\s+f(oo|ee)t|sq\.?\s?ft|sqft|ft2|ft²)\b|\bsquare f(oo|ee)t\b"),
               ("metre", r"\b(per|a|each|by the)\s+(linear\s+)?met(re|er)s?\b|\blinear met(re|er)\b"),
               ("foot", r"\b(per|a|each|by the)\s+(linear\s+)?f(oo|ee)t\b|\blinear f(oo|ee)t\b"),
               ("hour", r"\b(per|an|a|each|by the)\s+hour\b|\bhourly\b"),
               ("day", r"\b(per|a|each|by the)\s+day\b|\bday rate\b|\bdaily rate\b")]
SAY_PROPERTY = {"semi": "semi", "detached": "detached house", "terrace": "terraced house", "bungalow": "bungalow", "flat": "flat",
                "commercial": "commercial property", "garage": "garage"}
# a price question about this trade at all (vs "how much is a boiler?"): a job with no price line is then a gap
TRADE = re.compile(r"\b(roof|roofs|roofing|gutter|guttering|chimney|fascia|soffit|tile|tiles|slate|slates|shingle|flashing|skylight|"
                   r"velux|downpipe|downspout|moss|leak|lead|ridge|verge|valley|conservatory|dormer|loft|felt|epdm|grp|flat roof|"
                   r"porch|carport|garage roof|bargeboard|guard|guards)\b", re.I)
PROPERTIES = {"semi": r"semi(?:[- ]detached)?", "detached": r"(?<!semi-)(?<!semi )detached", "terrace": r"terrace[d]?|end of terrace|townhouse",
              "bungalow": r"bungalow|ranch", "flat": r"flat(?! roof)|apartment|condo", "commercial": r"commercial|shop|office|warehouse",
              "garage": r"garage"}


# ---------- reading and saving ----------

def _num(s):
    if s in (None, ""):
        return None
    try:
        v = float(str(s).replace(",", "").replace("£", "").replace("$", "").strip())
    except ValueError:
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return v                                        # "nan", "1e999": clean() refuses them by name
    return int(v) if v == int(v) else v


def _legacy(svc, text):
    """'£6,000 to £12,000 for a semi, depending on materials' -> a line."""
    t = str(text or "")
    nums = [_num(n) * (1000 if k else 1) for n, k in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s?(k\b)?", t, re.I) if _num(n) is not None]
    lo = hi = None
    if re.match(r"\s*up to", t, re.I) and nums:
        hi = nums[0]
    elif re.match(r"\s*from", t, re.I) and nums:
        lo = nums[0]
    elif nums:
        lo, hi = min(nums[:2]), max(nums[:2])
    prop = property_asked(t) or ""          # only for telling a semi's price from a bungalow's; said as written
    label = SERVICES[svc][0] if svc in SERVICES else svc
    return {"id": f"r_{svc}", "service": svc, "job": label, "min": lo, "max": hi, "unit": "job", "property": prop, "note": "",
            "text": t}


def lines(fields):
    """-> the business's price lines (the price book, else one line per older price range)."""
    book = _val(fields, "price_book")
    if isinstance(book, list) and book:
        return [l for l in book if isinstance(l, dict) and (l.get("job") or "").strip()]
    ranges = _val(fields, "price_ranges") or {}
    return [_legacy(svc, txt) for svc, txt in ranges.items() if str(txt or "").strip()] if isinstance(ranges, dict) else []


def _val(fields, key):
    v = fields.get(key)
    if isinstance(v, dict) and "value" in v and ("origin" in v or "confidence" in v):
        v = v["value"]
    return v


MAX_PRICE = 10_000_000      # no job costs more; a slip of the keyboard ("1e12") is refused, not quoted to customers


def clean(book):
    """Owner input -> stored lines. Raises ValueError with a plain reason."""
    if not isinstance(book, list):
        raise ValueError("Send the price book as a list of lines")
    out = []
    for raw in book[:MAX_LINES]:
        if not isinstance(raw, dict):
            continue
        job = re.sub(r"\s+", " ", str(raw.get("job") or "")).strip()[:120]
        lo, hi = _num(raw.get("min")), _num(raw.get("max"))
        if not job and lo is None and hi is None:
            continue                                     # an empty row
        if not job:
            raise ValueError("Every price needs a description of the job")
        if lo is None and hi is None:
            raise ValueError(f"“{job}” needs a price")
        for v in (lo, hi):
            if v is not None and not (0 <= v <= MAX_PRICE):   # (also inf and nan: no comparison with them is true)
                raise ValueError(f"“{job}”: a price can't be negative" if v < 0 else f"“{job}”: that price doesn't look right")
        if lo is not None and hi is not None and lo > hi:
            lo, hi = hi, lo
        unit = raw.get("unit") if raw.get("unit") in UNITS else "job"
        lid = str(raw.get("id") or "")
        out.append({"id": lid if re.fullmatch(r"[a-z0-9_]{3,24}", lid) else "p_" + secrets.token_hex(4),
                    "service": str(raw.get("service") or "")[:60], "job": job, "min": lo, "max": hi, "unit": unit,
                    "property": re.sub(r"\s+", " ", str(raw.get("property") or "")).strip()[:40],
                    "note": re.sub(r"\s+", " ", str(raw.get("note") or "")).strip().rstrip(".")[:120]})
    return out or None


def ranges_from(book, region):
    """The older {service: text} map, from the first per-job line of each service (for what still reads it)."""
    out = {}
    for l in book or []:
        svc = l.get("service")
        if svc and svc not in out and l.get("unit", "job") == "job":
            key = svc if svc in SERVICES else pack.custom_key(svc)
            out[key] = price_text(l, region) + (f" for a {l['property']}" if l.get("property") else "")
    return out


# ---------- saying a price ----------

def _money(v, region):
    cur = "$" if region == "us" else "£"
    return f"{cur}{v:,.0f}" if float(v) == int(v) else f"{cur}{v:,.2f}"


def price_text(line, region):
    """'£80 to £150', 'from £1,200', 'up to £500' (an older one-per-service range keeps all its own words)."""
    if legacy(line):
        return line["text"].strip().rstrip(".")
    lo, hi = line.get("min"), line.get("max")
    if lo is not None and hi is not None:
        return _money(lo, region) if lo == hi else f"{_money(lo, region)} to {_money(hi, region)}"
    if lo is not None:
        return f"from {_money(lo, region)}"
    return f"up to {_money(hi, region)}"


def legacy(line):
    return bool(line.get("text")) and str(line.get("id", "")).startswith("r_")


def for_property(line):
    return f" for a {line['property']}" if line.get("property") and not legacy(line) else ""


def per(line):
    return UNITS.get(line.get("unit") or "job", UNITS["job"])[1]


def note_of(line):
    """The owner's note for a line, unless it only repeats the unit ("Per square metre" on a per square metre
    price, which read "per square metre, per square metre")."""
    note = (line.get("note") or "").strip()
    said = re.sub(r"[^a-z0-9 ]+", "", note.lower().replace("meter", "metre").replace("m²", "m2")).strip()
    said = re.sub(r"^(priced |price |charged |is |its )+", "", said)
    unit = line.get("unit") or "job"
    same = {UNITS.get(unit, UNITS["job"])[0], f"per {unit}", unit,
            {"m2": "per sq m", "sqft": "per sq ft"}.get(unit, "")}
    return "" if said in same else note


def unit_asked(text):
    for unit, pat in _UNIT_ASKED:
        if re.search(pat, text, re.I):
            return unit
    return None


def property_asked(text):
    for key, pat in PROPERTIES.items():
        if re.search(r"\b(" + pat + r")\b", text, re.I):
            return key
    return None


def property_of(line):
    p = line.get("property") or ""
    return property_asked(p) or (p.lower() or None)


# ---------- finding the line ----------

_cache = {}


def _doc(line):
    """What a line is about, for matching: the job, its service, the property and the note."""
    svc = line.get("service") or ""
    label = SERVICES[svc][0] if svc in SERVICES else svc
    return ". ".join(x for x in (line.get("job"), label, line.get("property"), line.get("note")) if x)


def _vectors(tenant_id, book):
    docs = [_doc(l) for l in book]
    key = hashlib.sha1(json.dumps(docs).encode()).hexdigest()
    hit = _cache.get(tenant_id)
    if hit and hit[0] == key:
        return hit[1]
    vecs = embed.embed(docs)
    _cache[tenant_id] = (key, vecs)
    return vecs


def _words(text):
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in _STOP or len(w) < 3:
            continue
        out.add(re.sub(r"(ing|ings|es|s|ed)$", "", w) if len(w) > 5 else w.rstrip("s"))
    return out


def find(tenant_id, book, text, qvec, service=None, ask_ai=True):
    """-> (line, score) for the line the caller means, or (None, best score). service: the trade service the
    question names (a line for a different service never wins)."""
    if not book:
        return None, 0.0
    vecs = _vectors(tenant_id, book)
    sims = vecs @ np.asarray(qvec, dtype=np.float32)
    asked, terms = _words(text), pack.key_terms(text)
    scored = []
    for i, l in enumerate(book):
        doc = _doc(l)
        if terms and not pack.covers({"answer": doc}, terms):
            continue                                     # "conservatory roof" is not "new roof"
        lsvc = l.get("service") or ""
        mine = _words(l.get("job") or "")
        share = len(asked & mine) / max(1, len(mine)) if mine else 0.0
        # the service the question names is a hint, not a rule ("leaking gutter joint" reads as a roof repair)
        fit = 0.05 if service and lsvc == service else -0.10 if service and lsvc in SERVICES else 0.0
        score = float(sims[i]) + 0.12 * share + fit
        scored.append((score, i))
    if not scored:
        return None, 0.0
    scored.sort(reverse=True)
    best, i = scored[0]
    twins = {id(l) for l in same_job(book, book[i])}       # "New roof" for a semi / a bungalow: one job, not a doubt
    scored = [scored[0]] + [x for x in scored[1:] if id(book[x[1]]) not in twins]
    close = [j for s, j in scored[:4] if s >= MAYBE]
    if best >= EXACT and (len(scored) < 2 or best - scored[1][0] >= 0.03 or len(close) < 2):
        return book[i], best
    if service:   # the question names a service and the book has just one job for it ("New roof"): that's the one
        jobs = {_job_key(l) for l in book if l.get("service") == service}
        mine = [(s, j) for s, j in scored if book[j].get("service") == service]
        if len(jobs) == 1 and mine and mine[0][0] >= MAYBE:
            return book[mine[0][1]], mine[0][0]
    if best >= MAYBE and ask_ai and llm.available():
        pick = _ai_pick(text, [book[j] for j in close] or [book[i]])
        if pick:
            return pick, best
    elif best >= EXACT:                                  # no AI to settle it: the closest clear match
        return book[i], best
    if service:   # an older one-per-service range covers the whole service ("fix a leak" -> roof repairs), as it always did
        old = next((l for l in book if legacy(l) and l.get("service") == service), None)
        if old:
            return old, best
    return None, best


def _ai_pick(text, options):
    menu = "\n".join(f"{n}. {_doc(l)}" for n, l in enumerate(options, 1))
    try:
        out = llm.chat([{"role": "system", "content":
                         "A customer asks a roofing business about a price. Pick the ONE numbered price line that is for the "
                         "same job the customer asks about. If none is for that job, answer 0. Reply with the number only. /no_think"},
                        {"role": "user", "content": f"Customer: {text[:300]}\n\nPrice lines:\n{menu}"}],
                       max_tokens=8, temperature=0, timeout=5)
    except llm.LLMUnavailable:
        return None
    m = re.search(r"\d+", re.sub(r"<think>.*?</think>", "", out, flags=re.S))
    n = int(m.group()) if m else 0
    return options[n - 1] if 1 <= n <= len(options) else None


def _job_key(line):
    return (line.get("service"), re.sub(r"\W+", " ", (line.get("job") or "").lower()).strip(), line.get("unit"))


def same_job(book, line):
    """Lines for the same job that differ only by property ("New roof" for a semi and for a bungalow)."""
    return [l for l in book if _job_key(l) == _job_key(line)]


def gap_job(question):
    """'How much to repoint my chimney?' -> 'Repoint chimney': a starting description for a new price line."""
    t = re.sub(r"\b(how much (is|are|does|do|would|will|for|to|it|it'?ll)?( it)?( cost)?( to| for)?|what('?s| is| would| does)?( the| your)?"
               r" (cost|price|charge|rate)( of| for| to)?|(roughly|approximately|about|ballpark|please|do you charge( for)?|"
               r"can you tell me|i'?d like to know))\b", " ", question, flags=re.I)
    t = re.sub(r"\b(my|our|the|a|an|your)\b", " ", t, flags=re.I)
    t = re.sub(r"[?!.]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,")
    return (t[:1].upper() + t[1:])[:80] if t else ""
