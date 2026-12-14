"""May the assistant put a caller through to a person? One answer for everything that would: ringing the team on a
website call (app/voice/web_transfer.py), transferring a phone call (app/voice/twilio.py transfer), the chat's
"Call the team" offer (introduce_owner.call_instead), the "call me now" bridge (app/api/handover.py) and the
forwarding rules that decide when (app/brain/forwarding.py decide).

Two switches, and both must allow it:
  - the platform's: Platform admin -> Phone calls -> Transfers (off for everyone at once, e.g. while Twilio won't
    let calls go out until an account check is approved);
  - the business's plan: the feature "call_transfer" (Transfer calls to the team), ticked on each plan in Platform
    admin -> Plans, or added/removed for one business with its overrides. A package without it is an AI-only
    receptionist.

When it's off the assistant isn't a switchboard: it never offers, promises or tries a transfer. Asked for a person,
it says the team will call back and takes the details (introduce_owner.human); a forwarding rule that would have
put the caller through becomes a call back. Chatting with the team in the chat (human_handover) is separate.
"""
import time

from app.models import db
from app.services import handover

FEATURE = "call_transfer"
_DOC = "transfers"
_cache = {"at": 0.0, "on": True}
_CACHE_S = 5


def platform_on(fresh=False):
    """The platform-wide switch (on unless the platform admin turned it off)."""
    if fresh or time.monotonic() - _cache["at"] > _CACHE_S:
        doc = db.platform_settings.find_one({"_id": _DOC}) or {}
        _cache.update(at=time.monotonic(), on=doc.get("enabled", True) is not False)
    return _cache["on"]


def settings():
    doc = db.platform_settings.find_one({"_id": _DOC}) or {}
    return {"enabled": doc.get("enabled", True) is not False, "updated_at": doc.get("updated_at"),
            "updated_by": doc.get("updated_by")}


def set_platform(enabled, by=None):
    db.platform_settings.replace_one({"_id": _DOC}, {"_id": _DOC, "enabled": bool(enabled), "updated_at": db.now(),
                                                      "updated_by": by}, upsert=True)
    _cache.update(at=time.monotonic(), on=bool(enabled))
    return settings()


def allowed(tenant):
    """Can this business's assistant put a caller through to a person right now?"""
    return platform_on() and handover.has_feature(tenant or {}, FEATURE)


def why_not(tenant):
    """-> None when transfers are allowed, else a short reason for the records (forward_events)."""
    if not platform_on():
        return "transfers are off for everyone"
    if not handover.has_feature(tenant or {}, FEATURE):
        return "transfers aren't part of this plan"
    return None
