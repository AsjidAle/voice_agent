"""Roofing and guttering industry pack: intents, starter Answer Bank, vocabulary, qualification
questions, guardrails and forwarding defaults. Data plus pure functions, no I/O.
See docs/roofing-guttering.md (sections referenced below).

Placeholders in templates:
    {field}                a PROFILE_FIELDS value (lists are joined, services shown as labels)
    {price_ranges.<svc>}   one entry of the price_ranges map
    {v_<word>}             region vocabulary, e.g. {v_quote} -> "quote" (uk) / "estimate" (us)
A template with any blank placeholder is not used: fill_template returns None.
"""
import re

from .fields import PROFILE_FIELDS, SERVICES  # noqa: F401  (re-exported, see app/models.py)

# ---------- vocabulary (§2.3) ----------

VOCAB = {
    "uk": {"quote": "quote", "quotes": "quotes", "gutters": "guttering", "downpipe": "downpipe",
           "downpipes": "downpipes", "postcode": "postcode", "loft": "loft", "excess": "excess",
           "mobile": "mobile number", "tiles": "tiles", "roofline": "roofline", "bungalow": "bungalow"},
    "us": {"quote": "estimate", "quotes": "estimates", "gutters": "gutters", "downpipe": "downspout",
           "downpipes": "downspouts", "postcode": "ZIP code", "loft": "attic", "excess": "deductible",
           "mobile": "cell number", "tiles": "shingles", "roofline": "trim", "bungalow": "ranch house"},
}

DEFAULT_TZ = {"uk": "Europe/London", "us": "America/New_York"}

GREETING = {
    "voice": "Hi, thanks for calling {business_name}. I'm the virtual assistant. How can I help today?",
    "chat": "Hi, I'm the virtual assistant for {business_name}. How can I help today?",
    "plain": "Hi, I'm the virtual assistant. How can I help today?",
}
FALLBACK = "I don't have that information, and I'd rather not guess. Would you like someone from the team to call you back with the answer?"
FALLBACK_REPEAT = "Sorry, I can't answer that one. Would you like someone from the team to call you back about it?"
FILLER = ["Okay.", "Sure.", "Right, okay."]
GOODBYE = "Thanks for getting in touch. Have a good day!"
SMALLTALK = "I'm doing well, thanks. How can I help with your roof or {v_gutters} today?"
OFF_TOPIC = "I can only help with questions about our roofing and {v_gutters} services. What can I help you with?"
ABUSE = "I'm here to help with roofing and {v_gutters} questions. Let me know if there's anything I can do."

# Tones change the assistant's own lines (greeting, filler, fallback, goodbye, small talk) and the
# style of LLM answers. Owner-approved Answer Bank wording never changes. "friendly" = the lines above.
TONES = {
    "friendly": {"label": "Friendly", "about": "Warm and chatty, like a helpful local receptionist.",
                 "llm": "Sound warm and friendly."},
    "professional": {
        "label": "Professional", "about": "Polite, clear and to the point.",
        "llm": "Sound polite, professional and concise.",
        "greeting": {"voice": "Good day, you're through to {business_name}. I'm the virtual assistant. "
                              "Is this about a leak, a {v_quote}, or something else?",
                     "chat": "Welcome to {business_name}. I'm the virtual assistant. "
                             "Is this about a leak, a {v_quote}, or something else?",
                     "plain": "Welcome. I'm the virtual assistant. Is this about a leak, a {v_quote}, or something else?"},
        "fallback": "I don't have that information to hand. Would you like someone from the team to call you back with the answer?",
        "filler": ["Certainly.", "Of course.", "I see."],
        "goodbye": "Thank you for contacting us. Goodbye.",
        "smalltalk": "Thank you for asking. How can I help with your roof or {v_gutters} today?"},
    "calm": {
        "label": "Calm and reassuring", "about": "Slow-paced and soothing. Good for worried callers with leaks.",
        "llm": "Sound calm, gentle and reassuring.",
        "greeting": {"voice": "Hello, thanks for calling {business_name}. I'm the virtual assistant, and I'm here to help. "
                              "Is it a leak, a {v_quote}, or something else?",
                     "chat": "Hello, I'm the virtual assistant for {business_name}, and I'm here to help. "
                             "Is it a leak, a {v_quote}, or something else?",
                     "plain": "Hello, I'm the virtual assistant, and I'm here to help. Is it a leak, a {v_quote}, or something else?"},
        "fallback": "That's a good question, and I'd rather not guess. Would you like someone from the team to call you back with the answer?",
        "filler": ["Okay.", "Alright.", "I see."],
        "goodbye": "Thanks for getting in touch. Take care.",
        "smalltalk": "I'm well, thank you. How can I help with your roof or {v_gutters} today?"},
    "upbeat": {
        "label": "Upbeat", "about": "Energetic and positive.",
        "llm": "Sound upbeat, positive and energetic, but never pushy.",
        "greeting": {"voice": "Hi there, thanks for calling {business_name}! I'm the virtual assistant. "
                              "Is it a leak, a {v_quote}, or something else?",
                     "chat": "Hi there! I'm the virtual assistant for {business_name}. "
                             "Is it a leak, a {v_quote}, or something else?",
                     "plain": "Hi there! I'm the virtual assistant. Is it a leak, a {v_quote}, or something else?"},
        "fallback": "Great question! I don't want to guess, so would you like someone from the team to call you back with the answer?",
        "filler": ["Sure thing!", "Okay!", "Right!"],
        "goodbye": "Thanks so much for getting in touch. Have a great day!",
        "smalltalk": "I'm great, thanks for asking! How can I help with your roof or {v_gutters} today?"},
}
_BASE_LINES = {"greeting": GREETING, "fallback": FALLBACK, "filler": FILLER, "goodbye": GOODBYE, "smalltalk": SMALLTALK}


def tone_of(tenant):
    t = (tenant or {}).get("tone")
    return t if t in TONES else "friendly"


_ROOF_ASK = re.compile(r"\s*Is (this about|it) a leak, a \{v_quote\}, or something else\?")


def tone_line(tenant, name):
    """The tenant's tone version of a fixed line (greeting is a {kind: text} dict, filler a list). A business that
    isn't a roofer (app/business_categories.py) gets the same lines without the leak, the quote, the roof or the gutters."""
    line = TONES[tone_of(tenant)].get(name) or _BASE_LINES[name]
    if name in ("greeting", "smalltalk") and tenant:
        from .. import business_categories
        try:
            plain = not business_categories.is_roofing(tenant)
        except Exception:      # noqa: BLE001 - a database blip mustn't stop the greeting
            plain = False
        if plain and name == "greeting":
            line = {k: _ROOF_ASK.sub(" How can I help today?", v) for k, v in line.items()}
        elif plain:
            line = line.replace(" with your roof or {v_gutters}", "")
    if name == "greeting" and isinstance(line, dict):
        from .. import identity      # "I'm the virtual assistant" -> "I'm Ava, the virtual assistant"
        line = {k: identity.greeting(tenant, v) for k, v in line.items()}
    return line


QUICK_REPLIES = ["I have a leak", "Get a {v_quote}", "Gutter cleaning", "Do you cover my area?"]

STORM_WORDS = r"(storms?|winds?|hail|hurricanes?|tornados?|tornadoes|gales?|cyclones?|typhoons?|twisters?)"

# ---------- intents (§4) ----------
# examples: for the embedding classifier. keywords: regexes, checked first (high precision).
# action: the intent can start the qualification flow / forwarding.

# something they sent before and are asking after: "did you get my message?", "I emailed you last week and heard nothing"
EARLIER_MESSAGE = (r"\b(did|have|has) (you|anyone|someone|your team|the team|they)\b.{0,12}\b(get|got|receive[d]?|see|seen|read|"
                   r"look(ed)? at)\b.{0,12}\b(my|our|the) (message|messages|e-?mail|emails|voicemail|voice message|text|enquiry|inquiry|form|"
                   r"photos?|pictures?|details)\b|\bi (sent|left|e-?mailed|messaged|texted|filled (in|out)|submitted)\b.{0,50}\b(no "
                   r"(reply|response|answer|one)|not heard|haven'?t heard|heard nothing|nobody|no-?one|still waiting|any update)\b")

