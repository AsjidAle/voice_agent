"""Parallel campaign dialer: rings several of a campaign's numbers at once and gives the platform admin the first
person who answers.

How one batch runs:
  - Every line is placed with answering-machine detection that waits for the greeting to end (DetectMessageEnd), so
    the provider only asks for instructions once it knows whether a person or a voicemail picked up.
  - The first person to answer is bridged to the admin's browser through the Make a call audio relay
    (admin_dialer), so the call is recorded, transcribed and analysed like any other admin call. Lines that are still
    ringing are then cancelled: those people heard nothing and go back in the queue.
  - A person who answers after the admin is already talking hears the campaign's short "we'll call back" message,
    then the call ends (an abandoned call).
  - A voicemail either gets the campaign's recording at once (auto drop) or waits briefly at the beep for the admin
    to press Drop voicemail.

Batches live in memory, like the admin dialer's calls: one process owns the provider webhooks and media streams.
"""
import asyncio
import hmac
import time
from concurrent.futures import ThreadPoolExecutor
from xml.sax.saxutils import escape

from fastapi import HTTPException, Request

from app.http.controllers import twilio
from app.http.controllers.base import ApiError, NotFound
from app.models import db
from app.services import admin_dialer
from app.services.call_campaigns_service import QUEUED, call_campaigns_service as campaigns
from app.utils.common import audit

MAX_LINES = 10
ENDED = ("completed", "busy", "no-answer", "failed", "canceled")
# without a session poll for this long the admin is treated as gone, so a person who answers isn't left in silence
ADMIN_AWAY_S = 15
# voicemail systems stop recording after a few seconds of silence, so a line waiting for Drop voicemail can't wait long
VOICEMAIL_HOLD_S = 30
DEFAULT_ABANDON = "Sorry, we called at a busy moment. We'll try you again soon. Goodbye."


class DialLine:
    """One number being called in a batch, from placing the call until the provider reports it ended."""

    def __init__(self, batch, contact):
        self.id = db.new_id("cl")
        self.batch = batch
        self.contact_id = contact["_id"]
        self.phone = contact.get("phone") or ""
        self.name = contact.get("name") or ""
        self.business = contact.get("business") or ""
        self.email = contact.get("email") or ""
        # What the admin reads while talking: the Maps profile that opens on answer, the website and the notes.
        card = campaigns.present_contact(contact)
        self.context = {k: card[k] for k in ("maps_link", "website", "address", "city", "category", "rating",
                                             "reviews", "context", "notes")}
        self.call_sid = ""
        self.state = "dialing"   # dialing | ringing | live | voicemail | dropping | abandoning | ended
        self.answered_by = ""
        self.started_at = time.time()
        self.answered_at = None
        self.ended_at = None
        self.outcome = ""
        self.error = ""
        self.admin_call = None   # the admin_dialer.AdminCall once this line is bridged to the admin
        self.dropped = False     # the voicemail recording was played
        self.cancelled = False   # we ended it before anyone answered
        self.abandoned_human = False

    def is_machine(self):
        return self.answered_by.startswith("machine")

    def summary(self):
        out = {
            "id": self.id, "contact_id": self.contact_id, "phone": self.phone, "name": self.name,
            "business": self.business, "state": self.state, "answered_by": self.answered_by,
            "outcome": self.outcome, "started_at": self.started_at, "answered_at": self.answered_at,
            "ended_at": self.ended_at, "error": self.error, "call_id": "", "ws_token": "",
            "contact": self.context,
        }
        if self.admin_call is not None:
            out["call_id"] = self.admin_call.id
            if self.ended_at is None:
                out["ws_token"] = self.admin_call.ws_token
        return out

    def log(self):
        b = self.batch
        return {
            "id": self.id, "campaign_id": b.campaign["_id"], "batch_id": b.id, "contact_id": self.contact_id,
            "phone": self.phone, "name": self.name, "business": self.business, "call_sid": self.call_sid,
            "provider": b.provider, "from_number": b.campaign.get("from_number") or "",
            "admin_email": b.admin.get("email") or "", "answered_by": self.answered_by, "outcome": self.outcome,
            "started_at": self.started_at, "answered_at": self.answered_at, "ended_at": self.ended_at,
            "duration_s": int(round(self.ended_at - self.answered_at)) if self.answered_at and self.ended_at else 0,
            "admin_call_id": self.admin_call.id if self.admin_call is not None else "", "error": self.error,
        }


