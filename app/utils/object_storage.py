"""Object storage for files that must be public and permanent, such as images in emails. Any S3-compatible store:

    disk   the default: files stay on this server, with a copy in the database (app/mailer.py store_image)
    r2     Cloudflare R2
    s3     Amazon S3, or another S3-compatible service (MinIO, Wasabi, Backblaze B2, ...) through its endpoint

The platform admin enters both R2 and S3 details and chooses which one is used (Platform admin -> File storage,
app/services/storage_admin.py). Secrets are stored encrypted. Without saved settings, the R2_* / S3_* values in
.env are used:

    R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET, R2_PUBLIC_URL
    S3_REGION, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY, S3_BUCKET, S3_PUBLIC_URL (optional on AWS), S3_ENDPOINT (only
    for services other than AWS)

Requests are signed with AWS Signature V4 using httpx, so no extra library is needed. Switching only changes where new
files go; moving the ones already uploaded is a separate, optional step (storage_admin.move_files)."""
import base64
import hashlib
import hmac
import os
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from app.models import db

PROVIDERS = ("disk", "r2", "s3")
FIELDS = {"r2": ("account_id", "access_key_id", "secret_access_key", "bucket", "public_url"),
          "s3": ("region", "access_key_id", "secret_access_key", "bucket", "public_url", "endpoint")}
REQUIRED = {"r2": ("account_id", "access_key_id", "secret_access_key", "bucket", "public_url"),
            "s3": ("region", "access_key_id", "secret_access_key", "bucket")}
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/._-]{0,500}$")
_cache = {"at": 0.0, "doc": None}


# ---------- settings ----------

def _fernet():
    from cryptography.fernet import Fernet
    from app.utils import security
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(security._master() + b"|storage").digest()))


def seal(secret):
    return _fernet().encrypt(secret.encode()).decode()


def unseal(sealed):
    if not sealed:
        return ""
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except Exception:            # sealed on another server (SESSION_SECRET differs): fall back to .env
        return ""


def saved():
    """The platform admin's saved settings document (cached 30 s)."""
    if _cache["doc"] is None or time.time() - _cache["at"] > 30:
        _cache.update(at=time.time(), doc=db.platform_settings.find_one({"_id": "storage"}) or {})
    return _cache["doc"]


def forget():
    _cache.update(at=0.0, doc=None)


def _env(provider, field):
    return os.environ.get(f"{provider.upper()}_{field.upper()}", "").strip()


def settings(provider, doc=None):
    """The provider's settings with the secret in clear: saved values first, .env for anything not saved."""
    doc = saved() if doc is None else doc
    mine = doc.get(provider) or {}
    out = {}
    for f in FIELDS[provider]:
        v = unseal(mine.get("secret_sealed")) if f == "secret_access_key" else (mine.get(f) or "")
        out[f] = (v or _env(provider, f)).strip()
    return out


def complete(provider, s=None):
    if provider == "disk":
        return True
    s = settings(provider) if s is None else s
    return all(s.get(f) for f in REQUIRED[provider])


def active():
    """-> "disk" | "r2" | "s3": the admin's choice when its details are complete; with nothing saved, R2 then S3
    from .env; else this server's disk."""
    choice = saved().get("active")
    if choice in PROVIDERS:
        return choice if complete(choice) else "disk"
    for p in ("r2", "s3"):
        if complete(p):
            return p
    return "disk"


def configured():
    """True when files go to R2 or S3 rather than this server's disk."""
    return active() != "disk"


# ---------- addresses ----------

def _target(provider, s, key):
    """-> (scheme, host, path, signing region) for `key` in the provider's bucket."""
    if provider == "r2":
        return "https", f"{s['account_id']}.r2.cloudflarestorage.com", f"/{s['bucket']}/{key}", "auto"
    if s["endpoint"]:                                   # MinIO, Wasabi, B2...: path style on their endpoint
        u = urlparse(s["endpoint"] if "://" in s["endpoint"] else "https://" + s["endpoint"])
        return u.scheme or "https", u.netloc, f"/{s['bucket']}/{key}", s["region"] or "us-east-1"
    if "." in s["bucket"]:                              # dots break the bucket's https certificate: path style
        return "https", f"s3.{s['region']}.amazonaws.com", f"/{s['bucket']}/{key}", s["region"]
    return "https", f"{s['bucket']}.s3.{s['region']}.amazonaws.com", f"/{key}", s["region"]


def public_base(provider, s=None):
    """The public address files are served from: the admin's (a custom domain or CDN), else the bucket's own
    address on AWS. R2 and other services need it set."""
    s = settings(provider) if s is None else s
    if s.get("public_url"):
        return s["public_url"].rstrip("/")
    if provider == "s3" and not s["endpoint"] and s["bucket"] and s["region"]:
        scheme, host, path, _ = _target("s3", s, "")
        return f"{scheme}://{host}{path.rstrip('/')}"
    return ""


def public_hosts():
    """Hostnames our uploaded files are served from, for every provider with details (not only the active one:
    emails sent before a switch still point at the old one)."""
    return {(urlparse(public_base(p)).hostname or "").lower() for p in ("r2", "s3")} - {""}


# ---------- requests ----------