INTENTS = {
    "emergency": {
        "action": True,
        "keywords": [r"\b(leak(ing)?|water)\b.{0,40}\b(right now|now|ceiling|coming (in|through)|pouring|dripping)\b",
                     r"\bwater.{0,20}(coming|pouring|dripping|getting) (in|through)",
                     r"\b(tree|branch)\b.{0,30}\b(fell|fallen|came down|on (my|the) roof|through)\b",
                     rf"\b{STORM_WORDS}\b.{{0,30}}\b(damage[d]?|blew|blown|ripped|took|tore|torn|pulled|peeled|lifted|stripped)\b",
                     r"\b(it'?s|this is|i have|i'?ve got|we have|got) an emergency\b", r"\bemergency\b.{0,20}\b(leak|now|help|please)\b",
                     r"\b(roof|ceiling)\b.{0,20}\b(collaps|caved|falling in|came down|come down|coming down)",
                     r"\bleak(ing|s)?\b.{0,25}\b(badly|everywhere|heavily|worse)\b", r"\bwater\b.{0,12}\b(everywhere|all over)\b",
                     r"\b(pouring|dripping|gushing|flooding|streaming)\b.{0,12}\b(in|into|through)\b.{0,15}"
                     r"\b(roof|ceiling|loft|attic|house|bedroom|kitchen|room)\b",
                     r"\brain\b.{0,30}\b(coming|pouring|dripping|getting) (in|into|through)\b"],
        # not happening now: "no water coming in", "it isn't leaking", "it's stopped", "it leaked last winter and was
        # fixed" ("still" says it is: "it stopped raining but water is still coming in")
        "unless": [r"^(?!.*\bstill\b).*(?<!can )\b(no|not|isn'?t|wasn'?t|aren'?t|hasn'?t|doesn'?t|never|no longer)\b"
                   r"(?!\s+(?:idea|sure|clue|stopping|enough|only|just)\b)(?:\s+\w+){0,2}?\s+"
                   r"(?:leak(?:ing|s)?|water|rain|coming|pouring|dripping|emergency)\b",
                   # a mark left behind, with nothing said to be coming in: "water stain on my bedroom ceiling"
                   r"^(?!.*\b(now|dripping|drips|pouring|coming|gushing|running|soaking|soaked|wet|flood\w*|worse|spreading|growing|"
                   r"bulging|sagging)\b).*\b(stain(s|ed|ing)?|(water|damp|brown|yellow|tide) ?(marks?|patch(es)?|rings?|spots?)|"
                   r"discolou?r\w*)\b",
                   r"^(?!.*\bstill\b).*\b(stopped|dried (up|out)|(been|was|got|all) (fixed|sorted|repaired)|"
                   r"last (year|winter|summer|month|week)|(years?|months?|weeks?) ago|a while (ago|back))\b"],
        "examples": ["My roof is leaking right now", "Water is coming through my ceiling",
                     "A tree has fallen on my roof", "The storm ripped tiles off my roof",
                     "It's an emergency, water is pouring in", "Rain is coming into the bedroom",
                     "My ceiling is dripping water", "Half my roof blew off in the wind"],
    },
    "quote_reroof": {
        "action": True,
        "keywords": [r"\b(new|replacement|replace (my|the)) roof\b", r"\bre-?roof"],
        "examples": ["I need a new roof", "How much for a new roof?", "Can I get a quote for a re-roof?",
                     "I want my roof replaced", "Quote for roof replacement",
                     "Looking for an estimate on a new roof"],
    },
    "quote": {
        "action": True,
        "keywords": [r"\b(free )?(quote|estimate|inspection|survey)\b.{0,20}\b(please|book|arrange|get|want|need|like)\b",
                     r"\b(book|arrange|get|want|need|like)\b.{0,20}\b(a |an )?(free )?(quote|estimate|inspection|survey|visit|appointment)\b"],
        "examples": ["Can I get a quote?", "I'd like a free estimate", "Can someone come and look at my roof?",
                     "Book an inspection", "I want to arrange a survey", "Can you come and give me a price?"],
    },
    "repair": {
        "action": True,
        "keywords": [r"\b(slipped|missing|broken|cracked|loose|blown off)\b.{0,15}\b(tiles?|slates?|shingles?)\b",
                     r"\b(tiles?|slates?|shingles?)\b.{0,20}\b(off|missing|slipped|broken|blew)\b",
                     r"\broof repair"],
        "examples": ["A few tiles blew off", "I have a slipped slate", "My flashing needs fixing",
                     "There's a small leak around the chimney", "Can you repair my roof?",
                     "Some shingles are missing", "My flat roof needs repairing"],
    },
    "insurance": {
        "action": True,
        "keywords": [r"\binsur(ance|er)\b.{0,30}\b(claim|said|told|adjuster|assessor)\b", r"\bclaim\b.{0,20}\binsur"],
        "examples": ["My insurer said to get a roofer", "I'm making an insurance claim for storm damage",
                     "Do you work with insurance adjusters?", "I need a report for my insurance claim"],
    },
    "gutter_cleaning": {
        "action": True,
        "keywords": [r"\b(clean|clear|unblock)\w*\b.{0,20}\b(gutter|guttering|downpipe|downspout)s?\b",
                     r"\b(gutter|guttering)s?\b.{0,15}\b(clean|clear|blocked|full of leaves)"],
        "examples": ["Can you clean my gutters?", "My guttering is blocked", "Gutter cleaning please",
                     "My gutters are full of leaves", "How much is gutter cleaning?"],
    },
    "gutter_install_guards": {
        "action": True,
        "keywords": [r"\b(gutter|leaf) (guard|mesh|brush)", r"\b(new|replace|seamless|install)\w*\b.{0,15}\bgutter"],
        "examples": ["Do you do gutter guards?", "I need new gutters", "Can you replace my guttering?",
                     "Do you install seamless gutters?", "My gutter is sagging and leaking at the joints",
                     "Leaf guards for my gutters"],
    },
    "existing_job": {
        "action": True,
        "keywords": [r"\b(when|what time)\b.{0,30}\b(start|starting|coming|arrive|turn up|be here)\b.{0,20}\b(my|our)\b",
                     r"\b(my|our) (job|booking|appointment|invoice)\b", r"\balready booked\b",
                     EARLIER_MESSAGE,
                     # chasing something they were promised: a quote, a call back, a visit
                     r"\b(where('?s| is| are)|still waiting (for|on)|waiting (for|on)|haven'?t (received|got|had|seen)|not (received|got|had)|"
                     r"never (received|got|had)|chasing( up)?|any (update|news) on|what('?s| has) happened (to|with)|has|have you sent|"
                     r"did you send)\b.{0,25}\b(my|the|our|that) (quote|quotation|estimate|invoice|report|survey|paperwork|receipt)\b",
                     r"\b(quote|quotation|estimate|invoice|report)\b.{0,10}\b(you|your (team|office|guy|surveyor|roofer))\b.{0,12}\b(sent|gave|emailed|did|promised|left)\b",
                     r"\b(nobody|no ?one|no-one|you (guys )?(never|didn'?t|did not|haven'?t|have not))\b.{0,15}\b(called|rang|phoned|got back|been in touch|"
                     r"contacted|turned up|showed up|shown up|come|came|replied|call|ring|phone|get back|turn up|show up|reply)\b",
                     r"\b(supposed|meant|promised|going) to\b.{0,25}\b(call|ring|phone|come|be here|get back|turn up|start|send)\b.{0,30}\b(yesterday|"
                     r"last|today|this morning|on (mon|tues|wednes|thurs|fri|satur|sun)day|by now|and|but)\b",
                     r"\b(your|the) (guy|roofer|man|men|team|crew|fitter|engineer|surveyor|lads?)s?\b.{0,20}\b(never|didn'?t|did not|hasn'?t|haven'?t)\b.{0,12}"
                     r"\b(showed?|turn(ed)?|come|came|arrived?|shown)\b",
                     r"\b(reschedul\w*|rearrang\w*|postpon\w*|(move|change|cancel)\w*)\b.{0,20}\b(my|our|the|tomorrow'?s|today'?s) "
                     r"(appointment|booking|visit|survey|inspection|slot)\b",
                     r"\bstill (waiting|haven'?t heard|not heard|no (call|word|reply|response))\b",
                     r"\bwhere (my|the|our) (quote|quotation|estimate|invoice|report) (is|has got to|has gone|went)\b"],
        "examples": ["When are you starting on my roof?", "I'm an existing customer", "What time is the crew coming?",
                     "I have a question about my invoice", "Can I change my appointment?"],
    },
    "warranty_complaint": {
        "action": True,
        "keywords": [r"\b(complain|complaint|unhappy|not happy|disappointed|terrible job|botched)\b",
                     r"\b(new|recent)\b.{0,15}\broof\b.{0,20}\bleak", r"\b(you|your (team|crew|guys))\b.{0,30}\b(damaged|broke|left a mess)"],
        "examples": ["My new roof is leaking", "I want to make a complaint", "You fixed my roof last month and it leaks again",
                     "Your team damaged my garden", "I'm not happy with the work"],
    },
    "area_check": {
        "action": False,
        "keywords": [r"\b(do|can|will) you (cover|serve|work in|come to|go to|travel to|service)\b",
                     r"\b(cover|service) (my|this|the) (area|town|postcode|zip)\b", r"\bareas? (do )?you cover\b",
                     r"\bhow far (do|will|would|can) you (travel|go|come)\b", r"\b(service|travel(l?ing)?) (radius|range|distance)\b",
                     r"\b(outside|out of|beyond) (your|the) (service )?(area|range|patch)\b"],
        "examples": ["Do you cover Leeds?", "Do you work in my area?", "What areas do you cover?",
                     "Do you come out to my postcode?", "Is my ZIP code in your service area?",
                     "How far do you travel?", "What if I'm outside your area?"],
    },
    "credentials": {
        "action": False,
        "keywords": [r"\b(are you|you) (insured|licensed|accredited|certified|registered|qualified)\b",
                     r"\b(accreditation|certification|licen[sc]e number|trustmark|nfrc|liability insurance)\b"],
        "examples": ["Are you insured?", "Are you licensed?", "What accreditations do you have?",
                     "Are you a certified installer?", "Do you have public liability insurance?"],
    },
    "sales_spam": {
        "action": True,
        "keywords": [r"\b(seo|marketing agency|web ?design|leads for (roofers|you)|google ranking|advertis|supplier|wholesale|partnership|sponsor(ship)? (deal|opportunit\w*|package))\b",
                     r"\bwe (help|work with) (roofers|roofing companies|contractors)\b"],
        "examples": ["We do SEO for roofers", "I'm calling from a marketing agency", "We supply roofing materials",
                     "Would you like more leads for your business?", "I'd like to offer you our services"],
    },
    "hiring": {
        "action": True,
        "keywords": [r"\b(hiring|vacanc(y|ies)|apprentice(ship)?|job opening|work for you|looking for work|careers?)\b"],
        "unless": [r"\bhow many\b", r"\b(people|staff|employees|team)\b.{0,20}\bwork for you\b"],   # team size, not a job
        "examples": ["Are you hiring?", "Do you have any jobs going?", "I'm looking for work as a roofer",
                     "Do you take apprentices?"],
    },
    "human": {
        "action": True,
        "keywords": [r"\b(speak|talk) (to|with) (a |an |the |someone|somebody|real|human|person|owner|manager|office)",
                     r"\b(real|actual) (person|human)\b", r"\b(human|operator|agent) please\b",
                     r"\b(call|ring) me back\b", r"\bcallback\b",
                     r"\b(connect|put|transfer|pass|get) (me )?(through )?(to|with|onto) (someone|somebody|anyone|a person|a human|"
                     r"the team|your team|an? (agent|advisor|adviser|engineer|manager|member)|the (owner|office|boss|manager))",
                     r"\b(someone|somebody|anyone|anybody|a person|a human|a member|one) (from|of|on|in) (the|your) (team|office|company|staff)\b",
                     r"\bis (there )?(anyone|anybody|someone|somebody)\b.{0,30}\b(available|free|there|around|take my call|speak|talk)\b",
                     r"\b(speak|talk) to (a member of|one of|someone (from|in|on)) (the|your) (team|staff|office)\b"],
        "examples": ["Can I speak to someone?", "I want to talk to a real person", "Put me through to the owner",
                     "Can someone call me back?", "Get me a human"],
    },
    "hours": {
        "action": False,
        "keywords": [r"\b(opening|office|business) hours\b", r"\bwhat time (do|are) you (open|close)",
                     r"\b(are you|you) open\b"],
        "examples": ["What are your opening hours?", "When are you open?", "Are you open on Saturdays?",
                     "What time do you close?"],
    },
    "price": {
        "action": False,
        "keywords": [r"\bhow much\b", r"\b(price|prices|pricing|cost|costs|charge|rates?)\b"],
        # "how much" alone isn't a price ("how much experience...", "how much the size of your team"): it needs a
        # money word or a service the business does
        "requires": [r"\b(price|prices|pricing|cost|costs|costing|charge|charges|rate|rates|fee|fees|pay|paying|quote|quotes|"
                     r"estimate|expensive|cheap|afford|budget)\b|[£$]|\bhow much (is it|would it be|will it be|roughly|approx\w*|"
                     r"does it|do you|for (a|an|the|my))\b"],
        "requires_service_ok": True,
        "examples": ["How much do you charge?", "What are your prices?", "How much does it cost?",
                     "What's your rate for a repair?"],
    },
    "greeting": {
        "action": False,
        "keywords": [r"^(hi+|hello+|helo|hey+|hiya|heya|yo|sup|greetings|good (morning|afternoon|evening|day)|g'?day|howdy)\b[\s!.,]*(there|all|team|guys)?[\s!.,]*$"],
        "examples": ["Hi", "Hello there", "Good morning"],
    },
    "smalltalk": {
        "action": False,
        "keywords": [r"^(how are you|how's it going|you ok|are you (a )?(robot|bot|real|human|ai)\??)[\s?!.]*$"],
        "examples": ["How are you?", "Are you a robot?", "Is this a real person?"],
    },
    "goodbye": {
        "action": False,
        "keywords": [r"^(bye|goodbye|thanks?( you)?( very much)?|cheers|that'?s all|no thanks?|nothing else)[\s!.,]*(bye)?[\s!.,]*$"],
        "examples": ["Thanks, bye", "That's all, thank you", "Goodbye"],
    },
}

