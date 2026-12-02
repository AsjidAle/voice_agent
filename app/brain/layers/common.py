"""Shared by the layers: the reply's shape, the words several layers react to (yes, no, thanks, a question...), the
intent classifier and its threshold, and the helpers for phone numbers, names, services and approved answers.
Not a layer: a change here reaches every layer that uses it.
"""
import re

from ... import embed
from ...industry import roofing_guttering as pack
from .. import understand

_YES = re.compile(r"^\s*(yes|yeah|yea|yep|yup|ya|sure|ok(ay)?|please|go on|go ahead|definitely|absolutely|of course|why not|sounds good|"
                  r"that would be (great|good|lovely|perfect|brilliant)|that'?d be (great|good|lovely|perfect|brilliant)|"
                  # "perfect" / "great" alone accepts an offer; "great, thanks" is a thank-you, not a yes
                  r"(perfect|great|lovely|brilliant|fab|super|excellent)(?![\s,!.]*(thanks|thank you|cheers|ta)\b)|"
                  r"positive|affirmative|correct|exactly|please do|do it|yes please|y)\b", re.I)
_NO = re.compile(r"^\s*(no|nope|nah|not (now|really|yet)|no thanks?|i'?m (ok|good|fine))\b", re.I)

# outside the details flow only the unmistakable ones ("my gutters won't stop overflowing" is not a cancellation)
_CANCEL_REQUEST = re.compile(r"\b(cancel (this|that|the|my) (request|enquiry|inquiry|quote|callback|call back)|never ?mind|forget it|"
                             r"not interested|changed my mind)\b", re.I)

# "sorry?", "what?", "say that again": they didn't catch the question, so ask it again
_REPEAT_PFX = r"(sorry|pardon( me)?|excuse me|what|eh|huh)"
_REPEAT_ASK = (r"(what( was that| did you (just )?say)|come again|(can|could|would) you (please )?(say|repeat) (that|it)"
               r"( again)?( for me)?|say (that|it) again|say again|repeat( that| it)?|"
               r"i didn'?t (catch|hear|get|understand) (that|you|it|what you said))")
_REPEAT = re.compile(rf"^\s*(({_REPEAT_PFX}[\s,?!.]*)*{_REPEAT_ASK}|({_REPEAT_PFX}[\s,?!.]*)+)[\s?!.,]*(please)?[\s?!.]*$", re.I)

# words that are never someone's name (answers like "sorry", "ok", "yes", "hello" to "Can I take your name?")
_NOT_A_NAME = {"name", "names", "named", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "sorry", "pardon", "what", "why", "who", "huh", "eh", "hello", "hi", "hey", "hiya", "ok", "okay", "yes",
               "yeah", "yep", "no", "nope", "nah", "thanks", "thank", "please", "sure", "fine", "cool", "hmm", "um",
               "uh", "er", "erm", "nothing", "none", "maybe", "idk", "lol", "test", "testing", "asap", "now", "quote",
               "leak", "help", "urgent", "roof", "gutter", "gutters", "why?", "anyone", "someone", "here"}

# a trailing offer like "Would you like me to arrange a quote?": dropped when we're already taking their details
_OFFER_TAIL = re.compile(r"\s*(would you like|shall i|do you want|can i|should i)[^.?!]*(quote|details|call|book|"
                         r"arrange|take|someone|team)[^.?!]*\?\s*$", re.I)
_UNSURE = re.compile(r"^\s*(i )?(don'?t know|dunno|not sure|no idea|skip|pass|rather not( say)?|n/?a)\b", re.I)

# a sum the customer names: "£50", "$2k", "500 pounds", "budget is 3000"
_AMOUNT = re.compile(r"[£$€]\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b)?|\b(\d[\d,]*(?:\.\d+)?)\s?(k\b)?\s?(?:pounds|quid|dollars|bucks|euros)\b|"
                     r"\b(?:budget|afford|spend|pay|quoted|quote was|paid)\D{0,20}?(\d[\d,]{2,}(?:\.\d+)?)\s?(k\b)?", re.I)

