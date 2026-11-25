"""Load the worldwide place and postcode data into MongoDB (collections geo_places and geo_postcodes).

    .venv/bin/python scripts/import_geo.py                 # downloads from GeoNames, then imports
    .venv/bin/python scripts/import_geo.py /path/to/dir    # uses files already in that folder

Run once per server, and again every few months to refresh. It loads into new collections and swaps them in
at the end, so a running app keeps working throughout. About 225k towns and cities (500+ people) in every
country and 1.8M postcodes in ~120 countries; a few hundred MB in MongoDB; lookups take a few milliseconds.

Data: GeoNames (https://www.geonames.org), CC BY 4.0. Credit "GeoNames" where the data is described.
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from pymongo import ASCENDING, DESCENDING, GEOSPHERE, InsertOne  # noqa: E402

from app import db  # noqa: E402
from app.geo import area_key, norm, norm_code  # noqa: E402

BASE = "https://download.geonames.org/export/"
FILES = {"cities500.txt": "dump/cities500.zip", "allCountries.txt": "zip/allCountries.zip",
         "admin1CodesASCII.txt": "dump/admin1CodesASCII.txt", "admin2Codes.txt": "dump/admin2Codes.txt"}
SKIP = {"PPLH", "PPLQ", "PPLW", "PPLCH"}      # historical, abandoned, destroyed places


def fetch(src):
    """Make sure each file is in src (download and unzip if missing)."""
    src.mkdir(parents=True, exist_ok=True)
    for name, path in FILES.items():
        if (src / name).exists():
            continue
        print("downloading", path, flush=True)
        data = urllib.request.urlopen(BASE + path, timeout=300).read()
        if path.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                member = next(m for m in z.namelist() if m.endswith(".txt") and not m.lower().startswith("readme"))
                (src / name).write_bytes(z.read(member))
        else:
            (src / name).write_bytes(data)


def rows(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            yield line.rstrip("\n").split("\t")


def batched(coll, docs, size=5000):
    buf, n = [], 0
    for d in docs:
        buf.append(InsertOne(d))
        if len(buf) >= size:
            coll.bulk_write(buf, ordered=False)
            n += len(buf)
            buf = []
    if buf:
        coll.bulk_write(buf, ordered=False)
        n += len(buf)
    return n


def uk_counties(src):
    """UK postcode districts' counties on a 0.1-degree grid, to give each UK town its county (GeoNames' own
    district names read badly: 'City and Borough of Leeds')."""
    grid = {}
    for z in rows(src / "allCountries.txt"):
        if z[0] == "GB" and len(z) > 10 and z[9] and z[5]:
            lat, lon = float(z[9]), float(z[10])
            grid.setdefault((round(lat, 1), round(lon, 1)), []).append((lat, lon, z[5]))
    return grid


def county_near(grid, lat, lon):
    best = None
    for dl in (-0.2, -0.1, 0, 0.1, 0.2):
        for dn in (-0.2, -0.1, 0, 0.1, 0.2):
            for p in grid.get((round(lat + dl, 1), round(lon + dn, 1)), []):
                d = (p[0] - lat) ** 2 + ((p[1] - lon) * 0.6) ** 2
                if best is None or d < best[0]:
                    best = (d, p[2])
    return best[1] if best else ""


def places(src, admin1, admin2):
    uk = uk_counties(src)
    for c in rows(src / "cities500.txt"):
        if len(c) < 15 or not c[7].startswith("PPL") or c[7] in SKIP:
            continue
        name, cc = c[1], c[8]
        alts = {norm(a) for a in [c[2]] + c[3].split(",") if a and len(a) <= 60}
        alts.discard(norm(name))
        alts = sorted((a for a in alts if a), key=lambda a: (not a.isascii(), len(a), a))[:40]   # Latin-script names first
        yield {"_id": int(c[0]), "name": name, "nn": norm(name), "alt": alts, "cc": cc,
               "a1": admin1.get(f"{cc}.{c[10]}", ""), "a1c": c[10] if cc == "US" else "",
               "a2": admin2.get(f"{cc}.{c[10]}.{c[11]}", ""), "pop": int(c[14] or 0),
               "a1n": area_key(admin1.get(f"{cc}.{c[10]}", "")), "a2n": area_key(admin2.get(f"{cc}.{c[10]}.{c[11]}", "")),
               "cty": county_near(uk, float(c[4]), float(c[5])) if cc == "GB" else "",
               "loc": {"type": "Point", "coordinates": [round(float(c[5]), 5), round(float(c[4]), 5)]}}


def postcodes(src):
    seen = {}
    for z in rows(src / "allCountries.txt"):
        if len(z) < 11 or not z[9] or not z[10]:
            continue
        cc, code = z[0], z[1].strip()
        key = f"{cc}:{norm_code(code)}"
        d = seen.get(key)
        if d:
            if z[2] and z[2] not in d["places"] and len(d["places"]) < 6:
                d["places"].append(z[2])
                d["pn"].append(norm(z[2]))
            continue
        seen[key] = {"_id": key, "cc": cc, "code": code, "cn": norm_code(code), "places": [z[2]] if z[2] else [],
                     "pn": [norm(z[2])] if z[2] else [],
                     "a1": z[3], "a1c": z[4] if cc == "US" else "", "a2": z[5], "a1n": area_key(z[3]), "a2n": area_key(z[5]),
                     "loc": {"type": "Point", "coordinates": [round(float(z[10]), 5), round(float(z[9]), 5)]}}
    yield from seen.values()


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".geo-download"
    fetch(src)
    admin1 = {r[0]: r[1] for r in rows(src / "admin1CodesASCII.txt")}
    admin2 = {r[0]: r[1] for r in rows(src / "admin2Codes.txt")}
    d = db.db
    for name, gen, indexes in (
        ("geo_places", places(src, admin1, admin2),
         [[("nn", ASCENDING), ("cc", ASCENDING)], [("alt", ASCENDING)], [("loc", GEOSPHERE)], [("cc", ASCENDING), ("pop", DESCENDING)],
          [("cc", ASCENDING), ("a2n", ASCENDING)], [("cc", ASCENDING), ("a1n", ASCENDING)], [("a2n", ASCENDING)], [("a1n", ASCENDING)]]),
        ("geo_postcodes", postcodes(src),
         [[("cc", ASCENDING), ("cn", ASCENDING)], [("cn", ASCENDING)], [("loc", GEOSPHERE)], [("pn", ASCENDING), ("cc", ASCENDING)],
          [("cc", ASCENDING), ("a2n", ASCENDING)]]),
    ):
        tmp = d[name + "_new"]
        tmp.drop()
        n = batched(tmp, gen)
        for ix in indexes:
            tmp.create_index(ix)
        tmp.rename(name, dropTarget=True)
        print(f"{name}: {n:,} loaded", flush=True)


if __name__ == "__main__":
    main()
