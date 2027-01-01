"""Shared by the layers: the reply's shape, the words several layers react to (yes, no, thanks, a question...), the
intent classifier and its threshold, and the helpers for phone numbers, names, services and approved answers.
Not a layer: a change here reaches every layer that uses it.
"""
import contextvars
import re

from app.utils import embed
from app.models.industry import roofing_guttering as pack
from app.services.brain import understand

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

# words that are never someone's name: the lists and the rules are in understand.py (name_ok)
_NOT_A_NAME = understand.NOT_A_NAME

# a trailing offer like "Would you like me to arrange a quote?": dropped when we're already taking their details
_OFFER_TAIL = re.compile(r"\s*\b(would you like|shall i|do you want|can i|should i)\b[^.?!]*(quote|details|call|book|"
                         r"arrange|take|someone|team)[^.?!]*\?\s*$", re.I)


def _without_offer(text):
    """The reply without its closing offer ("… Would you like me to arrange a quote?"), still whole sentences:
    "The team can inspect it; would you like me to take your details?" -> "The team can inspect it."."""
    text = (text or "").rstrip()
    cut = _OFFER_TAIL.sub("", text).rstrip()
    if cut == text or not cut:
        return cut
    cut = re.sub(r"[\s;,:–—-]+(and|so|or|but)?$", "", cut).rstrip()
    return cut if not cut or cut[-1] in ".!?" else cut + "."
# "I don't know", "can't remember", "no idea, sorry": they haven't got the answer. What follows it may still be one
# ("not sure, there's a water stain on the ceiling"): wrap_up._take_pending keeps that part
_UNSURE = re.compile(r"^\s*(?:(?:um+|uh+|er+|oh|hmm+|sorry|honestly|well)[,\s]+)*(?:i'?m |i am |i |we |we'?re )?(?:really |honestly |just )?"
                     r"(don'?t know|do not know|dunno|idk|not (?:too |really |that |so |100% |entirely |quite )?sure|unsure|no idea|no clue|"
                     r"not a clue|haven'?t (?:got )?a clue|(?:can'?t|cannot|can not|couldn'?t|don'?t|do not) (?:really |quite )?"
                     r"(?:remember|recall|say|tell)(?: you)?|(?:forget|forgot|have forgotten|'ve forgotten)|who knows|hard to say|"
                     r"skip|pass|rather not(?: say)?|n/?a)\b", re.I)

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
# a question by how it ends or how it starts. Not a statement that only starts like one: "can't remember", "will do",
# "would rather not", "should be two", "does not matter", "could be a week" ("can't you come today" still asks)
_QUESTION = re.compile(r"\?\s*$|^(what|when|where|how|why|who|which)\b|"
                       r"^(do|does|did|can|could|is|are|will|would|should)\b(?!\W*$)"         # "Will" alone is a name
                       r"(?!['’]t\s+(?!you\b|i\b|we\b|they\b|he\b|she\b|it\b|u\b|some|any|the\b|your\b|my\b|this\b|that\b))"
                       r"(?!\s+(?:not|be|do|rather|never|probably)\b)", re.I)
_PRICE_CUE = re.compile(r"\b(price|prices|pricing|cost|costs|costing|charge|charges|rate|rates|fee|fees|pay|paying|quote|quotes|"
                        r"estimate|expensive|cheap|afford|budget|how much (is|are|does|do|would|will|for|to))\b|[£$]", re.I)
_SPOKEN_AT = re.compile(r"\b(?:at )?the rate(?: of)?(?:\b(?=\s+\w+(?:\s+\w+)?\s+dot\b|\s+(?:g ?mail|j ?mail|yahoo|hotmail|outlook|icloud)\b)|(?=(?:g ?mail|j ?mail|[a-z0-9-]+\.[a-z])))", re.I)


def _no_spoken_at(text):
    """'sam at the rate gmail dot com': the "@" of an email address read out, never a question about our rates."""
    t = text or ""
    return _SPOKEN_AT.sub(" at ", t) if re.search(r"\be-?mail\b", t, re.I) or _SPOKEN_AT.search(t) else t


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


DEMO = "Demo request"      # the job on a lead who asked to be shown the product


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


