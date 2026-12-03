"""Layer: Project scope. The job itself: what needs doing, where (postcode, address), how urgent, the property (its
type, how many storeys) and any insurance claim, plus a business's own custom questions.

They're asked one at a time by the details engine in wrap_up.py (flow_turn), in the order the business's question
settings give (app/questions.py; the wording is the industry pack's QUALIFY_FIELDS). Which question belongs to this
layer: layers.QUESTION_LAYERS. Here: understanding the answers about the job.
"""
import re


# "not urgent", "no leak", "it isn't leaking at the moment", "no rush": said to rule urgency out
_NOT_URGENT = re.compile(r"\b(?:not|isn'?t|is not|no|nothing|never|without|hardly|wasn'?t|aren'?t)\b(?:\s+\w+){0,2}?"
                         r"(?:\s+(?:urgent|urgently|an? emergency|emergency|rush|hurry|panic|leak\w*|dripping|active|serious|bad)\b)+"
                         r"(?:\s+(?:right now|now|at the moment|currently|any ?more|yet|today|as such))?|"
                         r"\bnot (?:very|too|that|so|super|particularly|really|especially|massively|hugely|at all)\b(?:\s+urgent)?", re.I)
_URGENT_NOW = re.compile(r"\b(now|today|tonight|this (morning|afternoon|evening)|immediately|straight ?away|urgent(ly)?|emergency|"
                         r"active(ly)?|leak(s|ing)?|pouring|flood(ing|ed)?|dripping|coming (in|through)|desperate|can'?t wait)\b", re.I)
_SOON = re.compile(r"\b(tomorrow|weeks?|soon|sooner|few days|couple of days|days|fortnight|months?|asap|as soon as|"
                   r"(quite|fairly|pretty|reasonably|kind of|sort of|a bit|bit|somewhat|semi)[ -]urgent)\b", re.I)
_MILD = re.compile(r"\b(quite|fairly|pretty|reasonably|kind of|sort of|a bit|bit|somewhat|semi)[ -]urgent\b", re.I)
_CALM = re.compile(r"\bno (rush|hurry|panic)\b|\b(whenever|when ?ever|any ?time|flexible|in no hurry|at some point|some ?time|"
                   r"just (looking|a quote|planning|thinking|curious|pricing|an? (idea|estimate|price)))\b", re.I)


def _urgency(text):
    """How urgent the caller says it is -> "emergency" | "soon" | "planning". Whole words only ("I don't know" has no
    "now" in it), and what they rule out doesn't count ("not urgent", "no leak")."""
    t = (text or "").lower().strip()
    if t in ("emergency", "soon", "planning"):
        return t
    short = len(t.split()) <= 4                     # the question gives three choices: "the first one", "the middle one"
    if short and re.search(r"\b(first|1st|former)\b|^\W*(very|extremely|really|super|highly)\W*$", t):
        return "emergency"
    if short and re.search(r"\b(second|2nd|middle)\b|^\W*(quite|fairly|pretty|somewhat|a bit|moderately)\W*$", t):
        return "soon"
    if short and re.search(r"\b(third|3rd|last|latter)\b", t):
        return "planning"
    said = _NOT_URGENT.sub(" ", t)                  # what's left once the things they ruled out are gone
    calm = said != t or bool(_CALM.search(t))
    if _URGENT_NOW.search(said) and not calm and not _MILD.search(said):
        return "emergency"
    if _SOON.search(said) or _URGENT_NOW.search(said):
        return "soon"                               # "this week", "fairly urgent", "a small leak but no rush"
    return "planning"


class ProjectScopeLayer:
    """Project scope: the steps and handlers of this layer (mixed into respond._Turn)."""
