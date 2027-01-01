"""Answer Bank: pack entries built from the profile, owner-written answers, and live matching.

Only "approved" entries are matched live. Matching is question-to-question cosine similarity over
every paraphrase of every approved entry (a few hundred vectors per tenant, ~1 ms).
"""
import re

import numpy as np

from app.utils import config, embed, llm
from app.models import db
from app.models.industry import roofing_guttering as pack


def profile_fields(tenant_id):
    """-> {key: value} flattened from profiles.fields."""
    prof = db.profiles.find_one({"_id": tenant_id}) or {}
    return {k: (f.get("value") if isinstance(f, dict) else f) for k, f in (prof.get("fields") or {}).items()}


def owner_set(tenant_id):
    """-> keys of profile facts the owner typed or confirmed themselves (profile, hours editor, review list)."""
    prof = db.profiles.find_one({"_id": tenant_id}, {"fields": 1}) or {}
    return {k for k, f in (prof.get("fields") or {}).items() if isinstance(f, dict) and f.get("origin") == "owner_edit"}


def _vouched(source_ids, mine):
    """An answer that only repeats facts the owner set needs no second approval."""
    return bool(source_ids) and all(k in mine for k in source_ids)


def _region(tenant_id):
    t = db.tenants.find_one({"_id": tenant_id}, {"region": 1}) or {}
    return t.get("region") or "uk"


# Pack answers reworded since they were copied into businesses' answer banks: old wording -> new. Only entries the
# owner hasn't edited (source "pack") are touched; their recorded audio is dropped so it's made again.
_REWORDED = {
    "I can't see job details, but I can take a message and have the office get back to you. Can I take your name?":
        "I can't see job details from here, but I can have the office call you back about your job. Can I take your name?",
    "Thanks. I can take a short message for the team.":
        "Thanks. I'll pass your details to the team, and they'll be in touch if it's of interest.",
    "Thanks for your interest. I can take your name and number and pass them to the team.":
        "Thanks for your interest. I'll pass your name and number to the team so they can get in touch.",
}


def refresh_reworded():
    """Startup: bring stored pack answers up to the current wording. -> entries changed."""
    n = 0
    tenants = set()
    for old, new in _REWORDED.items():
        for d in db.answer_bank.find({"source": "pack", "answer": old}, {"tenant_id": 1}):
            db.answer_bank.update_one({"_id": d["_id"]}, {"$set": {"answer": new, "audio": {}, "updated_at": db.now()}})
            tenants.add(d["tenant_id"])
            n += 1
    for tid in tenants:
        invalidate(tid)
    return n


def rebuild_bank(tenant_id):
    """(Re)generate pack entries from the profile; keep owner edits and statuses. -> entries changed."""
    fields, region, mine = profile_fields(tenant_id), _region(tenant_id), owner_set(tenant_id)
    existing = {d["template_key"]: d for d in db.answer_bank.find(
        {"tenant_id": tenant_id, "template_key": {"$ne": None}})}
    inserts, updates, to_embed = [], [], []
    from app.models import business_categories
    from app.services import own_site
    tenant = db.tenants.find_one({"_id": tenant_id}) or {}
    entries = pack.PACK + pack.custom_entries(fields)
    if not business_categories.is_roofing(tenant):
        # a dentist isn't offered "How often should gutters be cleaned?" to approve: only what any business answers.
        # Roofing starters it was offered before and never took up are retired below; any it approved or edited stay
        entries = [e for e in entries if e["template_key"] in pack.GENERAL_KEYS]
        existing = {k: d for k, d in existing.items()
                    if k in pack.GENERAL_KEYS or k.startswith(own_site.PREFIX)
                    or (d.get("source") == "pack" and d["status"] == "suggested")}
    if own_site.is_ours(tenant):
        # a product, not a trade: "Do you do it?" (a service called "IT") must never answer "can you fix it?"
        entries = [e for e in entries if e["template_key"] in pack.GENERAL_KEYS]
        entries = entries + own_site.entries()          # our own receptionist: what the product does (app/own_site.py)

    for entry in entries:
        key = entry["template_key"]
        doc = existing.pop(key, None)
        # the platform's own facts about its product need no profile and no second approval
        r = ({"questions": entry["questions"], "answer": entry["answer"], "source_ids": ["platform"]} if entry.get("ours")
             else pack.render_entry(entry, fields, region))
        if doc and doc["status"] == "deleted":
            continue                                    # the business deleted it: never recreated or changed
        if r is None:
            if doc and doc.get("source") == "pack" and doc["status"] != "hidden":
                updates.append((doc["_id"], {"status": "hidden", "hidden_reason": "missing_facts"}, None))
            continue
        if doc is None:
            new = {"_id": db.new_id("ab"), "tenant_id": tenant_id, "questions": r["questions"],
                   "pack_questions": r["questions"], "vectors": None, "answer": r["answer"],
                   "template_key": key, "source": "pack", "source_ids": r["source_ids"],
                   "status": "approved" if entry.get("ours") or _vouched(r["source_ids"], mine) else "suggested",
                   "approved_by": "platform" if entry.get("ours") else "profile" if _vouched(r["source_ids"], mine) else None,
                   "intent": entry["intent"], "audio": {}, "hits": 0, "updated_at": db.now()}
            inserts.append(new)
            to_embed.append(new)
            continue
        changes = {}
        if doc["status"] == "hidden" and doc.get("hidden_reason") == "missing_facts":
            changes.update(status="suggested", hidden_reason=None)  # the facts are back
        if doc.get("source") != "owner" and doc["answer"] != r["answer"]:
            changes.update(answer=r["answer"], audio={}, source_ids=r["source_ids"])
        owner_edited_questions = doc["questions"] != doc.get("pack_questions", doc["questions"])
        if not owner_edited_questions and doc["questions"] != r["questions"]:
            changes.update(questions=r["questions"], pack_questions=r["questions"])
        status = changes.get("status", doc["status"])
        if status == "suggested" and doc.get("source") != "owner" and _vouched(r["source_ids"], mine):
            changes.update(status="approved", approved_by="profile")   # the owner has since set these facts
        if changes:
            updates.append((doc["_id"], changes, changes.get("questions")))

    for doc in existing.values():  # template no longer in the pack
        if doc.get("source") == "pack" and doc["status"] not in ("hidden", "deleted"):
            updates.append((doc["_id"], {"status": "hidden", "hidden_reason": "retired"}, None))

    _embed_docs(to_embed, [u for u in updates if u[2]])
    if inserts:
        db.answer_bank.insert_many(inserts)
    for _id, changes, _q in updates:
        changes["updated_at"] = db.now()
        db.answer_bank.update_one({"_id": _id}, {"$set": changes})
    invalidate(tenant_id)
    return len(inserts) + len(updates)


