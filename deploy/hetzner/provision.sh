#!/usr/bin/env bash
# Reyoz on Hetzner Cloud: one ARM server running the same Docker stack as deploy/aws (app, database, AI model, voice,
# Caddy for HTTPS). The data stays on the server's own disk, which Hetzner's daily backups cover (7 kept).
#
#   HCLOUD_TOKEN=... deploy/hetzner/provision.sh            DRY RUN (the default): checks the token, the server type and
#                                                           its price, and prints what would be made. Costs nothing.
#   HCLOUD_TOKEN=... DRY_RUN=0 deploy/hetzner/provision.sh  makes it (and is safe to run again: it reuses what exists).
#
# Then, once the server has prepared itself (about 5 minutes):
#   SSH_KEY=~/.ssh/reyoz-hetzner SITE_NAMES="test.reyoz.com" deploy/aws/deploy.sh ubuntu@<address>
#
# Settings (environment): TYPE (cax31), LOCATION (nbg1; fsn1 or hel1), NAME (reyoz), BACKUPS (0; 1 = Hetzner server backups, +20% of the price),
# PUBKEY (~/.ssh/reyoz-hetzner.pub), SSH_FROM (your current public IP /32).
# Made: an SSH key, a firewall (80/443 open, SSH only from SSH_FROM), a fixed IPv4 address that outlives the server,
# the server (Ubuntu 24.04, user "ubuntu", bootstrap.sh run on first boot) and its daily backups.
set -euo pipefail
cd "$(dirname "$0")"
: "${HCLOUD_TOKEN:?set HCLOUD_TOKEN (Hetzner Console > your project > Security > API tokens, Read & Write)}"
DRY_RUN=${DRY_RUN:-1}
TYPE=${TYPE:-cax31}
LOCATION=${LOCATION:-nbg1}
NAME=${NAME:-reyoz}
BACKUPS=${BACKUPS:-0}
PUBKEY=${PUBKEY:-$HOME/.ssh/reyoz-hetzner.pub}
SSH_FROM=${SSH_FROM:-$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')/32}
API=https://api.hetzner.cloud/v1

api() {  # api METHOD PATH [JSON]: prints the response, fails on an API error
  local out
  out=$(curl -sS -m 60 -X "$1" -H "Authorization: Bearer $HCLOUD_TOKEN" -H "Content-Type: application/json" \
        ${3:+--data "$3"} "$API$2")
  if python3 -c 'import sys,json; e=json.load(sys.stdin).get("error"); sys.exit(1 if e else 0)' <<<"$out" 2>/dev/null; then
    printf '%s' "$out"
  else
    echo "Hetzner API $1 $2: $out" >&2; return 1
  fi
}
jq_() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)"; }   # jq_ 'expression on d'

echo "Reyoz on Hetzner: $([ "$DRY_RUN" = 1 ] && echo 'DRY RUN, nothing is created' || echo 'CREATING RESOURCES')"
api GET /servers >/dev/null && echo "  ✓ token works"
PRICE=$(api GET "/server_types?name=$TYPE" | jq_ "[p['price_monthly']['net'] for t in d['server_types'] for p in t['prices'] if p['location']=='$LOCATION'][0]")
echo "  ✓ $TYPE in $LOCATION: €$(printf '%.2f' "$PRICE") a month before VAT$([ "$BACKUPS" = 1 ] && echo ', plus 20% for daily backups')"
[ -f "$PUBKEY" ] && echo "  ✓ SSH key $PUBKEY" || { echo "  ✗ no SSH key at $PUBKEY (ssh-keygen -t ed25519 -f ${PUBKEY%.pub})"; exit 1; }
echo "  ✓ SSH allowed only from $SSH_FROM"
if [ "$DRY_RUN" = 1 ]; then
  echo "  would make: SSH key '$NAME', firewall '$NAME-web', fixed IPv4 '$NAME' in $LOCATION, server '$NAME' ($TYPE, Ubuntu 24.04)"
  echo "Dry run passed: run DRY_RUN=0 $0 to create it."
  exit 0
fi

# SSH key
KEY_ID=$(api GET "/ssh_keys?name=$NAME" | jq_ "(d['ssh_keys'] or [{'id':''}])[0]['id']")
if [ -z "$KEY_ID" ]; then
  KEY_ID=$(api POST /ssh_keys "$(python3 -c 'import json,sys; print(json.dumps({"name":sys.argv[1],"public_key":open(sys.argv[2]).read().strip()}))' "$NAME" "$PUBKEY")" | jq_ "d['ssh_key']['id']")
