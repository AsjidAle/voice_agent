"""Cloudflare R2 (S3-compatible object storage, 10 GB free) for files that must be public and permanent, such as
images in emails. Uploads are signed with AWS Signature V4 using httpx, so no extra library is needed.

    R2_ACCOUNT_ID         Cloudflare account id (R2 › Overview)
    R2_ACCESS_KEY_ID      R2 › Manage API tokens › an "Object Read & Write" token for the bucket
    R2_SECRET_ACCESS_KEY
    R2_BUCKET             e.g. reyoz-media
    R2_PUBLIC_URL         the bucket's public address: a custom domain such as https://media.reyoz.com
                          (recommended for email) or the bucket's https://pub-….r2.dev address
Without these, files stay on the server's disk with a copy in the database (app/mailer.py store_image)."""
import hashlib
import hmac
import os
from datetime import datetime, timezone

import httpx


def _env(name):
    return os.environ.get(name, "").strip()


def configured():
    return all(_env(n) for n in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_PUBLIC_URL"))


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


def put(key, data: bytes, content_type):
    """Upload `data` as `key` (letters, digits, / . _ - only). -> its public https address."""
    host = f"{_env('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"
    path = f"/{_env('R2_BUCKET')}/{key}"
    headers = signed_headers("PUT", host, path, data, _env("R2_ACCESS_KEY_ID"), _env("R2_SECRET_ACCESS_KEY"))
    headers.update({"Content-Type": content_type, "Cache-Control": "public, max-age=31536000, immutable"})
    r = httpx.put(f"https://{host}{path}", content=data, headers=headers, timeout=30)
    if r.status_code >= 300:
        raise RuntimeError(f"R2 upload failed ({r.status_code}): {r.text[:200]}")
    return f"{_env('R2_PUBLIC_URL').rstrip('/')}/{key}"


def delete(key):
    host = f"{_env('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"
    path = f"/{_env('R2_BUCKET')}/{key}"
    headers = signed_headers("DELETE", host, path, b"", _env("R2_ACCESS_KEY_ID"), _env("R2_SECRET_ACCESS_KEY"))
    r = httpx.delete(f"https://{host}{path}", headers=headers, timeout=30)
    if r.status_code >= 300:
        raise RuntimeError(f"R2 delete failed ({r.status_code}): {r.text[:200]}")
