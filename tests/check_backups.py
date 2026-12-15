import asyncio, io, json, os, shutil, sys, tarfile, tempfile, time
from pathlib import Path
os.environ["MONGO_DB"] = "va_test_backups"
sys.path.insert(0, os.getcwd())
from app.utils import config
TMPDATA = Path(tempfile.mkdtemp(prefix="va-bk-data-"))
config.DATA_DIR = TMPDATA
from app.models import db
assert db.db.name == "va_test_backups"
db._client.drop_database("va_test_backups")
from app.services import backups as B
B.DIR, B.VOICES = TMPDATA / "backups", TMPDATA / "voices"
from app.http.controllers.base import ApiError, NotFound
from bson import Binary
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
admin = {"_id": "u_admin", "email": "admin@x"}

def wait():
    for _ in range(200):
        if not B.busy(): return
        time.sleep(0.05)
    raise SystemExit("timed out")

# --- data: indexes incl. unique partial + TTL, binary, nested, an empty collection, skipped ones
db.ensure_indexes()
db.tenants.insert_many([{"_id": f"t{i}", "public_key": f"pk{i}", "name": f"Biz {i}", "telephony": {"phone_number": f"+1555000{i:04d}"}} for i in range(2500)])
db.media_files.insert_one({"_id": "/media/x/logo.png", "data": Binary(b"\x89PNG" + bytes(range(256)) * 10)})
db.db.create_collection("empty_one")
db.db.sessions.insert_one({"_id": "s_live", "user_id": "u_admin"})
db.db.geo_postcodes.insert_one({"_id": "AB1"})
(B.VOICES / "t1").mkdir(parents=True); (B.VOICES / "t1" / "ref.wav").write_bytes(b"RIFFvoice" * 100)

# --- make a backup
B.start_backup(admin); wait()
L = B.listing(); b = L["backups"][0]
ok(b["status"] == "ready" and b["documents"] == 2502 and b["voices"] == 1, f"backup made: {b['documents']} docs, {b['voices']} voice file, {b['size']} bytes")
path = B.DIR / b["name"]
with tarfile.open(path, "r:gz") as t:
    names = t.getnames(); m = B._manifest(tarfile.open(path, "r:gz"))
ok(names[0] == "manifest.json" and "collections/tenants.bson" in names and "files/voices/t1/ref.wav" in names, "archive layout: manifest first, collections, voices")
ok("sessions" not in m["collections"] and "geo_postcodes" not in m["collections"] and "empty_one" in m["collections"], "skips logins + geo tables; keeps empty collections")
ok(any(ix["name"] == "one_business_per_number" for ix in m["collections"]["tenants"]["indexes"]), "index definitions recorded")
ok(oct(path.stat().st_mode & 0o777) == "0o600" and oct(B.DIR.stat().st_mode & 0o777) == "0o700", "file 600, folder 700")

# --- download link
link = B.download_link(b["name"], admin)["url"]
from urllib.parse import urlparse, parse_qs
q = parse_qs(urlparse(link).query)
ok(B.file_for(b["name"], q["exp"][0], q["sig"][0]) == path, "signed link works")
ok(B.file_for(b["name"], q["exp"][0], "0" * 40) is None and B.file_for(b["name"], str(int(time.time()) - 1), q["sig"][0]) is None, "bad / expired signature refused")
try: B._path("../../etc/passwd"); ok(False, "path traversal")
except NotFound: ok(True, "names outside the pattern refused")

# --- change data after the backup
db.tenants.delete_many({"_id": {"$in": ["t1", "t2"]}})
db.tenants.insert_one({"_id": "t_new", "public_key": "pk_new", "name": "New"})
db.db.later_collection.insert_one({"x": 1})
db.db.sessions.insert_one({"_id": "s_after", "user_id": "u_admin"})
(B.VOICES / "t1" / "ref.wav").write_bytes(b"changed")

# --- upload: copy the file through the upload path
class Req:
    def __init__(self, data): self.data = data
    async def stream(self):
        for i in range(0, len(self.data), 65536): yield self.data[i:i + 65536]
