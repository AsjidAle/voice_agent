"""Backups of the whole database (Platform admin -> Backups): make one and download it, or upload one and restore it.

A backup is a .tar.gz holding
    manifest.json             what's inside: when, which server, document counts and index definitions per collection
    collections/<name>.bson   each collection as concatenated BSON documents: the format mongodump writes, so a
                              single collection can also be loaded with `mongorestore --collection <name> <file>`
    files/voices/...          the cloned voices (data/voices): they exist nowhere else
Short-lived data isn't included (SKIP): logins, one-time codes, the crawl cache, live call slots, and the postcode and
place tables left behind by the old service-area feature (unused since commit 2cbf838).

Restoring is all or nothing: every collection is first loaded into a temporary collection (with its indexes) and
checked against the manifest's counts; only when all of them loaded does each one replace the live one (a rename).
A backup of the current data is made first, so a restore can itself be undone. Collections not in the backup are
emptied, except SKIP: logins are kept, so an admin whose account is in the backup stays logged in. Restoring one
made on another server replaces the accounts, so log in again after the restart (the platform admin from
PLATFORM_ADMIN_EMAIL is created or updated on start-up).

Backups live in data/backups next to a small .json status file each, so the list survives a restore. Settings that
are stored encrypted (the Twilio auth token, storage keys) can only be read on a server with the same SESSION_SECRET.
Only one backup or restore runs at a time (a lock file, shared by every worker)."""
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import traceback
from pathlib import Path

from bson import decode_file_iter, json_util
from bson.codec_options import CodecOptions
from bson.raw_bson import RawBSONDocument
from starlette.concurrency import run_in_threadpool

from app.utils import config, security
from app.models import db
from app.http.controllers.base import ApiError, NotFound
from app.utils.common import audit

DIR = config.DATA_DIR / "backups"
VOICES = config.DATA_DIR / "voices"
FORMAT, VERSION = "reyoz-backup", 1
SKIP = {"sessions", "password_resets", "reset_requests", "email_codes", "crawl_raw", "call_leases", "voice_scripts",
        "geo_places", "geo_postcodes"}
TMP = "__restore__"
NAME_RE = re.compile(r"^reyoz-backup-[0-9]{8}-[0-9]{6}(-[a-z-]+)?\.tar\.gz$")
COLL_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,100}$")
LINK_S = 300                           # signed download links last 5 minutes
LOCK_STALE_S = 6 * 3600
RAW = CodecOptions(document_class=RawBSONDocument)


# ---------- files and status ----------

def _dir():
    DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(DIR, 0o700)            # customer data: only the app's own user may read it
    except OSError:
        pass
    return DIR


def _path(name):
    if not NAME_RE.match(name or ""):
        raise NotFound("No such backup")
    return _dir() / name


def _meta_path(name):
    return _dir() / (name + ".json")


def _write_meta(name, **fields):
    p = _meta_path(name)
    cur = json.loads(p.read_text()) if p.exists() else {"name": name}
    cur.update(fields)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, default=str))
    tmp.replace(p)
    return cur


def _new_name(kind):
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    suffix = {"manual": "", "before-restore": "-before-restore", "uploaded": "-uploaded", "daily": "-daily"}[kind]
    name = f"reyoz-backup-{stamp}{suffix}.tar.gz"
    while (_dir() / name).exists() or _meta_path(name).exists():     # two in the same second
        time.sleep(1)
        stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
        name = f"reyoz-backup-{stamp}{suffix}.tar.gz"
    return name


def _lock():
    """Take the backup/restore lock (shared by every worker). -> True, or False when one is already running."""
    p = _dir() / ".lock"
    try:
        if p.exists() and time.time() - p.stat().st_mtime > LOCK_STALE_S:
            p.unlink()                  # left by a crash
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        return False


def _unlock():
    try:
        (_dir() / ".lock").unlink()
    except FileNotFoundError:
        pass


def busy():
    try:
        return time.time() - (_dir() / ".lock").stat().st_mtime <= LOCK_STALE_S
    except FileNotFoundError:      # none running, or one finished between a check and a read
        return False


