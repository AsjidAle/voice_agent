#!/usr/bin/env bash
# The nightly backup on the server (as root; safe to run again): cron runs app/services/daily_backup.py inside the
# app container at 02:30 UTC, which makes a full backup, keeps the last 7 and emails an encrypted copy to
# BACKUP_EMAIL. Its output goes to /var/log/reyoz-backup.log (rotated weekly, 8 kept).
#   sudo bash setup-backups.sh
# Needs in /srv/reyoz/app.env: BACKUP_EMAIL and BACKUP_PASSPHRASE (then recreate the app container so it sees them).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
cat > /etc/cron.d/reyoz-backup <<'EOF'
# Reyoz: nightly backup, kept on the server and emailed encrypted (deploy/hetzner/setup-backups.sh)
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
30 2 * * * root cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env exec -T app python -m app.services.daily_backup >> /var/log/reyoz-backup.log 2>&1
EOF
chmod 0644 /etc/cron.d/reyoz-backup
cat > /etc/logrotate.d/reyoz-backup <<'EOF'
/var/log/reyoz-backup.log {
    weekly
    rotate 8
    compress
    missingok
    notifempty
}
EOF
touch /var/log/reyoz-backup.log && chmod 0640 /var/log/reyoz-backup.log
systemctl is-active --quiet cron || systemctl enable --now cron
echo "Nightly backup at 02:30 UTC: /etc/cron.d/reyoz-backup, log /var/log/reyoz-backup.log"