up = asyncio.run(B.upload(Req(path.read_bytes()), admin))
upl = [x for x in up["backups"] if x["kind"] == "uploaded"][0]
ok(upl["status"] == "ready" and upl["documents"] == 2502, "upload accepted and listed")
for bad, label in ((b"not a gzip", "garbage"), (b"", "empty")):
    try: asyncio.run(B.upload(Req(bad), admin)); ok(False, label)
    except ApiError as e: ok(True, f"{label} upload refused: {e.detail}")
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as t:
    data = b'{"hello": 1}'; i = tarfile.TarInfo("other.json"); i.size = len(data); t.addfile(i, io.BytesIO(data))
try: asyncio.run(B.upload(Req(buf.getvalue()), admin)); ok(False, "foreign tar")
except ApiError as e: ok(True, f"a tar.gz that isn't ours refused: {e.detail}")
ok(not list(B.DIR.glob("*.part")), "no partial files left behind")

# --- restore the uploaded copy
B.start_restore(upl["name"], admin); wait()
r = B.listing()["restore"]
ok(r["status"] == "done", f"restore done: {r.get('documents')} docs, emptied {r.get('emptied')}, warnings {r.get('warnings')}")
ok(db.tenants.count_documents({}) == 2500 and db.tenants.find_one({"_id": "t1"}) and not db.tenants.find_one({"_id": "t_new"}), "data is back to the backup")
ok(bytes(db.media_files.find_one()["data"]).startswith(b"\x89PNG"), "binary data intact")
ok("later_collection" not in db.db.list_collection_names(), "collection made after the backup emptied")
ok(db.db.sessions.count_documents({}) == 2, "logins untouched (admins stay logged in)")
ok(db.db.geo_postcodes.count_documents({}) == 1, "skipped collections untouched")
ok((B.VOICES / "t1" / "ref.wav").read_bytes() == b"RIFFvoice" * 100, "voice files restored")
ok("one_business_per_number" in db.tenants.index_information(), "unique index back")
try:
    db.tenants.insert_one({"_id": "dup", "public_key": "pkd", "telephony": {"phone_number": "+15550000005"}}); ok(False, "unique")
except Exception: ok(True, "unique index enforced after restore")
ok(not [c for c in db.db.list_collection_names() if c.startswith("__restore__")], "no temporary collections left")
safety = [x for x in B.listing()["backups"] if x["kind"] == "before-restore"]
ok(len(safety) == 1 and safety[0]["documents"] >= 2500, "a backup of the data before the restore was made")

# --- a damaged backup: counts don't match -> nothing changes
bad_path = B.DIR / "reyoz-backup-20990101-000000.tar.gz"
with tarfile.open(path, "r:gz") as src, tarfile.open(bad_path, "w:gz") as dst:
    for x in src:
        f = src.extractfile(x) if x.isfile() else None
        if x.name == "collections/tenants.bson":
            data = f.read()[: -200]; data = data[: data.rfind(b"\x00") + 1]
            # keep whole docs only
            from bson import decode_all
            docs = []
            i = 0
            while i + 4 <= len(data):
                n = int.from_bytes(data[i:i+4], "little")
                if i + n > len(data): break
                docs.append(data[i:i+n]); i += n
            data = b"".join(docs); x.size = len(data); dst.addfile(x, io.BytesIO(data))
        else:
            dst.addfile(x, f)
B._write_meta(bad_path.name, kind="uploaded", status="ready", created_at="x")
before = db.tenants.count_documents({})
B.start_restore(bad_path.name, admin); wait()
r = B.listing()["restore"]
ok(r["status"] == "error" and "tenants" in r.get("error", "") and db.tenants.count_documents({}) == before, f"damaged backup: refused, live data untouched ({r.get('error','')[:70]})")
ok(not [c for c in db.db.list_collection_names() if c.startswith("__restore__")], "temporary collections cleaned after a failure")

# --- lock: one at a time
assert B._lock()
try: B.start_backup(admin); ok(False, "lock")
except ApiError as e: ok(e.status_code == 409, "second backup while one runs: 409")
B._unlock()

db._client.drop_database("va_test_backups"); shutil.rmtree(TMPDATA)