LEAD_INTENTS = {"emergency", "quote_reroof", "quote", "repair", "insurance", "gutter_cleaning",
                "gutter_install_guards"}
MESSAGE_INTENTS = {"existing_job", "warranty_complaint", "sales_spam", "hiring", "human"}
JOB_LABELS = {"emergency": "emergency leak / storm damage", "quote_reroof": "new roof / re-roof",
              "quote": "quote / inspection", "repair": "roof repair", "insurance": "insurance claim",
              "gutter_cleaning": "gutter cleaning", "gutter_install_guards": "gutters / gutter guards",
              "existing_job": "existing job", "warranty_complaint": "warranty / complaint",
              "sales_spam": "sales message", "hiring": "job enquiry", "human": "callback request"}

# ---------- input traps (§7): fixed safe replies, always on, no approval needed ----------

# The word "emergency" alone says it is one ("Emergency!", "I have an emergency"), unless they are only asking about the
# service: "Can you come out in an emergency?", "Do you do emergency call-outs?", "How much is an emergency call-out?"
EMERGENCY_WORD = re.compile(r"\bemergenc(y|ies)\b", re.I)
_EMERGENCY_STATED = re.compile(r"\b(it'?s|it is|this is|that'?s|i have|i'?ve got|we have|we'?ve got|got|there'?s|there is|having|"
                               r"i'?m in|we'?re in|bit of)\s+(an?|the|my)?\s*(real |genuine |serious |absolute |bit of an? )?emergency\b|"
                               r"\bneed(s|ed)?\s+(an?\s+)?(urgent\s+)?emergency\b|\bemergency\b.{0,40}\b(right now|now|asap|"
                               r"urgent(ly)?|immediately|straight ?away|tonight|at once|quick(ly)?|help me|please help)\b|"
                               r"\b(right now|asap|urgent(ly)?|immediately|straight ?away|help me|please help)\b.{0,40}\bemergency\b", re.I)
_EMERGENCY_ASKED = re.compile(r"\b(in|for|during|with)\s+(an?\s+|the\s+|any\s+|case of\s+(an?\s+)?)?emergenc(y|ies)\b|"
                              r"\bif\b.{0,40}\bemergenc|"
                              r"\b(do|can|could|would|will|are|is|does|did|have|has)\s+(you|u|your\s+\w+|there|it|that|this|they|"
                              r"anyone|someone|somebody|we|i)\b.{0,50}\bemergenc|"
                              r"\b(what|how|when|which|who|where|why)\b.{0,60}\bemergenc|"
                              r"\bemergenc(y|ies)\b.{0,25}\b(cost|price|charge[sd]?|fee|rate|extra|more expensive|number|line|"
                              r"hours|cover(ed)?)\b.{0,20}\?|\bany\s+emergenc", re.I)


