"""Places and postcodes worldwide: what the service-area check, the dashboard's place picker and the
assistant's "Do you cover…?" answers use to know where somewhere actually is.

Data: MongoDB collections geo_places (~225k towns and cities, every country, with their other names) and
geo_postcodes (~1.8M postcodes in ~120 countries), loaded by scripts/import_geo.py from GeoNames (CC BY 4.0).
Everything is a local query (a few ms), so the assistant answers as fast as before. Without the data loaded,
every function returns None / [] and the old text matching carries on.

The owner's area entries stay plain strings, written by the place picker so each one resolves to one place:
    a town  "Salem, MA" · "Otley, West Yorkshire" · "Lyon, Auvergne-Rhone-Alpes"
    a postcode or prefix  "01970" · "019" · "LS6" · "LS" · "75008" · "H2X"
    a county / region  "Essex County, MA" · "West Yorkshire"
Older free-text entries still resolve (the base picks the nearest place of that name). Entries that aren't
places ("Michael Murray") resolve to nothing: the dashboard flags them instead of the assistant guessing.
"""
import math
import re
import unicodedata
from functools import lru_cache

from . import db

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "PR": "Puerto Rico"}
_STATE_WORDS = {**{v.lower(): k for k, v in US_STATES.items()}, **{k.lower(): k for k in US_STATES},
                "mass": "MA", "penn": "PA", "calif": "CA", "cali": "CA", "conn": "CT", "mich": "MI", "minn": "MN",
                "wis": "WI", "wisc": "WI", "tenn": "TN", "fla": "FL", "ariz": "AZ", "colo": "CO", "okla": "OK", "jersey": "NJ"}
# state codes that are also everyday words: a state only when written in capitals
_AMBIGUOUS_CODES = {"in", "or", "me", "hi", "oh", "ok", "la", "pa", "ma", "de", "co", "id", "al", "ga", "mo", "ne", "wa", "ky", "mass", "conn"}
REGION_CC = {"us": "US", "uk": "GB"}       # tenants' region -> the country to look in first

# everyday words that are also somewhere's name: never read as a place on their own
_COMMON = set("""
a i the and or of in on at to for from by with my our your his her its their me we you he she it they this that
there here near nearby just only also very really good great nice fine yes no not okay ok hello hi hey thanks thank
please sorry help home house roof roofing roofer gutter gutters repair repairs quote price cost leak leaks storm
area areas town city county state street road lane avenue drive close way side north south east west central
upper lower new old little big long short high low middle centre center mount port fort lake beach bay park
hope bath reading mission commerce energy eureka liberty independence friendship unity paradise story nothing
truth peace victory justice harmony welcome success progress plenty why how what when where who which
today tomorrow monday tuesday wednesday thursday friday saturday sunday morning evening night day week month year
cover covered service work working come coming travel go going live living based out about around can do does
could would will shall may might must have has had be is are was were am get got make made take call calls
summer winter spring autumn fall christmas easter june july august march april one two three four five six
seven eight nine ten hundred thousand zip postcode code number name phone email address
""".split())
_TIDY_A2 = re.compile(r"^(?:city and borough of|city and county of|city of|metropolitan borough of|royal borough of|"
                      r"london borough of|borough of|district of|county of|county borough of|county)\s+", re.I)