fi
echo "  ✓ SSH key $KEY_ID"

# Firewall: the web open to everyone, SSH only from one address
FW_ID=$(api GET "/firewalls?name=$NAME-web" | jq_ "(d['firewalls'] or [{'id':''}])[0]['id']")
if [ -z "$FW_ID" ]; then
  FW_ID=$(api POST /firewalls "$(python3 - "$NAME-web" "$SSH_FROM" <<'PY'
import json, sys
anyw = ["0.0.0.0/0", "::/0"]
rule = lambda proto, port, src: {"direction": "in", "protocol": proto, "port": port, "source_ips": src}
print(json.dumps({"name": sys.argv[1], "rules": [
    rule("tcp", "80", anyw), rule("tcp", "443", anyw), rule("udp", "443", anyw), rule("tcp", "22", [sys.argv[2]]),
    {"direction": "in", "protocol": "icmp", "source_ips": anyw}]}))
PY
)" | jq_ "d['firewall']['id']")
fi
echo "  ✓ firewall $FW_ID"

# A fixed IPv4 address, kept when the server is deleted or replaced
IP_ID=$(api GET "/primary_ips?name=$NAME" | jq_ "(d['primary_ips'] or [{'id':''}])[0]['id']")
if [ -z "$IP_ID" ]; then
  IP_ID=$(api POST /primary_ips "{\"name\":\"$NAME\",\"type\":\"ipv4\",\"assignee_type\":\"server\",\"location\":\"$LOCATION\",\"auto_delete\":false}" \
          | jq_ "d['primary_ip']['id']")
fi
IP=$(api GET "/primary_ips/$IP_ID" | jq_ "d['primary_ip']['ip']")
echo "  ✓ fixed address $IP"

# The server: user "ubuntu" (uid 1000, as the app container expects), then bootstrap.sh with the data on its own disk
SERVER_ID=$(api GET "/servers?name=$NAME" | jq_ "(d['servers'] or [{'id':''}])[0]['id']")
if [ -z "$SERVER_ID" ]; then
  USER_DATA=$(python3 - "$PUBKEY" ../aws/bootstrap.sh <<'PY'
import base64, sys
key = open(sys.argv[1]).read().strip()
boot = base64.b64encode(open(sys.argv[2], "rb").read()).decode()
print(f"""#cloud-config
users:
  - name: ubuntu
    uid: 1000
    groups: [sudo]
    shell: /bin/bash
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    ssh_authorized_keys: ["{key}"]
ssh_pwauth: false
disable_root: true
write_files:
  - path: /root/reyoz-bootstrap.sh
    permissions: "0700"
    encoding: b64
    content: {boot}
runcmd:
  - [bash, -c, "REYOZ_DATA_DISK=0 /root/reyoz-bootstrap.sh > /var/log/reyoz-bootstrap.log 2>&1"]
""")
PY
)
  BODY=$(USER_DATA="$USER_DATA" python3 - "$NAME" "$TYPE" "$LOCATION" "$KEY_ID" "$FW_ID" "$IP_ID" <<'PY'
import json, os, sys
n, t, loc, key, fw, ip = sys.argv[1:]
print(json.dumps({"name": n, "server_type": t, "image": "ubuntu-24.04", "location": loc, "ssh_keys": [int(key)],
                  "firewalls": [{"firewall": int(fw)}], "labels": {"app": "reyoz"},
                  "public_net": {"enable_ipv4": True, "ipv4": int(ip), "enable_ipv6": True},
                  "user_data": os.environ["USER_DATA"]}))
PY
)
  SERVER_ID=$(api POST /servers "$BODY" | jq_ "d['server']['id']")
fi
echo "  ✓ server $SERVER_ID"
if [ "$BACKUPS" = 1 ]; then
  [ "$(api GET "/servers/$SERVER_ID" | jq_ "bool(d['server']['backup_window'])")" = True ] \
    || api POST "/servers/$SERVER_ID/actions/enable_backup" >/dev/null
  echo "  ✓ daily backups on (7 kept)"
fi
echo ""
echo "Done. The server prepares itself for about 5 minutes. Then:"
echo "  1. DNS: an A record for the test name -> $IP (DNS only)"
echo "  2. SSH_KEY=~/.ssh/reyoz-hetzner SITE_NAMES=\"test.reyoz.com\" deploy/aws/deploy.sh ubuntu@$IP"
