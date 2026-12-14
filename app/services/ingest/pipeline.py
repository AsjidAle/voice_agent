"""Crawl job: crawl -> clean -> facts -> chunk + embed -> rebuild the Answer Bank.

Runs in a daemon thread and reports progress in the `jobs` collection. Re-crawls only re-embed
pages whose cleaned text changed; pages that vanish go stale after 2 missed crawls.
"""
import hashlib
import logging
import threading
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from app.utils import config, security
from app.models import db
from app.utils.embed import embed
from app.services.ingest import crawler, extract, facts

log = logging.getLogger(__name__)

EMBED_BATCH = 64
STALE_AFTER = 2


class _Cancelled(Exception):
    pass


def _active(tenant_id):
    return {"tenant_id": tenant_id, "kind": "crawl", "status": {"$in": ["queued", "running"]}}


def cancel_crawls(tenant_id):
    """Stop any running crawl (it notices at its next progress update and writes nothing more)."""
    db.jobs.update_many(_active(tenant_id), {"$set": {"status": "cancelled", "message": "Replaced by a newer crawl.",
                                                      "finished_at": db.now()}})


def find_resume_target(tenant_id):
    """Check if there is a failed crawl from the same day that can be resumed.
    Returns (stage_name, last_job) or (None, None).
    Stages in order: crawling -> reading -> facts -> indexing -> answers."""
    tenant = db.tenants.find_one({"_id": tenant_id})
    if not tenant:
        return None, None
    last_job = db.jobs.find_one({"tenant_id": tenant_id, "kind": "crawl"}, sort=[("started_at", -1)])
    if not last_job or last_job.get("status") != "error":
        return None, None

    started_at = last_job.get("started_at")
    if not started_at:
        return None, None

    from app.services.brain.forwarding import tenant_tz
    tz = tenant_tz(tenant)
    now_aware = datetime.now(timezone.utc).astimezone(tz)
    started_aware = started_at.astimezone(tz) if started_at.tzinfo else started_at.replace(tzinfo=timezone.utc).astimezone(tz)

    # Different day: do not resume, start fresh from first step!
    if started_aware.date() != now_aware.date():
        return None, None

    # Same day: find first failed step
    cp = last_job.get("checkpoint") or {}
    prog = last_job.get("progress") or {}
    failed_stage = prog.get("stage")

    if not cp.get("crawling_done"):
        return "crawling", last_job
    elif not cp.get("reading_done"):
        return "reading", last_job
    elif not cp.get("facts_done"):
        return "facts", last_job
    elif not cp.get("indexing_done"):
        return "indexing", last_job
    elif not cp.get("answers_done"):
        return "answers", last_job

    if failed_stage in ("reading", "facts", "indexing", "answers"):
        return failed_stage, last_job

    return None, None


def _save_raw_pages(tenant_id, job_id, raw):
    try:
        db.crawl_raw.delete_many({"tenant_id": tenant_id})
        if raw:
            db.crawl_raw.insert_many([
                {"tenant_id": tenant_id, "job_id": job_id, "url": p["url"],
                 "title": p.get("title") or "", "html": p["html"], "created_at": db.now()}
                for p in raw
            ])
    except Exception as e:
        log.warning("Could not cache raw crawl pages for tenant %s: %s", tenant_id, e)


def _load_raw_pages(tenant_id):
    try:
        items = list(db.crawl_raw.find({"tenant_id": tenant_id}))
        return [{"url": it["url"], "title": it.get("title", ""), "html": it.get("html", "")} for it in items]
    except Exception as e:
        log.warning("Could not load raw crawl pages for tenant %s: %s", tenant_id, e)
        return []


def start_crawl(tenant_id, max_pages=None, fresh=False):
    """Start a crawl of the tenant's website. If a failed crawl occurred today and fresh=False,
    resumes from the first failed step. On a different day or if fresh=True, starts from step 1."""
    running = db.jobs.find_one(_active(tenant_id))
    if running:
        return running["_id"]

    resume_stage = None
    if not fresh:
        resume_stage, _ = find_resume_target(tenant_id)

    job_id = db.new_id("j")
    initial_stage = resume_stage or "crawling"
    initial_msg = f"Resuming from failed step: {initial_stage}" if resume_stage else ""
    db.jobs.insert_one({"_id": job_id, "tenant_id": tenant_id, "kind": "crawl", "status": "queued",
                        "progress": {"done": 0, "total": 0, "stage": initial_stage}, "message": initial_msg,
                        "resumed_from": resume_stage, "checkpoint": {},
                        "started_at": db.now(), "finished_at": None})
    threading.Thread(target=_run, args=(job_id, tenant_id, max_pages, resume_stage), daemon=True,
                     name=f"crawl-{tenant_id}").start()
    return job_id


