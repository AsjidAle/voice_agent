#!/usr/bin/env bash
# Deploys one commit of main, as root (installed as /usr/local/sbin/reyoz-release; the `deploy` login reaches it only
# through reyoz-deploy-gate and sudo). The code comes from GitHub, fetched here with a read-only deploy key, never
# from whoever asked: the commit must be on main, then it's unpacked into /srv/reyoz/releases/<sha> and
# deploy/aws/server-deploy.sh switches to it (and goes back to the release before if the app isn't healthy).
#   reyoz-release <commit sha> <github user>
set -euo pipefail
SHA=${1:?commit sha}
BY=${2:?github user}
[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "not a commit sha"; exit 2; }
[[ "$BY" =~ ^[A-Za-z0-9-]{1,39}$ ]] || { echo "not a github user name"; exit 2; }
REPO_URL=git@github.com:AsjidAle/voice_agent.git
MIRROR=/srv/reyoz/repo.git
REL=/srv/reyoz/releases
export GIT_SSH_COMMAND="ssh -i /root/.ssh/github-read -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/root/.ssh/known_hosts_github -o BatchMode=yes"
umask 022

[ -d "$MIRROR" ] || git init -q --bare "$MIRROR"
git -C "$MIRROR" fetch -q --prune "$REPO_URL" '+refs/heads/main:refs/heads/main'
git -C "$MIRROR" cat-file -e "$SHA^{commit}" 2>/dev/null || { echo "commit ${SHA:0:12} isn't on GitHub"; exit 1; }
git -C "$MIRROR" merge-base --is-ancestor "$SHA" main || { echo "commit ${SHA:0:12} isn't on main"; exit 1; }
echo "fetched from GitHub: ${SHA:0:12} on main (main is $(git -C "$MIRROR" rev-parse --short=12 main))"

mkdir -p "$REL"
if [ ! -d "$REL/$SHA" ]; then
  rm -rf "${REL:?}/${SHA:?}.tmp" && mkdir -p "$REL/$SHA.tmp"
  git -C "$MIRROR" archive "$SHA" -- . ':!audit' ':!dist' | tar -x -C "$REL/$SHA.tmp"
  mv "$REL/$SHA.tmp" "$REL/$SHA"
fi
DEPLOYED_BY="$BY" exec bash "$REL/$SHA/deploy/aws/server-deploy.sh" "$SHA"
