"""Owner notifications (lead cards, emergencies, messages). Log-only until SMTP/SMS are configured:
every message is stored in `outbox` so the dashboard can show it either way."""
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import unquote, urlparse

from . import config, db


def send(tenant, channel, to, subject, body):
    doc = {"_id": db.new_id("ob"), "tenant_id": tenant["_id"], "channel": channel, "to": to,
           "subject": subject, "body": body, "status": "logged", "at": db.now()}
    if channel == "email" and config.SMTP_URL and to:
        try:
            _smtp(to, subject, body)
            doc["status"] = "sent"
        except (OSError, smtplib.SMTPException) as e:
            doc["status"], doc["error"] = "error", str(e)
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
