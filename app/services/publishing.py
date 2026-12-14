"""Publishing the assistant: what customers get only changes when the owner publishes. Before a new version goes live
the required facts must be filled in and a quality check (app/brain/evals.py) runs; a drop in accuracy stops it unless
the owner publishes anyway. Then the approved answers are pre-recorded for calls."""
import logging

from app.services import business_facts, identity, questions
from app.models import db
from app.utils.common import out, try_import
from app.services.knowledge import invalidate

log = logging.getLogger(__name__)


def score(ev):
    total = (ev or {}).get("total") or 0
    return (ev.get("passed", 0) / total) if total else None


def run_eval(tenant_id):
    """-> {"passed", "total", "failures"} | {"skipped": True} | {"error": str}."""
    evals = try_import("app.services.brain.evals")
    if not evals or not hasattr(evals, "run_eval"):
        return {"skipped": True}
    try:
        return evals.run_eval(tenant_id) or {"skipped": True}
    except Exception as e:
        log.exception("Eval failed for %s", tenant_id)
        return {"error": str(e)}


def record_audio(tenant_id):
    """Start pre-recording approved answers if the voice module is installed. -> job_id or None."""
    audio = try_import("app.services.voice.audio_cache")
    if not audio or not hasattr(audio, "record_bank"):
        return None
    try:
        return audio.record_bank(tenant_id)
    except Exception:
        log.exception("Couldn't start audio recording for %s", tenant_id)
        return None


def _not_published(tenant, message, **extra):
    return {"published": False, "kb_version": tenant.get("kb_version", 0), "message": message, **extra}


def _blocked(tenant):
    """What still has to be filled in before any version can go live (never overridable: these are the facts the
    assistant would otherwise have to guess). -> the refusal, or None."""
    gaps = [   # where: the dashboard screen that has these boxes, so "Fill them in" opens the right one
        (questions.knowledge_status(tenant)["missing"], "profile",
         "Fill in these required details in your Business profile first, so your assistant never has to guess them: "),
        (identity.missing(tenant), "identity", "Fill in your assistant's identity first: "),     # Your assistant › Identity
        (business_facts.missing(tenant), "facts", "Answer these in Business profile › More about your business first: "),
    ]
    for missing, where, lead in gaps:
        if missing:
            return _not_published(tenant, lead + ", ".join(m["label"] for m in missing) + ".", blocked=True,
                                  missing=missing, where=where)
    return None


def publish(tenant, force=False):
    tid = tenant["_id"]
    blocked = _blocked(tenant)
    if blocked:
        return blocked
    ev = run_eval(tid)
    if ev.get("error") and not force:
        return _not_published(tenant, "The quality check couldn't run. Try again, or publish anyway.", eval=ev)
    last = db.kb_versions.find_one({"tenant_id": tid}, sort=[("number", -1)])
    new_s, old_s = score(ev), score((last or {}).get("eval"))
    if new_s is not None and old_s is not None and new_s < old_s and not force:
        return _not_published(tenant, f"Accuracy dropped from {old_s:.0%} to {new_s:.0%}. Fix the failures or publish anyway.",
                              eval=out(ev))
    number = (tenant.get("kb_version") or 0) + 1
    db.kb_versions.insert_one({"_id": db.new_id("kv"), "tenant_id": tid, "number": number, "published_at": db.now(), "eval": ev})
    db.tenants.update_one({"_id": tid}, {"$set": {"kb_version": number}})
    invalidate(tid)
    return {"published": True, "eval": out(ev), "kb_version": number, "audio_job_id": record_audio(tid)}


def versions(tenant):
    return {"versions": out(list(db.kb_versions.find({"tenant_id": tenant["_id"]}).sort("number", -1).limit(20)))}


def unpublished_changes(tenant):
    """Has the profile or the Answer Bank changed since the last publish? (always True before the first one)"""
    tid = tenant["_id"]
    last = db.kb_versions.find_one({"tenant_id": tid}, {"published_at": 1}, sort=[("number", -1)])
    if not tenant.get("kb_version") or not last:
        return True
    since = {"$gt": last["published_at"]}
    return bool(db.profiles.find_one({"_id": tid, "updated_at": since}, {"_id": 1})
                or db.answer_bank.find_one({"tenant_id": tid, "updated_at": since}, {"_id": 1}))
