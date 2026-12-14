"""Domain ownership check: <meta name="voice-agent-verify" content="{verify_token}"> on the homepage.

It can be run again at any time, also once verified: moving or rebuilding a website can drop the tag, so each check
records what it finds now (check, record). A home page that can't be opened changes nothing.
"""
import logging

import httpx
from bs4 import BeautifulSoup

from app.utils import config, security
from app.models import db

log = logging.getLogger(__name__)


def _homepage(website):
    url = website if "://" in website else "https://" + website
    r = security.safe_get(url, headers={"User-Agent": config.CRAWL_USER_AGENT}, timeout=10)
    r.raise_for_status()
    return r.text


def has_token(html, token):
    soup = BeautifulSoup(html, "lxml")
    for meta in soup.find_all("meta", attrs={"name": lambda v: v and v.lower() == "voice-agent-verify"}):
        if meta.get("content", "").strip() == token:
            return True
    return False


def check(tenant):
    """Look for the tag on the home page now. -> (result, why)
    result: "found" | "missing" (the page opened, the tag isn't on it) | "unreachable" (why: in plain words) |
    "no_website"."""
    token, website = tenant.get("verify_token"), tenant.get("website")
    if not token or not website:
        return "no_website", None
    try:
        html = _homepage(website)
    except httpx.HTTPStatusError as e:
        log.info("verify fetch for %s: HTTP %s", website, e.response.status_code)
        return "unreachable", f"it answered with error {e.response.status_code}"
    except httpx.HTTPError as e:
        log.info("verify fetch failed for %s: %s", website, e)
        return "unreachable", "it didn't answer"
    return ("found" if has_token(html, token) else "missing"), None


def record(tenant, result):
    """found: verified, and when; missing: not verified any more; anything else: unchanged. Only for the website that
    was checked: one changed in Settings meanwhile starts unverified (app/services/tenants.py) and stays so."""
    where = {"_id": tenant["_id"], "website": tenant.get("website")}
    if result == "found":
        db.tenants.update_one(where, {"$set": {"verified": True, "verified_at": db.now()}})
    elif result == "missing":
        db.tenants.update_one(where, {"$set": {"verified": False}, "$unset": {"verified_at": ""}})


def check_domain(tenant):
    """Check the home page now and record the result. -> True when the tag is there."""
    result, _ = check(tenant)
    record(tenant, result)
    return result == "found"