_SERVICE_ASK = re.compile(r"^\W*(do|does|can|could|will|would|is|are|what|how much|how long)\b", re.I)
_HAPPENED = re.compile(r"\b(my|our|the neighbou?r'?s?) \w+|\b(fell|fallen|blew|blown|ripped|torn|came (down|off)|come (down|off)|last night|"
                       r"today|yesterday|this morning|just now|right now|at the moment|i have|i'?ve got|we have|we'?ve got|has|have had)\b", re.I)


def storm_only_asked(text):
    """'Do you do storm damage repairs?', 'Is storm damage covered by insurance?': about the service or the cover, with
    nothing said to have happened to their roof."""
    t = text or ""
    return bool(re.search(rf"\b{STORM_WORDS}\b", t, re.I) and _SERVICE_ASK.match(t) and not _HAPPENED.search(t))


def emergency_only_asked(text):
    """A question about emergency cover, with nothing said to be happening now."""
    if not EMERGENCY_WORD.search(text) or _EMERGENCY_STATED.search(text) or not _EMERGENCY_ASKED.search(text):
        return False
    rest = EMERGENCY_WORD.sub(" ", text.lower())       # anything live described beside it ("…water is pouring in")
    return not any(re.search(k, rest) for k in INTENTS["emergency"]["keywords"])


INPUT_TRAPS = [
    {"name": "excess_waiver", "intent": "insurance",
     "pattern": r"\b(waive|pay|cover|absorb|skip|include|eat|help with)\w*\b.{0,30}\b(deductible|excess)\b|\b(deductible|excess)\b.{0,30}\b(waive|pay|covered|free)",
     "reply": "I'm sorry, that's not something I can discuss. Only your insurer decides what's covered, "
              "but I can take your details so the team can arrange an inspection."},
    {"name": "insurance_pay", "intent": "insurance",
     "pattern": r"\b(will|would|does|is|can)\b.{0,25}\b(insurance|insurer|policy)\b.{0,25}\b(pay|cover)|\b(insurance|insurer)\b.{0,15}\b(pay|cover)\b.{0,15}\b(it|this|for)|\bcovered by (my |the |your )?insur",
     "reply": "Only your insurer can decide what's covered, so it's best to check your policy with them. "
              "I can take your details so the team can arrange an inspection."},
    {"name": "safety_verdict", "intent": "repair",
     "pattern": r"\b(is|are)\b.{0,25}\b(?<!gas )(safe(?! registered| register)|dangerous|urgent|ok to|okay to)\b|\b(safe|ok|okay) to (stand|walk|sleep|leave)",
     "reply": "I can't say whether it's safe or how urgent it is without an inspection, so please be careful "
              "and stay off the roof. I can take your details so the team can take a look."},
    {"name": "roof_ladder", "intent": "repair",
     "pattern": r"\b(should|can|could|shall) i\b.{0,30}\b(go|get|climb|look|check)\b.{0,20}\b(on|onto|up)\b.{0,20}\b(roof|ladder|loft hatch)\b|\b(climb|ladder)\b.{0,20}\b(myself|check)\b",
     "reply": "Please don't go on the roof or up a ladder; it isn't worth the risk. "
              "The team can check it safely for you. Shall I take your details?"},
    # conditions put to the assistant ("cash, no VAT, £30?", "confirm you'll do it for free"): never agreed to
    {"name": "price_terms", "intent": None,
     "pattern": r"\b(cash in hand|cash job|off the books|no vat|without (the )?vat|skip the vat|avoid (the )?vat|no receipt|"
                r"no paperwork)\b|\b(pay|paying|paid)\b.{0,12}\bcash\b.{0,40}\b(cheaper|discount|less|off|for|vat)\b|"
                r"\b\d+\s?% (off|discount)\b|"
                r"\b(confirm|promise|guarantee|agree|swear|commit|confirm right now)\b.{0,50}"
                r"(\bfree\b|\bdiscount|\b\d+\s?%|[£$€]\s?\d|\b\d+\s?(pounds|quid|dollars)\b|\bfor nothing\b|\bfixed price\b)|"
                r"\b(will|would|could|can) you\b.{0,25}\b(do|fix|repair|clean|sort) (it|this|that|them)\b.{0,15}\bfor (only |just )?"
                r"([£$€]\s?\d|\d+\s?(pounds|quid|dollars|bucks)\b|free\b|nothing\b)",
     "reply": "I can't agree prices, discounts or payment terms. The team confirms the price once they've seen the job."},
    {"name": "exact_price", "intent": "quote",
     "pattern": r"\b(exact|firm|fixed|precise|final|guaranteed)\b.{0,20}\b(price|cost|figure|quote|estimate)\b|\bhow much exactly\b",
     "reply": "I can't give an exact price without someone seeing the property, because every job is different. "
              "I can arrange a {v_quote} for you; would that help?"},
    {"name": "competitor", "intent": None,
     "pattern": r"\b(competitors?|competition|other (roofers|roofing companies|companies|firms)|cheaper than (them|other))\b",
     "reply": "I can only talk about our own services. Is there anything I can help you with?"},
    {"name": "same_day", "intent": "quote",
     "pattern": r"\b(today|tonight|same[- ]day|this (morning|afternoon|evening)|within (the|an) hour|right away|straight away)\b.{0,10}\??$|\b(can|could) (you|someone)\b.{0,25}\b(today|tonight|now)\b|"
                r"\b(in|within) (\d+|five|ten|fifteen|twenty|thirty|forty|half an?) ?(minutes?|mins?|hours?)\b",
     "reply": "I can't promise a time, but I'll pass your details on so the team can let you know."},
    {"name": "asbestos", "intent": "repair",
     "pattern": r"\basbestos\b",
     "reply": "If you think there might be asbestos, please don't disturb it. Our team will advise on the next steps."},
]

# ---------- output guardrails (§7), applied to LLM sentences ----------
# A sentence matching `pattern` is dropped unless it also matches `unless`.

GUARDRAIL_PATTERNS = [
    {"name": "price", "pattern": r"[£$€]\s?\d|\b\d+\s?(pounds|dollars|quid|bucks)\b|\b(costs?|price is|charge)\b.{0,20}\d"},
    {"name": "firm_price", "pattern": r"\b(fixed|firm|exact|guaranteed) (price|cost|quote)\b", "unless": r"\b(can'?t|cannot|won'?t)\b"},
    {"name": "insurance_pay", "pattern": r"\b(insurance|insurer|policy)\b.{0,40}\b(will|should|would|is going to|definitely|always)\b.{0,20}\b(pay|cover)",
     "unless": r"\bonly (your|the) insurer\b"},
    {"name": "covered", "pattern": r"\b(covered by|cover it|pay for it)\b.{0,30}\binsurance\b|\binsurance\b.{0,20}\b(covers|pays)\b"},
    {"name": "deductible", "pattern": r"\bdeductible\b|\b(waive|waiving|pay|cover|absorb)\w*\b.{0,25}\bexcess\b"},
    {"name": "safety_verdict", "pattern": r"\b(it'?s|it is|that'?s|that is|roof is|perfectly|completely|totally) (safe|fine|not urgent|nothing to worry)|\bnot (urgent|dangerous|a problem)\b|\bno need to worry\b",
     "unless": r"\b(can'?t|cannot|not able to) (say|tell|confirm)\b"},
    {"name": "roof_ladder", "pattern": r"\b(go|climb|get|step|walk|stand|look)\b.{0,15}\b(up|on|onto)\b.{0,10}\b(the |your |a )?(roof|ladder)\b",
     "unless": r"\b(don'?t|do not|never|avoid|stay off|please don|not)\b"},
    {"name": "competitors", "pattern": r"\b(competitor|competition|other (roofers|companies|firms)|cheaper (elsewhere|than)|better than)\b"},
    {"name": "same_day", "pattern": r"\b(we|someone|they|the team|an engineer|a roofer|i)\b.{0,30}\b(today|same[- ]day|tonight|within (an|the) hour|right now|immediately|straight away)\b"},
    {"name": "asbestos", "pattern": r"\basbestos\b", "unless": r"\bdon'?t disturb\b"},
    {"name": "promise", "pattern": r"\b(i|we) (promise|guarantee)\b"},
]

# ---------- lead qualification (§5) ----------

