"""Two-step login for platform admins: a 6-digit code from an authenticator app (TOTP, RFC 6238: Google
Authenticator, 1Password, Authy, Microsoft Authenticator...).

The platform admin's APIs need a session on which the code was entered (session.mfa, auth.platform_admin); the
password alone still opens the business dashboard. A session stays verified for its life (30 days); each code works
once. Setting it up also needs a code emailed to the account, so someone who only has the password can't register
their own phone. The secret is stored encrypted (it needs the same SESSION_SECRET to open).

Lost phone or a new SESSION_SECRET: on the server,
    docker compose --env-file /srv/reyoz/compose.env exec app python -m app.twofa reset EMAIL
then log in and set it up again. PLATFORM_ADMIN_2FA=0 switches the requirement off (emergencies only).
"""
import base64
import hashlib
import hmac
import os
import secrets
import struct
import sys
import time
from datetime import timedelta
from urllib.parse import quote

from fastapi import HTTPException

from . import accounts, config, db, login_guard

STEP, DIGITS, DRIFT = 30, 6, 1          # 30-second codes, 6 digits, one step either side for clock drift
SETUP_MINUTES, SETUP_TRIES = 15, 5


def required():
    return os.environ.get("PLATFORM_ADMIN_2FA", "1").strip() != "0"


def _fernet():
    from cryptography.fernet import Fernet
    from . import security
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(security._master() + b"|totp").digest()))


def _seal(secret):
    return _fernet().encrypt(secret.encode()).decode()


def _unseal(sealed):
    try:
        return _fernet().decrypt(sealed.encode()).decode() if sealed else None
    except Exception:            # sealed with another SESSION_SECRET
        return None


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def code_at(secret, counter):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    return str((struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** DIGITS).zfill(DIGITS)


def match(secret, code, after=-1, now=None):
    """-> the time step the code belongs to, or None. Never a step at or before `after`: a code works once."""
    code = "".join(c for c in str(code or "") if c.isdigit())
    if len(code) != DIGITS:
        return None
    t = int((now if now is not None else time.time()) // STEP)
    for step in range(t - DRIFT, t + DRIFT + 1):
        if step > after and hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def uri(email, secret):
    brand = quote(config.BRAND_NAME)
    return f"otpauth://totp/{brand}:{quote(email)}?secret={secret}&issuer={brand}&digits={DIGITS}&period={STEP}"


def status(user, session):
    return {"enabled": bool(user.get("totp_sealed")), "required": bool(user.get("platform_admin")) and required(),
            "verified": bool(session.get("mfa"))}


def start_setup(user):
    """A new secret (not in use yet) and a code emailed to the account. -> {secret, uri, email}"""
    from . import email_template, notify, security
    if user.get("totp_sealed"):
        raise HTTPException(409, "Two-step login is already set up. For a new phone, reset it first (deploy/aws/README.md).")
    if not security.limiter.allow(f"2fa-setup:{user['_id']}", 3 / 600, burst=3):
        raise HTTPException(429, "Too many setup emails. Try again in a few minutes.")
    secret, code = new_secret(), f"{secrets.randbelow(10 ** 6):06d}"
    accounts.users.update_one({"_id": user["_id"]}, {"$set": {"totp_setup": {
        "secret_sealed": _seal(secret), "code_hash": hashlib.sha256(code.encode()).hexdigest(),
        "expires_at": db.now() + timedelta(minutes=SETUP_MINUTES), "tries": 0}}})
    text = (f"Your code to set up two-step login for {config.BRAND_NAME} is:\n\n    {code}\n\n"
            f"It works for {SETUP_MINUTES} minutes. If you didn't ask for this, someone may know your password: "
            f"change it now.\n\n{config.BRAND_NAME}")
    notify.send({"_id": None}, "email", user["email"], f"{code} is your {config.BRAND_NAME} setup code", text,
                html=email_template.render("Set up two-step login", text, label="Security"), kind="account")
    return {"secret": secret, "uri": uri(user["email"], secret), "email": user["email"]}


def finish_setup(user, session, email_code, code):
    """Turn it on: the emailed code and a code from the app. This session is verified; every other one ends."""
    key = "code:" + user["_id"]          # wrong emailed codes, capped per day however many are sent (login_guard)
    login_guard.check(key, what="codes")
    s = (accounts.users.find_one({"_id": user["_id"]}, {"totp_setup": 1}) or {}).get("totp_setup")
    if not s or s["expires_at"] < db.now():
        raise HTTPException(400, "The setup has expired. Start again.")
    if not accounts.users.find_one_and_update({"_id": user["_id"], "totp_setup.tries": {"$lt": SETUP_TRIES}},
                                              {"$inc": {"totp_setup.tries": 1}}):
        raise HTTPException(429, "Too many wrong codes. Start the setup again.")
    if not hmac.compare_digest(hashlib.sha256((email_code or "").strip().encode()).hexdigest(), s["code_hash"]):
        login_guard.failed(key)
        raise HTTPException(400, "The code from the email isn't right.")
    step = match(_unseal(s["secret_sealed"]) or "", code)
    if step is None:
        raise HTTPException(400, "The code from your app isn't right. Check the phone sets its time automatically.")
    accounts.users.update_one({"_id": user["_id"]}, {"$set": {"totp_sealed": s["secret_sealed"], "totp_last_step": step,
                                                             "totp_enabled_at": db.now()}, "$unset": {"totp_setup": ""}})
    accounts.sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": session["_id"]}})
    accounts.sessions.update_one({"_id": session["_id"]}, {"$set": {"mfa": True}})


def verify(user, session, code):
    """Mark this session as verified with a code from the app (5 wrong codes lock it for 15 minutes)."""
    key = "2fa:" + user["_id"]
    login_guard.check(key, what="codes")
    secret = _unseal(user.get("totp_sealed"))
    if not secret:
        raise HTTPException(409, "Two-step login isn't set up for this account.")
    step = match(secret, code, user.get("totp_last_step", -1))
    if step is None:
        login_guard.failed(key)
        raise HTTPException(400, "That code isn't right. Use the newest one in your app.")
    used = accounts.users.update_one({"_id": user["_id"], "$or": [{"totp_last_step": {"$lt": step}},
                                                                  {"totp_last_step": {"$exists": False}}]},
                                     {"$set": {"totp_last_step": step}})
    if not used.modified_count:
        raise HTTPException(400, "That code was just used. Wait for the next one.")
    login_guard.cleared(key)
    accounts.sessions.update_one({"_id": session["_id"]}, {"$set": {"mfa": True}})


def reset(email):
    """Server-side recovery: switch two-step login off for an account and end its sessions. -> True if found."""
    r = accounts.users.update_one({"email": (email or "").strip().lower()},
                                  {"$unset": {"totp_sealed": "", "totp_setup": "", "totp_last_step": "", "totp_enabled_at": ""}})
    u = accounts.users.find_one({"email": (email or "").strip().lower()}, {"_id": 1})
    if u:
        accounts.end_all_sessions(u["_id"])
    return bool(r.matched_count)


if __name__ == "__main__":       # python -m app.twofa reset EMAIL
    if len(sys.argv) == 3 and sys.argv[1] == "reset":
        print("two-step login reset for", sys.argv[2] if reset(sys.argv[2]) else "nobody: no such account")
    else:
        print("usage: python -m app.twofa reset EMAIL")
        sys.exit(2)
