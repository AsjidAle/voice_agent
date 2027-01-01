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

from app.models.industry import roofing_guttering as pack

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
    "wata": "water", "watr": "water", "wter": "water", "comin": "coming", "thru": "through", "pourin": "pouring",
    "drippin": "dripping", "gettin": "getting", "celing": "ceiling", "cieling": "ceiling", "ceilin": "ceiling",
    "mch": "much", "cancle": "cancel", "wrk": "work", "doez": "does", "anytym": "any time",
    "sum1": "someone", "some1": "someone", "sumone": "someone", "any1": "anyone", "tonite": "tonight", "2nite": "tonight",
}
# words the brain keys on, for fixing near-miss spellings ("guttr", "cleanin", "chimny")
_VOCAB = ["gutter", "gutters", "guttering", "cleaning", "clean", "roof", "roofs", "roofing", "repair", "repairs",
          "leak", "leaking", "leaks", "chimney", "quote", "estimate", "price", "prices", "cost", "inspection", "survey",
          "fascia", "fascias", "soffit", "soffits", "skylight", "skylights", "velux", "moss", "flat", "tiles", "slates",
          "shingles", "downpipe", "downpipes", "downspout", "downspouts", "guards", "insurance", "storm", "damage",
          "emergency", "warranty", "guarantee", "replacement", "replace", "available", "tomorrow", "weekend",
          "saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "booking", "appointment",
          "website", "websites", "shopify", "wordpress", "squarespace", "calendar", "subscription"]


_NAMING = re.compile(r"\b(?:my name is|my name'?s|name is|name'?s|call me|this is)(?:\s+\S+)?\s*$", re.I)


def normalise(text, as_typed=False):
    """Plain words for matching. Case and anything we don't recognise are kept as typed.

    Only ordinary words are changed: never someone's name or a place ("Chris Leake" is not "Chris Leak", "Frida" is
    not "Friday", "Ty" is not "thanks"). So a Capitalised word in the middle of a message keeps its spelling, the
    words after "my name is" are left alone, and with `as_typed` (the reply to "Can I take your name?", "what's the
    address?") a short answer isn't touched at all and a longer one only has its slang put right."""
    if not text:
        return text
    out = []
    toks = re.findall(r"\S+", text)
    as_typed = as_typed and "?" not in text             # a question asked instead of the answer is read as usual
    if as_typed and len(toks) <= 5:
        return text
    # "Guttr Cleanin Price" / "HOW MUCH FOR GUTTR CLEANIN": Title Case or capitals throughout, so capitals mark no names
    shouting = len(toks) >= 3 and all(t[:1].isupper() for t in toks if t[:1].isalpha())
    for n, tok in enumerate(toks):
        core = re.sub(r"^[^\w£$€]+|[^\w']+$", "", tok)
        low = core.lower()
        lead, tail = tok[:tok.find(core)] if core and core in tok else "", tok[tok.find(core) + len(core):] if core and core in tok else ""
        if _NAMING.search(" ".join(toks[max(0, n - 4):n])):                  # "my name is ty leake": as they wrote it
            out.append(tok)
            continue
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
        proper = n > 0 and core[:1].isupper() and core[1:].islower() and not shouting
        if len(low) >= 4 and low.isalpha() and low not in _VOCAB and low not in _REAL_WORDS and not (as_typed or proper):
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


# Digits as speech recognition mishears them. Only counted beside digits it heard properly ("three or four").
_DIGIT_MAYBE = {"or": "0", "of": "0", "ho": "0", "to": "2", "too": "2", "do": "2", "tu": "2", "for": "4", "fore": "4", "ate": "8",
                "tree": "3", "free": "3", "won": "1", "nein": "9", "sex": "6", "sicks": "6"}
_DIGIT_FILL = {"plus", "and", "then", "uh", "um", "er", "erm", "my", "number", "is", "it's", "its", "the", "a", "dash",
               "hyphen", "space", "ok", "okay", "so", "yes", "yeah", "sorry"}


