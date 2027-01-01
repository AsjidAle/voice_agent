"""Owner and customer notifications (sign-up codes, password resets, lead cards, emergencies, messages).

Sending never happens inside a web request. `send()` only publishes the message to the `outbox`
collection (status "queued") and returns at once; the mail worker subscribes to that queue, sends each
email and records the result:

    queued -> sending -> sent
                      -> queued again (temporary failure: retried with back-off)
                      -> error      (permanent failure, or out of attempts)

The worker runs as a background thread in the app process (MAIL_WORKER=thread, the default), or as its
own process (`python -m app.services.notify`, with MAIL_WORKER=external on the web app). Several workers can run
at once: each message is claimed atomically, and a claim left behind by a worker that died expires.

Email goes out through Brevo's HTTPS API when BREVO_API_KEY is set (works on hosts that block mail
ports, such as Render's free plan), otherwise through SMTP_URL. With RESEND_API_KEY set too, there are two
services, chosen by the kind of message:
    kind="account" (sign-up codes, password resets, offers to owners): Brevo first, Resend if Brevo fails
    kind="alert"   (everything else: leads, call messages, hand-overs): Resend first, Brevo if Resend fails
So one service hitting its daily limit or going down never stops the other kind of email. With no mail
service the message is stored as "logged" and printed, so the dashboard shows it either way.

Texts: only alerts to the business's own team (send(..., team=True)) go out, from the business's number on the phone
provider, through the same queue. At most TEXTS_A_DAY for each business. Every other text (to a customer, or from a
business without a number here) is only "logged"."""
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

from app.utils import config, email_template
from app.models import db

MAX_ATTEMPTS = 5
BACKOFF = [30, 120, 600, 1800]          # seconds before attempts 2, 3, 4, 5
LEASE = timedelta(seconds=90)           # a claim older than this belongs to a worker that died
TEXTS_A_DAY = 50                        # texts to one business's team in 24 hours: each costs money, and a visitor can cause one
TEXT_CHARS = 320                        # two text messages' worth; the email has the rest
IDLE_POLL = 5                           # seconds between queue checks when nothing wakes the worker

_wake = threading.Event()               # set by send(): the in-process worker picks the message up at once
_stop = threading.Event()
_thread = None


class Permanent(Exception):
    """A failure that retrying won't fix (bad address, rejected sender, wrong key)."""


def mail_on():
    return bool(config.BREVO_API_KEY or config.SMTP_URL or config.RESEND_API_KEY)


# ---------- publishing (called from requests: never blocks on the mail service) ----------

def _can_text(tenant, to):
    """May this alert to the team be texted? The business needs a working number here, and room in today's allowance."""
    try:
        from app.services import handover
        from app.services.voice import telephony
        if not telephony.ready(tenant):
            return None
        own, region = telephony.settings(tenant).get("phone_number"), tenant.get("region") or "uk"
        # a business that gives the assistant's own number out as its phone can't be texted there: the numbers its
        # calls are forwarded to are the team's real phones
        ring = ((tenant.get("forwarding") or {}).get("numbers") or {})
        tries = [to] + [ring.get(k) for k in ("office", "on_call", "sales")]
        number = next((n for n in (handover.dial_number(x, region) for x in tries if x) if n and n != own), None)
        if not number:
            return None
    except Exception as e:      # noqa: BLE001 - an alert that can't be texted is still stored
        print(f"[notify:sms] can't text: {e!r}")
        return None
    sent = db.outbox.count_documents({"tenant_id": tenant["_id"], "channel": "sms", "attempts": {"$exists": True},
                                      "at": {"$gte": db.now() - timedelta(days=1)}})
    return number if sent < TEXTS_A_DAY else None


def send(tenant, channel, to, subject, body, html=None, kind="alert", conversation_id=None, team=False):
    """Queue a message and return its outbox id straight away. `html`: the email's own design
    (app/email_template.py); without one, the plain text is laid out in the standard design.
    `team`: a text to the business's own people, which is really sent when they have a number here (_can_text).
    `kind`: "account" for sign-up codes, password resets and messages to account owners, else "alert". Account mail
    belongs to no business (tenant_id None): it can hold a sign-in link, and a business's outbox is readable by its
    team, so filing it under a business would hand the link to whoever is on that team."""
    now = db.now()
    account = kind == "account"
    doc = {"_id": db.new_id("ob"), "tenant_id": None if account else tenant["_id"], "channel": channel, "to": to,
           "subject": subject, "body": body, "status": "logged", "at": now,
           "kind": "account" if account else "alert"}
    if conversation_id:                  # so a customer's deletion request removes this copy too (services/inbox.py)
        doc["conversation_id"] = conversation_id
    if html and channel == "email":
        doc["html"] = html
    number = _can_text(tenant, to) if channel == "sms" and team and to else None
    if number or (channel == "email" and to and mail_on()):
        doc.update(status="queued", attempts=0, next_at=now, to=number or to)
    else:
        print(f"[notify:{channel}] to={to} | {subject}\n{body}\n")
    db.outbox.insert_one(doc)
    if doc["status"] == "queued":
        _wake.set()
    return doc["_id"]


