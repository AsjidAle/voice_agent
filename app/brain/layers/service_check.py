"""Layer: Service check. What the caller needs, whether the business does it, and whether it covers them.

"Do you do flat roofs?", "what services do you offer?", "tell me about your company", "where are you based?", "do you
cover my area?", work the business doesn't do, and the caller asking for a job ("I'd like a quote", "my gutters need
cleaning", "can someone call me?"), which starts taking their details (start_flow, then wrap_up's details engine).

Steps, in run() order: area_policy, do_you_operate, unsupported, offer_reply, call_me, wants_visit, needs_service,
area_check, lead_intent.
"""
import re

from ...industry import roofing_guttering as pack
from .. import bank, guard, understand
from .common import (_AMOUNT, _CANCEL_REQUEST, _details_in, _EMERGENCY, _extract_all, _NO, _NOT_A_NAME,
                     _NOT_A_NAME_EXTRA, _PRICE_CUE, _PROPERTY, _QUESTION, _reply, _service_in, _YES)

_QUICK_QUOTE = re.compile(r"^\W*(get|book|request|arrange) (a |an |my )?(free )?(quote|estimate|inspection|survey)\W*$", re.I)   # the widget's quick-reply button
_CALL_ME = re.compile(r"\b(call me|ring me|phone me|give me a (call|ring|bell)|call me back|ring me back|"
                      r"(someone|somebody|anyone|you) (to )?(call|ring|phone) me|get (someone|somebody) to (call|ring))\b", re.I)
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
                         r"inspection|appointment|booking|to book)\b", re.I)
_CAN_YOU = re.compile(r"\b(do|can|could|will|would) (you|your team|you guys|u)\b|\b(you|u) (do|offer|fit|fix|replace|repair|install)\b", re.I)

# a service list read aloud: plural, natural names (the profile stores keys)
_LIST_SAY = {"roof_repair": "roof repairs", "reroof": "new roofs", "storm_insurance": "storm damage", "flat_roofing": "flat roofs",
             "roofline": "fascias and soffits", "chimney": "chimney work", "skylights": "skylights", "roof_inspection": "roof inspections",
             "roof_cleaning": "roof cleaning", "gutter_cleaning": "gutter cleaning", "gutter_repair": "gutter repairs",
             "gutter_install": "new gutters", "gutter_guards": "gutter guards", "downpipes": "downpipes"}


def _bare_name(text):
    """'Lucy Green' or "it's Lucy": a short reply that is just a name. -> name or None."""
    raw = re.sub(r"(?i)^(yes|yeah|yep|ok(ay)?|sure|great|lovely|please|perfect|thanks|cheers)[\s,!.]+", "", text.strip())
    t = re.sub(r"(?i)^(it'?s|i'?m|my name is|this is|name'?s)\s+", "", raw.rstrip(".!"))
    words = t.split()
    if not 0 < len(words) <= 3 or _QUESTION.search(text):
        return None
    if not all(understand.NAME_WORD.fullmatch(w) for w in words):
        return None
    if any(w.lower().strip(".'") in _NOT_A_NAME or w.lower() in _NOT_A_NAME_EXTRA for w in words) or _PROPERTY.search(t):
        return None                     # "house" / "an office" answers what kind of property, it isn't a name
    if words[0][0].islower() and t == raw.strip():   # names are usually capitalised (or uncased), or introduced ("it's ...")
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


class ServiceCheckLayer:
    """Service check: the steps and handlers of this layer (mixed into respond._Turn)."""

    def offer_reply(self):
        return self.offer_turn() if self.state.get("offer") else None

    def call_me(self):
        if _CALL_ME.search(self.text):        # "can someone call me about…": they've asked for a callback
            svc = understand.service_in(self.text)
            intent = "emergency" if _EMERGENCY.search(self.text) else "repair" if svc in ("roof_repair", "gutter_repair") else "quote"
            if intent == "emergency":
                return self._done(self.action("emergency"))
            return self._done(self.start_flow(intent, "Of course, I'll get the team to call you."))
        return None

    def wants_visit(self):
        if (_WANT_VISIT.search(self.text) or _QUICK_QUOTE.match(self.text)) and not _CANCEL_REQUEST.search(self.text):   # "I'd like a quote for gutter cleaning"
            svc = understand.service_in(self.text)
            if svc:
                self.state["topic"] = {"service": svc, "aspect": "offer"}
            intent = "emergency" if _EMERGENCY.search(self.text) else _SERVICE_INTENT.get(svc, "quote")
            if intent == "emergency":
                return self._done(self.action("emergency"))
            return self._done(self.start_flow(intent, "Of course, I can arrange that."))
        return None

    def needs_service(self):
        svc = understand.service_in(self.text)
        if svc and _NEED.search(self.text) and not _QUESTION.search(self.text):   # "my gutters need cleaning": a job, not a question
            self.state["offer"] = _SERVICE_INTENT.get(svc, "quote")
            self.state["topic"] = {"service": svc, "aspect": "offer"}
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
            return self._done(self.start_flow(self.intent, "I can help with that. Let me take a few details so the team can get back to you."))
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
            return True          # "yes, we do gutter repairs" for "the pipe is leaking, maybe a gutter?" is still right
        mentioned = named == svc or any(k in self.text.lower() for k in pack.SERVICES.get(svc, ("", "", []))[2])
        return mentioned and bool(_PRICE_CUE.search(self.text))   # a price only for a price question about that service

    def services_summary(self, most=None):
        """'roof repairs, new roofs, storm damage, flat roofs, gutter cleaning, and plenty more': short enough
        to say out loud, and covering each trade in the business's name (roofing AND guttering)."""
        svcs = self.fields.get("services_offered") or []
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
        got, name = _details_in(self.text, self.region, self.own), _bare_name(self.text)
        if got or name:                        # answering "Would you like a quote?" with their details is a yes
            self.state["offer"] = None
            lead = self.state.setdefault("lead", {})
            lead.update(got)
            if name:
                lead["name"] = name
            lead.setdefault("job", pack.JOB_LABELS.get(offer, offer))
            return self.start_flow(offer, "Thanks.")
        if _YES.search(self.text) and len(self.text) < 60 and not _QUESTION.search(self.text) \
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
        st.pop("no_offer", None)                      # they've asked for it now
        st.update(flow="qualify", kind=kind, intent=intent, lead=st.get("lead") or {}, asked=[], pending=None,
                  offer=None, retries=0)
        if kind == "emergency":
            st["lead"]["urgency"] = "emergency"
        # keep what they asked for as the job, unless it was just "yes" / "talk to a person"
        if intent != "human" and not (_YES.search(self.text) and len(self.text) < 25):
            st["lead"].setdefault("job", f"{pack.JOB_LABELS.get(intent, intent)}: {self.text[:160]}")
        svc = (st.get("topic") or {}).get("service")
        if intent != "human" and "job" not in st["lead"] and svc in pack.SERVICES:   # "yes" to a quote for what we were discussing
            st["lead"]["job"] = pack.SERVICES[svc][0]
        _extract_all(self.text, st["lead"], self.region, self.own)
        # the flow asks its own question, so drop any question in the opening line
        opening = " ".join(x for x in guard.split_sentences(opening) if not x.endswith("?"))
        if kind == "emergency":
            opening += " Let me take your details for the team."
        return self.next_question(opening, path=path, answer_id=answer_id)
