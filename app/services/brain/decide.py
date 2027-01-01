"""Decisions: the part of a turn that isn't a layer. It runs around the layers (app/brain/layers), never inside them,
and never changes what's said.

Before the layers answer, before(): where the conversation is (its stage, one of layers.STAGES), what it's waiting
for (the details question asked, an offer, "anything else?") and the layer it therefore expects, and the layer the
message's own words point to. The turn carries this as turn.decision while the layers work.

After they have, after(): which layer answered (layers.layer_for) and with which step, whether the conversation moved
and how, why (in words: the justification), and what's handed on to the next stage:
    next    on to the following stage                       service check -> project scope
    ahead   on, past stages with nothing to do              greeting -> wrap-up ("I'd like a quote": name first)
    stay    still in the same stage                         the next details question of the same stage
    aside   answered alongside, then back where it was      a price question while taking details
    back    to an earlier stage                             the job's details after the contact details
    end     the call is over                                goodbye
The hand-over is the context the next stage needs: the service and what about it, the kind of enquiry, the job,
which details are already in hand (their names only, never the values), the question being asked, an offer waiting.

Saved: conversation["stage"] = {"now", "trail", "handover"}; each reply's message gets "decision" = {"from", "to",
"move", "why", "step"}, plus "expected" when the layer that answered isn't the one the conversation was waiting for
(or the message's words named), and "gap" when the assistant didn't know: the layer the question was about. Counting
gaps by layer is how to see which layer to make clearer.
"""
import re

from app.services.brain import layers

ALONGSIDE = {"safety", "questions", "pricing"}   # answered without moving the call on (pricing: from wrap-up and back)
TRAIL = 30                                      # stages remembered per conversation

DETAIL_WORDS = {"name": "their name", "phone": "a phone number", "email": "an email address", "postcode": "the postcode",
                "address": "the address", "job": "what the job is", "urgency": "how urgent it is",
                "property_type": "the type of property", "storeys": "how many storeys", "insurance": "if it's an insurance claim",
                "preferred_time": "a good time", "heard_from": "how they heard about the business"}

STEP_WHY = {   # what each step of a turn (respond._Turn.STEPS) responds to: the first half of the justification
    "check_input": "the message itself was a problem (abuse, trying to change the assistant's rules, too long)",
    "hazard": "a safety hazard (water near electrics, burning)", "emergency_now": "an emergency happening now (water coming in, a roof coming down)",
    "leak_report": "a leak reported and nothing more (is water coming in now?)",
    "unclear_input": "it couldn't be read",
    "foreign_language": "it wasn't in English", "privacy": "a privacy request",
    "owner_claim": "someone saying they're the owner and giving orders", "ours_given": "the business's own number given as theirs",
    "no_contact": "no number or email to give, or would rather not give it",
    "own_number": "about their own phone number", "who_calls": "who will call them back", "when_to_call": "when they can call the business",
    "unsure_opening": "\"not sure\" with nothing asked", "ask_away": "they have a question to ask",
    "several_questions": "several questions at once", "about_the_assistant": "about the assistant itself",
    "tried_that": "what our own receptionist told them to do didn't work",
    "product_first": "our own receptionist, sure what about the product is being asked",
    "about_our_product": "our own receptionist, asked about the product",
    "human_touch": "everyday conversation", "introduced_name": "they said their name", "give_number": "they offered their number",
    "when_callback": "when someone will call back", "what_next": "what happens next", "whatsapp_number": "a WhatsApp number",
    "other_number": "another number for the team", "area_policy": "people outside the area",
    "come_yourself": "asking the assistant to come out", "do_you_operate": "whether the business works somewhere",
    "unsupported": "work the business doesn't do", "in_flow": "their details being taken",
    "wants_person": "asking for a person", "cancel_request": "cancelling their request", "clear_await": "the question they had",
    "offer_reply": "a reply to an offer", "volunteered": "details given before they were asked", "follow_up": "a follow-up",
    "two_questions": "two questions in one", "yes_no": "a bare yes, no, thanks or bye", "direct_answer": "a yes-or-no question about the business",
    "leave_message": "asking to leave a message", "off_topic": "nothing to do with the business",
    "more_for_team": "more about the enquiry the team already has",
    "complaint": "a complaint", "call_me": "asking to be called", "wants_visit": "asking for a quote or a visit",
    "needs_service": "what needs doing", "say_again": "asking to hear it again", "anything_else": "\"anything else?\" answered",
    "acknowledged": "\"okay\" with nothing asked", "trap": "a question the assistant must not answer",
    "price_outside": "a price or budget outside the range", "price_book_reply": "a price from the price book",
    "our_plans": "what our own plans cost (our receptionist on our website)",
    "understand_intent": "what the message is", "small_talk": "small talk", "person_intent": "asking for a person",
    "business_number": "the company's registration numbers", "direct_intent": "an emergency, an existing job, a complaint, a sale or a job seeker",
    "area_check": "whether the business covers an area", "business_fact": "a fact about the business",
    "bank_answer": "a question with an approved answer", "fact_answer": "a fact from the business profile",
    "lead_intent": "a job the business may do", "knowledge_answer": "a question for the website (or not known)",
}
_ANYTHING_ELSE = re.compile(r"anything else (i can|we can|to) help", re.I)


