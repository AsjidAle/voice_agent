"""Switching a mail service off in the platform admin (Email → Settings, app/mailer.py "off"): its key stays on the
server but nothing goes out through it. One-off emails and campaigns can't pick it, emails already queued for it are
sent by the other service, the app's own emails (app/notify.py) skip it, and both can't be off at once."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(MONGO_DB="va_test_mail_services", BREVO_API_KEY="xkeysib-test", SMTP_URL="", RESEND_API_KEY="re_test",
                  SMTP_FROM="noreply@reyoz.com", RESEND_FROM="notify@reyoz.com", PLATFORM_ADMIN_2FA="0")
from fastapi.testclient import TestClient  # noqa: E402
from app.services import accounts, mailer, notify
from app.models import db  # noqa: E402
from app.main import app  # noqa: E402

db._client.drop_database("va_test_mail_services")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
c = TestClient(app)
accounts.users.insert_one({"_id": "u_op", "email": "op@reyoz.example", "name": "Op", "password_hash": "x",
                           "platform_admin": True, "email_verified": True, "created_at": db.now()})
H = {"Authorization": "Bearer " + accounts.new_session("u_op", mfa=True)}
names = lambda kind: [n for n, _ in notify._services(kind)]   # noqa: E731

ok(mailer.configured() == {"brevo": True, "resend": True} and names("code") == ["brevo", "resend"] and names("alert") == ["resend", "brevo"],
   "both on: sign-in codes Brevo first, alerts Resend first")

r = c.put("/api/platform/mail/settings", json={"off": ["brevo"]}, headers=H)
ok(r.status_code == 200 and mailer.settings()["off"] == ["brevo"], "Brevo switched off through the settings")
o = c.get("/api/platform/mail/overview", headers=H).json()
o = o.get("data", o)
ok(o["configured"] == {"brevo": False, "resend": True} and o["keys"] == {"brevo": True, "resend": True},
   "overview: Brevo can't send, but its key is still there")
ok(names("code") == ["resend"] and names("alert") == ["resend"], "the app's own emails skip Brevo")
try:
    mailer._check_provider("brevo")
    ok(False, "a new email can't be sent through Brevo")
except mailer.MailError as e:
    ok("switched off" in str(e), "a new email can't be sent through Brevo (says it's switched off)")
ok(mailer.route("brevo") == "resend" and mailer.route("resend") == "resend", "anything for Brevo goes to Resend")

r = c.put("/api/platform/mail/settings", json={"off": ["brevo", "resend"]}, headers=H)
ok(r.status_code >= 400 and mailer.settings()["off"] == ["brevo"], "both can't be off at once")

# an email queued for Brevo before it was switched off goes out through Resend
sent = []
mailer.provider_send = lambda p, *a, **k: sent.append(p) or "pid-1"
m = mailer._message("amy@roof.example", "Amy", "Amy Roofing", "brevo", "hello@reyoz.com", "Reyoz", None,
                    snap={"subject": "Hi", "mode": "html", "html": "<p>Hello</p>"})
m["status"] = "sending"
mailer.messages.insert_one(m)
ok(mailer.deliver(m) and sent == ["resend"], "a queued Brevo email is sent through Resend")
ok(mailer.messages.find_one({"_id": m["_id"]})["provider"] == "resend", "and is recorded as sent by Resend (counts in its daily limit)")

c.put("/api/platform/mail/settings", json={"off": []}, headers=H)
ok(mailer.configured() == {"brevo": True, "resend": True} and names("code") == ["brevo", "resend"], "switched back on: as before")

db._client.drop_database("va_test_mail_services")
