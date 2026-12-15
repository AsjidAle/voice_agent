"""Deleting a business (organisation) from the platform admin, guarded by a second secret.

A platform admin login alone can't delete anything: every deletion is also confirmed with a secret. That's the
DELETION KEY when one is set (the person running the platform keeps it in a password manager; the server only
stores its SHA-256 fingerprint, PLATFORM_DELETE_KEY_HASH, so reading the server's settings doesn't reveal it; make
one with `python scripts/make_delete_key.py`), and otherwise the admin's own password, so a stolen session can't.

Protections:
  - the business's exact name must be typed as well;
  - 5 wrong secrets within an hour lock deletion for an hour; every wrong secret, lock and deletion is in the audit
    log and emailed to every platform admin;
  - the admin chooses: erase now (a hard delete, can't be undone), or schedule it, where the business is switched off
    at once and erased after DELETE_GRACE_DAYS (default 7), so a mistake can be undone with Restore in that window.
    A scheduled one can also be erased early. DELETE_GRACE_DAYS=0 always erases at once;
  - a business with a paying subscription is never deleted: cancel it first, so nobody is charged for it.

Erasing removes every record with the business's tenant_id (conversations, leads, calls, answers, pages, bookings,
usage, …), its files, and the user accounts that belonged only to it. Kept: the platform audit log, billing events,
referral and coupon-redemption records (accounting history). Deleting a single user is app/services/platform_users.py.
"""
import hashlib
import hmac
import logging
import os
import shutil
import threading
from datetime import timedelta

from app.services import accounts
from app.utils import config
from app.models import db

log = logging.getLogger(__name__)

MAX_TRIES, WINDOW = 5, timedelta(hours=1)
KEEP = {"platform_audit", "billing_events", "referrals", "coupon_redemptions", "tenants"}


class DeletionError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def key_hash():
    v = os.environ.get("PLATFORM_DELETE_KEY_HASH", "").strip().lower()
    return v.removeprefix("sha256:")


def grace_days():
    try:
        return max(0, min(90, int(os.environ.get("DELETE_GRACE_DAYS", "7"))))
    except ValueError:
        return 7


def enabled():
    return len(key_hash()) == 64


def fingerprint(key):
    return hashlib.sha256((key or "").strip().encode()).hexdigest()


def _alert(subject, body):
    """Email every platform admin (a deletion, or someone trying keys)."""
    from app.services import notify
    for u in accounts.users.find({"platform_admin": True, "disabled": {"$ne": True}}, {"email": 1}):
        try:
            notify.send({"_id": None}, "email", u["email"], subject, body, kind="account")
        except Exception:      # noqa: BLE001 - an alert must never block the action
            log.exception("deletion alert email failed")


def _attempts():
    return db.platform_settings.find_one({"_id": "delete_key_attempts"}) or {}


def confirm_with():
    """What deletions are confirmed with: "key" when a deletion key is set, else "password" (the admin's own)."""
    return "key" if enabled() else "password"


def check_key(secret, user, ip):
    """Raises DeletionError unless `secret` is right and deletion isn't locked. The secret is the deletion key when
    one is set, else the admin's own password."""
    now = db.now()
    a = _attempts()
    if a.get("locked_until") and a["locked_until"] > now:
        raise DeletionError(423, "Deleting is locked for an hour after too many wrong attempts.")
    what = "deletion key" if enabled() else "password"
    if enabled():
        ok = bool(secret) and hmac.compare_digest(fingerprint(secret), key_hash())
    else:
        u = accounts.users.find_one({"_id": user["_id"]}, {"password_hash": 1}) or {}
        if not u.get("password_hash"):
            raise DeletionError(409, "Your account has no password (it signs in with Google). Set one with Reset password "
                                     "on your user, or set a deletion key (scripts/make_delete_key.py).")
        ok = bool(secret) and accounts.check_password(secret, u["password_hash"])
    if ok:
        db.platform_settings.update_one({"_id": "delete_key_attempts"}, {"$set": {"fails": [], "locked_until": None}}, upsert=True)
        return
    fails = [t for t in (a.get("fails") or []) if t > now - WINDOW] + [now]
    upd = {"fails": fails[-MAX_TRIES * 2:]}
    locked = len(fails) >= MAX_TRIES
    if locked:
        upd["locked_until"] = now + WINDOW
    db.platform_settings.update_one({"_id": "delete_key_attempts"}, {"$set": upd}, upsert=True)
    who = f"{user.get('email')} from {ip}"
    _alert(f"{config.BRAND_NAME}: wrong {what} for a deletion" + (" (deleting locked)" if locked else ""),
           f"Someone signed in as {who} tried to delete something with a wrong {what}.\n\n"
           + ("Deleting is now locked for an hour.\n\n" if locked else "")
           + "If this wasn't you, change that account's password now and sign out its sessions.")
    raise DeletionError(423 if locked else 403, f"Wrong {what}." + (" Deleting is locked for an hour." if locked else ""))


def _paid_subscription(t):
    b = t.get("billing") or {}
    return bool(b.get("subscription_id")) and (b.get("provider") or "manual") != "manual" and \
        b.get("status") in ("active", "trialing", "past_due", "paused")


