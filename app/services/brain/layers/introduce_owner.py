"""Layer: Introduce the owner. Putting the caller in touch with the owner or the team.

A person asked for ("can I speak to the manager?"), a complaint, an existing job, sales calls and job seekers (taken
as a message), passing a live call or chat to someone (handover, or forwarding by the business's rules), and who will
call them back. Questions about the owner and the team themselves are answered from the business facts by the
Questions layer and tagged as this layer (layers.TOPICS).

Steps, in run() order: when_to_call, who_calls, when_callback, what_next, come_yourself, wants_person, complaint,
person_intent, direct_intent.
"""
import re

from app.models import db
from app.services import handover, own_site, transfers
from app.models.industry import roofing_guttering as pack
from app.services.brain import forwarding, guard, understand
from app.services.brain.layers.common import _OWNER_CLAIM, _PRICE_CUE, _QUESTION, _reply, _WANT_HUMAN, _WANT_WORD

OPENINGS = {"emergency": "leak_now", "existing_job": "existing_job", "warranty_complaint": "complaint",
            "hiring": "hiring", "sales_spam": "sales"}   # pack entry used as the first line of the action
DIRECT_INTENTS = {"emergency", "human", "existing_job", "warranty_complaint", "sales_spam", "hiring"}
# someone else speaking to a person: a question about how the business works, not this visitor asking for one
_OTHERS_ASK = re.compile(r"\b(can|could|do|does|will|would|how do|how can|what if|what happens (if|when))\b.{0,25}"
                         r"\b((my|our|your|the) )?(customers?|clients?|visitors?|callers?|users?|patients?|guests?|tenants?|they|people|"
                         r"someone who)\b.{0,25}\b(talk|speak|chat|get through|be put through|reach|ask for)\b", re.I)
# "my customers are older and they want to talk to a real person": a worry about the people who ring them, not a request
_OTHERS_WANT = re.compile(r"\b(customers?|clients?|visitors?|callers?|patients?|guests?|tenants?|folks?|people|they)\b.{0,30}"
                          r"\b(want|like|love|prefer|expect|need|rather)\w*\b.{0,25}\b(person|human|someone|somebody|people|voice)\b", re.I)
# a word or two that asks for a person and says nothing else: "human", "agent please", "real person", "customer service"
_JUST_A_PERSON = re.compile(r"^\W*(an? |the |to |to an? |some )?(real |live |actual |human )?(humans?|person|agent|operator|representative|"
                            r"rep|advis[eo]r|receptionist|customer (service|services|care|support)|support|sales( team)?|manager|"
                            r"supervisor|someone|somebody|help ?desk|help ?line)( please| pls| plz| now| thanks)?\W*$", re.I)
_WET = re.compile(r"\b(leak\w*|water\w*|rain\w*|drip\w*|pour\w*|flood\w*|wet|buckets?|soak\w*|gush\w*|damp)\b", re.I)
_COMING_DOWN = re.compile(r"\b(collaps\w*|cav(e|ed|ing)|fall(s|ing|en)?|fell|came down|com(e|ing) (down|off)|giving way|tree|branch|"
                          r"debris|blew|blown|ripped|storm|wind|gale|chimney|tiles?|slates?)\b", re.I)
_COMPLAINT = re.compile(r"\b(bad|poor|terrible|shoddy|awful|rubbish|botched|sloppy) (job|work|workmanship|repair)\b|"
                        r"\b(complain|complaint|not happy with|unhappy with|disappointed with|still leaking after)\b", re.I)

# "your bloody gutter work is leaking", "the repair your lads did has failed": their own work, so a complaint
_YOUR_WORK_FAILED = re.compile(r"\b(your|you guys'?) (\w+ ){0,2}(work|job|repair|repairs|team|roofers?|guys|lads|installation|"
                               r"fitters?)( (did|done|fitted|installed))?\b.{0,30}\b(leak\w*|broke\w*|fail\w*|falling|fell|damag\w*|"
                               r"caused|wrong|came off|cracked|not working)\b", re.I)
_WHO_CALLS = re.compile(r"\bwho\b.{0,40}\b(call|ring|phone|contact|get back|come out|visit)|\b(his|her|their) name\b|"
                        r"\bname\b.{0,50}\b(call|calling|ring|ringing|contact|visit|come out)|"
                        r"\b(call|calling|ring|ringing)\b.{0,40}\bname\b", re.I)

# "who would call me, and by when?", "what time would they get back to me?"
_WHAT_NEXT = re.compile(r"\b(what happens (now|next|then|after( that| this)?)|what('?s| is) (the )?next( step)?|what now|now what|"
                        r"what do i (need to |have to )?do (now|next)|what will happen|what'?s going to happen)\b", re.I)
