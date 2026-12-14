"""What each layer of a call can answer for a business: checked after every crawl (and on demand), so the owner sees,
layer by layer, which questions callers ask there the assistant answers and which it can't yet. The ones it can't
are what to add (on the website, in the business profile or as an answer) to make that layer clearer.

The questions: the industry pack's (filed by intent), the assistant's identity questions (Greeting), the business
facts (by topic), the website's own questions (by what they're about), and a few for the stages nothing else asks
about yet (EXTRA). Each is put to the assistant the way a call would (strict: approved answers and facts only, no AI,
so it's quick and it's what a caller would hear), in a fresh conversation, as a dry run. Answered unless the
assistant says it doesn't know (a fallback).

    python scripts/layer_coverage.py [tenant id]     prints it (and saves it, like a crawl does)
"""
from app.services import business_facts, identity
from app.models import db
from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, layers

EXTRA = {   # questions for the stages the pack, identity and facts don't ask about
    "project_scope": ["How long will the job take?", "Do I need to be home for the visit?", "Do you need to get into the loft?"],
    "style_color": ["What colours do you have?", "What styles of tiles do you do?", "Do you do slate as well as tiles?"],
    "color_details": ["Can you match my existing tiles?", "Can I see samples first?", "What finishes are there?"],
    "introduce_owner": ["Who will come out to see me?", "Can I speak to the owner?"],
    "wrap_up": ["What happens next?", "When will someone call me back?"],
    "confirm_end": ["Will I get a confirmation?", "Can I change my appointment?"],
}


def questions_by_layer(tenant):
    """{layer: [question, ...]}: what callers ask in each layer, for this business."""
    fields, region = bank.profile_fields(tenant["_id"]), tenant.get("region") or "uk"
    out, seen = {k: [] for k in layers.BY_KEY}, set()

    def add(layer, q):
        q = (pack.fill_template(q, fields, region) or "").strip() if "{" in (q or "") else (q or "").strip()
        if q and q.lower() not in seen and layer in out:
            seen.add(q.lower())
            out[layer].append(q)
    for e in pack.PACK:
        q = (e.get("questions") or [None])[0]
        add(layers.INTENT_LAYERS.get(e.get("intent")) or layers.topic_layer(q or "") or "questions", q)
    for it in identity.DEFAULT_ITEMS:
        add("greeting", (it.get("asks") or [None])[0])
    for it in business_facts.DEFAULT_ITEMS:
        add(layers.FACT_LAYERS.get(it["key"]) or "questions", (it.get("asks") or [None])[0])
    for d in db.answer_bank.find({"tenant_id": tenant["_id"], "source": {"$in": ["site", "owner"]},
                                  "template_key": {"$regex": "^site:"}, "status": {"$nin": ["hidden", "deleted"]}},
                                 {"questions": 1, "layer": 1}):
        add(d.get("layer") or "questions", (d.get("questions") or [None])[0])
    for layer, qs in EXTRA.items():
        for q in qs:
            add(layer, q)
    return out


def run(tenant, save=True):
    """-> {layer: {"asked", "answered", "missing": [questions]}}; saved in `coverage` when save."""
    from app.services.brain.respond import new_conversation, respond
    strict = {**tenant, "strict_mode": {"chat": True, "voice": True}}
    report = {}
    for layer, qs in questions_by_layer(tenant).items():
        missing = []
        for q in qs:
            conv = new_conversation(strict, "voice", "coverage")
            conv["messages"] = []
            try:
                r = respond(strict, conv, q, "voice", dry_run=True)
            except Exception:
                r = {"path": "fallback"}
            if (r or {}).get("path") == "fallback":
                missing.append(q)
        report[layer] = {"asked": len(qs), "answered": len(qs) - len(missing), "missing": missing}
    if save:
        db.db.coverage.replace_one({"_id": tenant["_id"]}, {"_id": tenant["_id"], "layers": report, "at": db.now()},
                                   upsert=True)
    return report


def summary(report):
    """'Pricing 12/15, Style and color 1/6, ...': each layer with questions, weakest first."""
    rows = [(k, v) for k, v in report.items() if v["asked"]]
    rows.sort(key=lambda kv: kv[1]["answered"] / kv[1]["asked"])
    return ", ".join(f"{layers.BY_KEY[k]['name']} {v['answered']}/{v['asked']}" for k, v in rows)


def headline(report):
    """One line for the crawl's result: how many it can answer, and the layers least covered."""
    asked = sum(v["asked"] for v in report.values())
    answered = sum(v["answered"] for v in report.values())
    weak = [(k, v) for k, v in report.items() if v["asked"] and v["answered"] < v["asked"]]
    weak.sort(key=lambda kv: kv[1]["answered"] / kv[1]["asked"])
    tail = "; least covered: " + ", ".join(f"{layers.BY_KEY[k]['name']} {v['answered']} of {v['asked']}"
                                          for k, v in weak[:2]) if weak else ""
    return f"It can answer {answered} of {asked} questions callers often ask{tail}"


def latest(tenant_id):
    doc = db.db.coverage.find_one({"_id": tenant_id}) or {}
    return {"layers": doc.get("layers") or {}, "at": doc.get("at")}
