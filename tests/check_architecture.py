"""Deterministic architecture checks for source size and controller shape.

This check deliberately reports existing violations. It does not auto-split files or
guess which controller methods belong together.
"""
from __future__ import annotations

import ast
import io
import pathlib
import sys
import tokenize


ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_CODE_LINES = 700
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


def main() -> int:
    failures = []
    for path in source_files():
        count = code_lines(path)
        if count > MAX_CODE_LINES:
            failures.append(f"SIZE {path.relative_to(ROOT)}: {count} code lines (maximum {MAX_CODE_LINES})")

    controllers = ROOT / "app" / "http" / "controllers"
    for path in sorted(controllers.glob("*.py")):
        if path.name == "__init__.py":
            continue
        failures.extend(f"CONTROLLER {item}" for item in controller_violations(path))

    if failures:
        print(f"FAIL architecture: {len(failures)} violation(s)")
        print("  " + "\n  ".join(failures))
        return 1
    print(f"PASS architecture: all source files are at most {MAX_CODE_LINES} code lines and controllers have one class")
    return 0


if __name__ == "__main__":
    sys.exit(main())