_WHEN_CALLBACK = re.compile(r"\b(when|by when|what time|how (soon|long|quickly)|who)\b.{0,40}\b(call|ring|get back|reach( out)?|"
                            r"contact|hear (back )?from)\b.{0,15}\b(me|us|back)\b", re.I)

# "could you arrange me a callback?", "can someone ring me back?": they've asked for the call back already, so don't
# offer it to them again; take their details
_ASKS_CALLBACK = re.compile(r"\b(call ?-?backs?|ring ?-?backs?|(call|ring|phone|get back to) (me|us)( back)?|"
                            r"(give|gimme) (me|us) a (call|ring|bell)|(call|ring|phone) (me|us) back)\b", re.I)

# "when can I call you?", "what time can I ring the office?": when they're open, and the number. Not a request to be
# put through now
_WHEN_TO_CALL = re.compile(r"\b(when|what time|what times|what hours|what days|which days|how late|how early)\b.{0,25}\b(can|could|should|do|may) "
                           r"(i|we)\b.{0,12}\b(call|ring|phone|reach|contact|get hold of|speak to|talk to)\b", re.I)

# "can you personally come and climb the ladder?": the assistant can't, the team can
_YOU_PERSONALLY = re.compile(r"\b(can|could|will|would) you (personally|yourself|come yourself)\b|\byou personally\b", re.I)


def _approved_pack_text(tenant_id, template_key):
    if not template_key:
        return None
    d = db.answer_bank.find_one({"tenant_id": tenant_id, "template_key": template_key, "status": "approved"},
                                {"answer": 1})
    return d["answer"] if d else None


def _first_sentences(text, n):
    return " ".join(guard.split_sentences(text)[:n])


CALL_OFFER_LINE = ("Of course. The team is unavailable in chat at the moment, so calling is the fastest way to reach them. "
                   "Tap Call the team below and I will connect you directly.")

HOT_LEAD_LINE = ("I can help with that. The team can talk to you right now: tap Call the team below and I will connect you. "
                 "Or say yes and I'll take your details so they can get back to you.")

# "call me tomorrow", "ring me after 5", "I'm driving": a call back, not a call now
LATER = re.compile(r"\b(later|tomorrow|tonight|after|next (week|month)|(mon|tues?|wednes|thurs?|fri|satur|sun)day|this (afternoon|evening)|"
                   r"in (an?|one|two|a few|\d+|half an?) (hour|minute|min|day)s?|at \d|\d ?(am|pm|o'?clock)|not (right )?now|another time|"
                   r"when (i|you)|(i'?m|i am) (busy|driving|at work|in a meeting|on a job)|can'?t talk)\b", re.I)
# the part of it that says when, kept for the team ("tomorrow morning", "after 6", "Monday at 10")
_CALL_WHEN = re.compile(
    r"\b((today|tomorrow|tonight|(this|next) (morning|afternoon|evening|week)|(on |next )?(mon|tues|wednes|thurs|fri|satur|sun)day)"
    r"( (morning|afternoon|evening|lunchtime|night))?( (at|around|about|after|before|by|between) \d{1,2}([:.]\d\d)?( ?(am|pm|o'?clock))?"
    r"( (and|to) \d{1,2}( ?(am|pm))?)?)?|(at|around|about|after|before) \d{1,2}([:.]\d\d)?( ?(am|pm|o'?clock))?\b(?! ?\d)"
    r"( (today|tomorrow|tonight))?|in (an?|one|two|a few|\d+|half an?) (hour|minute|min|day)s?|after (work|lunch|school))\b", re.I)
# "just put me through", "connect me please": said whatever else is going on
# "nobody answered my email", "I'm still waiting for a call back": let down once already
_IGNORED = re.compile(r"\b(no ?(body|one)|never|hasn'?t|haven'?t|didn'?t|not) (has |have |ever )?(answer|repl(y|ied)|respond|got back|get back|got a reply|"
                      r"return|heard back|call(ed)? me)\w*\b.{0,20}\b(my|me|us|our|yet|back)\b|\bstill waiting (for|on) (a|an|the|your|someone|somebody) "
                      r"?(call|reply|answer|response|email|to)\b", re.I)
_HYPOTHETICAL_TEAM = re.compile(r"\b(if|when|what happens|my (team|staff|guys|receptionist)|customers?|leads?|they|clients?|ads?|them)\b", re.I)
PUT_ME = re.compile(r"\b(put me (straight )?(through|on)|connect me|transfer me|patch me through)\b", re.I)
CONNECT = re.compile(r"\b(connect|put) (me|us)\b|\bright now\b|\bnow (please|is (fine|good))\b|^\W*now\W*$|\btransfer me\b|\bstraight away\b", re.I)
_OFFERS_CALL = re.compile(r"\b(call(ing)? you|call ?back|give you a (quick )?call|contact(ing)? you|ring you|get back to you|to call)\b[^?]*\?\s*$", re.I)

