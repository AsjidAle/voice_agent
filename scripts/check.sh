#!/usr/bin/env bash
# Every check, on your machine. Run it before every push: GitHub runs nothing on a push and only the quick checks
# on a deploy (to save Actions minutes), so this is the gate for the test suites.
# .github/workflows/ci.yml runs the same by hand, if you want a second opinion.
#   scripts/check.sh
# Needs the project's .venv, node, Docker (for the compose check) and a MongoDB at MONGO_URI (default
# localhost:27017; the tests work in throwaway databases and drop them).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
export VOICE_WARM=0 DEMO_ENABLED=0 LLM_URL=http://127.0.0.1:9/v1
step() { printf '\n== %s\n' "$*"; }

if [ -z "${SKIP_PINS:-}" ]; then
  step "the packages are the versions the server installs (constraints.txt)"
  "$PY" - <<'PY'
import importlib.metadata as m, re, sys
off = []
for line in open("constraints.txt"):
    if "==" not in line or line.startswith("#"):
        continue
    name, want = line.strip().split("==")
    try:
        have = m.version(name)
    except m.PackageNotFoundError:
        continue                      # only on another system (Linux or macOS), or not needed here
    if have != want:
        off.append(f"  {name}: here {have}, server {want}")
if off:
    sys.exit("\n".join(off) + "\nBring them in step:  uv pip install --python .venv/bin/python -r requirements.txt -c constraints.txt")
PY
fi

step "the code compiles and the app starts up"
"$PY" -m compileall -q app scripts tests
"$PY" -c "import app.main"

step "browser scripts parse"
for f in static/*.js static/admin/*.js static/platform/*.js; do node --check "$f"; done

step "shell scripts parse"
for f in deploy/aws/*.sh deploy/hetzner/*.sh scripts/*.sh; do bash -n "$f"; done

step "the server's compose file is valid"
(cd deploy/aws && MONGO_PASSWORD=ci SITE_NAMES=localhost APP_ENV_FILE=env.example docker compose config --quiet)

step "test suites"
"$PY" tests/run.py

printf '\nAll checks passed: safe to push.\n'
