"""The small model our own receptionist is trained with: which product answer is a message asking for?

The embedding model every business's assistant already uses (fastembed, on the CPU) turns a message into 384 numbers.
On top of it sits one layer trained on OUR example questions: the ones listed with each answer (app/own_site.py ENTRIES)
and the couple of thousand in own_site_training.json, which also holds what is NOT a product question. It is trained in
the background at start-up, adds well under a millisecond to a reply, writes no text, and so can only ever pick an
approved answer.

To teach it: add how people really ask (the dashboard's unanswered questions are the best source) to that file, under
the right topic, then run tests/check_answer_quality.py, which scores it on messages that are not in the file.
"""
import hashlib
import json
import pathlib
import threading

import numpy as np

# how sure it must be: to answer whatever a word pattern made of the message; to answer when no pattern knew it; and
# as the last thing tried before saying "I didn't quite follow". Measured on 539 messages it hadn't been taught: 98%
# right at 0.9 and over, 88% at 0.7, two in three at 0.4, one in three below that, where asking beats guessing
CERTAIN, CONFIDENT, GUESS = 0.70, 0.45, 0.40
_WEIGHT_DECAY, _STEPS, _RATE, _NEAREST = 1e-5, 300, 0.05, 20

# how people ask, by topic. A key starting with "@" is not a product question (asking for a person, a name, small talk)
TRAINING = pathlib.Path(__file__).with_name("own_site_training.json")

_lock = threading.Lock()
_models = {}            # tenant -> (the question matrix it was trained on, model)
_taught = None


def _softmax(s):
    e = np.exp(s - s.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


class Model:
    """One softmax layer over the message's vector. The same examples always give the same model."""

    def __init__(self, x, labels):
        self.keys = sorted(set(labels))
        at = {k: i for i, k in enumerate(self.keys)}
        y = np.array([at[k] for k in labels])
        n, dim, kinds = len(x), x.shape[1], len(self.keys)
        self.mean = x.mean(0)
        z = (x - self.mean).astype(np.float64)
        want = np.eye(kinds)[y]
        per = (1 / np.sqrt(np.bincount(y, minlength=kinds)))[y]      # a topic with few examples counts as much
        per = (per / per.mean())[:, None]
        w, b = np.zeros((dim, kinds)), np.zeros(kinds)
        seen = [[np.zeros_like(w), np.zeros_like(w)], [np.zeros_like(b), np.zeros_like(b)]]
        for step in range(1, _STEPS + 1):                            # Adam
            off = (_softmax(z @ w + b) - want) * per / n
            for p, g, (m, v) in ((w, z.T @ off + _WEIGHT_DECAY * w, seen[0]), (b, off.sum(0), seen[1])):
                m += 0.1 * (g - m)
                v += 0.001 * (g * g - v)
                p -= _RATE * (m / (1 - 0.9 ** step)) / (np.sqrt(v / (1 - 0.999 ** step)) + 1e-8)
        self.w, self.b = w.astype(np.float32), b.astype(np.float32)
        order = np.argsort(y, kind="stable")
        self.x, self.starts = x[order], np.searchsorted(y[order], np.arange(kinds))

    def rank(self, vec):
        nearest = np.maximum.reduceat(self.x @ vec, self.starts)     # the closest example of each: one asked word for word wins
        p = _softmax((vec - self.mean) @ self.w + self.b + _NEAREST * nearest)
        return [(self.keys[i], float(p[i])) for i in np.argsort(-p)]


def _examples():
    """-> ([topic], vectors) of own_site_training.json. Embedding them takes every core for some seconds, on a server
    that may be carrying calls, so the vectors are kept in DATA_DIR until the file or the embedding model changes."""
    global _taught
    if _taught is None:
        from app.utils import config, embed
        raw = TRAINING.read_bytes()
        said = [(k, q) for k, qs in json.loads(raw.decode("utf-8")).items() for q in qs]
        kept = config.DATA_DIR / "own_site_training.npz"
        mark = hashlib.sha256(raw + config.EMBED_MODEL.encode()).hexdigest()
        vecs = None
        try:
            with np.load(kept, allow_pickle=False) as f:
                vecs = f["vecs"] if str(f["mark"]) == mark and len(f["vecs"]) == len(said) else None
        except Exception:      # noqa: BLE001 - none kept yet, or unreadable: made again
            pass
        if vecs is None:
            vecs = embed.embed([q for _, q in said])
            try:
                part = kept.with_suffix(".part.npz")
                np.savez(part, vecs=vecs, mark=mark)
                part.replace(kept)
            except OSError as e:
                print(f"[own_site] couldn't keep the training vectors: {e!r}")
        _taught = [k for k, _ in said], vecs
    return _taught


def _get(tenant_id):
    """The model for the answers as they are now: trained again when they change, and only ever on ones that are live
    (a hidden answer's questions go to its stand-in, own_site.INSTEAD). While another visitor's message is having it
    trained, this one gets the last model, or none: nobody waits."""
    from app.services import own_site
    from app.services.brain import bank
    entries, matrix, owner = bank._index.get(tenant_id)
    known = _models.get(tenant_id)
    if (known and known[0] is matrix) or not _lock.acquire(blocking=False):
        return known[1] if known else None
    try:
        rows = [(i, entries[o]["template_key"][len(own_site.PREFIX):]) for i, o in enumerate(owner)
                if (entries[o].get("template_key") or "").startswith(own_site.PREFIX)]
        model = None
        if rows:
            live = {k for _, k in rows}
            topics, vecs = _examples()
            topics = [k if k in live or k.startswith("@") else own_site.INSTEAD.get(k) for k in topics]
            use = [i for i, k in enumerate(topics) if k and (k in live or k.startswith("@"))]
            model = Model(np.vstack([matrix[[i for i, _ in rows]], vecs[use]]), [k for _, k in rows] + [topics[i] for i in use])
        _models[tenant_id] = (matrix, model)
        return model
    finally:
        _lock.release()


def rank(tenant_id, vec):
    """-> [(topic, how sure 0-1)], best first; a topic starting with "@" is not a product question. [] with no answers."""
    model = _get(tenant_id)
    return model.rank(vec) if model is not None else []
