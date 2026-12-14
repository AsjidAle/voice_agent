"""The layers of a conversation: the stages a call goes through, with everything the assistant does sorted into them,
one file each, so a problem is fixed in the layer where it lives and a change to one layer can be checked on its own.

    greeting -> service_check -> project_scope -> style_color -> color_details -> introduce_owner -> wrap_up
             -> confirm_end                                       (from wrap_up a price question: pricing -> wrap_up)
    alongside, on any message: safety (first, every time) and questions (questions about the business, any stage)

Each layer's file holds its steps (the order a turn tries them in is respond._Turn.STEPS), the handlers they use, and
the patterns and numbers that tune it; what several layers share is in common.py. A conversation moves between
layers by what the caller says, not on rails: a question about prices can come at the greeting, and the steps are
tried in the same order every turn, as they always were.

Every reply records which layer gave it (layer_for(), saved with the message as "layer" and shown in the call log):
  - the layer of the step that answered;
  - while taking details: the caller's answer belongs to the layer of the question it answers (QUESTION_LAYERS: the
    postcode to Project scope, the phone number to Wrap-up), a question asked part-way through to its topic, and the
    turn that finishes taking details to Confirm and end;
  - a question the general Questions layer answered: the layer of what it was about, if it belongs to one: the
    approved answer's or the message's intent (INTENT_LAYERS: a price to Pricing, a service to Service check), the
    business fact's topic (FACT_LAYERS: the team to Introduce the owner), else its words (TOPICS: colors to Style
    and color);
  - a goodbye that ends the call: Confirm and end.
That's for finding where to look. It never changes what's said.

To change one layer: edit its file, then record the replies again and read what changed, reply by reply, with its
layer:   .venv/bin/python tests/brain_replies.py record tests/brain_replies.jsonl && git diff tests/brain_replies.jsonl
"""
import re

LAYERS = [   # in the order a call goes through them; "next": where it can go from here
    {"key": "safety", "name": "Safety checks", "alongside": True, "next": [],
     "about": "Bad input, hazards, privacy requests, another language, traps: first on every message."},
    {"key": "greeting", "name": "Greeting", "next": ["service_check"],
     "about": "The opening, the assistant saying who it is, and everyday conversation."},
    {"key": "service_check", "name": "Service check", "next": ["project_scope"],
     "about": "What they need, whether the business does it and covers them; asking for a job."},
    {"key": "project_scope", "name": "Project scope", "next": ["style_color"],
     "about": "The job: what, where, how urgent, the property, any insurance claim."},
    {"key": "style_color", "name": "Style and color", "next": ["color_details"],
     "about": "The look: style of tiles, slates or gutters, and their color. No steps yet."},
    {"key": "color_details", "name": "Color details", "next": ["introduce_owner"],
     "about": "The exact shade, finish, matching what's there. No steps yet."},
    {"key": "introduce_owner", "name": "Introduce the owner", "next": ["wrap_up"],
     "about": "Putting them in touch with the owner or team: a person, a handover, a message, who'll call."},
    {"key": "wrap_up", "name": "Wrap-up", "next": ["pricing", "confirm_end"],
     "about": "Taking their details for the team and arranging a visit."},
    {"key": "pricing", "name": "Pricing", "next": ["wrap_up"],
     "about": "How much it costs (price book, price facts), prices outside the range."},
    {"key": "confirm_end", "name": "Confirm and end", "next": [],
     "about": "Details passed on, a visit confirmed, the owner told, goodbye."},
    {"key": "questions", "name": "Questions about the business", "alongside": True, "next": [],
     "about": "Approved answers, facts, the website with the local AI, 'I'm not sure': any stage."},
]
BY_KEY = {layer["key"]: layer for layer in LAYERS}
STAGES = [layer["key"] for layer in LAYERS if not layer.get("alongside")]

# the details taken one question at a time (industry pack QUALIFY_FIELDS): whose question each is
QUESTION_LAYERS = {
    "name": "wrap_up", "phone": "wrap_up", "email": "wrap_up", "preferred_time": "wrap_up", "heard_from": "wrap_up",
    "postcode": "project_scope", "address": "project_scope", "job": "project_scope", "urgency": "project_scope",
    "property_type": "project_scope", "storeys": "project_scope", "insurance": "project_scope",
}
CUSTOM_QUESTION_LAYER = "project_scope"      # a business's own questions (questions.CUSTOM_PREFIX) are about the job

# what the general Questions layer answered, by intent (the approved answer's, else the message's) and by business
# fact (app/business_facts.py): the layer it belongs to
INTENT_LAYERS = {
    "price": "pricing",
    "area_check": "service_check", "quote": "service_check", "quote_reroof": "service_check", "repair": "service_check",
    "gutter_cleaning": "service_check", "gutter_install_guards": "service_check", "insurance": "service_check",
    "emergency": "introduce_owner", "existing_job": "introduce_owner", "warranty_complaint": "introduce_owner",
    "hiring": "introduce_owner", "sales_spam": "introduce_owner", "human": "introduce_owner",
    "greeting": "greeting", "smalltalk": "greeting", "goodbye": "confirm_end",
}
FACT_LAYERS = {"team_size": "introduce_owner", "owner": "introduce_owner", "subcontractors": "introduce_owner",
               "background_checks": "introduce_owner", "waste_removal": "service_check"}