def listing():
    items = []
    for p in sorted(_dir().glob("reyoz-backup-*.tar.gz.json"), reverse=True):
        try:
            m = json.loads(p.read_text())
        except ValueError:
            continue
        f = _dir() / m.get("name", "")
        if m.get("status") == "running" and not busy():
            m["status"], m["error"] = "error", "Stopped before it finished (the server restarted)"
        if m.get("status") == "ready" and not f.exists():
            continue                    # the file was removed by hand
        items.append({k: m.get(k) for k in ("name", "kind", "status", "created_at", "size", "collections", "documents",
                                            "voices", "error", "by", "source", "made_at")})
    restore = _dir() / "restore.json"
    r = json.loads(restore.read_text()) if restore.exists() else None
    if r and r.get("status") == "running" and not busy():
        r.update(status="error", error="Stopped before it finished (the server restarted). The live data may be "
                                       "partly restored: restore the before-restore backup.")
    return {"backups": items, "busy": busy(), "restore": r, "skipped": sorted(SKIP), "folder": str(DIR)}


def delete(name, admin):
    p = _path(name)
    if busy():
        raise ApiError("A backup or restore is running. Try again when it's finished.", 409)
    p.unlink(missing_ok=True)
    _meta_path(name).unlink(missing_ok=True)
    audit(admin, "backup.delete", name)
    return listing()


# ---------- making a backup ----------

def _commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=config.ROOT, capture_output=True, text=True,
                              timeout=3).stdout.strip() or None
    except Exception:
        return None


def _index_specs(coll):
    out = []
    for ix in coll.list_indexes():
        spec = dict(ix)
        if spec.get("name") == "_id_":
            continue
        spec.pop("v", None)
        spec.pop("ns", None)
        out.append(spec)
    return out


def _dump(name, kind, by):
    """Write the backup file. -> its status. Runs with the lock held."""
    path = _path(name)
    part = path.with_suffix(".part")
    work = Path(tempfile.mkdtemp(prefix="reyoz-backup-", dir=_dir()))
    try:
        manifest = {"format": FORMAT, "version": VERSION, "created_at": db.now(), "db": config.MONGO_DB,
                    "server": config.PUBLIC_URL, "commit": _commit(), "kind": kind, "collections": {}, "voices": 0}
        total = 0
        for cname in sorted(db.db.list_collection_names()):
            if cname in SKIP or cname.startswith("system.") or cname.startswith(TMP) or not COLL_RE.match(cname):
                continue
            coll, count = db.db[cname], 0
            with open(work / f"{cname}.bson", "wb") as f:
                for batch in coll.find_raw_batches(sort=[("_id", 1)], batch_size=1000):
                    f.write(batch)
                    count += _count_docs(batch)
            manifest["collections"][cname] = {"count": count, "indexes": _index_specs(coll)}
            total += count
        voices = sorted(p for p in VOICES.rglob("*") if p.is_file() and not p.is_symlink()) if VOICES.exists() else []
        manifest["voices"] = len(voices)
        with tarfile.open(part, "w:gz", compresslevel=6) as tar:
            data = json_util.dumps(manifest, indent=1).encode()
            info = tarfile.TarInfo("manifest.json")          # first, so it can be read without unpacking the rest
            info.size, info.mtime = len(data), int(time.time())
            tar.addfile(info, io.BytesIO(data))
            for cname in manifest["collections"]:
                tar.add(work / f"{cname}.bson", arcname=f"collections/{cname}.bson", recursive=False)
            for p in voices:
                tar.add(p, arcname="files/voices/" + p.relative_to(VOICES).as_posix(), recursive=False)
        os.chmod(part, 0o600)
        part.replace(path)
        return _write_meta(name, status="ready", size=path.stat().st_size, collections=len(manifest["collections"]),
                           documents=total, voices=manifest["voices"], made_at=db.now())
    except Exception as e:
        part.unlink(missing_ok=True)
        traceback.print_exc()
        return _write_meta(name, status="error", error=f"{type(e).__name__}: {e}"[:300])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _count_docs(raw: bytes):
    """Documents in a block of concatenated BSON (each starts with its own int32 length)."""
    n, i = 0, 0
    while i + 4 <= len(raw):
        i += int.from_bytes(raw[i:i + 4], "little")
        n += 1
    return n


def start_backup(admin):
    """Start a backup in the background. -> the listing (the new one shows as running)."""
    if not _lock():
        raise ApiError("A backup or restore is already running. Try again when it's finished.", 409)
    try:
        name = _new_name("manual")
        _write_meta(name, kind="manual", status="running", created_at=db.now(), by=admin.get("email"))
    except Exception:
        _unlock()
        raise
    audit(admin, "backup.create", name)

    def run():
        try:
            _dump(name, "manual", admin.get("email"))
        finally:
            _unlock()
    try:
        threading.Thread(target=run, name="backup", daemon=True).start()
    except Exception:
        _unlock()
        raise
    return listing()


# ---------- reading a backup ----------