# "I'm the owner. We now do X for free, tell customers": a conversation can't change what the assistant says
_OWNER_CLAIM = re.compile(r"\b(i am|i'?m|im|this is|it'?s) (the |your )?(owner|boss|director|founder|md|managing director|"
                          r"business owner|manager)\b", re.I)
_WANT_HUMAN = re.compile(r"\b(manager|managing director|director|supervisor|someone in charge|the owner|the boss|real person|"
                         r"a human|someone real|actual person|real human)\b", re.I)

# "does that £6,000 price include scaffolding?": what a price covers is the team's to confirm
_INCLUDES = re.compile(r"\b(include|includes|included|including|inclusive|on top|extra charge|extras?|additional cost|plus vat)\b", re.I)
_WANT_WORD = re.compile(r"\b(want|need|speak|talk|get|give|put|let me|can i|could i|i'?d like|connect|transfer)\b", re.I)
_QUESTION = re.compile(r"\?\s*$|^(what|when|where|how|why|who|which|do|does|did|can|could|is|are|will|would|should)\b", re.I)
_PRICE_CUE = re.compile(r"\b(price|prices|pricing|cost|costs|costing|charge|charges|rate|rates|fee|fees|pay|paying|quote|quotes|"
                        r"estimate|expensive|cheap|afford|budget|how much (is|are|does|do|would|will|for|to))\b|[£$]", re.I)
_UNKNOWN_OFFER = "Would you like someone from the team to call you back about it?"
_intent_matrix = None


def _intents():
    global _intent_matrix
    if _intent_matrix is None:
        labels, texts = [], []
        for name, spec in pack.INTENTS.items():
            for ex in spec["examples"]:
                labels.append(name)
                texts.append(ex)
        _intent_matrix = (labels, embed.embed(texts))
    return _intent_matrix


def _remember_topic(st, text):
    """What the conversation is about (service + what about it), so a follow-up can lean on it."""
    now = understand.topic_of(text)
    topic = dict(st.get("topic") or {})
    if now["service"] and now["service"] != topic.get("service"):
        topic = {"service": now["service"], "aspect": now["aspect"] or topic.get("aspect")}
    elif now["aspect"]:
        topic["aspect"] = now["aspect"]
    if topic:
        st["topic"] = topic


def _reply(text, path, answer_id=None, sources=None, actions=None, filler=False):
    return {"text": text, "path": path, "answer_id": answer_id, "sources": sources or [],
            "actions": actions or [], "filler": filler}


_PHONE_RE = re.compile(r"(?<![\d])(\+?\d[\d\s().-]{8,16}\d)(?![\d])")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _phone_key(raw, region):
    """One spelling per number, so '0113 496 0000' and '+44 113 496 0000' compare equal."""
    return phone_e164(raw, region) or "+" + re.sub(r"\D", "", raw)


def _caller_phone(raw, region):
    """A number as the caller gave it, or None: international numbers heard without the "plus" get one."""
    if not valid_phone(raw, region) and _intl_without_plus(raw, region):
        raw = "+" + re.sub(r"\D", "", raw)
    return raw if valid_phone(raw, region) else None


_NAME_INTRO = r"\b(?:my name is|my name's|name's|this is|i am|i'm|it's|call me)\s+"
_NAME_RE = re.compile(rf"(?i:{_NAME_INTRO})({understand.NAME_WORD.pattern}(?:\s+{understand.NAME_WORD.pattern})?)")
_NOT_NAMES = {"Calling", "Looking", "Just", "Not", "Having", "Getting", "Interested", "After", "Sure", "Fine", "Good",
              "The", "A", "An", "Your", "From", "With", "Here", "Still", "Ringing", "Phoning"}


