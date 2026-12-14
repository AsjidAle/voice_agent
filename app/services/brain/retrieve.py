"""Chunk retrieval per tenant: cosine similarity plus a small BM25 keyword boost, top 3.

The gate uses the raw cosine of the best chunk (config.CHUNK_MATCH_MIN): below it, the LLM is
never asked.
"""
import math
import re
from collections import Counter

import numpy as np

from app.utils import config, embed
from app.models import db

BM25_WEIGHT = 0.15
_STOP = set("""a an the and or but of to in on at for with by from is are was were be been it its this that
these those i you we they he she my your our their me us do does did can could would should will what which
who how when where why if so as about any have has had not no yes there here just than then""".split())
_WORD = re.compile(r"[a-z0-9£$]+")


def tokens(text):
    return [w.rstrip("s") if len(w) > 3 else w for w in _WORD.findall(text.lower()) if w not in _STOP]


class _Corpus:
    def __init__(self, chunks):
        self.chunks = chunks
        self.matrix = (np.array([c["vector"] for c in chunks], dtype=np.float32)
                       if chunks else np.zeros((0, 384), dtype=np.float32))
        self.postings, self.lengths = {}, []
        for i, c in enumerate(chunks):
            tf = Counter(tokens(f"{c.get('title') or ''} {c.get('heading') or ''} {c['text']}"))
            self.lengths.append(sum(tf.values()))
            for w, n in tf.items():
                self.postings.setdefault(w, []).append((i, n))
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 1.0

    def bm25(self, query, k1=1.2, b=0.75):
        scores = np.zeros(len(self.chunks), dtype=np.float32)
        n = len(self.chunks)
        for w in set(tokens(query)):
            plist = self.postings.get(w)
            if not plist:
                continue
            idf = math.log(1 + (n - len(plist) + 0.5) / (len(plist) + 0.5))
            for i, tf in plist:
                scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.lengths[i] / self.avg_len))
        return scores


def _load(tenant_id):
    docs = list(db.chunks.find({"tenant_id": tenant_id, "stale": {"$ne": True}, "vector": {"$exists": True}},
                               {"text": 1, "title": 1, "heading": 1, "page_url": 1, "vector": 1}))
    return _Corpus([d for d in docs if d.get("vector")])


_index = embed.TenantIndex(_load)


def invalidate(tenant_id):
    _index.invalidate(tenant_id)


def search(tenant_id, text, k=3, qvec=None):
    """-> [{id, text, title, page_url, cosine, score}] best first."""
    corpus = _index.get(tenant_id)
    if not corpus.chunks:
        return []
    qvec = embed.query_vector(text) if qvec is None else qvec
    cos = corpus.matrix @ qvec
    kw = corpus.bm25(text)
    if kw.max() > 0:
        kw = kw / kw.max()
    hybrid = cos + BM25_WEIGHT * kw
    idx = np.argsort(-hybrid)[:k]
    out = []
    for i in idx:
        c = corpus.chunks[int(i)]
        out.append({"id": c["_id"], "text": c["text"], "title": c.get("title"), "page_url": c.get("page_url"),
                    "cosine": float(cos[i]), "score": float(hybrid[i])})
    return out


def passes_gate(results):
    """True when the best chunk is similar enough to be worth asking the LLM."""
    return bool(results) and max(r["cosine"] for r in results) >= config.CHUNK_MATCH_MIN