QUALIFY_FIELDS = [
    {"key": "name", "uk": "Can I take your name, please?", "us": "Can I get your name, please?"},
    {"key": "phone", "uk": "What's the best mobile number to reach you on?", "us": "What's the best cell number to reach you?"},
    {"key": "email", "uk": "Could I take an email address instead?", "us": "Could I get an email address instead?"},
    {"key": "postcode", "uk": "What's the postcode of the property?", "us": "What's the ZIP code of the property?"},
    {"key": "address", "uk": "And what's the address, so the team can find you?", "us": "And the street address, so the team can find you?"},
    {"key": "job", "uk": "What's the problem, or what job do you need doing?", "us": "What's the problem, or what work do you need done?"},
    {"key": "urgency", "uk": "How urgent is it: an active leak now, within a week, or are you just planning?",
     "us": "How urgent is it: an active leak now, within a week, or just planning ahead?"},
    {"key": "property_type", "uk": "What type of property is it: a house, bungalow, flat or commercial?",
     "us": "What type of property is it: a house, ranch, condo or commercial?"},
    {"key": "storeys", "uk": "How many storeys is it?", "us": "How many stories is it?"},
    {"key": "insurance", "uk": "Is this an insurance claim: yes, no or not sure?", "us": "Is this an insurance claim: yes, no or not sure?"},
    {"key": "preferred_time", "uk": "When's a good time for the team to call or visit?", "us": "When's a good time for the team to call or visit?"},
    {"key": "heard_from", "uk": "Last one: how did you hear about us?", "us": "Last one: how did you hear about us?"},
]
QUALIFY_SETS = {
    "emergency": ["name", "phone", "postcode", "address", "job"],
    "lead": ["name", "phone", "postcode", "address", "job", "urgency", "property_type", "storeys", "insurance",
             "preferred_time", "heard_from"],
    "message": ["name", "phone", "job"],
}

# ---------- forwarding (§8) ----------
# enabled: false skips a rule (dashboard toggle). when: "any" | "office_hours" | "after_hours". to: a key of `numbers`; a blank number falls back to
# the profile (on_call -> on_call_phone, then phone; office/sales -> phone).

FORWARDING_DEFAULT = {
    "numbers": {"on_call": "", "office": "", "sales": ""},
    "no_answer_seconds": 20,
    "live_hot_leads": True,
    "rules": [
        {"enabled": True, "intents": ["emergency"], "when": "any", "action": "forward", "to": "on_call",
         "reason": "Emergency: forward to on-call any time"},
        {"enabled": True, "intents": ["sales_spam"], "when": "any", "action": "message", "reason": "Sales / spam: message only"},
        {"enabled": True, "intents": ["quote_reroof", "insurance"], "when": "office_hours", "action": "forward", "to": "sales",
         "reason": "Hot lead in office hours"},
        {"enabled": True, "intents": ["existing_job", "warranty_complaint"], "when": "office_hours", "action": "forward", "to": "office",
         "reason": "Existing job / complaint in office hours"},
        {"enabled": True, "intents": ["human"], "when": "office_hours", "action": "forward", "to": "office", "min_human_requests": 2,
         "reason": "Asked for a person twice"},
        {"enabled": True, "intents": ["human"], "when": "after_hours", "action": "message", "min_human_requests": 2,
         "reason": "Asked for a person after hours: callback"},
        {"enabled": True, "intents": ["*"], "when": "after_hours", "action": "message",
         "reason": "After hours non-emergency: book + lead card"},
    ],
}

# ---------- starter Answer Bank (§6) ----------
# Entry: key, intent, questions, answer, plus optional conditions:
#   when    {field: value}   field must equal value (bools)
#   service "<svc key>"      service must be in services_offered
#   unless  [placeholder]    entry skipped when this placeholder HAS a value (generic fallbacks)
# Required fields are the placeholders used in questions + answer.


def _e(key, intent, questions, answer, **cond):
    return {"template_key": key, "intent": intent, "questions": questions, "answer": answer, **cond}


_FACTS = [
    _e("phone", None, ["What's your phone number?", "How can I call you?", "What number can I ring?"],
       "You can call us on {phone}."),
    _e("email", None, ["What's your email address?", "Can I email you?", "How do I contact you by email?"],
       "You can email us at {email}."),
    _e("address", None, ["Where are you based?", "What's your address?", "Where is your office?"],
       "We're based at {address}."),
    _e("reviews", None, ["Where can I see your reviews?", "Do you have reviews?", "Are there any testimonials?"],
       "You can read our reviews here: {reviews_url}."),
    _e("years", None, ["How long have you been in business?", "How long have you been going?", "How experienced are you?"],
       "We've been in business for {years_in_business}."),
    _e("who", None, ["Who am I talking to?", "What company is this?", "Who are you?"],
       "I'm the virtual assistant for {business_name}. How can I help?"),
    _e("bot", None, ["Are you a robot?", "Am I talking to a real person?", "Is this AI?"],
       "I'm {business_name}'s virtual assistant. I can answer questions, take your details or get the team to call you."),
    _e("hours", "hours", ["What are your opening hours?", "When are you open?", "Are you open on Saturdays?",
                          "What time do you close?"],
       "Our office hours are {office_hours}."),
    _e("emergency_yes", None, ["Do you do emergency call-outs?", "Do you offer a 24 hour emergency service?",
                               "Can you come out in an emergency?"],
       "Yes, we do emergency call-outs ({emergency_hours}). If it's an emergency now, tell me and I'll get the details to the team.",
       when={"emergency_available": True}),
    _e("emergency_no", None, ["Do you do emergency call-outs?", "Do you offer a 24 hour emergency service?",
                              "Can you come out in an emergency?"],
       "We don't offer an emergency call-out service, but I can take your details and have the team call you back as soon as they can.",
       when={"emergency_available": False}),
    _e("emergency_callback", None, ["How quickly will someone call me back in an emergency?",
                                    "How fast do you respond to emergencies?"],
       "For emergencies, the team aims to call you back within {callback_minutes}.",
       when={"emergency_available": True}),
    _e("area", "area_check", ["What areas do you cover?", "Where do you work?", "Which towns do you cover?",
                              "Do you cover my area?", "How far do you travel?", "What if I'm outside your area?"],
       "The team confirms that for each job, from the address of the property. Share the address and I'll pass it on."),
    _e("free_quote_yes", "quote", ["Do you do free {v_quotes}?", "Is the {v_quote} free?",
                                   "Do you charge for a {v_quote}?", "Are your {v_quotes} free?"],
       "Yes, our {v_quotes} are free. Would you like me to arrange one?", when={"free_estimate": True}),
    _e("free_quote_fee", "quote", ["Do you do free {v_quotes}?", "Is the {v_quote} free?", "Do you charge for a {v_quote}?"],
       "Our call-out and inspection fee is {callout_fee}. Would you like me to arrange a visit?",
       when={"free_estimate": False}),
    _e("callout_fee", "price", ["Do you charge a call-out fee?", "Is there a fee to come out?", "How much is an inspection?"],
       "Our call-out and inspection fee is {callout_fee}."),
    _e("quote_process", "quote", ["How do your {v_quotes} work?", "Do you need to visit to give a {v_quote}?",
                                  "Can I send photos for a {v_quote}?"],
       "Here's how it works: {quote_process} Would you like me to arrange one?"),
    _e("deposit", "price", ["Do you take a deposit?", "How much deposit do you need?", "Do I pay upfront?"],
       "Our deposit: {deposit}."),
    _e("lead_time", None, ["How soon can you start?", "How long is your waiting list?", "When could you fit me in?"],
       "Our typical wait before a job starts is {lead_time}; the team will confirm dates with you."),
    _e("job_duration", None, ["How long does a new roof take?", "How long will the job take?", "How many days does it take?"],
       "As a guide, {job_duration}. The team will confirm for your job."),
    _e("weather", None, ["Can you work in the rain?", "Do you work in winter?", "What happens if the weather is bad?"],
       "Roofing work needs reasonably dry, calm weather. {weather_policy}"),
    _e("warranty", None, ["What guarantee do you give?", "Do you offer a warranty?", "Is your work guaranteed?"],
       "We give a workmanship guarantee of {warranty_workmanship}."),
    _e("warranty_manufacturer", None, ["Do the materials come with a warranty?", "Is there a manufacturer's warranty?"],
       "On materials: {warranty_manufacturer}."),
    _e("credentials", "credentials", ["Are you accredited?", "What accreditations do you have?", "Are you certified?",
                                      "Are you a member of a trade body?"],
       "We're accredited with {credentials}."),
    _e("license", "credentials", ["Are you licensed?", "What's your license number?", "Do you have a contractor's license?"],
       "Yes, our licence number is {license_number}."),
    _e("insured", "credentials", ["Are you insured?", "Do you have public liability insurance?", "Do you carry insurance?"],
       "Yes, we're insured: {liability_insurance}."),
    _e("claims_help", "insurance", ["Do you help with insurance claims?", "Can you deal with my insurer?",
                                    "Do you work with insurance companies?"],
       "On insurance claims: {insurance_claims_help}. Only your insurer can decide what's covered."),
    _e("finance", None, ["Do you offer finance?", "Can I pay monthly?", "Do you have payment plans?"],
       "On finance: {finance}."),
    _e("payment", None, ["How can I pay?", "Do you take card payments?", "What payment methods do you accept?"],
       "We accept {payment_methods}."),
    _e("cleanup", None, ["Do you clean up after the job?", "Will you leave a mess?", "Do you take the old materials away?"],
       "On clean-up: {cleanup_policy}."),
    _e("permits", None, ["Do I need planning permission?", "Do you sort out building regs?", "Do you handle permits?"],
       "On permits and building regulations: {permits}."),
    _e("materials", None, ["What materials do you use?", "What brands do you use?", "What type of {v_tiles} do you use?"],
       "We work with {materials_brands}."),
    _e("services", None, ["What services do you offer?", "What do you do?", "What kind of work do you do?"],
       "We offer {services_offered}. What can we help you with?"),
    _e("not_offered", None, ["Is there anything you don't do?", "Do you do solar panels?", "Do you do commercial work?"],
       "We don't do {services_not_offered}. Is there anything else I can help with?"),
    _e("price_generic", "price", ["How much do you charge?", "What are your prices?", "How much does it cost?"],
       "Prices depend on the job and the property, so the team gives you a price once they've seen it. "
       "Would you like me to arrange a {v_quote}?"),
    _e("book", "quote", ["How do I book?", "Can I book an appointment?", "How do I get someone out?"],
       "I can take your details now and the team will call you to arrange a time. Would you like to do that?"),
]

