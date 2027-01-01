"""Layer: Wrap-up. Taking the caller's details so the team can get back to them, and arranging a visit.

The details engine (flow_turn) asks one question at a time: the contact details are this layer's, the job's are
Project scope's (layers.QUESTION_LAYERS). It understands each answer and handles "why do you need that?", "I'd rather
not", corrections, details given before they're asked, a question part-way through (answered, then back to the
details: side_question, the way a price question goes to Pricing and comes back here), visit times when the
calendar is on, and "thanks, bye" part-way through.

Steps, in run() order: no_contact, ours_given, own_number, give_number, in_flow, cancel_request, volunteered.
"""
import re
from datetime import datetime, timedelta

from app.services import booking, handover, questions
from app.models import db
from app.utils import embed, llm
from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, guard, understand
from app.services.brain.layers.common import (_caller_phone,
                                              _CANCEL_REQUEST,
                                              country_code_example,
                                              _details_in,
                                              _EMAIL_RE,
                                              _besides,
                                              _emergency_in,
                                              _ended,
                                              _extract_all,
                                              _KEPT_AFTER,
                                              _name_in,
                                              _NO,
                                              _OFFER_TAIL,
                                              _without_offer,
                                              _phone_key,
                                              _PHONE_RE,
                                              _postcode_in,
                                              _PROPERTY,
                                              _QUESTION,
                                              _REPEAT,
                                              _reply,
                                              _UNSURE,
                                              _WANT_HUMAN,
                                              _WANT_WORD,
                                              _WORDNUM,
                                              _YES,
                                              phone_e164)
from app.services.brain.layers.introduce_owner import PUT_ME
from app.services.brain.layers.project_scope import _urgency
from app.services.brain.layers.questions import _ASKS_PERSON

_GREETING_ONLY = re.compile(r"^\s*(hi|hello|hey|hiya|good (morning|afternoon|evening))[\s!.,]*(there)?[\s!.]*$", re.I)
# "can I cancel any time?", "is there a cancellation fee?": a question about the terms, not "cancel this"
_CANCEL_TERMS = re.compile(r"\bcancel\w*\b.{0,25}\b(any ?time|whenever|later|fees?|policy|charges?|notice|penalt\w+|easily|if i\b)|"
                           r"\b(fees?|penalt\w+|charges?|notice)\b.{0,20}\bcancel\w*", re.I)
_CANCEL = re.compile(r"\b(cancel|stop|never ?mind|forget it|start again|not interested)\b", re.I)

# "stop asking me for my name", "I'm not giving you my number": refusing that detail, not the conversation
_STOP_ASKING = re.compile(r"\b(?:stop|quit|don'?t keep) asking(?: me)?(?: for)?(?: my)? (?P<f1>name|number|phone(?: number)?|email|"
                          r"postcode|address|zip(?: code)?)\b|\bnot (?:giving|telling|sharing) (?:you )?my (?P<f2>name|number|"
                          r"phone(?: number)?|email|postcode|address)\b", re.I)

# "could I give my Pakistan based mobile number?": they want to leave their number, not get ours
_GIVE_MINE = re.compile(r"\b(can|could|may|shall|should) i (give|share|leave|send|pass|tell) (you )?(my|a|me)\b.{0,30}"
                        r"\b(number|phone|mobile|cell|email|details|contact)\b|\b(my|our) (\w+ ){0,3}(mobile|phone|cell) number\W*$", re.I)

# "how do I connect my phone number?", "can I keep my mobile number?": how something works, not their number offered
_HOW_TO_NUMBER = re.compile(r"\b(connect|port|forward|link|keep|transfer|verify|set ?up|use|add|change|register|bring|divert|redirect)\w*\b"
                            r".{0,20}\b(my|our)\b.{0,25}\b(number|phone|mobile|cell|line)\b", re.I)
# a phone or mobile *something*: an app, a line, support by phone
_PHONE_THING = re.compile(r"\b(mobile|phone|iphone|android)\s+(apps?|application|site|version|friendly|support|system|lines?|plans?|"
                          r"answering|agent|assistant|bot|calls?|service|signal|coverage|contract)\b", re.I)

# the caller's own number, never the business's: "my phone number is…", "the number you captured is wrong"
_SAID = r"(have|'?ve|got|capture|captured|took|take|taken|note|noted|wrote|write|written|record|recorded|save|saved|heard|typed|put( down)?|took down)"
_MY_NUMBER = re.compile(rf"\bmy (\w+ ){{0,2}}(number|phone|mobile|cell)\b|\b(number|phone|mobile)\b.{{0,25}}\byou(?: have)? {_SAID}\b|"
                        rf"\byou(?: have)? {_SAID}\b(?!\s+(?:an?|any|another|your|some|emergency|out of hours)\b).{{0,15}}"
                        r"\b(my )?(number|phone|mobile)\b", re.I)     # not "do you have an emergency number?": that's theirs
_THEIR_NUMBER = re.compile(r"\b(do|have|did) you (have|got)\s+(an?|any|another|some)\b.{0,25}\b(number|phone|line)\b|"
                           r"\b(emergency|out of hours|24 ?hour|office|contact|direct|free ?phone|whatsapp) (phone |telephone )?(number|line)\b", re.I)
_WRONG = re.compile(r"\b(wrong|incorrect|mistake|mistaken|not (right|correct|it|my number)|isn'?t (right|correct|it|my number)|"
                    r"that'?s not|(update|upgrade|change|fix|correct) (it|that|my)|re-?enter)\b", re.I)
# "no" right after we read their number out means it's wrong; "no, that's all thanks", "no thanks", "no I'm fine" end
# the conversation and say nothing about the number
_NO_TO_NUMBER = re.compile(r"^\s*(no|nope|nah)\b(?![\s,.!]*(thanks?|thank you|ta|cheers|that'?s (all|it|everything|fine|ok|okay|great|"
                           r"good|right|correct)|thats (all|it|everything|fine|ok|right)|that (is|will be|would be) (all|it|"
                           r"everything)|nothing|i'?m (ok|okay|good|fine|all)|we'?re (ok|okay|good|fine|all)|all (good|fine)|bye|"
                           r"goodbye|problem|worries|need|more|other|further)\b)", re.I)
_READ_BACK = re.compile(r"\b(repeat|read (it |that )?back|say (it |that )?again|confirm|tell me|what('?s| is| was| did)|which)\b|"
                        rf"\byou(?: have)? {_SAID}\b", re.I)    # "is my number you captured right?"
# an answer to "when's a good time?" however it's put: "can you call after 5?", "is tomorrow morning ok?", "when you can"
_TIME_WORD = re.compile(r"\b(today|tonight|tomorrow|mornings?|afternoons?|evenings?|lunch ?time|weekends?|weekdays?|"
                        r"mon(day)?s?|tue(s|sday)?s?|wed(nesday)?s?|thu(r|rs|rsday)?s?|fri(day)?s?|sat(urday)?s?|sun(day)?s?|"
                        r"\d{1,2}\s?(am|pm|o'?clock)|\d{1,2}[:.]\d{2}|(after|before|around|about|at|by) \d|"
                        r"(any|what ?ever|when ?ever|some) ?time|whenever|now|next week|this week|noon|midday|after (work|school)|"
                        r"(office|working|school) hours|day ?time|any day|all day)\b", re.I)
_ABOUT_US = re.compile(r"\b(open|opening|closed|close|hours|cost|costs|price|prices|charge|much|cover|insured|guarantee)\b", re.I)
# asking to be booked or visited (with a day or time in the same words, it's the time they want: wrap_up.earlier_time)
_WANTS_VISIT = re.compile(r"\b(book|booking|appointment|appt|slot|schedule|reserve|visit|inspection|survey|consultation|"
                          r"come (out|round|over|and|to|by)|pop (round|over|by)|see (me|us|it)|available|free|"
                          r"can you do|could you do|how about|what about|does .{0,20} work|is .{0,20} (ok|okay|good|free))\b", re.I)
_WHENEVER = re.compile(r"^\W*(when ?ever|when|how ?ever|what ?ever|which ?ever)\s+(you|they|he|she|someone|anyone|the team|it|is|"
                       r"suits|works|possible|convenient)\b", re.I)
# asking the assistant for something, not answering it: "tell me a joke", "give me your number"
_ASKS_US = re.compile(r"^\W*(please\s+)?(tell|show|give|send|sing|explain|describe|write|read|recite)\s+(me|us)\b", re.I)
_CC_WHY = re.compile(r"\bcountry code\b|\b(uk|u\.?k\.?|j|british|english|us|u\.?s\.?|american)\b.{0,6}\bnumber\b|\bnot an? \w+ number\b", re.I)


