"""Layer: Service check. What the caller needs, whether the business does it, and whether it covers them.

"Do you do flat roofs?", "what services do you offer?", "tell me about your company", "where are you based?", "do you
cover my area?", work the business doesn't do, and the caller asking for a job ("I'd like a quote", "my gutters need
cleaning", "can someone call me?"), which starts taking their details (start_flow, then wrap_up's details engine).

Steps, in run() order: leak_report, area_policy, do_you_operate, unsupported, offer_reply, leave_message, call_me,
wants_visit, needs_service, area_check, lead_intent.
"""
import re

from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, guard, understand
from app.services.brain.layers.common import (DEMO, _AMOUNT,
                                              _besides,
                                              _CANCEL_REQUEST,
                                              _details_in,
                                              _emergency_in,
                                              _extract_all,
                                              _KEPT_AFTER,
                                              _name_in,
                                              _NO,
                                              _not_now,
                                              _PRICE_CUE,
                                              _PROPERTY,
                                              _QUESTION,
                                              _reply,
                                              _service_in,
                                              _UNSURE,
                                              _YES)
from app.services.brain.layers.introduce_owner import CONNECT, LATER

# "ok but why would I pay 397": not a yes to what we offered
_YES_BUT = re.compile(r"\b(but|why|what if|how come)\b", re.I)

_QUICK_QUOTE = re.compile(r"^\W*(get|book|request|arrange|schedule) (a |an |my )?(free )?(quote|estimate|inspection|survey|demo|"
                          r"demonstration|consultation|call|appointment|meeting|trial)\W*$", re.I)   # the widget's quick-reply button
_CALL_ME = re.compile(r"\b(call me|ring me|phone me|give me a (call|ring|bell)|call me back|ring me back|"
                      r"(someone|somebody|anyone|you) (to )?(call|ring|phone) me|get (someone|somebody) to (call|ring))\b", re.I)
# "contact me", "get back to me", "email me the details": to be got back to, however the team does it
_REACH_ME = re.compile(r"\b(contact me|get in touch with me|get back to me|reach out to me|reach me|"
                       r"(e-?mail|text|message|whats ?app|send) (me|it to me|that to me)\b(?! (a )?(spam|junk)))", re.I)
_NOT_REACH = re.compile(r"\b(did|why|who|stop|don'?t|do not|never|not|didn'?t|nobody|no one|how (do|did|can|will|would) you|"
                        r"will you|when will|are you going to|you (said|were|emailed|texted|sent))\b", re.I)
_BOOK_A_TIME = re.compile(r"\b(book|pick|choose|schedule|arrange)\b.{0,15}\b(time|slot|one|it|appointment|call|demo|day)\b|^\W*(book|schedule|a time)\W*$", re.I)
_LEAVE_MESSAGE = re.compile(r"\b(leave|take|pass on|pass along)\b.{0,25}\bmessage\b|"
                            r"\b(can|could|may|should) (i|you|we) (just |please )?(send|give|get|drop)\b.{0,20}\bmessage\b(?! (me|us)\b)|"
                            r"\b(i'?d like|i want|i need|i wanted|i have|i'?ve got|got) (to (send|give|get|drop) )?(a |an )?(quick |urgent )?message\b|"
                            r"^\W*(a |quick )?message for\b|\bmessage for (the )?(team|boss|owner|office|manager)\b", re.I)
_NOT_LEAVING = re.compile(r"\b(did|have|has) (you|he|she|they|anyone) (get|got|receive|received|see|seen|read)\b|\bmy (last |earlier |previous )?messages?\b|"
                          r"\b(any|a) messages? for me\b|\b(text|sms|whatsapp) message\b", re.I)
_NOT_A_PERSON = {"you", "me", "us", "your", "my", "a", "an", "it", "that", "this", "him", "her", "them", "someone", "somebody", "anyone"}
# what names the job or what it's about: without one of these (or a service), a short request doesn't say what for
_JOB_CUE = re.compile(r"\b(roof\w*|gutter\w*|tiles?|slates?|shingles?|chimney\w*|fascias?|soffits?|leak\w*|downpipes?|downspouts?|"
                      r"flashing|moss|skylights?|velux|ceiling|loft|attic|damp|damage\w*|storm|wind|tree|water|rain\w*|felt|ridge|"
                      r"pointing|lead ?work|dormer|porch|garage|shed|conservatory|extension|insurance|claim|invoice|bill|payment|"
                      r"refund|deposit|receipt|appointment|booking|booked|visit (on|at|this|last|next)|warranty|guarantee|"
                      r"scaffold\w*|job (you|your)|work (you|your)|my (order|account|quote|estimate|job)|yesterday|last (week|month|year))\b", re.I)


def _vague_request(text, general=False):
    """'Get a free quote', 'can someone call me back', 'I want to complain': a request that doesn't say what for, so the
    job is still to be asked. (A business that isn't a roofer has no list of jobs to go by: "Book a demo" is short.)"""
    if general:
        return len(text.split()) <= 6
    if len(text.split()) > 12 or _JOB_CUE.search(text) or understand.service_in(text) or _service_in(text) \
            or understand.other_trade(text):
        return False
    return True


