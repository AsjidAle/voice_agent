"""Speech recognition mishears a business's own name, most of all a made-up one-word name. "Reyoz" spoken by Kokoro in
four voices and transcribed by Parakeet came back as "Rayos", "Rayaz", "Rails", "Rayors", "Raios", "REOS", "Ray Oz",
"Raya"... and almost never as "Reyoz". fix_name() puts the name back before anything reads the turn, so "What
services does Rails offer?" is answered as the question about the business it was.

A word (or two: "Ray Oz") is taken for the name when
  - it sounds like it: espeak's phonemes (the ones Kokoro speaks with) compared with a weighted edit distance in
    which vowels swap cheaply (speech recognition guesses at vowels) and consonants don't, and
  - it's written as a name: capitalised mid-sentence or in capitals ("REOS"); at the start of a sentence only when
    it carries on like a name does ("Rayos sounds great"), never "Raise a ticket", and
  - it isn't someone's own name: not after "my name is", "this is", "speak to", "Mr"..., and not the second half of
    a person's name ("Maria Reyes").
A looser match is enough where the sentence is plainly about the business ("does Raya offer", "about Rayo").
Names of two words or more are handled by respond._hear_fix, which anchors on their real word ("roofing").
"""
import re
import threading
from functools import lru_cache

MATCH = 0.78             # sounds like the name: Rayos .94, Rails .88, REOS .85, Rose .77, Ross .75, Ray .6, iOS .55
MATCH_IN_CONTEXT = 0.66  # used like the name ("what does Raya offer"): Raya, Rayo .68 — but only with as many syllables
_SUFFIXES = {"ltd", "limited", "llc", "inc", "co", "plc", "corp", "gmbh"}

_tok = None
_tok_lock = threading.Lock()


def _tokenizer():
    """espeak through kokoro-onnx's tokenizer: no voice model is loaded (0.15 s once, microseconds a word)."""
    global _tok
    with _tok_lock:
        if _tok is None:
            from kokoro_onnx.tokenizer import Tokenizer
            _tok = Tokenizer()
        return _tok


_MULTI = ("aɪə", "aʊə", "eɪ", "aɪ", "ɔɪ", "aʊ", "oʊ", "əʊ", "eə", "ɪə", "ʊə", "tʃ", "dʒ")
_VOWELS = set("aeiouæɑɒɔəɚɝɛɜɪʊʌɐᵻɨʉyøœɘɵɤɯ")


def _split(ipa):
    """'ɹeɪɑːz' -> ('ɹ', 'eɪ', 'ɑː', 'z'): one entry per sound, diphthongs and long vowels kept whole."""
    out, i = [], 0
    while i < len(ipa):
        seg = next((m for m in _MULTI if ipa.startswith(m, i)), ipa[i])
        i += len(seg)
        while i < len(ipa) and ipa[i] in "ːˑ̃":
            seg += ipa[i]
            i += 1
        out.append(seg)
    return tuple(out)


@lru_cache(maxsize=4096)
def phones(text, lang="en-us"):
    try:
        ipa = _tokenizer().phonemize(text, lang)
    except Exception:            # no espeak here: no matching, never a broken turn
        return ()
    return _split(re.sub(r"[ˈˌ\s\-‿]", "", ipa))


def _vowel(p):
    return p[0] in _VOWELS


def _sub(a, b):
    if a == b:
        return 0.0
    va, vb = _vowel(a), _vowel(b)
    if va and vb:
        return 0.3
    if {a, b} <= {"s", "z"}:
        return 0.1
    if (va and b in ("l", "ɫ", "w", "j")) or (vb and a in ("l", "ɫ", "w", "j")):
        return 0.5               # "Rails" for "Ray-oz": a dark l in place of a vowel
    return 1.0


def _indel(p):
    return 0.6 if _vowel(p) else 0.5 if p in ("j", "w") else 1.0


def similarity(a, b):
    """0..1 between two phone sequences."""
    if not a or not b:
        return 0.0
    prev = [0.0]
    for p in b:
        prev.append(prev[-1] + _indel(p))
    for x in a:
        cur = [prev[0] + _indel(x)]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + _indel(x), cur[j - 1] + _indel(y), prev[j - 1] + _sub(x, y)))
        prev = cur
    return max(0.0, 1 - prev[-1] / max(len(a), len(b)))


