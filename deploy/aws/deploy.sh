#!/usr/bin/env bash
# Copy the code and the app's settings to the server and (re)start the stack. Run from the repo on your Mac:
#   deploy/aws/deploy.sh ubuntu@<server address>                       first deploy and every update
#   SITE_NAMES="aws.reyoz.com" deploy/aws/deploy.sh ubuntu@<address>   first deploy under a test name
# The app's settings come from deploy/aws/app.env on your Mac (never committed). On the server they live outside the
# code folder: /srv/reyoz/app.env and /srv/reyoz/compose.env (MONGO_PASSWORD is made there once and never leaves).
set -euo pipefail
HOST=${1:?usage: deploy/aws/deploy.sh ubuntu@<server address>}
SSH_KEY=${SSH_KEY:-$HOME/.ssh/reyoz-aws}
SSH_OPTS="-i $SSH_KEY -o StrictHostKeyChecking=accept-new"
ssh() { command ssh $SSH_OPTS "$@"; }
cd "$(dirname "$0")/../.."
[ -f deploy/aws/app.env ] || { echo "deploy/aws/app.env is missing: the app's settings (copy them from Render)"; exit 1; }
SITE_NAMES=${SITE_NAMES:-"reyoz.com, www.reyoz.com"}

ssh "$HOST" 'test -f /srv/reyoz/.bootstrapped' || { echo "The server isn't ready yet (bootstrap.sh hasn't finished)"; exit 1; }

echo "1/3 Code"
rsync -az --delete -e "ssh $SSH_OPTS" --exclude=/.git --exclude=/.venv --exclude=/models --exclude=/data --exclude=/audit --exclude=/dist \
  --exclude=/node_modules --exclude=/.env --exclude=/deploy/aws/app.env --exclude=/deploy/aws/.env \
  --exclude=__pycache__ --exclude='*.pyc' --exclude='*.log' --exclude=.DS_Store ./ "$HOST:/srv/reyoz/app/"

echo "2/3 Settings"
rsync -az -e "ssh $SSH_OPTS" deploy/aws/app.env "$HOST:/srv/reyoz/app.env"   # macOS's rsync has no --chmod
ssh "$HOST" 'chmod 600 /srv/reyoz/app.env'
ssh "$HOST" "SITE_NAMES='$SITE_NAMES' bash -s" <<'REMOTE'
set -euo pipefail
f=/srv/reyoz/compose.env
if [ ! -f "$f" ]; then
  threads=$(nproc); [ "$threads" -gt 4 ] && threads=$(( threads / 2 ))   # AI model: all of 4 cores (it takes turns with speech), half of more
  sed -e "s|^MONGO_PASSWORD=.*|MONGO_PASSWORD=$(openssl rand -hex 24)|" -e "s|^SITE_NAMES=.*|SITE_NAMES=$SITE_NAMES|" \
      -e "s|^LLM_THREADS=.*|LLM_THREADS=$threads|" \
      /srv/reyoz/app/deploy/aws/env.example > "$f"
  echo "APP_ENV_FILE=/srv/reyoz/app.env" >> "$f"
  chmod 600 "$f"
fi
REMOTE

echo "3/3 Start"
ssh "$HOST" 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env up -d --build --remove-orphans \
  && docker image prune -f >/dev/null && docker compose --env-file /srv/reyoz/compose.env ps'
echo "Deployed. Logs: ssh -i $SSH_KEY $HOST 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env logs -f app'"