# a phone number as people write one: "+44 (0)7700 900123", "(0113) 496 0123", "617-555-0142", "07700.900.123"
_PHONE_RE = re.compile(r"(?<![\d(])(\+?\(?\d[\d\s().-]{8,20}\d)(?![\d])")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _phone_key(raw, region):
    """One spelling per number, so '0113 496 0000' and '+44 113 496 0000' compare equal."""
    return phone_e164(raw, region) or "+" + re.sub(r"\D", "", raw)


def _caller_phone(raw, region):
    """A number as the caller gave it, or None: international numbers heard without the "plus" get one, and one
    written the way it's dialled at home by a visitor in another country is written out in full ("+61 412 345 678")."""
    abroad = _abroad(raw, region)
    if abroad:
        return abroad
    if not valid_phone(raw, region) and _intl_without_plus(raw, region):
        raw = "+" + re.sub(r"\D", "", raw)
    return raw if valid_phone(raw, region) else None


# Three ways a name is introduced, from the surest: "my name is dave" (a name whatever the capitals), "I'm Dave" /
# "call me Dave" (a Capital, or it's "I'm looking…" / "call me back"), and "it's Dave" / "this is Dave" (a Capital,
# and only when we aren't waiting for another detail: "it's Oak Road" answers the address)
_NOT_THEIRS = r"(?<!your )(?<!business )(?<!company )(?<!his )(?<!her )(?<!their )"
_NAME_NAMED = rf"\b(?:my name is|my name's|{_NOT_THEIRS}name's|the name is|{_NOT_THEIRS}name is)\s+"
_NAME_SURE = r"\b(?:call me|i am|i'm)\s+"
_NAME_MAYBE = r"\b(?:this is|it's|it is)\s+"
_NAME_RE = re.compile(rf"(?i:(?P<named>{_NAME_NAMED})|(?P<sure>{_NAME_SURE})|(?P<maybe>{_NAME_MAYBE}))"
                      rf"(?P<words>{understand.NAME_WORD.pattern}(?:\s+{understand.NAME_WORD.pattern}){{0,3}})(?![\w])")
# what follows "I'm" / "it's" far more often than a name does, even when typed with a capital
_NOT_NAMES = set("""calling looking just not having getting interested after sure fine good the a an your from with here still
    ringing phoning emailing writing messaging texting enquiring inquiring asking wondering hoping thinking trying going needing
    wanting waiting building selling buying moving renting living based located available free busy home away out in at on
    around there back only also really very so too quite currently now unsure ok okay well great new old about done ready
    confused lost stuck desperate struggling disabled elderly retired pregnant unable able due keen local nearby near outside
    inside upstairs downstairs landlord tenant owner homeowner customer client builder roofer contractor neighbour neighbor
    manager agent student pensioner worried concerned sorry afraid happy glad pleased raining pouring coming been bad worse
    urgent serious important possible probably maybe actually basically already almost nearly my our their this that these
    those all both some any no yes one two three half more less much many and but or because if when while""".split())
# lowercase words inside a name: "Maria de la Cruz", "Ludwig van Beethoven", "Abdul bin Rashid"
_NAME_PARTICLES = {"van", "von", "de", "der", "den", "del", "della", "di", "da", "la", "le", "el", "al", "bin", "ibn", "bint",
                   "du", "dos", "das", "ter", "ten", "st", "y", "e"}


def _small(w):
    return w[:1].islower() and w[:1].isascii()


