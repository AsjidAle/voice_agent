"""Reading the website (crawl jobs) and the Answer Bank: rebuilding it from the profile and dropping its caches."""
import logging

from app.utils.common import try_import

log = logging.getLogger(__name__)


def start_job(tenant_id, fn_name, fresh=False):
    """Start a crawl/recrawl. -> (job_id, message)."""
    pipeline = try_import("app.services.ingest.pipeline")
    fn = getattr(pipeline, fn_name, None) if pipeline else None
    if not fn:
        return None, "Website reading isn't available yet. You can fill in the profile by hand."
    if fn_name in ("start_crawl", "recrawl"):
        return fn(tenant_id, fresh=fresh), None
    return fn(tenant_id), None


def refresh_bank(tenant_id):
    """Rebuild pack answers from the profile and drop the live caches. -> rebuilt count or None."""
    bank = try_import("app.services.brain.bank")
    if not bank:
        return None
    try:
        return bank.rebuild_bank(tenant_id) if hasattr(bank, "rebuild_bank") else None
    except Exception:
        log.exception("Answer Bank rebuild failed for %s", tenant_id)  # the profile edit is saved anyway
        return None
    finally:
        invalidate(tenant_id)


def invalidate(tenant_id):
    bank = try_import("app.services.brain.bank")
    if bank and hasattr(bank, "invalidate"):
        bank.invalidate(tenant_id)


def embed_questions(questions):
    from app.utils.embed import embed
    return embed(questions).tolist()


def clean_questions(questions):
    seen, result = set(), []
    for q in questions or []:
        q = (q or "").strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            result.append(q)
    return result


def start_job_response(tenant_id, fn_name, fresh=False):
    job_id, message = start_job(tenant_id, fn_name, fresh=fresh)
    return {"job_id": job_id, "message": message}


def latest_coverage(tenant):
    from app.services.brain import coverage
    from app.utils.common import out

    return out(coverage.latest(tenant["_id"]))


def run_coverage(tenant):
    from app.http.controllers.base import ApiError
    from app.services.brain import coverage
    from app.utils import security
    from app.utils.common import out

    if not security.limiter.allow(f"coverage:{tenant['_id']}", 1, burst=2):
        raise ApiError("That was checked a moment ago. Try again in a minute.", 429)

    coverage.run(tenant)
    return out(coverage.latest(tenant["_id"]))