def norm(s):
    """Lower case, no accents, any script: 'São Paulo' -> 'sao paulo', 'St. Albans' -> 'st albans'."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("utf-8").decode("utf-8")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower().replace("&", " and ")
    s = re.sub(r"[\W_]+", " ", s).strip()
    return re.sub(r"^saint ", "st ", s)


def area_key(s):
    """A county / region name for matching: 'City and Borough of Leeds' -> 'leeds', 'Essex County' -> 'essex'."""
    return re.sub(r" (county|parish|borough)$", "", norm(_TIDY_A2.sub("", str(s or "").strip())))


def norm_code(code):
    return re.sub(r"[\s\-]+", "", str(code or "")).upper()


def miles_between(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(min(1.0, h)))


def to_miles(n, unit):
    return float(n) * (0.621371 if str(unit or "").lower().startswith("k") else 1.0)


_READY = {"at": 0.0, "ok": False}


def available():
    """Is the place data loaded? Checked at most once a minute."""
    import time
    if time.time() - _READY["at"] > 60:
        try:
            _READY["ok"] = db.db.geo_places.estimated_document_count() > 1000
        except Exception:
            _READY["ok"] = False
        _READY["at"] = time.time()
    return _READY["ok"]


# ---------- shapes ----------

def _a2(d):
    a2 = _TIDY_A2.sub("", d.get("a2") or "").strip()
    return a2


def _sub(d):
    """The part after the comma in a label: the US state code, else the county (UK: from the postcode data, so
    'Otley, West Yorkshire' not 'Otley, Leeds'), else the district, else the region."""
    if d.get("cc") == "US" and d.get("a1c"):
        return d["a1c"]
    if d.get("cty") and norm(d["cty"]) != norm(d.get("name") or ""):
        return d["cty"]
    a2 = _a2(d)
    if a2 and norm(a2) != norm(d.get("name") or (d.get("places") or [""])[0]):
        return a2
    return d.get("a1") or ""


def _town(d, home=None):
    lon, lat = d["loc"]["coordinates"]
    sub = _sub(d)
    label = d["name"] + (f", {sub}" if sub else "") + (f" ({d['cc']})" if home and d["cc"] != home else "")
    return {"kind": "town", "label": label, "name": d["name"], "cc": d["cc"], "region": d.get("a1") or "",
            "county": _a2(d), "state": d.get("a1c") or "", "lat": lat, "lon": lon, "pop": d.get("pop") or 0, "id": d["_id"],
            "alt": d.get("alt") or []}


def _postcode(d, home=None, label=None):
    lon, lat = d["loc"]["coordinates"]
    town = (d.get("places") or [""])[0]
    sub = d.get("a1c") or _a2(d) or d.get("a1") or ""
    return {"kind": "postcode", "label": label or d["code"], "code": d["cn"], "name": town,
            "town": town + (f", {sub}" if sub and norm(sub) != norm(town) else ""), "places": d.get("places") or [],
            "cc": d["cc"], "region": d.get("a1") or "", "county": _a2(d), "state": d.get("a1c") or "",
            "lat": lat, "lon": lon, "id": d["_id"]}


def _prefix(cc, cn):
    """A postcode prefix that covers many codes ('019', 'LS', 'H2', '75') -> its centre, or None."""
    rx = {"$regex": "^" + re.escape(cn) + (r"\d" if cc == "GB" and cn.isalpha() else "")}
    pts = list(db.db.geo_postcodes.find({"cc": cc, "cn": rx}, {"loc": 1, "places": 1, "a1": 1, "a1c": 1}).limit(400))
    if not pts or (len(pts) == 1 and pts[0].get("cn") == cn):
        return None
    lat = sum(p["loc"]["coordinates"][1] for p in pts) / len(pts)
    lon = sum(p["loc"]["coordinates"][0] for p in pts) / len(pts)
    where = sorted({p.get("a1c") or p.get("a1") or "" for p in pts} - {""})
    return {"kind": "prefix", "label": cn, "code": cn, "name": f"{'ZIP codes' if cc == 'US' else 'Postcodes'} starting {cn}",
            "town": " / ".join(where[:3]), "cc": cc, "region": where[0] if len(where) == 1 else "", "county": "",
            "state": "", "lat": lat, "lon": lon, "count": len(pts), "id": f"{cc}:{cn}*"}


def _area(cc, name, state=None, near=None):
    """A county or region ('Essex County', 'West Yorkshire', 'Bavaria') -> its centre, or None. `state` picks
    between same-named US counties (Essex County in MA, NJ, NY, VT, VA)."""
    key = area_key(name)
    if not key or len(key) < 3:
        return None
    q = {"cc": cc} if cc else {}
    if state:
        q.update(cc="US", a1c=state)
    for field in ("a2", "a1"):
        docs = list(db.db.geo_places.find({**q, field + "n": key}, {"loc": 1, "a1": 1, "a1c": 1, "a2": 1, "cc": 1}).limit(600))
        if docs:      # same-named areas in different states / countries: the one nearest the base, else the biggest
            groups = {}
            for d in docs:
                groups.setdefault((d["cc"], d.get("a1c") or d.get("a1") if field == "a2" else ""), []).append(d)
            def centre(ds):
                return (sum(d["loc"]["coordinates"][1] for d in ds) / len(ds), sum(d["loc"]["coordinates"][0] for d in ds) / len(ds))
            docs = min(groups.values(), key=lambda ds: miles_between(near, centre(ds))) if near else max(groups.values(), key=len)
            lat, lon = centre(docs)
            d0 = docs[0]
            real = _TIDY_A2.sub("", d0.get(field) or "")
            if d0["cc"] == "US" and field == "a2" and not re.search(r"county|parish|borough", real, re.I):
                real += " County"
            sub = d0.get("a1c") if d0["cc"] == "US" and field == "a2" else ""
            return {"kind": "region", "label": real + (f", {sub}" if sub else ""), "name": real, "field": field,
                    "cc": d0["cc"], "region": d0.get("a1") or "", "county": real if field == "a2" else "",
                    "state": d0.get("a1c") or "", "lat": lat, "lon": lon, "id": f"{d0['cc']}:{field}:{key}"}
    # counties that only the postcode data knows (UK: West Yorkshire, Greater Manchester)
    docs = list(db.db.geo_postcodes.find({**q, "a2n": key}, {"loc": 1, "a1": 1, "a2": 1, "cc": 1}).limit(600))
    if docs:
        d0 = docs[0]
        lat = sum(d["loc"]["coordinates"][1] for d in docs) / len(docs)
        lon = sum(d["loc"]["coordinates"][0] for d in docs) / len(docs)
        return {"kind": "region", "label": d0["a2"], "name": d0["a2"], "field": "pc_a2", "cc": d0["cc"], "region": d0.get("a1") or "",
                "county": d0["a2"], "state": "", "lat": lat, "lon": lon, "id": f"{d0['cc']}:pc_a2:{key}"}
    return None


def _pc_towns(names, cc=None, near=None, reach=None):
    """Towns known only from postcode data (small places with their own ZIP / postcode but too small for the towns
    list, like Hamilton, MA) -> town-shaped results at the centre of their codes."""
    q = {"pn": {"$in": list(names)}}
    if cc:
        q["cc"] = cc
    if near and reach:
        q["loc"] = {"$geoWithin": {"$centerSphere": [[near[1], near[0]], reach / 3958.8]}}
    groups = {}
    for d in db.db.geo_postcodes.find(q).limit(200):
        for i, pn in enumerate(d.get("pn") or []):
            if pn in names:
                groups.setdefault((d["cc"], pn, d.get("a1c") or d.get("a1")), []).append((d, i))
    out = []
    for (pcc, pn, _r), items in groups.items():
        d0, i0 = items[0]
        lat = sum(d["loc"]["coordinates"][1] for d, _ in items) / len(items)
        lon = sum(d["loc"]["coordinates"][0] for d, _ in items) / len(items)
        name = d0["places"][i0]
        sub = d0.get("a1c") if pcc == "US" else (_a2(d0) or d0.get("a1") or "")
        out.append({"kind": "town", "label": name + (f", {sub}" if sub and norm(sub) != pn else ""), "name": name, "cc": pcc,
                    "region": d0.get("a1") or "", "county": _a2(d0), "state": d0.get("a1c") or "", "lat": lat, "lon": lon,
                    "pop": 0, "id": f"pc:{pcc}:{pn}:{d0.get('a1c') or d0.get('a1')}", "codes": [d["cn"] for d, _ in items], "said": pn})
    return out


def _merge_towns(towns, extra):
    """Add postcode-only towns that aren't already there (same name within 5 miles)."""
    for e in extra:
        if not any((norm(t["name"]) == norm(e["name"]) or norm(e["name"]) in (t.get("alt") or []))
                   and miles_between((t["lat"], t["lon"]), (e["lat"], e["lon"])) < 8 for t in towns):
            towns.append(e)
    return towns


