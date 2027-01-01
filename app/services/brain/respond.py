"""The brain loop shared by chat, voice and phone (README §6.1):

    safety -> active flow -> traps -> intent -> action | Answer Bank | facts -> retrieval gate
           -> strict? fallback : LLM (quote + cite, checked per sentence) -> fallback + log

respond() prepares the message (speech recognition slips, numbers read out, swearing about the problem), runs one
_Turn and tidies its reply. A _Turn takes its STEPS in order, the first that answers wins; every step and the handlers
it uses live in a layer, one file each in app/brain/layers/ (the stages of a call: greeting, service check, project
scope... and which layer each step and reply belongs to: layers/__init__.py).

Everything except the LLM path is instant (one embedding, numpy, a couple of Mongo calls).
"""
import copy
import re

from app.models import business_categories, db
from app.utils import embed
from app.services import handover, own_site
from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, decide, guard, layers, understand
from app.services.brain.layers import common
from app.services.brain.layers.color_details import ColorDetailsLayer
from app.services.brain.layers.common import (_EMAIL_RE,
                                              _intents,
                                              _OFFER_TAIL,
                                              _phone_key,
                                              _PHONE_RE,
                                              _remember_topic,
                                              _reply,
                                              _service_in,
                                              _UNKNOWN_OFFER,
                                              phone_e164,
                                              valid_phone)  # noqa: F401  (other modules import some of these from here)
from app.services.brain.layers.confirm_end import ConfirmEndLayer
from app.services.brain.layers.greeting import GreetingLayer
from app.services.brain.layers.introduce_owner import IntroduceOwnerLayer
from app.services.brain.layers.pricing import price_bounds, PricingLayer  # noqa: F401  (other modules import some of these from here)
from app.services.brain.layers.project_scope import ProjectScopeLayer
from app.services.brain.layers.questions import classify, QuestionsLayer  # noqa: F401  (other modules import some of these from here)
from app.services.brain.layers.safety import SafetyLayer
from app.services.brain.layers.service_check import ServiceCheckLayer
from app.services.brain.layers.style_color import StyleColorLayer
from app.services.brain.layers.wrap_up import WrapUpLayer

STOP = object()            # a step's "the turn ends here, with no reply" (_Turn.run)

# hesitation words that speech recognition writes out ("how much uh the size...")
_HESITATION = re.compile(r"(?<![\w'])(uh+|um+|uhm+|erm+|er|ah+|hmm+)(?![\w'])[,.]?\s*", re.I)

# the words a caller uses back: "your statuses" is speech recognition mishearing "your services"
_HEARD_SERVICES = re.compile(r"\b(your|the|our) (statuses|status|servers|surfaces|service is|services is|serve ices)\b", re.I)

# said again, a fallback is reworded rather than repeated word for word
_FALLBACK_ALTS = ["The team will be able to answer that. Would you like one of them to call you back?",
                  "That's best answered by the team. Shall I arrange for someone to call you back about it?",
                  "The team can go through that with you. Can I get someone to give you a call about it?"]


