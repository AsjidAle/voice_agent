"""Lockouts after wrong passwords or codes, kept in the database: they survive restarts and hold across workers.

Checked BEFORE the password or code is: once a key is locked, even the right password waits, so guessing can't go on
in the background. Emails without an account are counted the same way, so a lock never tells anyone whether an email
is registered.

    acct:<sha256(email)>   10 wrong passwords in 15 minutes  -> locked 15 minutes
    ip:<address>           30 wrong passwords in 15 minutes  -> locked 15 minutes
    2fa:<user id>           5 wrong two-step codes in 15 min -> locked 15 minutes   (app/twofa.py)

A successful login clears its account's count (not the address's); a password reset clears the account's lock too.
"""
import hashlib
from datetime import timedelta

from fastapi import HTTPException
from pymongo import ReturnDocument

from . import db

failures = db.db.login_failures      # {_id: key, fails: [datetime], locked_until?, expires_at}
WINDOW = timedelta(minutes=15)
RULES = {"acct": (10, timedelta(minutes=15)), "ip": (30, timedelta(minutes=15)), "2fa": (5, timedelta(minutes=15))}


def account_key(email):
    return "acct:" + hashlib.sha256((email or "").strip().lower().encode()).hexdigest()


def address_key(ip):
    return "ip:" + (ip or "unknown")


def check(*keys, what="attempts"):
    """Raise 429 when any key is locked."""
    now = db.now()
    for d in failures.find({"_id": {"$in": list(keys)}, "locked_until": {"$gt": now}}, {"locked_until": 1}):
        mins = max(1, int((d["locked_until"] - now).total_seconds() // 60) + 1)
        raise HTTPException(429, f"Too many wrong {what}. Try again in {mins} minute{'s' if mins != 1 else ''}"
                                 + (", or reset your password." if what == "attempts" else "."))


def failed(*keys):
    """Count one failure for each key; lock the ones over their limit."""
    now = db.now()
    for key in keys:
        limit, lock = RULES[key.split(":", 1)[0]]
        d = failures.find_one_and_update(
            {"_id": key}, {"$push": {"fails": {"$each": [now], "$slice": -(limit * 2)}},
                           "$set": {"expires_at": now + timedelta(days=1)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        if sum(1 for t in d.get("fails") or [] if t > now - WINDOW) >= limit:
            failures.update_one({"_id": key}, {"$set": {"locked_until": now + lock, "fails": []}})


def cleared(*keys):
    failures.delete_many({"_id": {"$in": list(keys)}})


def ensure_indexes():
    failures.create_index("expires_at", expireAfterSeconds=0)