def heard_digits(text):
    """A phone number, or a piece of one, said digit by digit on a call, however roughly it was heard ("plus nine do
    three or four three o three", "three or four", "one, triple two one") -> "+923043034", "304", "12221". None when
    it isn't mostly digits: at least two heard for sure, and hardly any other words."""
    toks = re.findall(r"[A-Za-z']+|\d+|\+", text or "")
    out, sure, other, plus, mult = [], 0, 0, False, 1
    for i, w in enumerate(toks):
        low = w.lower()
        if low in ("double", "triple"):
            mult = 2 if low == "double" else 3
            continue
        d = None
        if low.isdigit():
            d, sure = low, sure + len(low)
        elif low in _DIGIT_WORDS:
            d, sure = _DIGIT_WORDS[low], sure + 1
        elif low in _DIGIT_MAYBE:
            d = _DIGIT_MAYBE[low]
        elif low in ("plus", "+"):
            if not out:
                plus = True
            elif len("".join(out)) <= 4:
                # Caller stumbled and restarted from the country code ("plus one si uh plus one 3 2 3...")
                out.clear()
                sure = other = 0
                plus = True
        elif low not in _DIGIT_FILL:
            other += 1
        if d is not None:
            out.append(d * mult)
        mult = 1
    digits = "".join(out)
    if sure < 2 or other > sure // 3 or not digits:
        return None
    return ("+" if plus else "") + digits


def spelled(text):
    """Letters and digits given a piece at a time, as a postcode is read out on a call ("L S one four A B",
    "b d 1 1 a a", "LS 14 AB") -> joined ("LS14AB", "BD11AA"). Only runs of three or more pieces with both a letter
    and a digit among them, so "I need a quote" and "2 or 3" are left alone. Use it only where a postcode is
    expected: "UK 24 7" would join too."""
    toks = re.findall(r"\S+", text or "")
    out, run = [], []

    def piece(w, low):
        if len(low) == 1 and low.isalnum():
            return low.upper()                           # "L", "4"
        if low.isdigit() and len(low) <= 2:
            return low                                   # "14"
        if len(low) <= 3 and low.isalnum() and re.search(r"\d", low) and re.search(r"[a-z]", low):
            return low.upper()                           # "4AB", "LS1"
        if len(low) == 2 and low.isalpha() and w.strip(".,?!").isupper():
            return low.upper()                           # "LS", "AB" (capitals: "it", "is" are words)
        if run and low in _DIGIT_WORDS and low != "o":
            return _DIGIT_WORDS[low]                     # "one four"; "oh" is a nought here, "O" a letter
        return None

    def flush():
        joined = "".join(c for _, c in run)
        if len(run) >= 3 and re.search(r"[A-Z]", joined) and re.search(r"\d", joined):
            out.append(joined + run[-1][0][len(run[-1][0].rstrip(".,?!")):])
        else:
            out.extend(w for w, _ in run)
        run.clear()
    for w in toks:
        c = piece(w, w.lower().strip(".,?!"))
        if c is None:
            flush()
            out.append(w)
        else:
            run.append((w, c))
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
    if re.search(r"\d", text or ""):
        return False                                    # "it's 02445", "at 5": a number is an answer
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