def _hear_fix(text, business_name, spoken=True, servers=True):
    """Undo speech recognition's usual slips on the business's own name ("tile ford roofing" for "Tileford Roofing",
    "tilford roofing") and, on a call, on "your services". A window of the caller's words is swapped for the business
    name only when it's a close match AND shares a real word with it, so ordinary sentences are never touched.
    What was typed was never misheard ("where are your servers?" in a chat asks about servers), and for a software
    business "your servers" is its own word on a call too (`servers` False)."""
    from difflib import SequenceMatcher
    if spoken:
        text = _HEARD_SERVICES.sub(lambda m: m.group(0) if not servers and m.group(2).lower() == "servers"
                                   else m.group(1) + " services", text)
    stripped = re.sub(r"\s{2,}", " ", _HESITATION.sub("", text)).strip()
    if re.search(r"[A-Za-z]{2,}", stripped):         # "uh" on its own stays: that's hesitation, handled as such
        text = stripped
    name = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9' ]", " ", (business_name or "").replace("&", " and "))).strip()
    words = [w for w in name.split() if w.lower() not in ("ltd", "limited", "llc", "inc", "co")]
    if len(words) < 2:
        return text
    stop = {"and", "the", "of", "a", "an"}
    # "Tileford Roofing and Guttering", "Tileford Roofing" (never "Tileford Roofing and": a name doesn't end on "and")
    targets = [" ".join(words[:k]) for k in range(len(words), 1, -1) if words[k - 1].lower() not in stop]
    flat_text = " " + re.sub(r"[^a-z]+", " ", text.lower()) + " "
    if any(" " + re.sub(r"[^a-z]+", " ", t.lower()) + " " in flat_text for t in targets):
        return text                                   # the name is already there, spelt right
    toks = text.split()
    best = None                                       # (closeness, words covered, start, size, target)
    for target in targets:
        tw = target.lower().split()
        flat = re.sub(r"[^a-z]", "", target.lower())
        for size in (len(tw) - 1, len(tw), len(tw) + 1):
            if size < 2 or size > len(toks):
                continue
            for i in range(len(toks) - size + 1):
                win = toks[i:i + size]
                low = [re.sub(r"[^a-z']", "", w.lower()) for w in win]
                if not (set(low) & (set(tw) - stop)) or set(low) - stop <= set(tw):
                    continue                          # "roofing and guttering" is the trade, not a misheard name
                missing = [w for w in tw if w not in stop and w not in low]
                odd = [w for w in low if w not in tw and w not in stop]
                if missing and not all(any(SequenceMatcher(None, o, m).ratio() >= 0.5 for m in missing) for o in odd):
                    continue                          # every extra word must sound like the part of the name it replaces
                score = SequenceMatcher(None, re.sub(r"[^a-z]", "", "".join(low)), flat).ratio()
                if score >= 0.8 and (best is None or (score, size) > best[:2]):
                    best = (score, size, i, size, target)
    if best:
        _s, _n, i, size, target = best
        tail = re.sub(r"^.*?([^A-Za-z']*)$", r"\1", toks[i + size - 1])      # keep "?" or "," after the name
        return " ".join(toks[:i] + [target + tail] + toks[i + size:])
    return text


# words a sentence can open with that lose their capital after "As I mentioned, ": anything else may be a name
# ("Starter is $129 a month", "Google Calendar…")
_PLAIN_START = set("""a an the it it's its that that's this these those there there's they they're you you'll you're your we we're
    we'll our yes no not each every all any most some if when once on in at for from with to by as what which who how and but so
    prices plans calls chats data leads setting cancelling team about here""".split())


def _vary(reply, conv, business_name=""):
    """People don't say the exact same sentence twice in a row: a repeat is reworded (fallbacks) or framed
    ("Like I said, ...")."""
    text = reply.get("text") or ""
    if reply.pop("varied", False):
        return text
    recent = [m.get("text") for m in (conv.get("messages") or [])[-8:] if m.get("role") == "agent" and m.get("text")]
    if not text or not any(m == text or (reply.get("path") == "bank" and m.startswith(text)) for m in recent):
        return text
    path = reply.get("path")
    if path == "fallback" or text.endswith(_UNKNOWN_OFFER):   # another question it can't answer: never "As I mentioned"
        alt = next((a for a in _FALLBACK_ALTS if a not in recent), None)
        return alt or text
    if path == "identity":
        if text.startswith("I'm an AI"):
            return "That's right, I'm an AI, not a person. What can I help you with?"
        first = text.split(" ", 1)[0].strip(",.")
        keep = first in ("I", "I'm", "I've", "I'll", "I'd") or (business_name and text.startswith(business_name.split()[0]))
        return "As I said, " + (text if keep else text[:1].lower() + text[1:])
    if path in ("bank", "fact", "llm"):
        first = text.split(" ", 1)[0].strip(",.")
        return "As I mentioned, " + (text[:1].lower() + text[1:] if first.lower() in _PLAIN_START else text)
    return text