def _point(near):
    return {"type": "Point", "coordinates": [near[1], near[0]]}


def _with_miles(items, near):
    for o in items:
        o["miles"] = round(miles_between(near, (o["lat"], o["lon"])), 1) if near else None
    return items


def split_qualifier(q):
    """'Salem, MA' / 'Salem Mass' / 'Lyon, France' -> ('salem', {'state': 'MA'}) / ('lyon', {'text': 'france'})."""
    raw = str(q or "").strip()
    if "," in raw:
        head, tail = raw.split(",", 1)
        t = norm(tail)
        st = _STATE_WORDS.get(t)
        return norm(head), ({"state": st} if st else {"text": t} if t else {})
    words, raw_words = norm(raw).split(), raw.split()
    for k in (2, 1):
        if len(words) > k:
            tail = " ".join(words[-k:])
            st = _STATE_WORDS.get(tail)
            if st and (tail not in _AMBIGUOUS_CODES or (k == 1 and raw_words[-1].isupper() and len(raw_words[-1]) == 2)):
                return " ".join(words[:-k]), {"state": st}
    return norm(raw), {}


def _qual_ok(d, qual):
    if not qual:
        return True
    if qual.get("state"):
        return d.get("cc") == "US" and (d.get("a1c") or d.get("state")) == qual["state"]
    t = qual.get("text") or ""
    return not t or t in norm(d.get("a1") or d.get("region")) or t in norm(d.get("a2") or d.get("county")) \
        or t == norm(d.get("cc")) or t in norm(_COUNTRY.get(d.get("cc"), ""))


_COUNTRY = {"US": "United States USA America", "GB": "United Kingdom UK England Scotland Wales Britain", "CA": "Canada",
            "AU": "Australia", "IE": "Ireland", "NZ": "New Zealand", "DE": "Germany Deutschland", "FR": "France",
            "ES": "Spain Espana", "IT": "Italy Italia", "NL": "Netherlands Holland", "BE": "Belgium", "PT": "Portugal",
            "AE": "UAE Emirates Dubai", "IN": "India", "PK": "Pakistan", "ZA": "South Africa", "MX": "Mexico", "BR": "Brazil"}