def schedule(tenant_id, confirm_name, key, user, ip, now=False):
    """-> the tenant's deletion record. Erases at once with now=True (a hard delete) or a grace period of 0."""
    t = db.tenants.find_one({"_id": tenant_id})
    if not t:
        raise DeletionError(404, "Organisation not found")
    if (confirm_name or "").strip() != (t.get("name") or "").strip():
        raise DeletionError(422, "Type the business's name exactly to confirm.")
    check_key(key, user, ip)
    if _paid_subscription(t):
        raise DeletionError(409, f"This business still has a paying subscription with {(t['billing'].get('provider') or '').title()}. "
                                 "Cancel it there first, so they aren't charged for an account that no longer exists.")
    days = 0 if now else grace_days()
    now = db.now()
    rec = {"scheduled_at": now, "purge_at": now + timedelta(days=days), "by": user.get("email"), "ip": ip,
           "was_suspended": bool(t.get("suspended"))}
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"deletion": rec, "suspended": True,
                                                         "suspended_reason": "Scheduled for deletion"}})
    accounts.sessions.delete_many({"tenant_id": tenant_id})      # nobody stays signed in to it
    _alert(f"{config.BRAND_NAME}: business scheduled for deletion",
           f"{user.get('email')} ({ip}) scheduled \"{t.get('name')}\" ({tenant_id}) for deletion.\n\n"
           + (f"It is switched off now and will be erased on {rec['purge_at']:%d %b %Y %H:%M} UTC. "
              "Restore it from Platform admin > Organisations before then to undo." if days else "It was erased at once."))
    if days == 0:
        purge(tenant_id)
    return rec


def erase_now(tenant_id, confirm_name, key, user, ip):
    """Erase a business that's scheduled for deletion without waiting for the end of its grace period."""
    t = db.tenants.find_one({"_id": tenant_id})
    if not t or not t.get("deletion"):
        raise DeletionError(404, "That business isn't scheduled for deletion")
    if (confirm_name or "").strip() != (t.get("name") or "").strip():
        raise DeletionError(422, "Type the business's name exactly to confirm.")
    check_key(key, user, ip)
    n = purge(tenant_id)
    _alert(f"{config.BRAND_NAME}: business erased", f"{user.get('email')} ({ip}) erased \"{t.get('name')}\" ({tenant_id}) "
                                                    "before the end of its grace period. It can't be restored.")
    return n


def restore(tenant_id):
    t = db.tenants.find_one({"_id": tenant_id})
    if not t or not t.get("deletion"):
        raise DeletionError(404, "That business isn't scheduled for deletion")
    if t["deletion"].get("was_suspended"):      # it was suspended before: keep it suspended
        db.tenants.update_one({"_id": tenant_id}, {"$unset": {"deletion": ""}})
    else:
        db.tenants.update_one({"_id": tenant_id}, {"$unset": {"deletion": "", "suspended": "", "suspended_reason": ""}})


def purge(tenant_id):
    """Erase a business and everything that belongs only to it."""
    t = db.tenants.find_one({"_id": tenant_id}, {"_id": 1})
    if not t:
        return 0
    user_ids = [m["user_id"] for m in accounts.memberships.find({"tenant_id": tenant_id}, {"user_id": 1})]
    try:                                # first: it reads the calls to find the copies in R2
        from app.services.voice import recording
        recording.delete_tenant(tenant_id)
    except Exception:      # noqa: BLE001 - files are best effort
        log.exception("call recordings for %s", tenant_id)
    n = 0
    for name in db.db.list_collection_names():
        if name in KEEP or name.startswith("system."):
            continue
        n += db.db[name].delete_many({"tenant_id": tenant_id}).deleted_count
    # people who belonged only to this business (never platform admins)
    for uid in user_ids:
        if accounts.memberships.count_documents({"user_id": uid}) == 0:
            u = accounts.users.find_one({"_id": uid}, {"platform_admin": 1})
            if u and not u.get("platform_admin"):
                for coll in (accounts.sessions, accounts.password_resets, accounts.invites):
                    coll.delete_many({"user_id": uid})
                db.db["email_codes"].delete_many({"_id": uid})
                accounts.users.delete_one({"_id": uid})
    try:
        from app.services.voice import clone
        clone.delete_tenant(tenant_id)
    except Exception:      # noqa: BLE001 - files are best effort; the records are what matter
        log.exception("voice clone files for %s", tenant_id)
    media = config.DATA_DIR / "media" / tenant_id
    if ".." not in tenant_id and media.is_dir():
        shutil.rmtree(media, ignore_errors=True)
    db.tenants.delete_one({"_id": tenant_id})
    log.warning("erased business %s (%d records)", tenant_id, n)
    return n


def purge_due():
    done = 0
    for t in db.tenants.find({"deletion.purge_at": {"$lte": db.now()}}, {"_id": 1}):
        purge(t["_id"])
        done += 1
    return done


_stop = threading.Event()


def start():
    """Erase businesses whose grace period is over: now, then every hour."""
    def loop():
        while not _stop.is_set():
            try:
                purge_due()
            except Exception:      # noqa: BLE001
                log.exception("scheduled business deletion")
            _stop.wait(3600)
    threading.Thread(target=loop, name="org-deletion", daemon=True).start()


def stop():
    _stop.set()


def deletion_settings():
    from app.utils.common import out

    attempts = db.platform_settings.find_one({"_id": "delete_key_attempts"}) or {}
    locked_until = attempts.get("locked_until")
    if not (locked_until and locked_until > db.now()):
        locked_until = None

    return out({
        "enabled": True,
        "confirm_with": confirm_with(),
        "grace_days": grace_days(),
        "locked_until": locked_until,
    })

