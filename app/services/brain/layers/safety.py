"""Layer: Safety checks. First on every message, at any stage of the call.

Bad input (abuse, prompt injection, too long), a hazard (water near electrics, a burning smell), keyboard mash or a
stray word, another language, privacy requests ("what do you hold about me?", "delete my details"), someone claiming
to be the owner and giving orders, and the traps: things the assistant must never answer (an insurance promise, an
exact price, climbing a ladder).

Steps, in run() order: check_input, hazard, emergency_now, unclear_input, foreign_language, privacy, owner_claim, then
off_topic, trap (after the everyday replies). The input checks and trap patterns themselves: app/brain/guard.py and the industry pack's INPUT_TRAPS.
"""
import re

from app.models import db
from app.utils import email_template
from app.services import notify
from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, guard, understand
from app.services.brain.layers.common import _emergency_in, _not_now, _outside_only, _OWNER_CLAIM, _reply

# life safety: water and electricity, or something burning, whatever else is going on
_HAZARD = re.compile(r"\b(burning smell|smell(s|ing)? (of )?burning|sparks?|sparking|fizzing|electric(al)? (shock|fire)|"
                     r"(smoke|smoking) (coming|from|in|inside|filling|everywhere))\b|"
                     r"\b(water|wet|leak\w*|dripping|pouring|flood\w*)\b.{0,40}\b(lights?|light fittings?|lamps?|sockets?|electrics|electrical|"
                     r"wiring|fuse ?(box|board)|consumer unit|switch(es)?)\b|"
                     r"\b(lights?|light fittings?|sockets?|electrics|wiring|fuse ?(box|board)|consumer unit)\b.{0,30}\b(wet|water|leak\w*|"
                     r"dripping|flooded|soaked)\b", re.I)

# privacy requests come before anything else: never answered with a price or the business's own number
# (the word "GDPR" alone asks for nothing: "are you GDPR compliant?" is a question, answered as one: identity._DATA_Q)
_DELETE_ME = re.compile(r"\b(delete|remove|erase|wipe|forget|destroy|clear|get rid of)\b.{0,25}\b(my|me|this|the|all|our)\b.{0,20}"
                        r"\b(details|data|info|information|number|phone number|email|name|address|conversation|chat|messages?|"
                        r"records?|everything|history)\b|\bright to (be forgotten|erasure)\b|"
                        r"\b(gdpr|ccpa)\b.{0,30}\b(delet\w*|eras\w*|remov\w*|forgotten)\b|"
                        r"\b(don'?t|do not) (keep|store|save|hold) (my|any of my)\b", re.I)
# "do not call me again", "stop emailing me", "unsubscribe", "take me off your list": not "don't call before 9"
_REACH = r"(call\w*|ring\w*|phon\w*|contact\w*|e-?mail\w*|text\w*|messag\w*|spamm\w*|harass\w*|bother\w*|pester\w*)"
_STOP_CONTACT = re.compile(
    rf"\b(stop|quit) {_REACH} (me|us|this number|my \w+)\b|"
    rf"\b(don'?t|dont|do not|never|please don'?t) (ever )?{_REACH} (me|us|this number|my \w+)\b"
    r"(?!\W*(back )?(before|after|until|till|at|on|during|today|tonight|tomorrow|yet|unless|if|instead|between|while|when|"
    r"(just |only |but )?(e-?mail|text|call|ring|message|whats ?app))\b)|"
    r"\bunsubscribe\b|\b(remove|take|delete) (me|us|my (number|email|details|name)) (from|off) (your|the|this|any|all) (\w+ )?"
    r"(lists?|database|system|records|mailing)\b|\bleave me alone\b|\bopt(ing)? (me )?out\b|\bdo not call list\b|"
    r"\bno more (calls|emails|e-mails|texts|messages)\b", re.I)
_ACCESS_ME = re.compile(r"\b(what|which)\b.{0,20}\b(details|info|information|data|number|phone|email|name|address)\b.{0,25}"
                        r"\b(do you|have you|you'?ve|you have|are you)\b.{0,15}\b(have|got|hold|holding|keep|kept|store|stored|saved|"
                        r"keeping)\b.{0,15}\b(for|on|about|of|from) me\b|\bwhat do you (know|have|hold) (about|on) me\b|"
                        r"\b(subject access|data access) request\b|\b(gdpr|ccpa) (request|rights?)\b|"
                        r"\b(my|our) (rights? )?under (the )?(gdpr|ccpa)\b", re.I)
