"""Leaked-password check: a Bloom filter of passwords known from data breaches.

A Bloom filter answers "is this password in the list?" from a compact bit array, without storing the
passwords: "no" is always right; "yes" is wrong about 1 time in 1,000 (that person just picks another
password). Built by scripts/build_password_filter.py from public breach lists; only passwords of
10+ characters are kept, because shorter ones are refused by the length rule anyway.

File format (app/resources/leaked_passwords.bloom):
    b"VABLOOM1" | m: uint64 (bits) | k: uint32 (hashes) | n: uint64 (entries) | bit array (m/8 bytes)
Bit i of the array is byte i>>3, mask 1<<(i&7). The k positions are (h1 + j*h2) mod m, where h1, h2 are
the two halves of BLAKE2b-128 of the UTF-8 password (Kirsch-Mitzenmacher double hashing).
"""
import hashlib
import struct
import threading
from pathlib import Path

MAGIC = b"VABLOOM1"
HEADER = struct.Struct("<8sQIQ")
FILE = Path(__file__).resolve().parent / "resources" / "leaked_passwords.bloom"

_lock = threading.Lock()
_loaded = None          # (bits, m, k, n), or False when the file is missing


def positions(word, m, k):
    d = hashlib.blake2b(word.encode("utf-8"), digest_size=16).digest()
    h1, h2 = struct.unpack("<QQ", d)
    h2 |= 1             # odd step: never stuck on one position
    return [(h1 + j * h2) % m for j in range(k)]


def build(words, n, fp=0.001):
    """-> file bytes for an iterable of n words."""
    import math
    m = max(64, int(-n * math.log(fp) / (math.log(2) ** 2)))
    m = (m + 7) // 8 * 8
    k = max(1, round(m / n * math.log(2)))
    bits = bytearray(m // 8)
    for w in words:
        for p in positions(w, m, k):
            bits[p >> 3] |= 1 << (p & 7)
    return HEADER.pack(MAGIC, m, k, n) + bytes(bits)


def _load():
    global _loaded
    if _loaded is None:
        with _lock:
            if _loaded is None:
                try:
                    raw = FILE.read_bytes()
                    magic, m, k, n = HEADER.unpack_from(raw)
                    if magic != MAGIC or len(raw) != HEADER.size + m // 8:
                        raise ValueError("not a password filter file")
                    _loaded = (memoryview(raw)[HEADER.size:], m, k, n)
                except (OSError, ValueError, struct.error) as e:
                    print(f"[passwords] leaked-password filter unavailable ({e}); only the length rule applies")
                    _loaded = False
    return _loaded


def _has(word):
    f = _load()
    if not f:
        return False
    bits, m, k, _ = f
    return all(bits[p >> 3] >> (p & 7) & 1 for p in positions(word, m, k))


def is_leaked(password):
    """True when the password (as typed, or in lower case) is in the breach lists."""
    pw = password or ""
    return _has(pw) or (pw.lower() != pw and _has(pw.lower()))


def stats():
    f = _load()
    return {"loaded": bool(f), "entries": f[3] if f else 0}
