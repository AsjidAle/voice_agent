"""Signed, provider-neutral outbound webhooks for CRM/Zapier integrations."""
import hashlib
import hmac
import json
import threading
import time
import httpx

from app.models import db

EVENTS = {"lead.created", "booking.created", "call.created", "handover.created"}


def _send(url, secret, event, payload):
    body = json.dumps({"id": db.new_id("evt"), "event": event, "created_at": db.now().isoformat(), "data": payload},
                      default=str, separators=(",", ":")).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    for attempt in range(3):
        try:
            r = httpx.post(url, content=body, headers={"Content-Type": "application/json", "X-Reyoz-Signature": "sha256=" + sig,
                                                        "X-Reyoz-Event": event}, timeout=10)
            if 200 <= r.status_code < 300:
                return
        except Exception:
            pass
        if attempt < 2:
            time.sleep(2 ** attempt)


def emit(tenant, event, payload):
    configs = list((tenant or {}).get("webhooks") or [])
    if not configs and (tenant or {}).get("webhook"):
        configs = [(tenant or {}).get("webhook")]
    if event not in EVENTS:
        return
    for cfg in configs:
        url, secret = (cfg.get("url") or "").strip(), (cfg.get("secret") or "").strip()
        if url and secret and cfg.get("enabled") is not False:
            threading.Thread(target=_send, args=(url, secret, event, payload), daemon=True).start()
