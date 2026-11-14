"""Main-text extraction and heading-aware chunking.

Clean text is Markdown-ish: headings are kept as "# ..." lines so the chunker can split on them.
"""
import re

import trafilatura
from bs4 import BeautifulSoup

MIN_WORDS, MAX_WORDS = 120, 350
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def clean_text(html, url=None):
    """HTML -> main text with headings as Markdown lines. Falls back to BeautifulSoup."""
    text = None
    try:
        text = trafilatura.extract(html, url=url, output_format="markdown", include_tables=True,
                                   include_links=False, include_images=False, include_comments=False,
                                   favor_recall=True)
    except Exception:
        text = None
    if not text or len(text.split()) < 40:
        fallback = _soup_text(html)
        if len(fallback.split()) > len((text or "").split()):
            text = fallback
    return _tidy(text or "")


def _soup_text(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "form", "nav"]):
        tag.decompose()
    root = soup.find("main") or soup.body or soup
    lines = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "dd", "blockquote"]):
        if el.find(["p", "li", "h1", "h2", "h3", "h4"]):
            continue  # only leaf blocks, avoids duplicates
        t = el.get_text(" ", strip=True)
        if not t:
            continue
        if el.name[0] == "h":
            lines.append("#" * int(el.name[1]) + " " + t)
        else:
            lines.append(("- " if el.name == "li" else "") + t)
    return "\n".join(lines)


def _tidy(text):
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\*\*|__", "", text)  # bold markers add noise to embeddings
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _sections(text):
    """-> [(heading, [paragraph, ...])] in page order."""
    sections, heading, paras = [], "", []
    for block in re.split(r"\n\s*\n|\n(?=#)", text):
        block = block.strip()
        if not block:
            continue
        m = _HEADING.match(block.split("\n", 1)[0])
        if m:
            if paras:
                sections.append((heading, paras))
            heading, paras = m.group(2).strip(), []
            rest = block.split("\n", 1)[1].strip() if "\n" in block else ""
            if rest:
                paras.append(rest)
        else:
            paras.append(block)
    if paras:
        sections.append((heading, paras))
    return sections


def _split_long(para):
    """Split a paragraph over MAX_WORDS on sentence boundaries."""
    words = para.split()
    if len(words) <= MAX_WORDS:
        return [para]
    out, cur = [], []
    for sent in re.split(r"(?<=[.!?])\s+", para):
        if cur and len(" ".join(cur + [sent]).split()) > MAX_WORDS:
            out.append(" ".join(cur))
            cur = []
        cur.append(sent)
    if cur:
        out.append(" ".join(cur))
    # a single giant "sentence" (lists without punctuation): hard split
    return [" ".join(p.split()[i:i + MAX_WORDS]) for p in out for i in range(0, len(p.split()), MAX_WORDS)]


def chunk(text, title=""):
    """-> [{"title", "heading", "text"}]. Small sections merge forward; big ones split."""
    chunks, buf, buf_heading = [], [], ""

    def flush():
        if buf:
            chunks.append({"title": title, "heading": buf_heading, "text": "\n\n".join(buf)})

    for heading, paras in _sections(text):
        for para in (p for raw in paras for p in _split_long(raw)):
            n_buf = len(" ".join(buf).split())
            n_para = len(para.split())
            if buf and (n_buf + n_para > MAX_WORDS or (heading != buf_heading and n_buf >= MIN_WORDS)):
                flush()
                buf = []
            if not buf:
                buf_heading = heading
            buf.append(para if heading == buf_heading or not heading else f"{heading}\n{para}")
    flush()
    # merge a tiny tail into the previous chunk
    if len(chunks) > 1 and len(chunks[-1]["text"].split()) < MIN_WORDS / 3 \
            and len((chunks[-2]["text"] + chunks[-1]["text"]).split()) <= MAX_WORDS + 60:
        chunks[-2]["text"] += "\n\n" + chunks.pop()["text"]
    return chunks


def embed_text(c):
    """Text to embed for a chunk: title and heading give context to short passages."""
    head = " - ".join(x for x in (c.get("title"), c.get("heading")) if x)
    return f"{head}\n{c['text']}" if head else c["text"]
