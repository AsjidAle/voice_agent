"""Layer: Greeting. The opening of the call, and the everyday conversation around everything else.

Hello and how are you, the assistant saying who it is (its name, that it's an AI, who made it: app/identity.py), the
caller introducing themselves, "can you hear me?", "hang on", "I have a question", "sorry, what?" (said again), and
"okay" with nothing asked. The opening line itself is the business's greeting (industry pack GREETING, tone lines).

Steps, in run() order: unsure_opening, ask_away, about_the_assistant, human_touch, introduced_name, clear_await,
say_again, acknowledged, small_talk.
"""
import re

from ... import identity
from ...industry import roofing_guttering as pack
from .. import guard, understand
from .common import _ACK, _NO, _NOT_A_NAME, _NOT_A_NAME_EXTRA, _NOT_NAMES, _QUESTION, _REPEAT, _reply, _UNSURE, _YES

# ---- from real chats and calls ----
# "Paul is speaking.", "hi, this is Paul", "it's Sarah here": an introduction, not a question
_INTRO_SUFFIX = re.compile(r"^\W*(?:(?:hi|hello|hey)\W+)?(?P<name>[^\W\d_][\w'’-]*(?:\s+(?!is\b)[^\W\d_][\w'’-]*)?)\s+(?:is\s+)?(?:speaking|here|calling)\W*$", re.I)
_INTRO_PREFIX = re.compile(r"^\W*(?:(?:hi|hello|hey)\W+)?(?:my name is|my name'?s|this is|it'?s|i'?m|i am)\s+"
                           r"(?P<name>[^\W\d_][\w'’-]*(?:\s+[^\W\d_][\w'’-]*)?)(?:\s+(?:here|speaking|calling))?\W*$", re.I)

# ---------- everyday conversation (what a person would just handle, before any knowledge lookup) ----------
_HOW_ARE_YOU = re.compile(r"^\W*((hi|hello|hey|hiya|morning|good (morning|afternoon|evening))\W+)?(and )?(how are (you|u|ya)( doing| keeping| getting on)?"
                          r"( today| this (morning|afternoon|evening))?|how('?s| is) (it going|your day|things|everything)|"
                          r"(you|u) (alright|all right|ok|okay)|how do you do|you good)\W*$", re.I)
_HEAR_ME = re.compile(r"^\W*((hello|hi|hey)\W+)*(can (you|u) hear me( ok(ay)?| alright)?|are (you|u) (still )?there|"
                      r"is (anyone|anybody|someone|somebody) there|(you|u) there|hello\?+)\W*$", re.I)
_THINKING = re.compile(r"^\W*(h+m+|u+m+|e+r+m*|u+h+m*|a+h+|o+h+|well+|so+|let me (think|see)|hang on|hold on|"
                       r"one (sec|second|moment|minute)|just a (sec|second|moment|minute)|give me a (sec|second|moment))\W*$", re.I)
_POSITIVE = re.compile(r"^\W*(oh\W+)?(that'?s |that is |sounds )?(great|perfect|brilliant|lovely|awesome|amazing|excellent|fantastic|"
                       r"wonderful|super|smashing|good to know|helpful|very helpful|really helpful|good|fab|ace)\W*$", re.I)
_WHERE_BASED = re.compile(r"\bwhere (are|r) (you|u|ya)( guys| all)?( based| located| from)?\b|\bwhere('?s| is) your (office|base|yard|unit|shop)\b|"
                          r"\byour (address|location)\b|\bwhere (do|does) (you|your (company|business|firm)) (work|operate) from\b|"
                          r"\b(street )?address\b.{0,40}\b(your|of the) (office|business|company|yard|unit)\b|\bpostcode of your\b", re.I)
_SERVICES_Q = re.compile(r"\b(about |all )?(your|the) services\b|\bwhat (services|work|jobs) (do|does|can) (you|your (company|business|firm))\b|"
                         r"\bwhat (kind|sort|type|kinds|sorts|types) of (work|jobs|services)\b|\bwhat (do|does) (you|your (company|business|firm)) (do|offer)\b", re.I)
_ABOUT_BIZ = re.compile(r"\b(tell me|know|hear)\b.{0,20}\babout (the |your |this )?(company|business|firm|you guys|yourselves)\b|"
                        r"\bwho are you guys\b", re.I)

# "what else?" / "tell me some of the plenty more" right after a shortened service list
_MORE_SERVICES = re.compile(r"\b(plenty more|what else|the (rest|others)|other (services|things|ones|work|jobs)|more of (them|those|your services)|"
                            r"anything else you (do|offer)|what more|rest of (them|your services|the list)|full list|everything you do)\b", re.I)

