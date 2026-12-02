"""Layer: Introduce the owner. Putting the caller in touch with the owner or the team.

A person asked for ("can I speak to the manager?"), a complaint, an existing job, sales calls and job seekers (taken
as a message), passing a live call or chat to someone (handover, or forwarding by the business's rules), and who will
call them back. Questions about the owner and the team themselves are answered from the business facts by the
Questions layer and tagged as this layer (layers.TOPICS).

Steps, in run() order: when_to_call, who_calls, when_callback, come_yourself, wants_person, complaint, person_intent, direct_intent.
"""
import re

from ... import db, handover
from ...industry import roofing_guttering as pack
from .. import forwarding, guard
from .common import _OWNER_CLAIM, _PRICE_CUE, _QUESTION, _reply, _WANT_HUMAN, _WANT_WORD

OPENINGS = {"emergency": "leak_now", "existing_job": "existing_job", "warranty_complaint": "complaint",
            "hiring": "hiring", "sales_spam": "sales"}   # pack entry used as the first line of the action
DIRECT_INTENTS = {"emergency", "human", "existing_job", "warranty_complaint", "sales_spam", "hiring"}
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


class IntroduceOwnerLayer:
    """Introduce the owner: the steps and handlers of this layer (mixed into respond._Turn)."""

    def wants_person(self):
        if _WANT_HUMAN.search(self.text) and _WANT_WORD.search(self.text) and not _OWNER_CLAIM.search(self.text):
            return self._done(self.human())         # "I want a manager", "get me a real human"
        return None

    def complaint(self):
        if _COMPLAINT.search(self.text) or _YOUR_WORK_FAILED.search(self.text):   # "you did a bad job on my roof"
            return self._done(self.action("warranty_complaint"))
        return None

    def person_intent(self):
        return self._done(self.human()) if self.intent == "human" else None

    def direct_intent(self):
        asked = bool(self.hit) and self.intent != "emergency" and bool(_QUESTION.search(self.text))
        if self.intent in DIRECT_INTENTS and (self.by == "keyword" or not self.hit) and not asked:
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
        if self.kind == "voice":
            conv = {**self.conv, "state": {**self.state, "human_requests": 2}}
            fw = forwarding.decide(self.tenant, "human", conv, fields=self.fields)
            forwarding.record(self.tenant, self.conv, "human", fw, self.dry)
            if fw["decision"] == "forward":
                return self.forward_reply("Let me put you through to someone who can help.", fw)
        self.state["offer"] = "human"           # "yes" starts taking details; anything else is answered as normal
        return _reply("Sorry, that's one I can't help with. I can get someone from the team to call you back, or you can ask me "
                      "about prices, the areas we cover or booking a visit. Would you like a call back?", "fallback")

    # -- actions --
    def human(self):
        self.state["human_requests"] = self.state.get("human_requests", 0) + 1
        if _ASKS_CALLBACK.search(self.text):     # a call back is what they asked for: not put through, not offered it again
            return self.start_flow("human", "Of course. I'll arrange for someone from the team to call you back.")
        if self.kind == "voice":
            fw = forwarding.decide(self.tenant, "human", self.conv, fields=self.fields)
            forwarding.record(self.tenant, self.conv, "human", fw, self.dry)
            if fw["decision"] == "forward":
                return self.forward_reply("Of course, I'll put you through now.", fw)
            if self.state["human_requests"] < 2:
                self.state["offer"] = "human"   # "yes" starts taking details for the call back
                return _reply("I can't put you through right now, but I can have someone from the team call you back. "
                              "Would you like that? Or tell me what it's about and I may be able to help.", "flow")
        elif handover.enabled(self.tenant):
            fw = forwarding.decide(self.tenant, "human", self.conv, fields=self.fields)
            forwarding.record(self.tenant, self.conv, "human", {**fw, "reason": fw["reason"] + " (chat: handover)"},
                              self.dry)
            ho = self.open_handover("human", {**fw, "reason": "Asked for a person"})
            self.state.update(flow=None, pending=None, offer=None)
            return _reply(handover.WAITING_LINE, "handover", actions=[handover.action(ho)])
        return self.start_flow("human", "Of course. I'll get someone from the team to call you back.")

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
        forwarding.record(self.tenant, self.conv, intent, fw, self.dry)
        if opening is None:
            opening = _approved_pack_text(self.tenant["_id"], OPENINGS.get(intent)) or self.default_opening(intent)
        if ho:
            r = self.start_flow(intent, f"{opening} {handover.WAITING_LINE_FLOW}", answer_id=answer_id)
            r["actions"].append(handover.action(ho))
            return r
        if fw["decision"] == "forward":
            who = "the on-call team" if intent == "emergency" else "the team"
            return self.forward_reply(f"{_first_sentences(opening, 2)} I'm putting you through to {who} now.", fw,
                                      answer_id=answer_id, intent=intent)
        return self.start_flow(intent, opening, answer_id=answer_id)

    def default_opening(self, intent):
        entry = next((e for e in pack.PACK if e["template_key"] == OPENINGS.get(intent)), None)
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
