"""Build app/resources/leaked_passwords.bloom from public breach lists (one password per line).

    .venv/bin/python scripts/build_password_filter.py Pwdb_top-10000000.txt xato-net-10-million-passwords.txt ...

Used lists: SecLists Passwords/Common-Credentials (Pwdb_top-10000000, xato-net-10-million-passwords,
100k-most-used-passwords-NCSC). Keeps passwords of 10-128 characters (shorter ones fail the length
rule anyway), stored as typed and in lower case. False positives: about 1 in 1,000.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.utils import password_filter  # noqa: E402


def main(paths):
    if not paths:
        raise SystemExit(__doc__)
    words = set()
    for p in paths:
        with open(p, "rb") as f:
            for line in f:
                w = line.rstrip(b"\r\n").decode("utf-8", "ignore")
                if 10 <= len(w) <= 128:
                    words.add(w)
                    words.add(w.lower())
    print(f"{len(words):,} passwords of 10+ characters")
    t = time.time()
    data = password_filter.build(words, len(words))
    password_filter.FILE.parent.mkdir(parents=True, exist_ok=True)
    password_filter.FILE.write_bytes(data)
    print(f"wrote {password_filter.FILE} ({len(data) / 1e6:.1f} MB) in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
