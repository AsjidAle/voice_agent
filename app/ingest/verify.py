"""Domain ownership check: <meta name="voice-agent-verify" content="{verify_token}"> on the homepage."""
import logging

import httpx
from bs4 import BeautifulSoup

from .. import config, db, security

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


def check_domain(tenant):
    """Fetch the homepage and look for the verify meta tag. Sets tenants.verified on success."""
    token, website = tenant.get("verify_token"), tenant.get("website")
    if not token or not website:
        return False
    try:
        ok = has_token(_homepage(website), token)
    except httpx.HTTPError as e:
        log.info("verify fetch failed for %s: %s", website, e)
        return False
    if ok:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"verified": True}})
    return ok
