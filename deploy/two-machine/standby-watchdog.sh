#!/usr/bin/env bash
# Runs on the STANDBY machine (the T490s). Watches the main machine over the home network and connects this
# machine to the Cloudflare Tunnel only while the main machine is down. See docs/two-machine-hosting.md.
#
# Settings (from /etc/reyoz/watchdog.env, loaded by the systemd unit):
#   MAIN_URL       health address of the main machine on the home network, e.g. http://192.168.1.20:3200/health
#   DOWN_AFTER     seconds of failed checks before this machine takes over   (default 30)
#   UP_AFTER       seconds the main machine must be healthy before handing back (default 120)
#   CHECK_EVERY    seconds between checks                                    (default 5)
#   TUNNEL_UNIT    systemd unit of this machine's tunnel connector            (default reyoz-tunnel.service)
#   LOCAL_URL      this machine's own health address                           (default http://127.0.0.1:3200/health)
set -uo pipefail
: "${MAIN_URL:?set MAIN_URL in /etc/reyoz/watchdog.env}"
DOWN_AFTER=${DOWN_AFTER:-30}; UP_AFTER=${UP_AFTER:-120}; CHECK_EVERY=${CHECK_EVERY:-5}
TUNNEL_UNIT=${TUNNEL_UNIT:-reyoz-tunnel.service}; LOCAL_URL=${LOCAL_URL:-http://127.0.0.1:3200/health}

healthy() { curl -fsS --max-time 3 "$1" 2>/dev/null | grep -q '"ok": *true'; }
active()  { systemctl is-active --quiet "$TUNNEL_UNIT"; }
log()     { echo "$(date '+%F %T') $*"; }

bad=0; good=0
log "watching $MAIN_URL (take over after ${DOWN_AFTER}s down, hand back after ${UP_AFTER}s up)"
while true; do
  if healthy "$MAIN_URL"; then
    bad=0; good=$((good + CHECK_EVERY))
    if active && [ "$good" -ge "$UP_AFTER" ]; then
      log "main machine healthy for ${good}s: handing traffic back"
      systemctl stop "$TUNNEL_UNIT"
    fi
  else
    good=0; bad=$((bad + CHECK_EVERY))
    if ! active && [ "$bad" -ge "$DOWN_AFTER" ]; then
      if healthy "$LOCAL_URL"; then
        log "main machine down for ${bad}s: taking over"
        systemctl start "$TUNNEL_UNIT"
      else
        log "main machine down, but this machine's app isn't healthy either: not taking over"
      fi
    fi
  fi
  sleep "$CHECK_EVERY"
done
