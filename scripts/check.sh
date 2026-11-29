#!/usr/bin/env bash
# The same checks as .github/workflows/ci.yml, on your machine: run them before pushing.
#   scripts/check.sh
# Needs the project's .venv, node, Docker (for the compose check) and a MongoDB at MONGO_URI (default
# localhost:27017; the tests work in throwaway databases and drop them).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
export VOICE_WARM=0 DEMO_ENABLED=0 LLM_URL=http://127.0.0.1:9/v1
step() { printf '\n== %s\n' "$*"; }

step "the code compiles and the app starts up"
"$PY" -m compileall -q app scripts tests
"$PY" -c "import app.main"

step "browser scripts parse"
for f in static/*.js static/admin/*.js static/platform/*.js; do node --check "$f"; done

step "shell scripts parse"
for f in deploy/aws/*.sh scripts/*.sh; do bash -n "$f"; done

step "the server's compose file is valid"
(cd deploy/aws && MONGO_PASSWORD=ci SITE_NAMES=localhost APP_ENV_FILE=env.example docker compose config --quiet)

step "test suites"
"$PY" tests/run.py

printf '\nAll checks passed: safe to push.\n'
