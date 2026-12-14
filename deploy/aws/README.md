# Moving Reyoz from Render to AWS

> **Production moved to Hetzner on 2 Dec 2026** (the AWS account was put on hold): see
> [../hetzner/README.md](../hetzner/README.md). This folder's compose file, `bootstrap.sh`, `deploy.sh` and
> `server-deploy.sh` are still what runs there; the AWS-only parts below are kept for reference.

Plan and runbook. One EC2 server runs the whole product (app, database, local AI model, voice) with plain Docker
Compose, so nothing ties it to AWS: the same files run on any Linux server.

## What moves where

| Part | Today | On AWS |
|---|---|---|
| App (website, dashboard, chat) | Render web service (Oregon), web only: no voice, no AI model | EC2 server, Docker container `app` |
| Voice (browser calls, phone calls) | not running | same server: speech-to-text, text-to-speech in `app`, the AI model in `llm` |
| Database | MongoDB Atlas | MongoDB 7 in Docker on the same server, on its own encrypted disk |
| HTTPS | Render | Caddy in Docker, Let's Encrypt certificates, renewed automatically |
| Files (uploads, cloned voices, backups) | Render's disk (wiped on every restart) | the data disk, `/srv/reyoz/data` |
| Images in emails | Cloudflare R2 (`media.reyoz.com`) | unchanged, or Amazon S3: switch any time in Platform admin → File storage |
| Backups | none | daily snapshots of the disks (7 days) + Platform admin → Backups (download a copy) |
| DNS, email forwarding (hello@…), inbound mail worker | Cloudflare | unchanged: only the `reyoz.com` and `www` records change (see DNS) |
| Sending email | Brevo | unchanged (Amazon SES later, see Decisions) |
| Payments, Twilio, Google sign-in | point at `https://reyoz.com` | unchanged: the address stays the same |

Files: [docker-compose.yml](docker-compose.yml) (the stack), [Caddyfile](Caddyfile), [../../Dockerfile](../../Dockerfile)
(the app image), [bootstrap.sh](bootstrap.sh) (prepares a new server), [provision.sh](provision.sh) (creates the
AWS resources; dry run by default), [deploy.sh](deploy.sh) (copies the code and settings, starts the stack).

## Decisions

1. **Region.** Recommended: `us-east-1` (N. Virginia). It's the cheapest, and it's next to Twilio's US1 region, which
   carries every call's audio, so calls have the least delay. Mostly UK customers, or a need to keep UK data in the
   UK: `eu-west-2` (London), about 15% dearer. Set `REGION=` for provision.sh.
2. **Server size: `t4g.xlarge`** (4 Graviton cores, 16 GB, ARM like the Mac dry run). Burstable: it saves CPU credits
   while idle and spends them on calls, in "unlimited" mode so it never slows to a crawl (sustained use above the
   baseline costs a few cents an hour extra). The dry run used about 3.5 GB of memory. It needs 4 vCPUs, within the
   account's current limit of 5. Faster later, same disk and Elastic IP (stop, change type, start): `c8g.xlarge` (4
   Graviton4 cores), `c7g.2xlarge` or `c8g.2xlarge` (8 cores). Intel/AMD types such as `c5a.2xlarge` need a new
   server (another processor architecture), with the data disk moved across.
3. **DNS stays at Cloudflare.** Moving the domain itself to Route 53 would break three things that need Cloudflare
   DNS: email forwarding to Gmail, the inbound-mail worker, and `media.reyoz.com` on R2. Only two records change.
   If you still want Route 53 later: first move email (Amazon SES receiving or Google Workspace) and images (S3 +
   CloudFront), then create the Route 53 zone, copy every record, and change the nameservers at the registrar.
4. **Email sending stays on Brevo** for the move. Amazon SES needs the domain verified and production access
   approved (often a day or more); switch later by setting `SMTP_URL` to SES's SMTP address.

## Costs (approximate, on-demand, us-east-1; check the AWS pricing calculator)

