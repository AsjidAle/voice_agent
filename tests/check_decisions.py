"""The decision function (app/brain/decide.py), around the layers: before each turn where the conversation is and what
it's waiting for; after it, which layer answered, how the conversation moved (next, ahead, stay, aside, back, end),
why in words, and what's handed to the next stage (never a caller's details themselves). A price question while
taking details goes aside to Pricing and back; a goodbye ends it; "I don't know" is a gap in a layer. Every step has
words for its justification. Throwaway database; the replies themselves are checked by check_brain_replies.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import brain_replies  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db, tenant = brain_replies.setup()

from app.services.brain import decide, layers  # noqa: E402
from app.services.brain.respond import _Turn, new_conversation, respond  # noqa: E402


def call(lines, channel="voice"):
    conv = new_conversation(tenant, channel, "decisions")
    conv["messages"] = []
    out = []
    for say in lines:
        respond(tenant, conv, say, channel, dry_run=True)
        out.append(conv["messages"][-1].get("decision") or {})
    return conv, out


conv, d = call(["Hi", "I'd like a quote for gutter cleaning", "John Smith", "How much does it cost?", "07700 900123", "LS1 4AB"])
ok([x["to"] for x in d] == ["greeting", "wrap_up", "wrap_up", "wrap_up", "project_scope", "project_scope"]
   and [x["move"] for x in d] == ["stay", "ahead", "stay", "aside", "back", "stay"],
   f"a quote call: greeting, on to taking details, a price question aside, back to the job's details ({[(x['to'], x['move']) for x in d]})")
ok(d[1]["why"] == "Asking for a quote or a visit: Service check answered. On to Wrap-up: asking for their name."
   and d[3]["why"].startswith("A question while their details were being taken: Pricing answered. Answered alongside: still at Wrap-up"),
   f"each move says why ({d[3]['why']})")
h = conv["stage"]["handover"]
ok(h.get("service") == "gutter_cleaning" and h.get("asking") == "address" and {"name", "phone", "postcode"} <= set(h["details_in_hand"])
   and "John" not in str(conv["stage"]) and "07700" not in str(conv["stage"]),
   f"the hand-over: the service, the details in hand (by name only), the question being asked ({h})")
ok(conv["stage"]["now"] == "project_scope" and conv["stage"]["trail"] == ["greeting", "wrap_up", "project_scope"],
   "the conversation's stage and the stages it went through")

_, d = call(["What colour gutters can I have?", "Thanks, bye"])
ok(d[0]["to"] == "style_color" and d[1]["move"] == "end" and d[1]["to"] == "confirm_end",
   f"on to Style and color for a colour question, the end on goodbye ({[(x['to'], x['move']) for x in d]})")

_, d = call(["Is your van electric?"])
ok(d[0].get("gap") and d[0]["move"] == "aside", f"not known: a gap in the layer it was about ({d[0]})")

_, d = call(["What's the weather tomorrow?"])
ok(d[0]["step"] == "off_topic" and not d[0].get("gap") and d[0]["move"] == "aside",
   f"nothing to do with the business: one polite line, not a gap in what the assistant knows ({d[0]})")

_, d = call(["I'd like a quote", "Before that, how much does it cost?"])
ok(d[1].get("expected") == "wrap_up" and d[1]["move"] == "aside",
   "not the answer the conversation was waiting for: what it expected is kept")

ok(all(decide.STEP_WHY.get(s) for s in _Turn.STEPS) and set(decide.ALONGSIDE) <= set(layers.BY_KEY),
   f"every step has words for its justification ({[s for s in _Turn.STEPS if not decide.STEP_WHY.get(s)] or 'all'})")
db._client.drop_database("va_brain_replies")
