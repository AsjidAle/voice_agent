"""Text embeddings on CPU (fastembed, ONNX) and cosine search.

KBs are small (a few thousand chunks per tenant), so search is a numpy dot product over the
tenant's vectors, kept in a per-tenant cache that is dropped whenever the tenant's KB changes.
"""
import threading

import numpy as np
from fastembed import TextEmbedding

from app.utils import config

_model = None
_lock = threading.Lock()


def _get():
    global _model
    with _lock:
        if _model is None:
            _model = TextEmbedding(config.EMBED_MODEL)
        return _model


def embed(texts):
    """List of str -> float32 array (n, dim), L2-normalised."""
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    vecs = np.array(list(_get().embed(list(texts))), dtype=np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9
    return vecs


def embed_one(text):
    return embed([text])[0]


def query_vector(text):
    # bge models retrieve better when the query carries this instruction prefix
    return embed_one("Represent this sentence for searching relevant passages: " + text)


def top_k(query_vec, matrix, k=5):
    """-> list of (index, score), best first."""
    if matrix is None or len(matrix) == 0:
        return []
    scores = matrix @ query_vec
    k = min(k, len(scores))
    idx = np.argpartition(-scores, k - 1)[:k]
    idx = idx[np.argsort(-scores[idx])]
    return [(int(i), float(scores[i])) for i in idx]


class TenantIndex:
    """Per-tenant in-memory matrices, rebuilt lazily after `invalidate(tenant_id)`."""

    def __init__(self, loader):
        self._loader = loader  # tenant_id -> (items: list[dict], matrix: np.ndarray)
        self._cache = {}
        self._lock = threading.Lock()

    def get(self, tenant_id):
        with self._lock:
            if tenant_id not in self._cache:
                self._cache[tenant_id] = self._loader(tenant_id)
            return self._cache[tenant_id]

    def invalidate(self, tenant_id):
        with self._lock:
            self._cache.pop(tenant_id, None)


def warm():
    embed(["warm up"])