# ---------- search, resolve, nearby ----------

def search(q, cc=None, near=None, limit=8):
    """The place picker: everything the text could mean, best first (postcodes, then towns nearest and biggest,
    then counties / regions)."""
    if not available():
        return []
    q = str(q or "").strip()[:80]
    if not q:
        return []
    out = []
    code = norm_code(q)
    if re.search(r"\d", q) and re.fullmatch(r"[A-Z0-9]{2,10}", code):
        qry = {"cn": {"$regex": "^" + re.escape(code)}}
        if cc:
            qry["cc"] = cc
        docs = list(db.db.geo_postcodes.find(qry).limit(40))
        docs.sort(key=lambda d: (d["cn"] != code, len(d["cn"]), d["cn"]))
        if docs and docs[0]["cn"] != code and len(code) <= 4:
            p = _prefix(docs[0]["cc"], code)
            if p:
                out.append(p)
        out += [_postcode(d) for d in docs[:limit]]
    elif cc and re.fullmatch(r"[A-Za-z]{1,2}", q) and cc == "GB":
        p = _prefix(cc, q.upper())
        if p:
            out.append(p)
    name, qual = split_qualifier(q)
    if name and not re.fullmatch(r"[\d ]+", name):
        rx = {"$regex": "^" + re.escape(name)}
        qry = {"$or": [{"nn": rx}, {"alt": name}]} if len(name) >= 4 else {"nn": rx}
        docs = list(db.db.geo_places.find({**qry, **({"cc": cc} if cc else {})}).sort("pop", -1).limit(60))
        if cc and len(docs) < limit:
            docs += list(db.db.geo_places.find({**qry, "cc": {"$ne": cc}}).sort("pop", -1).limit(20))
        docs = [d for d in docs if _qual_ok(d, qual)]

        def score(d):
            exact = d["nn"] == name or (len(name) >= 4 and name in (d.get("alt") or []))
            dist = miles_between(near, (d["loc"]["coordinates"][1], d["loc"]["coordinates"][0])) if near else 0
            far = dist > 150 if near else False
            return (cc is not None and d["cc"] != cc, far, not exact, dist, -(d.get("pop") or 0))   # nearby first, then exact names
        out += [_town(d, cc) for d in sorted(docs, key=score)[:limit]]
        if len(name) >= 3:
            a = _area(cc, q.split(",")[0], qual.get("state"), near)
            if not a and len(name) >= 4:    # a county being typed: "west yorks" -> West Yorkshire
                d = db.db.geo_postcodes.find_one({**({"cc": cc} if cc else {}), "a2n": {"$regex": "^" + re.escape(name)}}, {"a2n": 1}) \
                    or db.db.geo_places.find_one({**({"cc": cc} if cc else {}), "a2n": {"$regex": "^" + re.escape(name)}}, {"a2n": 1})
                a = _area(cc, d["a2n"], qual.get("state"), near) if d else None
            if a:      # a nearby county goes high in the list, a far one last
                close = near and miles_between(near, (a["lat"], a["lon"])) < 80
                out.insert(min(len(out), 2) if close else len(out), a)
    seen, uniq = set(), []
    for o in out:
        if o["label"] not in seen:
            seen.add(o["label"])
            uniq.append(o)
    if cc:          # the business's own country first ("Essex" for a UK roofer: the county, not Essex, MA)
        uniq.sort(key=lambda o: o.get("cc") not in (None, cc))
    if len(uniq) > limit and any(o["kind"] == "region" for o in uniq[limit:]):
        uniq = uniq[:limit - 1] + [next(o for o in uniq[limit:] if o["kind"] == "region")]
    return _with_miles(uniq, near)[:limit]