| Item | t4g.xlarge |
|---|---|
| Server, 24/7 | about $98 |
| Disks: 20 GB root + 20 GB data, gp3 | about $3 (grow the data disk any time) |
| Snapshots (7 days, incremental) | about $1 |
| Public IPv4 address (Elastic IP) | about $4 |
| Data out (first 100 GB free) | usually $0–5 |
| **Total per month** | **about $107** (the account's $120 of AWS credits covers about the first month) |

A 1-year Compute Savings Plan takes about 30% off the server once usage is steady. Not used, to keep costs down: load
balancers, NAT gateways, managed databases. Set a budget alert (step 1) so a surprise shows up in your inbox.

Render and Atlas stop costing anything once they're switched off (step 8).

## Runbook

### 1. Before you start (once, about 10 minutes, in the AWS console)
1. **Budget alert:** Billing and Cost Management → Budgets → Create budget → "Monthly cost budget" → $150 → your
   email. You get an email at 85% and 100%.
2. **Permissions for the deploy user:** IAM → Policies → Create policy → JSON → paste
   [iam-policy.json](iam-policy.json) → name it `reyoz-deploy`. It allows EC2, disks, the address, the firewall and
   snapshots (in us-east-1 and eu-west-2 only), reading the Ubuntu image id and the vCPU quota, and the one IAM role
   the snapshot schedule needs. Nothing else.
3. **The user:** IAM → Users → Create user `reyoz-deploy`, no console access → Attach policies directly →
   `reyoz-deploy` → Create.
4. **Its access key:** the user → Security credentials → Create access key → "Command Line Interface (CLI)" → copy
   the two values. Then on your Mac (don't paste the secret into chats or files):
   ```bash
   aws configure --profile reyoz        # paste the key ID and secret; region us-east-1; output json
   ```
   After the move, deactivate this key (the user → Security credentials) until the next infrastructure change.
- **If the account is in an AWS Organization** (`aws organizations describe-organization --profile reyoz` answers
  instead of failing), its service control policies apply on top of IAM and can't be overridden from the account.
  In the management account → AWS Organizations → Policies → Service control policies, make sure nothing attached to
  this account (directly, or through its OU or the Root) denies `ec2:*`, `ssm:GetParameter` or `dlm:*`; keep the
  default `FullAWSAccess` attached. On 29 Nov 2026 the dry run found `p-twxbr7k1` denying all of EC2 for account
  270565140850 (organization `o-g0eggydelq`, managed by account 301797307205).
- SSH key for the server: `~/.ssh/reyoz-aws` (made on 29 Nov 2026; provision.sh and deploy.sh use it).
- `deploy/aws/app.env` on your Mac: every environment variable from Render (Render → reyoz-app → Environment), with
  **the same `SESSION_SECRET`**. Encrypted settings saved in the admin (the Twilio token, storage keys) only open
  with it, and logins stay valid. Not committed to git. The compose file sets `MONGO_URI`, `LLM_URL` and `DATA_DIR`
  itself, so Render's values for those are ignored. Change `VOICE_WARM` to `1` (or remove it) and `DEMO_ENABLED` to
  `1` if you want the live demo on the home page. While our own assistant (`SITE_AGENT_KEY`) is set up, it's in the
  home page's corner instead of the demo.

### 2. Dry run, then create the AWS resources (10 minutes)
```bash
deploy/aws/provision.sh              # dry run: login, vCPU quota, instance type, image, every permission. Free.
DRY_RUN=0 deploy/aws/provision.sh    # creates the server, data disk, Elastic IP, firewall, daily snapshots
```
The dry run reports the account's vCPU quota: t4g.xlarge needs 4 (the account allows 5; 16 was requested on
29 Nov 2026 for later growth). The server
prepares itself (Docker, disks, about 1.5 GB of model files) for about 10 minutes.

### 3. Test address first
In Cloudflare DNS add `aws.reyoz.com` → A → the Elastic IP, **DNS only** (grey cloud). In `deploy/aws/app.env` set
`PUBLIC_URL=https://aws.reyoz.com` and `MAIL_WORKER=off` for now: the test server gets a copy of the real data,
including emails still waiting to go out, and Render is still sending those. Then:
```bash
SITE_NAMES="aws.reyoz.com" deploy/aws/deploy.sh ubuntu@<elastic-ip>
```
Open https://aws.reyoz.com and log in with the platform admin from `app.env`.

### 4. Copy the data and test everything there
- On Render (after this code is deployed there): Platform admin → Backups → Make a backup → Download.
- On aws.reyoz.com: Platform admin → Backups → Upload a backup → Restore. Then restart the app:
  `ssh ubuntu@<ip> 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env restart app'`
- **Speech speed, go/no-go for calls.** Live answers that aren't pre-recorded are spoken by the TTS model on the CPU:
  ```bash
  ssh ubuntu@<ip> 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env exec -T app python -c "
  import time; from app.services.voice import tts, stt
  tts.synthesize(\"Warm up.\", \"bf_emma\")
  t=time.time(); w=tts.synthesize(\"Thanks for calling. We can repair your roof on Tuesday.\", \"bf_emma\"); a=time.time()-t
  t=time.time(); stt.transcribe(w, \"audio/wav\"); print(f\"TTS {a:.2f}s STT {time.time()-t:.2f}s\")"'
  ```
  The sentence lasts about 4 seconds. Under about 1.5 s for TTS feels natural; over 3 s, move up to `c8g.xlarge` or
  `c8g.2xlarge` (stop, change type, start, measure again) before relying on calls. For comparison, the dry run measured
  0.94 s natively on your Mac and 4.6 s in Docker on the Mac (a Linux VM); this check gives the server's real number.
- Test: log in as a business owner, website chat, **a browser call**, a transfer to a person (Platform admin → Phone
  calls: give a spare Twilio number to a test business; it's pointed at aws.reyoz.com while you test), email
  sending, File storage → Test, System checklist.

### 5. Switch over (about 15 minutes; the site is unavailable for a few of them)
1. An hour before: in Cloudflare, set the TTL of the `reyoz.com` and `www` records to 1 minute.
2. In `deploy/aws/app.env` set `PUBLIC_URL=https://reyoz.com` and remove `MAIL_WORKER=off`.
3. Render: Platform admin → Backups → Make a backup → Download. Then **suspend the Render service** (Render →
   Settings → Suspend), so nobody writes to the old database during the switch.
4. AWS: upload that backup and Restore (step 4).
5. Cloudflare DNS (both **DNS only**, grey cloud):
   - `reyoz.com`: delete the two A records `216.24.57.16` and `216.24.57.18`; add `A` → the Elastic IP.
   - `www`: change the CNAME `reyoz-app.onrender.com` to `reyoz.com`.
   - Leave `media` (R2), the MX records and the TXT records (SPF, DKIM, DMARC) as they are.
6. `SITE_NAMES="reyoz.com, www.reyoz.com, aws.reyoz.com"` in `/srv/reyoz/compose.env` on the server, then
   `deploy/aws/deploy.sh ubuntu@<ip>`. Caddy gets the certificates within a minute of the DNS change.
7. Platform admin → Phone calls: **Save each business's number again**, so Twilio sends its calls to reyoz.com (they
   were pointed at aws.reyoz.com while testing). Numbers kept for your own use (the Linphone line) aren't touched.

### 6. Check (10 minutes)
https://reyoz.com loads with a valid certificate; log in; a business's chat answers; a browser call works; a phone
call to an assigned number reaches the assistant; a payment provider webhook arrives (Platform admin → Audit log or
the provider's dashboard); a sign-up email arrives; System checklist is green or only recommendations.

### 7. If something is wrong: roll back (5 minutes)
Cloudflare: put the two Render A records back (`216.24.57.16`, `216.24.57.18`) and the `www` CNAME
(`reyoz-app.onrender.com`), then resume the Render service. Render still has its database (Atlas) as it was at step
5.3. Anything written on AWS in between is in the AWS database: make a backup there before rolling back.

### 8. A week later
Download a last backup from Render, then delete the Render service and the Atlas cluster, and remove `aws.reyoz.com`
from DNS if you no longer need it.

## Dry run (29 Nov 2026)

- **AWS side** (`provision.sh`, dry run): stopped at step 1. The AWS CLI on the Mac has an invalid key
  (`InvalidClientTokenId`), so permissions, quota and instance type are still to be checked. Run it again after
  `aws configure`.
- **The stack** (this compose file, on the Mac in Docker, ARM like the t4g server): all four containers healthy. HTTPS
  through Caddy, HTTP → HTTPS redirect, the AI model answering the app, the platform admin created from app.env.
- **Data migration rehearsal:** a backup of the local database (31 collections, 174 records, 8 cloned-voice files)
  uploaded and restored; record counts match; after the restart the admin logs in again; a restored business's
  chat answered in 0.6 s.
- **Speech in the container:** Kokoro TTS → Parakeet STT round trip transcribed the sentence exactly. Speed: see step 4.
- **Found and fixed:** MongoDB claimed half the machine's memory for its cache by default, now capped at 1 GB
  (`MONGO_CACHE_GB`). On a Mac only, MongoDB can't keep its files in a folder shared from macOS; dry runs there use a
  Docker volume for the database. A Linux server's disk is fine.

## On AWS (29 Nov 2026, t4g.xlarge, us-east-1)

Server `i-025657a279a243d65`, Elastic IP **98.87.31.64**, firewall `sg-0540c8e5d751182a2`, daily snapshots on. The stack
runs under `aws.reyoz.com` (temporary settings, email sending off). Measured on the server, warm:

| | |
|---|---|
| Speech-to-text, a 4-second sentence | 0.36–0.42 s, transcribed exactly |
| Text-to-speech, the same sentence | 2.1–2.5 s |
| AI model (Qwen3 1.7B, 4 threads) | writes about 24 tokens/s; a short answer in 1.3–2.1 s (12.8 tokens/s with 2 threads) |
| Memory | 4.0 GB of 15.7 GB |

What a caller hears: pre-recorded answers start about 1–1.3 s after they stop talking. New AI answers take about
3.5–5 s to start (the "one moment" line plays at 1.5 s). Fine for the first customers; `c8g.xlarge` (Graviton4) should
roughly halve the AI and speech times when calls matter more (stop, change type, start).

### Switched over (29 Nov 2026, about 09:41 UTC)
`reyoz.com` → A `98.87.31.64` (DNS only); Render suspended; the final copy from Atlas (34 collections, 849 records)
restored on AWS; the Twilio token opened with Render's `SESSION_SECRET`. Checked after: HTTPS certificates, admin
login, the 6 businesses, email (Brevo, mail worker), payments (Kelviq, Paddle and Polar ready), Twilio, webhooks
rejecting unsigned requests. Then: `www` CNAME → `reyoz.com` (redirects to reyoz.com, own certificate), `aws.reyoz.com`
removed from DNS and the server (`SITE_NAMES=reyoz.com, www.reyoz.com`). Still to do: a week later delete the Render
service and the Atlas cluster (rollback until then: the `reyoz.com` CNAME back to `reyoz-app.onrender.com`,
resume Render); rotate the keys that were pasted into chat; fix `R2_BUCKET` (it holds a token, not the bucket
name) in Platform admin → File storage.

## Running it

- **Deploy (the normal way): GitHub → Actions → deploy → Run workflow.** Leave `ref` blank for the latest `main`,
  say why, type `deploy production`. Only the users in the `DEPLOYERS` repository variable can (default `AsjidAle`;
  Settings → Secrets and variables → Actions → Variables to add someone), only from `main`, and never on a schedule
  or a push. It runs the CI checks first, then uploads the commit to `s3://reyoz-deploy-301797307205` and AWS
  Systems Manager runs [server-deploy.sh](server-deploy.sh) on the server: switch, rebuild, wait for the app to be
  healthy, or go back to the previous release by itself. The run's summary says what went live.
- **Roll back:** run the same workflow with `ref` set to an earlier commit on `main` (the last 5 releases are
  still unpacked on the server; older ones download again). `/srv/reyoz/releases/history` lists every deploy.
- **Checks before pushing:** `scripts/check.sh` on your machine (about 15 seconds): compiles, the app starts, scripts
  parse, the compose file, and the test suites. GitHub doesn't run them on pushes (to save Actions minutes); the
  same checks, [.github/workflows/ci.yml](../../.github/workflows/ci.yml), run there only by hand and as the first
  step of every deploy. They never deploy anything.
- **Optional extra gate:** GitHub → Settings → Environments → `production` → Required reviewers → yourself: each
  deploy then waits for your approval in GitHub before it touches AWS.
- **The AWS side of deploys** (made once by [setup-github-deploy.sh](setup-github-deploy.sh), safe to rerun): the
  server's `reyoz-server` role (Systems Manager only), the release bucket, GitHub's OIDC provider, and the
  `reyoz-github-deploy` role, which only this repository's `production` environment can use, only to upload
  releases and run commands on this server. No AWS keys are stored in GitHub.
- **Emergency deploy from your Mac** (GitHub down): `deploy/aws/deploy.sh ubuntu@<ip>` copies your working copy
  as it is, rebuilds and restarts. The next GitHub deploy takes over again.
- **Platform admin two-step login:** the platform admin needs a code from an authenticator app on every new login
  (set up on the first login after 29 Nov 2026: an emailed code plus the app's code). Lost phone, or a new
  `SESSION_SECRET`: on the server `cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env
  exec app python -m app.utils.twofa reset you@example.com`, then log in and set it up again. Emergency only:
  `PLATFORM_ADMIN_2FA=0` in `/srv/reyoz/app.env` and a deploy switches the requirement off.
- **Locked out by wrong passwords:** 10 wrong passwords lock an account for 15 minutes (30 from one address lock
  that address). "Forgot your password?" lifts an account's lock.
- **SSH stops working:** your public IP changed (SSH is only open to the IP the server was created from). Allow the
  new one: `aws ec2 authorize-security-group-ingress --profile reyoz --group-id sg-0540c8e5d751182a2 --protocol tcp
  --port 22 --cidr "$(curl -s https://checkip.amazonaws.com)/32"`, and remove the old rule in EC2 → Security groups.
- **Logs:** `ssh ubuntu@<ip> 'cd /srv/reyoz/app/deploy/aws && docker compose --env-file /srv/reyoz/compose.env logs -f app'`
- **Backups:** daily disk snapshots (EC2 → Snapshots, 7 days) plus Platform admin → Backups. Download one now and
  then and keep it off AWS.
- **Bigger server:** EC2 → stop → Change instance type → start. The Elastic IP and the data disk stay.
- **Replace the server:** a new instance with the data disk attached (it's kept when the old one is deleted), run
  bootstrap.sh, then deploy.sh. Or restore a snapshot onto a new disk.
- **Leave AWS:** the same compose file runs on any Linux server with Docker: copy `/srv/reyoz` across, or restore a
  backup there, and point DNS at it.