# else, by its words: the first that matches names its layer
TOPICS = [
    ("pricing", re.compile(r"\b(price|prices|pricing|cost|costs|charge|charges|fee|fees|how much|"   # not "a quote": a visit
                           r"cheap|cheaper|expensive|afford|budget|deposit|finance|payment plans?|pay monthly|"
                           r"instal?ments?)\b|[£$€]", re.I)),
    ("color_details", re.compile(r"\b(shade|shades|finish|finishes|matt|gloss|exact colou?r|match(es|ing)? (the|my|our|it)|"
                                 r"ral|sample|samples)\b", re.I)),
    ("style_color", re.compile(r"\b(colou?rs?|styles?|types? of (tiles?|slates?|gutters?|roof)|"
                               r"red|grey|gray|black|brown|white|cream|anthracite)\b", re.I)),
    ("introduce_owner", re.compile(r"\b(owner|owns|boss|director|founder|manager|who runs|your team|staff|employees|"
                                   r"people work|who (will|would) (come|call|visit|ring))\b", re.I)),
    ("service_check", re.compile(r"\b(do you (do|offer|fix|repair|install|clean|cover|fit)|services?|cover|travel|"
                                 r"areas?|based)\b", re.I)),
]


def topic_layer(text):
    """The layer a question is about, by its words (TOPICS), or None."""
    for layer, pattern in TOPICS:
        if pattern.search(text or ""):
            return layer
    return None


def question_layer(key):
    if not key:
        return None
    if key.startswith("c_"):
        return CUSTOM_QUESTION_LAYER
    return QUESTION_LAYERS.get(key, "wrap_up")


_STEP_LAYERS = None


def step_layers():
    """{step or handler name: layer key}, from the layer each is written in (so it can't drift from the code)."""
    global _STEP_LAYERS
    if _STEP_LAYERS is None:
        from app.services.brain.respond import _Turn
        out = {}
        for cls in _Turn.__mro__[1:]:
            mod = cls.__module__.rsplit(".", 1)[-1]
            if mod in BY_KEY:
                for name, fn in vars(cls).items():
                    if callable(fn):
                        out[name] = mod
        _STEP_LAYERS = out
    return _STEP_LAYERS


def steps_of(layer):
    """This layer's steps, in the order a turn tries them."""
    from app.services.brain.respond import _Turn
    owner = step_layers()
    return [s for s in _Turn.STEPS if owner.get(s) == layer]


def layer_for(turn, reply, pending_before=None, flow_before=None):
    """Which layer gave this reply (see the module's docstring). For finding where to look; changes nothing."""
    step = getattr(turn, "step", None)
    layer = step_layers().get(step, "questions")
    st = turn.state
    actions = {a.get("type") for a in (reply or {}).get("actions") or []}
    if step == "in_flow":                                   # taking details
        if flow_before == "qualify" and not st.get("flow"):
            return "confirm_end"                            # finished (or wound up) taking details
        if getattr(turn, "side", False):
            return topic_layer(turn.text) or "questions"    # a question part-way through
        return question_layer(pending_before) or "wrap_up"  # their answer to the question asked
    if layer == "questions" and "end" not in actions:
        hit = getattr(turn, "hit", None)
        about = (hit[0].get("layer") or INTENT_LAYERS.get(hit[0].get("intent")) if step == "bank_answer" and hit
                 else FACT_LAYERS.get(getattr(turn, "fact_topic", None)) if step in ("business_fact", "business_number")
                 else INTENT_LAYERS.get(getattr(turn, "intent", None)) if step in ("fact_answer", "knowledge_answer")
                 else None)
        words = topic_layer(turn.text)
        if words in ("style_color", "color_details") and about != "pricing":
            return words                    # no answer is filed under these yet: the words say it ("what colour gutters...")
        return about or words or "questions"
    if layer in ("greeting", "questions") and "end" in actions:
        return "confirm_end"                                # "bye": the call ends here
    return layer


def describe():
    """The layers as text: each with its steps and where it goes next (for docs and the check script)."""
    lines = []
    for layer in LAYERS:
        nxt = ", ".join(BY_KEY[n]["name"] for n in layer["next"]) or ("any stage" if layer.get("alongside") else "end")
        lines.append(f"{layer['name']} ({layer['key']}.py) -> {nxt}: {layer['about']}")
        steps = steps_of(layer["key"])
        lines.append("    steps: " + (", ".join(steps) if steps else "none yet"))
    return "\n".join(lines)