def _ease_offers(text, conv):
    """A receptionist offers a quote once, not after every answer: if one of the last two replies already
    offered, this one just answers."""
    if not text or not _OFFER_TAIL.search(text):
        return text
    recent = [m.get("text") or "" for m in (conv.get("messages") or [])[-4:] if m.get("role") == "agent"][-2:]
    if not any(_OFFER_TAIL.search(r) for r in recent):
        return text
    trimmed = _OFFER_TAIL.sub("", text).strip()
    return trimmed if len(trimmed) > 15 and trimmed[-1] in ".!?" else text   # never leave "…, so" hanging


def new_conversation(tenant, channel, visitor_id):
    now = db.now()
    return {"_id": db.new_id("c"), "tenant_id": tenant["_id"], "channel": channel, "visitor_id": visitor_id,
            "messages": [], "state": _blank_state(), "lead_id": None, "outcome": None,
            "created_at": now, "updated_at": now}


def load_conversation(tenant, conversation_id, channel, visitor_id):
    """Existing conversation of this tenant and visitor, or a new (unsaved) one. Matching the visitor
    stops anyone who learns a conversation id from reading or continuing someone else's chat."""
    if conversation_id:
        conv = db.conversations.find_one({"_id": conversation_id, "tenant_id": tenant["_id"],
                                          "visitor_id": visitor_id})
        if conv:
            return conv
    return new_conversation(tenant, channel, visitor_id)


def _blank_state():
    return {"flow": None, "lead": {}, "asked": [], "fallbacks": 0, "human_requests": 0,
            "pending": None, "kind": None, "intent": None, "offer": None, "retries": 0}


def warm():
    """Load the embedding model and the intent matrix so the first visitor doesn't wait."""
    embed.warm()
    _intents()


def respond(tenant, conversation, text, channel, dry_run=False):
    """One visitor turn -> Reply (app/models.py). Mutates and (unless dry_run) saves the conversation."""
    # where the visitor is, when the website's edge said: for a phone number written the way it's dialled at home
    token = common.VISITOR_COUNTRY.set(conversation.get("country"))
    try:
        return _respond(tenant, conversation, text, channel, dry_run)
    finally:
        common.VISITOR_COUNTRY.reset(token)


def _respond(tenant, conversation, text, channel, dry_run):
    raw = text = (text or "").strip()
    st0 = conversation.get("state") or {}
    # a name, an address, an email or "my mate Dave" is taken as typed: never "corrected" ("Ty Leake" is not "thanks Leak")
    typed = st0.get("flow") == "qualify" and st0.get("pending") in ("name", "address", "email", "heard_from")
    text = understand.normalise(text, as_typed=typed)   # "hw much 4 guttr cleanin" -> "how much for gutter cleaning"
    # "tilford roofing" -> "Tileford Roofing" (speech recognition slips)
    text = _hear_fix(text, tenant.get("name") or "", spoken=channel in ("voice", "phone"), servers=not own_site.is_ours(tenant))
    if channel in ("voice", "phone"):       # a one-word name: "Rayos" / "Rails" -> "Reyoz" (app/brain/hearing.py)
        from app.services.brain import hearing
        text = hearing.for_tenant(text, tenant)
    text = understand.spoken_digits(text)  # "zero seven seven double oh…" -> "07700…" (numbers read out on calls)
    text = guard.tone_down(text)           # swearing about a problem comes out, so the problem itself gets handled
    conversation.setdefault("state", _blank_state())
    for k, v in _blank_state().items():
        conversation["state"].setdefault(k, v)
    if understand.declines_contact(text):   # "I don't want a quote or a callback": stop offering one
        conversation["state"]["no_offer"] = True
    text = understand.drop_negated(text)    # "I don't need X. I need Y." -> "I need Y."
    text = _carry_on(text, conversation)    # "Or she be." -> "Who would he be? Or she be."
    # a person on the team has (or is about to take) this conversation: store, don't answer
    quiet = None if dry_run else handover.visitor_turn(conversation, raw)
    if quiet:
        _save(conversation, raw, quiet, dry_run)
        return quiet
    _drop_old_offer(conversation)
    pending_before, flow_before = conversation["state"].get("pending"), conversation["state"].get("flow")
    snapshot = {
        "state": copy.deepcopy(conversation["state"]),
        "lead_id": conversation.get("lead_id"),
        "outcome": conversation.get("outcome"),
        "stage": copy.deepcopy(conversation.get("stage")),
    }
    try:
        t = _Turn(tenant, conversation, text, channel, dry_run)
        t.decision = decide.before(t)        # where the conversation is and what it's waiting for, before the layers answer
        reply = t.run()
        st = conversation["state"]
        if not st.get("flow") and not st.get("offer") and _OFFER_TAIL.search(reply.get("text") or ""):
            st["offer"] = st.get("intent") if st.get("intent") in pack.LEAD_INTENTS else "quote"
        prefix = conversation.pop("_handover_prefix", None)
        if prefix:
            reply["text"] = f"{prefix} {reply['text']}"
        if reply.get("path") != "fallback":
            st["fallbacks"] = 0
        reply["text"] = _vary(reply, conversation, tenant.get("name") or "")
        if not st.get("flow") and reply.get("path") != "fallback":
            reply["text"] = _ease_offers(reply["text"], conversation)
        if st.get("no_offer") and not st.get("flow"):   # they said they don't want a quote or a call: answer, don't sell
            trimmed = _OFFER_TAIL.sub("", reply.get("text") or "").strip()
            if len(trimmed) > 15 and trimmed != reply["text"] and trimmed[-1] in ".!?":
                reply["text"], st["offer"] = trimmed, None
        reply["text"] = t.connect_instead(_tidy(reply["text"]))
        _remember_topic(st, t.text)
        layer = layers.layer_for(t, reply, pending_before, flow_before)
        _save(conversation, raw, reply, dry_run, layer, decide.after(t, reply, t.decision, layer))
        return reply
    except Exception:
        conversation["state"] = snapshot["state"]
        conversation["lead_id"] = snapshot["lead_id"]
        conversation["outcome"] = snapshot["outcome"]
        if snapshot["stage"] is None:
            conversation.pop("stage", None)
        else:
            conversation["stage"] = snapshot["stage"]
        raise


