"""Layer: Greeting. The opening of the call, and the everyday conversation around everything else.

Hello and how are you, the assistant saying who it is (its name, that it's an AI, who made it: app/identity.py), the
caller introducing themselves, "can you hear me?", "hang on", "I have a question", "sorry, what?" (said again), and
"okay" with nothing asked. The opening line itself is the business's greeting (industry pack GREETING, tone lines).

Steps, in run() order: unsure_opening, ask_away, about_the_assistant, human_touch, introduced_name, clear_await,
say_again, acknowledged, small_talk.
"""
import re

from app.services import identity, own_site
from app.models.industry import roofing_guttering as pack
from app.services.brain import guard, understand
from app.services.brain.layers.common import _ACK, _name_in, _NO, _NOT_NAMES, _QUESTION, _REPEAT, _reply, _UNSURE, _YES
from app.services.brain.layers.introduce_owner import CONNECT

# ---- from real chats and calls ----
# "Paul is speaking.", "hi, this is Paul", "it's Sarah here": an introduction, not a question
_INTRO_SUFFIX = re.compile(r"^\W*(?:(?:hi|hello|hey)\W+)?(?P<name>[^\W\d_][\w'’-]*(?:\s+(?!is\b)[^\W\d_][\w'’-]*)?)\s+(?:is\s+)?(?:speaking|here|calling)\W*$", re.I)
_INTRO_PREFIX = re.compile(r"^\W*(?:(?:hi|hello|hey)\W+)?(?:my name is|my name'?s|this is|it'?s|i'?m|i am)\s+"
                           r"(?P<name>[^\W\d_][\w'’-]*(?:\s+[^\W\d_][\w'’-]*)?)(?:\s+(?:here|speaking|calling))?\W*$", re.I)

# ---------- everyday conversation (what a person would just handle, before any knowledge lookup) ----------
_HOW_ARE_YOU = re.compile(r"^\W*((hi|hello|hey|hiya|morning|good (morning|afternoon|evening))\W+)?(and )?(how are (you|u|ya)( doing| keeping| getting on)?"
                          r"( today| this (morning|afternoon|evening))?|how('?s| is) (it going|your day|things|everything)|"
                          r"(you|u) (alright|all right|ok|okay)|how do you do|you good)\W*$", re.I)
# "I'm here", "yes I'm still here", "I'm listening": they're on the line (said after a pause, or after we checked)
_IM_HERE = re.compile(r"^\W*((yes|yeah|yep|yup|hello|hi|hey|sorry|ok|okay|sure)\W+){0,3}(i'?m|i am|we'?re|we are) (still |right )?"
                      r"(here|there|listening|on the line)( (yes|still|now))?\W*$", re.I)
# after "are you still there?" a name misheard in front, or a bare yes, means the same: "Jari, I'm here", "yes", "still here"
_STILL_HERE = re.compile(r"^\W*(\w+\W+){0,2}((i'?m|i am) (still |right )?(here|there|listening)|still (here|there)|yes|yeah|yep|hello|hi)\W*$", re.I)
_HEAR_ME = re.compile(r"^\W*((hello|hi|hey)\W+)*(can (you|u) hear me( ok(ay)?| alright)?|are (you|u) (still )?there|"
                      r"is (anyone|anybody|someone|somebody) there|(you|u) there|hello\?+)\W*$", re.I)
# someone of their own they'd ask first. "the manager", "the team", "the boss" with no "my" are ours: "speak to manager"
# asks for a person here (wants_person), it doesn't put things off
_FAMILY = (r"(?:(?:my |the |our )?(?:husband|wife|partner|other half|missus|mrs|mr|landlord|landlady|mum|mom|dad|son|daughter|"
           r"family|brother|sister|flatmate|housemate|girlfriend|boyfriend|fianc[eé]e?|business partner|co-?owner|"
           r"accountant|insurer|insurance(?: company)?|freeholder|letting agent|neighbour|neighbor)"
           r"|(?:my|our) (?:boss|director|manager|team))")