# asking to be booked in: they get a time in the diary, not a ringing phone
_BOOK_ME = re.compile(r"\b(book|booking|appointment|appt|schedule|slot|reserve)\b", re.I)

# someone asked for by name: "Can I talk to Dave?", "put me through to John", "Is Dave there?"
_TALK_TO = re.compile(r"\b(?:speak|talk|chat|have a word)\s+(?:to|with)\s+(?P<a>[A-Za-z][\w'’-]+)|"
                      r"\b(?:put|get|pass)\s+me\s+(?:through\s+|over\s+|on\s+)?(?:to|onto)\s+(?P<b>[A-Za-z][\w'’-]+)", re.I)
_IS_X_THERE = re.compile(r"^\W*(?:(?:[Hh]i|[Hh]ello|[Hh]ey|[Hh]iya)\W+)?[Ii]s\s+(?P<c>[A-Z][a-z'’-]+)\s+"
                         r"(?:there|in|around|available|about|free|working|on today|in today)\b"
                         r"(?!\s+(?:in|for|on|at|to|with|from|outside|across|as|by)\s+(?!(?i:(?:the\s+)?(?:moment|minute|office|shop|yard|"
                         r"morning|afternoon|evening|week)\b|a\s+(?:quick\s+|brief\s+)?(?:call|chat|word|minute|moment|second|sec)\b|"
                         r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?\b|today\b|tomorrow\b))\w)")
# ("…available in Kenya", "…free for small firms": about a thing, not a person)
_NOT_A_PERSON_WORD = {"someone", "somebody", "anyone", "anybody", "a", "an", "the", "you", "your", "u", "him", "her", "them", "me", "us",
                      "sales", "support", "accounts", "people", "staff", "one", "my", "our", "whoever", "this", "that", "it",
                      "customer", "customers", "it's", "its", "there", "anything", "something", "everyone", "god", "myself",
                      "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march",
                      "april", "may", "june", "july", "august", "september", "october", "november", "december", "today",
                      "tomorrow", "tonight", "everything", "nothing", "parking", "delivery", "payment", "finance", "scaffolding",
                      "christmas", "easter", "google", "facebook", "whatsapp", "english", "spanish"}


def _person_asked_for(text):
    """-> the name of the person they asked for, or None."""
    m = _TALK_TO.search(text or "")
    who = (m.group("a") or m.group("b")) if m else None
    if who and (who.lower() in _NOT_A_PERSON_WORD or not (who[0].isupper() or understand.looks_like_name(who))):
        who = None
    if not who:
        m = _IS_X_THERE.match(text or "")
        who = m.group("c") if m and m.group("c").lower() not in _NOT_A_PERSON_WORD and understand.looks_like_name(m.group("c")) else None
    return who