def resume_after_no_answer(tenant, conversation, promise):
    """Back on a phone call after nobody on the team could take it (app/voice/twilio.py): a promise of a call back
    within office hours, then the details, unless we have them already. The team isn't rung again on this call.
    -> the line to say (saved to the conversation)."""
    st = conversation.setdefault("state", _blank_state())
    for k, v in _blank_state().items():
        st.setdefault(k, v)
    st["rang_team"] = True
    line = f"Sorry, our experts are all with customers right now. I'll make sure one of them calls you back {promise}."
    if conversation.get("lead_id") or st.get("flow") == "qualify" and st.get("pending") is None:
        reply = _reply(f"{line} I've passed your details on. Is there anything else I can help with?", "flow")
    else:
        lead = st.setdefault("lead", {})
        lead.setdefault("job", "Asked to speak to someone; nobody was free, so we promised a call back")
        lead["callback"] = promise                 # said back when the details are done, and shown on the lead
        t = _Turn(tenant, conversation, "", "phone", False)
        intent = st.get("hot_lead") or "human"     # a hot lead nobody could take: everything a lead gives, then a booking
        on_it = st.get("flow") == "qualify" and st.get("intent") == intent and st.get("pending")
        reply = (t.carry_on(line) if on_it else None) or t.start_flow(intent, line)
    reply["text"] = _tidy(reply["text"])
    now = db.now()
    msg = {"role": "agent", "text": reply["text"], "path": reply["path"], "at": now}
    conversation.setdefault("messages", []).append(msg)
    rest = {k: v for k, v in conversation.items() if k not in ("_id", "messages") and not k.startswith("_")}
    db.conversations.update_one({"_id": conversation["_id"]}, {"$set": {**rest, "updated_at": now}, "$push": {"messages": msg}})
    return reply["text"]


_OFFERED = re.compile(r"\?\s*$|\b(would you like|shall i|do you want|can i|i can (take|have|ask|arrange|get|book)|if you like|let me know|tap)\b", re.I)


def _drop_old_offer(conv):
    """An offer stands until we've said something else. "Would you like a call back?", then a question answered, then
    "ok thanks": that thanks us for the answer, and isn't a yes to a call back offered two messages ago."""
    st = conv["state"]
    if not st.get("offer") or st.get("flow"):
        return
    last = next((m.get("text") or "" for m in reversed(conv.get("messages") or []) if m.get("role") == "agent"), "")
    if last and not _OFFERED.search(last):
        st["offer"] = None


