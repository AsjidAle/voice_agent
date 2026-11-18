"""Crawl job: crawl -> clean -> facts -> chunk + embed -> rebuild the Answer Bank.

Runs in a daemon thread and reports progress in the `jobs` collection. Re-crawls only re-embed
pages whose cleaned text changed; pages that vanish go stale after 2 missed crawls.
"""
import hashlib
import logging
import threading
from urllib.parse import urlparse

import httpx

from .. import config, db, security
from ..embed import embed
from . import crawler, extract, facts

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


def start_crawl(tenant_id, max_pages=None):
    """Start a crawl of the tenant's website. -> job_id (an already running job's id if there is one)."""
    running = db.jobs.find_one(_active(tenant_id))
    if running:
        return running["_id"]
    job_id = db.new_id("j")
    db.jobs.insert_one({"_id": job_id, "tenant_id": tenant_id, "kind": "crawl", "status": "queued",
                        "progress": {"done": 0, "total": 0, "stage": "crawling"}, "message": "",
                        "started_at": db.now(), "finished_at": None})
    threading.Thread(target=_run, args=(job_id, tenant_id, max_pages), daemon=True,
                     name=f"crawl-{tenant_id}").start()
    return job_id


def recrawl(tenant_id):
    """Diff-aware re-crawl. Same pipeline: unchanged pages are not re-embedded."""
    return start_crawl(tenant_id)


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


def _run(job_id, tenant_id, max_pages):
    try:
        tenant = db.tenants.find_one({"_id": tenant_id})
        if not tenant or not tenant.get("website"):
            return _finish(job_id, "error", "This business has no website address set.")
        _progress(job_id, "crawling", 0, 0)   # nothing found yet; the total grows as pages are discovered
        raw = crawler.crawl(tenant["website"], max_pages,
                            on_page=lambda d, t: _progress(job_id, "crawling", d, t))
        if not raw:
            return _finish(job_id, "error", _why_unreadable(tenant["website"]))
        pages, changed = _store_pages(job_id, tenant_id, raw)
        stale = _mark_missing(tenant_id, {p["url"] for p in pages})

        _progress(job_id, "facts", 0, 1)
        found, summary = facts.update_profile(tenant_id, pages, tenant.get("region") or "uk")
        _set_name(tenant, found)
        prefer_signup_name(tenant)
        _progress(job_id, "facts", 1, 1)

        n_chunks = _index(job_id, tenant_id, changed)
        _progress(job_id, "answers", 0, 1)
        _rebuild_bank(tenant_id)
        _progress(job_id, "answers", 1, 1)

        msg = (f"Read {len(pages)} pages ({len(changed)} new or changed, {n_chunks} passages indexed). "
               f"Found {len(found)} facts about the business")
        if summary["review"] or summary["conflicts"]:
            msg += f"; {len(summary['review']) + len(summary['conflicts'])} need your check"
        if stale:
            msg += f". {stale} pages no longer on the site were marked out of date"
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


def _rebuild_bank(tenant_id):
    try:
        from ..brain import bank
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