def _name_at(m, text, sure_only):
    words = m.group("words").split()
    named, maybe = bool(m.group("named")), bool(m.group("maybe"))
    if (maybe and sure_only) or words[0].lower().rstrip(".") in _NOT_NAMES or (_small(words[0]) and not named):
        return None
    typed_small = _small(words[0])                      # "my name is dave smith and…": no capitals to go by
    keep = []
    for n, w in enumerate(words[:3] if typed_small else words):
        if keep and w.lower().rstrip(".") in _NOT_NAMES and (_small(w) or typed_small):
            break
        if _small(w) and not typed_small:               # "I'm Dan and…", "it's Sarah again": the name has ended,
            ends = next((x for x in words[n + 1:] if x.lower() not in _NAME_PARTICLES), None)
            if not (keep and w.lower() in _NAME_PARTICLES and ends and not _small(ends)):
                break                                   # unless it's a particle leading on to a Capital ("de la Cruz")
        keep.append(w)
    while keep and not understand.name_ok(keep):
        keep.pop()                                      # "Sarah Jones And I" -> "Sarah Jones"
    if not keep:
        return None
    if all(len(w.rstrip(".")) <= 2 and w.isupper() for w in keep) and re.match(r"\s*\d", text[m.end():]):
        return None                                     # "it's L S 1 4 A B", "it's LS 14AB": a postcode being spelled
    if maybe and len(keep) == 1 and (keep[0].lower() in understand.NAME_ALSO or keep[0].lower().endswith("ing")):
        return None                                     # "It's Monday", "It's Flooding"
    last = len(keep) - 1
    return understand.tidy_name(" ".join(w if not _small(w) or (0 < n < last and w.lower() in _NAME_PARTICLES)
                                         else w[:1].upper() + w[1:] for n, w in enumerate(keep)))


def _name_in(text, sure_only=False):
    """'My name is José García' -> 'José García'; 'my name is 李明' -> '李明'; 'i'm looking for…' -> None. A name
    ends at the first word that isn't part of one ("I'm Dan and…", "it's Sarah again"). `sure_only`: we're waiting
    for another detail, so "it's…" answers that and only "my name is…" / "I'm…" gives a name."""
    text, pos = text or "", 0
    while True:
        m = _NAME_RE.search(text, pos)
        if not m:
            break
        name = _name_at(m, text, sure_only)
        if name:
            return name
        pos = m.start("words")                          # "it's me, my name is Dan": look on
    m = None if sure_only else _NAME_HERE.search(text)  # "Hi, Dave here", "Hello, Sarah Jones here from number 12"
    if m:
        words = m.group("words").split()
        if not any(_small(w) or w.lower() in _NOT_NAMES or w.lower() in _NOT_HERE for w in words) and understand.name_ok(words):
            return understand.tidy_name(" ".join(words))
    return None


_NAME_HERE = re.compile(rf"(?:^\W*|[,.!]\s+|\b(?i:hi|hiya|hello|hey|morning|afternoon|evening)[,!]?\s+)"
                        rf"(?P<words>{understand.NAME_WORD.pattern}(?:\s+{understand.NAME_WORD.pattern})?)\s+here\b(?!\s+(?:is|are|was|to|in|at|on)\b)")
_NOT_HERE = {"nobody", "noone", "someone", "somebody", "anyone", "anybody", "everyone", "everybody", "nothing", "something",
             "over", "right", "down", "up", "round", "around", "out", "in", "come", "came", "get", "got", "live", "lived",
             "living", "work", "working", "been", "is", "are", "was", "were", "be", "stay", "staying", "moved", "it", "its",
             "that", "this", "roof", "leak", "water", "weather", "rain", "raining", "hi", "hello", "hey", "morning", "afternoon",
             "evening", "problem", "issue", "help", "not", "still", "just", "look", "see", "wait", "hold", "stop", "click",
             "sign", "call", "ring", "listen", "tiles", "damage", "storm", "wind", "mate", "guys", "team", "all"}


_STOREYS = re.compile(r"\b(\d|one|two|three|four|single|double|triple)[\s-]*(stor(e)?y|stories|storeys|floors?|levels?)\b", re.I)
_PROPERTY = re.compile(r"\b(semi[- ]detached|semi|detached|terraced?|end[- ]terrace|bungalow|house|flat|apartment|condo|"
                       r"townhouse|ranch|commercial|office|shop|warehouse|church|school|cottage|maisonette)\b", re.I)
_WORDNUM = {"one": 1, "single": 1, "two": 2, "double": 2, "three": 3, "triple": 3, "four": 4}


def _dialled(raw):
    """-> (the number as written, its digits). "+44 (0)7700 900123": the (0) is only dialled inside the country."""
    s = raw.strip()
    if s.startswith("+") or re.sub(r"\D", "", s).startswith("00"):
        s = re.sub(r"\(\s*0\s*\)", "", s)
    return s, re.sub(r"\D", "", s)


