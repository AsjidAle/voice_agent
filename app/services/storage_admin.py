"""File storage (Platform admin -> File storage): where public files such as images in emails are kept. The admin
saves Cloudflare R2 and Amazon S3 details (secrets encrypted) and chooses which one is used, or this server's disk.
A store is checked end to end (upload, load from its public address, delete) before it's switched on.

Switching only changes where new files go. Moving the files already uploaded is optional (move_files): each image
that emails still point at is copied to the store in use, and the addresses in templates, campaigns, messages, the
video-poster cache and the email settings are rewritten. The old copies are never deleted, so emails already sent
keep their images. Image names are their content's SHA-1, so copying the same file twice is harmless.
The storage itself is app/object_storage.py."""
import re

import httpx

from app.models import db
from app.utils import object_storage as st
from app.http.controllers.base import ApiError
from app.utils.common import audit

LIMITS = {"account_id": r"[0-9a-fA-F]{32}", "region": r"[a-z0-9-]{2,32}", "bucket": r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]",
          "access_key_id": r"[A-Za-z0-9+/=_-]{8,128}"}
LABELS = {"account_id": "Account ID", "region": "Region", "bucket": "Bucket", "access_key_id": "Access key ID",
          "secret_access_key": "Secret access key", "public_url": "Public address", "endpoint": "Endpoint"}
NAMES = {"disk": "this server", "r2": "Cloudflare R2", "s3": "Amazon S3"}


def _provider_view(p, doc):
    mine, s = doc.get(p) or {}, st.settings(p, doc)
    secret = s["secret_access_key"]
    return {**{f: s[f] for f in st.FIELDS[p] if f != "secret_access_key"},
            "secret_hint": ("•" * 8 + secret[-4:]) if secret else "",
            "from_env": [f for f in st.FIELDS[p] if s[f] and not (mine.get("secret_sealed") if f == "secret_access_key" else mine.get(f))],
            "complete": st.complete(p, s), "public_base": st.public_base(p, s)}


def view():
    doc = st.saved()
    return {"active": st.active(), "chosen": doc.get("active"), "names": NAMES,
            "providers": {p: _provider_view(p, doc) for p in ("r2", "s3")},
            "existing": existing_files(), "updated_at": doc.get("updated_at")}


def _clean(p, incoming, old):
    """-> the provider's entry to save. An empty secret keeps the saved one, and a store sent with nothing filled in
    keeps all its saved details (a caller that only sends the other store doesn't wipe this one)."""
    if not any(str(v or "").strip() for v in (incoming or {}).values()):
        return dict(old)
    out = {}
    for f in st.FIELDS[p]:
        v = re.sub(r"\s+", "", str((incoming or {}).get(f) or ""))
        if f == "secret_access_key":
            out["secret_sealed"] = st.seal(v) if v else old.get("secret_sealed")
            continue
        if v and f in LIMITS and not re.fullmatch(LIMITS[f], v):
            raise ApiError(f"{NAMES[p]}: the {LABELS[f].lower()} doesn't look right", 422)
        if v and f in ("public_url", "endpoint"):
            v = v.rstrip("/")
            if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{2,5})?(/[A-Za-z0-9._~/-]*)?", v):
                raise ApiError(f"{NAMES[p]}: the {LABELS[f].lower()} must be a full address, e.g. https://media.example.com", 422)
            if f == "public_url" and not v.startswith("https://"):
                raise ApiError(f"{NAMES[p]}: the public address must start with https:// (email apps don't load http images)", 422)
        out[f] = v
    return out


def save(active, r2, s3, admin):
    """Save both stores' details and switch to `active` ("disk" | "r2" | "s3"), checked end to end first."""
    if active not in st.PROVIDERS:
        raise ApiError("Choose where files are kept", 422)
    old = db.platform_settings.find_one({"_id": "storage"}) or {}
    doc = {"_id": "storage", "active": active,
           "r2": _clean("r2", r2, old.get("r2") or {}), "s3": _clean("s3", s3, old.get("s3") or {})}
    if active != "disk":
        ok, msg = st.check(active, st.settings(active, doc))
        if not ok:
            raise ApiError(f"{NAMES[active]} isn't working yet, so nothing was changed. {msg}", 422)
    db.platform_settings.replace_one({"_id": "storage"}, {**doc, "updated_at": db.now(), "updated_by": admin["_id"]}, upsert=True)
    st.forget()
    audit(admin, "storage.save", "storage", {"active": active, "previous": old.get("active")})
    return view()


def test(provider):
    """Check a store with its saved details without switching to it. -> {ok, message}."""
    if provider not in ("r2", "s3"):
        raise ApiError("Choose R2 or S3", 422)
    ok, msg = st.check(provider, st.settings(provider))
    return {"ok": ok, "message": msg}