# A second, wider look for when nothing else has answered (questions.fallback): one plain word of another language is
# enough in a short message ("merhaba", "kya aap roof repair karte hain"). Never tried first: "price kya hai" is still
# a price question, and gets the price.
_OTHER_LANGUAGES = {
    "Spanish": "hola quiero cuánto cuanto cuesta necesito necesitamos gracias usted puede tejado techo hablar hablan hablas buenos "
               "días dias buenas tardes noches tengo precio ayuda español espanol donde dónde estoy pero también muy señor quisiera "
               "gotera presupuesto ustedes tienen hacen gratis hay es una prueba funciona",
    "French": "bonjour bonsoir salut voudrais merci combien parler toit toiture oui plaît plait avez êtes etes suis nous besoin devis "
              "fuite prix français francais pouvez parlez aujourd'hui j'ai est que ça ca marche gratuit essai une vous je",
    "German": "hallo ich möchte mochte bitte danke kostet dach sprechen nicht guten morgen haben brauche können konnen wir eine einen "
              "angebot deutsch wieviel preis hilfe sie gibt es testversion kostenlos kostet das ist und wie",
    "Portuguese": "olá ola quero quanto custa obrigado obrigada você voce vocês voces telhado falar não nao preciso tarde orçamento "
                  "orcamento português portugues preço preco tenho fazem",
    "Italian": "ciao buongiorno buonasera vorrei costa grazie tetto parlare sono prezzo bisogno preventivo italiano potete avete aiuto",
    "Dutch": "goedemorgen goedendag goedemiddag graag hoeveel dak bedankt dank alstublieft spreken kunt heeft hebben wij prijs "
             "nederlands offerte ik wat kost het een gratis proefperiode werkt",
    "Turkish": "merhaba selam teşekkürler tesekkurler tesekkur kadar fiyat lütfen lutfen çatı istiyorum nasıl nasil evet hayır "
               "yardım yardim türkçe turkce musunuz",
    "Indonesian or Malay": "halo selamat pagi siang terima kasih berapa harga saya ingin tolong tidak atap bocor apakah anda kami "
                           "bahasa boleh ada percuma percubaan gratis",
    "Tagalog": "kumusta kamusta magkano salamat ako gusto kailangan bubong meron kayo paano hindi opo",
    "Vietnamese": "xin chào chao cảm ơn nhiêu nhieu giá tôi muốn cần mái nhà không khong bạn",
    "Urdu or Hindi": "kya hai hain aap kaise kese kitna kitne kitni chahiye mujhe muje karna karte karo nahi nahin haan shukriya "
                     "dhanyavad namaste assalam walaikum kab kahan kaun kyun bhai mera meri hamara chhat paisa paise batao bataiye "
                     "sakta sakte hoga theek thik acha accha bohat bahut liye raha rahi karwana lagwana",
    "Swahili": "habari jambo asante karibu bei gani ninahitaji nataka ndiyo hapana tafadhali mnaweza",
    "Arabic": "marhaba shukran kayf kifak inshallah habibi mumkin momken samaht areed ureed bikam",
}
_OTHER_LANGUAGES = {k: set(v.split()) for k, v in _OTHER_LANGUAGES.items()}
_PLAIN_ENGLISH = _ENGLISH_WORDS | set(
    "in on at with from about have has was were will would could should not no yes ok okay there here when where why who which "
    "price cost quote call phone number email name address help repair fix leak leaking new old get got me us our they them he she "
    "be been am if or but so just like any some more one two time day today tomorrow now thanks thank bye".split())


def foreign_words(text):
    """-> the language of a message that is mostly not English, by its everyday words, else None."""
    words = re.findall(r"[^\W\d_][^\W\d_']*", (text or "").lower())
    if not words or len(words) > 30:
        return None
    best = max(_OTHER_LANGUAGES, key=lambda k: sum(w in _OTHER_LANGUAGES[k] for w in words))
    hits = sum(w in _OTHER_LANGUAGES[best] for w in words)
    english = sum(w in _PLAIN_ENGLISH for w in words)
    if not hits or english > hits:
        return None
    return best if hits >= 2 or len(words) <= 3 or hits * 3 >= len(words) else None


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


# "water is pouring into my kitchen", "rain coming into the bathroom": the room is where the water is, not the job
_ROOM = re.compile(r"\b(kitchens?|bathrooms?|toilets?)\b", re.I)
_WATER_IN = re.compile(r"\b(roof|ceiling|loft|attic|rain\w*|chimney|skylight)\b|"
                       r"\b(water|wet)\b.{0,25}\b(coming|pouring|dripping|getting|running|leaking|gushing|streaming)\b.{0,10}"
                       r"\b(in|into|through|down)\b|\b(pouring|dripping|gushing|streaming|flooding|coming|leaking) (in|into|through)\b", re.I)
# "my shower is leaking", "the kitchen tap is dripping", "burst pipe": water, but a plumber's job
_PLUMBING_LEAK = re.compile(
    r"\b(my|the|our|a|kitchen|bathroom|upstairs|downstairs) (tap|faucet|sink|shower|toilet|cistern|boiler|radiator|washing machine|"
    r"dishwasher|bath|bathtub|water heater|hot water tank)\b.{0,25}\b(leak\w*|drip\w*|burst|flood\w*|overflow\w*)\b|"
    r"\b(leak\w*|drip\w*|burst)\b.{0,20}\b(tap|faucet|sink|toilet|cistern|boiler|radiator|washing machine|dishwasher|bathtub|"
    r"water heater)\b|\bburst (water )?pipes?\b|\b(water )?pipes? (has |have |is |are |just )?burst\b", re.I)
_ROOF_PART = re.compile(r"\b(roofs?|ceilings?|loft|attic|gutter\w*|rain\w*|chimney|skylight|downpipes?|flashing|tiles?|slates?)\b", re.I)


