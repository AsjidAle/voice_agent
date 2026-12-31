#!/usr/bin/env python3
"""Deterministic duplication scanner for CSS, JavaScript, and HTML.

Examples:
  python3 scripts/check_duplication.py --all
  python3 scripts/check_duplication.py --unstaged
  python3 scripts/check_duplication.py --staged --fail-on-duplicates
  python3 scripts/check_duplication.py --commit HEAD --fail-on-duplicates
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
from collections import defaultdict


ROOT = pathlib.Path(__file__).resolve().parent.parent
EXTENSIONS = {".css", ".html", ".js", ".jsx", ".mjs", ".ts", ".tsx"}
SKIP_PARTS = {".git", ".venv", "__pycache__", "node_modules", "dist", "build", "test-sites"}
COMMENT_LINE = re.compile(r"^(//|/\*|\*|\*/|<!--|-->|import |export |#include )")
CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.S)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
MIN_CHARS = 45
MIN_BLOCK_LINES = 3


def run_git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, errors="ignore")


def files() -> list[pathlib.Path]:
    return sorted(
        path for path in ROOT.rglob("*")
        if path.is_file() and path.suffix.lower() in EXTENSIONS
        and not any(part in SKIP_PARTS for part in path.relative_to(ROOT).parts)
    )


def rel(path: pathlib.Path) -> str:
    return path.relative_to(ROOT).as_posix()


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def normalize(line: str) -> str:
    return " ".join(line.strip().split())


def useful(line: str) -> bool:
    value = normalize(line)
    return bool(value) and not COMMENT_LINE.match(value) and value not in {"{", "}", ");", "]", ","}


def blocks(path: pathlib.Path) -> list[tuple[str, int]]:
    lines = read(path).splitlines()
    found = []
    run: list[tuple[int, str]] = []
    for number, raw in enumerate(lines, 1):
        value = normalize(raw)
        if useful(raw):
            run.append((number, value))
            continue
        if len(run) >= MIN_BLOCK_LINES:
            for start in range(len(run) - MIN_BLOCK_LINES + 1):
                chunk = run[start:start + MIN_BLOCK_LINES]
                signature = "\n".join(item[1] for item in chunk)
                if len(signature) >= MIN_CHARS:
                    found.append((signature, chunk[0][0]))
        run = []
    if len(run) >= MIN_BLOCK_LINES:
        for start in range(len(run) - MIN_BLOCK_LINES + 1):
            chunk = run[start:start + MIN_BLOCK_LINES]
            signature = "\n".join(item[1] for item in chunk)
            if len(signature) >= MIN_CHARS:
                found.append((signature, chunk[0][0]))
    return found


def css_rules(path: pathlib.Path) -> list[tuple[str, str, int, int, str]]:
    text = CSS_COMMENT.sub("", read(path))
    results = []
    for match in CSS_RULE.finditer(text):
        selectors = normalize(re.sub(r"\s+", " ", match.group(1).replace("\n", " ")))
        declarations = []
        for declaration in match.group(2).split(";"):
            item = normalize(declaration)
            if ":" in item:
                name, value = item.split(":", 1)
                declarations.append(f"{normalize(name).lower()}:{normalize(value)}")
        if not selectors or len(declarations) < 2:
            continue
        signature = ";".join(sorted(declarations))
        if len(signature) >= MIN_CHARS:
            line = text.count("\n", 0, match.start()) + 1
            end_line = text.count("\n", 0, match.end()) + 1
            results.append((selectors, signature, line, end_line, rel(path)))
    return results


def diff_text(mode: str, revision: str | None) -> str:
    if mode == "staged":
        return run_git("diff", "--cached", "-U0")
    if mode == "commit":
        return run_git("diff", "-U0", f"{revision}^", revision or "HEAD")
    return run_git("diff", "-U0")


def changed_lines(mode: str, revision: str | None) -> dict[str, set[int]]:
    if mode == "all":
        return {}
    result: dict[str, set[int]] = defaultdict(set)
    current = None
    new_line = None
    for line in diff_text(mode, revision).splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            new_line = None
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            new_line = int(match.group(1)) if match else None
        elif current and new_line is not None and line.startswith("+") and not line.startswith("+++"):
            if pathlib.Path(current).suffix.lower() in EXTENSIONS:
                result[current].add(new_line)
            new_line += 1
    return result


def report_css(candidate_lines: dict[str, set[int]] | None, findings: list[str]) -> None:
    rules = [rule for path in files() if path.suffix.lower() == ".css" for rule in css_rules(path)]
    selectors: dict[str, list[tuple[str, int]]] = defaultdict(list)
    declarations: dict[str, list[tuple[str, int, str, int]]] = defaultdict(list)
    for selector, signature, line, end_line, path in rules:
        selectors[selector].append((path, line))
        declarations[signature].append((path, line, selector, end_line))

    for selector, matches in selectors.items():
        if len({path for path, _ in matches}) < 2:
            continue
        relevant = candidate_lines is None or any(path in candidate_lines and line in candidate_lines[path]
                                                  for path, line in matches)
        if relevant and len(matches) > 1:
            findings.append("CSS selector duplicated: " + ", ".join(f"{path}:{line}" for path, line in matches) + f" -> {selector}")
    for signature, matches in declarations.items():
        if len({path for path, _, _, _ in matches}) < 2:
            continue
        relevant = candidate_lines is None or any(
            path in candidate_lines and any(start <= line <= end and line in candidate_lines[path]
                                            for _, start, _, end in matches)
            for path, _, _, _ in matches
        )
        if relevant and len(matches) > 1:
            locations = ", ".join(f"{path}:{line} ({selector})" for path, line, selector, _ in matches)
            findings.append("CSS declaration set repeated: " + locations)


def report_blocks(candidate_lines: dict[str, set[int]] | None, findings: list[str]) -> None:
    entries: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for path in files():
        if path.suffix.lower() == ".css":
            continue
        for signature, line in blocks(path):
            entries[signature].append((rel(path), line))
    for signature, matches in entries.items():
        if len(matches) < 2 or (candidate_lines is not None and not any(
            path in candidate_lines and line in candidate_lines[path] for path, line in matches
        )):
            continue
        locations = ", ".join(f"{path}:{line}" for path, line in matches)
        preview = signature.replace("\n", " | ")[:160]
        findings.append(f"{matches[0][0].split('.')[-1].upper()} block repeated: {locations} -> {preview}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="scan the existing repository")
    scope.add_argument("--unstaged", action="store_true", help="scan files changed in the working-tree diff")
    scope.add_argument("--staged", action="store_true", help="scan files changed in the staged diff")
    scope.add_argument("--commit", metavar="REV", help="scan files changed by one commit")
    parser.add_argument("--fail-on-duplicates", action="store_true")
    args = parser.parse_args()
    mode = "all" if args.all else "commit" if args.commit else "staged" if args.staged else "unstaged"
    candidate_lines = None if mode == "all" else changed_lines(mode, args.commit)
    findings: list[str] = []
    report_css(candidate_lines, findings)
    report_blocks(candidate_lines, findings)

    if not findings:
        print(f"PASS duplication: no meaningful CSS, JavaScript, or HTML duplicates in {mode} scope")
        return 0
    print(f"FAIL duplication: {len(findings)} meaningful duplicate pattern(s) in {mode} scope")
    print("Exact/near-exact duplicates")
    for finding in findings[:100]:
        print(f"- {finding}")
    print("Existing modules/stdlib to reuse")
    print("- Review matching selectors, declaration sets, and blocks before adding a new helper.")
    print("Leave separate")
    print("- Domain-specific code was not merged automatically.")
    print("Not checked")
    print("- Python duplication, generated/dependency directories, and minified assets.")
    if len(findings) > 100:
        print(f"- {len(findings) - 100} additional findings omitted from this report.")
    return 1 if args.fail_on_duplicates else 0


if __name__ == "__main__":
    raise SystemExit(main())