def detach_account_mail():
    """Start-up: account mail queued before it was kept out of businesses' outboxes gets no business either."""
    db.outbox.update_many({"kind": "account", "tenant_id": {"$ne": None}}, {"$set": {"tenant_id": None}})


# ---------- the worker (subscriber) ----------

def _claim():
    """Take the next due message off the queue, or None. Atomic, so two workers never send the same one."""
    now = db.now()
    return db.outbox.find_one_and_update(
        {"channel": {"$in": ["email", "sms"]}, "$or": [{"status": "queued", "next_at": {"$lte": now}},
                                     {"status": "sending", "lease_until": {"$lt": now}}]},
        {"$set": {"status": "sending", "lease_until": now + LEASE}, "$inc": {"attempts": 1}},
        sort=[("next_at", 1)], return_document=ReturnDocument.AFTER)


def _services(kind):
    """-> [(name, send function)] in the order to try them for this kind of message."""
    main = [("brevo", _brevo)] if config.BREVO_API_KEY else [("smtp", _smtp)] if config.SMTP_URL else []
    extra = [("resend", _resend)] if config.RESEND_API_KEY else []
    # a service switched off in the platform admin (Email → Settings) is skipped; SMTP counts as Brevo (its relay).
    # If that leaves none, all are tried: the app's own emails (sign-in codes) must never stop.
    off = (db.platform_settings.find_one({"_id": "mailer"}, {"off": 1}) or {}).get("off") or []
    order = extra + main if kind == "alert" else main + extra
    return [s for s in order if (s[0] if s[0] != "smtp" else "brevo") not in off] or order


def _send_any(doc):
    """Try each service in turn. -> the name of the one that sent it. Raises Permanent only if every
    service refused it for good (e.g. a bad address); otherwise the last error, to retry later."""
    errors, permanent = [], True
    for name, fn in _services(doc.get("kind", "alert")):
        try:
            fn(doc["to"], doc["subject"], doc["body"], doc.get("html"))
            return name
        except Exception as e:      # noqa: BLE001 - try the next service
            errors.append(f"{name}: {e}")
            permanent = permanent and isinstance(e, Permanent)
    if not errors:
        raise Permanent("No mail service is set up")
    raise (Permanent if permanent else RuntimeError)(" | ".join(errors))


def _text(doc):
    """Text the team from the business's own number. -> the provider that took it."""
    from app.services.voice import telephony
    tenant = db.tenants.find_one({"_id": doc["tenant_id"]})
    if not tenant or not telephony.ready(tenant):
        raise Permanent("This business has no phone number to text from any more")
    s = telephony.settings(tenant)
    body = doc["body"] if len(doc["body"]) <= TEXT_CHARS else doc["body"][:TEXT_CHARS - 1].rstrip() + "…"
    post = telephony._ctrl("_api_result", telephony._api_result)
    res, err = post("/Messages.json", {"To": doc["to"], "From": s["phone_number"], "Body": body}, provider=s["provider"])
    if err:      # a refused number or an unregistered sender won't fix itself; busy or down is worth another try
        raise (Permanent if re.search(r"HTTP 4(?!29)|isn't configured", err) else RuntimeError)(err)
    return s["provider"]


def _deliver(doc):
    try:
        via = _text(doc) if doc["channel"] == "sms" else _send_any(doc)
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
                         {"$set": {"status": "sent", "sent_at": db.now(), "lease_until": None, "via": via}, "$unset": {"error": ""}})
    return True


def work_once():
    """Send every message that is due now. -> how many were handled."""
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


def _resend(to, subject, body, html=None):
    payload = {"from": formataddr((config.BRAND_NAME, config.RESEND_FROM)), "to": [to], "subject": subject,
               "text": body, "html": html or email_template.render(subject, body)}
    if config.SUPPORT_EMAIL:
        payload["reply_to"] = config.SUPPORT_EMAIL      # replies reach a real inbox, not the sending subdomain
    r = httpx.post("https://api.resend.com/emails", json=payload, timeout=15,
                   headers={"Authorization": f"Bearer {config.RESEND_API_KEY}"})
    if r.status_code >= 300:
        err = f"Resend {r.status_code}: {r.text[:300]}"
        # 429: sending too fast or the daily/monthly allowance used up; 5xx: their side. Both worth retrying.
        raise (Permanent if 400 <= r.status_code < 500 and r.status_code != 429 else RuntimeError)(err)


if __name__ == "__main__":      # a separate worker process: python -m app.services.notify
    print(f"[mail] worker started ({', '.join(n for n, _ in _services('account')) or 'no mail service set'})")
    try:
        run_forever()
    except KeyboardInterrupt:
        pass