def other_trade(text):
    """-> the other trade named ('boilers'), when nothing in the message is roofing or guttering work."""
    t = text or ""
    if _PLUMBING_LEAK.search(t) and not _ROOF_PART.search(t):
        return "plumbing"
    m = _OTHER_TRADES.search(t)
    if not m or _specific_service(t):
        return None
    if _ROOM.fullmatch(m.group(0)) and _WATER_IN.search(t) and not _OTHER_TRADES.search(_ROOM.sub(" ", t)):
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


# ---------- nothing to do with the business ----------
# Asked of any chat window sooner or later: jokes, the weather, sport, politics, sums, trivia, errands. Answered with
# one polite line (never the AI, a callback offer or a note for the owner). Only what is plainly none of a business's
# business: anything that could be about the job or the company goes on to the normal steps.
_OFF_TOPIC = re.compile(
    r"\b(tell|say|give) (me |us )?(a |another |something )?(joke|funny|riddle|story|secret|fun fact|poem)\b|"
    r"\b(write|compose|make|create|generate) (me |us )?(a |an |some )?(poem|song|story|essay|haiku|limerick|rap|cover letter|cv|resume)\b|"
    r"\bwrite (me )?(some |a )?(python|javascript|java|sql|html|code)\b|\b(sing|play) (me |us )?(a |some )?(song|music|tune)\b|"
    r"\bcan you (sing|dance|rap|play music)\b|\bwhat'?s the weather\b|\bweather (like|forecast)\b|"
    r"\b(will|is) it (going to |gonna )?(rain|snow|be sunny)\b|\bwho (won|is winning|will win|scored)\b|"
    r"\b(do you (like|watch|follow|support)|what do you think (of|about)) (football|soccer|cricket|rugby|basketball|baseball|"
    r"the match|the game|trump|biden|politics|the election|the government)\b|\b(match|game) last night\b|"
    r"\bwho is the (president|prime minister|king|queen|pope)\b|\b(capital of|how tall is|why is the sky|meaning of life)\b|"
    r"\b(is god real|does god exist)\b|\bwhat('?s| is) \d+\s*[-+x*/×÷]\s*\d+|\b(my|with my|do my) homework\b|"
    r"\b(a |good )recipe for\b|\bhow (do|to) (i )?(cook|bake)\b|"
    r"\b(recommend|suggest) (me )?(a |an |some )?(good )?(film|movie|book|restaurant|song|show|series|hotel)\b|"
    r"\b(bitcoin|crypto|ethereum|stock market|tesla shares|lottery numbers|horoscope|star sign)\b|"
    r"\b(go on a date|marry me|are you single|i love you|what are you wearing|your favou?rite (colou?r|food|film|movie|song|band|team))\b|"
    r"\b(order|get) me (a |an |some )?(pizza|taxi|uber|coffee|takeaway)\b|\bbook me (a |an )?(taxi|uber|flight|table|hotel)\b|"
    r"\b(set a timer|set an alarm|turn (on|off) the (lights?|tv|heating|music))\b|^\W*what time is it\W*$|^\W*what'?s the time\W*$|"
    r"^\W*what (day|date) is it( today)?\W*$|^\W*what'?s (today'?s|the) date\W*$|"
    r"\btranslate\b.{0,40}\b(into|to|in) (spanish|french|german|arabic|urdu|hindi|chinese|italian|polish|english)\b|"
    r"\b(is this mole|i have a (headache|fever|rash)|what (medicine|pills?) should i|evict my tenant|my divorce|my tax return)\b", re.I)
# …unless it's about the work or the business after all ("is the weather ok to fix my roof tomorrow?")
_ON_TOPIC = re.compile(r"\b(roof\w*|gutter\w*|tiles?|slates?|leak\w*|chimney|quote|estimate|price|cost|appointment|booking|visit|"
                       r"job|work|repair|fix|install\w*|invoice|your (service|company|business|team|product|app|software)|call ?back)\b", re.I)