def recrawl(tenant_id, fresh=False):
    """Diff-aware re-crawl. If previous crawl failed on the same day and fresh=False, resumes from the first failed step.
    On a different day, starts from the first step."""
    return start_crawl(tenant_id, fresh=fresh)


def _progress(job_id, stage, done, total):
    r = db.jobs.update_one({"_id": job_id, "status": {"$ne": "cancelled"}},
                           {"$set": {"status": "running", "progress": {"done": done, "total": total, "stage": stage}}})
    if not r.matched_count:
        raise _Cancelled()  # a newer crawl took over; stop without writing anything more


def _finish(job_id, status, message):
    db.jobs.update_one({"_id": job_id, "status": {"$ne": "cancelled"}},
                       {"$set": {"status": status, "message": message, "finished_at": db.now()}})


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run(job_id, tenant_id, max_pages, resume_stage=None):
    try:
        tenant = db.tenants.find_one({"_id": tenant_id})
        if not tenant or not tenant.get("website"):
            return _finish(job_id, "error", "This business has no website address set.")

        raw = None
        pages = None
        changed = None
        stale = 0

        # Stage 1: crawling
        if not resume_stage or resume_stage == "crawling":
            _progress(job_id, "crawling", 0, 0)
            raw = crawler.crawl(tenant["website"], max_pages,
                                on_page=lambda d, t: _progress(job_id, "crawling", d, t))
            if not raw:
                return _finish(job_id, "error", _why_unreadable(tenant["website"]))
            _save_raw_pages(tenant_id, job_id, raw)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.crawling_done": True, "checkpoint.raw_count": len(raw)}})
        else:
            raw = _load_raw_pages(tenant_id)
            crawled_count = len(raw) if raw else db.pages.count_documents({"tenant_id": tenant_id, "status": "ok"})
            _progress(job_id, "crawling", crawled_count, crawled_count)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.crawling_done": True}})

        # Stage 2: reading
        if not resume_stage or resume_stage in ("crawling", "reading"):
            if not raw:
                raw = crawler.crawl(tenant["website"], max_pages,
                                    on_page=lambda d, t: _progress(job_id, "crawling", d, t))
                if not raw:
                    return _finish(job_id, "error", _why_unreadable(tenant["website"]))
                _save_raw_pages(tenant_id, job_id, raw)
            pages, changed = _store_pages(job_id, tenant_id, raw)
            stale = _mark_missing(tenant_id, {p["url"] for p in pages})
            db.jobs.update_one({"_id": job_id}, {"$set": {
                "checkpoint.reading_done": True,
                "checkpoint.pages_count": len(pages),
                "checkpoint.changed_urls": [p["url"] for p in changed]
            }})
        else:
            pages = list(db.pages.find({"tenant_id": tenant_id, "status": "ok"}))
            existing_chunk_urls = set(db.chunks.distinct("page_url", {"tenant_id": tenant_id, "origin": "crawl"}))
            changed = [p for p in pages if p["url"] not in existing_chunk_urls]
            _progress(job_id, "reading", len(pages), len(pages))
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.reading_done": True}})

        # Stage 3: facts
        if not resume_stage or resume_stage in ("crawling", "reading", "facts"):
            _progress(job_id, "facts", 0, 1)
            found, summary = facts.update_profile(tenant_id, pages, tenant.get("region") or "uk")
            _set_name(tenant, found)
            prefer_signup_name(tenant)
            _progress(job_id, "facts", 1, 1)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.facts_done": True, "checkpoint.found_count": len(found)}})
        else:
            _progress(job_id, "facts", 1, 1)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.facts_done": True}})
            found = (db.profiles.find_one({"_id": tenant_id}, {"fields": 1}) or {}).get("fields") or {}
            summary = {"review": [], "conflicts": []}

        # Stage 4: indexing
        if not resume_stage or resume_stage in ("crawling", "reading", "facts", "indexing"):
            if changed is None:
                existing_chunk_urls = set(db.chunks.distinct("page_url", {"tenant_id": tenant_id, "origin": "crawl"}))
                changed = [p for p in pages if p["url"] not in existing_chunk_urls] or pages
            n_chunks = _index(job_id, tenant_id, changed)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.indexing_done": True, "checkpoint.chunks_count": n_chunks}})
        else:
            n_chunks = db.chunks.count_documents({"tenant_id": tenant_id, "origin": "crawl"})
            _progress(job_id, "indexing", n_chunks, n_chunks)
            db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.indexing_done": True}})

        # Stage 5: answers: the website's own questions and answers, then the industry pack's
        _progress(job_id, "answers", 0, 1)
        n_site = _site_answers(tenant_id, raw)
        _rebuild_bank(tenant_id)
        _progress(job_id, "answers", 1, 1)
        db.jobs.update_one({"_id": job_id}, {"$set": {"checkpoint.answers_done": True}})

        # Stage 6: checking what each layer of a call can answer now (app/brain/coverage.py)
        _progress(job_id, "checking", 0, 1)
        covered = _coverage(tenant_id)
        _progress(job_id, "checking", 1, 1)

        msg = (f"Read {len(pages)} pages ({len(changed or [])} new or changed, {n_chunks} passages indexed). "
               f"Found {len(found)} facts about the business")
        if n_site:
            msg += f" and {n_site} of its own questions and answers"
        if summary.get("review") or summary.get("conflicts"):
            msg += f"; {len(summary.get('review', [])) + len(summary.get('conflicts', []))} need your check"
        if stale:
            msg += f". {stale} pages no longer on the site were marked out of date"
        if covered:
            msg += f". {covered}"
        _finish(job_id, "done", msg + ".")
    except _Cancelled:
        log.info("crawl job %s cancelled", job_id)
    except Exception as e:
        log.exception("crawl job %s failed", job_id)
        _finish(job_id, "error", f"Something went wrong while reading the website: {e}")