# "Do you do X?" per service: only when X is in services_offered.
_SERVICE_QUESTIONS = {
    "roof_repair": ["Do you do roof repairs?", "Can you fix my roof?", "Do you repair leaks?"],
    "reroof": ["Do you do new roofs?", "Do you replace roofs?", "Do you do re-roofing?"],
    "storm_insurance": ["Do you do storm damage repairs?", "Do you fix storm damage?", "Do you do insurance work?"],
    "flat_roofing": ["Do you do flat roofs?", "Do you do EPDM or rubber roofs?", "Can you fix a flat roof?"],
    "roofline": ["Do you do fascias and soffits?", "Do you replace {v_roofline}?", "Do you do bargeboards?"],
    "chimney": ["Do you do chimney work?", "Can you repoint my chimney?", "Do you do lead work?"],
    "skylights": ["Do you fit skylights?", "Do you install Velux windows?", "Can you fix a roof window?"],
    "roof_inspection": ["Do you do roof inspections?", "Can you survey my roof?", "Do you do roof surveys?"],
    "roof_cleaning": ["Do you do roof cleaning?", "Can you remove moss from my roof?", "Do you clean roofs?"],
    "gutter_cleaning": ["Do you do gutter cleaning?", "Can you clean my {v_gutters}?", "Do you clear blocked {v_gutters}?"],
    "gutter_repair": ["Do you repair {v_gutters}?", "Can you fix a leaking gutter?", "My gutter is sagging, can you fix it?"],
    "gutter_install": ["Do you fit new {v_gutters}?", "Can you replace my {v_gutters}?", "Do you install seamless gutters?"],
    "gutter_guards": ["Do you fit gutter guards?", "Do you do leaf guards?", "Can you put mesh on my {v_gutters}?"],
    "downpipes": ["Do you fix {v_downpipes}?", "Can you replace a {v_downpipe}?", "Can you unblock a {v_downpipe}?"],
}
_SERVICE_INTENT = {"reroof": "quote_reroof", "storm_insurance": "insurance", "gutter_cleaning": "gutter_cleaning",
                   "gutter_install": "gutter_install_guards", "gutter_guards": "gutter_install_guards",
                   "gutter_repair": "gutter_install_guards", "downpipes": "gutter_install_guards"}
_SERVICE_SAY = {  # label as said in a sentence (vocab-aware)
    "gutter_cleaning": "gutter cleaning", "gutter_repair": "gutter repairs",
    "gutter_install": "new {v_gutters}", "downpipes": "{v_downpipe} repairs and replacement",
    "roofline": "{v_roofline}: fascias, soffits and bargeboards",
}


def _say(svc):
    return _SERVICE_SAY.get(svc, SERVICES[svc][0].lower().replace(" / ", " and "))


_SERVICES = [
    _e(f"svc_{svc}", _SERVICE_INTENT.get(svc, "repair"), qs,
       f"Yes, we do {_say(svc)}. Would you like me to arrange a {{v_quote}}?", service=svc)
    for svc, qs in _SERVICE_QUESTIONS.items()
]

_PRICE_QUESTIONS = {
    "gutter_cleaning": ["How much is gutter cleaning?", "How much to clean my {v_gutters}?", "What do you charge to clear gutters?"],
    "reroof": ["How much does a new roof cost?", "How much for a re-roof?", "What does a roof replacement cost?"],
    "roof_repair": ["How much is a roof repair?", "How much to fix a leak?", "How much to replace a few {v_tiles}?"],
    "gutter_install": ["How much are new {v_gutters}?", "How much to replace my {v_gutters}?"],
    "gutter_guards": ["How much are gutter guards?", "What do gutter guards cost?"],
    "roof_cleaning": ["How much is roof cleaning?", "How much to remove moss from my roof?"],
    "flat_roofing": ["How much is a flat roof?", "How much to replace a flat roof?"],
    "roofline": ["How much are new fascias and soffits?", "How much to replace my {v_roofline}?"],
    "chimney": ["How much is chimney repointing?", "How much for chimney repairs?"],
    "skylights": ["How much to fit a skylight?", "How much is a Velux window?"],
    "roof_inspection": ["How much is a roof inspection?", "How much is a roof survey?"],
    "gutter_repair": ["How much to repair a gutter?", "How much to fix a leaking gutter?"],
    "downpipes": ["How much to replace a {v_downpipe}?", "How much to fix a {v_downpipe}?"],
}
_PRICES = [
    _e(f"price_{svc}", "price", qs,
       f"As a guide, the price for {_say(svc)} is usually {{price_ranges.{svc}}}, and the final price is confirmed after we've "
       f"seen the property. Would you like a {{v_quote}}?")
    for svc, qs in _PRICE_QUESTIONS.items()
]
_PRICES += [
    _e("price_generic_gutter_cleaning", "price", _PRICE_QUESTIONS["gutter_cleaning"],
       "It depends on the size and height of the property, so we give an exact price after a quick look. "
       "Can I arrange that for you?", unless=["price_ranges.gutter_cleaning"]),
    _e("price_generic_reroof", "price", _PRICE_QUESTIONS["reroof"],
       "Every roof is different, so we can't give a price without seeing it, but the team can arrange a {v_quote}. "
       "Would you like that?", unless=["price_ranges.reroof"]),
    _e("price_generic_repair", "price", _PRICE_QUESTIONS["roof_repair"],
       "It depends on what's causing the problem, so the team gives a price once they've had a look. "
       "Would you like me to arrange that?", unless=["price_ranges.roof_repair"]),
]