def off_topic(text):
    """A joke, the weather, last night's match, a sum, an errand: plainly nothing a business's assistant is there for."""
    t = text or ""
    return bool(_OFF_TOPIC.search(t)) and not _ON_TOPIC.search(t) and len(t) <= 160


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
    if "gutter" in low and not _INDOORS.search(low):     # which gutter job: "leak" alone would make it a roof repair
        if re.search(r"\b(block\w*|overflow\w*|clogged|bunged|full of (leaves|moss|muck|mud|debris|weeds))\b", low):
            return "gutter_cleaning"
        for svc in ("gutter_guards", "gutter_install", "gutter_cleaning", "gutter_repair"):
            if any(k in low for k in pack.SERVICES[svc][2]):
                return svc
        if re.search(r"\b(new|replac\w*|install\w*|fit|fitted|fitting)\b", low):
            return "gutter_install"
        if re.search(r"\b(fix\w*|repair\w*|mend\w*|leak\w*|drip\w*|sagg\w*|broken?|loose|hanging|snapped|cracked|split|"
                     r"c[ao]me (off|down|away|loose|apart)|fell|fallen|falling|damaged?|bent|detached)\b", low):
            return "gutter_repair"
    for svc, (_label, _cat, kws) in pack.SERVICES.items():
        if any(k in low for k in kws + [x for x in _EXTRA.get(svc, []) if " " in x]):
            return svc
    return None


specific_service = _specific_service
_INDOORS = re.compile(r"\b(ceiling|loft|attic|inside|indoors|bedroom|kitchen|bathroom|living room|landing|upstairs|downstairs)\b")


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


_ASKS_TO_BOOK = re.compile(r"\b(book(ed)? (me|us|it|that|one|a|an)\b|book in\b|arrange (it|that|one|a|an)\b|schedule\b|go ahead\b|"
                           r"sign me up\b|send (someone|somebody)\b|come (out|round|over)\b|get (it|that|this) (done|booked|sorted)\b|"
                           r"(call|ring|phone) me\b)", re.I)


def resolve(text, topic):
    """A follow-up that leans on the conversation so far -> a full question; anything else -> unchanged.
    "and for gutter cleaning?" after a price question -> "How much is gutter cleaning?";
    "how much is it?" after "Do you do flat roofs?" -> "How much is flat roofing?"."""
    if not topic or len((text or "").split()) > 9:
        return text
    if _ASKS_TO_BOOK.search(text):
        return text       # "can you book me in for gutter cleaning then?": a request, not the price again
    now = topic_of(text)
    svc, aspect = now["service"], now["aspect"]
    refers = bool(_REFERS.search(text))
    if svc == "roof_repair" and str(topic.get("service") or "").startswith("gutter") and not _specific_service(text) \
            and re.search(r"\b(it|that|this|them|those|one)\b", text, re.I):
        svc = "gutter_repair"     # "can you fix it?": "it" is the gutter we were talking about, not a roof repair by default
        aspect = aspect or "offer"
    has_subject = bool(re.search(r"\b[A-Z][a-z]{2,}\b", text[1:]) or re.search(r"\d", text))   # "York", "LS1", "50 year"
    if has_subject and not refers:
        return text
    if not refers and not (aspect in ("price", "duration", "lead_time", "warranty") and not svc) and not (svc and not aspect):
        return text
    if not svc and _own_subject(text):
        return text       # "Do you charge VAT?", "Does that include scaffolding?": a new question, not the last service again
    if not svc:           # "and for gutters?" after the price of a new roof: the gutters, not the roof again
        other = "gutters" if re.search(r"\bgutter", text, re.I) else "a roof" if re.search(r"\broofs?\b", text, re.I) else None
        was = "gutters" if str(topic.get("service") or "").startswith("gutter") else "a roof"
        if other and other != was:
            about = aspect or topic.get("aspect")
            return {"price": f"How much for {other}?", "offer": f"Do you do {'roofs' if other == 'a roof' else other}?"}.get(about, text)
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


# "…, can you help?", "…, is that something you do?": asks for what was just said, not a question of its own
_CAN_YOU_HELP = re.compile(r"(?i)^(can|could|would|will|do|does|is|are) (you|u|ya|you guys|someone|somebody|anyone|anybody|that|this|it) "
                           r"(please |be able to |guys |something you (can |could )?)?(help|assist|do|sort|fix|handle)( (me|us|it|that|this|"
                           r"with (it|that|this)|out|(me|us) out))?( please)?\W*$")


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
    if _CAN_YOU_HELP.match(parts[-1]):
        return [t]                                      # "need a new roof, can you help?": one request, not a second question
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


