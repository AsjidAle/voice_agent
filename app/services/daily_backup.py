"""The daily backup: a full backup (the same .tar.gz as Platform admin -> Backups, so it restores from there), the
last BACKUP_KEEP (7) of them kept on the server, and an encrypted copy emailed to BACKUP_EMAIL, off the server.

    python -m app.services.daily_backup        (cron on the server runs it each night: deploy/hetzner/setup-backups.sh)

The emailed copy is encrypted: it holds every customer's data and the password hashes, and a mailbox is no place for
that in the clear. AES-256-GCM with a key made from BACKUP_PASSPHRASE (scrypt), which only the server's settings and
the owner's own machine hold. To use one:
    .venv/bin/python scripts/decrypt_backup.py reyoz-backup-...-daily.tar.gz.enc     -> the .tar.gz
then Platform admin -> Backups -> Upload a backup -> Restore. A backup too big to email (BACKUP_EMAIL_MAX_MB, 9) is
still made and kept: the email says so, and it downloads from Platform admin -> Backups.
If the backup fails, the email says FAILED instead, and the command exits with 1 (so cron's log shows it too).
Without BACKUP_PASSPHRASE nothing is emailed in the clear: the email only reports the backup.
Sent straight through Brevo (Resend if that fails), not the mail queue: the queue lives in the database, and a
backup doesn't belong in there."""
import base64
import json
import os
import secrets
import sys
import time

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from app.utils import config
from app.models import db
from app.services import backups

MAGIC = b"REYOZBK1"                 # file layout: MAGIC, 16-byte salt, 12-byte nonce, AES-GCM ciphertext + tag
KEEP = max(1, int(os.environ.get("BACKUP_KEEP", "7")))
TO = os.environ.get("BACKUP_EMAIL", "").strip()
PASSPHRASE = os.environ.get("BACKUP_PASSPHRASE", "")
EMAIL_MAX = int(float(os.environ.get("BACKUP_EMAIL_MAX_MB", "9")) * 1_000_000)


# ---------- encryption (the same as scripts/decrypt_backup.py reads) ----------

def _key(passphrase, salt):
    return Scrypt(salt=salt, length=32, n=2 ** 15, r=8, p=1).derive(passphrase.encode())


def encrypt(data: bytes, passphrase: str) -> bytes:
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    return MAGIC + salt + nonce + AESGCM(_key(passphrase, salt)).encrypt(nonce, data, MAGIC)


def decrypt(blob: bytes, passphrase: str) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("not an encrypted Reyoz backup")
    salt, nonce, body = blob[8:24], blob[24:36], blob[36:]
    return AESGCM(_key(passphrase, salt)).decrypt(nonce, body, MAGIC)     # wrong passphrase or damage: InvalidTag


# ---------- sending ----------

def _send(to, subject, text, attachment=None):
    """attachment: (filename, bytes). Brevo, then Resend. -> the service that took it; raises when none did."""
    errors = []
    b64 = base64.b64encode(attachment[1]).decode() if attachment else None
    if config.BREVO_API_KEY and config.SMTP_FROM:
        payload = {"sender": {"name": config.BRAND_NAME, "email": config.SMTP_FROM}, "to": [{"email": to}],
                   "subject": subject, "textContent": text}
        if attachment:
            payload["attachment"] = [{"name": attachment[0], "content": b64}]
        r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=60,
                       headers={"api-key": config.BREVO_API_KEY, "accept": "application/json"})
        if r.status_code < 300:
            return "brevo"
        errors.append(f"Brevo {r.status_code}: {r.text[:200]}")
    if config.RESEND_API_KEY and config.RESEND_FROM:
        payload = {"from": f"{config.BRAND_NAME} <{config.RESEND_FROM}>", "to": [to], "subject": subject, "text": text}
        if attachment:
            payload["attachments"] = [{"filename": attachment[0], "content": b64}]
        r = httpx.post("https://api.resend.com/emails", json=payload, timeout=60,
                       headers={"Authorization": f"Bearer {config.RESEND_API_KEY}"})
        if r.status_code < 300:
            return "resend"
        errors.append(f"Resend {r.status_code}: {r.text[:200]}")
    raise RuntimeError(" | ".join(errors) or "no mail service is set up (BREVO_API_KEY or RESEND_API_KEY)")