def _ours_in(text, own, region):
    """-> "phone" / "email" when the text holds the business's own number / email, else None."""
    if not own:
        return None
    if any((p := _caller_phone(m.group(1), region)) and _phone_key(p, region) in own["phones"] for m in _PHONE_RE.finditer(text)):
        return "phone"
    if any(m.group(0).lower() in own["emails"] for m in _EMAIL_RE.finditer(text)):
        return "email"
    return None


def _renamed(text, lead):
    """'My name is José García' after we'd noted a different name: replace it. -> True when changed."""
    if not lead.get("name") or not re.search(r"(?i)\b(my name is|my name's|call me|actually it'?s|it'?s actually)\b", text):
        return False
    name = _name_in(re.sub(r"(?i)\bactually\b[,\s]*", "", text))
    if name and name != lead["name"]:
        lead["name"] = name
        return True
    return False


# asked for a number or an email, they say they haven't got one, or won't give it: "there's no number to reach me",
# "I don't have a phone", "I'd rather not give it". Not an answer, and not a question to answer with ours
_NO_CONTACT = re.compile(r"\b(there'?s|there is|i'?ve got|i have|i got|i'?ve) no (\w+ )?(phone|number|mobile|cell|telephone|e-?mail)\b|"
                         r"\bi (don'?t|dont|do not|haven'?t) (have|own|use|got) (a |an |any )?(\w+ )?(phone|number|mobile|cell|cellphone|"
                         r"telephone|e-?mail)\b|\bno (phone|mobile|cell|telephone|e-?mail)( number| address)?\b|\bno number\b|"
                         r"\b(rather|prefer) not (to )?(give|share|say|leave|hand)\b|"
                         r"\b(won'?t|will not|not going to|don'?t want to|do not want to) (give|share|leave)\b", re.I)
# "there's no number to reach me", "I can't find your number": give ours, and offer to call them instead
_NO_NUMBER_TO_REACH = re.compile(r"\bno (\w+ )?(number|phone|line)\b.{0,15}\b(to|i can|we can|for me to) (reach|call|contact|ring|get hold of)\b|"
                                 r"\b(can'?t|cannot|couldn'?t|could not|don'?t|do not) (find|see|know) (your|the|a|any) (\w+ )?(number|phone)\b|"
                                 r"\b(don'?t|do not|haven'?t) (have|got) (your|the|a|any) (\w+ )?(number|phone) (for|of|to (reach|call|ring|contact)) "
                                 r"(you|the (team|office|business))\b|"
                                 r"\bhow (can|do|could) i (reach|call|contact|ring|get hold of) (you|the team|the office|them)\b", re.I)
# "same number", "the one I'm calling from", "you have it": on a website call or chat the number can't be seen
_SAME_NUMBER = re.compile(r"^\W*(it'?s |use |just use )?(the )?(same|this|that|my) (one|number|phone|mobile)\b(?!\s+is\b)|"
                          r"\b(the (one|number) i'?m (calling|ringing|phoning) (from|on)|calling (from|on) (it|this)|"
                          r"you('?ve| have)? (got|have) (it|my number|that)|you (already )?have it|caller id|it'?s on (your|the) screen)\b", re.I)
_EMAIL_INSTEAD = re.compile(r"\be-?mail me\b|\b(by|via|over|through|on) e-?mail\b|\buse (my )?e-?mail\b|\bsend (me )?an e-?mail\b|"
                            r"\b(rather|prefer|preferably|instead|just|only)\b.{0,20}\be-?mail\b|"
                            r"\be-?mail\b.{0,15}\b(instead|rather|please|is (better|best|easier|fine|good)|would be (better|best|easier)|"
                            r"works (better|best))\b|\bcan i (just )?(give|leave|send) (you )?(my |an )?e-?mail\b", re.I)

# details people may decline; "no" to "Is it an insurance claim?" is an answer, not a refusal
_NOT_SURE_OK = {"insurance"}   # questions that offer "not sure" as an answer: never pressed for more
_REFUSABLE = {"name", "phone", "email", "postcode", "address", "heard_from"}
_REFUSE = re.compile(r"^\s*(no|nope|nah|no thanks?( you)?|not really|i'?d rather not|rather not|prefer not|i'?d prefer not|"
                     r"(i )?(would|'d) (rather|prefer) not|i (would ?not|wouldn'?t|don'?t|do not) (want|wish|like)( to)?|"
                     r"i'?m not (comfortable|happy|giving|sharing|telling)|not (comfortable|sharing|giving|telling)|"
                     r"i (won'?t|will not|refuse)( be)? (giv|shar|tell)\w*|skip|pass|none of your business|"
                     r"that'?s private|no way)\b", re.I)
# "I have to go": what we have goes to the team now, while they're still here
_LEAVING = re.compile(r"\b(i|we)('?ve| have|'?m)? ?(just )?(got to|gotta|have to|need to|must|should|better|'?d better) "
                      r"(go|run|dash|leave|shoot|head (off|out)|get (back|going|off))\b(?! (to|for) (the )?(next|sign|checkout))|^\W*gotta (go|run)\b", re.I)
_BY_EMAIL = re.compile(r"\b(e-?mail (is|'?s|would be) (better|best|easier|fine)|(prefer|rather( have)?|just|only)( an?| by| on| via)? e-?mail|"
                      r"e-?mail (me )?(instead|only)|(don'?t|do not|not|no) (call|phone|ring))", re.I)
_RING = re.compile(r"\b(call|ring|phone|bell|buzz)\b", re.I)
_MAYBE_NAME = re.compile(r"[^\W\d_][\w.'’-]*( [^\W\d_][\w.'’-]*){0,3}")
_REFUSED_FIELD = re.compile(r"\bmy (name|number|mobile|phone|email|postcode|address)\b", re.I)
_WHY = re.compile(r"\bwhy\b.{0,25}\b(need|want|ask|do you|is that|that for)\b|\bwhat('?s| is| do you need) (it|that|this) for\b", re.I)
# a bare word of agreement, where a detail was asked for
_JUST_AGREES = re.compile(r"^\s*(yes|yeah|yep|yup|perfect|positive|correct|exactly|great|good|fine|okay|ok|sure|right|"
                          r"alright|all right|lovely|brilliant|of course|absolutely|definitely)[\s!.?,]*$", re.I)

_WHY_NEEDED = {
    "name": "It's just so the team knows who they're speaking to.",
    "phone": "It's only so the team can call you back about the job. We don't use it for anything else.",
    "email": "It's only so the team can get back to you about the job.",
    "postcode": "It helps the team plan the visit.",
    "address": "It's so the team can find the property when they visit.",
    "heard_from": "It just helps the business know how people find them.",
}
_FIELD_WORDS = {"phone": "phone number", "postcode": "postcode", "email": "email", "name": "name",
                "storeys": "number of storeys", "property_type": "property type"}


def _could_be(key, text):
    """Could this be a try at the detail, kept "as given" for the team when it didn't check out? A part of a number
    has digits, an email an "@" (or "at"), a postcode a digit. "Leaking roof" or "Like" is none of them."""
    if key == "phone":
        return len(re.sub(r"\D", "", text)) >= 5
    if key == "email":
        return bool(re.search(r"@|\bat\b.*\b(?:dot\b|[a-z0-9-]+\.[a-z]{2,}\b)", text, re.I))
    return bool(re.search(r"\d", text)) and len(text) <= 20


# after "not sure" / "I don't know": words that add nothing ("I don't know, sorry", "not sure what you mean")
_NOTHING_MORE = re.compile(r"^(?:[\s,.;:!…-]|\b(?:sorry|really|honestly|to be honest|to be fair|tbh|mate|love|pal|yet|exactly|"
                           r"off ?hand|off the top of my head|right now|at the moment|i'?m afraid|i'?m sorry|unfortunately|"
                           r"though|sure|at all|either|what (?:you mean|that means|that is|it is)|how many|which|what)\b)*$", re.I)


# an answer about how urgent it is, and nothing else
_URGENCY_SAID = re.compile(r"\W*(it'?s |i'?m |we'?re )?(just |only |quite |very |really |pretty |not )?(planning( ahead)?|no rush|"
                           r"not urgent|urgent|asap|as soon as (possible|you can)|within (a|the|this) (week|month)|this week|"
                           r"next week|whenever|no hurry|an emergency|emergency|right away|straight away|immediately)\W*", re.I)


def _unsure_rest(key, t, m):
    """What follows "not sure…", when it answers the question after all ("not sure, maybe two"; "can't remember,
    think it was Google"; "not sure, there's a water stain on the ceiling"). -> the answer to use, or None."""
    rest = t[m.end():].lstrip(" ,.;:!-—…")
    rest = re.sub(r"(?i)^(?:(?:but|though|so|maybe|perhaps|possibly|probably|i think|i guess|i reckon)\b[\s,]*)+", "", rest).strip()
    if not rest or _NOTHING_MORE.match(rest) or key in ("name", "phone", "email", "postcode"):
        return None
    if key == "storeys":
        return rest if re.search(r"\d|\b(one|two|three|four|single|double)\b", rest, re.I) else None
    if key == "insurance":
        return rest if re.search(r"\b(yes|yeah|yep|no|nope)\b", rest, re.I) else None
    if key == "property_type":
        return rest if _PROPERTY.search(rest) else None
    if key == "job":                                     # all of it: "not sure" is part of what the team should read
        return t if len(rest.split()) >= 2 else None
    if key == "address":
        return rest if re.search(r"\d", rest) or len(rest.split()) >= 2 else None
    return None if _QUESTION.search(rest) else rest


