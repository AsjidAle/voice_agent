"""Owner and customer notifications (sign-up codes, password resets, lead cards, emergencies, messages).

Sending never happens inside a web request. `send()` only publishes the message to the `outbox`
collection (status "queued") and returns at once; the mail worker subscribes to that queue, sends each
email and records the result:

    queued -> sending -> sent
                      -> queued again (temporary failure: retried with back-off)
                      -> error      (permanent failure, or out of attempts)

The worker runs as a background thread in the app process (MAIL_WORKER=thread, the default), or as its
own process (`python -m app.notify`, with MAIL_WORKER=external on the web app). Several workers can run
at once: each message is claimed atomically, and a claim left behind by a worker that died expires.

Email goes out through Brevo's HTTPS API when BREVO_API_KEY is set (works on hosts that block mail
ports, such as Render's free plan), otherwise through SMTP_URL. With neither, and for SMS (not wired
yet), the message is stored as "logged" and printed, so the dashboard shows it either way."""
import os
import re
import smtplib
import threading
import time
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import unquote, urlparse

import httpx
from pymongo import ReturnDocument

from . import config, db, email_template

MAX_ATTEMPTS = 5
BACKOFF = [30, 120, 600, 1800]          # seconds before attempts 2, 3, 4, 5
LEASE = timedelta(seconds=90)           # a claim older than this belongs to a worker that died
IDLE_POLL = 5                           # seconds between queue checks when nothing wakes the worker

_wake = threading.Event()               # set by send(): the in-process worker picks the message up at once
_stop = threading.Event()
_thread = None


class Permanent(Exception):
    """A failure that retrying won't fix (bad address, rejected sender, wrong key)."""


def mail_on():
    return bool(config.BREVO_API_KEY or config.SMTP_URL)


# ---------- publishing (called from requests: never blocks on the mail service) ----------

def send(tenant, channel, to, subject, body, html=None):
    """Queue a message and return its outbox id straight away. `html`: the email's own design
    (app/email_template.py); without one, the plain text is laid out in the standard design."""
    now = db.now()
    doc = {"_id": db.new_id("ob"), "tenant_id": tenant["_id"], "channel": channel, "to": to,
           "subject": subject, "body": body, "status": "logged", "at": now}
    if html and channel == "email":
        doc["html"] = html
    if channel == "email" and to and mail_on():
        doc.update(status="queued", attempts=0, next_at=now)
    else:
        print(f"[notify:{channel}] to={to} | {subject}\n{body}\n")
    db.outbox.insert_one(doc)
    if doc["status"] == "queued":
        _wake.set()
    return doc["_id"]


# ---------- the worker (subscriber) ----------

def _claim():
    """Take the next due email off the queue, or None. Atomic, so two workers never send the same one."""
    now = db.now()
    return db.outbox.find_one_and_update(
        {"channel": "email", "$or": [{"status": "queued", "next_at": {"$lte": now}},
                                     {"status": "sending", "lease_until": {"$lt": now}}]},
        {"$set": {"status": "sending", "lease_until": now + LEASE}, "$inc": {"attempts": 1}},
        sort=[("next_at", 1)], return_document=ReturnDocument.AFTER)


def _deliver(doc):
    try:
        (_brevo if config.BREVO_API_KEY else _smtp)(doc["to"], doc["subject"], doc["body"], doc.get("html"))
    except Exception as e:      # noqa: BLE001 - whatever happens, the message must not stay "sending"
        attempts = doc.get("attempts", 1)
        final = isinstance(e, Permanent) or attempts >= MAX_ATTEMPTS
        upd = {"status": "error" if final else "queued", "error": str(e)[:500], "lease_until": None}
        if not final:
            upd["next_at"] = db.now() + timedelta(seconds=BACKOFF[min(attempts, len(BACKOFF)) - 1])
        db.outbox.update_one({"_id": doc["_id"], "status": "sending"}, {"$set": upd})
        subject = re.sub(r"\d{4,}", "••••", doc["subject"] or "")      # never put a sign-in / sign-up code in the logs
        print(f"[mail] {'FAILED' if final else 'retry later'} (attempt {attempts}) to={doc['to']} | {subject} | {e}")
        return False
    db.outbox.update_one({"_id": doc["_id"], "status": "sending"},
                         {"$set": {"status": "sent", "sent_at": db.now(), "lease_until": None}, "$unset": {"error": ""}})
    return True


def work_once():
    """Send every email that is due now. -> how many were handled."""
    n = 0
    while not _stop.is_set():
        doc = _claim()
        if not doc:
            break
        _deliver(doc)
        n += 1
    return n


def run_forever():
    """The worker loop: drain the queue, then sleep until woken by send() or the next poll."""
    while not _stop.is_set():
        try:
            work_once()
        except Exception as e:      # noqa: BLE001 - a database blip must not end the worker
            print(f"[mail] worker error: {e}")
            _stop.wait(IDLE_POLL)
        _wake.wait(IDLE_POLL)
        _wake.clear()


def start():
    """Start the in-process worker thread (unless MAIL_WORKER=external or off)."""
    global _thread
    if os.environ.get("MAIL_WORKER", "thread") != "thread" or (_thread and _thread.is_alive()):
        return
    _stop.clear()
    _thread = threading.Thread(target=run_forever, name="mail-worker", daemon=True)
    _thread.start()


def stop(timeout=5):
    _stop.set()
    _wake.set()
    if _thread:
        _thread.join(timeout)


# ---------- the mail services ----------

def _smtp(to, subject, body, html=None):
    u = urlparse(config.SMTP_URL)
    user, password = unquote(u.username or ""), unquote(u.password or "")
    msg = EmailMessage()
    # the sender must be an address the mail service has verified (Brevo's SMTP login is not one)
    sender = config.SMTP_FROM or user
    msg["From"] = formataddr((config.BRAND_NAME, sender)) if config.SMTP_FROM else sender
    msg["To"], msg["Subject"] = to, subject
    if config.SUPPORT_EMAIL:
        msg["Reply-To"] = config.SUPPORT_EMAIL
    msg.set_content(body)
    msg.add_alternative(html or email_template.render(subject, body), subtype="html")   # designed email; text stays as fallback
    try:
        with smtplib.SMTP(u.hostname, u.port or 587, timeout=15) as s:
            s.starttls()
            if user:
                s.login(user, password)
            s.send_message(msg)
    except (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as e:
        raise Permanent(str(e)) from e


def _brevo(to, subject, body, html=None):
    if not config.SMTP_FROM:
        raise Permanent("SMTP_FROM isn't set: Brevo needs a verified sender address")
    payload = {"sender": {"name": config.BRAND_NAME, "email": config.SMTP_FROM}, "to": [{"email": to}],
               "subject": subject, "textContent": body, "htmlContent": html or email_template.render(subject, body)}
    if config.SUPPORT_EMAIL:
        payload["replyTo"] = {"email": config.SUPPORT_EMAIL}
    r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=15,
                   headers={"api-key": config.BREVO_API_KEY, "accept": "application/json"})
    if r.status_code >= 300:
        err = f"Brevo {r.status_code}: {r.text[:300]}"
        # 4xx (bad key, unverified sender, bad address) won't fix itself; 429 and 5xx are worth retrying
        raise (Permanent if 400 <= r.status_code < 500 and r.status_code != 429 else RuntimeError)(err)


if __name__ == "__main__":      # a separate worker process: python -m app.notify
    print(f"[mail] worker started ({'Brevo API' if config.BREVO_API_KEY else 'SMTP' if config.SMTP_URL else 'no mail service set'})")
    try:
        run_forever()
    except KeyboardInterrupt:
        pass