def rebuild_site_answers(tenant_id, found):
    """The website's own questions and answers (app/ingest/site_answers.py) as entries, one per question and keyed by
    it ("site:<hash>"), so a new crawl updates them. Approved when the answer is short enough to say, else suggested
    for the owner to trim; a heading from an article or blog post ("check") is suggested too, and one approved from
    the site before that rule goes back to suggested unless the owner has touched it. Gone from the site: hidden. The
    owner's edits and the ones they hid or deleted are left as they are. -> entries added or changed."""
    import hashlib
    existing = {d["template_key"]: d for d in db.answer_bank.find(
        {"tenant_id": tenant_id, "template_key": {"$regex": "^site:"}})}
    inserts, updates = [], []
    for f in found:
        norm = re.sub(r"[^a-z0-9]+", " ", f["question"].lower()).strip()
        key = "site:" + hashlib.sha1(norm.encode()).hexdigest()[:16]
        doc = existing.pop(key, None)
        status = "approved" if f["whole"] and not f.get("check") else "suggested"
        if doc is None:
            inserts.append({"_id": db.new_id("ab"), "tenant_id": tenant_id, "questions": [f["question"]],
                            "pack_questions": [f["question"]], "vectors": None, "answer": f["answer"], "template_key": key,
                            "source": "site", "source_ids": [f["url"]], "status": status,
                            "approved_by": "site" if status == "approved" else None, "intent": None, "layer": f["layer"],
                            "audio": {}, "hits": 0, "updated_at": db.now()})
            continue
        if doc["status"] == "deleted" or (doc["status"] == "hidden" and doc.get("hidden_reason") != "gone_from_site"):
            continue                                    # the owner hid or deleted it
        changes = {"layer": f["layer"], "source_ids": [f["url"]]}
        if doc.get("hidden_reason") == "gone_from_site":
            changes.update(status=status, hidden_reason=None)   # back on the site
        if doc.get("source") != "owner" and doc["answer"] != f["answer"]:
            changes.update(answer=f["answer"], audio={}, status=status,
                           approved_by="site" if status == "approved" else None)
        elif f.get("check") and doc["status"] == "approved" and doc.get("approved_by") == "site" and doc.get("source") != "owner":
            changes.update(status="suggested", approved_by=None)     # approved by the import alone: the owner decides now
        if any(doc.get(k) != v for k, v in changes.items()):
            updates.append((doc["_id"], changes))
    for doc in existing.values():                       # no longer on the site
        if doc.get("source") == "site" and doc["status"] not in ("hidden", "deleted"):
            updates.append((doc["_id"], {"status": "hidden", "hidden_reason": "gone_from_site"}))
    _embed_docs(inserts, [])
    if inserts:
        db.answer_bank.insert_many(inserts)
    for _id, changes in updates:
        changes["updated_at"] = db.now()
        db.answer_bank.update_one({"_id": _id}, {"$set": changes})
    invalidate(tenant_id)
    return len(inserts) + len(updates)