_LATER = re.compile(rf"\b(i'?ll|i will|let me|i need to|i have to|i'?ve got to|i'?d like to|going to|gonna|need to|have to|will) "
                    rf"(have a )?(think|ponder|mull|sleep on|consider)\b|\b(check|speak|talk|discuss|ask|run it by|chat)\b.{{0,12}}\b{_FAMILY}\b|\b(ask|check with|run it by) the boss\b|"
                    r"\b(not|maybe|perhaps) (right now|just now|now|yet|later|another time)\b|\bmaybe later\b|\banother time\b|"
                    r"\b(just|only) (looking|browsing|curious|having a look|checking)\b|\bi'?m (just |only )?(looking around|browsing|curious)\b|"
                    r"\bi'?ll (call|ring|phone|get|come|be|message|email|try|pop) (you )?(back|in touch|again)\b|\bi'?ll be in touch\b", re.I)
_THINKING = re.compile(r"^\W*(h+m+|u+m+|e+r+m*|u+h+m*|a+h+|o+h+|well+|so+|let me (think|see)|hang on|hold on|"
                       r"one (sec|second|moment|minute)|just a (sec|second|moment|minute)|give me a (sec|second|moment))\W*$", re.I)
_POSITIVE = re.compile(r"^\W*((?:mm+|hmm+|ah+|oh+|wow|well)\W+)?(that'?s |that is |sounds )?(really |very |quite |pretty )?"
                        r"(great|perfect|brilliant|lovely|awesome|amazing|excellent|fantastic|interesting|"
                        r"wonderful|super|smashing|good to know|helpful|good|fab|ace|cool|nice|neat)\W*$", re.I)
_WHERE_BASED = re.compile(r"\bwhere (are|r) (you|u|ya)( guys| all)?( based| located| from)?\b|\bwhere('?s| is) your (office|base|yard|unit|shop)\b|"
                          r"\byour (address|location)\b|\bwhere (do|does) (you|your (company|business|firm)) (work|operate) from\b|"
                          r"\b(street )?address\b.{0,40}\b(your|of the) (office|business|company|yard|unit)\b|\bpostcode of your\b", re.I)
_SERVICES_Q = re.compile(r"\b(about |all )?(your|the) services\b|\bwhat (services|work|jobs) (do|does|can) (you|your (company|business|firm))\b|"
                         r"\bwhat (kind|sort|type|kinds|sorts|types) of (work|jobs|services)\b|\bwhat (do|does) (you|your (company|business|firm)) (do|offer)\b", re.I)
_ABOUT_BIZ = re.compile(r"\b(tell me|know|hear)\b.{0,20}\babout (the |your |this )?(company|business|firm|you guys|yourselves)\b|"
                        r"\bwho are you guys\b", re.I)

# "Is this Tileford Roofing?", "have I reached the roofers?", "am I through to Tileford?": the first thing many callers say
_IS_THIS = re.compile(r"^\W*((hi|hello|hey|hiya|sorry|um|erm|oh|so|right|ok(ay)?|good (morning|afternoon|evening))\W+)*"
                      r"(is (this|that|it)|are (you|u)|have i (reached|got|got through to|come through to|called|rung)|"
                      r"am i (through to|speaking (to|with)|talking (to|with)|calling)|did i (reach|call|get|ring)|"
                      r"(is|are) (this|you) the (right )?(number|place|people) for)\b(?P<who>.{2,70}?)\W*$", re.I)
# words in a business's name that don't tell it from any other ("Tileford" does, "Roofing" doesn't)
_NAME_FILLER = set("""roofing roofers roofer roofs roof guttering gutters gutter plumbing plumbers heating electrical electricians
    electric dental dentist dentists salon clinic practice services service solutions company limited ltd inc llc group and the
    of sons son bros brothers co home homes property building builders construction contractors specialists experts local""".split())
_BUSINESS_KIND = re.compile(r"\b(roofing|roofers?|plumbing|plumbers?|electric(al|ians?)?|heating|dental|dentists?|salon|clinic|company|"
                            r"ltd|limited|inc|llc|services|solutions|builders?|construction|guttering|gutters|contractors?)\W*$", re.I)

# another organisation altogether, named by what it is: "the council", "the bank", "customer service for Sky"
_OTHER_ORG = re.compile(r"\b(council|bank|hospital|police|post office|gas (board|company)|electric(ity)? (board|company)|"
                        r"water (board|company)|energy (company|supplier)|broadband|insurance company|airlines?|airport|"
                        r"tech(nical)? support|pharmacy|embassy|"
                        r"dvla|dmv|irs|hmrc|nhs|tax office|job ?cent(re|er)|landlord|estate agents?|letting agents?)\b", re.I)
