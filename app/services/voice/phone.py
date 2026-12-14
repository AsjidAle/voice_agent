"""Phone integration boundary. Twilio numbers are handled in app/voice/twilio.py (docs/handover.md);
browser calls without a handover, and Twilio calls whose transfer couldn't start, use LogOnlyProvider here.

How a real provider plugs in later (README §6.4):
- LiveKit SIP: a Telnyx/Twilio SIP trunk points the tenant's number at LiveKit; a LiveKit Agents worker
  joins the room, streams caller audio through stt -> brain -> tts, and implements PhoneProvider with
  room audio for play/say, `CreateSIPParticipant` + whisper-then-bridge for transfer, and
  `RemoveParticipant` for hangup. This is the preferred path: the same pipeline serves the widget.
- Twilio / Telnyx webhooks (no LiveKit): answer with TwiML / TeXML `<Play>` of the pre-recorded
  /media url (or `<Say>`), use `<Dial>` with a whisper `url` for the warm transfer and its
  `action` callback (DialCallStatus = no-answer/busy) to fall back to message-taking. send_sms maps to
  the Messages API.
Either way the brain is unchanged: it returns a {"type": "forward", "to", "reason"} action and the
call layer passes it to execute_forward().
"""
import re
from typing import Protocol

from app.models import db
from app.services import notify
from app.services.voice import audio_cache

RING_TIMEOUT_S = 20  # docs/roofing-guttering.md §8: no answer in 20 s -> message + SMS


class PhoneProvider(Protocol):
    def answer(self) -> None: ...
    def play(self, url: str) -> None: ...
    def say(self, text: str) -> None: ...
    def transfer(self, to: str, whisper_summary: str, timeout_s: int = RING_TIMEOUT_S) -> bool:
        """Warm transfer: whisper the summary to the human, then bridge. False if nobody answered."""
    def hangup(self) -> None: ...
    def send_sms(self, to: str, text: str) -> None: ...


class LogOnlyProvider:
    """Prints every call action. Transfers never connect, so callers always reach the message path."""

    def __init__(self, tenant, conversation_id=None):
        self.tenant, self.conversation_id = tenant, conversation_id

    def _log(self, action, detail=""):
        print(f"[phone:{self.tenant['_id']}:{self.conversation_id}] {action} {detail}".rstrip())

    def answer(self):
        self._log("answer")

    def play(self, url):
        self._log("play", url)

    def say(self, text):
        self._log("say", text)

    def transfer(self, to, whisper_summary, timeout_s=RING_TIMEOUT_S):
        self._log("transfer", f"to={to} whisper={whisper_summary!r} (no provider: not connected)")
        return False

    def hangup(self):
        self._log("hangup")

    def send_sms(self, to, text):
        notify.send(self.tenant, "sms", to, "SMS", text, conversation_id=getattr(self, "conversation_id", None))


def whisper_summary(conversation):
    """One line for the human before the caller is connected."""
    lead = db.leads.find_one({"_id": conversation.get("lead_id")}) if conversation.get("lead_id") else None
    if lead and lead.get("summary"):
        return lead["summary"]
    fields = (conversation.get("state") or {}).get("lead") or {}
    parts = [fields.get(k) for k in ("name", "job", "urgency", "postcode") if fields.get(k)]
    if parts:
        return ", ".join(str(p) for p in parts)
    said = [m["text"] for m in conversation.get("messages", []) if m.get("role") == "user"]
    return f"Caller said: {said[-1][:120]}" if said else "Caller from the website assistant"


_CHANNELS = {"voice": "Website call", "phone": "Phone call", "chat": "Website chat"}


def _email_call_message(tenant, conversation, reason):
    """The owner's email when a caller couldn't be put through: who, what it's about, the reason and a link to the
    conversation. Short on purpose: the whole conversation is one tap away, never pasted in."""
    from app.utils import email_template
    from app.services import handover
    lead = (conversation.get("state") or {}).get("lead") or {}
    who = str(lead.get("name") or "").strip() or "A caller"
    phone = str(lead.get("phone") or "").strip() or None
    stored = db.leads.find_one({"_id": conversation.get("lead_id")}, {"summary": 1}) if conversation.get("lead_id") else None
    about = (stored or {}).get("summary") or ", ".join(str(lead[k]) for k in ("job", "urgency", "postcode") if lead.get(k))
    said = [m["text"] for m in conversation.get("messages", []) if m.get("role") == "user" and m.get("text")]
    last_words = said[-1][:160] if said else ""
    why = re.sub(r"\s*\([^)]*\)", "", reason or "").strip() or "Asked for a person"      # not "(chat: handover)" etc.
    rows = [("Reason", why), ("Channel", _CHANNELS.get(conversation.get("channel"), "Assistant"))]
    if phone:
        rows.append(("Phone", phone))
    link = handover.conversation_link(conversation["_id"])
    business = _business_name(tenant)
    subject = f"Call back: {who} wanted to talk to someone"
    text = (f"{who} wanted to talk to someone, and nobody could take the call. Your assistant promised a call back.\n"
            + (f"What it's about: {about}\n" if about else "")
            + f"Reason: {why}\n" + (f"Phone: {phone}\n" if phone else "")
            + f"\nOpen the conversation: {link}")
    notify.send(tenant, "email", _owner_email(tenant), subject, text, conversation_id=conversation["_id"],
                html=email_template.call_message(business, who, about, rows, last_words, link, phone))


def _business_name(tenant):
    profile = db.profiles.find_one({"_id": tenant["_id"]}, {"fields.business_name": 1}) or {}
    return ((profile.get("fields") or {}).get("business_name") or {}).get("value") or tenant.get("name") or "your business"


def _owner_email(tenant):
    profile = db.profiles.find_one({"_id": tenant["_id"]}, {"fields.email": 1}) or {}
    return ((profile.get("fields") or {}).get("email") or {}).get("value")


def execute_forward(tenant, conversation, decision, provider=None):
    """Carry out a brain {"type": "forward", "to", "reason"} action. -> "forwarded" | "message"."""
    provider = provider or LogOnlyProvider(tenant, conversation["_id"])
    to, reason = decision.get("to"), decision.get("reason")
    summary = whisper_summary(conversation)
    connected = bool(to) and provider.transfer(to, summary)
    outcome = "forwarded" if connected else "message"
    if not connected:
        provider.say(audio_cache.line(tenant, "callback"))
        if to:
            provider.send_sms(to, f"Missed transfer: {summary}")
        _email_call_message(tenant, conversation, reason)
    # the brain already logged the decision; record what actually happened on that event
    latest = db.forward_events.find_one({"tenant_id": tenant["_id"], "conversation_id": conversation["_id"]},
                                        sort=[("at", -1)])
    result = {"decision": "forward" if connected else "message", "executed_at": db.now()}
    if latest:
        db.forward_events.update_one({"_id": latest["_id"]}, {"$set": result})
    else:
        db.forward_events.insert_one({"_id": db.new_id("fe"), "tenant_id": tenant["_id"],
                                      "conversation_id": conversation["_id"], "intent": decision.get("intent", reason),
                                      "to": to, "reason": reason, "at": db.now(), **result})
    db.conversations.update_one({"_id": conversation["_id"]}, {"$set": {"outcome": outcome,
                                                                       "updated_at": db.now()}})
    return outcome