# ---------- keeping the last few ----------

def prune(keep=KEEP):
    """Remove daily backups beyond the newest `keep` (manual and uploaded ones are never touched). -> removed names."""
    metas = []
    for p in backups._dir().glob("reyoz-backup-*-daily.tar.gz.json"):
        try:
            metas.append(json.loads(p.read_text()))
        except ValueError:
            continue
    ready = sorted((m for m in metas if m.get("status") == "ready"), key=lambda m: m["name"], reverse=True)
    old = ready[keep:] + [m for m in metas if m.get("status") == "error"]
    for m in old:
        (backups._dir() / m["name"]).unlink(missing_ok=True)
        backups._meta_path(m["name"]).unlink(missing_ok=True)
    return [m["name"] for m in old]


# ---------- the run ----------

def run(to=TO, passphrase=PASSPHRASE):
    """Make, keep and send today's backup. -> {"ok", "name", ...}; never raises (cron)."""
    day = time.strftime("%Y-%m-%d", time.gmtime())
    if not backups._lock():
        return _failed(to, day, "another backup or restore is running")
    try:
        name = backups._new_name("daily")
        backups._write_meta(name, kind="daily", status="running", created_at=db.now(), by="daily backup")
        meta = backups._dump(name, "daily", "daily backup")
    except Exception as e:      # noqa: BLE001 - reported by email
        return _failed(to, day, f"{type(e).__name__}: {e}")
    finally:
        backups._unlock()
    if meta.get("status") != "ready":
        return _failed(to, day, meta.get("error") or "the backup didn't finish")
    removed = prune()
    path = backups._dir() / name
    size_mb = path.stat().st_size / 1e6
    summary = (f"Backup {name}\nMade {meta.get('made_at')} UTC on {config.PUBLIC_URL}\n"
               f"{meta.get('documents')} records in {meta.get('collections')} collections, {meta.get('voices')} voice files, "
               f"{size_mb:.1f} MB.\nKept on the server: the last {KEEP} daily backups (Platform admin -> Backups).")
    out = {"ok": True, "name": name, "documents": meta.get("documents"), "mb": round(size_mb, 2), "removed": removed}
    if not to:
        out["emailed"] = "no BACKUP_EMAIL set"
        return out
    attachment, note = None, ""
    if not passphrase:
        note = "\n\nNot attached: BACKUP_PASSPHRASE isn't set on the server, and a backup is never emailed unencrypted."
    else:
        blob = encrypt(path.read_bytes(), passphrase)
        if len(blob) > EMAIL_MAX:
            note = (f"\n\nNot attached: {len(blob) / 1e6:.1f} MB is over the {EMAIL_MAX / 1e6:.0f} MB limit for email. "
                    "Download it from Platform admin -> Backups.")
        else:
            attachment = (name + ".enc", blob)
            note = ("\n\nAttached, encrypted (AES-256-GCM, with your backup passphrase). To restore:\n"
                    f"  1. .venv/bin/python scripts/decrypt_backup.py {name}.enc\n"
                    "  2. Platform admin -> Backups -> Upload a backup -> Restore")
    try:
        out["emailed"] = _send(to, f"{config.BRAND_NAME} daily backup {day} ({meta.get('documents')} records)",
                               summary + note, attachment)
    except Exception as e:      # noqa: BLE001 - the backup is made and kept; only the email failed
        out.update(ok=False, email_error=str(e)[:300])
    return out


def _failed(to, day, why):
    out = {"ok": False, "error": why}
    if to:
        try:
            _send(to, f"{config.BRAND_NAME} daily backup {day} FAILED",
                  f"Tonight's backup on {config.PUBLIC_URL} didn't work:\n\n{why}\n\n"
                  "Look at /var/log/reyoz-backup.log on the server, or make one from Platform admin -> Backups.")
        except Exception as e:      # noqa: BLE001
            out["email_error"] = str(e)[:300]
    return out


if __name__ == "__main__":
    result = run()
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), json.dumps(result, default=str))
    sys.exit(0 if result.get("ok") else 1)
