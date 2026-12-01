# Reyoz on Hetzner

Live since 2 Dec 2026. One ARM server runs the whole product with the same Docker stack as `deploy/aws` (app,
MongoDB, the AI model, voice, Caddy for HTTPS): the compose file, `bootstrap.sh`, `deploy.sh` and `server-deploy.sh`
are shared, only creating the server differs ([provision.sh](provision.sh)).

| | |
|---|---|
| Server | `reyoz`, CAX31 (8 ARM cores, 16 GB, 160 GB disk), Helsinki (`hel1`), about €25.50 a month |
| Address | `5.222.57.77` (a fixed IPv4 that's kept if the server is replaced) |
| Firewall | `reyoz-web` (id 12223191): 80/443 open; SSH (22) only from the owner's IP, and from GitHub for the length of a deploy |
| Data | on the server's own disk, `/srv/reyoz` (database in `/srv/reyoz/mongo`). Hetzner backups are off: database backups are set up separately. |
| DNS (Cloudflare, DNS only) | `reyoz.com` A `5.222.57.77`, `www` CNAME `reyoz.com` |
| Fallback | Render (suspended) + Atlas: resume Render, point both records at `reyoz-app.onrender.com` |

## Deploy (the normal way): GitHub → Actions → deploy → Run workflow
Leave `ref` blank for the latest `main`, say why, type `deploy production`. The CI checks run first. The job opens
SSH in the firewall for its own address, copies the release, and [../aws/server-deploy.sh](../aws/server-deploy.sh)
switches to it; if the app isn't healthy within 5 minutes it goes back to the release before. SSH is closed again at
the end, whatever happened. **Roll back:** the same workflow with `ref` set to an earlier commit on `main`.

### One-time setup of the workflow
1. **The deploy key on the server** (from the Mac, once):
   ```bash
   ssh-keygen -t ed25519 -N '' -C reyoz-github-deploy -f ~/.ssh/reyoz-github-deploy
   ssh-copy-id -i ~/.ssh/reyoz-github-deploy.pub -o IdentitiesOnly=yes -o IdentityFile=~/.ssh/reyoz-hetzner ubuntu@5.222.57.77
   ```
2. **GitHub → Settings → Environments → `production` → Environment secrets:**
   - `DEPLOY_SSH_KEY`: the private key (`pbcopy < ~/.ssh/reyoz-github-deploy`, then paste)
   - `HCLOUD_TOKEN`: a new Hetzner API token (Console → project → Security → API tokens → Read & Write), made for
     GitHub only, so it can be deleted on its own
3. Optional: Environments → `production` → Required reviewers → yourself, so each deploy waits for your approval.

If the server is ever replaced, update `SERVER` and `SERVER_HOST_KEY` (`ssh-keyscan -t ed25519 <address>`) at the top of
[../../.github/workflows/deploy.yml](../../.github/workflows/deploy.yml).

## From the Mac
- **Emergency deploy** (GitHub down): `SSH_KEY=~/.ssh/reyoz-hetzner deploy/aws/deploy.sh ubuntu@5.222.57.77` copies the
  working copy as it is. The next GitHub deploy takes over again.
- **Logs:** `ssh -i ~/.ssh/reyoz-hetzner ubuntu@5.222.57.77 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env logs -f app'`
- **SSH stops working:** your IP changed. Hetzner Console → Firewalls → `reyoz-web` → edit the port 22 rule's source to
  your new IP (`curl https://checkip.amazonaws.com`).
- **A new server** (another location, after a failure): `HCLOUD_TOKEN=... DRY_RUN=0 LOCATION=fsn1 deploy/hetzner/provision.sh`,
  then `deploy.sh`, then restore a database backup (Platform admin → Backups) and point DNS at the new address. ARM
  servers sell out per location: `provision.sh` reports "error during placement" when there's no capacity; try another.