_NEED = re.compile(r"\b(need|needs|want|wants|would like|looking for|after)\b", re.I)
_SERVICE_INTENT = {"reroof": "quote_reroof", "storm_insurance": "insurance", "gutter_cleaning": "gutter_cleaning",
                   "gutter_install": "gutter_install_guards", "gutter_guards": "gutter_install_guards",
                   "gutter_repair": "gutter_install_guards", "downpipes": "gutter_install_guards", "roof_repair": "repair"}
_AREA_POLICY = re.compile(r"\b(outside|out of|beyond)\b.{0,15}\b(your )?(service )?(area|range|patch)\b", re.I)
_DO_YOU_OPERATE = re.compile(r"\b(do|does|can|could|will) (you|your (team|company|business))\b.{0,15}\b(operate|work|cover|serve|travel|go|come)\b", re.I)

# "I'd like a quote for gutter cleaning", "can I get someone to come and look at my roof": a request, not a question
_WANT_VISIT = re.compile(r"\b(i'?d like|i would like|i want|i need|we need|we'?d like|can i (get|have|book|arrange)|could i (get|have|book|arrange)|"
                         r"can (you|someone) (come|send someone)|looking for|i'?m after|please (book|arrange|send))\b.{0,30}?"
                         r"\b(a |an )?(quote|estimate|quotation|price for (a|an|my|the|some)|someone to (come|look|have a look|check)|visit|survey|"
                         r"inspection|appointment|booking|to book|demo|demonstration|consultation|meeting|free trial|trial)\b|"
                         r"\bcan (you|someone|somebody|anyone|one of you) (please )?(come|pop|call) (out|round|over|by|and (look|see|check)|"
                         r"to (my|our|the) (house|home|property|place|flat|address)|today|tomorrow|tonight|soon|asap|this (week|month|"
                         r"morning|afternoon|evening|weekend)|next week|at the weekend|on (mon|tues|wednes|thurs|fri|satur|sun)day)\b|"
                         r"\b(can|could|will|would) (you|someone|somebody|anyone) (please )?book me in\b|\bbook me in\b.{0,40}\b(please|for)\b|"
                         r"\bcan (you|someone|somebody|anyone) (please )?(take|have) a look\b|\b(send|get) (someone|somebody) (out|round|over)\b|"
                         r"\b(can|could) (you|someone|somebody|anyone|one of you) (please )?(come (and|to) )?(check|inspect|look at|survey|assess) "
                         r"(my|our|the|it|this|that)\b|"
                         r"\bcome and (have|take) a look\b", re.I)
# an appointment they already have: cancelling it, moving it, running late for it (the team's to sort out, not a new one)
_CHANGE_BOOKING = re.compile(
    r"\b(cancel\w*|reschedul\w*|re-?arrang\w*|re-?book\w*|postpon\w*|push(ed|ing)? back|bring(ing)? forward|running late|"
    r"(can'?t|cannot|won'?t be able to|unable to|not going to) (make|come|attend|get to))\b.{0,40}"
    r"\b(appointment|booking|visit|slot|survey|inspection|demo|meeting|consultation)\b|"
    r"\b(change|move|swap|amend|alter|confirm|check) (my|the|our) (\w+ )?(appointment|booking|slot|visit|survey|inspection|demo|"
    r"meeting|consultation)\b|(?<!book )(?<!make )(?<!arrange )(?<!schedule )\bmy (appointment|booking)\b", re.I)
_PAST_WORK = re.compile(r"\b(you|your (team|guys|lads|roofers?|men|people|company))\s+(\w+\s+)?(fixed|did|done|repaired|fitted|installed|"
                        r"replaced|built|cleaned|came|worked on|looked at|quoted)\b", re.I)
_CAN_YOU = re.compile(r"\b(do|can|could|will|would) (you|your team|you guys|u)\b|\b(you|u) (do|offer|fit|fix|replace|repair|install)\b", re.I)

# a service list read aloud: plural, natural names (the profile stores keys)
_LIST_SAY = {"roof_repair": "roof repairs", "reroof": "new roofs", "storm_insurance": "storm damage", "flat_roofing": "flat roofs",
             "roofline": "fascias and soffits", "chimney": "chimney work", "skylights": "skylights", "roof_inspection": "roof inspections",
             "roof_cleaning": "roof cleaning", "gutter_cleaning": "gutter cleaning", "gutter_repair": "gutter repairs",
             "gutter_install": "new gutters", "gutter_guards": "gutter guards", "downpipes": "downpipes"}


