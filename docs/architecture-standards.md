# Architecture standards

These rules are checked deterministically by `tests/check_architecture.py` and
run automatically by `tests/run.py` because it discovers every `check_*.py`
file.

## Source file size

Every source file must contain at most 700 code lines. Blank lines and full-line
comments do not count. Python uses the standard tokenizer; other supported
source types count non-blank, non-comment lines. The check scans the repository's
source files and skips generated/dependency directories such as `.git`, `.venv`,
`__pycache__`, `node_modules`, `dist`, and `build`.

## Controllers

Every Python module in `app/http/controllers/` must contain exactly one
top-level controller class. Request handlers must be methods of that class;
top-level functions are not allowed. Imports, constants, decorators, and module
metadata may remain at module scope.

The check reports every violation with its path and line/count details and exits
with status 1. It does not automatically split files or move functions, because
those changes require route-by-route review.
