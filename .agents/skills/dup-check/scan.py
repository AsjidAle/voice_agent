#!/usr/bin/env python3
"""Zero-token, diff-scoped duplicate line scanner.

Pass --staged to scan the staged diff instead of the working-tree diff.
"""
import re
import subprocess
import sys
from pathlib import Path


SKIP = re.compile(
    r"^(import |from |export (type |interface |\{|\*)|//|#|/\*|\*|\*/|\{|\}|\]|\)|;|console\.|print\()"
)
EXCLUDE = {".git", "node_modules", ".next", "dist", "build", ".venv", "venv", "__pycache__", ".expo"}
EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".css"}


def main():
    cmd = ["git", "diff", "-U0"] + (["--cached"] if "--staged" in sys.argv else [])
    diff = subprocess.check_output(cmd, text=True, errors="ignore")
    queries, current = {}, None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            normalized = " ".join(line[1:].strip().split())
            if len(normalized) >= 45 and not SKIP.search(normalized):
                queries.setdefault(normalized, set()).add(current)

    if not queries:
        print("No non-trivial added lines >= 45 characters.")
        return 0

    hits = []
    for path in Path(".").rglob("*"):
        if path.suffix not in EXTS or any(part in EXCLUDE for part in path.parts):
            continue
        relative = path.as_posix()
        try:
            lines = path.read_text(errors="ignore").splitlines()
        except OSError:
            continue
        for line_number, raw in enumerate(lines, 1):
            normalized = " ".join(raw.strip().split())
            sources = queries.get(normalized)
            if sources:
                for source in sources:
                    if relative != source:
                        hits.append((normalized[:90], source, f"{relative}:{line_number}"))

    for query, source, destination in hits[:40]:
        print(f"DUP | {source} == {destination} | {query}")
    print(f"Total cross-file matches shown: {min(len(hits), 40)} of {len(hits)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
