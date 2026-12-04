# Reyoz on Hetzner

Live since 2 Dec 2026. One ARM server runs the whole product with the same Docker stack as `deploy/aws` (app,
MongoDB, the AI model, voice, Caddy for HTTPS): the compose file, `bootstrap.sh`, `deploy.sh` and `server-deploy.sh`
are shared, only creating the server differs ([provision.sh](provision.sh)).

| | |
|---|---|
| Server | `reyoz`, CAX31 (8 ARM cores, 16 GB, 160 GB disk), Helsinki (`hel1`), about €25.50 a month |
| Address | `5.222.57.77` (a fixed IPv4 that's kept if the server is replaced) |
| Firewall | `reyoz-web` (id 12223191): 80/443 open; SSH (22) only from the owner's IP. Deploys come over Tailscale. |
| Data | on the server's own disk, `/srv/reyoz` (database in `/srv/reyoz/mongo`). Hetzner backups are off: database backups are set up separately. |
| DNS (Cloudflare, DNS only) | `reyoz.com` A `5.222.57.77`, `www` CNAME `reyoz.com` |
| Fallback | Render (suspended) + Atlas: resume Render, point both records at `reyoz-app.onrender.com` |

## Deploy (the normal way): GitHub → Actions → deploy → Run workflow
Leave `ref` blank for the latest `main`, say why, type `deploy production`. Only the quick checks run on GitHub (to save
Actions minutes; the test suites don't): run `scripts/check.sh` before pushing ([docs/before-you-push.md](../../docs/before-you-push.md)). The job
joins the private Tailscale network for that run only and asks the server to deploy the commit. **Roll back:** the same
workflow with `ref` set to an earlier commit on `main`.

How it's locked down:
- **No cloud keys in GitHub.** GitHub proves the repository and the `production` environment to Tailscale (OIDC); the
  Tailscale policy lets those runs (`tag:ci`) reach only the server's port 22.
- **SSH isn't open to the internet for deploys.** The firewall allows 22 from the owner's IP only; deploys come over
  Tailscale.
- **The deploy login can do one thing.** User `deploy`: its key (`/etc/ssh/authorized_keys/deploy`, root's) is
  `restrict,command=reyoz-deploy-gate,from=100.64.0.0/10`, so it works only from Tailscale, has no shell, no
  forwarding, and accepts only `deploy <commit sha> <github user>` ([deploy-gate.sh](deploy-gate.sh)). Its only sudo
  is `/usr/local/sbin/reyoz-release` ([release.sh](release.sh)).
- **The code comes from GitHub, not from the caller.** The server fetches `main` with its own read-only deploy key
  (GitHub's published host key pinned), refuses a commit that isn't on `main`, unpacks it, and
  [../aws/server-deploy.sh](../aws/server-deploy.sh) switches, going back to the release before if the app isn't
  healthy. A leaked deploy key can at most redeploy a commit that's already on `main`.
- sshd: no root login, no passwords, only the users `ubuntu` and `deploy`.

### One-time setup (done 2 Dec 2026 on the server: [setup-deploy.sh](setup-deploy.sh))
1. **Server:** `sudo DEPLOY_PUBKEY="$(cat ~/.ssh/reyoz-gh-deploy.pub)" bash setup-deploy.sh` (from a copy of this
   folder on the server). It prints the server's read-only GitHub key.
2. **GitHub → Settings → Deploy keys → Add deploy key**: that key, **without** "Allow write access".
3. **Tailscale admin → Access controls**: tags `tag:ci` and `tag:reyoz-server`, and a rule letting `tag:ci` reach
   only `tag:reyoz-server:22`.
4. **Server:** `sudo tailscale up --advertise-tags=tag:reyoz-server`, open the link. Put its address
   (`tailscale ip -4`) in `SERVER` at the top of [../../.github/workflows/deploy.yml](../../.github/workflows/deploy.yml).
5. **Tailscale admin → Settings → Trust credentials → OpenID Connect, GitHub**: subject
   `repo:AsjidAle/voice_agent:environment:production`, scope `auth_keys` (write), tag `tag:ci`.
6. **GitHub → Settings → Environments → `production`:** variables `TS_CLIENT_ID` and `TS_AUDIENCE` (from step 5),
   secret `DEPLOY_SSH_KEY` (`pbcopy < ~/.ssh/reyoz-gh-deploy`). No Hetzner or Tailscale secret.

If the server is ever replaced, update `SERVER` and `SERVER_HOST_KEY` (`ssh-keyscan -t ed25519 <address>`) in the
workflow, and run setup-deploy.sh and steps 2 and 4 again.

## From the Mac
- **Emergency deploy** (GitHub down): `SSH_KEY=~/.ssh/reyoz-hetzner deploy/aws/deploy.sh ubuntu@5.222.57.77` copies the
  working copy as it is. The next GitHub deploy takes over again.
- **Logs:** `ssh -i ~/.ssh/reyoz-hetzner ubuntu@5.222.57.77 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env logs -f app'`
- **SSH stops working:** your IP changed. Hetzner Console → Firewalls → `reyoz-web` → edit the port 22 rule's source to
  your new IP (`curl https://checkip.amazonaws.com`).
- **A new server** (another location, after a failure): `HCLOUD_TOKEN=... DRY_RUN=0 LOCATION=fsn1 deploy/hetzner/provision.sh`,
  then `deploy.sh`, then restore a database backup (Platform admin → Backups) and point DNS at the new address. ARM
  servers sell out per location: `provision.sh` reports "error during placement" when there's no capacity; try another.
