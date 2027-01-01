"""Layer: Confirm and end. The enquiry passed on ("I've passed your details to the team and they'll call you
on..."), a visit booked and confirmed, the owner told, and the goodbye ("Anything else?" "No, that's all").

Steps, in run() order: anything_else, more_for_team. The details engine (Wrap-up) ends here: finish_lead,
confirm_booking. For RECENT_S after their details are passed on, what they add goes on the same enquiry (add_for_team).
"""
import re
import traceback
from datetime import datetime

from app.services import booking, notify, questions
from app.utils import config, email_template
from app.models import db
from app.models.industry import roofing_guttering as pack
from app.services.brain import lead_quality, understand
from app.services.brain.layers.common import (_ACK,
                                              _EMAIL_RE,
                                              _KEPT_AFTER,
                                              _NO,
                                              _PRICE_CUE,
                                              _QUESTION,
                                              _no_spoken_at,
                                              _reply,
                                              _spoken_email)
from app.services.brain.layers.introduce_owner import _CALL_WHEN
from app.services.brain.layers.project_scope import _urgency

RECENT_S = 30 * 60        # for this long after their details went to the team, more they say is added to that enquiry
MAX_ADDED = 3            # the owner is told about this many additions to one enquiry (all of them are saved)
# a message of these kinds is answered as usual even then: it asks for something we can tell them
_ANSWERED = {"price", "hours", "area_check", "credentials", "greeting", "smalltalk", "goodbye", "sales_spam", "hiring"}
_DONE = re.compile(r"^\W*(no,?\s*)?(that'?s (all|it|everything)|nothing( else)?|all good|i'?m (all )?(good|fine|sorted)|"
                   r"that'?s (all|it) (for now|thanks)|no thanks?|nope|no)\W*(thanks?( you)?)?\W*$", re.I)


def _summary(lead, urgency, region):
    label = {"emergency": "Urgent", "soon": "Soon", "planning": "Planning"}[urgency]
    job = lead.get("job") or "enquiry"
    parts = [job.split(":")[0] if ":" in job else job[:60]]
    prop = " ".join(x for x in [f"{lead['storeys']}-storey" if lead.get("storeys", "").isdigit() else "",
                                lead.get("property_type", "") if lead.get("property_type") != "not sure" else ""] if x)
    for p in (prop, lead.get("postcode"), lead.get("address")):
        if p and p != "not sure":
            parts.append(p)
    if lead.get("insurance"):
        parts.append(f"insurance: {lead['insurance']}")
    if lead.get("preferred_time") and lead["preferred_time"] != "not sure":
        parts.append(f"preferred: {lead['preferred_time']}")
    if lead.get("callback"):
        parts.append(f"call back promised {lead['callback']}")
    reach = lead.get("phone") if lead.get("phone") not in (None, "not given", "not sure") else lead.get("email")   # how to get back to them
    who = " ".join(x for x in [lead.get("name"), reach] if x and x not in ("not sure", "not given"))
    if who:
        parts.append(who)
    return f"{label}: " + ", ".join(parts)