def _why_unreadable(url):
    """Probe the homepage once and say in plain words why nothing could be read."""
    host = urlparse(url).hostname or url
    try:
        r = security.safe_get(url, headers={"User-Agent": config.CRAWL_USER_AGENT}, timeout=15)
    except httpx.ConnectError as e:
        if str(e).startswith("Blocked"):
            return f"{host} points to a private or internal network address, so we can't read it."
        if "nodename" in str(e) or "Name or service not known" in str(e) or "getaddrinfo" in str(e):
            return (f"We couldn't look up {host} just now. If it opens in your browser, it was probably a "
                    "temporary network problem: press \"Read my website again\" in a minute. Otherwise check the "
                    "spelling (for example .com vs .co.uk) and that the domain hasn't expired.")
        return f"{host} refused the connection. The site may be down; try again later."
    except httpx.TimeoutException:
        return f"{host} didn't respond within 15 seconds. The site may be down or very slow; try again later."
    except httpx.HTTPError as e:
        return f"Couldn't connect to {host} ({type(e).__name__}). Check the address and try again."
    if r.status_code in (401, 403, 429, 503):
        return (f"{host} blocked our reader (HTTP {r.status_code}). Some hosts or firewalls block automated "
                "visitors; ask your web host to allow it, or fill in your profile by hand.")
    if r.status_code >= 400:
        return f"{host} returned an error page (HTTP {r.status_code}). Check the address is right."
    return (f"{host} opened, but we couldn't find readable pages. The site may be built with JavaScript only; "
            "you can fill in your profile by hand meanwhile.")


def _store_pages(job_id, tenant_id, raw):
    """Clean and upsert pages. -> (all pages with text, pages whose text changed)."""
    pages, changed, hashes = [], [], set()
    for i, p in enumerate(raw):
        _progress(job_id, "reading", i, len(raw))
        try:
            text = extract.clean_text(p["html"], p["url"])
        except Exception:
            log.exception("clean failed %s", p["url"])
            continue
        h = _sha(text)
        page = dict(p, text=text)
        pages.append(page)
        old = db.pages.find_one({"tenant_id": tenant_id, "url": p["url"]}, {"hash": 1, "status": 1})
        db.pages.update_one({"tenant_id": tenant_id, "url": p["url"]},
                            {"$set": {"title": p["title"], "text": text, "hash": h, "status": "ok",
                                      "missed_crawls": 0, "crawled_at": db.now()}}, upsert=True)
        if h in hashes:
            continue  # same content under another URL: index it once
        hashes.add(h)
        if not old or old.get("hash") != h or old.get("status") != "ok":
            changed.append(page)
    db.chunks.update_many({"tenant_id": tenant_id, "origin": "crawl", "page_url": {"$in": [p["url"] for p in pages]}},
                          {"$set": {"stale": False}})
    return pages, changed