def syllables(ph):
    return sum(1 for p in ph if _vowel(p))


def _stressed_kept(ph, target):
    """A misheard form with fewer syllables than the name still has the name's first vowel ("Rails" for Ray-oz keeps
    the "ay"; "Ross" and "Rose" don't)."""
    if syllables(ph) >= syllables(target):
        return True
    first = lambda q: next((p.rstrip("ːˑ") for p in q if _vowel(p)), None)    # noqa: E731
    return first(ph) == first(target)


def one_word_name(business_name):
    """The name to listen for, when it's one word ("Reyoz", "Reyoz Ltd"); else None (see respond._hear_fix)."""
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", business_name or "") if w.lower() not in _SUFFIXES]
    return words[0] if len(words) == 1 and len(words[0]) >= 3 else None


_TOKEN = re.compile(r"[A-Za-z][A-Za-z'’]*")
# a person's own name follows these: "my name is Rose", "this is Ross", "can I speak to Ray", "Mrs Reyes"
_PERSON_BEFORE = re.compile(r"(\b(my name is|my name's|name is|name's|i'm|i am|this is|call me|it's|speak to|speak with|"
                            r"talk to|talk with|ask for|put me through to|through to|mr|mrs|ms|miss|dr|mister|dear|"
                            r"hi|hello|hey|thanks|thank you|cheers|bye)\W*)$", re.I)
_ABOUT_BEFORE = {"about", "does", "do", "did", "is", "was", "for", "with", "from", "use", "using", "try", "join", "of", "at",
                 "into", "like", "called", "named", "through", "via", "than", "vs", "versus", "and", "or", "what's", "whats"}
_ABOUT_AFTER = {"offer", "offers", "do", "does", "cost", "costs", "work", "works", "support", "supports", "have", "has",
                "include", "includes", "charge", "charges", "sound", "sounds", "integrate", "integrates", "is", "isn't",
                "can", "could", "will", "would", "plan", "plans", "pricing", "price", "prices", "app", "account",
                "dashboard", "team", "assistant", "receptionist", "provide", "provides", "seems", "looks", "help",
                "helps", "handle", "handles", "answer", "answers", "available", "free", "good", "legit", "worth"}
# words that are never someone's first name, so one before a capitalised word doesn't make it a surname ("Compare
# Rayos with...", not "Maria Reyes"); never a candidate themselves either
_FUNCTION = {"i", "a", "an", "the", "and", "or", "but", "so", "is", "are", "was", "were", "am", "be", "been", "does", "do",
             "did", "can", "could", "would", "should", "has", "have", "had", "what", "how", "why", "when", "where", "who",
             "which", "whose", "if", "because", "as", "at", "in", "on", "for", "from", "with", "about", "into", "of", "to",
             "by", "my", "your", "our", "their", "his", "her", "its", "this", "that", "these", "those", "there", "here",
             "it", "we", "you", "they", "he", "she", "me", "us", "them", "hi", "hello", "hey", "yes", "yeah", "no", "ok",
             "okay", "please", "thanks", "thank", "sorry", "well", "also", "then", "now", "actually", "maybe", "just",
             "tell", "compare", "explain", "describe", "show", "give", "send", "book", "check", "find", "get", "need",
             "want", "try", "use", "using", "call", "ask", "see", "say", "listen", "look", "wait", "is", "isn't", "does",
             "doesn't", "don't", "can't", "won't", "what's", "how's", "where's", "who's", "it's", "that's", "there's",
             "let's", "i'm", "i'd", "i've", "i'll", "we're", "you're", "they're"}


def _capitalised(tok):
    return any(c.isupper() for c in tok)


def for_tenant(text, tenant):
    """fix_name for this business: what its callers' speech recognition wrote, with its name put back."""
    return fix_name(text, (tenant or {}).get("name") or "", (tenant or {}).get("region") or "uk")


