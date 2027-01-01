"""Deterministic architecture checks for source size and controller shape.

The code was over these limits before the check existed. What was already there is listed in architecture_known.json
and is not a failure; a new violation is, and so is a listed file growing by more than GROWTH lines. After splitting a
file up, or to accept a change on purpose, write the list again:  python tests/check_architecture.py accept
"""
from __future__ import annotations

import ast
import io
import json
import pathlib
import sys
import tokenize


ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_CODE_LINES = 700
GROWTH = 150
KNOWN = ROOT / "tests" / "architecture_known.json"
SOURCE_EXTENSIONS = {".cjs", ".css", ".html", ".js", ".jsx", ".mjs", ".py", ".sh", ".ts", ".tsx"}
SKIP_PARTS = {".git", ".venv", "__pycache__", "node_modules", "dist", "build"}
COMMENT_PREFIXES = ("//", "#", "/*", "*", "*/", "<!--", "-->")


def source_files() -> list[pathlib.Path]:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        if any(part in SKIP_PARTS for part in path.relative_to(ROOT).parts):
            continue
        files.append(path)
    return sorted(files)


def python_code_lines(path: pathlib.Path) -> int:
    lines = set()
    try:
        tokens = tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline)
        for token in tokens:
            if token.type not in {tokenize.ENCODING, tokenize.ENDMARKER, tokenize.INDENT,
                                  tokenize.DEDENT, tokenize.NEWLINE, tokenize.NL, tokenize.COMMENT}:
                lines.add(token.start[0])
    except (OSError, SyntaxError, tokenize.TokenError) as exc:
        raise RuntimeError(f"could not tokenize {path.relative_to(ROOT)}: {exc}") from exc
    return len(lines)


def code_lines(path: pathlib.Path) -> int:
    if path.suffix.lower() == ".py":
        return python_code_lines(path)
    count = 0
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line and not line.startswith(COMMENT_PREFIXES):
            count += 1
    return count


def controller_violations(path: pathlib.Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return [f"{path.relative_to(ROOT)}:{exc.lineno}: invalid Python syntax"]

    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    violations = []
    if len(classes) != 1:
        violations.append(f"{path.relative_to(ROOT)}: expected exactly one top-level class, found {len(classes)}")
    if functions:
        names = ", ".join(f"{node.name}:{node.lineno}" for node in functions)
        violations.append(f"{path.relative_to(ROOT)}: top-level functions must be methods of the controller ({names})")
    return violations


def found() -> dict[str, tuple[int, str]]:
    """-> {what is over the limit: (how much of it, how to say it)}"""
    out = {}
    for path in source_files():
        count, name = code_lines(path), path.relative_to(ROOT).as_posix()
        if count > MAX_CODE_LINES:
            out[f"size {name}"] = (count, f"SIZE {name}: {count} code lines (maximum {MAX_CODE_LINES})")
    for path in sorted((ROOT / "app" / "http" / "controllers").glob("*.py")):
        if path.name == "__init__.py":
            continue
        for item in controller_violations(path):
            kind = "functions" if "top-level functions" in item else "classes" if "top-level class" in item else "syntax"
            amount = item.count(":") - 1 if kind == "functions" else 1
            out[f"{kind} {path.relative_to(ROOT).as_posix()}"] = (amount, f"CONTROLLER {item}")
    return out


def main() -> int:
    now = found()
    if sys.argv[1:] == ["accept"]:
        KNOWN.write_text(json.dumps({k: n for k, (n, _) in sorted(now.items())}, indent=1) + "\n", encoding="utf-8")
        print(f"{len(now)} known violations written to {KNOWN.name}")
        return 0
    known = json.loads(KNOWN.read_text(encoding="utf-8"))
    worse = [text for key, (n, text) in now.items()
             if key not in known or (key.startswith("size ") and n > known[key] + GROWTH)]
    if worse:
        print(f"FAIL architecture: {len(worse)} new or worse violation(s)")
        print("  " + "\n  ".join(worse))
        return 1
    print(f"PASS architecture: nothing new over the limits ({len(now)} known violations still to clear, {len(set(known) - set(now))} cleared)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
