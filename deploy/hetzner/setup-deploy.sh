#!/usr/bin/env bash
# One-time setup of deploys from GitHub on the server (as root; safe to run again). Run from the folder holding this
# script, deploy-gate.sh and release.sh:
#   sudo DEPLOY_PUBKEY="ssh-ed25519 AAAA... reyoz-gh-deploy" bash setup-deploy.sh
#
# Makes:
#  - the `deploy` user: no password, no sudo except /usr/local/sbin/reyoz-release, and an SSH key that can only run
#    reyoz-deploy-gate ("deploy <sha> <user>"), only from the Tailscale network (100.64.0.0/10), no shell or forwarding;
#    its authorized key lives in /etc/ssh/authorized_keys/deploy (root's), so it can't be changed through that login
#  - /root/.ssh/github-read: a key for reading the repository (add its public half to GitHub as a read-only deploy key)
#    and GitHub's published SSH host key, so the server only fetches from the real github.com
#  - sshd: no root login, no passwords, only the `ubuntu` and `deploy` users
#  - Tailscale (installed, not logged in: `sudo tailscale up --advertise-tags=tag:reyoz-server` prints a login link)
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
: "${DEPLOY_PUBKEY:?set DEPLOY_PUBKEY to the public key GitHub Actions logs in with}"
[[ "$DEPLOY_PUBKEY" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ [A-Za-z0-9._@-]+)?$ ]] || { echo "DEPLOY_PUBKEY isn't one ed25519 public key"; exit 1; }

# 1. the scripts
install -o root -g root -m 0755 deploy-gate.sh /usr/local/sbin/reyoz-deploy-gate
install -o root -g root -m 0755 release.sh /usr/local/sbin/reyoz-release

# 2. the deploy user and what it may run as root
id deploy >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/reyoz-deploy --shell /bin/sh deploy
passwd -l deploy >/dev/null
printf 'deploy ALL=(root) NOPASSWD: /usr/local/sbin/reyoz-release\n' > /etc/sudoers.d/reyoz-deploy
chmod 0440 /etc/sudoers.d/reyoz-deploy
visudo -cf /etc/sudoers.d/reyoz-deploy >/dev/null

# 3. its key: one command only, root-owned file
install -d -o root -g root -m 0755 /etc/ssh/authorized_keys
printf 'restrict,command="/usr/local/sbin/reyoz-deploy-gate",from="100.64.0.0/10" %s\n' "$DEPLOY_PUBKEY" > /etc/ssh/authorized_keys/deploy
chmod 0644 /etc/ssh/authorized_keys/deploy

# 4. reading the repository from GitHub
install -d -o root -g root -m 0700 /root/.ssh
[ -f /root/.ssh/github-read ] || ssh-keygen -q -t ed25519 -N '' -C reyoz-server-read -f /root/.ssh/github-read
echo "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl" > /root/.ssh/known_hosts_github

# 5. sshd
cat > /etc/ssh/sshd_config.d/10-reyoz.conf <<'EOF'
# Reyoz (deploy/hetzner/setup-deploy.sh)
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowUsers ubuntu deploy
Match User deploy
    AuthorizedKeysFile /etc/ssh/authorized_keys/%u
    AllowTcpForwarding no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTTY no
    PermitTunnel no
EOF
sshd -t
systemctl reload ssh

# 6. Tailscale
command -v tailscale >/dev/null || curl -fsSL https://tailscale.com/install.sh | sh

echo "Done. Next:"
echo " 1. GitHub > the repository > Settings > Deploy keys > Add deploy key, read-only (NOT 'Allow write access'):"
echo "    $(cat /root/.ssh/github-read.pub)"
echo " 2. sudo tailscale up --advertise-tags=tag:reyoz-server   (open the link it prints, as the tailnet admin)"