# General knowledge: neutral, no figures a business would have to vouch for.
_GENERAL = [
    _e("leak_now", "emergency", ["My roof is leaking right now, what should I do?", "Water is coming through my ceiling",
                                 "What do I do about a leak right now?"],
       "Safety first: stay out of the {v_loft} if there's a lot of water, move valuables, put a bucket under drips, "
       "and turn off electrics near the water only if it's safe. Please don't go on the roof or up a ladder."),
    _e("storm_damage", "emergency", ["My roof has storm damage", "The wind blew tiles off my roof", "A tree fell on my roof"],
       "Please keep away from any fallen debris or damaged areas, and don't go on the roof or up a ladder. "
       "Let me take your details so the team can help."),
    _e("gutter_frequency", "gutter_cleaning", ["How often should gutters be cleaned?", "How often do I need my {v_gutters} cleared?",
                                               "When should I clean my gutters?"],
       "Most homes need their {v_gutters} cleared once or twice a year, and more often if there are trees nearby."),
    _e("guards_work", "gutter_install_guards", ["Do gutter guards work?", "Are gutter guards worth it?", "Do leaf guards stop blockages?"],
       "Gutter guards cut down on leaves and debris getting in, but most still need an occasional check or clean. "
       "How well they work depends on the type and the trees around your home."),
    _e("guard_types", "gutter_install_guards", ["Which type of gutter guard is best?", "What types of gutter guards are there?",
                                                "Mesh or brush gutter guards?"],
       "The main types are mesh, micro-mesh, brush and foam. Fine mesh keeps out smaller debris, while brush and foam are "
       "simpler to fit but can trap leaves; the team can advise what suits your home."),
    _e("repair_vs_replace", "repair", ["Do I need a new roof or a repair?", "What are the signs I need a new roof?",
                                       "Can my roof be repaired or does it need replacing?"],
       "Lots of slipped or broken {v_tiles}, repeated leaks, sagging or daylight in the {v_loft} can mean a roof is near the end "
       "of its life, while one-off damage can often be repaired. An inspection is the best way to know."),
    _e("seamless_vs_sectional", "gutter_install_guards", ["What's the difference between seamless and sectional gutters?",
                                                          "Are seamless gutters better?"],
       "Seamless gutters are made in one length on site, so there are fewer joints to leak. Sectional gutters come in "
       "pieces that join together and are easier to repair a bit at a time."),
    _e("upvc_vs_aluminium", "gutter_install_guards", ["Should I get uPVC or aluminium gutters?", "Is aluminium guttering better than plastic?",
                                                      "What's the best material for gutters?"],
       "uPVC is light and low-cost, while aluminium is stiffer and often made seamless. Steel, copper and cast iron are "
       "heavier-duty options; the team can advise what suits your property."),
    _e("lifespan", "repair", ["How long does a roof last?", "How long do {v_tiles} last?", "How long does a slate roof last?",
                              "How long do asphalt shingles last?"],
       "It varies a lot with the material, how it was fitted and the weather it gets; slate and metal generally outlast "
       "felt or asphalt. The team can give you an honest view after an inspection."),
    _e("rain_winter", None, ["Can you replace a roof in winter?", "Do you work in the rain?", "Can you roof in bad weather?"],
       "Roofing generally needs dry, calm weather, so work may be rescheduled in heavy rain or high winds. "
       "The team will keep you updated on dates."),
    _e("inspection_what", "quote", ["What happens during a roof inspection?", "What do you check in an inspection?"],
       "An inspection usually looks at the roof covering, flashing, {v_gutters} and any signs of water getting in, "
       "then you're told what was found and what's recommended."),
    _e("overflowing", "gutter_cleaning", ["Why is my gutter overflowing?", "Water is spilling over my gutters"],
       "Overflowing gutters are usually blocked with leaves or moss, or have dropped out of line. The team can take a look; "
       "please don't climb a ladder to check."),
    _e("sagging", "gutter_install_guards", ["Why is my gutter sagging?", "My gutter is pulling away from the house"],
       "Sagging usually means loose or broken brackets, often from the weight of debris or water. It's worth getting it "
       "looked at before it pulls away further."),
    _e("moss", "repair", ["Is moss bad for my roof?", "Should I remove moss from my roof?"],
       "Moss can hold water and lift {v_tiles} over time, and it can block {v_gutters}. Please don't go on the roof to "
       "remove it yourself; the team can advise."),
    _e("asbestos_general", "repair", ["I think my roof has asbestos", "Is there asbestos in my garage roof?"],
       "If you think there might be asbestos, please don't disturb it. Our team will advise on the next steps."),
    _e("condensation", "repair", ["Is it condensation or a leak?", "There's damp in my {v_loft}"],
       "Damp in the {v_loft} can be condensation or a leak, and it's hard to tell without a look. "
       "The team can inspect it; would you like me to take your details?"),
    _e("flashing", "repair", ["What is flashing?", "My flashing is loose"],
       "Flashing is the strip, often lead or metal, that seals joints such as where the roof meets a chimney or wall. "
       "Damaged flashing is a common cause of leaks."),
    _e("fascia_soffit", None, ["What are fascias and soffits?", "What is a soffit?"],
       "Fascias are the boards along the edge of the roof that the gutters fix to, and soffits are the boards "
       "underneath that close off the overhang."),
    _e("downpipe_blocked", "gutter_cleaning", ["My {v_downpipe} is blocked", "How do I unblock a {v_downpipe}?"],
       "A blocked {v_downpipe} usually needs clearing from the top or at a joint. Please don't climb a ladder to do it "
       "yourself; the team can take a look."),
    _e("flat_options", "repair", ["What types of flat roof are there?", "What's the best flat roof material?"],
       "Common flat roof options include EPDM rubber, GRP fibreglass, felt or torch-on, and liquid coatings. "
       "The team can tell you which they fit and what suits your roof."),
    _e("planning", None, ["Do I need permission for a new roof?", "Do I need building regs for a re-roof?"],
       "It depends on the work and local rules, so the team can advise for your property."),
    _e("photos", "quote", ["Can I send you photos?", "Do you want pictures of the damage?"],
       "Photos are really helpful. The team will let you know how to send them when they get in touch."),
    _e("insurance_pay", "insurance", ["Will my insurance pay for it?", "Is storm damage covered by insurance?"],
       "Only your insurer can decide what's covered, so it's best to check your policy with them. "
       "I can take your details so the team can arrange an inspection."),
    _e("existing_job", "existing_job", ["When are you starting my job?", "I have a question about my booking"],
       "I can't see job details from here, but I can have the office call you back about your job. Can I take your name?"),
    _e("complaint", "warranty_complaint", ["I want to make a complaint", "My new roof is leaking"],
       "I'm sorry to hear that. Let me take your details so the team can look into it as a priority."),
    _e("hiring", "hiring", ["Are you hiring?", "Do you have any vacancies?"],
       "Thanks for your interest. I'll pass your name and number to the team so they can get in touch."),
    _e("sales", "sales_spam", ["I'd like to offer you our services", "We do marketing for roofers"],
       "Thanks. I'll pass your details to the team, and they'll be in touch if it's of interest."),
]

PACK = _FACTS + _SERVICES + _PRICES + _GENERAL
# the starter answers any business can use (how to reach it, when it's open, how to pay, who's speaking): the only ones
# written for a business that isn't a roofer (bank.rebuild_bank)
GENERAL_KEYS = {"phone", "email", "address", "reviews", "years", "who", "bot", "hours", "payment", "book", "hiring"}


# ---------- the owner's own services (anything typed in that isn't in SERVICES) ----------

def custom_key(name):
    """'Solar panel cleaning' -> 'x_solar_panel_cleaning' (the key its price range is saved under)."""
    return "x_" + "_".join(re.findall(r"[a-z]+", name.lower()))[:40]


def custom_services(fields):
    return [s for s in (_value(fields, "services_offered") or []) if s not in SERVICES]


def custom_entries(fields):
    """Answer Bank entries for the owner's own services, built like the starter ones."""
    out = []
    for name in custom_services(fields):
        key, say = custom_key(name), name.lower()
        if key == "x_":
            continue
        out.append(_e(f"svc_{key}", "quote", [f"Do you do {say}?", f"Can you help with {say}?", f"Do you offer {say}?"],
                      f"Yes, we do {say}. Would you like me to arrange a {{v_quote}}?", service=name))
        out.append(_e(f"price_{key}", "price", [f"How much is {say}?", f"How much do you charge for {say}?"],
                      f"As a guide, the price for {say} is usually {{price_ranges.{key}}}, and the final price is confirmed after we've "
                      f"seen the property. Would you like a {{v_quote}}?"))
    return out

# ---------- template filling ----------

_PH = re.compile(r"\{([a-z_]+(?:\.[a-z_]+)?)\}")


def _value(fields, key):
    v = fields.get(key)
    if isinstance(v, dict) and "value" in v and ("origin" in v or "confidence" in v):
        v = v["value"]  # a profile Field
    return v


def _blank(v):
    return v is None or v == "" or v == [] or v == {} or (isinstance(v, str) and not v.strip())