class ConfirmEndLayer:
    """Confirm and end: the steps and handlers of this layer (mixed into respond._Turn)."""

    def anything_else(self):
        last = next((m["text"] for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent" and m.get("text")), "")
        if re.search(r"anything else (i can|we can|to) help", last, re.I) and len(self.text) < 40:
            if _DONE.match(self.text) or _NO.search(self.text):     # "no" / "that's all": a clear goodbye
                return _reply(pack.tone_line(self.tenant, "goodbye"), "greeting", actions=[{"type": "end"}] if self.kind == "voice" else [])
            if _ACK.match(self.text):                                # "okay": not a goodbye, so don't end the call on it
                return _reply("No problem. If anything else comes up, just say.", "greeting")
        return None

    def finish_lead(self, prefix, path, answer_id):
        st = self.state
        st["lead"], _ = lead_quality.clean(st["lead"], self.region)   # never "Like" as a name or "8" as a number
        lead = st["lead"]
        st.pop("job_vague", None)
        if not lead.get("job"):
            lead["job"] = "callback request"
        if self.general:                               # nothing about a property or a roof is asked or kept
            for k in ("property_type", "storeys", "insurance", "urgency"):
                lead.pop(k, None)
        urgency = lead.get("urgency") if lead.get("urgency") in ("emergency", "soon", "planning") else _urgency(lead.get("urgency", ""))
        summary = _summary(lead, urgency, self.region)
        first = understand.greet_name(lead.get("name"))      # "Emily", "Dr Clarke"; nothing for "not given"
        thanks = f"Thanks{' ' + first if first else ''}."
        prefix = "" if prefix == "Thanks." else prefix
        actions = []
        if st.get("intent") == "sales_spam":
            try:
                self.notify(f"Message: {summary}", summary, lead, sms=False)
            except Exception:
                traceback.print_exc()
            self.conv["outcome"] = "message"
            st.update(flow=None, pending=None)
            text = f"{thanks} I've passed your details on to the team."
        elif self.recent_lead() and self.same_as_done(lead):   # "yes" again after it was passed on: no second, identical lead
            st.update(flow=None, pending=None)
            text = f"{thanks} Your details are already with the team, so they'll be in touch."
        else:
            when = lead.get("preferred_time") if st.pop("ring_back", None) else None
            when = when if when and _CALL_WHEN.fullmatch(when) else None        # "tomorrow at 3": said back, so they know it's noted
            lead_id = self.save_lead(lead, urgency, summary)
            st.update(flow=None, pending=None)
            st["done_lead"] = {"id": lead_id, "fields": dict(lead), "intent": st.get("intent"), "at": db.now().isoformat()}
            actions.append({"type": "lead_saved", "lead_id": lead_id})
            phone = lead.get("phone")
            if phone in ("not given", "not sure"):
                phone = None
            email = lead.get("email") if lead.get("email") not in (None, "not given", "not sure") else None
            if st.get("booking_id") and st["booking_id"] != st.get("booking_confirmed"):
                st["booking_confirmed"] = st["booking_id"]      # a later lead in this conversation isn't this visit
                self.confirm_booking(st["booking_id"], lead_id, lead)
                actions.append({"type": "booked", "booking_id": st["booking_id"], "when": lead.get("appointment")})
                follow = (
                    f"The team will call you on {phone} if anything changes." if phone
                    else f"The team will email you at {email} if anything changes." if email
                    else "See you then."
                )
                text = f"{thanks} You're booked in for {lead.get('appointment')}. {follow}"
            elif lead.get("callback"):              # after ringing the team: the promise we made, said again
                text = f"{thanks} I've passed your details on, and one of our experts will call you back {lead['callback']}."
            else:
                ours = self.fields.get("phone")
                text = f"{thanks} I've passed your details to the team" + (
                    f" and told them {when} is a good time to ring you{' on ' + phone if self.kind == 'chat' else ''}." if phone and when
                    else f" and they'll call you on {phone}." if phone and self.kind == "chat"
                    else f" and they'll email you at {email}." if not phone and email
                    else " and they'll call you back." if phone
                    # no way to reach them: say so, and how they can reach us, rather than promise a call back
                    else (f", but I don't have a number for you, so please call us on {ours} if you'd like to talk to them."
                          if ours else ", but I don't have a number for you, so they may not be able to get back to you."))
            if urgency == "emergency" and self.fields.get("callback_minutes"):
                text += f" They aim to call back within {pack.placeholder('callback_minutes', self.fields, self.region)}."
        # who they are and where the property is stay for the rest of the conversation; the job that was just
        # passed on doesn't, so a second request ("and a quote for the gutters too") is taken as a new one
        st["lead"] = {k: v for k, v in lead.items() if k in _KEPT_AFTER}
        return _reply(f"{prefix} {text}".strip(), path, answer_id=answer_id, actions=actions)

    def same_as_done(self, lead):
        done = (self.state.get("done_lead") or {}).get("fields")
        keys = ("name", "phone", "email", "job", "postcode")
        return bool(done) and all(done.get(k) == lead.get(k) for k in keys)

    def recent_lead(self):
        """The enquiry this conversation passed to the team a short while ago (within RECENT_S), or None."""
        done = self.state.get("done_lead") or {}
        try:
            age = (db.now() - datetime.fromisoformat(done["at"])).total_seconds()
        except (KeyError, TypeError, ValueError):
            return None
        return done if 0 <= age < RECENT_S else None

    def more_for_team(self):
        """Their details went to the team a moment ago and they say more ("it's the flat roof you fixed last month",
        "I'm in all day tomorrow"): it's added to that enquiry, not answered as a question or taken as a second job."""
        st = self.state
        if not self.recent_lead() or st.get("flow") or st.get("_side_of") or st.get("multi") or st.get("_rethinking"):
            return None
        if re.search(r"\bmy e-?mail( address)?( is|'s)\b", self.text, re.I) and not _QUESTION.search(self.text):
            return self.add_for_team(self.text)        # (the "@" read out as "at the rate" is not a question about rates)
        if _QUESTION.search(self.text) or not 3 <= len(self.text.split()) <= 80 or _PRICE_CUE.search(_no_spoken_at(self.text)):
            return None
        if self.intent in _ANSWERED:
            return None
        return self.add_for_team(self.text)

    def add_for_team(self, note):
        """Put what they just said on the enquiry the team already has, and tell the owner. -> reply"""
        done = self.state["done_lead"]
        fields, note = done["fields"], re.sub(r"\s+", " ", note).strip()[:300]
        fields["job"] = f"{fields.get('job') or 'enquiry'}; also: {note}"[:900]
        done["added"] = done.get("added", 0) + 1
        changed = {"fields.job": fields["job"], "updated_at": db.now()}
        # "my email is sam at gmail dot com", said after the details went in: it's their email, not only a note
        email = None
        if re.search(r"\be-?mail\b", note, re.I) and fields.get("email") in (None, "not given", "not sure"):
            m = _EMAIL_RE.search(note)
            email = m.group(0).rstrip(".") if m else _spoken_email(re.sub(r"^.*?\be-?mail( address)?( is|'s)?\s+", "", note, flags=re.I), self.own)
            if email:
                fields["email"] = changed["fields.email"] = email
        if not self.dry:
            db.leads.update_one({"_id": done["id"], "tenant_id": self.tenant["_id"]}, {"$set": changed})
            if done["added"] <= MAX_ADDED:
                who = fields.get("name") if fields.get("name") not in (None, "not given", "not sure") else "A customer"
                self.notify(f"Lead update: {who} added to their enquiry", f"{who} added: {note}", fields, sms=False)
        first = understand.greet_name(fields.get("name"))
        return _reply(f"Thanks{' ' + first if first else ''}, I've added that for the team, so they'll have it when they get "
                      "in touch. Is there anything else I can help with?", "flow")

    def passed_on(self):
        """The line for someone whose details the team already has ("yes" again, the same request once more)."""
        done = (self.state.get("done_lead") or {}).get("fields") or {}
        first = understand.greet_name(done.get("name"))
        return _reply(f"Thanks{' ' + first if first else ''}. Your details are already with the team, so they'll be in touch. "
                      "Is there anything else I can help with?", "flow")

    def confirm_booking(self, booking_id, lead_id, lead):
        """Link the booking to its lead and tell the owner, with a one-click 'add to calendar' link."""
        if self.dry:
            return
        db.bookings.update_one({"_id": booking_id}, {"$set": {"lead_id": lead_id, "customer": {
            k: lead.get(k) for k in ("name", "phone", "email", "postcode", "address", "job")}}})
        from app.utils import google_calendar
        try:
            google_calendar.sync_booking(self.tenant, booking_id)
        except Exception:
            traceback.print_exc()
        b = db.bookings.find_one({"_id": booking_id})
        if not b:
            return
        try:
            from app.services import webhook
            webhook.emit(self.tenant, "booking.created", {"booking_id": booking_id, "lead_id": lead_id,
                                                              "title": b.get("title"), "start": b.get("start"),
                                                              "end": b.get("end"), "customer": b.get("customer")})
        except Exception:
            traceback.print_exc()
        cals = [google_calendar.label(c) for c in google_calendar.targets(self.tenant, b)] if b.get("google_events") else []
        g_note = f"\nCalendar: {', '.join(cals)} (added automatically)" if cals else ""
        link = (f"\n\nOpen in Google Calendar: {booking.google_link(self.tenant, b)}" if cals
                else f"\n\nAdd to Google Calendar: {booking.google_link(self.tenant, b)}")
        body = (f"{b['title']} booked for {lead.get('appointment')}\n"
                + "\n".join(f"{k}: {v}" for k, v in questions.lead_labels(self.tenant, b["customer"]).items())
                + g_note
                + link
                + f"\nAll bookings (subscribe once in your calendar app): {booking.feed_url(self.tenant)}")
        subj = f"Booked: {lead.get('appointment')}, {lead.get('name') or 'customer'}"
        to = questions.lead_alerts(self.tenant, self.fields)
        if to:
            try:
                notify.send(self.tenant, "email", to, subj, body, html=email_template.render(subj, body, label="New booking"),
                            conversation_id=self.conv.get("_id"))
            except Exception:
                traceback.print_exc()
        if lead.get("phone"):
            name = self.fields.get("business_name") or "us"
            try:
                notify.send(self.tenant, "sms", lead["phone"], "Booking confirmed",
                            f"Your {b['title'].lower()} with {name} is booked for {lead.get('appointment')}.",
                            conversation_id=self.conv.get("_id"))
            except Exception:
                traceback.print_exc()

    def save_lead(self, lead, urgency, summary):
        lead_id = db.new_id("l")
        if self.dry:
            return lead_id
        doc = {"_id": lead_id, "tenant_id": self.tenant["_id"], "conversation_id": self.conv["_id"],
               "channel": self.channel, "fields": dict(lead), "urgency": urgency, "summary": summary,
               "questions": {k: questions.custom_text(self.tenant, k) for k in lead if k.startswith(questions.CUSTOM_PREFIX)},
               "created_at": db.now(), "notified_at": None}
        db.leads.insert_one(doc)
        try:
            from app.services import webhook
            webhook.emit(self.tenant, "lead.created", {"lead_id": lead_id, "conversation_id": self.conv["_id"],
                                                          "channel": self.channel, "fields": lead, "summary": summary,
                                                          "urgency": urgency})
        except Exception:
            traceback.print_exc()
        self.conv["lead_id"], self.conv["outcome"] = lead_id, "lead"
        try:
            self.notify(("URGENT lead: " if urgency == "emergency" else "New lead: ") + summary, summary, lead,
                        sms=True, urgent=urgency == "emergency")
            db.leads.update_one({"_id": lead_id}, {"$set": {"notified_at": db.now()}})
        except Exception:
            traceback.print_exc()
        return lead_id

    def notify(self, subject, summary, lead, sms=True, urgent=False):
        if self.dry:
            return
        labels = questions.lead_labels(self.tenant, lead)
        came_by = {"voice": "Phone call", "web_call": "Website call", "phone": "Phone call"}.get(self.channel, "Website chat")
        body = summary + "\n\n" + "\n".join(f"{k}: {v}" for k, v in labels.items()) + \
            f"\n\nCame in by: {came_by}\nConversation: {config.PUBLIC_URL.rstrip('/')}/dashboard#/conversations/{self.conv['_id']}"
        real = lambda v: v and v not in ("not given", "not sure")
        page = email_template.new_lead(
            self.fields.get("business_name") or self.tenant.get("name") or "your business", summary,
            [(k, v) for k, v in labels.items() if real(v)]
            + [("Came in by", came_by)],
            urgent, phone=lead.get("phone") if real(lead.get("phone")) else None,
            name=lead.get("name") if real(lead.get("name")) else None,
            link=f"{config.PUBLIC_URL.rstrip('/')}/dashboard#/leads")
        if subject.startswith(("Message:", "Lead update:")):   # a message taken, or more on a lead they already have
            page = email_template.render(subject, body, label="Message")
        email_to = questions.lead_alerts(self.tenant, self.fields)     # None: the business turned these emails off
        if email_to:
            notify.send(self.tenant, "email", email_to, subject, body, html=page, conversation_id=self.conv.get("_id"))
        to = (self.fields.get("on_call_phone") if urgent else None) or self.fields.get("phone")
        if sms and to:
            about = subject if summary in subject else f"{subject}. {summary}"
            call = f" Call {lead['phone']}." if real(lead.get("phone")) and lead["phone"] not in about else ""
            notify.send(self.tenant, "sms", to, subject, about + call, conversation_id=self.conv.get("_id"), team=bool(email_to) or urgent)