def _take_pending(key, text, st, region):
    """Use the whole answer for the field we just asked. -> (ok, error message)."""
    lead, t = st["lead"], text.strip().rstrip(".!")
    m = _UNSURE.search(t)
    if m:
        rest = _unsure_rest(key, t, m)
        if rest is None:
            if not (key == "job" and st.pop("job_vague", None) and lead.get("job")):   # what they asked for stands as the job
                lead[key] = "not sure"
            return True, ""
        t = rest
    if key == "phone":
        if 7 <= len(re.sub(r"\D", "", t)) <= 15:        # a number, but not one from here: most often another country's
            home = "US" if region == "us" else "UK"
            if re.search(r"(^|\s)(\+|00)\s?[1-9]", t):   # they did give a country code: the rest wasn't a whole number
                return False, ("Sorry, I don't think I got the whole number: it looks a digit or two short. Could you give "
                               "it once more, starting with the country code?")
            return False, (f"Sorry, that doesn't look like a full {home} number. If it's from another country, "
                           f"please include the country code, like {country_code_example(region)}.")
        return False, "Sorry, that doesn't look like a full phone number."
    if key == "email":
        return False, "Sorry, that doesn't look like an email address."
    if key == "postcode":
        return False, f"Sorry, I didn't catch a valid {pack.vocab(region, 'postcode')}."
    if key == "name":
        # said twice, it's their name even if it reads like a word ("will price"): the capitals aren't asked for again
        name = understand.looks_like_name(t, strict=not st.get("retries"))
        if name:
            lead["name"] = name
            return True, ""
        return False, "Sorry, I didn't catch your name."
    if key == "urgency":
        lead["urgency"] = _urgency(t)
        return True, ""
    if key == "storeys":
        m = re.search(r"\d|\b(?:one|two|three|four|single|double)\b", t, re.I)
        if not m and not st.get("retries") and (_URGENCY_SAID.fullmatch(t) or re.fullmatch(
                r"\W*(it'?s )?(a |an )?(house|home|flat|apartment|condo|semi|detached|terraced?|commercial|office|shop)\W*", t, re.I)):
            return False, "Thanks. I meant the number of floors."     # an answer to the question before, not to this one
        lead["storeys"] = str(_WORDNUM.get(m.group(0).lower(), m.group(0))) if m else t[:40]
        return True, ""
    if key == "property_type" and _URGENCY_SAID.fullmatch(t) and not st.get("retries"):
        lead["urgency"] = _urgency(t)                                # "just planning": how urgent it is, said a turn late
        return False, "Thanks, I've noted that."
    if key == "insurance":
        lead["insurance"] = "yes" if re.search(r"\b(yes|yeah|yep|it is)\b", t, re.I) else \
            "no" if re.search(r"\b(no|nope|not a claim)\b", t, re.I) else "not sure"
        return True, ""
    if key == "job" and _JUST_YES.fullmatch(t):
        return False, "Sorry, I didn't catch what it's about."      # "sure" to "what would you like me to pass on?"
    if key == "job" and st.pop("job_vague", None) and lead.get("job"):
        lead["job"] = f"{lead['job']}: {t[:200]}"                   # "quote / inspection: a few slipped tiles at the back"
        return True, ""
    lead[key] = t[:200]
    return True, ""


_JUST_YES = re.compile(r"(?:yes|yeah|yep|yup|sure|ok(?:ay)?|please|yes please|go on(?: then)?|alright|all right|fine|right|cool|"
                       r"go ahead|of course|definitely)[\s.!,]*", re.I)
_CORRECT = re.compile(r"\b(actually|sorry|correction|wrong|i meant|mistake|typo|instead|my (new|correct|right|real) |"
                      r"my (phone |mobile )?(number|phone|mobile|email|e-mail|postcode|zip code)( is|'s)\b|(use|try) this (one|number))", re.I)


def _correction(text, lead, region, own=None):
    """'Actually my number is 07700 900222' when we already have one: overwrite it. -> the key changed, or None."""
    if not _CORRECT.search(text):
        return None
    found = _details_in(text, region, own)
    for key in ("phone", "email", "postcode"):
        if found.get(key) and lead.get(key) and lead[key] != found[key]:
            lead[key] = found[key]
            if key == "phone":
                lead["phone_e164"] = phone_e164(found[key], region)
            return key
    return None


def _says_something_else(pending, text):
    """A reply to 'what's your name / number / postcode / email' that is plainly about something else."""
    words = text.split()
    if pending in ("phone", "postcode") and re.search(r"\d", text):
        return False
    if pending == "email" and re.search(
        r"@|\b(?:dot|at the rate|at the red|gmail|jmail|hotmail|yahoo|outlook|icloud)\b|\.[a-z]{2,}\b",
        text, re.I,
    ):
        return False
    return len(words) >= 4 or _QUESTION.search(text) is not None


_THATS_IT = re.compile(r"\b(that'?s|that is|thats) (it|all|everything|the (whole|full|complete) (number|thing)|my (whole |full )?number)\b|"
                       r"\b(no more|nothing (more|else)|finished|complete)\b", re.I)


_PHONE_LEAD_IN = re.compile(
    r"^\W*(?:(?:yes|yeah|yep|yup|ok|okay|sure|well|so|uh+|um+|er+|erm+|and)\W+)*"
    r"(?:(?:my|the)\s+(?:cell\s+|mobile\s+|phone\s+)?number\s+(?:is|'s)|it\s+is|it'?s|that'?s)\W*$",
    re.I,
)


def _spoken_phone(phone):
    return ("plus " if phone.strip().startswith("+") else "") + " ".join(re.sub(r"\D", "", phone))


def _a_title(title):
    return ("an " if re.match(r"^[aeiou]", title, re.I) else "a ") + title