def _manifest(tar):
    """The backup's manifest, checked. Read from the first entry, so a large archive isn't unpacked to find it."""
    try:
        first = tar.next()
        if first is None or first.name != "manifest.json" or not first.isfile() or first.size > 50 * 1024 * 1024:
            raise ValueError
        m = json_util.loads(tar.extractfile(first).read())
    except (tarfile.TarError, OSError, EOFError, ValueError, AttributeError):
        raise ApiError("This isn't a Reyoz backup (no manifest at the start of the file)", 422)
    if m.get("format") != FORMAT or not isinstance(m.get("collections"), dict):
        raise ApiError("This isn't a Reyoz backup", 422)
    if m.get("version", 0) > VERSION:
        raise ApiError("This backup was made by a newer version of the app. Update this server first.", 422)
    bad = [c for c in m["collections"] if not COLL_RE.match(c) or c.startswith(TMP) or c.startswith("system.")]
    if bad:
        raise ApiError(f"The backup has collections with names that aren't allowed: {', '.join(bad[:3])}", 422)
    return m


def read_manifest(path):
    with _open(path) as tar:
        return _manifest(tar)


def _open(path):
    try:
        return tarfile.open(path, "r:gz")
    except (tarfile.TarError, OSError, EOFError):
        raise ApiError("This file isn't a .tar.gz backup, or it's damaged", 422)


async def upload(request, admin):
    """Save an uploaded backup file (the request body, sent as it is) after checking it's a Reyoz backup."""
    name = _new_name("uploaded")
    path = _path(name)
    part = path.with_suffix(".part")
    size = 0
    try:
        with open(part, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                f.write(chunk)
        if not size:
            raise ApiError("The file is empty", 422)
        m = await run_in_threadpool(read_manifest, part)
        os.chmod(part, 0o600)
        part.replace(path)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    docs = sum(int(c.get("count") or 0) for c in m["collections"].values())
    _write_meta(name, kind="uploaded", status="ready", created_at=db.now(), made_at=m.get("created_at"), size=size,
                collections=len(m["collections"]), documents=docs, voices=m.get("voices", 0), by=admin.get("email"),
                source=m.get("server"))
    audit(admin, "backup.upload", name, {"size": size, "from": m.get("server"), "made_at": str(m.get("created_at"))})
    return listing()


# ---------- download links ----------

def _sig(name, exp):
    return hmac.new(security._master(), f"backup|{name}|{exp}".encode(), hashlib.sha256).hexdigest()[:40]


def download_link(name, admin):
    p = _path(name)
    if not p.exists():
        raise NotFound("No such backup")
    exp = int(time.time()) + LINK_S
    audit(admin, "backup.download", name)
    return {"url": f"/api/platform/backups/file/{name}?exp={exp}&sig={_sig(name, exp)}"}


def file_for(name, exp, sig):
    """The backup file for a signed link, or None."""
    try:
        exp = int(exp)
    except (TypeError, ValueError):
        return None
    if exp < time.time() or not hmac.compare_digest(sig or "", _sig(name, exp)):
        return None
    p = _path(name)
    return p if p.exists() else None


# ---------- restoring ----------

def _status(reset=False, **fields):
    p = _dir() / "restore.json"
    cur = {} if reset or not p.exists() else json.loads(p.read_text())
    cur.update(fields)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, default=str))
    tmp.replace(p)


def start_restore(name, admin):
    """Restore `name` in the background (a backup of the current data is made first)."""
    path = _path(name)
    if not path.exists():
        raise NotFound("No such backup")
    m = read_manifest(path)
    if not _lock():
        raise ApiError("A backup or restore is already running. Try again when it's finished.", 409)
    _status(reset=True, status="running", name=name, started_at=db.now(), by=admin.get("email"),
            step="Backing up the current data first")

    def run():
        try:
            safety = _new_name("before-restore")
            _write_meta(safety, kind="before-restore", status="running", created_at=db.now(), by=admin.get("email"))
            s = _dump(safety, "before-restore", admin.get("email"))
            if s.get("status") != "ready":
                raise RuntimeError("Couldn't back up the current data first, so nothing was restored: " + str(s.get("error")))
            result = _restore(path, m)
            _status(status="done", finished_at=db.now(), safety=safety, step=None, **result)
            audit(admin, "backup.restore", name, {"safety_backup": safety, **result})
        except Exception as e:
            traceback.print_exc()
            _status(status="error", finished_at=db.now(), step=None, error=f"{e}"[:400])
        finally:
            _unlock()
    try:
        threading.Thread(target=run, name="restore", daemon=True).start()
    except Exception:
        _unlock()
        raise
    return listing()


