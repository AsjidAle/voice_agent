"""Layer: Confirm and end. The enquiry passed on ("I've passed your details to the team and they'll call you
on..."), a visit booked and confirmed, the owner told, and the goodbye ("Anything else?" "No, that's all").

Steps, in run() order: anything_else. The details engine (Wrap-up) ends here: finish_lead, confirm_booking.
"""
import re

from ... import booking, config, db, email_template, notify, questions
from ...industry import roofing_guttering as pack
from .. import lead_quality
from .common import _ACK, _NO, _reply
from .project_scope import _urgency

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
    who = " ".join(x for x in [lead.get("name"), lead.get("phone")] if x and x != "not sure")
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
        st.update(flow=None, pending=None)
        urgency = lead.get("urgency") if lead.get("urgency") in ("emergency", "soon", "planning") else _urgency(lead.get("urgency", ""))
        summary = _summary(lead, urgency, self.region)
        first = "" if lead.get("name") in (None, "not given", "not sure") else lead["name"].split(" ")[0]
        thanks = f"Thanks{' ' + first if first else ''}."
        prefix = "" if prefix == "Thanks." else prefix
        actions = []
        if st.get("intent") == "sales_spam":
            self.notify(f"Message: {summary}", summary, lead, sms=False)
            self.conv["outcome"] = "message"
            text = f"{thanks} I've passed your details on to the team."
        elif self.same_as_done(lead):           # "yes" again after it was passed on: no second, identical lead
            text = f"{thanks} Your details are already with the team, so they'll be in touch."
        else:
            lead_id = self.save_lead(lead, urgency, summary)
            st["done_lead"] = {"id": lead_id, "fields": dict(lead)}
            actions.append({"type": "lead_saved", "lead_id": lead_id})
            phone = lead.get("phone")
            if st.get("booking_id"):
                self.confirm_booking(st["booking_id"], lead_id, lead)
                actions.append({"type": "booked", "booking_id": st["booking_id"], "when": lead.get("appointment")})
                text = (f"{thanks} You're booked in for {lead.get('appointment')}. "
                        + (f"The team will call you on {phone} if anything changes." if phone else "See you then."))
            elif lead.get("callback"):              # after ringing the team: the promise we made, said again
                text = f"{thanks} I've passed your details on, and one of our experts will call you back {lead['callback']}."
            else:
                email = lead.get("email") if lead.get("email") not in (None, "not given", "not sure") else None
                if phone in ("not given", "not sure"):
                    phone = None
                ours = self.fields.get("phone")
                text = f"{thanks} I've passed your details to the team" + (
                    f" and they'll call you on {phone}." if phone and self.kind == "chat"
                    else f" and they'll email you at {email}." if not phone and email
                    else " and they'll call you back." if phone
                    # no way to reach them: say so, and how they can reach us, rather than promise a call back
                    else (f", but I don't have a number for you, so please call us on {ours} if you'd like to talk to them."
                          if ours else ", but I don't have a number for you, so they may not be able to get back to you."))
            if urgency == "emergency" and self.fields.get("callback_minutes"):
                text += f" They aim to call back within {pack.placeholder('callback_minutes', self.fields, self.region)}."
        return _reply(f"{prefix} {text}".strip(), path, answer_id=answer_id, actions=actions)

    def same_as_done(self, lead):
        done = (self.state.get("done_lead") or {}).get("fields")
        keys = ("name", "phone", "email", "job", "postcode")
        return bool(done) and all(done.get(k) == lead.get(k) for k in keys)

    def confirm_booking(self, booking_id, lead_id, lead):
        """Link the booking to its lead and tell the owner, with a one-click 'add to calendar' link."""
        if self.dry:
            return
        db.bookings.update_one({"_id": booking_id}, {"$set": {"lead_id": lead_id, "customer": {
            k: lead.get(k) for k in ("name", "phone", "email", "postcode", "address", "job")}}})
        from .. import google_calendar
        google_calendar.sync_booking(self.tenant, booking_id)
        b = db.bookings.find_one({"_id": booking_id})
        cals = [google_calendar.label(c) for c in google_calendar.targets(self.tenant, b)] if b.get("google_events") else []
        g_note = f"\nCalendar: {', '.join(cals)} (added automatically)" if cals else ""
        link = (f"\n\nOpen in Google Calendar: {booking.google_link(self.tenant, b)}" if cals
                else f"\n\nAdd to Google Calendar: {booking.google_link(self.tenant, b)}")
        body = (f"{b['title']} booked for {lead.get('appointment')}\n"
                + "\n".join(f"{k}: {v}" for k, v in b["customer"].items() if v)
                + g_note
                + link
                + f"\nAll bookings (subscribe once in your calendar app): {booking.feed_url(self.tenant)}")
        subj = f"Booked: {lead.get('appointment')}, {lead.get('name') or 'customer'}"
        notify.send(self.tenant, "email", self.fields.get("email"), subj, body,
                    html=email_template.render(subj, body, label="New booking"))
        if lead.get("phone"):
            name = self.fields.get("business_name") or "us"
            notify.send(self.tenant, "sms", lead["phone"], "Booking confirmed",
                        f"Your {b['title'].lower()} with {name} is booked for {lead.get('appointment')}.")

    def save_lead(self, lead, urgency, summary):
        lead_id = db.new_id("l")
        if self.dry:
            return lead_id
        doc = {"_id": lead_id, "tenant_id": self.tenant["_id"], "conversation_id": self.conv["_id"],
               "channel": self.channel, "fields": dict(lead), "urgency": urgency, "summary": summary,
               "questions": {k: questions.custom_text(self.tenant, k) for k in lead if k.startswith(questions.CUSTOM_PREFIX)},
               "created_at": db.now(), "notified_at": None}
        db.leads.insert_one(doc)
        self.conv["lead_id"], self.conv["outcome"] = lead_id, "lead"
        self.notify(("URGENT lead: " if urgency == "emergency" else "New lead: ") + summary, summary, lead,
                    sms=True, urgent=urgency == "emergency")
        db.leads.update_one({"_id": lead_id}, {"$set": {"notified_at": db.now()}})
        return lead_id

    def notify(self, subject, summary, lead, sms=True, urgent=False):
        if self.dry:
            return
        labels = questions.lead_labels(self.tenant, lead)
        body = summary + "\n\n" + "\n".join(f"{k}: {v}" for k, v in labels.items()) + \
            f"\n\nConversation: {self.conv['_id']} ({self.channel})"
        real = lambda v: v and v not in ("not given", "not sure")
        page = email_template.new_lead(
            self.fields.get("business_name") or self.tenant.get("name") or "your business", summary,
            [(k, v) for k, v in labels.items() if real(v)]
            + [("Came in by", {"voice": "Phone call", "web_call": "Website call", "phone": "Phone call"}.get(self.channel, "Website chat"))],
            urgent, phone=lead.get("phone") if real(lead.get("phone")) else None,
            name=lead.get("name") if real(lead.get("name")) else None,
            link=f"{config.PUBLIC_URL.rstrip('/')}/dashboard#/leads")
        if subject.startswith("Message:"):      # a sales pitch the assistant took a message for: not a lead
            page = email_template.render(subject, body, label="Message")
        notify.send(self.tenant, "email", self.fields.get("email"), subject, body, html=page)
        to = (self.fields.get("on_call_phone") if urgent else None) or self.fields.get("phone")
        if sms and to:
            notify.send(self.tenant, "sms", to, subject, summary)