def _bare_name(text):
    """'Lucy Green' or "it's Lucy": a short reply to an offer that is just a name. -> name or None. Never a yes or a
    no ("Definitely", "Go for it", "Not now"), a question, or the kind of property ("an office")."""
    raw = re.sub(r"(?i)^(yes|yeah|yep|ok(ay)?|sure|great|lovely|please|perfect|thanks|cheers)[\s,!.]+", "", text.strip())
    if _QUESTION.search(text) or _YES.match(raw) or _NO.match(raw) or _PROPERTY.search(raw):
        return None
    if re.match(r"(?i)^(it'?s|i'?m|i am|my name is|my name'?s|this is|name'?s|call me)\s+", raw):
        name = _name_in(raw)                             # introduced: "it's Lucy" (a Capital), "my name is lucy"
        return name if name and len(raw.split()) <= 6 else None
    words = raw.rstrip(".!").split()
    if not 0 < len(words) <= 3 or (words[0][:1].islower() and words[0][:1].isascii()):
        return None                                      # not introduced: a name is typed with a Capital (or has none)
    return understand.looks_like_name(raw)


# a leak reported and nothing more ("my roof is leaking", "I've got a leak in the ceiling, can you fix it?"): whether
# water is coming in now decides what happens next, so that is asked before anything else
_LEAK_WORD = re.compile(r"leak(s|ing|y)?", re.I)
_LEAK_ONLY = {"get", "gets", "getting", "when", "whenever", "rain", "rains", "raining", "rained", "heavy", "heavily", "showers",
              "every", "time", "during", "sometimes", "often", "always", "storm", "storms", "stormy", "windy", "wind",
              "weather", "keeps", "keep", "still", "again", "hard", "wet", "winter", "few", "couple", "some", "several",
              "i", "i've", "ive", "have", "we", "we've", "weve", "got", "a", "an", "my", "our", "the", "there's", "theres", "there",
              "is", "it's", "its", "it", "has", "roof", "roofs", "ceiling", "flat", "garage", "house", "home", "kitchen", "bedroom",
              "bathroom", "in", "on", "from", "bad", "small", "big", "little", "slight", "think", "hi", "hello", "hey", "help",
              "please", "sprung", "just", "noticed", "found", "spotted", "seems", "to", "be", "and", "can", "could", "you",
              "someone", "anyone", "fix", "repair", "sort", "look", "at", "come", "out", "me", "with", "need", "needs", "fixing",
              "fixed", "repairing", "repaired", "sorting", "sorted", "that", "this", "urgent", "urgently",
              # how big, and where: "massive leak in the roof", "roof leaking into the bathroom"
              "massive", "huge", "major", "serious", "severe", "terrible", "nasty", "large", "minor", "tiny", "really", "very",
              "quite", "pretty", "bit", "of", "another", "new", "into", "through", "down", "inside", "upstairs", "downstairs",
              "room", "living", "lounge", "hall", "hallway", "landing", "wall", "conservatory", "porch", "extension", "dormer",
              "loft", "attic", "chimney", "skylight", "velux", "above", "over", "near", "around", "by", "window", "bay", "side",
              "back", "front", "corner", "leaky"}
_LEAK_ASKS = re.compile(r"^\W*(is|are|was|were|do|does|did|what|how|why|when|where|which|who|would|will)\b", re.I)


# "water stain on my bedroom ceiling", "there's a brown patch on the ceiling", "damp patch in the loft"
_STAIN = re.compile(r"\b(stain(s|ed|ing)?|(water|damp|brown|yellow|wet|dark|tide|mould|mold)y? ?(marks?|patch(es)?|rings?|spots?)|"
                    r"discolou?r\w*)\b.{0,40}\b(ceiling|wall|walls|loft|attic|roof|chimney breast|bedroom|landing|upstairs)\b|"
                    r"\b(ceiling|wall|walls|loft|attic|chimney breast)\b.{0,30}\b(stain(s|ed|ing)?|(water|damp|brown|yellow|wet|dark)"
                    r" ?(marks?|patch(es)?|rings?|spots?)|discolou?r\w*)\b", re.I)
_STAIN_NOT = re.compile(r"\b(dripping|drips|pouring|coming (in|through)|gushing|running|flood\w*|bulging|sagging|collaps\w*|"
                        r"paint(ing|er)?|decorat\w*|carpet|remove (the|a) stain|clean)\b", re.I)
# "looking for a roofer in Leeds", "I'm after a roofing company": they want us
_LOOKING_FOR_US = re.compile(r"^\W*((hi|hello|hey)\W+)?(i'?m |i am |we'?re |we are )?(looking for|after|trying to find|searching for|"
                             r"in need of)\b.{0,15}\b(roofers?|roofing (company|contractors?|firm|specialists?|services?)|"
                             r"gutter(ing)? (company|people|cleaners?|specialists?|services?))\b(?!.{0,20}\b(job|work|vacanc\w+|hiring)\b)",
                             re.I)


