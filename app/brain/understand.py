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
        if len(low) >= 4 and low.isalpha() and low not in _VOCAB:
            m = difflib.get_close_matches(low, _VOCAB, n=1, cutoff=0.84)
            if m and abs(len(m[0]) - len(low)) <= 2:
                out.append(lead + (m[0].capitalize() if core[:1].isupper() else m[0]) + tail)
                continue
        out.append(tok)
    return re.sub(r"\s+", " ", " ".join(out)).strip() or text


def gibberish(text):
    """Nothing we could read: emoji or punctuation only, or keyboard mash ("asdfghjkl", "jjjjj")."""
    t = (text or "").strip()
    if not t:
        return True
    letters = re.sub(r"[^A-Za-z]", "", t)
    if not letters and not re.search(r"\d", t):
        return True                                     # emoji / punctuation only
    words = re.findall(r"[A-Za-z]+", t)
    if len(words) == 1 and len(letters) >= 5:
        w = letters.lower()
        if not re.search(r"[aeiouy]", w) or re.search(r"(.)\1\1\1", w) or \
                any(row in w for row in ("asdf", "sdfg", "dfgh", "fghj", "ghjk", "hjkl", "qwer", "wert", "erty", "zxcv", "xcvb")):
            return True
    return False


# ---------- topic: which service, and what about it ----------

_ASPECTS = [
    ("price", r"\b(how much|price|prices|cost|costs|charge|charges|rate|rates|expensive|cheap|quote for)\b"),
    ("duration", r"\bhow long\b.{0,30}\b(take|takes|last|job|work|do it)\b|\bhow many (days|hours)\b"),
    ("lead_time", r"\bhow (soon|quickly|fast)\b|\b(when|how soon) (can|could|would) you (start|come|fit|do)\b|\bwaiting list\b"),
    ("warranty", r"\b(warranty|warranties|guarantee|guaranteed|guarantees)\b"),
    ("offer", r"\b(do|can|could) you (do|offer|provide|fit|install|clean|repair|fix|handle|cover)\b"),
]
_REFERS = re.compile(r"^\s*(and|also|what about|how about|same for|plus|then)\b|\b(it|that|this|them|those|one)\b", re.I)


def service_in(text):
    low = (text or "").lower()
    if re.search(r"\b(clean|clear|unblock|empty)\w* (out )?(my |the |our )?gutters?\b|\bgutters? (cleaned|cleared|unblocked)\b|"
                 r"\bgutters? (need|needs|want|wants) (a )?(clean|cleaning|clearing|clear out|unblocking)\b", low):
        return "gutter_cleaning"
    extra = {"reroof": ["new roof", "whole roof", "roof replacement", "re-roof", "reroof"],
             "gutter_cleaning": ["clean my gutter", "gutter clean", "clear my gutter", "gutters cleaned"],
             "roof_repair": ["roof repair", "repair", "fix", "leak", "tiles", "slates", "shingles"]}
    for svc, (_label, _cat, kws) in pack.SERVICES.items():
        if any(k in low for k in kws + [x for x in extra.get(svc, []) if " " in x]):
            return svc
    for svc, kws in extra.items():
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
    svc = svc or topic.get("service")
    aspect = aspect or (topic.get("aspect") if (now["service"] or _REFERS.search(text)) else None)
    if not svc or not aspect or (svc, aspect) == (now["service"], now["aspect"]):
        return text
    if aspect == "offer" and now["aspect"] is None and not now["service"]:
        return text
    return question_for(svc, aspect) or text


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
    """-> the separate questions, or [text] when it's one. At most two; each must read like a question."""
    t = (text or "").strip()
    parts = [p.strip() for p in re.split(r"\?\s+(?=\w)", t) if p.strip()]
    if len(parts) < 2:
        m = re.search(rf"^(.{{8,}}?)\s*(?:,\s*)?\band\s+(?=(?:also\s+)?{_Q_START}\b)(.{{8,}})$", t, re.I)
        parts = [m.group(1), m.group(2)] if m else [t]
    parts = [re.sub(r"(?i)^(and|also|plus|oh and)[,\s]+", "", p.rstrip("?").strip()) + "?" for p in parts[:2]]
    if len(parts) == 2 and all(len(p.split()) >= 3 for p in parts) and re.match(rf"(?i)(also\s+)?{_Q_START}\b", parts[1]) \
            and (topic_of(parts[0])["aspect"] or topic_of(parts[0])["service"] or re.search(r"(?i)\b(cover|open|hours)\b", parts[0])):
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
    intro = re.match(r"(?i)^(?:it'?s|i'?m|i am|my name is|my name'?s|name'?s|this is|call me)\s+(.+)$", t)
    body = intro.group(1) if intro else re.sub(r"(?i)^(yes|yeah|sure|ok|okay)[,\s]+", "", t)
    words = body.split()
    if not 0 < len(words) <= 4 or "?" in t:
        return None
    if not all(re.fullmatch(r"[A-Za-z][A-Za-z'.-]*", w) for w in words):
        return None
    if any(w.lower().strip(".'") in _NAME_STOP for w in words):
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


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