# ---------- moving the files already uploaded (optional) ----------

FILE = r"[0-9a-f]{40}\.(?:png|jpg|gif|webp)"
# where email images are referenced: (collection, query, fields to look in; None = the whole document)
SOURCES = [("mail_templates", {}, None), ("mail_campaigns", {}, None),
           ("mail_messages", {"snapshot": {"$exists": True}}, ["snapshot"]), ("mail_posters", {}, ["url"]),
           ("platform_settings", {"_id": "mailer"}, None)]


def _patterns():
    """-> [(place, regex with a `name` group)]: R2 and S3 by their public addresses, then this server."""
    out = []
    for p in ("r2", "s3"):
        base = st.public_base(p)
        if base:
            out.append((p, re.compile(re.escape(base) + r"/mail/(?P<name>" + FILE + ")")))
    from app.utils import email_template
    site = re.escape(email_template.site().rstrip("/"))   # this server: relative, or on the site's own address
    out.append(("disk", re.compile(r"(?:" + site + r"|(?<![\w.:/-]))/media/mail/(?P<name>" + FILE + ")")))
    return out


def _walk(v, fn):
    if isinstance(v, str):
        return fn(v)
    if isinstance(v, list):
        return [_walk(x, fn) for x in v]
    if isinstance(v, dict):
        return {k: _walk(x, fn) for k, x in v.items()}
    return v


def _docs(only_admin_visible=False):
    """(collection, document) for every place an image can be referenced. only_admin_visible skips the messages."""
    for cname, query, fields in SOURCES:
        if only_admin_visible and cname == "mail_messages":
            continue
        proj = None if fields is None else {f: 1 for f in fields}
        for doc in db.db[cname].find(query, proj):
            yield cname, fields, doc


def _found(only_admin_visible=False):
    """-> {name: (place, address)} for every email image referenced anywhere, by where it is now."""
    pats, out = _patterns(), {}

    def look(text):
        for place, rx in pats:
            for m in rx.finditer(text):
                out.setdefault((place, m["name"]), m.group(0))
        return text
    for _c, _f, doc in _docs(only_admin_visible):
        _walk({k: v for k, v in doc.items() if k != "_id"}, look)
    return out


def existing_files():
    """-> {"disk": n, "r2": n, "s3": n}: images used in email templates, campaigns and settings, by where they are."""
    counts = {"disk": 0, "r2": 0, "s3": 0}
    for place, _name in _found(only_admin_visible=True):
        counts[place] += 1
    return counts


def _read(place, name, address):
    if place == "disk":
        doc = db.media_files.find_one({"_id": f"/media/mail/{name}"})
        if doc:
            return bytes(doc["data"])
        from app.http.controllers.branding import MEDIA_DIR
        return (MEDIA_DIR / "mail" / name).read_bytes()
    try:
        return st.get(f"mail/{name}", place)
    except Exception:                    # its keys are gone: the public address may still work
        r = httpx.get(address, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"not found there any more (HTTP {r.status_code})")
        return r.content


def _write(target, name, data):
    from app.services import mailer
    if target == "disk":
        return mailer.keep_on_server(name, data)
    return st.put(f"mail/{name}", data, mailer.IMAGE_TYPES[name.rsplit(".", 1)[1]], provider=target)


def move_files(admin):
    """Copy every referenced email image that isn't in the store in use into it, and point the references at the
    copies. The originals stay. -> {target, found, moved, failed, updated, existing}."""
    target = st.active()
    pats = [(p, rx) for p, rx in _patterns() if p != target]
    todo = {}
    for (place, name), address in _found().items():
        if place != target:
            todo.setdefault(name, (place, address))
    moved, failed = {}, []
    for name, (place, address) in todo.items():
        try:
            moved[name] = _write(target, name, _read(place, name, address))
        except Exception as e:
            failed.append(f"{name[:12]}… ({NAMES[place]}): {e}"[:200])

    def swap(text):
        for _p, rx in pats:
            text = rx.sub(lambda m: moved.get(m["name"], m.group(0)), text)
        return text
    updated = {}
    if moved:
        for cname, fields, doc in _docs():
            body = {k: v for k, v in doc.items() if k != "_id"}
            new = _walk(body, swap)
            changed = {k: v for k, v in new.items() if v != body.get(k)}
            if changed:
                db.db[cname].update_one({"_id": doc["_id"]}, {"$set": changed})
                updated[cname] = updated.get(cname, 0) + 1
    audit(admin, "storage.move", "storage", {"target": target, "moved": len(moved), "failed": len(failed)})
    return {"target": target, "found": len(todo), "moved": len(moved), "failed": failed[:20], "updated": updated,
            "existing": existing_files()}