@lru_cache(maxsize=4096)
def _resolve_cached(entry, cc, near_key):
    near = near_key and (near_key[0], near_key[1])
    e = str(entry or "").strip()
    code = norm_code(e)
    if re.search(r"\d", e) and re.fullmatch(r"[A-Z0-9]{2,10}", code):
        qry = {"cn": code, **({"cc": cc} if cc else {})}
        d = db.db.geo_postcodes.find_one(qry)
        if d:
            return {"match": _postcode(d), "options": []}
        p = _prefix(cc, code) if cc else None
        return {"match": p, "options": []}
    if cc == "GB" and re.fullmatch(r"[A-Z]{1,2}", e):
        return {"match": _prefix(cc, e), "options": []}
    name, qual = split_qualifier(e)
    if not name:
        return {"match": None, "options": []}
    countyish = bool(re.search(r"\b(county|parish|borough|shire|region|province)\b", name))
    docs = [] if countyish else [d for d in db.db.geo_places.find({"$or": [{"nn": name}, {"alt": name}], **({"cc": cc} if cc and not qual.get("text") else {})}).limit(80)
                                if _qual_ok(d, qual)]
    towns = [_town(d, cc) for d in docs]
    if not countyish:
        towns = _merge_towns(towns, [t for t in _pc_towns({name}, cc if not qual.get("text") else None) if _qual_ok(t, qual)])
    towns = _with_miles(towns, near)
    area = _area(cc, e.split(",")[0] if "," in e else e, qual.get("state"), near)
    if area:
        _with_miles([area], near)
    if countyish:
        return {"match": area, "options": []}
    if not towns:
        return {"match": area, "options": []}
    if len(towns) == 1 and not (area and (area.get("cc") == "US" or area.get("field") == "pc_a2") and norm(area["name"]).startswith(name)
                                and towns[0].get("miles") is not None and towns[0]["miles"] < 60 and not qual):
        return {"match": towns[0], "options": []}
    if near:
        towns.sort(key=lambda o: o["miles"])
        a = towns[0]
        b = towns[1] if len(towns) > 1 else None
        real_county = area and (area.get("cc") == "US" or area.get("field") == "pc_a2")   # not a UK council district named after its town
        if real_county and not qual and a["miles"] <= 60 and area["miles"] is not None and area["miles"] <= 60 \
                and norm(area["name"]).split(" county")[0] == name:
            return {"match": None, "options": [a, area] + towns[1:3]}      # "Essex": the town or the county?
        if a["miles"] <= 60 and (b is None or b["miles"] - a["miles"] > 15):
            return {"match": a, "options": towns[1:4]}
        return {"match": None, "options": towns[:6]}
    towns.sort(key=lambda o: -(o.get("pop") or 0))
    if len(towns) > 1 and towns[0]["pop"] > 20 * max(1, towns[1]["pop"]) and towns[0]["pop"] > 100000:
        return {"match": towns[0], "options": towns[1:4]}               # "Paris" without a base: the big one
    return {"match": None, "options": towns[:6]}


def resolve(entry, cc=None, near=None):
    """One saved area entry -> {"match": the place or None, "options": [...] when it could be several}."""
    if not available() or not str(entry or "").strip():
        return {"match": None, "options": []}
    near_key = (round(near[0], 2), round(near[1], 2)) if near else None
    r = _resolve_cached(str(entry).strip(), cc, near_key)
    return {"match": dict(r["match"]) if r["match"] else None, "options": [dict(o) for o in r["options"]]}


def nearby(centre, radius_miles, limit=150):
    """Towns within the radius, nearest first, one per name."""
    if not available() or not centre:
        return []
    docs = db.db.geo_places.find({"loc": {"$nearSphere": {"$geometry": _point(centre), "$maxDistance": radius_miles * 1609.34}}}).limit(limit * 2)
    out, seen = [], set()
    for d in docs:
        key = (d["nn"], d.get("a1"))
        if key in seen:
            continue
        seen.add(key)
        t = _town(d)
        t["miles"] = round(miles_between(centre, (t["lat"], t["lon"])), 1)
        out.append(t)
        if len(out) >= limit:
            break
    return out


# ---------- where a caller is ----------

def _code_candidates(text):
    """Every way the text could contain a postcode: '01970', 'LS6 2AB' -> LS62AB and LS6, '1012 AB',
    'H2X 1Y4', spoken digits '0 1 9 7 0'."""
    toks = re.findall(r"[A-Za-z0-9]+", str(text or "").upper())
    out = []
    for i, t in enumerate(toks):
        if re.search(r"\d", t) and 2 <= len(t) <= 10:
            out.append(t)
            if i + 1 < len(toks) and len(toks[i + 1]) <= 4 and len(t + toks[i + 1]) <= 10:
                out.append(t + toks[i + 1])
    digits = re.findall(r"\b\d\b", str(text or ""))
    if len(digits) >= 4:
        out.append("".join(digits))
    for m in re.finditer(r"\b(\d)[\s-]+(?=\d)", str(text or "")):
        pass
    return list(dict.fromkeys(out))