class IntroduceOwnerLayer:
    """Introduce the owner: the steps and handlers of this layer (mixed into respond._Turn)."""

    def others_want_person(self):
        """On our own site: it's their customers who want a person, and they haven't asked to be put through themselves."""
        return bool(own_site.is_ours(self.tenant) and _OTHERS_WANT.search(self.text) and not PUT_ME.search(self.text)
                    and not re.search(r"\b(can|could|may) i\b|\bi('d| would)? (want|need|like|prefer)\b", self.text, re.I))

    def wants_person(self):
        if _IGNORED.search(self.text) and not self.state.get("flow") and not _HYPOTHETICAL_TEAM.search(self.text):
            return self._done(self.offer_connect("human", "I'm sorry nobody has got back to you. I can put you through to the team right "
                                                          "now. Shall I connect you, or would you rather they rang you later?")
                              or self.ring_back("human", "I'm sorry nobody has got back to you. I'll make sure the team sees this."))
        if _OTHERS_ASK.search(self.text) or self.others_want_person():
            return None                             # "can customers talk to a real person?": asks what the service does
        if _JUST_A_PERSON.match(self.text):
            return self._done(self.human())         # "human", "agent please", "customer service": what people type at a bot
        if _WANT_HUMAN.search(self.text) and _WANT_WORD.search(self.text) and not _OWNER_CLAIM.search(self.text):
            return self._done(self.human())         # "I want a manager", "get me a real human"
        if self.state.get("offer") != "put_through" and PUT_ME.search(self.text) and len(self.text) < 80 \
                and not _QUESTION.search(self.text):
            return self._done(self.human())         # "just put me through"
        if _person_asked_for(self.text) and not _OWNER_CLAIM.search(self.text):
            return self._done(self.human())         # "Can I talk to Dave?", "Is Dave there?": someone by name
        return None

    def complaint(self):
        if _COMPLAINT.search(self.text) or _YOUR_WORK_FAILED.search(self.text):   # "you did a bad job on my roof"
            return self._done(self.action("warranty_complaint"))
        return None

    def person_intent(self):
        from app.services.brain.layers.questions import _ASKS_PERSON
        return self._done(self.human(plain=bool(_ASKS_PERSON.search(self.text)))) if self.intent == "human" else None

    def direct_intent(self):
        asked = bool(self.hit) and self.intent != "emergency" and bool(_QUESTION.search(self.text))
        if self.intent in DIRECT_INTENTS and (self.by == "keyword" or not self.hit) and not asked:
            if self.intent == "existing_job" and re.search(pack.EARLIER_MESSAGE, self.text, re.I):
                # "did you get my message?": what was sent before isn't in front of the assistant, and it says so
                return self._done(self.action("existing_job", opening="I can't see earlier messages from here, but I can have "
                                                                       "the team get back to you about it."))
            return self._done(self.action(self.intent))
        return None

    def when_callback(self):
        f, t = self.fields, self.text
        if _WHEN_CALLBACK.search(t) and not _PRICE_CUE.search(t):
            _pending, again = self.pending_again()
            hours = pack.placeholder("office_hours", f, self.region) if f.get("office_hours") else None
            text = "Someone from the team will call you back" + (f", usually within office hours ({hours})" if hours else "") + "."
            if f.get("callback_minutes"):
                text += f" For emergencies they aim to call back within {pack.placeholder('callback_minutes', f, self.region)}."
            return _reply(text + again, "fact", sources=["office_hours", "callback_minutes"])
        return None

    def what_next(self):
        """'So what happens now?': where things stand and what the team does next (never "I don't have that information")."""
        if not _WHAT_NEXT.search(self.text) or len(self.text.split()) > 12:
            return None
        f = self.fields
        pending, again = self.pending_again()
        hours = pack.placeholder("office_hours", f, self.region) if f.get("office_hours") else None
        when = f", usually within office hours ({hours})" if hours else ""
        if pending:
            return _reply(f"Once I have your details I'll pass them to the team, and they'll get back to you{when}.{again}",
                          "fact", sources=["office_hours"])
        if self.recent_lead():
            return _reply(f"The team has your details and will be in touch{when}. Is there anything else I can help with?",
                          "fact", sources=["office_hours"])
        return _reply(f"Tell me what you need and I'll take a few details, then someone from the team will get back to you{when}. "
                      "What can I help you with?", "fact", sources=["office_hours"])

    def when_to_call(self):
        """'When can I call you?': the office hours and the number (never "I'll put you through", which a browser call
        can't do and wasn't asked). -> reply, or None."""
        f, t = self.fields, self.text
        if not _WHEN_TO_CALL.search(t):
            return None
        _pending, again = self.pending_again()
        hours = pack.placeholder("office_hours", f, self.region) if f.get("office_hours") else None
        phone = f.get("phone")
        if hours and phone:
            text = f"You can call us on {phone} during office hours, {hours}."
        elif phone:
            text = f"You can call us on {phone}."
        elif hours:
            text = f"The office is open {hours}."
        else:
            text = "The team can call you back instead, if you'd like."
        return self._done(_reply(text + again, "fact", sources=[k for k in ("office_hours", "phone") if f.get(k)]))

    def come_yourself(self):
        st = self.state
        if getattr(self, "area_said", False):
            return None
        if _YOU_PERSONALLY.search(self.text):
            pending, again = self.pending_again()
            if not pending:
                st["offer"] = "quote"
            return _reply("I'm an AI assistant, so I can't visit myself, but someone from the team can come out and take a look."
                          + (again or " Would you like me to arrange that?"), "fact")
        return None

    def who_calls(self):
        """'Who will call me back?', 'what's his name, the guy who'll ring me?': it's someone from the team. Never the
        assistant's own name (identity) and not just the office hours again."""
        t, st = self.text, self.state
        again = st.pop("asked_who", None)          # we answered this last turn: "…the name specifically?" is the same ask
        follow_up = again and re.search(r"\bname\b|\bwho\b", t, re.I) \
            and (_QUESTION.search(t) or re.search(r"\b(tell|let) me\b", t, re.I)) \
            and not re.search(r"\b(my|your) name\b|\bwho are you\b|\bi'?m\b|\bthis is\b", t, re.I)
        if not (_WHO_CALLS.search(t) or follow_up) or re.search(r"\b(his|her|their) name(?:'s| is)\b", t, re.I):
            return None
        st["asked_who"] = True
        pending = st.get("pending") if st.get("flow") == "qualify" else None
        hours = pack.placeholder("office_hours", self.fields, self.region) if self.fields.get("office_hours") else None
        biz = self.fields.get("business_name") or self.tenant.get("name") or "the business"
        if again:                                  # asked again: don't read the same lines out
            text = ("I'm sorry, I really don't know who it'll be. The team decides that when they pick up your enquiry, "
                    "and whoever calls will tell you their name.")
            return _reply(f"{text} {self.question(pending)}" if pending else text, "fact")
        text = (f"I can't say exactly who yet. It'll be someone from the {biz} team, and they'll introduce themselves "
                "when they call.")
        if hours:
            text += f" They usually call back within office hours ({hours})."
        if pending:
            text += f" {self.question(pending)}"
        return _reply(text, "fact", sources=["office_hours"] if hours else [])

    def escalate(self):
        """Two fallbacks in a row: forward (voice, if the rules allow) or take a callback."""
        if self.kind == "voice" and not own_site.is_ours(self.tenant):
            conv = {**self.conv, "state": {**self.state, "human_requests": 2}}
            fw = forwarding.decide(self.tenant, "human", conv, fields=self.fields)
            forwarding.record(self.tenant, self.conv, "human", fw, self.dry)
            if fw["decision"] == "forward" and self.can_put_through(fw):
                return self.forward_reply("Let me connect you with someone on the team who can help.", fw)
        self.state["offer"] = "human"           # "yes" starts taking details; anything else is answered as normal
        if self.general:                        # (no "areas we cover or booking a visit" for a business that isn't a trade)
            return _reply("I'm sorry, I haven't been able to answer that properly. Would you like someone from the team to "
                          "call you back about it?", "fallback")
        return _reply("I'm sorry, I'm unable to answer that directly. I can arrange for someone from the team to call you back, or you can ask me "
                      "about pricing, the areas we cover, or booking a visit. Would you like a callback?", "fallback")

    def can_put_through(self, fw):
        """On a call, is there really somebody the caller can be put through to right now? Never "I'm putting you
        through" followed by "nobody is free" when nobody could have been rung in the first place: a phone call needs
        a number to dial; a call on the website, when the business has a phone number here, needs somebody in its ring
        plan (never the assistant's own number, which would ring back into this call) and the team not already tried;
        a business without one can only offer the tap-to-call hand-over. Never when transfers are off for the business
        (app/transfers.py: an AI-only receptionist). -> bool"""
        if not transfers.allowed(self.tenant):
            return False
        if self.channel == "phone":
            return bool(fw.get("to")) and not self.state.get("rang_team")
        if self.channel != "voice":
            return True
        try:
            from app.http.controllers import twilio
            if twilio.ready(self.tenant):       # the website call rings the team itself (app/voice/web_transfer.py)
                to = handover.dial_number(fw.get("to"), self.region)
                return bool(to) and not self.state.get("rang_team") and bool(twilio.ring_plan(self.tenant, to))
            return handover.enabled(self.tenant)
        except Exception:      # noqa: BLE001 - no phone support on this server
            return False

    # -- actions --
    def carry_on(self, lead_in, path="flow", actions=None):
        """Asked for a person part-way through their details and nobody can take it this second: say so and carry on
        with the question we were on, so the team has their details whoever picks it up. -> reply, or None when no
        details are being taken."""
        st = self.state
        was = st.get("_side_of") or st
        if was.get("flow") != "qualify" or not was.get("pending"):
            return None
        st.update({k: was.get(k) for k in ("flow", "pending", "intent", "kind")}, offer=None)
        r = self.next_question(lead_in, path=path)     # the next detail we still need (one they declined isn't asked again)
        r["actions"] = (r.get("actions") or []) + (actions or [])
        if st.get("_side_of"):
            r["same_flow"] = True                    # side_question: the flow carries on as it was
        return r

    def human(self, plain=True):
        """A person is wanted. `plain`: they said so in words; a guess (by meaning only) is checked before a phone rings."""
        self.state["human_requests"] = self.state.get("human_requests", 0) + 1
        if self.state.get("connect_offers") or PUT_ME.search(self.text):     # we've offered, or there's no mistaking it: never
            self.state["human_requests"] = max(2, self.state["human_requests"])     # "shall I connect you?" once more
        if _ASKS_CALLBACK.search(self.text):     # they're here and the team may be free: now, unless they'd rather later
            return self.offer_connect("human") or \
                self.ring_back("human", "Of course. I'll take your details so the team can ring you.")
        if self.kind == "voice" and not transfers.allowed(self.tenant):
            # An AI-only receptionist cannot put a caller through: arrange a callback directly. The platform's own
            # receptionist follows the same package rule as every other tenant when live call transfer is enabled.
            reason = f"Asked for a person ({transfers.why_not(self.tenant)}: call back)"
            forwarding.record(self.tenant, self.conv, "human", {"decision": "message", "to": None, "reason": reason}, self.dry)
            r = self.carry_on("Of course. Someone from the team will call you back, so I'm taking your details.")
            if r:
                return r
            return self.start_flow("human", "Of course. I'll take your details so the team can ring you.")
        if self.kind == "voice":
            fw = forwarding.decide(self.tenant, "human", self.conv, fields=self.fields)
            unreachable = fw["decision"] == "forward" and not self.can_put_through(fw)
            if unreachable:   # never "I'll transfer you now" and straight away "nobody's free" (or the same again)
                fw = {**fw, "decision": "message", "reason": fw["reason"] + " (nobody could be rung: details taken)"}
            first = self.state["human_requests"] < 2
            if fw["decision"] == "forward" and first and not plain:
                fw = {**fw, "decision": "message", "reason": fw["reason"] + " (not said plainly: checked first)"}
            forwarding.record(self.tenant, self.conv, "human", fw, self.dry)
            if fw["decision"] == "forward":
                return self.forward_reply("Of course, I'll transfer you now.", fw)
            if not unreachable and first and self.connects_if_asked_again():
                self.state["offer"] = "put_through"      # the business's rule waits for a second request: a "yes" is one
                return _reply("I can put you through to the team. Shall I connect you now, or is there something I can help with first?",
                              "flow")
            if self.state["human_requests"] < 2 or unreachable:
                r = self.carry_on("I'm unable to connect you directly right now, so I'll take your details and have someone from the team call you back.")
                if r:
                    return r
                self.state["offer"] = "human"   # "yes" starts taking details for the call back
                return _reply("I'm unable to connect you directly right now, but I can arrange for someone from the team to call you back. "
                              "Would you like that, or feel free to let me know what you're calling about and I may be able to help.", "flow")
        elif handover.enabled(self.tenant):
            fw = forwarding.decide(self.tenant, "human", self.conv, fields=self.fields)
            ring = self.call_instead(fw)
            if ring:
                # the team isn't on the chat (out on jobs): a call on the website instead, which rings their phones
                forwarding.record(self.tenant, self.conv, "human",
                                  {"decision": "forward", "to": ring, "reason": "Asked for a person (chat: call offered)"}, self.dry)
                self.state.update(flow=None, pending=None, offer=None, call_offer=ring)
                return _reply(CALL_OFFER_LINE, "handover", actions=[{"type": "call_offer"}])
            forwarding.record(self.tenant, self.conv, "human", {**fw, "reason": fw["reason"] + " (chat: handover)"},
                              self.dry)
            ho = self.open_handover("human", {**fw, "reason": "Asked for a person"})
            r = self.carry_on(f"Of course. {handover.WAITING_LINE_FLOW}", path="handover", actions=[handover.action(ho)])
            if r:
                return r
            self.state.update(flow=None, pending=None, offer=None)
            known = (self.state.get("lead") or {}).get("phone") or (self.state.get("lead") or {}).get("email") or self.recent_lead()
            if not known:                             # if nobody joins, or they leave first, we can still reach them
                r = self.start_flow("human", "Of course. I'm getting someone from the team for you now.")
                r["path"], r["actions"] = "handover", (r.get("actions") or []) + [handover.action(ho)]
                return r
            return _reply(handover.WAITING_LINE, "handover", actions=[handover.action(ho)])
        return self.start_flow("human", "Of course. I'll take your details so the team can ring you.")

    def can_connect_now(self):
        """Could a person really take this visitor right now: a phone that would ring, or the team on the chat in
        office hours? Nothing that follows ("Shall I put you through?") is offered otherwise."""
        if self.state.get("rang_team"):
            return False
        if self.kind == "voice":
            return transfers.allowed(self.tenant) and self.connects_if_asked_again()
        if not handover.enabled(self.tenant):
            return False
        rules = self.tenant.get("forwarding") or {}
        if rules.get("live_chat"):
            return forwarding.in_office_hours(self.tenant, self.fields)
        conv = {**self.conv, "state": {**self.state, "human_requests": 2}}
        return bool(self.call_instead(forwarding.decide(self.tenant, "human", conv, fields=self.fields)))

    def ring_back(self, intent, opening):
        """They want a call, not a visit: their details, and when to ring. A time they named is kept for the team and
        not asked again; appointment times aren't offered to someone who asked to be rung."""
        when = _CALL_WHEN.search(self.text)
        self.state["ring_back"] = True
        if when:
            self.state.setdefault("lead", {})["preferred_time"] = when.group(0)
        return self.start_flow(intent, opening)

    def next_step(self, r):
        """An answer that lands is followed, once in a conversation, by the next step: the team now if they can be
        reached, else a call back. Someone who is interested isn't left to think of it. -> the reply"""
        st = self.state
        if not r or not r.get("text") or st.get("next_step") or st.get("flow") or st.get("offer") or st.get("no_offer") \
                or st.get("connect_offers") or st.get("done_lead") or r["text"].rstrip().endswith("?"):
            return r
        st["next_step"] = True
        if self.can_connect_now():
            st["connect_offers"] = 1
            st.update(offer="put_through", put_else="human", put_asked=False)
            r["text"] += " Would you like to talk it through with the team now?"
        else:
            st["offer"] = "human"
            r["text"] += " Would you like the team to ring you about it?"
        return r

    def offer_connect(self, otherwise, line=None):
        """A lead is warmest while they're here: someone who asks to be rung, or for a demo, is first offered the team
        now. Said no, or named a later time: their details are taken for a call back (offer_turn), as they are when
        nobody can be reached. `otherwise`: the intent those details are taken for. -> reply, or None to take them now."""
        st = self.state
        if st.get("flow") or st.get("connect_offers", 0) >= 2 or LATER.search(self.text) or not self.can_connect_now():
            return None
        st["connect_offers"] = st.get("connect_offers", 0) + 1
        st.update(offer="put_through", put_else=otherwise, put_asked=True)
        return _reply(line or "I can put you through to the team right now, while you're here. Shall I connect you, or would you "
                              "rather they rang you later?", "flow")

    def connect_instead(self, text):
        """A reply that ends by offering a call back, when the team could take them now: offers that instead. -> text"""
        st = self.state
        sents = guard.split_sentences(text or "")
        if not sents or st.get("flow") or st.get("offer") != "human" or not _OFFERS_CALL.search(sents[-1]) \
                or st.get("no_offer") or st.get("connect_offers", 0) >= 2 or not self.can_connect_now():
            return text
        st["connect_offers"] = st.get("connect_offers", 0) + 1
        st.update(offer="put_through", put_else="human", put_asked=False)
        return " ".join(sents[:-1] + ["Shall I put you through to them now?" if re.search(r"\bteam\b", " ".join(sents[:-1]), re.I)
                                      else "Shall I put you through to the team now?"])

    def connects_if_asked_again(self):
        """Would one more request put this caller through right now (the forwarding rule asks for two)?"""
        conv = {**self.conv, "state": {**self.state, "human_requests": 2}}
        fw = forwarding.decide(self.tenant, "human", conv, fields=self.fields)
        return fw["decision"] == "forward" and self.can_put_through(fw)

    def hot_lead(self, intent):
        """A hot lead while the team can really be rung: put through on a call, offered the call in the chat, instead
        of a list of questions. Hot means what the forwarding rules say (a new roof, an insurance claim); for a
        business that isn't a trade, anyone asking for a quote. Once per conversation, never for someone asking to be
        booked in, never when nobody could pick up or the business turned it off (Call forwarding -> hot leads).
        -> reply, or None to carry on and take the details."""
        st, rules = self.state, self.tenant.get("forwarding") or pack.FORWARDING_DEFAULT
        if rules.get("live_hot_leads", True) is False or st.get("hot_lead") or st.get("rang_team") or st.get("flow") == "qualify" \
                or self.recent_lead() or _BOOK_ME.search(self.text):
            return None
        rule = "quote_reroof" if self.general and intent == "quote" else intent
        fw = forwarding.decide(self.tenant, rule, self.conv, fields=self.fields)
        if fw["decision"] != "forward":
            return None
        joins_chat = self.kind == "chat" and rules.get("live_chat") and handover.enabled(self.tenant)
        if not joins_chat and not (self.call_instead(fw) if self.kind == "chat" else self.rings(fw)):
            return None
        st["hot_lead"] = intent
        if not (st.get("lead") or {}).get("job"):        # kept for whoever picks up, and if nobody does
            label = "enquiry" if self.general else pack.JOB_LABELS.get(intent, intent)
            st.setdefault("lead", {})["job"] = f"{label}: {self.text[:160]}"
        if joins_chat:
            forwarding.record(self.tenant, self.conv, intent, {**fw, "reason": fw["reason"] + " (chat: handover)"}, self.dry)
            ho = self.open_handover(intent, fw)
            r = self.start_flow(intent, f"I can help with that. {handover.WAITING_LINE_FLOW}")
            r["actions"] = (r.get("actions") or []) + [handover.action(ho)]
            return r
        if self.kind == "chat":
            forwarding.record(self.tenant, self.conv, intent, {**fw, "reason": fw["reason"] + " (chat: call offered)"}, self.dry)
            st.update(offer=intent, call_offer=self.call_instead(fw))
            return _reply(HOT_LEAD_LINE, "handover", actions=[{"type": "call_offer"}])
        forwarding.record(self.tenant, self.conv, intent, fw, self.dry)
        return self.forward_reply("I can help with that. I'm putting you through to the team now.", fw, intent=intent)

    def rings(self, fw):
        """On a call: would a phone really ring? (can_put_through also allows the tap-to-call button.)"""
        if not self.can_put_through(fw):
            return False
        if self.channel == "phone":
            return True
        from app.http.controllers import twilio
        return twilio.ready(self.tenant)

    def call_instead(self, fw):
        """Asked for a person in the chat: -> the number to ring when the website call that rings the team's phones
        should be offered instead of a chat handover, else None. Offered when the business hasn't said it's on the
        chat (Call forwarding -> "I'm available to chat"), such a call can be made (calls are on, a phone number
        here, the team not already rung in this conversation) and there's someone to ring now: the number of the
        forwarding rule that matched, or in office hours the first number the business gave us (a chat handover
        never waited for a second request either)."""
        rules = self.tenant.get("forwarding") or {}
        if rules.get("live_chat") or self.state.get("rang_team") or not transfers.allowed(self.tenant):
            return None
        try:
            from app.http.controllers.widget import call_enabled
            from app.http.controllers import twilio
            if not (call_enabled(self.tenant) and twilio.ready(self.tenant)):
                return None
            to = fw.get("to") if fw.get("decision") == "forward" else None
            if not to and forwarding.in_office_hours(self.tenant, self.fields):
                numbers = list((rules.get("numbers") or {}).values()) + list(twilio.flow(self.tenant)["ring_numbers"] or [])
                to = next((n for n in numbers if n and twilio.ring_plan(self.tenant, n)), None)
            return to if to and twilio.ring_plan(self.tenant, to) else None
        except Exception:      # noqa: BLE001 - no phone support on this server: the chat handover as before
            return None

    def open_handover(self, intent, fw):
        """Open (or reuse) this conversation's handover; test mode only pretends."""
        rules = self.tenant.get("forwarding") or pack.FORWARDING_DEFAULT
        to = fw.get("to") or forwarding._number(rules, self.fields, "on_call" if intent == "emergency" else "office")
        to = handover.dial_number(to, self.region) or to
        if self.dry:
            return {"_id": None, "status": "waiting", "to_number": to, "created_at": db.now()}
        ho, _ = handover.start(self.tenant, self.conv, self.channel, fw.get("reason") or intent, to,
                               urgent=intent == "emergency", fields=self.fields)
        return ho

    def action(self, intent, opening=None, answer_id=None):
        """Emergency, existing job, complaint, sales, hiring: forward (voice) or take details."""
        fw = forwarding.decide(self.tenant, intent, self.conv, fields=self.fields)
        ho = None
        if self.kind == "chat" and fw["decision"] == "forward":
            if handover.enabled(self.tenant):  # a person joins the chat; meanwhile the details are taken
                ho = self.open_handover(intent, fw)
                fw = {**fw, "reason": fw["reason"] + " (chat: handover)"}
            else:
                fw = {**fw, "decision": "message", "reason": fw["reason"] + " (chat: callback offered)"}
        if self.kind == "voice" and fw["decision"] == "forward" and not self.can_put_through(fw):
            fw = {**fw, "decision": "message", "reason": fw["reason"] + " (nobody could be rung: details taken)"}
        forwarding.record(self.tenant, self.conv, intent, fw, self.dry)
        if opening is None and intent == "emergency" and not _WET.search(self.text) and _COMING_DOWN.search(self.text):
            # a roof caving in, tiles falling into the street: keep clear of it (not the bucket-and-electrics advice for water)
            opening = _first_sentences(_approved_pack_text(self.tenant["_id"], "storm_damage") or self.default_opening("storm"), 1)
        if opening is None:
            opening = _approved_pack_text(self.tenant["_id"], OPENINGS.get(intent)) or self.default_opening(intent)
        if ho:
            r = self.start_flow(intent, f"{opening} {handover.WAITING_LINE_FLOW}", answer_id=answer_id)
            r["actions"].append(handover.action(ho))
            return r
        if fw["decision"] == "forward":
            who = "the on-call team" if intent == "emergency" else "the team"
            # (not the opening's own question: "Can I take your name?" just before putting them through)
            lead_in = " ".join(x for x in guard.split_sentences(opening)[:2] if not x.rstrip().endswith("?"))
            return self.forward_reply(f"{lead_in} I'm transferring you to {who} now.".strip(), fw,
                                      answer_id=answer_id, intent=intent)
        return self.start_flow(intent, opening, answer_id=answer_id)

    def default_opening(self, intent):
        if self.general and intent == "existing_job":    # no "job" for a business that isn't a trade
            return "I can't see your details from here, but I can have the team get back to you about it."
        entry = next((e for e in pack.PACK if e["template_key"] == OPENINGS.get(intent, "storm_damage" if intent == "storm" else None)), None)
        return self.fill(entry["answer"]) if entry else "I can help with that."

    def forward_reply(self, text, fw, answer_id=None, intent="human"):
        self.conv["outcome"] = "forwarded"
        action = {"type": "forward", "to": fw["to"], "reason": fw["reason"],
                  "no_answer_seconds": (self.tenant.get("forwarding") or pack.FORWARDING_DEFAULT).get("no_answer_seconds", 20)}
        actions = [action]
        # web voice can't dial out, so the team is told and the visitor can tap to call (phone: a real transfer)
        if self.channel != "phone" and handover.enabled(self.tenant):
            actions.append(handover.action(self.open_handover(intent, fw)))
        return _reply(text, "flow", answer_id=answer_id, actions=actions)
