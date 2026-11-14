"""Owner notifications (lead cards, emergencies, messages). Log-only until SMTP/SMS are configured:
every message is stored in `outbox` so the dashboard can show it either way."""
import smtplib
from email.message import EmailMessage
from urllib.parse import urlparse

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
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = u.username, to, subject
    msg.set_content(body)
    with smtplib.SMTP(u.hostname, u.port or 587, timeout=10) as s:
        s.starttls()
        if u.username:
            s.login(u.username, u.password or "")
        s.send_message(msg)
