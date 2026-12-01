#!/bin/sh
# The only thing the `deploy` SSH login can run (its key is "restrict,command=" this script; installed as
# /usr/local/sbin/reyoz-deploy-gate by setup-deploy.sh). GitHub Actions sends:  deploy <commit sha> <github user>
# Anything else is refused. The commit is fetched from GitHub by the server itself and must be on main
# (/usr/local/sbin/reyoz-release), so this login can't send code, open a shell, or forward ports.
set -eu
set -f                                   # no wildcards in what the client sent
# shellcheck disable=SC2086
set -- ${SSH_ORIGINAL_COMMAND:-}
refuse() { echo "refused: $1" >&2; exit 2; }
[ "$#" -eq 3 ] && [ "$1" = deploy ] || refuse "usage: deploy <40-character commit sha> <github user>"
case "$2" in *[!0-9a-f]*) refuse "not a commit sha" ;; esac
[ "${#2}" -eq 40 ] || refuse "not a commit sha"
case "$3" in ""|*[!A-Za-z0-9-]*) refuse "not a github user name" ;; esac
[ "${#3}" -le 39 ] || refuse "not a github user name"
exec sudo -n /usr/local/sbin/reyoz-release "$2" "$3"