class DialBatch:
    def __init__(self, campaign, admin, provider):
        self.id = db.new_id("cb")
        self.campaign = campaign
        self.admin = admin or {}
        self.provider = provider
        self.lines = []
        self.live_line = None
        self.created_at = time.time()
        self.last_seen = time.time()

    def is_active(self):
        return any(line.ended_at is None for line in self.lines)

    def summary(self):
        return {
            "id": self.id, "active": self.is_active(), "created_at": self.created_at, "provider": self.provider,
            "from_number": self.campaign.get("from_number") or "",
            "live_line_id": self.live_line.id if self.live_line else "",
            "lines": [line.summary() for line in self.lines],
        }


class CampaignDialerService:
    """Places, tracks and ends the lines of each campaign's current batch."""

    def __init__(self):
        self._batches = {}   # campaign id -> its latest batch
        self._lines = {}     # line id -> line, until the provider says the call ended
        self._pool = ThreadPoolExecutor(max_workers=5, thread_name_prefix="campaign-dial")

    # ---------- what the admin does ----------

    def is_dialing(self, campaign_id):
        batch = self._batches.get(campaign_id)
        return bool(batch and batch.is_active())

    def session(self, campaign_id):
        """The campaign's current batch, polled by the admin's browser about once a second. Polling is also how
        we know the admin is still there to take a call."""
        batch = self._batches.get(campaign_id)
        if batch:
            batch.last_seen = time.time()
        return {"batch": batch.summary() if batch else None, "campaign": campaigns.get_campaign(campaign_id)}

    def dial(self, campaign_id, count, contact_ids, admin):
        from app.services import phone_admin

        if not twilio.configured():
            raise ApiError("Connect Twilio or SignalWire first before making calls", 409)
        campaign = campaigns.campaign_doc(campaign_id)
        if self.is_dialing(campaign_id):
            raise ApiError("This campaign is still dialling. Let those lines finish or end them first.", 409)
        email = (admin or {}).get("email")
        if any(b.is_active() and b.admin.get("email") == email for b in self._batches.values()):
            raise ApiError("You're already dialling another campaign. End those lines first.", 409)

        count = max(1, min(int(count or campaign.get("lines") or 3), MAX_LINES))
        picked = campaigns.claim_next(campaign_id, count, contact_ids)
        if not picked:
            raise ApiError("No numbers are waiting to be called in this campaign", 409)

        provider = phone_admin.provider_for_number(campaign["from_number"], campaign.get("provider") or "")
        batch = DialBatch(campaign, admin, provider)
        batch.lines = [DialLine(batch, contact) for contact in picked]
        for line in batch.lines:
            self._lines[line.id] = line   # before placing: the provider can call back before Calls.json returns
        self._batches[campaign_id] = batch
        list(self._pool.map(self._place, batch.lines))
        audit(admin, "campaign.dial", campaign_id,
              {"batch": batch.id, "lines": len(batch.lines), "from": campaign["from_number"], "provider": provider})
        return self.session(campaign_id)

    def _line_for(self, campaign_id, line_id):
        batch = self._batches.get(campaign_id)
        line = next((x for x in (batch.lines if batch else []) if x.id == line_id), None)
        if not line:
            raise NotFound("That line isn't part of this campaign's current batch")
        return line

    def drop_voicemail(self, campaign_id, line_id, admin):
        line = self._line_for(campaign_id, line_id)
        self._drop(line)
        audit(admin, "campaign.voicemail_drop", campaign_id, {"line": line.id, "to": line.phone})
        return self.session(campaign_id)

    def drop_all_voicemails(self, campaign_id, admin):
        batch = self._batches.get(campaign_id)
        waiting = [x for x in (batch.lines if batch else []) if x.state == "voicemail"]
        if not waiting:
            raise ApiError("No line is waiting at a voicemail beep", 409)
        errors = [err for err in self._pool.map(self._try_drop, waiting) if err]
        audit(admin, "campaign.voicemail_drop", campaign_id, {"lines": len(waiting), "failed": len(errors)})
        if len(errors) == len(waiting):
            raise ApiError(errors[0], 502)
        return self.session(campaign_id)

    def hangup_line(self, campaign_id, line_id, admin):
        self._hangup(self._line_for(campaign_id, line_id), admin)
        return self.session(campaign_id)

    def end_batch(self, campaign_id, admin):
        batch = self._batches.get(campaign_id)
        for line in [x for x in (batch.lines if batch else []) if x.ended_at is None]:
            self._hangup(line, admin)
        audit(admin, "campaign.end_batch", campaign_id, {"batch": batch.id if batch else ""})
        return self.session(campaign_id)

    # ---------- placing and ending calls ----------

    def _place(self, line):
        batch, campaign = line.batch, line.batch.campaign
        prefix = twilio.webhook_prefix(batch.provider)
        sig = twilio.link_token("campaign", line.id, provider=batch.provider)
        res, err = twilio._api_result(
            "/Calls.json",
            {
                "To": line.phone,
                "From": campaign["from_number"],
                "Url": twilio.public_url(f"{prefix}/campaign-line-answer", id=line.id, sig=sig),
                "Method": "POST",
                "StatusCallback": twilio.public_url(f"{prefix}/campaign-line-status", id=line.id, sig=sig),
                "StatusCallbackMethod": "POST",
                "StatusCallbackEvent": ["ringing", "completed"],
                "MachineDetection": "DetectMessageEnd",
                "Timeout": int(campaign.get("ring_seconds") or 25),
                "TimeLimit": 3600,
            },
            provider=batch.provider,
        )
        if not res or not res.get("sid"):
            line.error = err or "The telephony provider couldn't place this call"
            self._finish(line, "failed")
            return
        line.call_sid = line.call_sid or res["sid"]

    def _provider_hangup(self, line, status):
        if not line.call_sid:
            return None
        return twilio._api(f"/Calls/{line.call_sid}.json", {"Status": status}, provider=line.batch.provider)

    def _hangup(self, line, admin):
        if line.ended_at is not None:
            return
        if line.admin_call is not None:
            admin_dialer.hangup_call(line.admin_call.id, admin)
            return
        if line.state in ("dialing", "ringing"):
            line.cancelled = True
            line.state = "abandoning"
            # a ringing call can only be cancelled; if it was answered in the meantime it needs completing instead
            if not self._provider_hangup(line, "canceled"):
                self._provider_hangup(line, "completed")
            return
        line.state = "abandoning"
        self._provider_hangup(line, "completed")

    def _cancel_ringing(self, batch):
        for line in batch.lines:
            if line.ended_at is None and line.state in ("dialing", "ringing"):
                self._hangup(line, None)

    def _play_twiml(self, voicemail_id):
        url = twilio.public_url(campaigns.voicemail_path_url(voicemail_id))
        return twilio.twiml(f"<Play>{escape(url)}</Play>", "<Hangup/>")

    def _voicemail_id(self, line):
        vm_id = line.batch.campaign.get("voicemail_id") or ""
        return vm_id if vm_id and campaigns.voicemails.find_one({"_id": vm_id}, {"_id": 1}) else ""

    def _drop(self, line):
        if line.state != "voicemail":
            raise ApiError("This line isn't waiting at a voicemail beep", 409)
        vm_id = self._voicemail_id(line)
        if not vm_id:
            raise ApiError("Choose a voicemail recording for this campaign first", 409)
        res, err = twilio._api_result(f"/Calls/{line.call_sid}.json", {"Twiml": self._play_twiml(vm_id)},
                                      provider=line.batch.provider)
        if not res:
            raise ApiError(err or "Couldn't drop the voicemail on that line", 502)
        line.dropped = True
        line.state = "dropping"

    def _try_drop(self, line):
        try:
            self._drop(line)
            return ""
        except ApiError as exc:
            return str(exc.detail)

    @staticmethod
    def _outcome(line, call_status):
        if line.admin_call is not None:
            return "connected"
        if line.dropped:
            return "voicemail_left"
        if line.is_machine():
            return "voicemail"
        if line.abandoned_human:
            return "abandoned"
        if line.cancelled:
            return QUEUED   # hung up before they answered: they heard nothing, so they stay in the queue
        if line.answered_by == "fax":
            return "failed"
        return {"busy": "busy", "no-answer": "no_answer", "canceled": "no_answer", "completed": "no_answer"}.get(
            call_status, "failed")

    def _finish(self, line, call_status):
        if line.ended_at is not None:
            return
        line.ended_at = time.time()
        line.state = "ended"
        line.outcome = self._outcome(line, call_status)
        self._lines.pop(line.id, None)
        call = line.admin_call
        if call is not None and not call.closed.is_set():
            admin_dialer._mark_call_ended_sync(call, status=call_status if call_status in ENDED else "completed")
        campaigns.record_outcome(line.contact_id, line.outcome, line.log())

    # ---------- provider webhooks ----------

    def _line_from(self, request: Request):
        q = request.query_params
        line_id = q.get("id", "")
        want = twilio.link_token("campaign", line_id, provider=twilio._req_provider(request))
        if not line_id or not hmac.compare_digest(q.get("sig", ""), want):
            raise HTTPException(403, "Invalid link")
        return self._lines.get(line_id)

    def _bridge_to_admin(self, line):
        batch = line.batch
        call = admin_dialer.AdminCall(
            db.new_id("ac"), batch.provider, batch.campaign["from_number"], line.phone, "browser", "", batch.admin,
            direction="outbound", contact_email=line.email, contact_name=line.name, business=line.business,
        )
        call.call_sid = line.call_sid
        call.status = "connected"
        call.connected_at = time.time()
        admin_dialer._calls[call.id] = call
        if call.call_sid:
            admin_dialer._by_sid[call.call_sid] = call
        admin_dialer._remember(call)
        admin_dialer._col().update_one({"_id": call.id}, {"$set": {"campaign_id": batch.campaign["_id"],
                                                                   "campaign_contact_id": line.contact_id}})
        line.admin_call = call
        batch.live_line = line
        line.state = "live"
        return admin_dialer._connect_stream_twiml(call)

    def _person_twiml(self, line):
        batch = line.batch
        admin_here = time.time() - batch.last_seen <= ADMIN_AWAY_S
        if not line.cancelled and batch.live_line is None and admin_here:
            xml = self._bridge_to_admin(line)
            asyncio.get_running_loop().run_in_executor(self._pool, self._cancel_ringing, batch)
            return xml
        line.abandoned_human = True
        line.state = "abandoning"
        message = batch.campaign.get("abandon_message") or DEFAULT_ABANDON
        return twilio.twiml(twilio.say(message), "<Hangup/>")

    def _machine_twiml(self, line):
        line.state = "voicemail"
        vm_id = self._voicemail_id(line)
        if not vm_id or line.cancelled:
            line.state = "abandoning"
            return twilio.twiml("<Hangup/>")
        if line.batch.campaign.get("auto_voicemail"):
            line.dropped = True
            line.state = "dropping"
            return self._play_twiml(vm_id)
        return twilio.twiml(f'<Pause length="{VOICEMAIL_HOLD_S}"/>', "<Hangup/>")

    async def handle_answer(self, request: Request):
        params = await twilio.verified_form(request)
        line = self._line_from(request)
        if not line or line.ended_at is not None:
            return twilio._xml(twilio.twiml("<Hangup/>"))
        line.call_sid = line.call_sid or (params.get("CallSid") or "").strip()
        line.answered_at = time.time()
        # "unknown" (detection couldn't decide) is treated as a person: better to reach a voicemail than drop a person
        line.answered_by = (params.get("AnsweredBy") or "").strip().lower() or "unknown"
        if line.is_machine():
            return twilio._xml(self._machine_twiml(line))
        if line.answered_by == "fax":
            line.state = "abandoning"
            return twilio._xml(twilio.twiml("<Hangup/>"))
        return twilio._xml(self._person_twiml(line))

    async def handle_status(self, request: Request):
        params = await twilio.verified_form(request)
        line = self._line_from(request)
        if line and line.ended_at is None:
            status = (params.get("CallStatus") or "").strip().lower()
            line.call_sid = line.call_sid or (params.get("CallSid") or "").strip()
            if status == "ringing" and line.state == "dialing":
                line.state = "ringing"
            elif status in ENDED:
                self._finish(line, status)
        return twilio._xml(twilio.twiml())


campaign_dialer_service = CampaignDialerService()
