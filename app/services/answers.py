"""The Answer Bank (approved answers the assistant gives word for word) and the questions it couldn't answer.

Answers written by a rep wait as "suggested" until a manager or the owner approves them: what customers hear is
always approved (the route decides draft_only from the role and passes it in).

Deleting an answer keeps its record with status "deleted" (when, by whom, and the status it had): the business never
sees it again, the assistant never uses it, and rebuilding the starter or website answers never brings it back.
"""
from app.models import db
from app.services import pricing
from app.http.controllers.base import ApiError
from app.utils.common import out, owned, try_import
from app.services.knowledge import clean_questions, embed_questions, invalidate

_BY_COUNT = [("count", -1), ("last_at", -1)]
VISIBLE = ("suggested", "approved", "hidden")    # every status but "deleted"


def _questions(questions):
    """Cleaned, de-duplicated questions; at least one."""
    questions = clean_questions(questions)
    if not questions:
        raise ApiError("Add at least one question", 422)
    return questions


# ---------- answers ----------

def list_answers(tenant, status=None):
    if status and status not in VISIBLE:
        return {"answers": []}
    query = {"tenant_id": tenant["_id"], "status": status or {"$in": list(VISIBLE)}}
    return {"answers": out(list(db.answer_bank.find(query, {"vectors": 0}).sort([("source", 1), ("updated_at", -1)])))}


def _live(answer_id, tenant):
    """The business's answer, or 404 when it doesn't exist or was deleted."""
    doc = owned(db.answer_bank, answer_id, tenant)
    if doc.get("status") == "deleted":
        raise ApiError("This answer was deleted", 404)
    return doc


def insert_answer(tenant_id, questions, answer, status="approved", intent=None):
    """Create an owner-written Answer Bank entry. -> doc."""
    questions = _questions(questions)
    doc = {"_id": db.new_id("ab"), "tenant_id": tenant_id, "questions": questions,
           "vectors": embed_questions(questions), "answer": answer.strip(), "template_key": None,
           "source": "owner", "source_ids": [], "status": status, "intent": intent,
           "audio": {}, "hits": 0, "updated_at": db.now()}
    db.answer_bank.insert_one(doc)
    invalidate(tenant_id)
    return doc


def create_answer(tenant, questions, answer, status, intent, draft_only):
    status = "suggested" if draft_only and status == "approved" else status
    return out(insert_answer(tenant["_id"], questions, answer, status, intent))


def update_answer(tenant, answer_id, changes):
    """changes: the fields sent (answer, questions, status, ...)."""
    doc = _live(answer_id, tenant)
    if "status" in changes and changes["status"] is None:
        changes.pop("status")
    if "status" in changes:
        changes["hidden_reason"] = None   # an owner decision overrides the bank's automatic hiding
    if changes.get("answer") is not None:
        text = changes["answer"].strip()
        if not text:
            raise ApiError("The answer can't be empty", 422)
        changes["answer"] = text
        if text != doc["answer"]:
            # owner wording wins over the pack template; old recordings no longer match
            changes.update(source="owner", audio={})
    else:
        changes.pop("answer", None)
    if changes.get("questions") is not None:
        changes["questions"] = _questions(changes["questions"])
        if changes["questions"] != doc["questions"]:
            changes["vectors"] = embed_questions(changes["questions"])
    else:
        changes.pop("questions", None)
    changes["updated_at"] = db.now()
    db.answer_bank.update_one({"_id": answer_id}, {"$set": changes})
    invalidate(tenant["_id"])
    return out(db.answer_bank.find_one({"_id": answer_id}))


def delete_answer(tenant, answer_id, user_id=None, impersonated_by=None):
    """Remove an answer from the business: kept on record as "deleted", never shown or used again (the starter and
    website rebuilds skip it too, so it can't come back). user_id: who (None with the business's API key);
    impersonated_by: the platform admin, when one did it while viewing as the business."""
    doc = _live(answer_id, tenant)
    now = db.now()
    db.answer_bank.update_one({"_id": answer_id}, {"$set": {
        "status": "deleted", "deleted_at": now, "deleted_by": user_id, "deleted_by_admin": impersonated_by,
        "status_before_delete": doc.get("status"), "hidden_reason": None, "updated_at": now}})
    invalidate(tenant["_id"])
    return {"ok": True, "deleted": True}


def approve_pack(tenant):
    res = db.answer_bank.update_many({"tenant_id": tenant["_id"], "source": "pack", "status": "suggested"},
                                     {"$set": {"status": "approved", "updated_at": db.now()}})
    invalidate(tenant["_id"])
    return {"approved": res.modified_count}


# ---------- questions it couldn't answer ----------

def list_unanswered(tenant, status="open"):
    tid = tenant["_id"]
    items = list(db.unanswered.find({"tenant_id": tid, "status": status}, {"vector": 0}).sort(_BY_COUNT).limit(200))
    answers = {a["_id"]: a for a in db.answer_bank.find(
        {"tenant_id": tid, "_id": {"$in": [i["answer_id"] for i in items if i.get("answer_id")]}}, {"answer": 1})}
    for i in items:
        if i.get("answer_id") in answers:
            i["answer"] = answers[i["answer_id"]].get("answer")
    counts = {r["_id"]: r["n"] for r in db.unanswered.aggregate([
        {"$match": {"tenant_id": tid}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    return {"unanswered": out(items), "counts": counts}


def set_status(tenant, item_id, status):
    """One question: reopen it or dismiss it."""
    owned(db.unanswered, item_id, tenant)
    db.unanswered.update_one({"_id": item_id}, {"$set": {"status": status}})
    return {"ok": True}


def set_status_many(tenant, ids, status, **match):
    """Open questions among `ids` (and matching `match`) -> `status`. -> how many changed."""
    return db.unanswered.update_many({"tenant_id": tenant["_id"], "_id": {"$in": ids}, "status": "open", **match},
                                     {"$set": {"status": status}}).modified_count


def answer_unanswered(tenant, item_id, answer, extra_questions, draft_only):
    """The owner answers a question the assistant couldn't: it becomes an Answer Bank entry."""
    item = owned(db.unanswered, item_id, tenant)
    questions = clean_questions([item["question"], *(extra_questions or [])])
    bank = try_import("app.services.brain.bank")
    if draft_only:          # a rep's answer waits for a manager's approval before customers hear it
        answer_id = insert_answer(tenant["_id"], questions, answer, status="suggested")["_id"]
        db.unanswered.update_one({"_id": item_id}, {"$set": {"status": "answered", "answer_id": answer_id}})
        return {"ok": True, "answer_id": answer_id, "needs_approval": True}
    if bank and hasattr(bank, "add_owner_answer") and not extra_questions:
        answer_id = bank.add_owner_answer(tenant["_id"], item["question"], answer.strip())
        invalidate(tenant["_id"])
    else:
        answer_id = insert_answer(tenant["_id"], questions, answer)["_id"]
    db.unanswered.update_one({"_id": item_id}, {"$set": {"status": "answered", "answer_id": answer_id}})
    return {"ok": True, "answer_id": answer_id}


def price_gaps(tenant):
    """Price questions the price book had no line for, most asked first, each with a starting description."""
    from app.services.brain.respond import _service_in
    items = list(db.unanswered.find({"tenant_id": tenant["_id"], "status": "open", "fact_topic": "price"},
                                    {"question": 1, "count": 1, "last_at": 1}).sort(_BY_COUNT).limit(12))
    return {"gaps": out([{**i, "job": pricing.gap_job(i["question"]), "service": _service_in(i["question"])} for i in items])}