def fix_name(text, business_name, region="uk"):
    """'What services does Rails offer?' -> 'What services does Reyoz offer?' for a business called Reyoz (spoken
    channels only: typed words aren't misheard). Anything not clearly the name is left exactly as it was."""
    name = one_word_name(business_name)
    if not name or not text or re.search(rf"\b{re.escape(name)}\b", text, re.I):
        return text                     # heard right (then the rest is left alone too)
    lang = "en-us" if region == "us" else "en-gb"
    target = phones(name, lang)
    for _ in range(3):                  # "Is Rayos like Rayaz?": each one
        fixed = _fix_once(text, name, lang, target) if target else text
        if fixed == text:
            break
        text = fixed
    return text


def _fix_once(text, name, lang, target):
    want = syllables(target)
    toks = [(m.start(), m.end(), m.group(0)) for m in _TOKEN.finditer(text)]
    best = None                         # (score, start index, size)
    for i, (start, _end, tok) in enumerate(toks):
        if not _capitalised(tok) or tok.lower() in _FUNCTION or tok.lower() == name.lower():
            continue
        before = text[:start]
        initial = not before.strip() or before.rstrip()[-1] in ".!?"
        if _PERSON_BEFORE.search(before.lower()):
            continue                    # someone's own name
        prev = toks[i - 1] if i and not initial else None
        if prev and _capitalised(prev[2]) and prev[2].lower() not in _FUNCTION and text[prev[1]:start].strip() == "":
            continue                    # the second half of a person's name: "Maria Reyes"
        word_before = re.sub(r"[^a-z'’]", "", before.split()[-1].lower()) if before.split() else ""
        for size in (1, 2):
            if i + size > len(toks):
                break
            win = toks[i:i + size]
            if size == 2 and (text[win[0][1]:win[1][0]].strip() or not win[1][2][:1].isalpha()):
                break                   # "Ray, Oz" isn't one word said in two
            words = [w for _s, _e, w in win]
            after_tok = toks[i + size][2].lower() if i + size < len(toks) else ""
            after_gap = text[win[-1][1]:toks[i + size][0]] if i + size < len(toks) else text[win[-1][1]:]
            if size == 1 and after_tok and _capitalised(toks[i + 1][2]) and toks[i + 1][2].lower() not in _FUNCTION \
                    and not after_gap.strip():
                continue                # "Ray Smith": a longer proper name (the pair is tried next)
            in_context = word_before in _ABOUT_BEFORE or after_tok in _ABOUT_AFTER or after_gap.startswith(("'s", "’s"))
            if initial and not (after_tok in _ABOUT_AFTER or after_gap.startswith(("'s", "’s"))):
                continue                # "Raise a ticket", "Rose called": not used like the business's name
            score, ph, _ = _sound(" ".join(words), lang, target)
            need = MATCH_IN_CONTEXT if in_context and syllables(ph) == want else MATCH
            if score >= need and _stressed_kept(ph, target) and (best is None or score > best[0]):
                best = (score, i, size)
    if not best:
        return text
    _score, i, size = best
    start, end = toks[i][0], toks[i + size - 1][1]
    possessive = _sound(text[start:end], lang, target)[2]
    return text[:start] + name + ("'s" if possessive else "") + text[end:]


def _sound(heard, lang, target):
    """How close what was written is to the name -> (score, phones, the 's is a possessive). Tried as written, with a
    final 's taken as part of the name ("Rayor's cost": "Rayors") and, for a word in capitals (speech recognition
    spelling out a name it doesn't know), with "ei"/"ey" said as in "rein" ("REIOS": "Rayos")."""
    stem = re.sub(r"['’]s$", "", heard)
    tries = [(stem, stem != heard)]
    if stem != heard:
        tries.append((heard.replace("'", "").replace("’", ""), False))
    for spelt, possessive in list(tries):
        if any(len(w) >= 3 and w.isupper() for w in spelt.split()):
            tries.append((re.sub(r"E[IY]", "AY", spelt).title(), possessive))
    best = (0.0, (), False)
    for spelt, possessive in tries:
        ph = phones(spelt, lang)
        score = similarity(ph, target)
        if score > best[0]:
            best = (score, ph, possessive)
    return best