_CARRY_ON = re.compile(r"^\W*(or|and|but|also|plus|i mean)\b", re.I)
_REFERS = re.compile(r"\b(he|she|they|him|her|them|his|hers|their|it|that one)\b", re.I)
_REFERRED = re.compile(r"\b(he|she|they|him|her|them|his|hers|their|who|someone|somebody|person|guy|it)\b", re.I)


def _carry_on(text, conv):
    """A short fragment that only continues the caller's last sentence ("Or she be.", "and the gutters") is read
    together with it. Not while taking details: there a short reply is the answer to our question."""
    if conv["state"].get("flow") == "qualify" or len(text.split()) > 4 or not _CARRY_ON.match(text):
        return text
    prev = next((m.get("text") for m in reversed(conv.get("messages") or []) if m.get("role") == "user"), None)
    # only when it plainly points back at the same person or thing: "Who would he be?" + "Or she be."
    if not prev or len(prev) > 200 or not (_REFERS.search(text) and _REFERRED.search(prev)):
        return text
    return f"{prev.rstrip()} {text}"


def _tidy(text):
    """Never say the same sentence twice in one reply ("Let me take your details…" from two steps)."""
    if not text:
        return text
    out, seen = [], set()
    for sent in guard.split_sentences(text):
        key = re.sub(r"[^a-z ]", "", sent.lower())
        key = "details" if re.match(r"let me take (your|a few) details", key) else key
        if key in seen:
            continue
        seen.add(key)
        out.append(sent)
    return " ".join(out)


def _save(conv, text, reply, dry_run, layer=None, decision=None):
    """Append this turn's messages with $push (not a whole-document replace), so a team member's
    message written meanwhile (app/handover.py) is never overwritten."""
    now = db.now()
    conv.setdefault("messages", [])
    new = [{"role": "user", "text": text, "at": now}]
    if reply["text"]:  # empty while a person has the conversation
        msg = {"role": "agent", "text": reply["text"], "path": reply["path"], "at": now}
        if reply.get("answer_id"):
            msg["answer_id"] = reply["answer_id"]
        if reply.get("sources"):
            msg["sources"] = reply["sources"]
        if layer:
            msg["layer"] = layer        # which layer gave it (app/brain/layers): for finding where to look
        if decision:
            msg["decision"] = decision  # where the conversation went and why (app/brain/decide.py)
        new.append(msg)
    conv["messages"].extend(new)
    conv["updated_at"] = now
    if not dry_run:
        rest = {k: v for k, v in conv.items() if k not in ("_id", "messages") and not k.startswith("_")}
        db.conversations.update_one({"_id": conv["_id"]}, {"$set": rest, "$push": {"messages": {"$each": new}}},
                                    upsert=True)


