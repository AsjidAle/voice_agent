#!/usr/bin/env bash
# Builds the demo roofer websites and uploads them to Cloudflare Pages (free). One Pages project per website, named
# rz-<slug> (so it's served at rz-<slug>.pages.dev until you add the <slug>.reyoz.com custom domain).
#
#   npx wrangler login                       once: signs in to the Cloudflare account that holds reyoz.com
#   test-sites/deploy.sh                     every website
#   test-sites/deploy.sh brightrun-gutters   only the ones named
set -euo pipefail
cd "$(dirname "$0")"
python3 build.py
if [ $# -eq 0 ]; then set -- $(ls public); fi
for s in "$@"; do
  [ -d "public/$s" ] || { echo "No such website: $s" >&2; exit 1; }
  project="rz-$s"
  # creating a project that already exists fails harmlessly
  npx --yes wrangler pages project create "$project" --production-branch main >/dev/null 2>&1 || true
  npx --yes wrangler pages deploy "public/$s" --project-name "$project" --branch main --commit-dirty=true
done