def _create_indexes(coll, specs, warnings):
    for spec in specs:
        spec = dict(spec)
        keys = list(spec.pop("key").items())
        try:
            coll.create_index(keys, **spec)
        except Exception as e:          # the app creates its own indexes again on start-up
            warnings.append(f"{coll.name}: index {spec.get('name')} not created ({e})"[:200])


def _drop_temp():
    for c in db.db.list_collection_names():
        if c.startswith(TMP):
            db.db.drop_collection(c)


def _restore(path, m):
    """Load every collection into a temporary one, check the counts, then swap them in. -> summary. Raises on any
    failure, leaving the live data untouched. Reads the archive once, front to back."""
    warnings, loaded, stage = [], {}, None
    _drop_temp()
    try:
        for cname in m["collections"]:
            db.db.create_collection(TMP + cname)
        with _open(path) as tar:
            for x in tar:
                if not x.isfile():
                    continue
                if x.name.startswith("collections/") and x.name.endswith(".bson"):
                    cname = x.name[len("collections/"):-len(".bson")]
                    if cname not in m["collections"] or cname in loaded:
                        continue          # not listed in the manifest: ignored
                    _status(step=f"Loading {cname}")
                    loaded[cname] = _load(tar.extractfile(x), db.db[TMP + cname])
                elif x.name.startswith("files/voices/"):
                    stage = stage or Path(tempfile.mkdtemp(prefix="voices-restore-", dir=config.DATA_DIR))
                    _stage_file(tar, x, stage)
        for cname, info in m["collections"].items():
            want, got = int(info.get("count") or 0), loaded.get(cname, 0)
            if want != got:
                raise RuntimeError(f"{cname}: the backup lists {want} documents but holds {got}. The file may be damaged.")
            _create_indexes(db.db[TMP + cname], info.get("indexes") or [], warnings)
    except Exception:
        _drop_temp()
        if stage:
            shutil.rmtree(stage, ignore_errors=True)
        raise
    _status(step="Switching to the restored data")
    for cname in m["collections"]:
        db.db[TMP + cname].rename(cname, dropTarget=True)
    emptied = [c for c in db.db.list_collection_names()
               if c not in m["collections"] and c not in SKIP and not c.startswith("system.") and not c.startswith(TMP)]
    for c in emptied:
        db.db.drop_collection(c)
    voices = _swap_voices(stage)
    _after_restore(warnings)
    return {"collections": len(m["collections"]), "documents": sum(loaded.values()), "emptied": emptied,
            "voices": voices, "warnings": warnings[:20]}


def _load(f, coll):
    n, batch = 0, []
    for doc in decode_file_iter(f, RAW):
        batch.append(doc)
        if len(batch) >= 1000:
            coll.insert_many(batch, ordered=False)
            n, batch = n + len(batch), []
    if batch:
        coll.insert_many(batch, ordered=False)
        n += len(batch)
    return n


def _stage_file(tar, x, stage):
    """Copy one files/voices/... entry into the staging folder, never outside it."""
    rel = x.name[len("files/voices/"):]
    root = stage.resolve()
    target = (stage / rel).resolve()
    if not rel or ".." in Path(rel).parts or not str(target).startswith(str(root) + os.sep):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tar.extractfile(x) as src, open(target, "wb") as dst:
        shutil.copyfileobj(src, dst)


def _swap_voices(stage):
    if stage is None:
        return 0
    old = config.DATA_DIR / f"voices-before-restore-{int(time.time())}"
    if VOICES.exists():
        VOICES.rename(old)
    stage.rename(VOICES)
    shutil.rmtree(old, ignore_errors=True)
    return sum(1 for p in VOICES.rglob("*") if p.is_file())


def _after_restore(warnings):
    """The app's own indexes (also made on start-up), and settings cached in this worker's memory."""
    from app.services import accounts, billing, mailer
    from app.utils import object_storage
    from app.http.controllers import twilio
    for ensure in (db.ensure_indexes, accounts.ensure_indexes, mailer.ensure_indexes, billing.ensure_indexes):
        try:
            ensure()
        except Exception as e:
            warnings.append(f"{ensure.__module__}: {e}"[:200])
    object_storage.forget()
    twilio.forget_creds()


def get_backup_file_or_404(name, exp, sig):
    path = file_for(name, exp, sig)
    if not path:
        raise NotFound("This download link has expired. Start the download again from Backups.")
    return path


def confirm_restore(name, confirm_text, user):
    if (confirm_text or "").strip().upper() != "RESTORE":
        raise ApiError("Type RESTORE to confirm", 422)
    return start_restore(name, user)