class _Turn(SafetyLayer, GreetingLayer, ServiceCheckLayer, ProjectScopeLayer,
            StyleColorLayer, ColorDetailsLayer, IntroduceOwnerLayer, WrapUpLayer,
            PricingLayer, ConfirmEndLayer, QuestionsLayer):
    """One turn of a conversation: run() takes STEPS in order; each step and its handlers live in their layer
    (app/brain/layers/, listed in layers.LAYERS)."""

    def __init__(self, tenant, conv, text, channel, dry_run):
        self.tenant, self.conv, self.text, self.channel, self.dry = tenant, conv, text, channel, dry_run
        self.state = conv["state"]
        self.kind = "voice" if channel in ("voice", "phone") else "chat"
        self.region = tenant.get("region") or "uk"
        self.fields = bank.profile_fields(tenant["_id"])
        self.own = business_contacts(tenant, self.fields, self.region)   # never taken as the caller's details
        self.general = not business_categories.is_roofing(tenant)        # not a roofer: none of the roofing pack's steps
        self._vec = None

    # -- helpers --
    @property
    def vec(self):
        if self._vec is None:
            self._vec = embed.embed_one(self.text)
        return self._vec

    def fill(self, s):
        """Fill vocab/profile placeholders; drops any that are blank."""
        return pack.fill_template(s, self.fields, self.region) or re.sub(r"\s*\{[a-z_.]+\}", "", s)

    def v(self, word):
        return pack.vocab(self.region, word)

    def strict(self):
        """Require approved answers on voice and phone, and on our own site."""
        if self.kind == "voice" or own_site.is_ours(self.tenant):
            return True
        modes = self.tenant.get("strict_mode") or {}
        return modes.get("chat", False)

    # -- loop --
    # The steps of a turn, in the order they're tried: the first that answers wins. Each lives in its layer
    # (app/brain/layers/: which layer each step belongs to is layers.STEP_LAYERS). A step returns a reply, None to let
    # the next one try, or STOP: the turn ends here with no reply.
    STEPS = (
        "check_input", "hazard", "emergency_now", "unclear_input", "foreign_language", "privacy", "owner_claim", "leak_report", "tried_that", "product_first", "no_contact", "ours_given",
        "own_number", "when_to_call", "who_calls", "unsure_opening", "ask_away", "several_questions", "about_our_product", "about_the_assistant",
        "human_touch", "introduced_name", "give_number", "when_callback", "what_next", "whatsapp_number",
        "other_number", "area_policy", "come_yourself", "do_you_operate", "unsupported", "in_flow", "wants_person", "cancel_request", "clear_await",
        "offer_reply", "volunteered", "follow_up", "two_questions", "yes_no", "leave_message", "direct_answer", "complaint", "call_me",
        "wants_visit", "needs_service", "say_again", "anything_else", "acknowledged", "off_topic", "trap", "price_outside",
        "price_book_reply", "understand_intent", "small_talk", "person_intent", "business_number", "direct_intent",
        "area_check", "business_fact", "more_for_team", "bank_answer", "our_plans", "fact_answer", "lead_intent", "knowledge_answer",
    )

    # roofing and guttering only: water near electrics, where the roofers travel to, work they don't do, the pack's
    # warnings (ladders, asbestos, insurance excess), roof prices. Skipped for every other kind of business.
    ROOFING_STEPS = frozenset({"hazard", "emergency_now", "leak_report", "area_policy", "come_yourself", "do_you_operate", "unsupported", "needs_service",
                               "trap", "price_outside", "price_book_reply", "area_check"})

    def run(self):
        for step in self.STEPS:
            if self.general and step in self.ROOFING_STEPS:
                continue
            r = getattr(self, step)()
            if r is STOP or r:
                self.step = step             # the step that answered: its layer is this reply's (layers.layer_for)
                return None if r is STOP else r
        return None

    @staticmethod
    def _done(r):
        """A step that always ends the turn, whatever its handler gave (even nothing)."""
        return STOP if r is None else r

    def pending_again(self):
        """The details question we're on, if any, and how to ask it again after answering something else."""
        st = self.state
        pending = st.get("pending") if st.get("flow") == "qualify" else None
        return pending, ((" " + self.question(pending)) if pending else "")



def business_contacts(tenant, fields=None, region=None):
    """The business's own phone numbers and email: the main and on-call numbers, forwarding numbers, its assistant
    number and the numbers its calls ring. Never accepted as a caller's details, so a callback or booking can't be
    made out to the business itself. -> {"phones": {E.164}, "emails": {lowercase}}"""
    region = region or tenant.get("region") or "uk"
    fields = bank.profile_fields(tenant["_id"]) if fields is None else fields
    tel = tenant.get("telephony") or {}
    flow = tel.get("flow") or {}
    raw = [fields.get("phone"), fields.get("on_call_phone"), tel.get("phone_number"), flow.get("business_number")]
    raw += list(((tenant.get("forwarding") or {}).get("numbers") or {}).values()) + list(flow.get("ring_numbers") or [])
    phones = {_phone_key(m.group(1), region) for r in raw if isinstance(r, str) for m in _PHONE_RE.finditer(r)}
    emails = {m.group(0).lower() for m in _EMAIL_RE.finditer(str(fields.get("email") or ""))}
    return {"phones": phones, "emails": emails}