def locate(text, cc=None, near=None, reach=150):
    """What a caller said -> the place they mean, or None. A postcode wins; then a place name (any case, as
    speech-to-text writes it; "Salem Mass" with a state). A bare name only counts within `reach` miles of the
    base, so everyday words that are place names somewhere else aren't mistaken for an address."""
    if not available():
        return None
    t = str(text or "")
    cands = _code_candidates(t)
    if cands:
        ids = [f"{cc}:{c}" for c in cands] if cc else []
        docs = list(db.db.geo_postcodes.find({"_id": {"$in": ids}})) if ids else \
            list(db.db.geo_postcodes.find({"cn": {"$in": cands}}).limit(20))
        if not docs and cc == "GB":       # a full UK postcode: our data has its district (LS6 for LS6 2AB)
            outs = [m.group(1) for m in re.finditer(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*\d[A-Z]{2}\b", t.upper())]
            docs = list(db.db.geo_postcodes.find({"_id": {"$in": [f"GB:{o}" for o in outs]}}))
        if not docs and cc == "CA":       # Canada: the first three characters (H2X of H2X 1Y4)
            docs = list(db.db.geo_postcodes.find({"_id": {"$in": [f"CA:{c[:3]}" for c in cands if len(c) >= 6]}}))
        if docs:
            if near:
                docs.sort(key=lambda d: (-len(d["cn"]), miles_between(near, (d["loc"]["coordinates"][1], d["loc"]["coordinates"][0]))))
            else:
                docs.sort(key=lambda d: -len(d["cn"]))
            return _with_miles([_postcode(docs[0], cc)], near)[0]
    words = norm(t).split()
    raw_words = re.findall(r"\w+", t)
    grams = {}
    for n in range(4, 0, -1):
        for s in range(0, len(words) - n + 1):
            g = " ".join(words[s:s + n])
            if n == 1 and (len(g) < 3 or g.isdigit()):
                continue
            if n == 1 and g in _COMMON and not (0 < s < len(raw_words) and raw_words[s][:1].isupper() and raw_words[s].lower() == g):
                continue
            grams.setdefault(g, (s, n))
    if not grams:
        return None
    qry = {"$or": [{"nn": {"$in": list(grams)}}, {"alt": {"$in": list(grams)}}]}
    if near:
        qry["loc"] = {"$geoWithin": {"$centerSphere": [[near[1], near[0]], 1500 / 3958.8]}}
    elif cc:
        qry["cc"] = cc
    if near:      # big cities further away still count ("Toronto" asked of a Montreal roofer): look wider for them
        qry["loc"] = {"$geoWithin": {"$centerSphere": [[near[1], near[0]], 3000 / 3958.8]}}
    docs = list(db.db.geo_places.find(qry).limit(300))
    pc = _pc_towns(set(grams), cc if not near else None, near, 1500 if near else None)
    for t in pc:          # shaped like a places row so the loop below treats them the same
        if not any(d["nn"] == t["said"] and miles_between((d["loc"]["coordinates"][1], d["loc"]["coordinates"][0]), (t["lat"], t["lon"])) < 5 for d in docs):
            docs.append({"_id": t["id"], "name": t["name"], "nn": t["said"], "alt": [], "cc": t["cc"], "a1": t["region"], "a1c": t["state"],
                         "a2": t["county"], "pop": 0, "loc": {"type": "Point", "coordinates": [t["lon"], t["lat"]]}})
    best = None
    for d in docs:
        g = d["nn"] if d["nn"] in grams else next((a for a in d.get("alt") or [] if a in grams), None)
        if not g:
            continue
        s, n = grams[g]
        qual = None
        if s + n < len(words):
            for k in (2, 1):
                tail = " ".join(words[s + n:s + n + k])
                st = _STATE_WORDS.get(tail)
                if st and (tail not in _AMBIGUOUS_CODES or (s + n < len(raw_words) and raw_words[s + n].isupper())):
                    qual = {"state": st}
                    break
        if qual and not _qual_ok(d, qual):
            continue
        lat, lon = d["loc"]["coordinates"][1], d["loc"]["coordinates"][0]
        dist = miles_between(near, (lat, lon)) if near else None
        if not qual and near and dist > reach and not ((d.get("pop") or 0) >= 100000 and g not in _COMMON):
            continue
        if not qual and not near and n == 1 and not (s < len(raw_words) and raw_words[s][:1].isupper()):
            continue
        rank = (n, bool(qual), d["nn"] == g, -(dist if dist is not None else -(d.get("pop") or 0)))
        if best is None or rank > best[0]:
            best = (rank, d, g)
    if best:
        o = _town(best[1], cc)
        o["said"] = best[2]
        return _with_miles([o], near)[0]
    keys = {re.sub(r" (county|parish|borough)$", "", g) for g in grams if (len(g.split()) >= 2 or (len(g) >= 5 and g not in _COMMON))}
    if keys:
        q = {"$or": [{"a2n": {"$in": list(keys)}}, {"a1n": {"$in": list(keys)}}]}
        if cc:
            q["cc"] = cc
        d = db.db.geo_places.find_one(q, {"a2n": 1, "a1n": 1}) or db.db.geo_postcodes.find_one(
            {"a2n": {"$in": list(keys)}, **({"cc": cc} if cc else {})}, {"a2n": 1, "a1n": 1})
        if d:
            a = _area(cc, d["a2n"] if d.get("a2n") in keys else d["a1n"])
            if a and (not near or miles_between(near, (a["lat"], a["lon"])) < 600):
                return _with_miles([a], near)[0]
    return None


# ---------- the service-area decision ----------

def spoken(label):
    """'Salem, MA' -> 'Salem'; 'Otley, West Yorkshire' -> 'Otley'; postcodes stay as they are."""
    return re.sub(r"\s*\([A-Z]{2}\)$", "", str(label or "").split(",")[0]).strip()


def home_country(region, base=None):
    return (base or {}).get("cc") or REGION_CC.get(region)


@lru_cache(maxsize=1024)
def _base_cached(text, cc):
    words = re.sub(r"\b[A-Za-z]{0,2}\d[A-Za-z\d]*(?:\s+\d[A-Za-z]{2})?\b", " ", text)    # LS6 2AB, H2X, 01945, 1012 AB
    name = re.sub(r"\s+", " ", re.sub(r"\b[A-Z]{2}$", "", words.strip())).strip(" ,·-") if re.search(r"\d", text) else text.strip()
    hit = None
    if name:
        r = _resolve_cached(name, cc, None)
        hit = r["match"] or (sorted(r["options"], key=lambda o: -(o.get("pop") or 0))[0] if r["options"] else None)
        if not hit and cc:          # not in the tenant's usual country: anywhere, biggest first
            r = _resolve_cached(name, None, None)
            hit = r["match"] or (sorted(r["options"], key=lambda o: -(o.get("pop") or 0))[0] if r["options"] else None)
    pcc = (hit or {}).get("cc") or cc
    if re.search(r"\d", text) and pcc:      # a postcode in the base pins it down
        loc = locate(text, cc=pcc, near=(hit["lat"], hit["lon"]) if hit else None)
        if loc and (not hit or miles_between((hit["lat"], hit["lon"]), (loc["lat"], loc["lon"])) < 40):
            return loc
    return hit


def base_of(base_location, region, entries=()):
    """The business's base -> ((lat, lon), place) or (None, None). Works out the country from the base itself;
    falls back to the middle of the listed places."""
    cc = REGION_CC.get(region)
    if base_location and available():
        hit = _base_cached(str(base_location).split("·")[0].strip(), cc)
        if hit:
            return (hit["lat"], hit["lon"]), dict(hit)
    pts = []
    for e in entries or []:
        m = resolve(e, cc=cc)["match"]
        if m:
            pts.append((m["lat"], m["lon"]))
    if pts:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), None
    return None, None


def _codes_near(o):
    """A town -> the postcodes around it (to compare with postcode entries)."""
    if o.get("_codes") is None:
        docs = db.db.geo_postcodes.find({"cc": o["cc"], "loc": {"$nearSphere": {"$geometry": _point((o["lat"], o["lon"])), "$maxDistance": 4000}}},
                                        {"cn": 1}).limit(12)
        o["_codes"] = [d["cn"] for d in docs]
    return o["_codes"]


def _contains(entry, loc):
    """Does a resolved area entry include the caller's resolved location?"""
    if entry.get("cc") and loc.get("cc") and entry["cc"] != loc["cc"]:
        return False
    k = entry["kind"]
    if k == "town":
        if loc["kind"] == "town":
            gap = miles_between((loc["lat"], loc["lon"]), (entry["lat"], entry["lon"]))
            names_l = {norm(loc["name"]), *(loc.get("alt") or [])}
            names_e = {norm(entry["name"]), *(entry.get("alt") or [])}
            part = re.search(r"\b" + re.escape(norm(entry["name"])) + r"\b", norm(loc["name"])) and gap < 4   # South Hamilton in Hamilton
            return loc["id"] == entry["id"] or gap < 0.5 or (bool(names_l & names_e) and gap < 8) or bool(part)
        if loc["kind"] == "postcode":
            names_e = {norm(entry["name"]), *(entry.get("alt") or [])}
            named = any(norm(p) in names_e for p in loc.get("places") or [])
            return named and miles_between((loc["lat"], loc["lon"]), (entry["lat"], entry["lon"])) < 15
        return False
    if k in ("postcode", "prefix"):
        codes = [loc["code"]] if loc["kind"] == "postcode" else _codes_near(loc) if loc["kind"] == "town" else []
        ec = entry["code"]
        tail = r"\d" if loc.get("cc") == "GB" and ec.isalpha() else ""
        return any(c == ec or (k == "prefix" and re.match(re.escape(ec) + tail, c)) or (k == "postcode" and c.startswith(ec) and len(ec) >= 3)
                   for c in codes)
    if k == "region":
        field = entry.get("field") or "a2"
        if field == "pc_a2":       # a county from postcode data: is the caller's place in one of its postcodes?
            codes = [loc["code"]] if loc["kind"] == "postcode" else _codes_near(loc)
            return bool(codes) and db.db.geo_postcodes.find_one({"cc": entry["cc"], "cn": {"$in": codes}, "a2n": area_key(entry["name"])}) is not None
        val = loc.get("county") if field == "a2" else loc.get("region")
        return norm(_TIDY_A2.sub("", val or "")).replace(" county", "") == norm(entry["name"]).replace(" county", "") \
            and (entry.get("state") in ("", None) or entry.get("state") == loc.get("state"))
    return False


def coverage(text, region, service_area=(), excluded=(), base_location=None, radius=None, unit="miles"):
    """'Do you cover …?' with geography. -> None when no place could be read from the text (the old text
    matching carries on), else {"status": "excluded"|"in"|"in_radius"|"out"|"unknown", "what": the place to
    say, "miles": from the base or None, "entry": the matching area entry, "how": a short reason}."""
    if not available():
        return None
    service_area, excluded = list(service_area or []), list(excluded or [])
    centre, base = base_of(base_location, region, service_area)
    cc = home_country(region, base)
    loc = locate(text, cc=cc, near=centre)
    if not loc:
        return None
    same = not base or (loc.get("cc") == base.get("cc") and (loc.get("cc") != "US" or loc.get("state") == base.get("state")))
    what = f"{loc['label']} ({spoken(loc['town'])})" if loc["kind"] == "postcode" and loc.get("name") \
        else spoken(loc["label"]) if same else re.sub(r"\s*\([A-Z]{2}\)$", "", loc["label"])
    d = round(miles_between(centre, (loc["lat"], loc["lon"])), 1) if centre else None
    for e in excluded:
        m = resolve(e, cc=cc, near=centre)["match"]
        if m and _contains(m, loc):
            return {"status": "excluded", "what": what, "miles": d, "entry": e, "place": loc, "how": f"on your “don't cover” list ({e})"}
    for e in service_area:
        m = resolve(e, cc=cc, near=centre)["match"]
        if m and _contains(m, loc):
            return {"status": "in", "what": what, "miles": d, "entry": e, "place": loc, "how": f"matches {e} on your list"}
    rmiles = to_miles(radius, unit) if radius else None
    if rmiles and d is not None:
        r = f"{radius:g} {unit}"
        if d <= rmiles:
            return {"status": "in_radius", "what": what, "miles": d, "entry": None, "place": loc, "how": f"about {d:g} miles from your base, inside your {r}"}
        return {"status": "out", "what": what, "miles": d, "entry": None, "place": loc, "how": f"about {d:g} miles from your base, outside your {r}"}
    if service_area:
        return {"status": "out", "what": what, "miles": d, "entry": None, "place": loc,
                "how": "not on your list" + (f", about {d:g} miles from your base" if d is not None else "")}
    return {"status": "unknown", "what": what, "miles": d, "entry": None, "place": loc, "how": "no areas set yet"}


def audit(entries, region, base_location=None):
    """Each saved entry -> how the assistant reads it: ok (one place), ambiguous (pick one) or unknown."""
    if not available():
        return []
    centre, base = base_of(base_location, region, entries)
    cc = home_country(region, base)
    out = []
    for e in entries or []:
        r = resolve(e, cc=cc, near=centre)
        m = r["match"]
        if m:
            far = centre is not None and (m.get("miles") or 0) > 120
            out.append({"entry": e, "status": "far" if far else "ok", **option(m)})
        elif r["options"] and centre and min((o.get("miles") or 0) for o in r["options"]) > 150:
            out.append({"entry": e, "status": "unknown", "far": True, "suggest": [option(o) for o in r["options"][:3]]})
        elif r["options"]:
            out.append({"entry": e, "status": "ambiguous", "options": [option(o) for o in r["options"]]})
        else:
            out.append({"entry": e, "status": "unknown", "suggest": [option(o) for o in search(e, cc=cc, near=centre, limit=3)]})
    return out


def option(o):
    """A place for the dashboard: what to save, what to show."""
    k = o["kind"]
    detail = {"town": " · ".join(x for x in (o.get("county") if o.get("county") and spoken(o["label"]) != o.get("county") else "", o.get("region") if o.get("cc") != "US" else "") if x),
              "postcode": o.get("town") or "", "prefix": o.get("name") or "", "region": o.get("region") or ""}.get(k, "")
    return {"label": o["label"], "kind": k, "detail": detail, "miles": o.get("miles"), "lat": round(o["lat"], 4), "lon": round(o["lon"], 4),
            "cc": o.get("cc"), "count": o.get("count")}
