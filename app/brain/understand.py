"""Reading what the customer meant, before the brain decides what to say (pure rules, no model calls).

- normalise():     texting slang and common misspellings -> plain words ("hw much 4 guttr cleanin" -> "how much for
                   gutter cleaning"), so matching works on what they meant.
- gibberish():     keyboard mash, emoji or punctuation only.
- topic_of():      the service and what about it (price, how long, how soon, guarantee, do you do it) a message is on.
- resolve():       a short follow-up ("and for gutters?", "how much is it?", "how long does that take?") rewritten into
                   a full question using the topic so far.
- split():         two questions in one message -> the two questions.
- looks_like_name(), goodbye(), meta_question(), yes()/no(): small reply classifiers for the details flow.
"""
import difflib
import re

from ..industry import roofing_guttering as pack

# ---------- normalising ----------

_SLANG = {
    "hw": "how", "hiw": "how", "howmuch": "how much", "wat": "what", "wot": "what", "wht": "what", "whats": "what's",
    "u": "you", "ya": "you", "yu": "you", "ur": "your", "r": "are", "cn": "can", "cud": "could", "wud": "would",
    "pls": "please", "plz": "please", "thx": "thanks", "ty": "thanks", "tnx": "thanks", "cheers": "thanks",
    "abt": "about", "bc": "because", "cuz": "because", "coz": "because", "dont": "don't", "cant": "can't",
    "wont": "won't", "doesnt": "doesn't", "isnt": "isn't", "im": "I'm", "ive": "I've", "id": "I'd", "tmrw": "tomorrow",
    "tmr": "tomorrow", "2moro": "tomorrow", "2day": "today", "asap": "as soon as possible", "msg": "message",
    "num": "number", "no.": "number", "nr": "number", "pic": "picture", "pics": "pictures", "info": "information",
    "m8": "", "mate": "", "bruv": "", "lol": "", "pls.": "please",
}
# words the brain keys on, for fixing near-miss spellings ("guttr", "cleanin", "chimny")
_VOCAB = ["gutter", "gutters", "guttering", "cleaning", "clean", "roof", "roofs", "roofing", "repair", "repairs",
          "leak", "leaking", "leaks", "chimney", "quote", "estimate", "price", "prices", "cost", "inspection", "survey",
          "fascia", "fascias", "soffit", "soffits", "skylight", "skylights", "velux", "moss", "flat", "tiles", "slates",
          "shingles", "downpipe", "downpipes", "downspout", "downspouts", "guards", "insurance", "storm", "damage",
          "emergency", "warranty", "guarantee", "replacement", "replace", "available", "tomorrow", "weekend",
          "saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "booking", "appointment"]


def normalise(text):
    """Plain words for matching. Case and anything we don't recognise are kept as typed."""
    if not text:
        return text
    out = []
    for tok in re.findall(r"\S+", text):
        core = re.sub(r"^[^\w£$€]+|[^\w']+$", "", tok)
        low = core.lower()
        lead, tail = tok[:tok.find(core)] if core and core in tok else "", tok[tok.find(core) + len(core):] if core and core in tok else ""
        if low == "ur":   # "ur open sundays?" = you're; "ur number" = your
            nxt = text[text.find(tok) + len(tok):].split()[:1]
            out.append(lead + ("you're" if nxt and nxt[0].lower() in ("open", "available", "free", "closed", "busy", "able", "based", "local") else "your") + tail)
            continue
        if low in _SLANG:
            rep = _SLANG[low]
            if rep:
                out.append(lead + rep + tail)
            elif tail.strip():
                out.append(tail.strip())
            continue
        if low == "4" and out and out[-1].lower().rstrip("?.,!") in ("much", "price", "cost", "quote", "money"):
            out.append("for" + tail)
            continue
        if len(low) >= 4 and low.isalpha() and low not in _VOCAB and low not in _REAL_WORDS:
            m = difflib.get_close_matches(low, _VOCAB, n=1, cutoff=0.84)
            if m and abs(len(m[0]) - len(low)) <= 2:
                out.append(lead + (m[0].capitalize() if core[:1].isupper() else m[0]) + tail)
                continue
        out.append(tok)
    return re.sub(r"\s+", " ", " ".join(out)).strip() or text


# Real words that sit close to a trade word: never "corrected" ("single garage" is not "shingles garage", and
# "unavailable" must never become "available"). Only misspellings get fixed.
_REAL_WORDS = set("""bleak booming booting clan clearing cleansing cleaving coast cooking damages emergence emplace estate fireplace
float fluttering glittering guard infection injection insertion inspector larking lean leading leaky leaning leaping learning
leasing leaving looking mossy muttering peaking placement priced pricer prince princes princess proof proofing repairer replacer
rice roofy shingle shingled shuttering single singles slate slaking slight sputtering stormy sturdy stuttering surveyor tile
unavailable utter warrant warrants weekender float floats coaster coasts estates""".split())


_DIGIT_WORDS = {"zero": "0", "oh": "0", "o": "0", "nought": "0", "one": "1", "two": "2", "three": "3", "four": "4",
                "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}


def spoken_digits(text):
    """Numbers read out digit by digit, as speech recognition writes them ("zero three zero four nine…",
    "oh seven seven double oh nine…") -> "03049…". Only runs of four or more digit words are joined, so
    "one or two" and "two storey" are left alone."""
    toks = re.findall(r"\S+", text or "")
    out, run = [], []

    def flush():
        digits = "".join(d for _, d in run)
        if len(digits.lstrip("+")) >= 4:
            out.append(digits + (run[-1][0][len(run[-1][0].rstrip(".,?!")):] if run else ""))
        else:
            out.extend(w for w, _ in run)
        run.clear()
    i = 0
    while i < len(toks):
        w = toks[i]
        low = w.lower().strip(".,?!")
        mult = {"double": 2, "triple": 3}.get(low)
        nxt = toks[i + 1].lower().strip(".,?!") if i + 1 < len(toks) else ""
        if mult and nxt in _DIGIT_WORDS:
            run.append((toks[i + 1], _DIGIT_WORDS[nxt] * mult))
            i += 2
            continue
        if low in ("plus", "+") and not run and (nxt in _DIGIT_WORDS or nxt.isdigit()):   # "plus nine two…" = +92…
            flush()
            run.append((w, "+"))
            i += 1
            continue
        if low in _DIGIT_WORDS or (low.isdigit() and (run or len(low) == 1)):
            run.append((w, _DIGIT_WORDS.get(low, low)))
        else:
            flush()
            out.append(w)
        i += 1
    flush()
    return " ".join(out) if out else text


# words that say nothing on their own: speech recognition often hears one of these from a cough, the TV or the
# end of the agent's own audio ("his", "on", "and"). Hesitations ("uh", "so") and yes/no/hi are not here: those mean something.
_FILLER = {"his", "her", "hers", "him", "he", "she", "it", "its", "it's", "on", "in", "at", "of", "to", "for", "from", "by",
           "with", "the", "a", "an", "and", "or", "but", "is", "was", "are", "were", "be", "been", "this", "that", "these",
           "those", "there", "then", "than", "as", "if", "my", "your", "our", "their", "me", "we", "they", "them", "you",
           "i", "up", "off", "out", "into", "too", "very", "just", "um", "uh", "er", "erm", "hmm", "mm",
           "like", "so", "well", "know", "basically", "literally"}      # "Like", "so", "you know": words to fill a pause


def filler_only(text):
    """1-3 words that carry no meaning by themselves ("his", "on the", "and it")."""
    words = re.findall(r"[a-z']+", (text or "").lower())
    return 0 < len(words) <= 3 and all(w in _FILLER for w in words) and not all(w in ("um", "uh", "er", "erm", "hmm", "mm") for w in words)


def gibberish(text):
    """Nothing we could read: emoji or punctuation only, or keyboard mash ("asdfghjkl", "jjjjj"). Letters of any
    alphabet count as words (Urdu, Arabic, Chinese, Hindi…): those are a language, not noise."""
    t = (text or "").strip()
    if not t:
        return True
    if not re.search(r"[^\W\d_]", t) and not re.search(r"\d", t):
        return True                                     # emoji / punctuation only
    letters = re.sub(r"[^A-Za-z]", "", t)
    if not letters:
        return False                                    # another alphabet: foreign_language() deals with it
    words = re.findall(r"[A-Za-z]+", t)
    if len(words) == 1 and len(letters) >= 5:
        w = letters.lower()
        if not re.search(r"[aeiouy]", w) or re.search(r"(.)\1\1\1", w) or \
                any(row in w for row in ("asdf", "sdfg", "dfgh", "fghj", "ghjk", "hjkl", "qwer", "wert", "erty", "zxcv", "xcvb")):
            return True
    return False


# ---------- language: the assistant reads and speaks English only ----------

_SCRIPTS = [("Arabic or Urdu", "؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿"), ("Hindi", "ऀ-ॿ"),
            ("Bengali", "ঀ-৿"), ("Punjabi", "਀-੿"), ("Gujarati", "઀-૿"), ("Tamil", "஀-௿"),
            ("Chinese", "一-鿿㐀-䶿"), ("Japanese", "぀-ヿ"), ("Korean", "가-힯"),
            ("Russian or Ukrainian", "Ѐ-ӿ"), ("Greek", "Ͱ-Ͽ"), ("Hebrew", "֐-׿"), ("Thai", "฀-๿")]
# everyday words that only show up in other languages written in the Latin alphabet
_FOREIGN_WORDS = {
    "Spanish": {"hola", "quiero", "cuánto", "cuanto", "cuesta", "necesito", "por", "favor", "gracias", "usted", "puede", "tejado",
                "canalones", "limpiar", "hablar", "persona", "los", "las", "una", "el", "es", "está", "mi", "qué", "sí"},
    "French": {"bonjour", "je", "voudrais", "vous", "votre", "vos", "merci", "combien", "parler", "une", "personne", "toit", "les",
               "est", "pour", "avec", "oui", "s'il", "plaît", "horaires", "connaître", "suis", "nous"},
    "German": {"hallo", "ich", "möchte", "sie", "bitte", "danke", "wie", "viel", "kostet", "dach", "dachrinne", "sprechen",
               "mit", "einer", "nicht", "und", "ist", "das"},
    "Portuguese": {"olá", "quero", "quanto", "custa", "obrigado", "obrigada", "você", "telhado", "falar", "pessoa", "não", "uma"},
    "Polish": {"dzień", "dobry", "chcę", "ile", "kosztuje", "dach", "dziękuję", "proszę", "rozmawiać", "osobą", "jest", "nie"},
    "Italian": {"ciao", "buongiorno", "vorrei", "quanto", "costa", "grazie", "tetto", "parlare", "persona", "per", "sono"},
}
_ENGLISH_WORDS = {"the", "is", "are", "you", "your", "my", "do", "can", "how", "what", "much", "need", "want", "and", "i",
                  "a", "to", "for", "of", "roof", "gutter", "gutters", "please", "hello", "hi", "it", "we", "this", "that"}


def foreign_language(text):
    """-> the language a message is written in when it isn't English (a best guess, for an honest reply), else None."""
    t = text or ""
    letters = re.findall(r"[^\W\d_]", t)
    if not letters:
        return None
    for name, rng in _SCRIPTS:
        if len(re.findall(f"[{rng}]", t)) >= max(2, len(letters) // 2):
            return name
    words = re.findall(r"[^\W\d_][^\W\d_']*", t.lower())
    if len(words) < 2 or sum(w in _ENGLISH_WORDS for w in words) >= 2:
        return None
    best = max(_FOREIGN_WORDS, key=lambda k: sum(w in _FOREIGN_WORDS[k] for w in words))
    hits = sum(w in _FOREIGN_WORDS[best] for w in words)
    return best if hits >= 2 and hits * 3 >= len(words) else None


# ---------- work the business doesn't do ----------

# other trades people ask a roofer about. Named on their own (no roofing word that would make it a roof job), they
# are not ours: "do you repair boilers?" must not become "yes, we do roof repairs".
_OTHER_TRADES = re.compile(
    r"\b(boilers?|plumb(ing|er|ers)|central heating|radiators?|heat pumps?|air con(ditioning)?|electrician|electrics|rewir\w*|"
    r"kitchens?|bathrooms?|showers?|toilets?|driveways?|patios?|fenc(e|es|ing)|decking|landscap\w*|garden(ing)?|plaster\w*|"
    r"decorat\w*|painting|carpets?|flooring|damp[- ]?proof\w*|pest control|septic|"
    r"windows? cleaning|double glazing|upvc windows|front doors?|garage doors?|loft conversions?|extensions?|swimming pools?)\b", re.I)
_GENERIC_WORDS = {"roof", "roofs", "roofing", "work", "works", "service", "services", "installation", "installations",
                  "install", "installing", "repair", "repairs", "panel", "panels", "job", "jobs", "system", "systems", "fitting"}


def other_trade(text):
    """-> the other trade named ('boilers'), when nothing in the message is roofing or guttering work."""
    m = _OTHER_TRADES.search(text or "")
    if not m or _specific_service(text):
        return None
    return m.group(0).lower()


def excluded_in(text, not_offered):
    """-> the business's "services NOT offered" entries this message names (["solar panels"]), most specific first.
    "solar panels" matches "solar panel installation"; "commercial roofing" matches "commercial roofs"."""
    items = not_offered if isinstance(not_offered, list) else [x.strip() for x in str(not_offered or "").split(",")]
    low, hits = (text or "").lower(), []
    for item in items:
        words = re.findall(r"[^\W\d_]{3,}", str(item or "").lower())
        if not words:
            continue
        key = [w for w in words if w not in _GENERIC_WORDS] or words
        if len(key) == 1 and len(key[0]) <= 4 and key != words:
            key = words                                 # "flat roofing": "flat" alone could be where they live
        if all(re.search(rf"\b{re.escape(w[:max(4, len(w) - 3)])}", low) for w in key):
            hits.append(str(item).strip())
    return hits


_NEGATED_CLAUSE = re.compile(r"^\W*(no,?\s*)?(i|we)\s+(do not|don'?t|dont|do\s+n'?t)\s+(want|need|require)\b"
                             r"(?!\s+(to|you to)\s+(give|share|say|tell|provide|hand))[^.?!]*[.?!,]?\s*", re.I)


def drop_negated(text):
    """'I don't want a quote or a callback. What are your opening hours?' -> 'What are your opening hours?': what they
    say they don't want shouldn't steer the answer. Only when something else is left to answer."""
    t = (text or "").strip()
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", t) if s]
    if len(sentences) < 2:
        return t
    kept = [s for s in sentences if not _NEGATED_CLAUSE.match(s)]
    return " ".join(kept) if kept and len(kept) < len(sentences) else t


def declines_contact(text):
    """'I don't want a quote / a callback / you to call me': stop offering them."""
    return bool(re.search(r"\b(do not|don'?t|dont|no)\b.{0,12}\b(want|need)?\b.{0,12}\b(quote|callback|call ?back|call me|"
                          r"calls?|anyone to call|you to call|to be called)\b", text or "", re.I))


# ---------- topic: which service, and what about it ----------

_ASPECTS = [
    ("price", r"\b(how much|price|prices|cost|costs|charge|charges|rate|rates|expensive|cheap|quote for)\b"),
    ("duration", r"\bhow long\b.{0,30}\b(take|takes|last|job|work|do it)\b|\bhow many (days|hours)\b"),
    ("lead_time", r"\bhow (soon|quickly|fast)\b|\b(when|how soon) (can|could|would) you (start|come|fit|do)\b|\bwaiting list\b"),
    ("warranty", r"\b(warranty|warranties|guarantee|guaranteed|guarantees)\b"),
    ("offer", r"\b(do|can|could) you (do|offer|provide|fit|install|clean|repair|fix|handle|cover)\b"),
]
_REFERS = re.compile(r"^\s*(and|also|what about|how about|same for|plus|then)\b|\b(it|that|this|them|those|one)\b", re.I)


_EXTRA = {"reroof": ["new roof", "whole roof", "roof replacement", "re-roof", "reroof"],
          "gutter_cleaning": ["clean my gutter", "gutter clean", "clear my gutter", "gutters cleaned"],
          "roof_repair": ["roof repair", "repair", "fix", "leak", "tiles", "slates", "shingles"]}


def _specific_service(text):
    """A service named by its own words ("gutter cleaning", "chimney"), not just "repair" / "fix"."""
    low = (text or "").lower()
    if re.search(r"\b(clean|clear|unblock|empty)\w* (out )?(my |the |our )?gutters?\b|\bgutters? (cleaned|cleared|unblocked)\b|"
                 r"\bgutters? (need|needs|want|wants) (a )?(clean|cleaning|clearing|clear out|unblocking)\b", low):
        return "gutter_cleaning"
    for svc, (_label, _cat, kws) in pack.SERVICES.items():
        if any(k in low for k in kws + [x for x in _EXTRA.get(svc, []) if " " in x]):
            return svc
    return None


def service_in(text):
    svc = _specific_service(text)
    if svc:
        return svc
    if _OTHER_TRADES.search(text or ""):     # "repair my boiler": the repair isn't a roof repair
        return None
    low = (text or "").lower()
    for svc, kws in _EXTRA.items():
        if any(k in low for k in kws):
            return svc
    return None


def aspect_in(text):
    for name, pat in _ASPECTS:
        if re.search(pat, text or "", re.I):
            return name
    return None


def topic_of(text):
    return {"service": service_in(text), "aspect": aspect_in(text)}


def resolve(text, topic):
    """A follow-up that leans on the conversation so far -> a full question; anything else -> unchanged.
    "and for gutter cleaning?" after a price question -> "How much is gutter cleaning?";
    "how much is it?" after "Do you do flat roofs?" -> "How much is flat roofing?"."""
    if not topic or len((text or "").split()) > 9:
        return text
    now = topic_of(text)
    svc, aspect = now["service"], now["aspect"]
    refers = bool(_REFERS.search(text))
    has_subject = bool(re.search(r"\b[A-Z][a-z]{2,}\b", text[1:]) or re.search(r"\d", text))   # "York", "LS1", "50 year"
    if has_subject and not refers:
        return text
    if not refers and not (aspect in ("price", "duration", "lead_time", "warranty") and not svc) and not (svc and not aspect):
        return text
    if not svc and _own_subject(text):
        return text       # "Do you charge VAT?", "Does that include scaffolding?": a new question, not the last service again
    svc = svc or topic.get("service")
    aspect = aspect or (topic.get("aspect") if (now["service"] or _REFERS.search(text)) else None)
    if not svc or not aspect or (svc, aspect) == (now["service"], now["aspect"]):
        return text
    if aspect == "offer" and now["aspect"] is None and not now["service"]:
        return text
    return question_for(svc, aspect) or text


_FOLLOW_UP_WORDS = {"how", "much", "price", "prices", "cost", "costs", "charge", "charges", "rate", "rates", "expensive",
                     "cheap", "quote", "long", "take", "takes", "last", "lasts", "job", "work", "soon", "quickly", "fast",
                     "start", "come", "fit", "warranty", "guarantee", "guaranteed", "offer", "provide", "install", "clean",
                     "repair", "fix", "handle", "cover", "roughly", "approximately", "about", "would", "will", "usually",
                     "typically", "normally", "what", "and", "same", "one", "that", "this", "those", "them", "it", "else",
                     "other", "again", "too", "also", "for", "then", "though", "does", "doing", "done", "costing"}


def _own_subject(text):
    """Does a short follow-up bring its own subject ("VAT", "scaffolding")? Then it isn't "the same again"."""
    words = [w for w in re.findall(r"[a-z']{3,}", (text or "").lower())
             if w not in _FOLLOW_UP_WORDS and w not in _NAME_STOP and not w.endswith("'s")]
    return bool(words)


_SHORT = {"reroof": "a new roof", "roof_repair": "a roof repair", "storm_insurance": "storm damage repairs",
          "flat_roofing": "a flat roof", "roofline": "fascias and soffits", "chimney": "chimney work", "skylights": "a skylight",
          "roof_inspection": "a roof inspection", "roof_cleaning": "roof cleaning", "gutter_cleaning": "gutter cleaning",
          "gutter_repair": "a gutter repair", "gutter_install": "new gutters", "gutter_guards": "gutter guards",
          "downpipes": "a downpipe"}


def question_for(svc, aspect):
    say = _SHORT.get(svc) or (pack._say(svc) if svc in pack.SERVICES else svc)
    return {"price": f"How much is {say}?", "duration": f"How long does {say} take?",
            "lead_time": "How soon can you start?", "warranty": "What guarantee do you give?",
            "offer": f"Do you do {say}?"}.get(aspect)


# ---------- two questions in one message ----------

_Q_START = r"(?:how|what|when|where|do|does|can|could|is|are|will|would|who|which|any)"


def split(text):
    """-> the separate questions, or [text] when it's one. Up to three ("Are you a human, what are your hours, and
    how much is gutter cleaning?"); each must read like a question."""
    t = (text or "").strip()
    parts = [p.strip() for p in re.split(r"\?\s+(?=\w)", t) if p.strip()]
    if len(parts) < 2:      # "…, what are your hours, and how much…" / "… and do you cover Leeds?"
        parts = [p.strip() for p in re.split(rf"\s*(?:,\s*(?:and\s+)?|\s+and\s+)(?=(?:also\s+)?{_Q_START}\b)", t, flags=re.I)
                 if p.strip()]
    parts = [re.sub(r"(?i)^(and|also|plus|oh and)[,\s]+", "", p.rstrip("?").strip()) + "?" for p in parts[:3]]
    if len(parts) < 2 or not all(len(p.split()) >= 3 for p in parts):
        return [t]
    if not all(re.match(rf"(?i)(also\s+)?{_Q_START}\b", p) for p in parts[1:]):
        return [t]
    first = parts[0]
    if topic_of(first)["aspect"] or topic_of(first)["service"] or re.search(r"(?i)\b(cover|open|hours|based|human|person|bot|ai)\b", first) \
            or (len(parts) == 3 and re.match(rf"(?i){_Q_START}\b", first)):
        return parts
    return [t]


# ---------- small reply classifiers ----------

_NAME_STOP = {"name", "names", "named", "i", "im", "i'm", "ive", "have", "has", "had", "a", "an", "the", "question", "questions", "you", "your", "we",
              "they", "he", "she", "it", "did", "does", "do", "is", "are", "was", "were", "what", "why", "when", "where",
              "how", "who", "need", "want", "wanted", "can", "could", "would", "will", "about", "with", "for", "from",
              "my", "our", "their", "neighbour", "neighbor", "says", "said", "bad", "roof", "gutter",
              "gutters", "leak", "quote", "call", "me", "please", "no", "nope", "yes", "not", "dont", "don't",
              "that", "this", "there", "here", "just", "ok", "okay", "thanks", "thank", "bye", "hello", "hi", "sorry",
              "wait", "hold", "on", "actually", "anyway", "first", "before", "tell", "ask", "asking", "know", "send",
              "picture", "photo", "photos", "much", "many", "long", "soon", "today", "tomorrow", "of", "to", "in", "at",
              "and", "or", "but", "so", "if", "be", "been", "get", "got", "help", "someone", "anyone", "company",
              "sure", "yeah", "yep", "yup", "great", "fine", "alright", "right", "go", "ahead", "cool", "lovely", "perfect"}


def looks_like_name(text):
    """'Lucy Green', 'it's Lucy', 'my name is Dan Price' -> 'Lucy Green' / 'Lucy' / 'Dan Price'; anything else -> None."""
    t = (text or "").strip().rstrip(".!")
    t = _NAME_FILLER_START.sub("", t)                  # "Like, John" / "um so it's John" -> "John" / "it's John"
    t = _NAME_FILLER_END.sub("", t).strip().rstrip(".!,")   # "John, like" / "John you know" -> "John"
    intro = re.match(r"(?i)^(?:it'?s|i'?m|i am|my name is|my name'?s|name'?s|this is|call me)\s+(.+)$", t)
    body = intro.group(1) if intro else re.sub(r"(?i)^(yes|yeah|sure|ok|okay)[,\s]+", "", t)
    body = _NAME_FILLER_END.sub("", _NAME_FILLER_START.sub("", body)).strip().rstrip(".!,")
    words = body.split()
    if not 0 < len(words) <= 4 or "?" in t:
        return None
    if not all(NAME_WORD.fullmatch(w) for w in words):
        return None
    if any(w.lower().strip(".'") in _NAME_STOP for w in words):
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


# words people fill a pause with around their name (speech recognition writes them down too): never part of the name
_FILLERS = r"(?:like|um+|uh+|er+|erm+|hmm+|mm+|ah+|oh|so|well|yeah|yes|yep|ok|okay|sure|right|alright|basically|actually|you know|i mean)"
_NAME_FILLER_START = re.compile(rf"^(?:\s*{_FILLERS}\b[\s,.…-]*)+", re.I)
_NAME_FILLER_END = re.compile(rf"(?:[\s,.…-]+{_FILLERS})+\s*$", re.I)

# a word of a name in any alphabet: "José", "García", "O'Neil", "Anne-Marie", "李明", "محمد"
NAME_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[.'’-](?=[^\W\d_]))*\.?")


_BYE = re.compile(r"^\s*(ok(ay)?[\s,!.]*)?(thanks?( you)?|cheers|ta)?[\s,!.]*(bye|goodbye|good bye|see (you|ya)|that'?s (all|it)|"
                  r"all good|that'?s everything|nothing else|no(pe)?,? (that'?s|thats) (all|it|fine)|have a (good|nice) (day|one))"
                  r"[\s!.,]*(thanks?( you)?|for now|then)?[\s!.]*$", re.I)
_META_Q = re.compile(r"^\s*(hi[,\s]*|hello[,\s]*|so[,\s]*|and[,\s]*|okay[,\s]*|ok[,\s]*|right[,\s]*)*(i (have|got|'?ve got) (a|another|one more) (quick )?(question|thing)|"
                     r"can i ask (you )?(something|a question|you something|another (one|question))|(a |one )?(quick|other|another|more|last|next) question"
                     r"( is| for you)?( that| then)?|one (more )?(question|thing)|question for you|i (want|wanted|would like) to ask( you)?( something)?)[\s?.!,]*$", re.I)


_BYE_PARTS = r"(ok(ay)?|thanks?( you)?( so much| very much)?|thank u|cheers|ta|bye( bye)?|goodbye|good bye|see (you|ya)( later)?|" \
             r"that'?s (all|it|everything)|thats (all|it|everything)|all good|nothing else|no( more)?|nope|i'?m (good|fine|done)|" \
             r"have a (good|nice|great) (day|one|evening)|for now|then|great|perfect|lovely|brilliant)"
_BYE_WORD = re.compile(r"\b(bye|goodbye|good bye|see (you|ya)|that'?s (all|it|everything)|thats (all|it|everything)|nothing else|"
                       r"i'?m (done)|have a (good|nice|great) (day|one|evening))\b", re.I)


def goodbye(text):
    """'thanks, bye', 'that's all thanks bye', 'ok cheers, that's everything': only goodbye words, at least one real goodbye."""
    t = (text or "").lower().strip()
    if not _BYE_WORD.search(t):
        return False
    rest = re.sub(_BYE_PARTS, " ", t)
    return not re.sub(r"[\s,.!:)(-]+", "", rest)


def meta_question(text):
    """'I have a question' / 'can I ask something': they're about to ask, there's nothing to answer yet."""
    return bool(_META_Q.match(text or ""))