def _sign(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signed_headers(method, host, path, body: bytes, access_key, secret_key, now=None, region="auto"):
    """AWS Signature V4 headers for one request (path already URL-safe)."""
    now = now or datetime.now(timezone.utc)
    amz_date, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(body).hexdigest()
    canonical = "\n".join([method, path, "", f"host:{host}", f"x-amz-content-sha256:{payload_hash}", f"x-amz-date:{amz_date}", "",
                           "host;x-amz-content-sha256;x-amz-date", payload_hash])
    scope = f"{day}/{region}/s3/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = _sign(_sign(_sign(_sign(("AWS4" + secret_key).encode(), day), region), "s3"), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return {"x-amz-date": amz_date, "x-amz-content-sha256": payload_hash,
            "Authorization": f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders=host;x-amz-content-sha256;x-amz-date, Signature={sig}"}


def _request(method, provider, s, key, data=b"", extra=None):
    if not KEY_RE.match(key) or ".." in key:
        raise ValueError("File names can only use letters, digits, / . _ -")
    scheme, host, path, region = _target(provider, s, key)
    headers = signed_headers(method, host, path, data, s["access_key_id"], s["secret_access_key"], region=region)
    headers.update(extra or {})
    return httpx.request(method, f"{scheme}://{host}{path}", content=data or None, headers=headers, timeout=30)


def _why(r):
    code = re.search(r"<Code>([^<]+)</Code>", r.text or "")
    return f"HTTP {r.status_code}" + (f" {code.group(1)}" if code else "")


def put(key, data: bytes, content_type, provider=None, s=None):
    """Upload `data` as `key` (letters, digits, / . _ - only) to the active store. -> its public https address."""
    provider = provider or active()
    if provider == "disk":
        raise RuntimeError("No object storage is in use")
    s = settings(provider) if s is None else s
    r = _request("PUT", provider, s, key, data, {"Content-Type": content_type,
                                                 "Cache-Control": "public, max-age=31536000, immutable"})
    if r.status_code >= 300:
        raise RuntimeError(f"Upload to {provider.upper()} failed ({_why(r)})")
    return f"{public_base(provider, s)}/{key}"


def get(key, provider, s=None):
    """A file's bytes, read with the store's keys (works whether or not the bucket is public)."""
    s = settings(provider) if s is None else s
    r = _request("GET", provider, s, key)
    if r.status_code != 200:
        raise RuntimeError(f"Read from {provider.upper()} failed ({_why(r)})")
    return r.content


def delete(key, provider=None, s=None):
    provider = provider or active()
    s = settings(provider) if s is None else s
    r = _request("DELETE", provider, s, key)
    if r.status_code >= 300 and r.status_code != 404:
        raise RuntimeError(f"Delete from {provider.upper()} failed ({_why(r)})")


# ---------- private files (CVs) ----------
# The bucket above is public (images in emails load from it). Private files go to R2_PRIVATE_BUCKET / S3_PRIVATE_BUCKET
# when that's set (same account and keys, a bucket with public access off); otherwise to the same bucket under a long
# random name that is never shown anywhere. Either way they're read back only through the server, with the keys.

def private_target():
    """-> (provider, settings) to store a private file in, or (None, None) when files stay on this server."""
    p = active()
    if p == "disk":
        return None, None
    s = dict(settings(p))
    b = _env(p, "private_bucket")
    if b:
        s["bucket"] = b
    return p, s


def target_for(provider, bucket):
    """The settings to reach a file stored earlier in `bucket` (the keys may have been changed since; the bucket stays)."""
    s = dict(settings(provider))
    s["bucket"] = bucket or s["bucket"]
    return s


def put_private(key, data: bytes, content_type, provider, s):
    r = _request("PUT", provider, s, key, data, {"Content-Type": content_type, "Cache-Control": "private, no-store"})
    if r.status_code >= 300:
        raise RuntimeError(f"Upload to {provider.upper()} failed ({_why(r)})")


PIXEL = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                      "1f15c4890000000d49444154789c6360f8cff00f0004ff02fea7d5a3ee0000000049454e44ae426082")


def check(provider, s):
    """Upload a 1-pixel image, load it from the public address, delete it. -> (ok, message)."""
    if not complete(provider, s):
        missing = [f.replace("_", " ") for f in REQUIRED[provider] if not s.get(f)]
        return False, "Fill in: " + ", ".join(missing)
    if not public_base(provider, s):
        return False, "Fill in the public address (the bucket's custom domain or public URL)"
    key = f"checks/reyoz-check-{int(time.time())}.png"
    try:
        url = put(key, PIXEL, "image/png", provider, s)
    except Exception as e:   # bad status, unreachable host, malformed endpoint
        hint = {"r2": "Check the account ID, the access key and secret, and that the token can write to this bucket.",
                "s3": "Check the region, the access key and secret, and that the key may write to this bucket (s3:PutObject)."}
        return False, f"{e if isinstance(e, RuntimeError) else 'Could not reach the storage service'}. {hint[provider]}"
    try:
        loaded = False
        for _ in range(4):          # a new custom domain can take a moment
            try:
                g = httpx.get(url, timeout=10)
                if g.status_code == 200 and g.content == PIXEL:
                    loaded = True
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1.5)
        if not loaded:
            return False, (f"Uploaded, but {url} didn't load publicly. Images in emails need public read access: "
                           + ("connect a custom domain or turn on the r2.dev address for the bucket, and make sure "
                              "the public address matches it." if provider == "r2" else
                              "allow public reads of the bucket (bucket policy), or put CloudFront in front of it and "
                              "use that address."))
        return True, "Uploaded, loaded from " + public_base(provider, s) + ", and removed again"
    finally:
        try:
            delete(key, provider, s)
        except Exception:   # the check's own file: leaving it behind is harmless
            pass