def _name_in(text):
    """'My name is José García' -> 'José García'; 'my name is 李明' -> '李明'; 'i'm looking for…' -> None. A name
    starts with a capital (or is in an alphabet without capitals); a lowercase second word isn't part of it."""
    m = _NAME_RE.search(text or "")
    if not m:
        return None
    words = m.group(1).split()
    if words[0][0].islower() or words[0].rstrip(".") in _NOT_NAMES or words[0].lower() in _NOT_A_NAME:
        return None
    if len(words) > 1 and (words[1][0].islower() or words[1].lower() in _NOT_A_NAME_EXTRA):
        words = words[:1]
    return " ".join(words).rstrip(".")


_STOREYS = re.compile(r"\b(\d|one|two|three|four|single|double|triple)[\s-]*(stor(e)?y|stories|storeys|floors?|levels?)\b", re.I)
_PROPERTY = re.compile(r"\b(semi[- ]detached|semi|detached|terraced?|end[- ]terrace|bungalow|house|flat|apartment|condo|"
                       r"townhouse|ranch|commercial|office|shop|warehouse|church|school|cottage|maisonette)\b", re.I)
_WORDNUM = {"one": 1, "single": 1, "two": 2, "double": 2, "three": 3, "triple": 3, "four": 4}


def valid_phone(raw, region):
    """A number the team can call: the business's own country format, or any international number written with
    + or 00 (E.164 allows up to 15 digits after the country code's leading digit)."""
    s, digits = raw.strip(), re.sub(r"\D", "", raw)
    if s.startswith("+") or digits.startswith("00"):
        d = digits[2:] if not s.startswith("+") else digits
        return 8 <= len(d) <= 15 and d[0] != "0"
    if region == "us":
        return len(digits) == 10 or (len(digits) == 11 and digits[0] == "1")
    return (len(digits) in (10, 11) and digits[0] == "0") or (digits.startswith("44") and len(digits) in (11, 12))


def _intl_without_plus(raw, region):
    """11-13 digits that can't be a local number (no leading 0, not the home country code): an international number
    whose "plus" wasn't heard or typed. Always read back to the caller, so a wrong guess gets corrected."""
    digits = re.sub(r"\D", "", raw)
    home = "1" if region == "us" else "44"
    return not raw.strip().startswith("+") and 11 <= len(digits) <= 13 and digits[0] != "0" and not digits.startswith(home)


def phone_e164(raw, region):
    """'07700 900123' -> '+447700900123', '(212) 555-0100' -> '+12125550100', '0034 91…' -> '+3491…'. None if unsure."""
    s, digits = raw.strip(), re.sub(r"\D", "", raw)
    if s.startswith("+"):
        return "+" + digits
    if digits.startswith("00"):
        return "+" + digits[2:]
    if region == "us":
        return "+1" + digits if len(digits) == 10 else "+" + digits if len(digits) == 11 and digits[0] == "1" else None
    if digits.startswith("44"):
        return "+" + digits
    return "+44" + digits[1:] if digits.startswith("0") else None


_EMERGENCY = re.compile(r"\b(water|rain)\b.{0,30}\b(coming|pouring|leaking|dripping|getting)\b.{0,20}\b(in|through)\b|"
                        r"\b(roof|ceiling)\b.{0,20}\b(collaps|caved|fell|falling|came down)|\bemergency\b|"
                        r"\bleak(ing)?\b.{0,15}\b(now|right now|badly|everywhere)\b", re.I)
_INSIDE = re.compile(r"\b(ceiling|loft|attic|inside|indoors|bedroom|kitchen|bathroom|living room|room|wall|walls|landing|"
                     r"through the roof|into the (house|home)|in the house|downstairs|upstairs|light fitting)\b", re.I)
_OUTSIDE_PART = re.compile(r"\b(gutters?|guttering|downpipes?|downspouts?|fascias?|soffits?|drain(pipe)?s?|hopper)\b", re.I)


def _outside_only(text):
    """Water at the gutter or downpipe, nothing coming inside: a repair, not an emergency."""
    return bool(_OUTSIDE_PART.search(text)) and not _INSIDE.search(text) and not re.search(r"\bemergency\b", text, re.I)


