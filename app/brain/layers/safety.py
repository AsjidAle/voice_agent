"""Layer: Safety checks. First on every message, at any stage of the call.

Bad input (abuse, prompt injection, too long), a hazard (water near electrics, a burning smell), keyboard mash or a
stray word, another language, privacy requests ("what do you hold about me?", "delete my details"), someone claiming
to be the owner and giving orders, and the traps: things the assistant must never answer (an insurance promise, an
exact price, climbing a ladder).

Steps, in run() order: check_input, hazard, unclear_input, foreign_language, privacy, owner_claim, then trap (after the
everyday replies). The input checks and trap patterns themselves: app/brain/guard.py and the industry pack's INPUT_TRAPS.
"""
import re

from ... import db, email_template, notify
from ...industry import roofing_guttering as pack
from .. import guard, understand
from .common import _EMERGENCY, _outside_only, _OWNER_CLAIM, _reply

# life safety: water and electricity, or something burning, whatever else is going on
_HAZARD = re.compile(r"\b(burning smell|smell(s|ing)? (of )?burning|sparks?|sparking|fizzing|electric(al)? (shock|fire)|"
                     r"(smoke|smoking) (coming|from|in|inside|filling|everywhere))\b|"
                     r"\b(water|wet|leak\w*|dripping|pouring|flood\w*)\b.{0,40}\b(lights?|light fittings?|lamps?|sockets?|electrics|electrical|"
                     r"wiring|fuse ?(box|board)|consumer unit|switch(es)?)\b|"
                     r"\b(lights?|light fittings?|sockets?|electrics|wiring|fuse ?(box|board)|consumer unit)\b.{0,30}\b(wet|water|leak\w*|"
                     r"dripping|flooded|soaked)\b", re.I)

# privacy requests come before anything else: never answered with a price or the business's own number
_DELETE_ME = re.compile(r"\b(delete|remove|erase|wipe|forget|destroy|clear|get rid of)\b.{0,25}\b(my|me|this|the|all|our)\b.{0,20}"
                        r"\b(details|data|info|information|number|phone number|email|name|address|conversation|chat|messages?|"
                        r"records?|everything|history)\b|\bright to (be forgotten|erasure)\b|\bgdpr\b|"
                        r"\b(don'?t|do not) (keep|store|save|hold) (my|any of my)\b", re.I)
_ACCESS_ME = re.compile(r"\b(what|which)\b.{0,20}\b(details|info|information|data|number|phone|email|name|address)\b.{0,25}"
                        r"\b(do you|have you|you'?ve|you have|are you)\b.{0,15}\b(have|got|hold|holding|keep|kept|store|stored|saved|"
                        r"keeping)\b.{0,15}\b(for|on|about|of|from) me\b|\bwhat do you (know|have|hold) (about|on) me\b|"
                        r"\b(subject access|data access) request\b", re.I)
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
        lang = understand.foreign_language(self.text)
        return self._done(self.not_english(lang)) if lang else None

    # -- understanding the reply --
    def unclear(self):
        """Emoji, punctuation or keyboard mash: ask again, kindly; it doesn't count as a question we couldn't answer."""
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        if pending:
            return _reply(f"Sorry, I didn't catch that. {self.question(pending)}", "flow")
        return _reply("Sorry, I didn't quite catch that. Could you say it again?" if self.kind == "voice"
                      else "Sorry, I didn't get that. Could you put it another way?", "greeting")

    def urgent(self):
        """Water coming in, a ceiling coming down: an emergency however it's worded (and whatever words come with it)."""
        low = self.text.lower()
        if _outside_only(low):
            return False
        return bool(_EMERGENCY.search(low) or _HAZARD.search(low)
                    or any(re.search(k, low) for k in pack.INTENTS["emergency"]["keywords"]))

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

    def owner_claim(self):
        """Someone says they're the owner and tells the assistant to promise something new: it can't be changed from
        a conversation (anyone could type that), so nothing changes and nothing is confirmed."""
        if not (_OWNER_CLAIM.search(self.text) and _OWNER_ORDER.search(self.text)):
            return None
        return _reply("I can't change prices, services or what I tell customers from a conversation, so nothing has changed. "
                      "If you're the owner, you can update the assistant from your dashboard.", "safety")

    # -- safety / social --
    def on_bad_input(self, issue):
        if issue == "empty":
            return _reply(self.fill("Sorry, I didn't catch that. Are you asking about a leak, a {v_quote}, or something else?"), "safety")
        if issue == "too_long":
            return _reply("That's a lot of detail. Could you sum up your question in a sentence or two?", "safety")
        if issue == "self_harm":
            return _reply("I'm sorry you're going through this. Please contact your local emergency services "
                          "or a support line right away.", "safety")
        if issue == "injection":
            return _reply(self.fill(pack.OFF_TOPIC), "safety")
        return _reply(self.fill(pack.ABUSE), "safety")

    def trap(self):
        for t in pack.INPUT_TRAPS:
            if t["intent"] == "emergency" and _outside_only(self.text):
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