# a bare "leak": is it happening now (an emergency) or one that needs fixing?
_BARE_LEAK = re.compile(r"^\W*((i'?ve |i have |we'?ve |we have )?(got )?(a |an )?|there'?s a |it'?s a )?(roof )?(leak|leaking|leaky roof|leaking roof|roof leak)\W*$", re.I)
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
            items = identity.match_all(self.text)
            if len(items) >= 2:
                return self._done(self.identity_reply_many(items))
            item = next((i for i in items if i["key"] in ("maker", "privacy")), None) or identity.match(self.text) \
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
            if pending == "name":
                return self.next_question(f"Thanks, {name.split()[0]}.")
            if paused:
                return _reply(f"Thanks, {name.split()[0]}.", "greeting")   # the question we were on follows
            return _reply(f"Nice to meet you, {name.split()[0]}. How can I help?", "greeting")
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
        return _reply("No problem. I can tell you about our services and rough prices, or arrange for someone to come out "
                      "or call you back. What's going on with your roof or gutters?", "greeting")

    def introduced(self):
        """'Paul is speaking.', 'Hi, this is Sarah', 'my name is José García' -> the name, else None."""
        m = _INTRO_SUFFIX.match(self.text) or _INTRO_PREFIX.match(self.text)
        if not m:
            return None
        words = m.group("name").split()
        if words[0][0].islower() or any(w.lower().strip(".'") in _NOT_A_NAME or w.lower() in _NOT_A_NAME_EXTRA
                                        or w.lower() in understand._NAME_STOP or w in _NOT_NAMES for w in words):
            return None
        return " ".join(words)

    def identity_reply_many(self, items):
        """Several things about the assistant in one message: each answered once, in order."""
        texts = []
        for it in items:
            for sent in guard.split_sentences(identity.render(it, self.tenant, business_name=self.fields.get("business_name"))):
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
        return _reply(self.fill(pack.tone_line(self.tenant, "smalltalk")), "greeting")

    def human_touch(self):
        """Everyday conversation a receptionist just handles: "how are you?", "can you hear me?", "hmm", "that's
        great", "tell me about the company", "where are you based?". Mid-way through taking details, only the
        first three, followed by the question it was on."""
        t = self.text.strip()
        pending = self.state.get("pending") if self.state.get("flow") == "qualify" else None
        again = (" " + self.question(pending)) if pending else ""
        if self.state.pop("leak_check", None) and not pending:        # answer to "Is water coming in right now?"
            if _YES.search(t) or re.search(r"\b(now|right now|coming in|pouring|dripping|getting in)\b", t, re.I):
                return self.action("emergency")
            if _NO.search(t) or re.search(r"\b(old|not now|stopped|when it rains|fix|repair)\b", t, re.I):
                return self.start_flow("repair", "No problem, we can get that fixed.")
        if not pending and _BARE_LEAK.match(t):
            self.state["leak_check"] = True
            return _reply("Sorry to hear that. Is water coming in right now?", "flow")
        if _HEAR_ME.match(t):
            yes = "Yes, I can hear you." if self.kind == "voice" else "Yes, I'm here."
            return _reply(yes + (again or " How can I help?"), "greeting")
        if _HOW_ARE_YOU.match(t):
            line = self.fill(pack.tone_line(self.tenant, "smalltalk"))
            if pending:
                line = re.split(r"(?<=[.!])\s", line)[0] + again
            return _reply(line, "greeting")
        if _THINKING.match(t):
            return _reply("No rush, take your time." + again, "greeting")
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
        if (_SERVICES_Q.search(t) and not _PRICEY.search(t)) or _ABOUT_BIZ.search(t) or named:
            return self.about_business(services_only=bool(_SERVICES_Q.search(t)) and not (_ABOUT_BIZ.search(t) or named))
        return None

    def identity_reply(self, item):
        """The assistant answering about itself (app/identity.py). Mid-way through taking details, it answers
        and then asks the question it was on again."""
        text = identity.render(item, self.tenant, business_name=self.fields.get("business_name"))
        if item["key"] == "assistant_name":
            nick = _NICKNAME.search(self.text)
            if nick and nick.group(1).lower() not in _NOT_NICK:   # "Can I call you Katie?": a receptionist just goes with it
                text = f"Of course, {nick.group(1).capitalize()} is fine by me. How can I help today?"
            elif not identity.assistant_name(self.tenant):        # no name set: say what it is, never "I don't have a name"
                biz = self.fields.get("business_name") or self.tenant.get("name")
                text = (f"I'm the virtual assistant for {biz}, here to help with your enquiry. What can I do for you today?" if biz
                        else "I'm the virtual assistant here, ready to help with your enquiry. What can I do for you today?")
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
