"""Polite same-site crawler: robots.txt, sitemap.xml, then BFS over links.

Returns pages as {"url", "title", "html"}. Likely-useful pages (services, areas, contact...) are
fetched first so the page cap cuts off blog posts, not the contact page.
"""
import heapq
import logging
import re
import time
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.utils import config, security

log = logging.getLogger(__name__)

SKIP_EXT = re.compile(
    r"\.(pdf|jpe?g|png|gif|webp|svg|ico|bmp|tiff?|zip|rar|gz|7z|tar|mp4|mov|avi|webm|mp3|wav|"
    r"docx?|xlsx?|pptx?|csv|css|js|json|xml|txt|woff2?|ttf|eot|exe|dmg)$", re.I)
SKIP_PATH = re.compile(
    r"/(wp-admin|wp-json|wp-login|wp-content|wp-includes|cart|basket|checkout|my-account|account|login|"
    r"log-in|signin|sign-in|register|logout|feed|rss|tag|tags|author|category|search|cdn-cgi|xmlrpc)(/|$|\.)"
    r"|[?&](replytocom|add-to-cart|s|share|print)=", re.I)
PRIORITY_WORDS = [
    ("contact", 0), ("about", 1), ("service", 1), ("area", 1), ("location", 2), ("cover", 2),
    ("faq", 1), ("question", 2), ("pricing", 1), ("price", 1), ("cost", 2), ("review", 2),
    ("testimonial", 2), ("guarantee", 2), ("warrant", 2), ("finance", 2), ("emergency", 1),
    ("roof", 2), ("gutter", 2), ("fascia", 3), ("soffit", 3), ("chimney", 3), ("flat", 3),
    ("repair", 3), ("insurance", 3), ("accredit", 2), ("why", 3), ("process", 3),
    # what the later layers of a call need (app/brain/layers): the look, the people, what happens next
    ("colour", 2), ("color", 2), ("style", 2), ("material", 2), ("product", 3), ("range", 3), ("finish", 3),
    ("team", 2), ("owner", 2), ("meet", 2), ("how-it-works", 2), ("what-to-expect", 2), ("next-step", 3),
]
LOW_PRIORITY = re.compile(r"/(blog|news|article|post|gallery|portfolio|project|case-stud|careers?|jobs?|privacy|cookie|terms)", re.I)


def site_key(host):
    """Host without "www." so www and bare domain count as the same site."""
    host = (host or "").lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def normalise(url):
    """Drop fragment, default ports and trailing slash noise. None if not http(s)."""
    url, _ = urldefrag(url.strip())
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    path = re.sub(r"/{2,}", "/", p.path or "/")
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    query = f"?{p.query}" if p.query else ""
    return f"{p.scheme}://{p.netloc.lower()}{path}{query}"


def priority(url, depth):
    """Lower is better. Home first, then useful-looking pages, then everything else by depth."""
    path = urlparse(url).path.lower()
    if path in ("", "/"):
        return 0
    score = 10 + depth * 2
    for word, rank in PRIORITY_WORDS:
        if word in path:
            score = min(score, 1 + rank + depth)
    if LOW_PRIORITY.search(path):
        score += 20
    return score + path.count("/") * 0.1


def allowed(url, site):
    if site_key(urlparse(url).netloc) != site:
        return False
    return not SKIP_EXT.search(urlparse(url).path) and not SKIP_PATH.search(url)


def _client():
    # safe_client refuses private/internal addresses on every request and redirect (SSRF)
    return security.safe_client(
        headers={"User-Agent": config.CRAWL_USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        timeout=httpx.Timeout(15.0, connect=8.0),
        follow_redirects=True,
        max_redirects=5,
    )


def _robots(client, base):
    rp = robotparser.RobotFileParser()
    try:
        r = client.get(urljoin(base, "/robots.txt"))
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except httpx.HTTPError:
        rp.parse([])
    return rp


def _sitemap_urls(client, base, rp, limit=2000):
    """Page URLs from robots.txt Sitemap: lines or /sitemap.xml, following sitemap indexes."""
    todo = list(rp.site_maps() or []) or [urljoin(base, "/sitemap.xml"), urljoin(base, "/sitemap_index.xml")]
    seen, found = set(), []
    while todo and len(seen) < 20 and len(found) < limit:
        sm = todo.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        try:
            r = client.get(sm)
            if r.status_code != 200 or "<" not in r.text[:200]:
                continue
            soup = BeautifulSoup(r.content, "xml")
        except Exception as e:  # bad XML, network errors
            log.debug("sitemap %s: %s", sm, e)
            continue
        for loc in soup.select("sitemap > loc"):
            todo.append(loc.get_text(strip=True))
        found += [loc.get_text(strip=True) for loc in soup.select("url > loc")]
    return found


def _links(html, url):
    soup = BeautifulSoup(html, "lxml")
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        yield urljoin(url, href)


def _title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def crawl(start_url, max_pages=None, on_page=None):
    """Crawl one site. `on_page(n_done, n_found)` is called after each fetch for progress: pages read so far,
    and pages found so far (read + still to visit), which grows as new links turn up."""
    max_pages = max_pages or config.CRAWL_MAX_PAGES
    if "://" not in start_url:
        start_url = "https://" + start_url
    start = normalise(start_url)
    site = site_key(urlparse(start).netloc)
    base = f"{urlparse(start).scheme}://{urlparse(start).netloc}"
    pages, seen, queue, n = [], set(), [], 0

    def push(url, depth):
        nonlocal n
        url = normalise(url) if url else None
        if url and url not in seen and allowed(url, site):
            seen.add(url)
            n += 1
            heapq.heappush(queue, (priority(url, depth), n, url, depth))

    with _client() as client:
        rp = _robots(client, base)
        push(start, 0)
        for u in _sitemap_urls(client, base, rp):
            push(u, 1)
        fetched = set()
        while queue and len(pages) < max_pages:
            _, _, url, depth = heapq.heappop(queue)
            if not rp.can_fetch(config.CRAWL_USER_AGENT, url):
                continue
            page = _fetch(client, url)
            time.sleep(config.CRAWL_DELAY_S)
            if not page or page["url"] in fetched:
                continue
            if site_key(urlparse(page["url"]).netloc) != site:
                continue  # redirected off-site
            fetched.add(page["url"])
            seen.add(page["url"])
            pages.append(page)
            for link in _links(page["html"], page["url"]):
                push(link, depth + 1)
            if on_page:
                on_page(len(pages), min(max_pages, len(pages) + len(queue)))
        if on_page and pages:
            on_page(len(pages), len(pages))   # done: links that were broken or blocked aren't counted as pages
    return pages


def _fetch(client, url, tries=2):
    for attempt in range(tries):
        try:
            r = client.get(url)
            break
        except (httpx.ConnectError, httpx.TimeoutException) as e:   # often a passing network or DNS blip
            log.info("fetch failed %s (attempt %d): %s", url, attempt + 1, e)
            if attempt == tries - 1:
                return None
            time.sleep(2)
        except httpx.HTTPError as e:
            log.info("fetch failed %s: %s", url, e)
            return None
    ctype = r.headers.get("content-type", "")
    if r.status_code != 200 or "html" not in ctype:
        return None
    html = r.text
    return {"url": normalise(str(r.url)) or url, "title": _title(html), "html": html}