_NOT_AN_ORG = re.compile(r"\b(ai|a ?i|bot|robot|human|person|machine|recording|recorded|automated|real|live|chat ?gpt|"
                         r"computer|virtual|assistant|someone|anybody|anyone|there|working|urgent|emergency|covered|included|"
                         r"expensive|cheap|normal|serious|bad|dangerous|fixable|something|thing|still|it|correct|private)\b", re.I)

# "is this suitable for a dental clinic?", "is it HIPAA compliant, I'm a clinic", "are you open, the salon?": a question
# that happens to end on a kind of business, not "have I reached the clinic?"
_NOT_A_NAME = re.compile(r"\b(open|closed|insured|licen[cs]ed|registered|free|able|available|suitable|good|right|ok|okay|meant|designed|"
                         r"made|built|compatible|complian\w*|worth|safe|secure|legit|possible|true|useful|only|just|also|for|with|"
                         r"how|what|why|when|where|which|who|can|could|will|would|do|does|i|i'?m|my|we|we'?re|our|me|us)\b", re.I)

# "what else?" / "tell me some of the plenty more" right after a shortened service list
_MORE_SERVICES = re.compile(r"\b(plenty more|what else|the (rest|others)|other (services|things|ones|work|jobs)|more of (them|those|your services)|"
                            r"anything else you (do|offer)|what more|rest of (them|your services|the list)|full list|everything you do)\b", re.I)

# a bare "leak": is it happening now (an emergency) or one that needs fixing?
_PRICEY = re.compile(r"\b(how much|cost|price|prices|charge|fee|quote)\b", re.I)
_NICKNAME = re.compile(r"\b(?:can|could|may|shall) i call you ([A-Za-z][a-z'-]{1,20})\b", re.I)
_NOT_NICK = {"back", "later", "tomorrow", "now", "again", "today", "tonight", "something", "anything", "that", "it", "this"}


