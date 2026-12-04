#!/usr/bin/env bash
# Moves the project to the newest versions of its packages, safely:
#   scripts/update_constraints.sh
# Installs requirements.txt afresh (no pins) in a throwaway environment, runs every check with it, and only if they
# all pass rewrites constraints.txt (the versions the server's image installs) and brings your .venv in step.
# Nothing changes if a check fails: the output says which package broke it. Needs a MongoDB at MONGO_URI.
set -euo pipefail
cd "$(dirname "$0")/.."
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
"${PYTHON:-.venv/bin/python}" -m venv "$TMP/venv"
"$TMP/venv/bin/pip" -q install -r requirements.txt botocore
PY="$TMP/venv/bin/python" SKIP_PINS=1 scripts/check.sh
{
  sed -n '/^#/p' constraints.txt
  "$TMP/venv/bin/pip" freeze | grep -viE '^(botocore|jmespath|pip|setuptools|wheel)=='
} > "$TMP/constraints.txt"
mv "$TMP/constraints.txt" constraints.txt
uv pip install -q --python .venv/bin/python -r requirements.txt -c constraints.txt
git --no-pager diff --stat -- constraints.txt
printf '\nconstraints.txt is up to date and tested. Commit it with your change.\n'