class WrapUpLayer:
    """Wrap-up: the steps and handlers of this layer (mixed into respond._Turn)."""

    def in_flow(self):
        if self.state.get("flow") == "qualify":
            return self._done(self.flow_turn())
        return None

    def cancel_request(self):
        if _CANCEL_REQUEST.search(self.text) and len(self.text) < 160 and not _QUESTION.search(self.text):
            self.state.update(offer=None, no_offer=True)  # "never mind, cancel this request" with nothing under way
            return _reply("No problem, nothing's been passed on. Is there anything else I can help with?", "greeting")
        return None

    def reach_us(self, pending):
        """'There's no number to reach me': our number, and the offer to call them instead (the first time; said
        again, it's taken as no number to give). -> reply"""
        st, phone = self.state, self.fields.get("phone")
        st["reach_us_said"] = True
        lead_in = "Of course." if re.match(r"^\W*how\b", self.text, re.I) else "No worries."   # a question, or a problem
        ours = f"{lead_in} You can reach us directly on {phone}." if phone else lead_in
        if pending == "phone":
            st["retries"] = 0
            return _reply(f"{ours} Or, if you'd prefer the team to call you, just share the best number for you "
                          "and I'll pass it on.", "flow", sources=["phone"] if phone else [])
        st["offer"] = "human"                          # "yes" starts taking their details
        return _reply(f"{ours} Or, if you'd prefer, I can arrange for the team to call you instead. Would you like that?",
                      "fact", sources=["phone"] if phone else [])

    def no_contact(self):
        """Asked for their number (or email), they say they haven't got one or won't give it, or ask to be emailed
        instead; or, at any point, that they've no number to reach us on. Before anything reads "number" in it as a
        question about ours. -> reply, or None."""
        st, t = self.state, self.text
        pending = st.get("pending") if st.get("flow") == "qualify" else None
        if _details_in(t, self.region, self.own):
            return None
        if _NO_NUMBER_TO_REACH.search(t) and not re.search(r"e-?mail", t, re.I) and not st.get("reach_us_said") \
                and pending in (None, "phone"):      # "how do I contact you by email?" is answered with the email
            return self._done(self.reach_us(pending))
        if pending not in ("phone", "email"):
            return None
        lead = st.setdefault("lead", {})
        if pending == "phone" and _SAME_NUMBER.search(t):
            st["retries"] = 0                           # caller id only reaches us on phone calls, which never ask
            where = "this call is through the website" if self.kind == "voice" else "this chat is on the website"
            return self._done(_reply(f"I'm sorry, I can't see your number from here, as {where}. "
                                     "What's the best number to reach you on?", "flow"))
        if pending == "phone" and _EMAIL_INSTEAD.search(t):
            lead["phone"], st["retries"] = "not given", 0
            if lead.get("email") not in (None, "not given", "not sure"):      # we have it already: on with the rest
                return self._done(self.next_question("No problem."))
            lead.pop("email", None)
            st["pending"] = "email"
            return self._done(_reply(f"Of course. {self.question('email')}", "flow"))
        m = _NO_CONTACT.search(t)
        if not m:
            return None
        said = m.group(0).lower()
        about_email = "mail" in said
        if about_email and pending == "phone":          # "I don't have an email" while we're on the number
            lead["email"] = "not given"
            return self._done(_reply(f"No problem. {self.question('phone')}", "flow"))
        if pending == "email" and not about_email and re.search(r"phone|number|mobile|cell", said):
            lead["phone"] = "not given"                 # "I don't have a phone" while we're on the email
            return self._done(_reply(f"No problem. {self.question('email')}", "flow"))
        return self._done(self.declined(pending))

    def give_number(self):
        st, t = self.state, self.text
        pending, _again = self.pending_again()
        if _GIVE_MINE.search(t) and not _HOW_TO_NUMBER.search(t) and not _details_in(t, self.region, self.own):
            if pending:                              # take the number now; the question we were on comes back after it
                if pending != "phone" and "phone" not in st.get("lead", {}):
                    st["pending"] = "phone"
                return _reply("Of course. What's the number, including the country code if it isn't a UK number?", "flow")
            if st.get("intent") not in pack.LEAD_INTENTS and "job" not in st.setdefault("lead", {}):
                st["lead"]["job"], st["job_vague"] = "callback request", True    # the flow asks what it's about
            r = self.start_flow(st.get("intent") if st.get("intent") in pack.LEAD_INTENTS else "human", "Of course.")
            return r
        return None

    def ours_given(self):
        """The caller gives the business's own number or email as theirs ("my number is 0113 496 0000"). It is never
        taken, so no callback, lead or booking is made out to the business itself: say so and ask for theirs. A
        business number already on the lead (caller id from the office line) is dropped too. -> reply, or None."""
        st, t = self.state, self.text
        lead = st.setdefault("lead", {})
        if lead.get("phone") not in (None, "not given", "not sure") and _phone_key(lead["phone"], self.region) in self.own["phones"]:
            for k in ("phone", "phone_e164", "phone_as_given"):
                lead.pop(k, None)
        if str(lead.get("email") or "").lower() in self.own["emails"]:
            lead.pop("email", None)
        kind = _ours_in(t, self.own, self.region)
        if not kind or _details_in(t, self.region, self.own).get(kind):   # they gave their own as well: the flow takes it
            return None
        in_flow = st.get("flow") == "qualify"
        pending = st.get("pending") if in_flow else None
        asking_us = _QUESTION.search(t) and re.search(r"\b(you|your|yours)\b", t, re.I) and not _MY_NUMBER.search(t)
        giving = pending in ("phone", "email") or _MY_NUMBER.search(t) or re.search(r"\bmy (e-?mail|email address)\b", t, re.I) \
            or re.search(r"\b(call|ring|phone|text|reach|contact|email) me\b", t, re.I) \
            or len(_PHONE_RE.sub(" ", _EMAIL_RE.sub(" ", t)).split()) <= 3          # little more than the number itself
        if asking_us or not giving:                     # "is 0113 496 0000 your office?": not their details
            return None
        if in_flow:
            st["pending"], st["retries"] = kind, 0
        what, ask = ("number", "What's the best number to reach you on?") if kind == "phone" else \
            ("email address", "What's the best email address for you?")
        return _reply(f"That's our own {what}, so the team couldn't get back to you on it. {ask}", "flow")

    def _update_saved_phone(self, phone):
        st = self.state
        lead = st.setdefault("lead", {})
        e164 = phone_e164(phone, self.region)
        lead["phone"], lead["phone_e164"] = phone, e164
        lead.pop("phone_as_given", None)
        done = st.get("done_lead")
        if done:
            done["fields"]["phone"] = phone
            if e164:
                done["fields"]["phone_e164"] = e164
            done["fields"].pop("phone_as_given", None)
            if not self.dry:
                upd = {"fields.phone": phone}
                if e164:
                    upd["fields.phone_e164"] = e164
                db.leads.update_one({"_id": done["id"], "tenant_id": self.tenant["_id"]}, {"$set": upd})

    def own_number(self):
        """The caller talking about their own phone number: correcting it, asking for it back, saying they're about
        to give it, or asking why we mention the country code. Never answered with the business's number.
        -> reply, or None to carry on as normal (a valid new number is taken by the flow)."""
        st, t = self.state, self.text
        lead = st.setdefault("lead", {})
        in_flow = st.get("flow") == "qualify"
        pending = st.get("pending") if in_flow else None
        read_back = st.pop("read_back", None)            # we read their number out last turn
        awaited = st.pop("number_awaited", None)         # we asked for their number again last turn (details already taken)
        have = lead.get("phone") not in (None, "not given", "not sure")
        found = _details_in(t, self.region, self.own).get("phone")
        if not found and (_ours_in(t, self.own, self.region) == "phone" or _THEIR_NUMBER.search(t)):
            return None                                  # the business's number, asked about (ours_given let it pass)
        if not found and _PHONE_THING.search(t) and not _MY_NUMBER.search(t):
            return None                                  # "do you have a mobile app?", "is there phone support?": not a number
        # the longest run of digits: "$3,000 a month, 60 form fills, 10 of them answer" has seven, and no number in it
        digits = max((len(re.sub(r"\D", "", run)) for run in re.findall(r"\d[\d\s().+-]*", t)), default=0)
        if not found and not digits and read_back != "phone" and (pending == "phone" or _MY_NUMBER.search(t)) and _REFUSE.search(t):
            return None                                  # "not giving my number": declined, not about to give it
        mine = bool(_MY_NUMBER.search(t))
        wrong = bool(_WRONG.search(t)) or (read_back == "phone" and bool(_NO_TO_NUMBER.match(t)) and not understand.goodbye(t))
        about = mine or awaited or read_back == "phone" or pending == "phone" or re.search(r"\b(number|phone|mobile)\b", t, re.I)
        intl = "UK" if self.region == "uk" else "US"
        again = f" {self.question(pending)}" if pending and pending != "phone" else ""
        voice = self.kind == "voice"
        say = _spoken_phone if voice else (lambda p: p)   # read out digit by digit on a call; as written in chat

        def ask(lead_in):
            for k in ("phone", "phone_e164", "phone_as_given"):
                lead.pop(k, None)
            if in_flow:
                st["pending"], st["retries"] = "phone", 0
            else:
                st["number_awaited"] = (awaited or 0) + 1   # what they say next is the number, not a note for the team
            st["phone_asks"] = st.get("phone_asks", 0) + 1
            if st["phone_asks"] > 1:                    # don't read the same instructions out again
                if "didn't catch" in lead_in:           # they did say a number: say it wasn't all heard
                    return _reply(f"{lead_in} Could you say it again, one digit at a time?" if voice
                                  else f"{lead_in} Could you type it again?", "flow")
                return _reply("Please go ahead, I'm listening. Just the digits, one at a time." if voice else "Please go ahead.", "flow")
            how = "say it digit by digit" if voice else "type it in"
            return _reply(f"{lead_in} Please {how}, starting with the country code if it isn't a {intl} number.", "flow")

        if pending == "phone" and _CC_WHY.search(t) and not digits and (_QUESTION.search(t) or re.search(r"\bwhy\b", t, re.I)):
            return _reply(f"Just so I write it down right: if your number is from outside the {intl}, start with the "
                          "country code, like plus 1 or plus 92. What's the best number to reach you on?", "flow")
        if found:
            st.pop("phone_asks", None)
            if have and lead["phone"] != found and (wrong or mine or read_back == "phone" or pending != "phone"):
                for k in ("phone_parts", "phone_pieces"):
                    st.pop(k, None)
                self._update_saved_phone(found)
                st["read_back"] = "phone"
                return _reply(f"Thanks, I've updated your number to {say(found)}.{again}", "flow")
            return None                                  # a first number: the flow takes it
        if not in_flow and voice and not found and (mine or awaited or wrong):
            piece = understand.heard_digits(t)
            if not piece and mine:
                tail = re.search(r"\b(?:number|phone|mobile|cell)(?:\s+(?:is|'s))?\b(.*)$", t, re.I)
                if tail:
                    piece = understand.heard_digits(tail.group(1))
            if piece:
                parts = "" if piece.startswith("+") or _caller_phone(piece, self.region) else (st.get("phone_parts") or "")
                whole = parts + piece
                number = _caller_phone(whole, self.region)
                if number:
                    for k in ("phone_parts", "phone_pieces"):
                        st.pop(k, None)
                    self._update_saved_phone(number)
                    st["read_back"] = "phone"
                    return _reply(f"Thanks, I've updated your number to {say(number)}.", "flow")
                if len(re.sub(r"\D", "", whole)) < 15:
                    st["phone_parts"] = whole
                    st["number_awaited"] = (awaited or 0) + 1
                    return _reply(f"{_spoken_phone(whole)}. Please continue.", "flow")
        if pending == "postcode" and not (mine or wrong) and _postcode_in(t, self.region, "postcode"):
            return None                                  # "02139-4307": the ZIP code we asked for, not a number half heard
        if digits >= 7 and about and (pending != "phone" or wrong):   # a number, but not all of it
            return ask("Sorry, I didn't catch the whole number.")
        if digits >= 3:
            return None
        if wrong and about:
            return ask("Sorry about that. What's the right number?")
        if awaited and awaited < 3 and not in_flow and not _QUESTION.search(t) and not understand.goodbye(t) \
                and len(t.split()) <= 12:
            return ask("Sure, go ahead. What's your number?")   # "the one I gave you", "ok here it is": still waiting for it
        if _READ_BACK.search(t) and (mine or re.search(r"\b(number|phone|mobile)\b", t, re.I)) and \
                (mine or re.search(rf"\byou\b.{{0,12}}\b{_SAID}\b", t, re.I)):
            if have:
                st["read_back"] = "phone"
                return _reply(f"I've got {say(lead['phone'])}. Is that right?", "flow")
            return ask("I don't have your number yet. What's the best number to reach you on?") if in_flow else \
                _reply("I don't have your number yet. Would you like to give it to me so the team can call you back?", "flow")
        if mine and in_flow:
            if have and pending != "phone":              # "I told you my number": say what we have, so they can fix it
                st["read_back"] = "phone"
                return _reply(f"I've got your number as {say(lead['phone'])}. Is that right?", "flow")
            return ask("Sure, go ahead. What's your number?")
        return None

    def wrap_up(self):
        """'Thanks, bye' in the middle of taking details: pass on what we have if we can reach them, else just say goodbye."""
        st, lead = self.state, self.state.get("lead") or {}
        reach = lambda k: lead.get(k) not in (None, "not given", "not sure")
        bye = pack.tone_line(self.tenant, "goodbye")
        end = [{"type": "end"}] if self.kind == "voice" else []
        if reach("phone") or reach("email"):
            if st.get("asked_for"):
                lead.setdefault("preferred_time", f"{st['asked_for']} (asked for; not booked)")
            r = self.finish_lead("", "flow", None)
            r["text"] = f"{r['text']} {bye}"
            r["actions"] = r["actions"] + end
            return r
        st.update(flow=None, pending=None)
        phone = self.fields.get("phone")
        return _reply("No problem. If you need us, " + (f"call {phone} or " if phone else "") + f"just message here any time. {bye}",
                      "greeting", actions=end)

    def volunteered(self):
        """Details given out of the blue: after a lead is saved, add them to it; otherwise a phone number
        on its own means 'please call me', so start taking details with it."""
        st = self.state
        if _QUESTION.search(self.text):
            return None
        got = _details_in(self.text, self.region, self.own)
        done = st.get("done_lead")
        if done and got:
            new = {k: v for k, v in got.items() if done["fields"].get(k) != v}
            if not new:
                return _reply("Thanks, I've already got that. Is there anything else I can help with?", "flow")
            done["fields"].update(new)
            if not self.dry:
                db.leads.update_one({"_id": done["id"], "tenant_id": self.tenant["_id"]},
                                    {"$set": {f"fields.{k}": v for k, v in new.items()}})
            what = " and ".join(_FIELD_WORDS.get(k, k) for k in new)
            return _reply(f"Thanks, I've added your {what} to your details for the team.", "flow")
        if (got.get("phone") or got.get("email")) and not st.get("flow"):      # "my email is sam@example.com, send me the details"
            st.setdefault("lead", {}).update(got)
            if got.get("email") and not got.get("phone") and _BY_EMAIL.search(self.text):
                st["lead"]["phone"] = "not given"           # "email is better": the number isn't asked for
            intent = st.get("intent") if st.get("intent") in pack.LEAD_INTENTS else None
            rest = _besides(self.text, self.region)     # what they said besides the details: "I need an estimate, I'm Fatima"
            said = len(rest.split()) >= 3
            if not intent and said:
                from app.services.brain.layers.questions import classify
                found = classify(rest, embed.embed_one(rest))[0]
                intent = found if found in pack.LEAD_INTENTS else None
            if not intent and "job" not in st["lead"]:   # a number on its own: the flow asks what it's about
                st["lead"]["job"], st["job_vague"] = (f"callback request: {rest[:160]}" if said else "callback request"), not said
            return (self.ring_back if said and _RING.search(rest) else self.start_flow)(intent or "human", "Thanks.")
        return None

    def flow_turn(self):
        st = self.state
        piece = self.phone_piece()                     # a number said a few digits at a time, on a call
        if piece:
            return piece
        if understand.goodbye(self.text) or _LEAVING.search(self.text):
            return self.wrap_up()
        if PUT_ME.search(self.text) and not _QUESTION.search(self.text):     # asked for again while we take their details
            if self.kind == "voice" or st.get("intent") != "human":
                return self.human()
            pending = st.get("pending")
            return _reply("I've let the team know, and someone will join you here as soon as they're free. "
                          f"{self.question(pending)}" if pending else handover.WAITING_LINE, "flow")
        if st.pop("await_q", None):                    # they said "I have a question"; this is it
            return self.side_question()
        if st.get("kind") != "emergency" and not self.general and _emergency_in(self.text):     # before "stop" / "cancel" wording
            st.update(kind="emergency", intent="emergency", retries=0)
            st["lead"]["urgency"] = "emergency"
            st["lead"]["job"] = f"{pack.JOB_LABELS['emergency']}: {self.text[:160]}"
            safety = next((t["reply"] for t in pack.INPUT_TRAPS if t["intent"] == "emergency"), "")
            line = " ".join(x for x in guard.split_sentences(self.fill(safety)) if not x.endswith("?")) if safety else \
                "I'm sorry to hear that. I'll make this urgent for the team."
            return self.next_question(line, path="safety")
        # A caller can change their mind while we are collecting a callback number. Do not route a
        # clear live-person/transfer request through the pending-detail question handler, which can
        # otherwise answer with the generic "I didn't catch that" fallback.
        if st.get("intent") != "human" and _ASKS_PERSON.search(self.text):
            return self.human()
        stop = _STOP_ASKING.search(self.text)
        if stop:                                       # "stop asking me for my name": that detail is declined
            field = (stop.group("f1") or stop.group("f2")).lower()
            key = {"number": "phone", "phone": "phone", "phone number": "phone", "zip": "postcode", "zip code": "postcode"}.get(field, field)
            if key in _REFUSABLE:
                st["lead"][key] = "not given"
                st.setdefault("pressed", []).append(key)
        if _WANT_HUMAN.search(self.text) and _WANT_WORD.search(self.text) and st.get("intent") != "human":
            return self.human()                        # "…I want a manager": the request survives refusing a detail
        if stop:
            pending = st.get("pending")
            return self.declined(pending) if pending and pending == key else self.next_question("No problem.")
        if _CANCEL.search(self.text) and len(self.text) < 160 and not _CANCEL_TERMS.search(self.text):
            st.update(flow=None, pending=None, offer=None, lead={}, no_offer=True)   # nothing was passed on: drop what we took
            return _reply("No problem, I've cancelled that and won't pass anything on. Is there anything else I can help with?", "flow")
        if _GREETING_ONLY.match(self.text) and st.get("pending"):
            return _reply(f"Hi again. {self.question(st['pending'])}", "flow")
        trapped = self.trap_in_flow()
        if trapped:
            return trapped
        renamed = _renamed(self.text, st["lead"])       # "my name is José García" when we'd already noted a name
        if renamed:
            pending = st.get("pending")
            return _reply(f"Thanks, I've updated your name. {self.question(pending)}" if pending else "Thanks, I've updated your name.", "flow")
        pending = st.get("pending")
        if pending in ("name", "phone", "postcode", "email") and _YES.match(self.text) and len(self.text) < 20 \
                and not understand.looks_like_name(self.text):   # "sure" to "can I take your name?" means go ahead
            if pending == "phone" and st.get("phone_parts"):
                return _reply(
                    f"I've got {_spoken_phone(st['phone_parts'])} so far, which seems a bit short. "
                    "Please share the full number again, or continue with the rest.",
                    "flow",
                )
            ask = {"name": "What's your name?", "phone": "What's the best number to reach you on?",
                   "postcode": f"What's the {self.v('postcode')}?", "email": "What's your email address?"}[pending]
            st["yes_n"] = st.get("yes_n", 0) + 1
            if st["yes_n"] > 1:                         # a second "yes" means they didn't hear what we need
                why = {"name": "I just need your name so the team knows who to ask for.",
                       "phone": "I just need a number so the team can reach you.",
                       "postcode": f"I just need the {self.v('postcode')} so the team knows where the job is.",
                       "email": "I just need an email address to send the details to."}[pending]
                return _reply(f"{why} {ask}", "flow")
            return _reply(f"Great. {ask}", "flow")
        if pending and _REPEAT.match(self.text):   # "sorry?" / "what?": they didn't catch the question
            return _reply(f"No problem. {self.question(pending)}", "flow")
        if pending and (understand.filler_only(self.text) or understand.gibberish(self.text)):
            return _reply(f"Sorry, I didn't catch that. {self.question(pending)}", "flow")   # "Like…": not an answer
        if pending == "phone" and not re.search(r"\d", self.text) and _PHONE_LEAD_IN.match(self.text):
            return _reply("Please go ahead, I'm listening." if self.kind == "voice" else "Please go ahead.", "flow")
        said = bool(pending) and "?" not in self.text      # an answer worded like a question: never asked back at us
        unsure = said and bool(_UNSURE.match(self.text))    # "do not know", "who knows", "can't remember"
        timed = pending == "preferred_time" and bool(_TIME_WORD.search(self.text)) and not _ABOUT_US.search(self.text)
        loose = said and pending in ("preferred_time", "urgency") and bool(_WHENEVER.match(self.text))   # "when you can"
        # "Will Smith", "Can Yilmaz": a name that starts like a question (twice in small letters and it's taken)
        a_name = said and pending == "name" and bool(understand.looks_like_name(self.text, strict=False))
        named = _REFUSED_FIELD.search(self.text)
        correcting = _WRONG.search(self.text) or _details_in(self.text, self.region, self.own)
        if named and _REFUSE.search(self.text) and not correcting:   # "I'd rather not share my name" while we're on the number
            key = {"number": "phone", "mobile": "phone", "phone": "phone"}.get(named.group(1).lower(), named.group(1).lower())
            if key in _REFUSABLE and key != pending:
                st["lead"][key] = "not given"
                st.setdefault("pressed", []).append(key)
                return _reply(f"No problem, you don't have to.{' ' + self.question(pending) if pending else ''}", "flow")
        if pending in _REFUSABLE and _REFUSE.search(self.text) and not correcting:
            return self.declined(pending)
        if pending in _WHY_NEEDED and _WHY.search(self.text):   # "why do you need my number?"
            skip = "" if self.required(pending) or pending not in ("heard_from",) else " You can skip it."
            return _reply(f"{_WHY_NEEDED[pending]}{skip} {self.question(pending)}", "flow")
        if pending == "preferred_time" and not st.get("slots") and _NO.match(self.text) and not _TIME_WORD.search(self.text):
            st["lead"]["preferred_time"] = "any time"        # "no" to "when's a good time?"
            return self.next_question("Thanks.")
        if pending == "preferred_time" and st.get("slots"):
            r = self.slot_turn()  # before the question check: "Can we do Tuesday?" is an answer here
            if r:
                return r
        if pending and pending != "job" and not pending.startswith(questions.CUSTOM_PREFIX) and _ASKS_US.match(self.text):
            return self.side_question()                    # "tell me a joke", "give me your number": not an answer
        if (_QUESTION.search(self.text) and pending not in ("job",) and not (unsure or timed or loose or a_name)
                and not _JUST_AGREES.match(self.text)):
            if st.get("kind") != "emergency":
                return self.side_question()
            hit = bank.match(self.tenant["_id"], self.text, self.vec)
            if hit and self.fits_service(hit[0]):
                if not self.dry:
                    bank.record_hit(hit[0]["_id"])
                return self.next_question(hit[0]["answer"], answer_id=hit[0]["_id"], path="bank")
        fixed = _correction(self.text, st["lead"], self.region, self.own)   # "actually my number is …": replace what they gave
        if fixed:
            label = {"phone": "number", "email": "email", "postcode": self.v("postcode")}[fixed]
            return _reply(f"Thanks, I've updated your {label}. {self.question(pending)}" if pending else
                          f"Thanks, I've updated your {label}.", "flow")
        got = _extract_all(self.text, st["lead"], self.region, self.own, asked=pending)
        emailed = pending == "phone" and "email" in got and "phone" not in got and "phone" not in st["lead"]
        if emailed:
            # asked for a number, they gave an email address: that's how they want to be reached. Not asked again
            st["lead"]["phone"] = "not given"
            got.add("phone")
        if pending and pending not in got:
            # what they said besides the details we just took: "April, (0113) 496 0123, YO1 7HH" still answers the
            # name, "12 Oak Road, LS1 4AB" the address. Only other details ("my number is…")? Then it's asked again.
            answer = _besides(self.text, self.region) if got else self.text
            ok = None                                      # None: nothing here for this question
            if not got or (re.search(r"\w", answer) and pending not in ("phone", "email", "postcode")):
                ok, err = _take_pending(pending, answer, st, self.region)
                if not ok and got:
                    ok = None                              # they gave us something, so it isn't a failed try
            if ok is False:
                # "Perfect." / "Yes." / "Positive?" to "what's your name?" is neither an answer nor a question:
                # it's asked again, and the local AI isn't consulted (it read these as questions and the call
                # wandered off to a greeting)
                kind, value = (None, None) if _JUST_AGREES.match(self.text) else self.interpret(pending)
                if kind is None and _says_something_else(pending, self.text):
                    return self.side_question()        # not an answer at all ("my neighbour says…"): deal with it
                if kind == "refuse" and pending in _REFUSABLE:
                    return self.declined(pending)
                if kind == "question":
                    return self.side_question()
                if kind == "answer":
                    ok, err = _take_pending(pending, value, st, self.region)
                    if not ok and pending in ("phone", "postcode", "email"):
                        got |= {k for k in _extract_all(value, st["lead"], self.region, self.own, asked=pending)}
                        ok = pending in got
            if ok is False:
                st["retries"] = st.get("retries", 0) + 1
                if pending == "name" and _MAYBE_NAME.fullmatch(self.text.strip()):
                    st["name_said"] = self.text.strip()          # not a name we know, but it may well be theirs
                if st["retries"] <= 1:
                    return _reply(f"{err} {self.question(pending)}", "flow")
                # move on. A contact detail that didn't check out is never stored as if it were one (the team would
                # call a sentence): it's kept, labelled, as the customer said it
                kept = pending in ("phone", "email", "postcode") and _could_be(pending, self.text)
                if kept:
                    st["lead"][f"{pending}_as_given"] = self.text[:80]   # never a sentence that isn't one ("Leaking roof")
                st["lead"][pending] = st["name_said"] if pending == "name" and st.get("name_said") else \
                    "not sure" if pending in ("name", "phone", "email", "postcode") else \
                    "not given" if pending == "job" and _JUST_YES.fullmatch(self.text.strip().rstrip(".!")) else self.text[:80]
                if pending == "phone" and "email" not in st["lead"]:
                    # a number that didn't check out twice: the team still needs a way to reach them, so an email
                    # address is asked for once instead of ending with nothing to call or write to
                    st["pending"], st["retries"] = "email", 0
                    lead_in = "I couldn't check that number, so I've noted it as you gave it." if kept else \
                        "No problem, we'll leave the number."
                    return _reply(f"{lead_in} {self.question('email')}", "flow")
            if ok is not None:
                got.add(pending)
        if pending in got and st["lead"].get(pending) == "not sure" and pending not in _NOT_SURE_OK and self.required(pending) \
                and pending not in st.setdefault("pressed", []):
            st["pressed"].append(pending)                  # required: say why and ask once more, then accept it
            del st["lead"][pending]
            return _reply(f"{self.why_needed(pending)} {self.question(pending)}", "flow")
        if got and "name" not in got and pending == "name" and st.get("name_said"):
            st["lead"]["name"] = st["name_said"]         # asked twice, and they moved on: what they said is their name
        st["retries"] = 0
        prefix = ""
        if "phone" in got and self.kind == "voice" and st["lead"].get("phone") not in (None, "not given", "not sure"):
            prefix = f"Thanks, I've got {_spoken_phone(st['lead']['phone'])}."
            st["read_back"] = "phone"
        elif "phone" in got and str(st["lead"].get("phone") or "").startswith("+") and "+" not in self.text \
                and not re.search(r"(?<!\d)00\d", self.text):
            prefix = f"Thanks, I've noted that as {st['lead']['phone']}."   # the country code is ours: said, so a wrong one gets corrected
        elif emailed:
            prefix = "Thanks, I've got your email."
        elif "email" in got and "@" not in self.text:      # said out loud ("dan at example dot com"): say what we took it as
            prefix = f"Thanks, I've got {st['lead']['email']}."
        elif got:
            prefix = "Thanks."
        return self.next_question(prefix)

    def phone_piece(self):
        """On a call, people read their number out a few digits at a time and pause. Each piece is kept and said back
        ("plus 9 2 3 0 4. Go on.") until the pieces make a whole number; it is never judged "not a full number" piece
        by piece, and the next question isn't asked until the number is done. A number that never checks out is kept
        as it was given, and an email is asked for instead. -> reply, or None (not a piece: the usual handling)."""
        st = self.state
        if self.kind != "voice" or st.get("pending") != "phone" or "?" in self.text:
            return None
        lead, parts = st["lead"], st.get("phone_parts") or ""
        piece = understand.heard_digits(self.text)
        finished = bool(parts) and bool(_THATS_IT.search(self.text)) and not piece
        if not piece and not finished:
            return None
        if piece and not parts:
            matched = _details_in(self.text, self.region, self.own).get("phone")
            if matched:
                piece_digits = re.sub(r"\D", "", piece)
                matched_digits = re.sub(r"\D", "", matched)
                # Only treat as a whole number when heard_digits didn't catch extra leading/country digits
                # (e.g. "plus one three of 4323231324" has 13 digits while _details_in matches the trailing 10).
                if len(piece_digits) <= len(matched_digits) and not (piece.startswith("+") and not matched.startswith("+")):
                    return None                        # a whole number in one go: the flow takes it and reads it back
        if piece and piece.startswith("+"):
            parts = ""                                 # "plus nine two…": starting again from the top
        elif parts and piece and _caller_phone(piece, self.region) and not _caller_phone(parts + piece, self.region):
            parts = ""                                 # "2 0 2 5 5…", then the whole number in one go: started again
        elif parts.startswith("+") and piece and len(re.sub(r"\D", "", parts)) >= 8 and len(piece) >= 4:
            cc = "1" if parts.startswith("+1") else parts[1:3]
            if piece.startswith(cc):                   # "9 2 3 0 4" after "+92..." already failed: restarting without "plus"
                parts = "+"
        whole = parts + (piece or "")
        number = _caller_phone(whole, self.region)
        if number:
            for k in ("phone_parts", "phone_pieces"):
                st.pop(k, None)
            lead["phone"], lead["phone_e164"] = number, phone_e164(number, self.region)
            lead.pop("phone_as_given", None)
            st["retries"], st["read_back"] = 0, "phone"
            return self.next_question(f"Thanks, I've got {_spoken_phone(number)}.")
        n = st.get("phone_pieces", 0) + 1
        digits = re.sub(r"\D", "", whole)
        too_long_nanp = whole.startswith("+1") and len(digits) > 11
        if finished or too_long_nanp or len(digits) >= 15 or n > 4:
            for k in ("phone_parts", "phone_pieces"):
                st.pop(k, None)
            lead["phone"], lead["phone_as_given"] = "not sure", whole[:80]
            if too_long_nanp:
                said = f"I have {_spoken_phone(whole)}, which looks too long for a plus 1 number, so I've noted it as you gave it."
            else:
                said = f"I have {_spoken_phone(whole)}, but I couldn't check that as a full number, so I've noted it as you gave it."
            if "email" in lead:
                return self.next_question(said)
            st["pending"], st["retries"] = "email", 0
            return _reply(f"{said} {self.question('email')}", "flow")
        st["phone_parts"], st["phone_pieces"], st["retries"] = whole, n, 0
        return _reply(f"{_spoken_phone(whole)}. Please continue.", "flow")

    def declined(self, key):
        """They'd rather not give this detail. Respect it: skip optional ones; for a way to contact them,
        explain briefly and offer email once; if they'd rather not give any, stop asking."""
        st, lead = self.state, self.state["lead"]
        st["retries"] = 0
        if key in ("phone", "email"):
            lead[key] = "not given"
            if key == "phone" and "email" not in lead:
                st["pending"] = "email"
                return _reply("No problem. The team needs a way to get back to you, though. "
                              + self.question("email"), "flow")
            if any(lead.get(k) not in (None, "not given", "not sure") for k in ("phone", "email")):
                return self.next_question("No problem, email is fine." if key == "phone" else "No problem, I have your number.")
            st.update(flow=None, pending=None)
            st["lead"] = {k: v for k, v in lead.items() if k in _KEPT_AFTER}   # nothing was passed on: the job isn't kept
            phone = self.fields.get("phone")
            return _reply("That's fine, I won't take any details. If you'd like the team to help, "
                          + (f"you can call them on {phone}, or " if phone else "")
                          + "just tell me here whenever you're ready. Is there anything else I can help with?", "flow")
        if self.required(key) and key not in st.setdefault("pressed", []):
            st["pressed"].append(key)
            return _reply(f"{self.why_needed(key)} {self.question(key)}", "flow")
        if not (key == "job" and st.pop("job_vague", None) and lead.get("job")):   # what they asked for stands as the job
            lead[key] = "not given"
        return self.next_question("No problem.")

    def required(self, key):
        """Must we press for this one? Lead details follow the business's settings (app/questions.py)."""
        return (self.state.get("kind") or "lead") == "lead" and questions.is_required(self.tenant, key, self.kind == "voice")

    def why_needed(self, key):
        return _WHY_NEEDED.get(key) or "The team will need that to help you properly."

    def interpret(self, key):
        """Ask the local AI what an unclear reply means. -> ("answer", text) | ("refuse"|"question", None) | (None, None).
        Only used when the rules couldn't read the reply. The answer must be copied from what the customer typed,
        so the AI can't invent a detail."""
        if not llm.available():
            return None, None
        try:
            out = llm.chat([
                {"role": "system", "content": "You help a receptionist understand a customer's reply to one question. "
                 "Reply with one line only: ANSWER: <the answer, copied exactly from the reply> or REFUSE (they don't "
                 "want to give it) or QUESTION (they're asking something) or UNCLEAR."},
                {"role": "user", "content": f"Question: {self.question(key)}\nReply: {self.text[:300]}"}],
                max_tokens=24, temperature=0, timeout=3)
        except llm.LLMUnavailable:
            return None, None
        out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip().splitlines()[0] if out.strip() else ""
        m = re.match(r"(?i)answer\s*:\s*(.+)", out)
        if m:
            value = m.group(1).strip().strip('"\'.')
            return ("answer", value) if value and value.lower() in self.text.lower() else (None, None)
        if re.match(r"(?i)refuse", out):
            return "refuse", None
        if re.match(r"(?i)question", out):
            return "question", None
        return None, None

    def side_question(self):
        """A question in the middle of taking details: answer it like a person would, then carry straight on
        with the question we were asking ("...We cover Leeds. And what's your name?"). If the question itself
        changed the conversation (an emergency, asking for a person, a new flow) that wins instead."""
        self.side = True                 # for layers.layer_for: answered as a question, not a detail
        st = self.state
        saved = {k: st.get(k) for k in ("flow", "pending", "intent", "kind")}
        st.update(flow=None, pending=None, offer=None, _side_of=saved)
        try:
            r = self.run()
        finally:
            st.pop("_side_of", None)
        if r.pop("same_flow", None):
            return r
        if st.get("flow") is not None or r.get("path") in ("handover", "safety", "privacy") or _ended(r):
            return r                                   # the side question took over
        st.update(saved, offer=None)
        if saved["pending"] and r.get("path") == "fallback" and self.kind == "voice" and len(self.text.split()) <= 5:
            # a few words we couldn't place while taking details on a call ("How that do you"): misheard, not a
            # question for the team
            st["fallbacks"] = 0
            r["text"] = f"Sorry, I didn't catch that. {self.question(saved['pending'])}"
            return r
        if saved["pending"]:
            text = _without_offer(r["text"])
            text = re.sub(r"\s*Is there anything else I can help with\?$", "", text)   # we're carrying on, not wrapping up
            text = re.sub(r"(?<=[.!])\s+[^.!?]*\?$", "", text)   # one question at a time: theirs gives way to ours
            r["text"] = f"{text} {self.question(saved['pending'])}".strip()
        return r

    def question(self, key):
        if key.startswith(questions.CUSTOM_PREFIX):          # the business's own question (app/questions.py)
            return questions.custom_text(self.tenant, key) or "Is there anything else the team should know?"
        spec = next(q for q in pack.QUALIFY_FIELDS if q["key"] == key)
        if key == "job" and self.state.get("kind") == "message":
            return "And what would you like me to pass on?"
        if self.general and key in questions.GENERAL_TEXT:
            return questions.GENERAL_TEXT[key]
        text = spec.get(self.region) or spec["uk"]
        if key == "property_type" and understand.excluded_in("commercial", self.fields.get("services_not_offered")):
            text = re.sub(r",? or commercial\?$", "?", re.sub(r", (\w+)(,? or commercial\?)$", r" or \1\2", text))
        return text

    def next_question(self, prefix="", path="flow", answer_id=None):
        st = self.state
        if (st.get("kind") or "lead") == "lead":   # the platform's rules + this business's choices (app/questions.py)
            needed = [k for k, _ in questions.lead_questions(self.tenant, voice=self.kind == "voice")]
        else:                                      # emergencies and messages keep their short fixed sets
            needed = pack.QUALIFY_SETS[st["kind"]]
        if st.get("job_vague") and ("job" in st["asked"] or "job" not in needed):
            st.pop("job_vague")                          # asked once (or not a question this business asks): the label stands
        for key in needed:
            if key not in st["lead"] or (key == "job" and st.get("job_vague")):
                if st.get("pending") != key:
                    st.pop("yes_n", None)
                st["pending"] = key
                if key not in st["asked"]:
                    st["asked"].append(key)
                if key == "preferred_time" and st.get("kind") == "lead" and booking.enabled(self.tenant) \
                        and not st.get("no_slots") and not st.get("ring_back"):
                    asked = None if st.get("asked_time_done") else self.earlier_time()
                    st["asked_time_done"] = True   # what they asked for earlier is tried once, then the usual offer
                    r = (self.asked_time(asked, prefix, path, answer_id, confirm=True) if asked else None) or \
                        self.offer_slots(prefix, path, answer_id)
                    if r:
                        return r
                return _reply(f"{prefix} {self.question(key)}".strip(), path, answer_id=answer_id)
        return self.finish_lead(prefix, path, answer_id)

    # -- appointment booking (app/booking.py) --
    def offer_slots(self, prefix="", path="flow", answer_id=None, after=None, on=None, part=None, keep=False):
        """Offer the next free times (only on the day `on` / in the `part` of the day the caller asked for, when
        given). -> reply, or None when nothing is free (with keep=True a caller's narrower ask that finds nothing
        leaves the booking open, so the usual offer can follow)."""
        slots = booking.free_slots(self.tenant, self.fields, after=after, on=on, part=part)
        if not slots:
            if not keep:
                self.state["no_slots"] = True
                self.state.pop("slots", None)
            return None
        self.state["slots"] = [s.isoformat() for s in slots]
        title = booking.settings(self.tenant)["title"].lower()
        return _reply(f"{prefix} I can book {_a_title(title)} for you {booking.say_times(self.tenant, slots)}. "
                      f"{'Does that suit you' if len(slots) == 1 else 'Which suits you best'}?".strip(),
                      path, answer_id=answer_id)

    def earlier_time(self):
        """A day or time the caller asked to be booked for before we got to booking ("can you book me in for Thursday
        at 2pm?" as their first words). Only a message that asks for a visit counts, so "it started leaking on
        Tuesday" is never taken as a time they want. -> booking.requested(...) or None."""
        said = [m.get("text") or "" for m in self.conv.get("messages") or [] if m.get("role") == "user"] + [self.text]
        for text in reversed(said):
            if _WANTS_VISIT.search(text):
                asked = booking.requested(self.tenant, text)
                if asked:
                    return asked
        return None

    def asked_time(self, asked, prefix="", path="flow", answer_id=None, confirm=False):
        """The caller named their own day or time: book that exact time when it's free, or offer the free times on
        that day (or in that part of the day), or the nearest ones after it. confirm: they asked a while ago (before
        the details), so a free time is checked with them before it's booked. -> reply, or None (nothing fits)."""
        title = booking.settings(self.tenant)["title"].lower()
        lead_in = f"{prefix} " if prefix else ""
        if asked.get("start"):
            start = asked["start"]
            when = booking.label(self.tenant, start)
            if booking.is_free(self.tenant, start, self.fields):
                if confirm:
                    self.state["slots"] = [start.isoformat()]
                    return _reply(f"{lead_in}You asked for {booking.say_times(self.tenant, [start]).removeprefix('on ')}, and that's free. Shall I book it for you?",
                                  path, answer_id=answer_id)
                return self.book_slot(start, prefix)
            sorry = f"{lead_in}Sorry, {when} isn't available."
            return self.offer_slots(sorry, path, answer_id, on=asked["day"], keep=True) or \
                self.offer_slots(sorry, path, answer_id, after=start, keep=True)
        if asked.get("day"):
            day = asked["day"]
            r = self.offer_slots(prefix, path, answer_id, on=day, part=asked.get("part"), keep=True)
            if r:
                return r
            name = booking.label(self.tenant, datetime.combine(day, datetime.min.time(), booking.tenant_tz(self.tenant)))
            sorry = f"{lead_in}Sorry, I've nothing free for {_a_title(title)} on {name.split(' at ')[0]}."
            return self.offer_slots(sorry, path, answer_id, after=datetime.combine(
                day + timedelta(days=1), datetime.min.time(), booking.tenant_tz(self.tenant)), keep=True)
        if asked.get("minute") is not None:   # a time on no particular day: the first day it's free
            tz = booking.tenant_tz(self.tenant)
            today = datetime.now(tz).date()
            for d in range(booking.settings(self.tenant)["days_ahead"] + 1):
                start = datetime.combine(today + timedelta(days=d), datetime.min.time(), tz) + \
                    timedelta(minutes=asked["minute"])
                if booking.is_free(self.tenant, start, self.fields):
                    self.state["slots"] = [start.isoformat()]
                    return _reply(f"{lead_in}I can book {_a_title(title)} for you {booking.say_times(self.tenant, [start])}. "
                                  "Does that suit you?", path, answer_id=answer_id)
            return None
        if asked.get("part"):
            return self.offer_slots(prefix, path, answer_id, part=asked["part"], keep=True)
        return None

    def book_slot(self, start, prefix=""):
        """Book this time (the booking also goes into the connected Google calendars: booking.book) and carry on."""
        st, lead = self.state, self.state["lead"]
        when = booking.label(self.tenant, start)
        lead_in = f"{prefix} " if prefix else ""
        if not self.dry:
            b = booking.book(self.tenant, start, lead, conversation_id=self.conv["_id"], channel=self.channel)
            if not b:     # taken meanwhile, or the calendar can't be checked: never say it's booked
                r = self.offer_slots(f"{lead_in}Sorry, I can't book that time after all.", after=start)
                if r:
                    return r
                st.pop("slots", None)
                st["no_slots"] = True
                lead["preferred_time"] = f"{when} (asked for; not booked)"
                return self.next_question(f"{lead_in}Sorry, I can't confirm a time right now, so the team will call "
                                          "you to arrange it.")
            st["booking_id"] = b["_id"]
        st.pop("slots", None)
        st["retries"] = 0
        lead["preferred_time"] = lead["appointment"] = when
        said = booking.say_times(self.tenant, [start]).removeprefix("on ")
        return self.next_question(f"{lead_in}Great, I've booked you in for {said}.")

    def slot_turn(self):
        """The visitor answered the slot offer: book it, offer other times, or move on."""
        st, lead = self.state, self.state["lead"]
        slots = [datetime.fromisoformat(s) for s in st["slots"]]
        choice = booking.pick(self.tenant, self.text, slots)
        if not isinstance(choice, int):
            asked = booking.requested(self.tenant, self.text)   # "can you do Friday at 11?": their own time
            if asked:
                st["asked_for"] = self.text.strip()[:80]     # kept for the team if they leave before choosing
                r = self.asked_time(asked)
                if r:
                    return r
        if choice == "none" or _NO.search(self.text):
            st["slot_rounds"] = st.get("slot_rounds", 0) + 1
            if st["slot_rounds"] < 3:
                length = timedelta(minutes=booking.settings(self.tenant)["slot_minutes"])
                r = self.offer_slots("No problem.", after=slots[-1] + length)
                if r:
                    return r
            st.pop("slots", None)
            st["no_slots"] = True
            lead["preferred_time"] = f"wants another time ({self.text[:80]})"
            return self.next_question("No problem, the team will call you to find a time that suits.")
        if choice is None:
            times = booking.say_times(self.tenant, slots).removeprefix("on ")
            got = {k: v for k, v in _details_in(self.text, self.region, self.own).items() if v and lead.get(k) != v}
            if got:                                      # an email or a number instead of a time: kept, then asked again
                lead.update(got)
                return _reply(f"Thanks, I've noted that. Which time suits you: {times}?", "flow")
            st["retries"] = st.get("retries", 0) + 1
            if st["retries"] <= 1:
                return _reply(f"Sorry, which of these suits you: {times}?", "flow")
            st.pop("slots", None)
            st["no_slots"], st["retries"] = True, 0
            lead["preferred_time"] = self.text[:120]
            return self.next_question("Thanks, I'll pass that on.")
        return self.book_slot(slots[choice])
