"""The brain's layers (app/brain/layers): every step belongs to a layer that's part of the turn; each layer's file
lists its steps in the order the turn tries them; every question taken while getting details belongs to a layer; the
stages lead where they should (wrap-up to pricing and back, then confirm and end); replies are filed under the right
layer; and the replies are still the approved ones, tests/brain_replies.jsonl (about 1,400 turns, ~40 s).

After changing a layer on purpose:  .venv/bin/python tests/brain_replies.py record tests/brain_replies.jsonl
then read `git diff tests/brain_replies.jsonl` (each changed reply, with its layer) before committing it.
One PASS/FAIL line per check."""
import importlib
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import brain_replies  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
GOLDEN = os.path.join(ROOT, "tests", "brain_replies.jsonl")

out = os.path.join(tempfile.mkdtemp(prefix="va-brain-check-"), "now.jsonl")
rows, _called = brain_replies.record(out, trace=False)        # sets the app up (throwaway database) and runs the corpus

from app.services.brain import layers  # noqa: E402
from app.services.brain.respond import _Turn  # noqa: E402
from app.models.industry import roofing_guttering as pack  # noqa: E402

owner = layers.step_layers()
ok(all(s in owner for s in _Turn.STEPS) and len(set(_Turn.STEPS)) == len(_Turn.STEPS),
   f"every step of a turn belongs to a layer ({[s for s in _Turn.STEPS if s not in owner] or 'all'}), once each")
mixed = {c.__module__.rsplit('.', 1)[-1] for c in _Turn.__mro__[1:-1]}
ok(mixed == set(layers.BY_KEY), f"every layer is a file whose steps are part of the turn ({sorted(set(layers.BY_KEY) ^ mixed) or 'all'})")

wrong = []
for key in layers.BY_KEY:
    doc = importlib.import_module(f"app.services.brain.layers.{key}").__doc__ or ""
    m = re.search(r"Steps, in run\(\) order: ([^.]*)", doc)
    said = [s.strip() for s in re.split(r",|\bthen\b|\(", m.group(1)) if re.fullmatch(r"\s*[a-z_]+\s*", s)] if m else []
    said = [s for s in said if s in owner]
    if said != layers.steps_of(key):
        wrong.append((key, said, layers.steps_of(key)))
ok(not wrong, f"each layer's file lists its steps in the order the turn tries them ({wrong or 'all match'})")

fields = [f["key"] for f in pack.QUALIFY_FIELDS] if isinstance(pack.QUALIFY_FIELDS[0], dict) else list(pack.QUALIFY_FIELDS)
ok(all(k in layers.QUESTION_LAYERS for k in fields) and layers.question_layer("c_ab12") == "project_scope",
   f"every question asked while taking details belongs to a layer ({[k for k in fields if k not in layers.QUESTION_LAYERS] or 'all'})")
nxt = {k: v["next"] for k, v in layers.BY_KEY.items()}
ok(layers.STAGES == ["greeting", "service_check", "project_scope", "style_color", "color_details", "introduce_owner",
                     "wrap_up", "pricing", "confirm_end"]
   and nxt["wrap_up"] == ["pricing", "confirm_end"] and nxt["pricing"] == ["wrap_up"] and nxt["confirm_end"] == []
   and all(nxt[a] == [b] for a, b in zip(layers.STAGES[:6], layers.STAGES[1:7])),
   "the stages in order: greeting to introducing the owner, wrap-up, a price question and back, confirm and end")

chat = {r["say"]: r.get("layer") for r in rows if "[chat 1]" in r["id"]}
by_id = {r["id"]: r for r in rows}
EXPECT = {"Hi": "greeting", "Who built you?": "greeting", "Do you do fascias and soffits?": "service_check",
          "Do you cover Manchester?": "service_check", "How much for a re-roof?": "pricing",
          "Who owns the company?": "introduce_owner",
          "Can I speak to a real person?": "introduce_owner", "What are your opening hours?": "questions",
          "There's water coming through my light fitting and the electrics are sparking": "safety",
          "Bonjour, je voudrais un devis": "safety"}
miss = {s: (chat.get(s), want) for s, want in EXPECT.items() if chat.get(s) != want}
colour = by_id["call: style and colour [chat 4]"]
if colour.get("layer") != "style_color":
    miss[colour["say"]] = (colour.get("layer"), "style_color")
ok(not miss, f"questions are filed under the layer they belong to ({miss or 'all'})")
flow = [by_id[f"call: quote, greeting to goodbye [chat {i}]"].get("layer") for i in range(1, 16)]
ok(flow[:3] == ["greeting", "service_check", "wrap_up"] and "project_scope" in flow and "confirm_end" in flow,
   f"a quote call goes greeting, service check, wrap-up (name), project scope (the job), confirm and end ({flow})")

golden = brain_replies.load(GOLDEN) if os.path.exists(GOLDEN) else {}
diffs = brain_replies.compare(golden, brain_replies.load(out), fields=("say", "path", "layer", "stage", "move", "gap",
                                                                      "text", "actions", "answer", "sources", "state"))
now = brain_replies.load(out)
for k, f, a, b in diffs[:15]:
    print(f"   {k} ({(now.get(k) or {}).get('layer') or '?'}) — {f}: {a!r} -> {b!r}"[:300])
ok(golden and not diffs, f"the replies are the approved ones in tests/brain_replies.jsonl ({len(rows)} turns, "
   f"{len(diffs)} differences; after a change on purpose, record them again and read the git diff)")