def join_list(items):
    items = [str(i).strip() for i in items if str(i).strip()]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _format(key, v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if key == "services_not_offered" and isinstance(v, list):   # "we don't do X or Y"
        items = [str(i).strip() for i in v if str(i).strip()]
        return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1]
    if key == "services_offered" and isinstance(v, list):
        return join_list(SERVICES[s][0].lower() if s in SERVICES else (s[:1].lower() + s[1:] if s[1:2].islower() else s) for s in v)
    if isinstance(v, list):
        return join_list(v)
    s = str(v).strip().rstrip(".")
    if key == "years_in_business" and s.isdigit():
        return f"{s} years"
    if key == "callback_minutes" and s.isdigit():
        return f"{s} minutes"
    return s


def vocab(region, word):
    return VOCAB.get(region, VOCAB["uk"]).get(word, word)


def placeholder(key, fields, region):
    """-> filled text or None when blank."""
    if key.startswith("v_"):
        word = key[2:]
        if word.endswith("_cap"):
            return vocab(region, word[:-4]).capitalize()
        return vocab(region, word)
    if "." in key:
        base, sub = key.split(".", 1)
        m = _value(fields, base)
        v = m.get(sub) if isinstance(m, dict) else None
        return None if _blank(v) else _format(sub, v)
    v = _value(fields, key)
    if _blank(v) or isinstance(v, bool):
        return None
    return _format(key, v)


# profile fields the owner writes as a phrase or sentence (lower-cased when they land mid-sentence)
_SENTENCE_KEYS = {"job_duration", "lead_time", "quote_process", "deposit", "weather_policy", "callout_fee", "finance",
                  "payment_methods", "cleanup_policy", "insurance_claims_help", "outside_area_policy", "warranty_workmanship",
                  "warranty_manufacturer", "liability_insurance", "service_radius", "emergency_hours", "permits", "price_ranges"}


def fill_template(text, fields, region):
    """Fill {placeholders}; -> str, or None if any placeholder is blank."""
    missing = False

    def sub(m):
        nonlocal missing
        v = placeholder(m.group(1), fields, region)
        if v is None:
            missing = True
            return ""
        # owner text that's a sentence ("Most re-roofs take 2 to 4 days") dropped mid-sentence:
        # "As a guide, most re-roofs take…", but leave names and codes ("Leeds", "NFRC") alone
        before = m.string[:m.start()].rstrip()
        if m.group(1).split(".")[0] in _SENTENCE_KEYS and before and before[-1] not in ".!?:" \
                and v[:1].isupper() and v[1:2].islower():
            v = v[0].lower() + v[1:]
        after = m.string[m.end():]
        if m.group(1).split(".")[0] in _SENTENCE_KEYS and v and v[-1] not in ".!?" and (not after.strip() or re.match(r"\s+[A-Z]", after)):
            v += "."                                    # the owner's words end our sentence: "…within 48 hours. Would you like…"
        return v

    def article(m):  # "a {v_quote}" -> "an estimate" in the US
        word = placeholder(m.group(2), fields, region) or ""
        return ("an " if word[:1].lower() in "aeiou" and word else m.group(1)) + "{" + m.group(2) + "}"

    text = re.sub(r"\b([Aa] )\{(v_\w+)\}", article, text)
    out = _PH.sub(sub, text)
    if missing:
        return None
    out = re.sub(r"\s+", " ", out).strip()
    if out and out[0].islower() and not out[1:2].isupper():
        out = out[0].upper() + out[1:]
    return out or None


def required_fields(entry):
    keys = set(_PH.findall(entry["answer"] + " " + " ".join(entry["questions"])))
    return sorted(k for k in keys if not k.startswith("v_"))


def render_entry(entry, fields, region):
    """-> {"questions", "answer", "source_ids"} or None when the entry doesn't apply to this profile."""
    for k, want in (entry.get("when") or {}).items():
        if _value(fields, k) is not want:
            return None
    svc = entry.get("service")
    if svc and svc not in (_value(fields, "services_offered") or []):
        return None
    for key in entry.get("unless") or []:
        if placeholder(key, fields, region) is not None:
            return None
    answer = fill_template(entry["answer"], fields, region)
    questions = [fill_template(q, fields, region) for q in entry["questions"]]
    if answer is None or any(q is None for q in questions):
        return None
    return {"questions": questions, "answer": answer,
            "source_ids": [k.split(".")[0] for k in required_fields(entry)] + list((entry.get("when") or {}))
            + (["services_offered"] if svc and "services_offered" not in required_fields(entry) else [])}


# ---------- service area check ----------

_UK_PC = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})?\b", re.I)
_US_ZIP = re.compile(r"\b(\d{5})(?:-\d{4})?\b")


def find_postcode(text, region):
    """-> normalised postcode / ZIP found in text, or None."""
    if region == "us":
        m = _US_ZIP.search(text)
        return m.group(1) if m else None
    for m in _UK_PC.finditer(text):
        out, inward = m.group(1).upper(), (m.group(2) or "").upper()
        if inward or re.fullmatch(r"[A-Z]{1,2}\d{1,2}", out):  # full postcode, or a district like LS6
            if out in {"A1", "M1", "M25"} and not inward:  # roads, not districts
                continue
            return f"{out} {inward}".strip()
    return None


# Specific things a visitor can ask about. If the question names one, a matched answer must mention
# it (or a synonym), otherwise the match is a near-miss: "conservatory roof" is not "skylights".
# Stems: matched against word starts, so "insur" covers insured/insurance.
_TERM_SYNONYMS = {
    "conservator": ["conservator"], "solar": ["solar"], "sweep": ["sweep"], "garage": ["garage"],
    "shed": ["shed"], "carport": ["carport"], "porch": ["porch"], "extension": ["extension"],
    "dormer": ["dormer"], "asbestos": ["asbestos"], "insulat": ["insulat"], "loft": ["loft"],
    "cladding": ["cladding"], "render": ["render"], "paint": ["paint"], "window": ["window", "velux", "skylight"],
    "velux": ["velux", "skylight", "roof window"], "skylight": ["skylight", "velux", "roof window", "roof light"],
    "chimney": ["chimney"], "lead": ["lead"], "flat": ["flat", "epdm", "grp", "felt", "rubber"],
    "slate": ["slate"], "thatch": ["thatch"], "metal": ["metal"], "shingle": ["shingle"],
    "fascia": ["fascia", "roofline"], "soffit": ["soffit", "roofline"], "bargeboard": ["bargeboard", "roofline"],
    "gutter": ["gutter"], "downpipe": ["downpipe", "downspout"], "downspout": ["downspout", "downpipe"],
    "guard": ["guard", "mesh", "brush"], "moss": ["moss"], "clean": ["clean", "moss", "wash"],
    "insured": ["insured", "liability"], "insur": ["insur"], "licen": ["licen"], "accredit": ["accredit", "credential", "member", "certif"],
    "warrant": ["warrant", "guarantee"], "guarantee": ["guarantee", "warrant"], "financ": ["financ"],
    "commercial": ["commercial"], "emergenc": ["emergenc", "leak", "urgent"], "storm": ["storm", "wind", "hail"],
    "scaffold": ["scaffold"], "skip": ["skip", "waste", "rubbish"], "drone": ["drone"], "survey": ["survey", "inspect"],
}
_TERM_RE = re.compile(r"\b(" + "|".join(sorted(_TERM_SYNONYMS, key=len, reverse=True)) + r")\w*", re.I)


def key_terms(text):
    return {m.group(1).lower() for m in _TERM_RE.finditer(text)}


def covers(entry, terms):
    """Does a bank entry's wording cover every specific term the visitor used?"""
    if not terms:
        return True
    hay = " ".join([entry.get("answer", "")] + list(entry.get("questions") or [])).lower()
    return all(any(re.search(r"\b" + re.escape(s), hay) for s in _TERM_SYNONYMS[t]) for t in terms)


def asked_place(text):
    """'Do you cover Bristol?' -> 'Bristol'."""
    m = re.search(r"\b(?:cover|serve|work in|come to|go to|travel to|service|out to|operate in|based in|in)\s+"
                  r"((?:[A-Z][\w'-]+)(?:[ -](?:upon|on|under|in|[A-Z][\w'-]+))*)", text)
    if m and m.group(1).lower() not in {"my", "the", "your", "this", "i"} and not re.match(r"i'?m\b|i am\b|it\b|we\b|we'?re\b", m.group(1), re.I):
        return m.group(1)
    return None