class GreetingLayer:
    """Greeting: the steps and handlers of this layer (mixed into respond._Turn)."""

    def ask_away(self):
        if understand.meta_question(self.text):     # "I have a question": let them ask it
            self.state["await_q"] = True
            return _reply("Of course, go ahead. What would you like to know?", "greeting")
        return None

    def about_the_assistant(self):
        # about the assistant itself, never the business's knowledge. Only the caller's own words count: the AI's
        # restatement in rethink() can drop "company" ("what does your company do?" -> "what do you do?")
        if not self.state.get("_rethinking"):
            biz = self.fields.get("business_name") or self.tenant.get("name")
            for candidate in (
                self.text,
                re.sub(
                    r"^\W*(?:[^\W\d_]+[,.\s]+){0,2}(?:i'?m|i am|we'?re|we are)\s+"
                    r"(?:still\s+|right\s+)?(?:here|there|listening|on the line)[,.\s!]+",
                    "",
                    self.text,
                    flags=re.I,
                ),
            ):
                if not candidate or (candidate != self.text and not candidate.strip()):
                    continue
                items = identity.match_all(candidate, biz)
                if len(items) >= 2:
                    return self._done(self.identity_reply_many(items))
                item = next((i for i in items if i["key"] in ("maker", "privacy")), None) or identity.match(candidate) \
                    or next((i for i in items if i["key"] == "who_are_you"), None)
                if item:
                    return self._done(self.identity_reply(item))
        return None

    def clear_await(self):
        self.state.pop("await_q", None)
        return None

    def say_again(self):
        if _REPEAT.match(self.text):          # "what?" / "sorry?": say the last thing again
            last = next((m["text"] for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent" and m.get("text")), None)
            if last:
                return _reply(f"Sorry, I'll say that again. {last}", "greeting")
        return None

    def acknowledged(self):
        if _ACK.match(self.text):
            return _reply("Sure. What can I help you with?", "greeting")
        return None

    def small_talk(self):
        if self.intent in ("greeting", "smalltalk", "goodbye") and (self.by == "keyword" or not self.hit):
            return self._done(self.social(self.intent))
        return None

    # Everyday things callers say that aren't knowledge questions (all seen in real chats and calls), one step each:
    # an introduction, offering to leave their number, when/who will call back, WhatsApp or another number, the policy
    # for people outside the area, and "can you come yourself?". Mid-way through taking details, the answer is
    # followed by the question we were on.
    def introduced_name(self):
        st = self.state
        pending, _again = self.pending_again()
        name = self.introduced()
        paused = (st.get("_side_of") or {}).get("pending")   # asked mid-way through taking details
        if name and (pending in (None, "name") or paused):
            lead = st.setdefault("lead", {})
            if lead.get("name") in (None, "not given", "not sure") or pending == "name":
                lead["name"] = name
            first = understand.greet_name(name)
            if pending == "name":
                return self.next_question(f"Thanks, {first}." if first else "Thanks.")
            if paused:
                return _reply(f"Thanks, {first}." if first else "Thanks.", "greeting")   # the question we were on follows
            offer = st.get("offer")
            if offer:           # "shall I connect you, or ring you later?" - "my name is Paul": a yes to being rung, so the
                if _YES.search(self.text) or CONNECT.search(self.text):     # rest of the details follow. "yes, I'm Paul":
                    return None                                             # offer_reply connects them
                otherwise = st.pop("put_else", "human")
                st["offer"] = None
                st.pop("put_asked", None)
                thanks = f"Thanks, {first}." if first else "Thanks."
                return self.ring_back(otherwise, thanks) if offer == "put_through" else self.start_flow(offer, thanks)
            return _reply(f"Nice to meet you, {first}. How can I help?" if first else "Nice to meet you. How can I help?", "greeting")
        return None

    def unsure_opening(self):
        """'I don't know' / 'not sure' when nothing was asked: say what we can do, don't claim a missing fact."""
        st = self.state
        if st.get("flow") == "qualify" or not _UNSURE.match(self.text) or len(self.text) > 30:
            return None
        if st.get("offer"):
            st["offer"] = None
            return _reply("No problem, there's no rush. If you'd like that later, just say. Is there anything else I can help with?",
                          "greeting")
        if self.general:
            return _reply("No problem. I can answer questions about us, or arrange for someone from the team to get back "
                          "to you. What would you like to know?", "greeting")
        return _reply("No problem. I can tell you about our services and rough prices, or arrange for someone to come out "
                      "or call you back. What's going on with your roof or gutters?", "greeting")

    def introduced(self):
        """'Paul is speaking.', 'Hi, this is Sarah', 'my name is José García', "it's Sarah here" -> the name, else None."""
        m = _INTRO_SUFFIX.match(self.text)
        if m:                                           # "Paul is speaking", "Sarah here"
            words = m.group("name").split()
            if not (words[0][:1].islower() and words[0][:1].isascii()) and words[0].lower() not in _NOT_NAMES \
                    and understand.name_ok(words):
                return understand.tidy_name(" ".join(words))
        if m or _INTRO_PREFIX.match(self.text):
            return _name_in(self.text)
        return None

    def identity_reply_many(self, items):
        """Several things about the assistant in one message: each answered once, in order."""
        texts = []
        for it in items:
            for sent in guard.split_sentences(identity.render(it, self.tenant, business_name=self.fields.get("business_name"),
                                                              plain=self.general)):
                if sent not in texts and not re.match(r"How can I help\??$", sent):
                    texts.append(sent)
        r = _reply(" ".join(texts), "identity", sources=[f"identity.{i['key']}" for i in items])
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        if pending:
            r["text"] += f" {self.question(pending)}"
        return r

    def social(self, intent):
        if intent == "greeting":
            if any(m.get("role") == "agent" for m in (self.conv.get("messages") or [])):
                return _reply("Hi! How can I help?" if self.kind == "voice" else "Hi there! How can I help?", "greeting")
            key = self.kind if self.fields.get("business_name") else "plain"
            return _reply(self.fill(pack.tone_line(self.tenant, "greeting")[key]), "greeting")
        if intent == "goodbye" and re.match(r"^\W*(hi|hello|hey|hiya|good (morning|afternoon|evening))\b", self.text, re.I) \
                and not understand.goodbye(self.text):
            return _reply("Hi! How can I help?" if self.kind == "voice" else "Hi there! How can I help?", "greeting")
        if intent == "goodbye":
            return _reply(pack.tone_line(self.tenant, "goodbye"), "greeting",
                          actions=[{"type": "end"}] if self.kind == "voice" else [])
        if re.search(r"robot|bot|real|human|\bai\b", self.text, re.I):
            item = next((i for i in identity.policy()["items"] if i["key"] == "is_ai" and i["on"]), None)
            if item:
                return self.identity_reply(item)
        return _reply(self.smalltalk_line(), "greeting")

    def smalltalk_line(self):
        """'I'm doing well, thanks. How can I help with your roof or gutters today?' (a roofer's; plain for anyone else)."""
        line = self.fill(pack.tone_line(self.tenant, "smalltalk"))
        return re.sub(r" with your roof or \w+", "", line) if self.general else line

    def checked_in(self):
        """We just asked whether they're still on the line (the call's silence check)."""
        last = next((m for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), None) or {}
        return last.get("path") == "silence_check" or bool(re.search(r"\bstill there\b|\bcan'?t hear (you|anything)\b", last.get("text") or "", re.I))

    def human_touch(self):
        """Everyday conversation a receptionist just handles: "how are you?", "can you hear me?", "hmm", "that's
        great", "tell me about the company", "where are you based?". Mid-way through taking details, only the
        first three, followed by the question it was on."""
        t = self.text.strip()
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        again = (" " + self.question(pending)) if pending else ""
        if _HEAR_ME.match(t):
            last = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "")
            if self.kind == "voice" and "can hear you" in last.lower():
                yes = "I can hear you clearly."
            else:
                yes = "Yes, I can hear you." if self.kind == "voice" else "Yes, I'm here."
            return _reply(yes + (again or " How can I help?"), "greeting")
        if _IM_HERE.match(t) or (self.checked_in() and _STILL_HERE.match(t)):
            # "yes, I'm here" after "are you still there?": carry on, never "I don't have that information"
            return _reply("Thanks." + (again or " How can I help?"), "greeting")
        if _HOW_ARE_YOU.match(t):
            line = self.smalltalk_line()
            if pending:
                line = re.split(r"(?<=[.!])\s", line)[0] + again
            return _reply(line, "greeting")
        if _THINKING.match(t):
            return _reply("No rush, take your time." + again, "greeting")
        if not pending and not self.state.get("offer") and len(t) < 70 and _LATER.search(t) and not _QUESTION.search(t):
            # "I'll think about it", "let me ask my husband", "just browsing", "I'll call back later": nothing to chase
            self.state["offer"] = None
            return _reply("No problem, take your time. I'm here whenever you're ready.", "greeting")
        r = self.is_this_us(again)
        if r:
            return r
        if pending:
            return None
        last = next((m.get("text") or "" for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), "")
        if not self.state.get("offer"):     # after an offer, "perfect" / "great" is a yes: offer_turn takes it
            if re.search(r"anything else (i can|we can|to) help", last, re.I) and _YES.match(t) and not _QUESTION.search(t) and len(t) < 30:
                return _reply("Of course. What else would you like to know?", "greeting")     # "yes" = "I've got more"
            if _POSITIVE.match(t):
                return _reply("Glad that helps. Is there anything else I can help with?", "greeting")
        if _WHERE_BASED.search(t):
            r = self.where_based()
            if r:
                return r
        if _MORE_SERVICES.search(t) and self.state.get("services_rest"):
            rest = self.state.pop("services_rest")
            listed = ", ".join(rest[:-1]) + " and " + rest[-1] if len(rest) > 1 else rest[0]
            return _reply(f"We also do {listed}. Is there one you need help with?", "fact", sources=["profile.services_offered"])
        biz = (self.fields.get("business_name") or self.tenant.get("name") or "").strip()
        named = bool(biz) and re.search(r"\b(tell me|know|hear|more)\b.{0,25}\babout\b", t, re.I) \
            and re.sub(r"[^a-z]", "", biz.lower().split("&")[0].replace(" and ", " "))[:10] in re.sub(r"[^a-z]", "", t.lower())
        if self.general:                             # not a trade with a list of services: the business in its own words
            return self.about_us_reply()             # (its approved answer if it has one, else its home page's opening)
        if (_SERVICES_Q.search(t) and not _PRICEY.search(t)) or _ABOUT_BIZ.search(t) or named:
            return self.about_business(services_only=bool(_SERVICES_Q.search(t)) and not (_ABOUT_BIZ.search(t) or named))
        return None

    def is_this_us(self, again=""):
        """'Is this Tileford Roofing?', 'have I reached the roofers?': yes, and on with the call. Another business's name:
        who they've reached, without a yes."""
        m = _IS_THIS.match(self.text.strip())
        biz = (self.fields.get("business_name") or self.tenant.get("name") or "").strip()
        if not m or not biz or len(self.text) > 110:
            return None
        who = re.sub(r"[^a-z0-9 ]", " ", m.group("who").lower())
        words = [w for w in re.sub(r"[^a-z0-9 ]", " ", biz.lower()).split()]
        own = [w for w in words if len(w) >= 4 and w not in _NAME_FILLER] or words
        ours = any(re.search(rf"\b{re.escape(w)}", who) for w in own)
        kind = not self.general and re.search(r"\b(the|a) (roofing|roofers?|gutter(ing)?|roof and gutter)\b", who)
        tail = again or " How can I help?"
        if ours or kind:
            line = f"Yes, you're through to {biz}." if self.kind == "voice" else f"Yes, this is {biz}."
            return _reply(line + tail, "greeting")
        if _BUSINESS_KIND.search(who.strip()) and not _NOT_A_NAME.search(who):
            return _reply(f"This is {biz}." + tail, "greeting")
        raw = m.group("who").strip(" ?.!,")
        desk = re.match(r"\W*(the )?(customer (service|services|care|support)|help ?line|help ?desk|support)( (for|of|at) (?P<org>.{2,30}))?\W*$",
                        raw, re.I)
        if desk:                                     # "is this customer service?", "…customer service for Sky?"
            return _reply((f"No, this is {biz}." if desk.group("org") else f"This is {biz}.") + tail, "greeting")
        if not ours and re.fullmatch(rf"(the )?{own_site.KNOWN_ORGS}", who.strip()):
            return _reply(f"No, this is {biz}." + tail, "greeting")            # "is this amazon", as a caller's words arrive
        if not _NOT_A_NAME.search(who) and len(raw.split()) <= 5 and not _NOT_AN_ORG.search(who) and (
                _OTHER_ORG.search(who) or re.fullmatch(r"(the )?[A-Z][\w&'.-]*[a-z][\w&'.-]*( [A-Z&][\w&'.-]*){0,3}", raw)):
            # "is this British Gas?", "have I reached the council?": someone else
            person = len(raw.split()) == 1 and not _OTHER_ORG.search(who)      # "is this Sarah?" may be one of the team
            return _reply((f"This is {biz}." if person else f"No, this is {biz}.") + tail, "greeting")
        return None

    def identity_reply(self, item):
        """The assistant answering about itself (app/identity.py). Mid-way through taking details, it answers
        and then asks the question it was on again."""
        text = identity.render(item, self.tenant, business_name=self.fields.get("business_name"), plain=self.general)
        if item["key"] == "assistant_name":
            nick = _NICKNAME.search(self.text)
            if nick and nick.group(1).lower() not in _NOT_NICK:   # "Can I call you Katie?": a receptionist just goes with it
                text = f"Of course, {nick.group(1).capitalize()} is fine by me. How can I help today?"
            elif not identity.assistant_name(self.tenant):        # no name set: say what it is, never "I don't have a name"
                biz = self.fields.get("business_name") or self.tenant.get("name")
                text = (f"I'm the virtual assistant for {biz}, here to help with your enquiry. What can I do for you today?" if biz
                        else "I'm the virtual assistant here, ready to help with your enquiry. What can I do for you today?")
        if item["key"] == "privacy" and identity.asks_data_rules(self.text) and not re.search(r"\bdelet", text, re.I):
            # "are you GDPR compliant?": what happens to their details, and that they can have them removed. No claim
            # that the business meets a law: that's the business's to make
            text = f"{text.rstrip()} If you'd like them deleted, just say and I'll pass the request on."
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        asked = self.state.setdefault("identity_asked", {})
        n = asked[item["key"]] = asked.get(item["key"], 0) + 1
        again = n > 1 and item["key"] == "memory"
        if n > 1:                                  # asked again: never the same speech word for word
            text = self.identity_again(item, n, text)
        if pending:   # one question at a time: "What can I do for you today?" gives way to the one it was asking
            text = re.sub(r"\s+((how|what) (else )?can i (help|do)|(is there )?anything else)[^.?!]*\?\s*$", "", text, flags=re.I)
            text = f"{text} {self.question(pending)}"
        r = _reply(text, "identity", sources=[f"identity.{item['key']}"])
        if again:
            r["varied"] = True                     # already reworded: _vary leaves it alone
        return r

    def identity_again(self, item, n, text):
        """"Do you remember me?" asked again and again: the full answer once, then a short, calm line that alternates,
        so it's never the same words twice in a row and never "As I said". Other questions: _vary frames the repeat."""
        if item["key"] != "memory":
            return text
        biz = self.fields.get("business_name") or self.tenant.get("name") or "the business"
        return [f"The {biz} team has every enquiry on file, so you're in good hands. Is there anything else I can help with?",
                f"Everything you share reaches the {biz} experts team. What else can I do for you?"][n % 2]