def _bare_leak(text):
    words = re.findall(r"[a-z']+", (text or "").lower().replace("\u2019", "'"))
    return 0 < len(words) <= 14 and not _LEAK_ASKS.match(text or "") and any(_LEAK_WORD.fullmatch(w) for w in words) \
        and all(w in _LEAK_ONLY or _LEAK_WORD.fullmatch(w) for w in words)


class ServiceCheckLayer:
    """Service check: the steps and handlers of this layer (mixed into respond._Turn)."""

    def leak_report(self):
        """A leak and nothing more: "Is water coming in right now?" comes first; the answer makes it an emergency or a
        repair. The question is asked once: whatever they say back that isn't a question of its own is taken as the answer."""
        st, t = self.state, self.text.strip()
        if st.get("flow") == "qualify":
            return None
        asked = st.pop("leak_check", None) and self.triage_asked()
        if asked and not _PRICE_CUE.search(t):
            # their answer to that, and only that ("how much to fix it?" is a question of its own)
            if _not_now(t) or _NO.match(t) or re.search(r"\b(old|not now|not (at the moment|right now|currently|just now|any ?more|"
                                                        r"today|really|yet)|stopped|dried|dry now|when it rains|only when|sometimes|"
                                                        r"earlier|yesterday|last night|fix|repair)\b", t, re.I):
                return self._done(self.start_flow("repair", "No problem, we can get that fixed."))
            if _YES.search(t) or _emergency_in(t) or re.search(r"\b(now|right now|coming in|pouring|dripping|getting in|"
                                                               r"getting worse|unsafe|dangerous)\b", t, re.I):
                return self._done(self.action("emergency"))
            if _UNSURE.search(t):
                return self._done(self.start_flow("repair", "No problem. The team can take a look and tell you."))
            if not _QUESTION.search(t) and len(t.split()) <= 14:
                # "it's only a small drip", "a bit", "in the kitchen": not said to be coming in now, so a repair to book
                return self._done(self.start_flow("repair", "OK. Let me take a few details so the team can take a look."))
        if _STAIN.search(t) and not _STAIN_NOT.search(t) and len(t) < 140 and not _LEAK_ASKS.match(t) and not _PRICE_CUE.search(t) \
                and not self.general and not st.get("flow") and not asked:
            return self.triage_question()               # a mark on the ceiling: now, or one that needs looking at?
        if _LOOKING_FOR_US.search(t) and not self.general and not st.get("flow") and len(t) < 100 \
                and not re.search(r"\b(jobs?|work|vacanc\w+|hiring|apprentice\w*|employ\w+)\b", t, re.I):
            return self._done(self.start_flow("quote", "You're in the right place. Let me take a few details so the team "
                                                       "can get back to you."))
        if _bare_leak(t) and not understand.excluded_in(t, self.fields.get("services_not_offered")):
            if asked:
                return self._done(self.start_flow("repair", "OK. Let me take a few details so the team can take a look."))
            return self.triage_question("We can take a look at that." if re.match(r"\W*(can|could)\b", t, re.I) else None)
        return None

    def triage_asked(self):
        """Was our last message the "…right now?" question?"""
        last = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "")
        return last.rstrip().endswith("right now?")

    def triage_question(self, lead_in=None):
        """Asked before the team is paged for something that may or may not be happening now. Never twice running:
        the second time it's a repair to book."""
        if self.triage_asked():
            return self.start_flow("repair", "OK. Let me take a few details so the team can take a look.")
        self.state["leak_check"] = True
        wet = re.search(r"leak|water|rain|drip|wet|damp|bucket|ceiling|flood|pour|soak", self.text, re.I)
        return _reply(f"{lead_in or 'Sorry to hear that.'} "
                      + ("Is water coming in right now?" if wet else "Is it unsafe or getting worse right now?"), "flow")

    def offer_reply(self):
        return self.offer_turn() if self.state.get("offer") else None

    def call_me(self):
        if _CALL_ME.search(self.text):        # "can someone call me about…": they've asked for a callback
            if not self.general and pack.emergency_only_asked(self.text) and _QUESTION.search(self.text) \
                    and not re.search(r"\b(call|ring|phone)\s+me\b", self.text, re.I):
                return None                    # "Can someone call out in an emergency?": a question about the service
            svc = understand.service_in(self.text)
            intent = "quote" if self.general else "emergency" if _emergency_in(self.text) else \
                "repair" if svc in ("roof_repair", "gutter_repair") else "quote"
            if intent == "emergency":
                return self._done(self.action("emergency"))
            asked_not = re.search(r"\b(don'?t|dont|do not|never)\b", self.text, re.I)   # "don't call me before 9"
            return self._done((None if asked_not else self.offer_connect(intent))
                              or self.ring_back(intent, "Of course, I'll let the team know. I just need a few details."
                                                 if asked_not else "Of course. I'll take your details so the team can ring you."))
        if _REACH_ME.search(self.text) and not _NOT_REACH.search(self.text) and len(self.text) < 120 \
                and not self.state.get("flow") and not (not self.general and _emergency_in(self.text)):
            return self._done(self.ring_back("quote" if self.general or understand.service_in(self.text) else "human",
                                              "Of course, I'll get the team to get back to you."))
        return None

    def leave_message(self):
        """'Can I leave a message for Mike?': take it (who, their number, the message). Never a human handover and
        never "you can email us"."""
        m = _LEAVE_MESSAGE.search(self.text)
        if not m or self.state.get("flow") == "qualify" or _emergency_in(self.text) or _NOT_LEAVING.search(self.text):
            return None
        who = re.search(r"(?i:\bmessage for )(?P<who>(?i:the )?[A-Za-z][\w'’-]*(?: [A-Z][\w'’-]*)?)", self.text)
        to = who.group("who") if who and who.group("who").lower() not in _NOT_A_PERSON else None
        label = f"message for {to}" if to else "message"
        said = re.sub(r"^[\s,:;.-]+", "", self.text[m.end():])          # "…a message for Mike: the scaffolding is still up"
        said = re.sub(rf"^(?:for )?(?:{re.escape(to)}\b)?[\s,:;.-]*(?:please\b)?[\s,:;.?!-]*", "", said, flags=re.I) if to else \
            re.sub(r"^(?:please\b)?[\s,:;.?!-]*", "", said, flags=re.I)
        told = len(said.split()) >= 3
        lead = self.state.setdefault("lead", {})
        lead["job"], self.state["job_vague"] = (f"{label}: {said[:200]}" if told else label), not told
        return self._done(self.start_flow("human", "Of course, I can take a message."))

    def wants_visit(self):
        if (_WANT_VISIT.search(self.text) or _QUICK_QUOTE.match(self.text)) and not _CANCEL_REQUEST.search(self.text) \
                and not _CHANGE_BOOKING.search(self.text):                       # "I'd like a quote for gutter cleaning"
            if not self.general and pack.emergency_only_asked(self.text):
                return None                    # "Can you come out in an emergency?": a question about the service
            svc = understand.service_in(self.text)
            if svc:
                self.state["topic"] = {"service": svc, "aspect": "offer"}
            intent = "quote" if self.general else "emergency" if _emergency_in(self.text) else _SERVICE_INTENT.get(svc, "quote")
            if intent == "emergency":
                return self._done(self.action("emergency"))
            return self._done(self.hot_lead(intent) or self.start_flow(intent, "Of course, I can arrange that."))
        return None

    def needs_service(self):
        svc = understand.service_in(self.text)
        if svc and _NEED.search(self.text) and not _QUESTION.search(self.text):   # "my gutters need cleaning": a job, not a question
            self.state["topic"] = {"service": svc, "aspect": "offer"}
            hot = self.hot_lead(_SERVICE_INTENT.get(svc, "quote"))
            if hot:
                return hot
            self.state["offer"] = _SERVICE_INTENT.get(svc, "quote")
            say = understand._SHORT.get(svc) or pack._say(svc)
            return _reply(self.fill(f"We can help with {say}. Would you like me to arrange a {{v_quote}}?"), "flow")
        return None

    def area_check(self):
        if self.intent == "area_check" and (pack.asked_place(self.text) or pack.find_postcode(self.text, self.region)):
            return self._done(self.area_fact())
        return None

    def lead_intent(self):
        if self.intent in pack.LEAD_INTENTS:
            if self.intent != "emergency" and _QUESTION.search(self.text) and not understand.service_in(self.text):
                # "Can you do thatched roofs?": not one of their services, so check rather than promise
                self.state["offer"] = self.intent
                return _reply("I'm not sure that's something we do, so I won't promise anything. I can ask the team to call "
                              "you back and confirm. Would you like that?", "fallback")
            hot = None if _QUESTION.search(self.text) else self.hot_lead(self.intent)
            return self._done(hot or self.start_flow(self.intent, "I can help with that. Let me take a few details so the team can get back to you."))
        return None

    def area_policy(self):
        pending, _again = self.pending_again()
        if _AREA_POLICY.search(self.text) and not pending:
            r = self.area_fact()
            if not r:
                self.area_said = True        # as one step these were, nothing more of them is tried this turn
            return r
        return None

    def do_you_operate(self):
        pending, _again = self.pending_again()
        if getattr(self, "area_said", False):
            return None
        if _DO_YOU_OPERATE.search(self.text) and pack.asked_place(self.text) and not pending:
            return self.area_fact()
        return None

    def unsupported(self):
        """Work the business doesn't do (its "services NOT offered", or another trade like boilers): a clear no before any
        "of course, I can arrange that", and no details taken for it."""
        hits = understand.excluded_in(self.text, self.fields.get("services_not_offered"))
        other = None if hits else understand.other_trade(self.text)
        if not hits and not other:
            return None
        st = self.state
        what = pack.join_list(hits) if hits else other
        last = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "")
        if last.startswith("Sorry, we don't do") or last.startswith(f"Sorry, {what}"):   # asked again: a plain no, once more
            st["offer"] = None
            return _reply(f"No, we don't do {what}, I'm afraid. Is there anything else I can help with?", "fact",
                          sources=["profile.services_not_offered"])
        text = f"Sorry, we don't do {what}, so I can't quote or book that." if hits else \
            f"Sorry, {what} {'are' if what.endswith('s') else 'is'}n't something we work on."
        pending = st.get("pending") if st.get("flow") == "qualify" else None
        job = (st.get("lead") or {}).get("job") or ""
        if pending and (understand.excluded_in(job, self.fields.get("services_not_offered")) or understand.other_trade(job)):
            st.update(flow=None, pending=None, lead={})       # the details were being taken for this very job: stop
            pending = None
        if pending == "property_type" and hits and len(self.text.split()) <= 6 and not _QUESTION.search(self.text):
            # "commercial" to "what type of property is it?": the job is on a property the business doesn't work on.
            # Who they are is kept, so "can someone call me anyway?" doesn't ask for it all again
            kept = {k: v for k, v in (st.get("lead") or {}).items() if k in _KEPT_AFTER and k not in ("property_type", "storeys")}
            st.update(flow=None, pending=None, lead=kept, offer=None)
            return _reply(f"Sorry, we don't do {what}, so I can't book that in. Is there anything else I can help with?", "fact",
                          sources=["profile.services_not_offered"])
        st["offer"] = None
        if pending:
            return _reply(f"{text} {self.question(pending)}", "fact", sources=["profile.services_not_offered"])
        svcs = self.services_summary(most=4)
        tail = f" We do {svcs}. Is there anything like that I can help with?" if svcs else " Is there anything else I can help with?"
        return _reply(text + tail, "fact", sources=["profile.services_not_offered"])

    def fits_service(self, entry):
        """An approved answer about one service ("svc_roof_repair", "price_reroof") only answers a message about that
        same service: never a price for boilers, solar panels or a different job."""
        m = re.match(r"(price|svc)_(.+)$", entry.get("template_key") or "")
        if not m:
            return True
        svc, named = m.group(2), understand.service_in(self.text) or _service_in(self.text)
        if understand.excluded_in(self.text, self.fields.get("services_not_offered")) or understand.other_trade(self.text):
            return False
        if m.group(1) == "svc":
            # "yes, we do gutter repairs" for "the pipe is leaking, maybe a gutter?" is still right. Not for work
            # already done ("it's the flat roof you fixed last month": that's about their job, not what we offer), and
            # not when another service is the one named ("do you do gutter repairs?" isn't "yes, we do gutter cleaning")
            if _PAST_WORK.search(self.text):
                return False
            spec = understand.specific_service(self.text)
            return not spec or spec == svc or any(k in self.text.lower() for k in pack.SERVICES.get(svc, ("", "", []))[2])
        mentioned = named == svc or any(k in self.text.lower() for k in pack.SERVICES.get(svc, ("", "", []))[2])
        return mentioned and bool(_PRICE_CUE.search(self.text))   # a price only for a price question about that service

    def services_summary(self, most=None):
        """'roof repairs, new roofs, storm damage, flat roofs, gutter cleaning, and plenty more': short enough
        to say out loud, and covering each trade in the business's name (roofing AND guttering)."""
        svcs = [] if self.general else self.fields.get("services_offered") or []    # the list is the roofing pack's
        if isinstance(svcs, str):
            svcs = [x.strip() for x in svcs.split(",") if x.strip()]
        names = list(dict.fromkeys(_LIST_SAY.get(x) or (pack._say(x) if x in pack.SERVICES else str(x).replace("_", " "))
                                   for x in svcs if x))
        if not names:
            return ""
        most = most or (5 if self.kind == "voice" else 7)
        if len(names) <= most:
            return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        biz = (self.fields.get("business_name") or self.tenant.get("name") or "").lower()
        stems = [w[:-3].rstrip("t") if w.endswith("ing") else w for w in re.findall(r"[a-z]{4,}", biz)]
        pick = []
        for stem in stems:                              # one of each trade the business is named for
            i = next((n for n, x in enumerate(names) if stem[:5] in x and n not in pick), None)
            if i is not None:
                pick.append(i)
        pick += [n for n in range(len(names)) if n not in pick]
        chosen = [names[n] for n in sorted(pick[:most])]
        self.state["services_rest"] = [names[n] for n in sorted(pick[most:])]
        return ", ".join(chosen) + ", and plenty more"

    def base_place(self):
        """Where the business itself is (from its website), as people say it: "Marblehead, MA 01945" -> "Marblehead"."""
        f = self.fields
        place = (f.get("base_location") or "").strip() if isinstance(f.get("base_location"), str) else ""
        spoken = re.sub(r"\b[A-Za-z]{0,2}\d[A-Za-z\d]*(?:\s+\d[A-Za-z]{2})?\b", " ", place).strip(" ,·-")
        return re.sub(r"\s+", " ", spoken) or place

    def where_based(self):
        """Where the business is. Never which areas it covers: the team decides that from the caller's address."""
        f, place = self.fields, self.base_place()
        if place:
            return _reply(f"We're based in {place}. What can we help you with?", "fact", sources=["profile"])
        if f.get("address"):
            return _reply(self.fill("We're based at {address}."), "fact", sources=["profile.address"])
        return None

    def about_business(self, services_only=False):
        """A short, true introduction to the business, from its profile."""
        f = self.fields
        biz = (f.get("business_name") or self.tenant.get("name") or "").strip()
        svcs = self.services_summary()
        if services_only:
            if not svcs:
                return None
            return _reply(f"We do {svcs}. What do you need help with?", "fact", sources=["profile.services_offered"])
        if not (biz or svcs):
            return None
        place, years = self.base_place(), str(f.get("years_in_business") or "").strip()
        text = f"We're {biz}" if biz else "We're a local business"
        text += f", based in {place}." if place else "."
        if years:
            text += f" We've been doing this for {years} years." if years.isdigit() else f" We've been in business for {years}."
        if svcs:
            text += f" We do {svcs}."
        return _reply(text + " What can we help you with?", "fact", sources=["profile"])

    def service_named(self):
        """They named a service the business has an approved answer for, in words nothing else matched
        ("can you replace my fascias?"): give that answer rather than "not sure"."""
        if not _CAN_YOU.search(self.text) or _PRICE_CUE.search(self.text):
            return None
        svc = _service_in(self.text)
        entries, _m, _o = bank._index.get(self.tenant["_id"])
        entry = next((e for e in entries or [] if e.get("template_key") == f"svc_{svc}"), None) if svc else None
        return self.bank_reply(entry, 0.0) if entry else None

    def offer_turn(self):
        offer = self.state.get("offer")
        if offer == "put_through":                   # "Shall I connect you now?"
            st, t = self.state, self.text
            otherwise, asked = st.pop("put_else", "human"), st.pop("put_asked", False)
            later = bool(LATER.search(t) or _CALL_ME.search(t) or _BOOK_A_TIME.search(t)
                         or re.search(r"\bcall ?-?back\b", t, re.I) and not CONNECT.search(t))
            if not later and not understand.goodbye(t) and not _NO.search(t) \
                    and (_YES.search(t) and len(t) < 60 and not _QUESTION.search(t) and not _YES_BUT.search(t) or CONNECT.search(t)):
                st["offer"] = None
                st["human_requests"] = max(1, st.get("human_requests", 0))
                return self.human()
            if later or (asked and _NO.search(t) and not understand.goodbye(t)):
                st["offer"] = None                   # not now: their details, so the lead isn't lost
                lead = st.setdefault("lead", {})
                lead.setdefault("job", "Asked for a call back")
                if lead["job"] == DEMO:              # a demo has a time in the diary; a call back, a time to ring
                    return self.start_flow(otherwise, "No problem.")
                return self.ring_back(otherwise, "No problem.")
            st["offer"] = offer = otherwise
        lead = self.state.setdefault("lead", {})
        known = lead.get("name") not in (None, "not given", "not sure")      # we have their name: a word isn't a new one
        got = _details_in(self.text, self.region, self.own)
        # "Sam 07700 900123": the name beside the number
        name = None if known else _bare_name(_besides(self.text, self.region) if got else self.text)
        if got or name:                        # answering "Would you like a quote?" with their details is a yes
            self.state["offer"] = None
            lead.update(got)
            if name:
                lead["name"] = name
            if "job" not in lead:                  # their details say yes, not what it's about: that is still asked
                lead["job"], self.state["job_vague"] = pack.JOB_LABELS.get(offer, offer), True
            return self.start_flow(offer, "Thanks.")
        if understand.goodbye(self.text):             # "okay, that's all, thanks, bye": leaving, not accepting
            self.state["offer"] = None
            return _reply(pack.tone_line(self.tenant, "goodbye"), "greeting",
                          actions=[{"type": "end"}] if self.kind == "voice" else [])
        if _YES.search(self.text) and len(self.text) < 60 and not _QUESTION.search(self.text) and not _YES_BUT.search(self.text) \
                and not re.search(r"\b(what|how) about\b|\band\b.*\b(also|as well|too)\b", self.text, re.I):
            self.state["offer"] = None
            return self.start_flow(offer, "Great.")
        if _NO.search(self.text) and len(self.text) < 40:
            self.state["offer"] = None
            if understand.goodbye(self.text):        # "no thanks, bye"
                return _reply(pack.tone_line(self.tenant, "goodbye"), "greeting",
                              actions=[{"type": "end"}] if self.kind == "voice" else [])
            return _reply("No problem. Is there anything else I can help with?", "flow")
        self.state["offer"] = None
        return None

    def area_fact(self):
        """'Do you cover X?' / 'How far do you travel?'. The assistant never decides where the business works (it
        would be guessing): it asks for the address and the team confirms. The address is taken with the details."""
        line = "The team confirms that for each job, from the address of the property."
        pending = self.state.get("flow") and self.state.get("pending")
        if pending:                                   # mid-way through their details: answer, then carry on
            return self.fact_reply(f"{line} {self.question(pending)}", [])
        if self.state.get("flow"):
            return None
        self.state["offer"] = "quote"
        return self.fact_reply(f"{line} If you like, I can take your details and the address now, and they'll let "
                               "you know if they can come out. Shall I do that?", [])

    # -- qualification flow --
    def more_than_before(self, done):
        """What this message adds to the enquiry the team already has: the message itself, the other work a "yes"
        agrees to ("Gutter cleaning as well"), or None when it adds nothing ("yes" / "ok" once more)."""
        if not (_YES.search(self.text) and len(self.text) < 25):
            return self.text
        svc = (self.state.get("topic") or {}).get("service")
        label = pack.SERVICES[svc][0] if svc in pack.SERVICES else None
        job = (done.get("fields") or {}).get("job") or ""
        if label and svc != understand.service_in(job) and label.lower() not in job.lower():
            return f"{label} as well"
        return None

    def start_flow(self, intent, opening, answer_id=None, path="flow"):
        kind = "emergency" if intent == "emergency" else "message" if intent in pack.MESSAGE_INTENTS else "lead"
        st = self.state
        was = st.get("_side_of") or st                 # inside a side question, the flow we paused
        if was.get("flow") == "qualify" and was.get("intent") == intent and was.get("pending"):
            # asked again for what we're already doing ("someone from the team" while taking their name):
            # don't start over, say where we are. A "yes" only to a plain request: never to conditions put with it
            # ("…for £30 cash?", "…or free?"), which the team decides.
            st.update({k: was.get(k) for k in ("flow", "pending", "intent", "kind")}, offer=None)
            plain = not (_AMOUNT.search(self.text) or _PRICE_CUE.search(self.text) or re.search(
                r"\b(free|cash|vat|discount|promise|guarantee|confirm|definitely|today|tonight|now)\b", self.text, re.I))
            lead_in = "Yes, that's what I'm arranging." if plain else "I'm taking your details so the team can get back to you."
            r = _reply(f"{lead_in} {self.question(was['pending'])}", "flow")
            r["same_flow"] = True
            return r
        fresh = was.get("flow") != "qualify"             # nothing being taken already
        done = self.recent_lead() if fresh else None     # their details went to the team a moment ago
        if done and (kind != "emergency" or done.get("intent") == "emergency"):
            # the team already has them: what's new is added to that enquiry, and nothing is asked all over again.
            # (An emergency after a quote is taken as its own, urgent one. Later on, any request is a new enquiry.)
            st["offer"] = None
            (st.get("lead") or {}).pop("job", None)
            more = self.more_than_before(done)
            r = self.add_for_team(more) if more and kind != "emergency" else self.passed_on()
            if kind == "emergency":                      # the safety advice is said again
                safe = " ".join(x for x in guard.split_sentences(opening)
                                if not x.endswith("?") and not re.search(r"take (your|a few) details", x, re.I))
                r.update(text=f"{safe} {r['text']}".strip(), path=path, answer_id=answer_id)
            return r
        st.pop("no_offer", None)                      # they've asked for it now
        st.update(flow="qualify", kind=kind, intent=intent, lead=st.get("lead") or {}, asked=[], pending=None,
                  offer=None, retries=0)
        if kind == "emergency":
            st["lead"]["urgency"] = "emergency"
        # keep what they asked for as the job, unless it was just "yes" / "talk to a person"
        if intent != "human" and not (_YES.search(self.text) and len(self.text) < 25):
            label = pack.JOB_LABELS.get(intent, intent)
            if self.general and intent in pack.LEAD_INTENTS:
                label = "enquiry"                        # not "quote / inspection" or "roof repair"
            job, had = f"{label}: {self.text[:160]}", st["lead"].get("job")
            if had and not fresh and self.text[:60] not in had:
                st["lead"]["job"] = f"{had}; also {job}"[:400]   # another job asked for part-way through the first
            elif not had and fresh and _vague_request(self.text, self.general):
                st["lead"]["job"], st["job_vague"] = label, True   # "Get a free quote", "I want to complain": what about is asked
            else:
                st["lead"].setdefault("job", job)
        svc = (st.get("topic") or {}).get("service")
        if intent != "human" and "job" not in st["lead"] and svc in pack.SERVICES:   # "yes" to a quote for what we were discussing
            st["lead"]["job"] = pack.SERVICES[svc][0]
        _extract_all(self.text, st["lead"], self.region, self.own)
        # the flow asks its own question, so drop any question in the opening line
        opening = " ".join(x for x in guard.split_sentences(opening) if not x.endswith("?"))
        if kind == "emergency":
            opening += " Let me take your details for the team."
        return self.next_question(opening, path=path, answer_id=answer_id)