# words that are never someone's name (answers like "sorry", "ok", "yes", "hello" to "Can I take your name?")
NOT_A_NAME = {"name", "names", "named", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "sorry", "pardon", "what", "why", "who", "huh", "eh", "hello", "hi", "hey", "hiya", "ok", "okay", "yes",
              "yeah", "yep", "no", "nope", "nah", "thanks", "thank", "please", "sure", "fine", "cool", "hmm", "um",
              "uh", "er", "erm", "nothing", "none", "maybe", "idk", "lol", "test", "testing", "asap", "now", "quote",
              "leak", "help", "urgent", "roof", "gutter", "gutters", "why?", "anyone", "someone", "here"}
NOT_A_NAME_EXTRA = {"the", "a", "an", "my", "your", "our", "and", "or", "but", "not", "just", "also", "great", "good",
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

# English words that are also people's names somewhere in the world. In a name typed as one they're fine ("Will
# Smith", "Do Van Minh", "Mark Price", "Sunday Okafor", "Said Ahmed"); alone, only the ones in _NAME_ALONE.
NAME_ALSO = {"will", "an", "long", "do", "he", "you", "so", "go", "to", "in", "my", "no", "be", "on", "can", "said", "has",
              "fine", "soon", "price", "good", "back", "slate", "sunday", "monday", "friday"}
_NAME_ALONE = {"will", "said", "long", "sunday", "monday", "friday"}
# the job, not who they are: "Storm damage", "Blocked downpipe", "Missing tiles" ("Kate Moss" and "John Storm" are people)
_JOB_WORDS = (set(_VOCAB) - {"saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"}) | {
    "blocked", "missing", "broken", "loose", "damaged", "cracked", "slipped", "fallen", "rotten", "sagging", "blown",
    "overflowing", "dripping", "drip", "water", "wet", "damp", "mould", "mold", "urgent", "new", "old", "tile", "ridge",
    "felt", "pointing", "scaffolding", "conservatory", "garage", "shed", "porch", "extension", "loft", "attic",
    "ceiling", "window", "windows", "house", "home", "property", "building", "commercial", "domestic", "residential",
    "office", "shop", "warehouse", "church", "school", "bungalow", "apartment", "condo", "cottage", "terrace", "terraced",
    "semi", "detached", "maisonette", "townhouse", "ranch",
    "callout", "visit", "enquiry", "inquiry", "question", "complaint", "invoice", "refund", "pricing", "information"}
_JOB_SURNAMES = {"moss", "storm", "church"}
_JOB_NEXT = {"removal", "removing", "treatment", "clearance", "clearing", "cleaning", "growth", "problem", "issue", "damage",
             "lane", "street", "road", "avenue", "close", "drive", "way", "court", "hill", "view", "walk", "square", "row",
             "last", "night", "yesterday", "today", "hall", "tower", "spire"}
_TITLES = {"mr", "mrs", "ms", "miss", "mx", "dr", "prof", "professor", "sir", "lady", "lord", "rev", "reverend", "fr",
           "father", "capt", "captain", "sgt", "col", "major", "cllr", "master", "madam", "mme", "herr", "frau", "señor",
           "senor", "señora", "senora", "sheikh", "imam", "pastor", "rabbi"}


def name_ok(words, strict=True, titled=False):
    """Could these words, as typed, be someone's name? Words that never are ("ok", "callback", "the") rule it out,
    and so does the job itself ("Blocked downpipe"). A word that is both an English word and a name ("Will", "Price",
    "An") is allowed in a name typed like one: Capitalised (or in an alphabet without capitals), next to a word
    that is only ever a name, or after a title ("Mr Price"). `strict=False` (they've said it twice) drops the
    capitals."""
    lows = [w.lower().strip(".,'’") for w in words]
    if not lows or not all(lows):
        return False
    if lows[0] in _TITLES:                              # "Mr Price", "Dr. Emily Clarke": the title says it's a name
        return len(lows) > 1 and name_ok(words[1:], strict=False, titled=True)
    blocked = [w for w in lows if w in _NAME_STOP or w in NOT_A_NAME or w in NOT_A_NAME_EXTRA]
    if any(w not in NAME_ALSO for w in blocked):
        return False
    def the_job(n, w):
        if w not in _JOB_WORDS or w in NAME_ALSO:
            return False
        if w not in _JOB_SURNAMES:
            return True
        # "Kate Moss" is a name. In first place ("Storm Jameson") only typed like one (or said twice), beside a word
        # that could be a name: "Moss", "Storm damage", "Moss removal", "Church Lane" and "storm last night" are the job
        if n:
            return False
        rest = [(o, w0) for o, w0 in zip(lows[1:], words[1:]) if o not in _JOB_WORDS and o not in blocked and o not in _JOB_NEXT]
        return not rest or len(lows) > 3 or (strict and not all(w0[:1].isupper() or not w0[:1].isascii() for _o, w0 in rest))

    if any(the_job(n, w) for n, w in enumerate(lows)):
        return False
    if not blocked:
        return True
    if len(lows) == 1:
        return titled or lows[0] in _NAME_ALONE
    if len(blocked) == len(lows):
        return False                                    # "go on", "will do", "no can do"
    return not strict or all(w[:1].isupper() or not w[:1].isascii() for w in words)


def tidy_name(name):
    """A name as it should be written down: "Karen. Karen Whitfield" (said twice on a call) -> "Karen Whitfield",
    no stray commas or full stops ("Dr." and initials keep theirs)."""
    out = []
    for w in (name or "").split():
        w = w.strip(",;:")
        bare = w.rstrip(".")
        if not (len(bare) <= 2 or bare.lower() in _TITLES):
            w = bare                                    # "Karen." -> "Karen"; "J." and "Dr." stay
        if w and not (out and out[-1].lower().rstrip(".") == w.lower().rstrip(".")):
            out.append(w)
    return " ".join(out)


def greet_name(name):
    """What to call them back: "Emily" for "Emily Clarke", "Dr Clarke" for "Dr. Emily Clarke", "Mr Patel" for
    "Mr Patel". "" when there's nothing to use."""
    words = [w.strip(".,") for w in (name or "").split()]
    words = [w for w in words if w]
    if not words or (name or "").strip().lower() in ("not given", "not sure"):
        return ""
    if words[0].lower() in _TITLES:
        return f"{words[0]} {words[-1]}" if len(words) > 1 else ""
    return words[0]


def looks_like_name(text, strict=True):
    """'Lucy Green', 'it's Lucy', 'my name is Dan Price', 'Dan Price speaking' -> 'Lucy Green' / 'Lucy' / 'Dan Price';
    anything else -> None. `strict`: see name_ok."""
    t = (text or "").strip().rstrip(".!")
    t = _NAME_FILLER_START.sub("", t)                  # "Like, John" / "um so it's John" -> "John" / "it's John"
    t = _NAME_FILLER_END.sub("", t).strip().rstrip(".!,")   # "John, like" / "John you know" -> "John"
    intro = re.match(r"(?i)^(?:it'?s|i'?m|i am|my name is|my name'?s|name'?s|this is|call me)\s+(.+)$", t)
    body = intro.group(1) if intro else re.sub(r"(?i)^(yes|yeah|sure|ok|okay)[,\s]+", "", t)
    body = _NAME_FILLER_END.sub("", _NAME_FILLER_START.sub("", body)).strip().rstrip(".!,")
    words = tidy_name(body).split()
    if not 0 < len(words) <= 4 or "?" in t:
        return None
    if not all(NAME_WORD.fullmatch(w) for w in words):
        return None
    if not name_ok(words, strict):
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


# words people fill a pause with around their name (speech recognition writes them down too): never part of the name
_FILLERS = r"(?:like|um+|uh+|er+|erm+|hmm+|mm+|ah+|oh|so|well|yeah|yes|yep|ok|okay|sure|right|alright|basically|actually|you know|i mean)"
# and what a caller says on the phone around it: "Speaking, it's Dan", "Dan here", "Dan Price speaking", "John, thanks"
_NAME_LEAD = r"(?:speaking|hi|hello|hey|hiya|just|only)"
_NAME_TAIL = r"(?:speaking|here|calling|please|thanks|thank you|cheers)"
_NAME_FILLER_START = re.compile(rf"^(?:\s*(?:{_FILLERS}|{_NAME_LEAD})\b[\s,.…-]*)+", re.I)
_NAME_FILLER_END = re.compile(rf"(?:[\s,.…-]+(?:{_FILLERS}|{_NAME_TAIL}))+\s*$", re.I)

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