def _mark_missing(tenant_id, seen_urls):
    """Pages not found this time: count the miss, go stale after STALE_AFTER. -> newly stale count."""
    missing = [p["url"] for p in db.pages.find({"tenant_id": tenant_id, "url": {"$nin": list(seen_urls)},
                                                "status": {"$ne": "stale"}}, {"url": 1})]
    if not missing:
        return 0
    db.pages.update_many({"tenant_id": tenant_id, "url": {"$in": missing}}, {"$inc": {"missed_crawls": 1}})
    gone = [p["url"] for p in db.pages.find({"tenant_id": tenant_id, "url": {"$in": missing},
                                             "missed_crawls": {"$gte": STALE_AFTER}}, {"url": 1})]
    if gone:
        db.pages.update_many({"tenant_id": tenant_id, "url": {"$in": gone}}, {"$set": {"status": "stale"}})
        db.chunks.update_many({"tenant_id": tenant_id, "page_url": {"$in": gone}}, {"$set": {"stale": True}})
    return len(gone)


def _index(job_id, tenant_id, changed):
    """Re-chunk and re-embed changed pages. -> number of chunks written."""
    docs = []
    for page in changed:
        try:
            for c in extract.chunk(page["text"], page.get("title") or ""):
                docs.append({"_id": db.new_id("ch"), "tenant_id": tenant_id, "page_url": page["url"],
                             "title": c["title"], "heading": c["heading"], "text": c["text"],
                             "hash": _sha(c["text"]), "origin": "crawl", "stale": False})
        except Exception:
            log.exception("chunk failed %s", page["url"])
    total = len(docs)
    _progress(job_id, "indexing", 0, total)
    for i in range(0, total, EMBED_BATCH):
        batch = docs[i:i + EMBED_BATCH]
        vecs = embed([extract.embed_text(d) for d in batch])
        for d, v in zip(batch, vecs):
            d["vector"] = [float(x) for x in v]
        _progress(job_id, "indexing", min(i + EMBED_BATCH, total), total)
    # swap old chunks for new only after embedding succeeded
    urls = [p["url"] for p in changed]
    if urls:
        db.chunks.delete_many({"tenant_id": tenant_id, "origin": "crawl", "page_url": {"$in": urls}})
    if docs:
        db.chunks.insert_many(docs)
    return total


def _site_answers(tenant_id, raw):
    """The website's own questions and answers into the Answer Bank (app/ingest/site_answers.py). -> how many."""
    try:
        from app.services.ingest import site_answers
        from app.services.brain import bank
        pages = raw or _load_raw_pages(tenant_id)
        found = site_answers.extract(pages)
        bank.rebuild_site_answers(tenant_id, found)
        return len(found)
    except Exception:
        log.exception("Reading the website's own questions failed for %s", tenant_id)  # the crawl itself still counts
        return 0


def _coverage(tenant_id):
    """Which questions each layer can answer now, saved for the dashboard. -> one line for the result, or None."""
    try:
        from app.services.brain import coverage
        return coverage.headline(coverage.run(db.tenants.find_one({"_id": tenant_id})))
    except Exception:
        log.exception("Checking what the assistant can answer failed for %s", tenant_id)
        return None


def _rebuild_bank(tenant_id):
    try:
        from app.services.brain import bank
    except ImportError:
        log.info("app.brain.bank not available yet; skipping Answer Bank rebuild")
        return
    try:
        bank.rebuild_bank(tenant_id)
    except Exception:
        log.exception("Answer Bank rebuild failed for %s", tenant_id)  # the crawl itself still counts
    finally:
        bank.invalidate(tenant_id)


def prefer_signup_name(tenant):
    """The business name the owner typed at sign-up beats a guess from the website's title or slogan
    (low-confidence crawl/AI value). Owner edits and strong signals (schema.org, og:site_name) are kept."""
    name = (tenant.get("name") or "").strip()
    if not name:
        return False
    prof = db.profiles.find_one({"_id": tenant["_id"]}, {"fields.business_name": 1, "review": 1}) or {}
    f = (prof.get("fields") or {}).get("business_name") or {}
    if f.get("value") == name or f.get("origin") == "owner_edit" or (f.get("value") and (f.get("confidence") or 0) >= 0.8):
        return False
    db.profiles.update_one({"_id": tenant["_id"]}, {"$set": {"fields.business_name": {
        "value": name, "origin": "owner_edit", "pinned": False, "source_url": None, "confidence": 1.0, "updated_at": db.now()}},
        "$pull": {"review": {"key": "business_name"}}}, upsert=True)
    return True


def _set_name(tenant, found):
    name = (found.get("business_name") or {}).get("value")
    if name and not tenant.get("name"):
        db.tenants.update_one({"_id": tenant["_id"], "$or": [{"name": None}, {"name": ""}, {"name": {"$exists": False}}]},
                              {"$set": {"name": name}})
