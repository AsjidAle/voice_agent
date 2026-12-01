#!/usr/bin/env bash
# Runs ON THE SERVER, as root, for each deploy from GitHub Actions (.github/workflows/deploy.yml runs it over SSH on
# the Hetzner server; on AWS it went through Systems Manager). Puts one release in place and restarts the stack; if
# the app doesn't come up healthy, it goes back to the release that ran before.
#
#   server-deploy.sh <commit sha> [https URL of the release .tar.gz]
# The workflow unpacks the release into /srv/reyoz/releases/<sha> first and runs this script from there, so each
# deploy runs its own version of it; the URL is only needed when the release isn't unpacked yet.
#
# Releases are unpacked in /srv/reyoz/releases/<sha> (the last 5 are kept); /srv/reyoz/app is what runs.
# /srv/reyoz/releases/current names the live one, /srv/reyoz/releases/history lists every deploy.
set -euo pipefail
SHA=${1:?commit sha}
URL=${2:-}
HOME_DIR=/srv/reyoz
REL=$HOME_DIR/releases
APP=$HOME_DIR/app
COMPOSE=(docker compose --env-file "$HOME_DIR/compose.env")
export COMPOSE_BAKE=false              # plain builds (buildx isn't installed), and no warning about it
[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "not a commit sha: $SHA"; exit 2; }
mkdir -p "$REL"
exec 9>"$REL/.lock"
flock -n 9 || { echo "another deploy is running on the server"; exit 3; }

PREV=$(cat "$REL/current" 2>/dev/null || true)
if [ -z "$PREV" ] && [ -d "$APP/app" ]; then   # first deploy from GitHub: what runs now (copied from a Mac) is the way back
  rm -rf "${REL:?}/before-github" && cp -a "${APP:?}" "${REL:?}/before-github"
  PREV=before-github
fi
echo "live now: ${PREV:-unknown} · deploying: $SHA"

if [ ! -d "$REL/$SHA" ]; then
  [ -n "$URL" ] || { echo "release $SHA isn't unpacked and no URL was given"; exit 2; }
  rm -rf "${REL:?}/${SHA:?}.tmp" && mkdir -p "$REL/$SHA.tmp"
  curl -fsS --retry 3 --max-time 300 "$URL" | tar -xz -C "$REL/$SHA.tmp"
  mv "$REL/$SHA.tmp" "$REL/$SHA"
fi
echo "release unpacked: $(find "$REL/$SHA" -type f | wc -l) files"

switch_to() {   # put a release in /srv/reyoz/app and (re)build the stack; the build's output goes to a log file
  rsync -a --delete "${REL:?}/${1:?}/" "${APP:?}/"
  chown -R 1000:1000 "$APP"
  if ! (cd "$APP/deploy/aws" && "${COMPOSE[@]}" up -d --build --remove-orphans) > "$REL/build.log" 2>&1; then
    echo "build or start failed; the end of $REL/build.log:"
    tail -n 30 "$REL/build.log"
    return 1
  fi
  echo "built and started $1"
}

healthy() {     # the app container passes its own health check within 5 minutes
  for _ in $(seq 1 60); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' reyoz-app-1 2>/dev/null)" = healthy ] && return 0
    sleep 5
  done
  return 1
}

# docker reports the old container's status for a moment: wait before asking
if switch_to "$SHA" && sleep 10 && healthy; then
  echo "$SHA" > "$REL/current"
  echo "$(date -u +%FT%TZ) $SHA ${DEPLOYED_BY:-}" >> "$REL/history"
  docker image prune -f >/dev/null || true
  ls -1dt "$REL"/*/ 2>/dev/null | tail -n +6 | while read -r old; do
    [ "$(basename "$old")" = "$SHA" ] || rm -rf "${old:?}"
  done
  (cd "$APP/deploy/aws" && "${COMPOSE[@]}" ps --format '{{.Name}}: {{.Status}}')
  echo "DEPLOYED $SHA"
  exit 0
fi

echo "the new release didn't come up healthy (or its build failed, above); recent app logs:"
(cd "$APP/deploy/aws" && "${COMPOSE[@]}" logs --tail 40 app) || true
if [ -n "$PREV" ] && [ -d "$REL/$PREV" ] && [ "$PREV" != "$SHA" ]; then
  echo "going back to $PREV"
  if switch_to "$PREV" && sleep 10 && healthy; then echo "ROLLED BACK to $PREV"; else echo "ROLLBACK ALSO UNHEALTHY: look at the server now"; fi
fi
exit 1
