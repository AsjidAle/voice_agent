"""The website's own questions and answers, so the assistant answers them the way the business does.

From each crawled page, most reliable first:
  - an FAQ marked up for search engines (schema.org FAQPage / Question in JSON-LD);
  - question-and-answer blocks: <details><summary>, and <dt>/<dd> lists;
  - a heading that is a caller's question ("How long does a re-roof take?") with the paragraphs under it.
Each pair is filed under the layer of a call it belongs to (app/brain/layers: what it's about) and becomes an Answer
Bank entry (bank.rebuild_site_answers): approved when it's short enough to say on a call, otherwise suggested so the
owner can trim it first. A question heading in an article or blog post is suggested too ("check"): a post's headings
are often put to the reader ("Do you follow up?", "Can they see what it costs?"), not questions the business is
asked, so the owner decides. A new crawl updates them; one gone from the site is hidden; the owner's edits are kept.
"""
import json
import re

from bs4 import BeautifulSoup

MAX_PER_SITE = 80          # a site with hundreds of "questions" is a blog: the first 80, most reliable first
MAX_WORDS = 70             # an answer longer than this (about 25 seconds spoken) goes to the owner to trim first
_ASKS = re.compile(r"^(how|what|what's|whats|when|where|who|why|which|do|does|did|can|could|is|are|was|will|would|should|"
                   r"have|has|am|may|must|if)\b", re.I)
_NUMBERING = re.compile(r"^(?:q(?:uestion)?\s*\d*\s*[:.)-]?|\d{1,3}\s*[.):-]?)\s+", re.I)
_NOT_CALLER = re.compile(r"\b(cookie|cookies|privacy policy|terms (and|&) conditions|gdpr|newsletter|log ?in|password)\b", re.I)


_ARTICLE_PATH = re.compile(r"/(blog|blogs|news|articles?|posts?|guides?|insights|tips|advice|resources|learn|stories|journal|"
                           r"magazine|press|case-stud(y|ies))(/|$)", re.I)
_ARTICLE_TYPES = {"article", "blogposting", "newsarticle", "techarticle", "report"}


def _is_article(page, soup):
    """A blog post or article (by its address, its og:type, or its schema.org type): its headings are the writer's."""
    from urllib.parse import urlparse
    if _ARTICLE_PATH.search(urlparse(page.get("url") or "").path or ""):
        return True
    og = soup.find("meta", attrs={"property": "og:type"})
    if og and (og.get("content") or "").strip().lower() == "article":
        return True
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text() or "")
        except (ValueError, TypeError):
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                types = node.get("@type")
                if {t.lower() for t in (types if isinstance(types, list) else [types]) if isinstance(t, str)} & _ARTICLE_TYPES:
                    return True
                stack.extend(v for k, v in node.items() if k in ("@graph", "mainEntity", "hasPart"))
    return False


def _plain(html_or_text):
    text = BeautifulSoup(html_or_text or "", "lxml").get_text(" ", strip=True) if "<" in (html_or_text or "") \
        else (html_or_text or "")
    return re.sub(r"\s+", " ", text).strip()


def _jsonld(soup):
    """FAQPage / Question nodes in the page's JSON-LD."""
    out = []

    def walk(node):
        if isinstance(node, list):
            for n in node:
                walk(n)
            return
        if not isinstance(node, dict):
            return
        types = node.get("@type")
        types = {t.lower() for t in (types if isinstance(types, list) else [types]) if isinstance(t, str)}
        if "question" in types:
            ans = node.get("acceptedAnswer") or node.get("suggestedAnswer")
            if isinstance(ans, list):
                ans = ans[0] if ans else None
            text = ans.get("text") if isinstance(ans, dict) else ans if isinstance(ans, str) else None
            if node.get("name") and text:
                out.append((_plain(node["name"]), _plain(text), "schema"))
        for key in ("mainEntity", "@graph", "hasPart", "itemListElement"):
            if key in node:
                walk(node[key])
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(script.string or script.get_text() or ""))
        except (ValueError, TypeError):
            continue
    return out


def _details(soup):
    out = []
    for d in soup.find_all("details"):
        s = d.find("summary")
        if not s:
            continue
        q = _plain(s.get_text(" "))
        rest = " ".join(_plain(c.get_text(" ") if hasattr(c, "get_text") else str(c))
                        for c in d.contents if c is not s)
        out.append((q, re.sub(r"\s+", " ", rest).strip(), "details"))
    return out


def _definition_lists(soup):
    out = []
    for dl in soup.find_all("dl"):
        for dt in dl.find_all("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                out.append((_plain(dt.get_text(" ")), _plain(dd.get_text(" ")), "list"))
    return out


def _headings(soup):
    """A heading that's a caller's question, answered by what follows it up to the next heading."""
    out = []
    for h in soup.find_all(["h2", "h3", "h4", "h5"]):
        q = _plain(h.get_text(" "))
        if not (q.endswith("?") and _ASKS.match(q)):
            continue
        parts = []
        for sib in h.find_next_siblings():
            if sib.name in ("h1", "h2", "h3", "h4", "h5", "h6") or sib.find(["h1", "h2", "h3", "h4", "h5"]):
                break
            if sib.name in ("p", "ul", "ol", "div", "blockquote", "table"):
                parts.append(_plain(sib.get_text(" ")))
            if sum(len(p.split()) for p in parts) > 3 * MAX_WORDS:
                break
        out.append((q, " ".join(p for p in parts if p), "heading"))
    return out


def shorten(answer, words=MAX_WORDS):
    """-> (what to say, whole): whole sentences up to `words` words; whole is False when something was left out."""
    sentences = re.split(r"(?<=[.!?])\s+", answer.strip())
    kept, n = [], 0
    for s in sentences:
        w = len(s.split())
        if kept and n + w > words:
            break
        kept.append(s)
        n += w
    said = " ".join(kept)
    return said, said == answer.strip() and n <= words


def extract(pages, layer_of=None):
    """-> [{"question", "answer", "whole", "url", "how", "layer", "check"}] for these pages ({"url", "html"}), most
    reliable first, one per question. `layer_of(question)`: the layer it's about (default: app/brain/layers.topic_layer).
    "check": a heading in an article or blog post, for the owner to look at before it's used."""
    if layer_of is None:
        from app.services.brain import layers
        layer_of = layers.topic_layer
    found, seen = [], set()
    soups = [(page, BeautifulSoup(page["html"], "lxml")) for page in pages if page.get("html")]
    article = {id(page): _is_article(page, soup) for page, soup in soups}
    for kind in ("schema", "details", "list", "heading"):
        for page, soup in soups:
            pairs = {"schema": _jsonld, "details": _details, "list": _definition_lists, "heading": _headings}[kind](soup)
            for q, a, how in pairs:
                q = _NUMBERING.sub("", q.strip())[:200]          # "01 How long...", "Q3: How long..." -> "How long..."
                key = re.sub(r"[^a-z0-9]+", " ", q.lower()).strip()
                if (len(q.split()) < 3 or len(a.split()) < 3 or key in seen or _NOT_CALLER.search(q)
                        or not (q.endswith("?") or how == "schema")):
                    continue
                seen.add(key)
                said, whole = shorten(a[:2000])
                found.append({"question": q, "answer": said, "whole": whole, "url": page.get("url"), "how": how,
                              "layer": layer_of(q) or "questions", "check": how == "heading" and article[id(page)]})
                if len(found) >= MAX_PER_SITE:
                    return found
    return found