def _embed_docs(new_docs, updates):
    """Embed all question lists in one batch; writes `vectors` into the docs / change sets."""
    groups = [d["questions"] for d in new_docs] + [u[2] for u in updates]
    flat = [q for g in groups for q in g]
    if not flat:
        return
    vecs, i = embed.embed(flat).tolist(), 0
    targets = new_docs + [u[1] for u in updates]
    for target, qs in zip(targets, groups):
        target["vectors"] = vecs[i:i + len(qs)]
        i += len(qs)


# ---------- live index ----------

def _load(tenant_id):
    """-> (entries, matrix, row_owner) over every question vector of approved entries."""
    from app.services import own_site
    entries, rows, owner = [], [], []
    ours = own_site.is_ours(db.tenants.find_one({"_id": tenant_id}, {"public_key": 1}))
    for d in db.answer_bank.find({"tenant_id": tenant_id, "status": "approved"}):
        if ours and (d.get("template_key") or "").startswith("site:"):
            continue      # our own pages, read back: app/own_site.py is the source, and an old crawl outlives an offer
        vecs = d.get("vectors") or []
        if not vecs:
            continue
        entries.append(d)
        rows.extend(vecs)
        owner.extend([len(entries) - 1] * len(vecs))
    matrix = np.array(rows, dtype=np.float32) if rows else np.zeros((0, 384), dtype=np.float32)
    return entries, matrix, owner


_index = embed.TenantIndex(lambda tid: _load(tid))


def invalidate(tenant_id):
    """Drop the live caches after any answer_bank / chunk change."""
    _index.invalidate(tenant_id)
    from app.services.brain import retrieve
    retrieve.invalidate(tenant_id)


TERM_SLACK = 0.08   # how far below BANK_MATCH_MIN a question that names the visitor's exact term may score


def match(tenant_id, text, vec=None, min_score=None):
    """-> (entry, score) for the best approved entry above BANK_MATCH_MIN, else None."""
    entries, matrix, owner = _index.get(tenant_id)
    if not entries:
        return None
    vec = embed.embed_one(text) if vec is None else vec
    floor = config.BANK_MATCH_MIN if min_score is None else min_score
    terms = pack.key_terms(text)
    seen = set()
    for row, score in embed.top_k(vec, matrix, 8):
        if score < floor:
            break
        entry = entries[owner[row]]
        if entry["_id"] in seen:
            continue
        seen.add(entry["_id"])
        # embeddings blur close trades ("conservatory roof" ~ "skylights"): every specific term
        # the visitor used must be covered by the answer, or it's not a match
        if pack.covers(entry, terms):
            return entry, score
    # Other words can drown the topic ("a guarantee on new roofs" looks like "do you do new roofs?").
    # When the visitor used a specific term and an approved question asks about exactly that term,
    # accept it a little below the floor.
    if terms:
        for row, score in embed.top_k(vec, matrix, 40):
            if score < floor - TERM_SLACK:
                break
            entry = entries[owner[row]]
            if pack.covers({"questions": entry.get("questions") or []}, terms):
                return entry, score
    return None


def record_hit(entry_id):
    db.answer_bank.update_one({"_id": entry_id}, {"$inc": {"hits": 1}})


# ---------- owner answers ----------

def paraphrases(question, n=3):
    """A few rewordings of a question from the LLM; [] when it's down."""
    if not llm.available():
        return []
    try:
        text = llm.chat([
            {"role": "system", "content": "Rewrite the customer's question in different words. "
                                          f"Give {n} short versions, one per line, no numbering, nothing else."},
            {"role": "user", "content": question}], max_tokens=120, temperature=0.5, timeout=20,
            priority="background")
    except llm.LLMUnavailable:
        return []
    lines = [re.sub(r"^[\s\-*\d.)]+", "", ln).strip() for ln in text.splitlines()]
    return [ln for ln in lines if 3 < len(ln) < 200][:n]


def add_owner_answer(tenant_id, question, answer, source_ids=None):
    """Turn an unanswered question into an approved owner entry. -> answer id."""
    questions, seen = [], set()
    for q in [question.strip()] + paraphrases(question):
        if q and q.lower() not in seen:
            seen.add(q.lower())
            questions.append(q)
    doc = {"_id": db.new_id("ab"), "tenant_id": tenant_id, "questions": questions,
           "vectors": embed.embed(questions).tolist(), "answer": answer.strip(), "template_key": None,
           "source": "owner", "source_ids": source_ids or [], "status": "approved", "intent": None,
           "audio": {}, "hits": 0, "updated_at": db.now()}
    db.answer_bank.insert_one(doc)
    invalidate(tenant_id)
    return doc["_id"]
