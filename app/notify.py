"""Owner notifications (lead cards, emergencies, messages). Log-only until email/SMS are configured:
every message is stored in `outbox` so the dashboard can show it either way.

Email goes out through Brevo's HTTPS API when BREVO_API_KEY is set (works on hosts that block mail
ports, such as Render's free plan), otherwise through SMTP_URL."""
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import unquote, urlparse

import httpx

from . import config, db


def send(tenant, channel, to, subject, body):
    doc = {"_id": db.new_id("ob"), "tenant_id": tenant["_id"], "channel": channel, "to": to,
           "subject": subject, "body": body, "status": "logged", "at": db.now()}
    if channel == "email" and to and (config.BREVO_API_KEY or config.SMTP_URL):
        try:
            (_brevo if config.BREVO_API_KEY else _smtp)(to, subject, body)
            doc["status"] = "sent"
        except (OSError, smtplib.SMTPException, httpx.HTTPError, RuntimeError) as e:
            doc["status"], doc["error"] = "error", str(e)
            print(f"[notify:email] FAILED to={to} | {subject} | {e}")
    else:
        print(f"[notify:{channel}] to={to} | {subject}\n{body}\n")
    db.outbox.insert_one(doc)
    return doc["_id"]


def _smtp(to, subject, body):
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
    with smtplib.SMTP(u.hostname, u.port or 587, timeout=10) as s:
        s.starttls()
        if user:
            s.login(user, password)
        s.send_message(msg)


def _brevo(to, subject, body):
    if not config.SMTP_FROM:
        raise RuntimeError("SMTP_FROM isn't set: Brevo needs a verified sender address")
    payload = {"sender": {"name": config.BRAND_NAME, "email": config.SMTP_FROM}, "to": [{"email": to}],
               "subject": subject, "textContent": body}
    if config.SUPPORT_EMAIL:
        payload["replyTo"] = {"email": config.SUPPORT_EMAIL}
    r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=10,
                   headers={"api-key": config.BREVO_API_KEY, "accept": "application/json"})
    if r.status_code >= 300:
        raise RuntimeError(f"Brevo {r.status_code}: {r.text[:300]}")