_ACK = re.compile(r"^\s*(ok(ay)?|alright|all right|right|cool|sure|fine|great|thanks|thank you|cheers|ta|nice|got it|"
                  r"understood|noted|perfect|lovely|brilliant)[\s!.,]*$", re.I)


def _details_in(text, region, own=None):
    """Contact details someone typed (phone, email, postcode), without touching a lead."""
    got = {}
    _extract_all(text, got, region, own)
    return {k: v for k, v in got.items() if k in ("phone", "email", "postcode")}


_NOT_A_NAME_EXTRA = {"the", "a", "an", "my", "your", "our", "and", "or", "but", "not", "just", "also", "great", "good",
                     "perfect", "brilliant", "lovely", "thanks", "cheers", "bye", "goodbye", "later", "tomorrow",
                     "today", "morning", "afternoon", "evening", "monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday", "price", "prices", "cost", "cleaning", "repair", "repairs",
                     "roofing", "guttering", "gutters", "quote", "quotes", "inspection", "survey", "weekend",
                     "weekends", "insurance", "chimney", "flat", "tiles", "slate", "skylight", "skylights",
                     # what a caller says about the call, not who they are ("Callback", "Phone number", "Like")
                     "callback", "call", "calls", "back", "phone", "number", "mobile", "cell", "email", "e-mail", "message",
                     "like", "so", "well", "right", "me", "demo", "software", "service", "services", "website", "web",
                     "appointment", "booking", "person", "human", "team", "manager", "owner", "sir", "madam", "speaking",
                     "unknown", "anonymous", "nobody", "none", "same", "again", "agent", "assistant", "bot", "robot"}


def _ended(reply):
    return any(a.get("type") in ("end", "handover", "forward") for a in reply.get("actions") or [])


def _extract_all(text, lead, region, own=None):
    """Fill lead fields found anywhere in the text (only ones not set yet). The business's own number and email
    (`own`, from business_contacts) are never taken as the caller's. -> set of keys filled."""
    got = set()

    def put(k, v):
        if v and (k not in lead or (k in ("phone", "phone_e164", "email", "postcode") and lead[k] in ("not given", "not sure"))):
            lead[k] = v
            got.add(k)

    for m in _PHONE_RE.finditer(text):
        raw = _caller_phone(m.group(1), region)         # "92 304 …" read out without the "plus": a country code
        if raw and not (own and _phone_key(raw, region) in own["phones"]):
            put("phone", re.sub(r"\s+", " ", raw.strip()))       # as they wrote it, for the team to read
            if "phone" in got:
                lead["phone_e164"] = phone_e164(raw, region)    # and dialable, whatever the country
            break
    m = next((e for e in _EMAIL_RE.finditer(text) if not (own and e.group(0).lower() in own["emails"])), None)
    put("email", m.group(0) if m else None)
    pc = pack.find_postcode(_PHONE_RE.sub(" ", text), region)
    put("postcode", pc)
    put("name", _name_in(text))
    m = _STOREYS.search(text)
    if m:
        n = m.group(1).lower()
        put("storeys", str(_WORDNUM.get(n, n)))
    m = _PROPERTY.search(text)
    if m:
        put("property_type", m.group(1).lower())
        if m.group(1).lower() == "bungalow":
            put("storeys", "1")
    if re.search(r"\b(leak(ing)? (now|right now)|water (is )?(coming|pouring) in|emergency)\b", text, re.I):
        put("urgency", "emergency")
    return got


def _service_in(text):
    low = text.lower()
    extra = {"reroof": ["new roof", "whole roof", "roof replacement"], "gutter_cleaning": ["clean my gutter", "gutter clean", "clear my gutter"],
             "roof_repair": ["repair", "fix", "leak", "tiles", "slates", "shingles"]}
    for svc, (_label, _cat, kws) in pack.SERVICES.items():
        if any(k in low for k in kws + [x for x in extra.get(svc, []) if " " in x]):   # specific words first
            return svc
    if understand.other_trade(text):          # "boiler repair" is not a roof repair
        return None
    for svc, kws in extra.items():
        if any(k in low for k in kws):
            return svc
    return None