# The country the visitor is in ("AU"), when the website's edge says (security.client_country, kept on the
# conversation): a number written the way it's dialled at home ("0412 345 678") is then read as that country's,
# instead of being refused as "not a full number". Set for the length of one turn (respond()).
VISITOR_COUNTRY = contextvars.ContextVar("visitor_country", default=None)
_HOME = {"uk": "GB", "us": "US"}
_UK_WRITTEN = re.compile(r"0[12378]\d{9}")           # a British number as it's written at home: 11 digits from 0


def _abroad(raw, region):
    """-> "+61 412 345 678" for a number that is a real one in the visitor's own country, when that isn't the
    business's country and the number wasn't written with a country code; else None."""
    country = VISITOR_COUNTRY.get()
    s, digits = _dialled(raw or "")
    if region == "us" and country in (None, "US", "GB") and _UK_WRITTEN.fullmatch(digits):
        return f"+44 {digits[1:5]} {digits[5:]}"        # "07700 900412": no US number starts with 0, and it's read back
    if not country or country == _HOME.get(region, "GB") or s.startswith("+") or digits.startswith("00") or not 6 <= len(digits) <= 14:
        return None
    try:
        import phonenumbers
        p = phonenumbers.parse(s, country)
        if str(p.country_code) == ("1" if region == "us" else "44"):
            return None                                 # the same country code as here (Canada, Jersey): the usual checks
        if phonenumbers.is_valid_number_for_region(p, country):
            return phonenumbers.format_number(p, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    except Exception:        # noqa: BLE001 - not a number (or no library): the usual checks decide
        return None
    return None


def country_code_example(region):
    """The country code shown as the example when a number isn't one from here: the visitor's own ("+44" for someone
    in Britain on a US business's website) when the website's edge says where they are, else "+61"."""
    country = VISITOR_COUNTRY.get()
    if country and country != _HOME.get(region, "GB"):
        try:
            import phonenumbers
            code = phonenumbers.country_code_for_region(country)
            if code and str(code) != ("1" if region == "us" else "44"):
                return f"+{code}"
        except Exception:        # noqa: BLE001 - no library, or not a country: the usual example
            pass
    return "+61"


def valid_phone(raw, region):
    """A number the team can call: the business's own country format, any international number written with
    + or 00 (E.164 allows up to 15 digits after the country code's leading digit), or a real number of the country
    the visitor is in."""
    s, digits = _dialled(raw)
    if s.startswith("+") or digits.startswith("00"):
        d = digits[2:] if not s.startswith("+") else digits
        if not (8 <= len(d) <= 15 and d[0] != "0"):
            return False
        if d.startswith("1") and (len(d) != 11 or d[1] in "01"):
            return False                                # NANP (+1) is always 1 + 10 digits, area code never 0/1
        if d.startswith("44"):                          # the same test as a British number written without the 44
            return len(d) in (11, 12) and d[2] in "12378"
        try:                                            # "+92 304 92313": not a number in Pakistan, so asked for again
            import phonenumbers
            return phonenumbers.is_valid_number(phonenumbers.parse("+" + d, None))
        except ImportError:
            return True
        except Exception:        # noqa: BLE001 - no such country code
            return False
    if _abroad(raw, region):
        return True
    if region == "us":                                  # an area code never starts with 0 or 1 ("0412 345 678" is Australian)
        return (len(digits) == 10 and digits[0] not in "01") or (len(digits) == 11 and digits[0] == "1" and digits[1] not in "01")
    return (len(digits) in (10, 11) and digits[0] == "0") or (digits.startswith("44") and len(digits) in (11, 12))


def _intl_without_plus(raw, region):
    """11-13 digits that can't be a local number (no leading 0, not the home country code): an international number
    whose "plus" wasn't heard or typed. Always read back to the caller, so a wrong guess gets corrected."""
    digits = re.sub(r"\D", "", raw)
    home = "1" if region == "us" else "44"
    return not raw.strip().startswith("+") and 11 <= len(digits) <= 13 and digits[0] != "0" and not digits.startswith(home)


def phone_e164(raw, region):
    """'07700 900123' -> '+447700900123', '(212) 555-0100' -> '+12125550100', '0034 91…' -> '+3491…'. None if unsure."""
    s, digits = _dialled(raw)
    if s.startswith("+"):
        return "+" + digits
    if digits.startswith("00"):
        return "+" + digits[2:]
    abroad = _abroad(raw, region)
    if abroad:
        return "+" + re.sub(r"\D", "", abroad)
    if region == "us":
        if digits[:1] in ("0", "1") and len(digits) == 10:
            return None                                 # not a US number (valid_phone)
        return "+1" + digits if len(digits) == 10 else "+" + digits if len(digits) == 11 and digits[0] == "1" else None
    if digits.startswith("44"):
        return "+" + digits
    return "+44" + digits[1:] if digits.startswith("0") else None


_EMERGENCY = re.compile(r"\b(water|rain)\b.{0,30}\b(coming|pouring|leaking|dripping|getting)\b.{0,20}\b(in|into|through)\b|"
                        r"\b(pouring|dripping|gushing|flooding|streaming)\b.{0,12}\b(in|into|through|from)\b.{0,15}"
                        r"\b(roof|ceiling|loft|attic|house|bedroom|kitchen|bathroom|room)\b|\bwater (is )?(everywhere|all over)\b|"
                        # "it's raining in", "it's raining in my bedroom" (not "it's raining in Leeds")
                        r"\b(it'?s|its|it is) raining (in|inside|through)\s*($|[.,!?]|here\b|(the|my|our) (house|home|bedroom|"
                        r"kitchen|living room|lounge|bathroom|loft|attic|hall|hallway|room|property|building|shop|office|ceiling|"
                        r"roof)\b)|"
                        # "the chimney has fallen through the roof", "a tree came through the ceiling"
                        r"\b(fell|fallen|crashed|came|come|gone|went)\b.{0,12}\bthrough (the |my |our )?(roof|ceiling|skylight)\b|"
                        r"\b(chimney( pot| stack)?|masonry|gable|parapet)\b.{0,15}\b(has|have|just)\b.{0,10}"
                        r"\b(fallen|collapsed|come down|came down)\b|"
                        # "slates falling off onto the pavement, someone could get hurt"
                        r"\b(tiles?|slates?|shingles?|chimney( pot| stack)?|bricks?|masonry|ridge( tiles?)?|coping stones?)\b.{0,6}"
                        r"\b(falling|sliding|dropping|crashing|coming (off|down|loose))\b|"
                        r"\b(fall\w*|slid\w*|dropp\w*|coming (off|down))\b.{0,15}\b(onto|on to|into|on) (the )?(pavement|sidewalk|"
                        r"street|road|footpath)\b|"
                        r"\b(someone|somebody|anyone|people|pedestrians?|kids|children|passers-?by)\b.{0,25}"
                        r"\b(get|be|been|got|getting) (hurt|injured|hit|killed)\b|"
                        r"\b(roof|ceiling)\b.{0,20}\b(collaps|caved|caving|cave in|giving way|fell|falling|came down|coming down|"
                        r"about to (fall|collapse|go|give|come down))|"
                        r"\bleak(ing)?\b.{0,15}\b(now|right now|badly|everywhere)\b|\bactive leak\b|"
                        # "its pouring in", "a bucket filling up in my bedroom", "tiles are falling into the street"
                        r"\b(it'?s|it is|that'?s|water'?s) (pouring|coming|gushing|flooding|dripping|streaming|running) (in|through)\b|"
                        r"\bbuckets?\b.{0,15}\b(filling|overflowing)\b|"
                        r"\b(tiles?|slates?|chimney( pot| stack)?|bricks?|masonry|ridge)\b.{0,15}\b(is|are|keeps?|about to)\b.{0,10}"
                        r"\b(fall\w*|com(e|ing) (off|down)|slid\w*|drop\w*|collaps\w*)\b", re.I)
_INSIDE = re.compile(r"\b(ceiling|loft|attic|inside|indoors|bedroom|kitchen|bathroom|living room|room|wall|walls|landing|"
                     r"through the roof|into the (house|home)|in the house|downstairs|upstairs|light fitting)\b", re.I)
_OUTSIDE_PART = re.compile(r"\b(gutters?|guttering|downpipes?|downspouts?|fascias?|soffits?|drain(pipe)?s?|hopper)\b", re.I)


def _emergency_in(text):
    """Water coming in or a roof coming down as they speak, however it's worded. Not "no water coming in", "it's
    stopped now" or "it leaked last winter" (the pack's "unless")."""
    return bool(_EMERGENCY.search(text) or pack.EMERGENCY_WORD.search(text)) and not _not_now(text)


def _not_now(text):
    low = text.lower()
    if any(re.search(u, low) for u in pack.INTENTS["emergency"].get("unless") or []):
        return True
    return pack.emergency_only_asked(low) and not _EMERGENCY.search(low)     # "Can you come out in an emergency?"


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


_NOT_A_NAME_EXTRA = understand.NOT_A_NAME_EXTRA


# kept on the conversation once its details were passed on (or the caller declined to leave any): who they are and
# the property. The job itself is not, so a later request is taken as a new one rather than as the old job again.
_KEPT_AFTER = {"name", "phone", "phone_e164", "phone_as_given", "email", "email_as_given", "postcode", "postcode_as_given",
               "address", "property_type", "storeys", "heard_from"}


def _ended(reply):
    return any(a.get("type") in ("end", "handover", "forward") for a in reply.get("actions") or [])


_STREET = (r"(?:street|st|road|rd|lane|ln|avenue|ave|close|drive|dr|way|court|ct|place|pl|terrace|crescent|cres|gardens|"
           r"grove|hill|row|square|sq|walk|view|park|mews|boulevard|blvd|highway|hwy|yard|green|rise|vale|parade|run)")


def _property_in(text):
    """The kind of property they say it is ("it's a bungalow", "a two storey house"). Not a street name ("27b Church
    St"), a landmark ("opposite the school", "after the school run") or a kind of roof ("a flat roof")."""
    for m in _PROPERTY.finditer(text):
        before, after = text[:m.start()], text[m.end():]
        if re.match(rf"\s+{_STREET}\b", after, re.I):
            continue
        if re.search(r"\b(near|by|behind|opposite|beside|next to|past|from|outside|as|after|before|to)\s+(the\s+|a\s+|an\s+|my\s+|our\s+)?$", before, re.I):
            continue
        if m.group(1).lower() == "flat" and re.match(r"\s+(roof|roofs|roofing)\b", after, re.I):
            continue
        return m.group(1).lower()
    return None


_ZIP4 = re.compile(r"(?<![\d-])(\d{5})-\d{4}(?![\d-])")
_ZIP4_LOOSE = re.compile(r"(?<![\d-])(\d{5})[\s-]?\d{4}(?![\d-])")


def _postcode_in(text, region, asked=None):
    """The postcode / ZIP code in a message, never digits out of a phone number. A ZIP+4 ("02139-4307") is as long
    as a phone number, so it's looked for first; without its hyphen only when the ZIP code is what we asked for."""
    if region == "us":
        m = _ZIP4.search(text) or ((asked == "postcode" or re.search(r"\bzip\b", text, re.I)) and _ZIP4_LOOSE.search(text))
        if m:
            return m.group(1)
    rest = _PHONE_RE.sub(" ", text)
    pc = pack.find_postcode(rest, region)
    if not pc and region != "us" and (asked == "postcode" or re.search(r"\bpost ?code\b", text, re.I)):
        pc = pack.find_postcode(understand.spelled(rest), region)     # read out on a call: "L S one four A B"
    return pc


_EMAIL_LEAD = frozenset({
    "is", "its", "it's", "my", "the", "your", "our", "their", "email", "e-mail", "mail", "address",
    "call", "use", "try", "put", "send", "to", "for", "at", "yes", "yeah", "yep", "yup", "no", "nope",
    "ok", "okay", "sure", "hi", "hey", "hello", "im", "i'm", "he", "she", "we", "they", "name",
    "this", "that", "here", "mine", "actually", "sorry", "please", "and", "or", "with", "from", "got",
})


def _join_spelled_local(before):
    """Join spelled-out letters before '@' ('it's a s j i d a l e' / 'a sjid a-l-e' -> 'it's asjidale')
    without swallowing conversational lead-in words ('my email is dan' -> 'my email is dan')."""
    s = re.sub(r",", " ", before)
    s = re.sub(r"(?<=\b[a-z0-9])\.(?=\s|$)", " ", s)
    s = re.sub(r"\b[a-z0-9](?:-[a-z0-9]){2,}\b", lambda m: m.group(0).replace("-", " "), s)
    toks = s.split()
    if len(toks) < 2:
        return s

    def _is_single(tok):
        return bool(re.fullmatch(r"[a-z0-9]", tok)) or (
            bool(re.fullmatch(r"[a-z0-9._+-]+", tok)) and any(len(p) == 1 for p in re.split(r"[._+-]+", tok))
        )

    kept, singles, bridged = [], 0, False
    for tok in reversed(toks):
        if not re.fullmatch(r"[a-z0-9._+-]+", tok) or tok in _EMAIL_LEAD:
            break
        if _is_single(tok):
            kept.append(tok)
            singles += 1
        elif not bridged and len(tok) <= 8:
            kept.append(tok)
            bridged = True
        else:
            break
    if len(kept) >= 2 and singles >= 2:
        prefix = toks[:len(toks) - len(kept)]
        return (" ".join(prefix) + " " if prefix else "") + "".join(reversed(kept))
    return s


def _spoken_email(text, own=None):
    """An email address said out loud, or typed that way: "dan at example dot com", "j dot smith at gmail dot com",
    "a s j i d a l e at the rate gmail dot com" -> "dan@example.com". Only read when an email is what we asked for."""
    t = (text or "").strip().lower()
    t = re.sub(r"\s+underscore\s+", "_", t)
    t = re.sub(r"\s+(?:dash|hyphen|minus)\s+", "-", t)
    t = re.sub(r"\s+dot\s+", ".", t)
    t = re.sub(r"\s+(?:at\s+)?the\s+rate(?:\s+of)?(?:\s+|(?=[a-z0-9-]+\.[a-z]))", " at ", t)
    t = re.sub(r"\s+at\s+the\s+red(?:\s+|(?=[a-z0-9-]+\.[a-z]))", " at ", t)
    t = re.sub(r"(\s+at\s+|@)(g\s+mail|hot\s+mail|out\s+look|i\s+cloud|proton\s+mail)(?=\.[a-z])",
               lambda m: m.group(1) + m.group(2).replace(" ", ""), t)
    t = re.sub(r"\s+at\s+(?=[a-z0-9-]+\.[a-z])", "@", t)
    if "@" in t:
        before, _, after = t.rpartition("@")
        if re.match(r"^[a-z0-9-]+\.[a-z]", after):
            t = f"{_join_spelled_local(before)}@{after}"
    m = _EMAIL_RE.search(t)
    email = m.group(0).rstrip(".") if m else None
    return None if not email or (own and email in own["emails"]) else email


def _extract_all(text, lead, region, own=None, asked=None):
    """Fill lead fields found anywhere in the text (only ones not set yet). The business's own number and email
    (`own`, from business_contacts) are never taken as the caller's. `asked`: the detail we're waiting for, if any.
    -> set of keys filled."""
    got = set()

    def put(k, v):
        if v and (k not in lead or (k in ("phone", "phone_e164", "email", "postcode") and lead[k] in ("not given", "not sure"))):
            lead[k] = v
            got.add(k)

    numbers = [m.group(1) for m in _PHONE_RE.finditer(text)]
    if not numbers and asked == "phone" and VISITOR_COUNTRY.get() and re.fullmatch(r"[\d\s().-]{6,16}", text.strip()):
        numbers = [text.strip()]                        # "9123 4567": a whole number in a country with short ones
    for number in numbers:
        raw = _caller_phone(number, region)             # "92 304 …" read out without the "plus": a country code
        if raw and not (own and _phone_key(raw, region) in own["phones"]):
            raw = raw.strip()
            if raw.count("(") != raw.count(")"):         # "0113) 496 0123" from "(0113) 496 0123 (work)": no stray bracket
                raw = raw.replace("(", " ").replace(")", " ")
            put("phone", re.sub(r"\s+", " ", raw).strip())       # as they wrote it, for the team to read
            if "phone" in got:
                lead["phone_e164"] = phone_e164(raw, region)    # and dialable, whatever the country
            break
    m = next((e for e in _EMAIL_RE.finditer(text) if not (own and e.group(0).lower() in own["emails"])), None)
    put("email", m.group(0).rstrip(".") if m else _spoken_email(text, own) if asked == "email" else None)
    # asked for their number, and digits are all they sent ("(11) 91234-5678"): a number from somewhere else, never a
    # ZIP code found inside it
    number_try = asked == "phone" and re.fullmatch(r"[\d\s().+/-]{7,24}", text.strip()) and len(re.sub(r"\D", "", text)) >= 7
    # asked for a number or an email on a call and digits came back ("one, triple two one"): a piece of the number,
    # never a ZIP code, unless they say it is one
    not_zip = region == "us" and asked in ("phone", "email") and not re.search(r"\b(zip|post ?code)\b", text, re.I)
    put("postcode", None if number_try or not_zip else _postcode_in(text, region, asked))
    put("name", _name_in(text, sure_only=asked not in (None, "name")))
    if asked in (None, "job", "property_type", "storeys", "urgency"):   # not from a name, an address or "after the school run"
        m = _STOREYS.search(text)
        if m:
            n = m.group(1).lower()
            put("storeys", str(_WORDNUM.get(n, n)))
        prop = _property_in(text)
        if prop:
            put("property_type", prop)
            if prop == "bungalow":
                put("storeys", "1")
    if (re.search(r"\b(leak(ing)? (now|right now)|water (is )?(coming|pouring) in)\b", text, re.I) or _emergency_in(text)) \
            and not re.search(r"\b(not|no|isn'?t|without)\b.{0,12}\b(emergency|leak)", text, re.I) and not _not_now(text):
        put("urgency", "emergency")
    return got


# said with the details we took out of a message: "my number is", "you can call me on", "the postcode is"
_LEAD_IN = re.compile(r"(?:\b(?:and|but|so|also|then)\s+)?(?:\b(?:you can |please |just )?(?:call|ring|reach|text|phone|e-?mail|contact|"
                      r"get|message|whats ?app)(?: me| us)?(?: back)?(?: on| at)?|\b(?:it'?s|its|it is|that'?s|is|on|at)|"
                      r"\b(?:(?:my|our|the|best|a)\s+)*(?:(?:phone|mobile|cell|contact|telephone|home|work|land ?line|e-?mail)\s+)*"
                      r"(?:number|no\.?|phone|mobile|cell|e-?mail|address|post ?code|zip(?: ?code)?)(?:\s+(?:is|'s|would be))?)?"
                      r"\s*[:=]?\s*\x00", re.I)


def _besides(text, region):
    """The message without the contact details in it (and without "my number is" / "the postcode is"), so the rest can
    answer the question we asked: "April, (0113) 496 0123, YO1 7HH" -> "April"; "12 Oak Road, LS1 4AB" -> "12 Oak Road"."""
    t = _EMAIL_RE.sub("\x00", _PHONE_RE.sub("\x00", text))
    pc = pack.find_postcode(_PHONE_RE.sub(" ", text), region)
    if pc:
        t = re.sub(r"\s*".join(map(re.escape, re.sub(r"\s", "", pc))), "\x00", t, flags=re.I)
    t = _LEAD_IN.sub(" ", t).replace("\x00", " ")
    t = re.sub(r"\s*([,;])(?:\s*[,;])+", r"\1", t)                       # "April, , " -> "April,"
    return re.sub(r"\s+", " ", t).strip(" ,;:.-–—")


def _service_in(text):
    low = text.lower()
    extra = {"reroof": ["new roof", "whole roof", "roof replacement"], "gutter_cleaning": ["clean my gutter", "gutter clean", "clear my gutter"],
             "roof_repair": ["repair", "fix", "leak", "tiles", "slates", "shingles"]}
    for svc, (_label, _cat, kws) in pack.SERVICES.items():
        if any(k in low for k in kws + [x for x in extra.get(svc, []) if " " in x]):   # specific words first
            if svc == "reroof" and any(k in low for k in pack.SERVICES["flat_roofing"][2]):
                return "flat_roofing"                      # "a flat roof replacement" is flat roofing, not a re-roof
            return svc
    if understand.other_trade(text):          # "boiler repair" is not a roof repair
        return None
    for svc, kws in extra.items():
        if any(k in low for k in kws):
            return svc
    return None
