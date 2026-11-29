"""File storage (Platform admin -> File storage): where public files such as images in emails are kept. The admin
saves Cloudflare R2 and Amazon S3 details (secrets encrypted) and chooses which one is used, or this server's disk.
A store is checked end to end (upload, load from its public address, delete) before it's switched on.
The storage itself is app/object_storage.py."""
import re

from .. import db, object_storage as st
from ..api.base import ApiError
from .common import audit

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
            "updated_at": doc.get("updated_at")}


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