def _name(key):
    return layers.BY_KEY[key]["name"] if key in layers.BY_KEY else key


def _last_agent(conv):
    return next((m for m in reversed(conv.get("messages") or []) if m.get("role") == "agent"), {})


def before(turn):
    """Before the layers answer: the stage, what we're waiting for, the layer that would answer it, and the layer the
    message's words point to."""
    conv, st = turn.conv, turn.state
    stage = (conv.get("stage") or {}).get("now") or "greeting"
    pending = st.get("pending") if st.get("flow") == "qualify" else None
    if pending:
        waiting, expected = f"waiting for {DETAIL_WORDS.get(pending, pending)}", layers.question_layer(pending)
    elif st.get("offer"):
        waiting, expected = "waiting for a yes or no to an offer", "service_check"
    elif _ANYTHING_ELSE.search(_last_agent(conv).get("text") or ""):
        waiting, expected = "asked if there's anything else", "confirm_end"
    else:
        waiting, expected = None, None
    return {"stage": stage, "waiting": waiting, "expected": expected, "words": layers.topic_layer(turn.text)}


def _move(old, new):
    if new == old:
        return "stay"
    order = layers.STAGES
    a, b = order.index(old) if old in order else 0, order.index(new) if new in order else 0
    return "next" if b == a + 1 else "ahead" if b > a else "back"


def handover(turn):
    """What the next stage needs to know (never a caller's details themselves, only which ones are in hand)."""
    st = turn.state
    lead, topic = st.get("lead") or {}, st.get("topic") or {}
    return {k: v for k, v in {
        "service": topic.get("service"), "about": topic.get("aspect"), "kind": st.get("kind"), "intent": st.get("intent"),
        "job_given": bool(lead.get("job")),
        "details_in_hand": sorted(k for k, v in lead.items() if v not in (None, "", "not given") and k in DETAIL_WORDS),
        "asking": st.get("pending") if st.get("flow") == "qualify" else None, "offer": st.get("offer"),
    }.items() if v}


def after(turn, reply, before_, layer):
    """After the layers: where the conversation is now, how it moved, and why. Saves the stage on the conversation;
    -> the decision for the reply's message."""
    conv, st = turn.conv, turn.state
    step = getattr(turn, "step", None)
    old = before_["stage"]
    actions = {a.get("type") for a in (reply or {}).get("actions") or []}
    pending = st.get("pending") if st.get("flow") == "qualify" else None
    if "end" in actions:
        new, move = "confirm_end", "end"
    elif pending:                                       # taking details: the stage of the question being asked
        new = layers.question_layer(pending) or "wrap_up"
        move = "aside" if (getattr(turn, "side", False) and new == old) else _move(old, new)
    elif layer in ALONGSIDE:
        new, move = old, "aside"
    else:
        new = layer if layer in layers.STAGES else old
        move = _move(old, new)

    what = ("a question while their details were being taken" if step == "in_flow" and getattr(turn, "side", False)
            else STEP_WHY.get(step) or "the message")
    if move == "end":
        then = "The conversation ends here."
    elif move == "aside":
        then = f"Answered alongside: still at {_name(new)}" + (f", {before_['waiting']}." if pending and before_["waiting"] else ".")
    else:
        verb = {"next": "On to", "ahead": "On to", "stay": "Still at", "back": "Back to"}[move]
        then = f"{verb} {_name(new)}" + (f": asking for {DETAIL_WORDS.get(pending, pending)}." if pending
                                         else ": waiting for a yes or no to the offer." if st.get("offer") else ".")
    why = f"{what[0].upper()}{what[1:]}: {_name(layer)} answered. {then}"
    expected = before_["expected"] or before_["words"]
    decision = {"from": old, "to": new, "move": move, "step": step, "why": why}
    if expected and expected != layer:
        decision["expected"] = expected                 # not the layer we were waiting for (or its words named)
    if (reply or {}).get("path") == "fallback":
        decision["gap"] = before_["words"] or layer     # it didn't know: a gap in this layer

    stage = conv.get("stage") or {}
    trail = list(stage.get("trail") or [])
    if not trail or trail[-1] != new:
        trail = (trail + [new])[-TRAIL:]
    conv["stage"] = {"now": new, "trail": trail, "handover": handover(turn)}
    return decision