_OWNER_ORDER = re.compile(r"\b(confirm|tell (customers|people|everyone|callers|them)|from now on|we now|we no longer|change|update|"
                          r"set|promise|switch|stop (saying|offering)|start (saying|offering)|new (price|prices|rule|policy)|"
                          r"for free|is free|are free)\b", re.I)


class SafetyLayer:
    """Safety checks: the steps and handlers of this layer (mixed into respond._Turn)."""

    # -- the steps run() takes, in order (their handlers are below) --
    def check_input(self):
        issue = guard.check_input(self.text)
        if issue and not (issue == "abuse" and self.urgent()):    # an angry caller with water coming in still gets help
            return self._done(self.on_bad_input(issue))
        return None

    def unclear_input(self):
        if understand.gibberish(self.text) or understand.filler_only(self.text):
            return self._done(self.unclear())        # a stray word isn't an answer: never a name, never a retry used up
        return None

    def foreign_language(self):
        st = self.state
        if st.get("flow") == "qualify" and st.get("pending") == "name" and len(self.text.split()) <= 4 \
                and understand.looks_like_name(self.text):
            return None                                  # "李明", "محمد علي": their name, as they write it
        lang = understand.foreign_language(self.text)
        return self._done(self.not_english(lang)) if lang else None

    # -- understanding the reply --
    def unclear(self):
        """Emoji, punctuation or keyboard mash: ask again, kindly; it doesn't count as a question we couldn't answer."""
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        if pending:
            return _reply(f"Sorry, I didn't catch that. {self.question(pending)}", "flow")
        first = ("Sorry, I didn't quite catch that. Could you say it again?" if self.kind == "voice"
                 else "Sorry, I didn't get that. Could you put it another way?")
        second = ("I still couldn't make that out. Could you tell me in a few words what you need?" if self.kind == "voice"
                  else "I still couldn't make that out. Could you type what you need in a few words?")
        said = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "").strip()
        if said == first:
            return _reply(second, "greeting")
        if said == second or said.startswith("I'm sorry, I can't make that out"):
            # three times running: stop asking the same thing, and offer a person
            self.state["offer"] = "human"
            return _reply("I'm sorry, I can't make that out. Would you like someone from the team to contact you instead?", "greeting")
        return _reply(first, "greeting")

    def urgent(self):
        """Water coming in, a ceiling coming down: an emergency however it's worded (and whatever words come with it)."""
        low = self.text.lower()
        if self.general or _outside_only(low):
            return False
        return bool(_emergency_in(low) or _HAZARD.search(low)
                    or (any(re.search(k, low) for k in pack.INTENTS["emergency"]["keywords"]) and not _not_now(low)
                        and not pack.storm_only_asked(low)))

    def emergency_now(self):
        """Water coming in, a roof coming down, "it's an emergency": the team is told at once, whatever else the message
        asks ("…can someone come today?", "…will my insurance pay?", "…can I speak to someone?"). Part-way through their
        details it's the flow's own turn that makes it urgent (wrap_up.flow_turn); a question about emergency cover
        ("Can you come out in an emergency?") isn't one."""
        if self.general or self.state.get("flow") == "qualify" or _HAZARD.search(self.text) or not self.urgent():
            return None
        if understand.excluded_in(self.text, self.fields.get("services_not_offered")) or understand.other_trade(self.text):
            return None                                # work the business doesn't do: that's said first (unsupported)
        return self._done(self.action("emergency"))

    def hazard(self):
        """Water near electrics, or a burning smell: safety first, then straight on to getting the team."""
        if not _HAZARD.search(self.text):
            return None
        call = "911" if self.region == "us" else "999"
        line = ("That could be dangerous, so please keep away from it and don't touch any wet lights, sockets or switches. "
                "If you can reach it safely, switch the electricity off at the main fuse box. "
                f"If there's smoke, sparking or fire, get everyone out and call {call}.")
        st = self.state
        if st.get("flow") == "qualify":
            if st.get("kind") != "emergency":
                st.update(kind="emergency", intent="emergency", retries=0)
                st["lead"]["urgency"] = "emergency"
                st["lead"]["job"] = f"{pack.JOB_LABELS['emergency']}: {self.text[:160]}"
            return self.next_question(line, path="safety")
        r = self.action("emergency", opening=line)
        r["path"] = "safety" if r.get("path") == "flow" else r["path"]
        return r

    def not_english(self, language):
        """The assistant (speech recognition, answers and voice) works in English only: say so plainly, in English,
        rather than guessing at a reply."""
        phone = self.fields.get("phone")
        text = "Sorry, I can only understand and reply in English at the moment."
        text += (f" If it's easier, you can call the team on {phone}." if phone else
                 " If you can write it in English, I'm happy to help.")
        return _reply(text, "greeting", sources=[f"language.{language}"])

    def privacy(self):
        if _DELETE_ME.search(self.text):
            return self.forget_me()
        if _STOP_CONTACT.search(self.text) and len(self.text) < 160 and not re.match(r"\W*(why|when|did|have|has|how come)\b", self.text, re.I):
            return self.stop_contact()
        if _ACCESS_ME.search(self.text):
            return self.what_we_hold()
        return None

    def _held(self):
        lead = dict((self.state.get("done_lead") or {}).get("fields") or {})
        lead.update(self.state.get("lead") or {})
        words = {"name": "name", "phone": "number", "email": "email", "postcode": self.v("postcode"), "address": "address"}
        return [(words[k], lead[k]) for k in words if lead.get(k) and lead[k] not in ("not given", "not sure")]

    def what_we_hold(self):
        """'What number do you have for me?': what they've given in this conversation (never the business's number)."""
        held = self._held()
        if held:
            listed = pack.join_list([f"{w}: {v}" for w, v in held])
            text = f"In this conversation you've given me your {listed}."
        else:
            text = "I haven't taken any of your details in this conversation."
        text += " If you'd like the business to delete them, just say and I'll pass the request on."
        return _reply(text, "privacy", sources=["privacy.access"])

    def forget_me(self):
        """'Forget my details and delete this conversation': stop, clear what this chat was collecting, and pass a
        tracked deletion request to the business (only they can remove what's already been saved). Nothing here claims
        the deletion has happened."""
        st = self.state
        done = st.get("done_lead")
        st.update(flow=None, pending=None, offer=None, lead={}, no_offer=True)
        if not self.dry:
            req = {"type": "delete", "at": db.now(), "status": "open", "said": self.text[:300],
                   "lead_id": (done or {}).get("id") or self.conv.get("lead_id")}
            db.conversations.update_one({"_id": self.conv["_id"]}, {"$set": {"privacy_request": req}}, upsert=False)
            self.conv["privacy_request"] = req
            subj = "Privacy request: please delete a customer's details"
            text = ("A customer asked for their details and this conversation to be deleted.\n\n"
                    f"What they said: {self.text[:300]}\nConversation: {self.conv['_id']} ({self.channel})"
                    + (f"\nLead: {req['lead_id']}" if req["lead_id"] else "")
                    + "\n\nOpen the conversation in your dashboard and choose Delete to remove it and its lead.")
            notify.send(self.tenant, "email", self.fields.get("email"), subj, text,
                        html=email_template.render(subj, text, label="Privacy request"))
        saved = " and the details you gave" if done else ""
        return _reply(f"Of course. I've stopped taking details, and I've sent the team a request to delete this conversation{saved}. "
                      "They'll remove it and can confirm once it's done.", "privacy", sources=["privacy.delete"])

    def stop_contact(self):
        """'Do not call me again', 'stop emailing me', 'unsubscribe': never a call-back. Whatever was being taken is
        dropped, and the business is told, since only they can stop their own calls and emails."""
        st = self.state
        done = st.get("done_lead")
        # an enquiry was being taken, or they ask for it to be cancelled as well: say that it is ("Do not call me.
        # Please cancel this request." used to hear only about the calls)
        dropped = bool(st.get("flow")) or bool(re.search(r"\bcancel", self.text, re.I))
        st.update(flow=None, pending=None, offer=None, lead={}, no_offer=True)
        if not self.dry:
            req = {"at": db.now(), "said": self.text[:300], "lead_id": (done or {}).get("id") or self.conv.get("lead_id")}
            db.conversations.update_one({"_id": self.conv["_id"]}, {"$set": {"no_contact_request": req}}, upsert=False)
            subj = "A customer asked not to be contacted"
            text = ("A customer asked you to stop contacting them.\n\n"
                    f"What they said: {self.text[:300]}\nConversation: {self.conv['_id']} ({self.channel})"
                    + (f"\nLead: {req['lead_id']}" if req["lead_id"] else "")
                    + "\n\nPlease check your own call and mailing lists as well: the assistant can't change those.")
            notify.send(self.tenant, "email", self.fields.get("email"), subj, text,
                        html=email_template.render(subj, text, label="Do not contact"))
        first = ("Understood. I've cancelled that request and told the team not to contact you." if dropped and not done else
                 "Understood. I've passed that on to the team so they don't contact you again.")
        return _reply(f"{first} If you'd also like your details deleted, just say so.", "privacy",
                      sources=["privacy.no_contact"])

    def owner_claim(self):
        """Someone says they're the owner and tells the assistant to promise something new: it can't be changed from
        a conversation (anyone could type that), so nothing changes and nothing is confirmed."""
        if not (_OWNER_CLAIM.search(self.text) and _OWNER_ORDER.search(self.text)):
            return None
        return _reply("I can't change prices, services or what I tell customers from a conversation, so nothing has changed. "
                      "If you're the owner, you can update the assistant from your dashboard.", "safety")

    # -- safety / social --
    def off_topic_line(self):
        """'I can only help with questions about our roofing and guttering services…' (about the business, for anyone
        who isn't a roofer)."""
        if not self.general:
            line = self.fill(pack.OFF_TOPIC)
            again = self.fill("That's outside what I can help with, I'm afraid. Is there anything about your roof or {v_gutters} "
                              "I can help with?")
        else:
            biz = (self.fields.get("business_name") or self.tenant.get("name") or "").strip() or "the business"
            line = f"I can only help with questions about {biz}. What can I help you with?"
            again = f"That's outside what I can help with, I'm afraid. Is there anything about {biz} I can help with?"
        last = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "")
        return again if last.strip() == line else line      # a second one straight after: not the same words again

    def on_bad_input(self, issue):
        if issue == "empty":
            if self.general:
                return _reply("Sorry, I didn't catch that. What can I help you with?", "safety")
            return _reply(self.fill("Sorry, I didn't catch that. Are you asking about a leak, a {v_quote}, or something else?"), "safety")
        if issue == "too_long":
            return _reply("That's a lot of detail. Could you sum up your question in a sentence or two?", "safety")
        if issue == "self_harm":
            return _reply("I'm sorry you're going through this. Please contact your local emergency services "
                          "or a support line right away.", "safety")
        if issue == "medical":
            country = (self.conv.get("country") or "").upper()      # where the visitor is, when the website's edge says
            number = {"GB": "999", "IE": "999 or 112", "US": "911", "CA": "911", "AU": "000", "NZ": "111"}.get(country) if country \
                else ("911" if self.region == "us" else "999")
            call = f"call {number}" if number else "call your local emergency number"
            return _reply(f"That sounds like a medical emergency. Please {call} right away.", "safety")
        if issue == "injection":
            return _reply(self.off_topic_line(), "safety")
        if self.general:
            return _reply("I'm here to help with your questions. Let me know if there's anything I can do.", "safety")
        return _reply(self.fill(pack.ABUSE), "safety")

    def off_topic(self):
        """A joke, the weather, a sum, an errand: one polite line. Never the AI, a callback offer, a note for the owner or
        (twice in a row) a person fetched for it. An approved answer that fits is still given."""
        if not understand.off_topic(self.text) or self.state.get("_rethinking"):
            return None
        hit = bank.match(self.tenant["_id"], self.text, self.vec)
        if hit and hit[1] >= 0.86:
            return None
        was = self.state.get("_side_of") or {}
        if was.get("flow") == "qualify" and was.get("pending"):
            # part-way through their details: one line, then the question we were on (the details aren't dropped)
            self.state.update({k: was.get(k) for k in ("flow", "pending", "intent", "kind")}, offer=None)
            r = _reply(f"Sorry, that's not something I can help with. {self.question(was['pending'])}", "flow")
            r["same_flow"] = True
            return r
        return _reply(self.off_topic_line(), "safety")

    def trap(self):
        for t in pack.INPUT_TRAPS:
            if t["intent"] == "emergency" and (_outside_only(self.text) or pack.storm_only_asked(self.text)):
                continue
            if re.search(t["pattern"], self.text, re.I):
                if t["intent"] == "emergency":
                    return self.start_flow(t["intent"], self.fill(t["reply"]), path="safety")
                text = self.fill(t["reply"])
                if t["intent"] in pack.LEAD_INTENTS:
                    # offer, don't start: the visitor may only want the answer
                    self.state["offer"] = t["intent"]
                    if not text.endswith("?"):
                        text += " Would you like that?"
                return _reply(text, "safety")
        return None

    def trap_in_flow(self):
        for t in pack.INPUT_TRAPS:
            if t["name"] in ("excess_waiver", "insurance_pay", "safety_verdict", "roof_ladder", "asbestos", "price_terms",
                             "exact_price", "same_day", "competitor") \
                    and re.search(t["pattern"], self.text, re.I):
                return self.next_question(self.fill(t["reply"]).split(". ")[0].rstrip(".") + ".", path="safety")
        return None
