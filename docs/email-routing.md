# Domain Email Routing Architecture (reyoz.com)

This document defines the email routing rules, purposes, and application integration for the `reyoz.com` domain.

## 1. Configured Routing Rules

| Email Address | Role / Purpose | Application Integration |
| :--- | :--- | :--- |
| **`support@reyoz.com`** | Customer support, privacy and data requests | `config.SUPPORT_EMAIL` and `config.PRIVACY_EMAIL`<br>• Landing page footer "Contact"<br>• All `/legal/*` pages, incl. privacy and data deletion requests<br>• Reply-To on every email the app sends |
| **`billing@reyoz.com`** | Billing, payments, cancellation & refunds | `config.BILLING_EMAIL`<br>• `/legal/refunds` and `/legal/cancellation-refunds`<br>• Dashboard billing messages<br>• Billing contact in the search-engine data |
| **`noreply@reyoz.com`** | Outgoing system transactional sender | `config.SMTP_FROM`<br>• Sign-up verification codes<br>• Password reset links<br>• Automated team invite notifications |
| **`asjid@reyoz.com`** | Account owner & platform administrator | `PLATFORM_ADMIN_EMAIL`<br>• Google Cloud OAuth developer email<br>• Paddle / Polar merchant owner account<br>• Platform administrator login |
| **`hello@reyoz.com`** | Sales and pre-sales questions | `config.HELLO_EMAIL`<br>• Landing "Talk to us", Enterprise plan buttons, FAQ "Or email"<br>• Dashboard Plan & billing: Enterprise "Talk to us" |
| **`info@reyoz.com`** | Official company contact | `config.INFO_EMAIL`<br>• Legal notices in the Terms<br>• Company email in the site's search-engine data (schema.org) |
| **`Catch-all`** | Catch-all inbox protection | Catches mail to any other `@reyoz.com` address (e.g. an old `privacy@` link) so nothing is lost. The app itself only uses the addresses above |

---

## 2. Environment Variables Configuration

In `.env` and on **Render → reyoz-app → Environment**. The values on Render override the code's defaults, so an old value there
(e.g. a personal Gmail in `SUPPORT_EMAIL`) keeps showing on the live site until it's changed:

```bash
# Brand & Domain Email Suite
BRAND_NAME=Reyoz
BRAND_URL=https://reyoz.com
SUPPORT_EMAIL=support@reyoz.com
BILLING_EMAIL=billing@reyoz.com
INFO_EMAIL=info@reyoz.com
HELLO_EMAIL=hello@reyoz.com
PRIVACY_EMAIL=support@reyoz.com
SMTP_FROM=noreply@reyoz.com

# Platform Admin
PLATFORM_ADMIN_EMAIL=asjid@reyoz.com
```

---

## 3. Outgoing Email Transport (SMTP / Brevo)

When outgoing email delivery is activated:
- **Transactional Sender (`From`)**: `Reyoz <noreply@reyoz.com>`
- **Customer Reply Target (`Reply-To`)**: `support@reyoz.com`
- **Supported Providers**:
  - Brevo HTTPS API via `BREVO_API_KEY` (recommended for cloud hosts)
  - Custom SMTP via `SMTP_URL=smtp://user:pass@host:587`

---

## Sending: Brevo and Resend

Receiving (above) is Cloudflare Email Routing, which can't send. Sending uses two services, each with its own
free allowance, chosen by the kind of email (`app/notify.py`):

| Kind | Examples | Sent from | Tried first | If that fails |
| :--- | :--- | :--- | :--- | :--- |
| `account` | sign-up codes, password resets, discount offers to owners | `noreply@reyoz.com` (`SMTP_FROM`) | Brevo | Resend |
| `alert` | new leads, call messages, voicemails, hand-overs, bookings | `notify@reyoz.com` (`RESEND_FROM`) | Resend | Brevo |

Replies to either go to `SUPPORT_EMAIL`. Each sent email records the service in the `outbox` collection (`via`).

Free allowances: Brevo 300/day (shared with anything else sent through Brevo, such as Gmail "Send mail as"
hello@reyoz.com); Resend 100/day and 3,000/month. Both are per account, not per address.
Domain reputation is per domain, and both services send as `reyoz.com`, so they share one reputation: keep
bounces and spam complaints low on both.

```bash
RESEND_API_KEY=re_...                      # Resend → API Keys, "Sending access" for reyoz.com only
RESEND_FROM=notify@reyoz.com
```

Without `RESEND_API_KEY`, everything goes through Brevo as before.

---

## Platform admin › Email (campaigns, one-off emails, templates, inbox)

`/platform/#/email`, for platform admins only. Code: `app/mailer.py`, `app/api/mail.py`.

| Tab | What it does |
| :--- | :--- |
| Campaigns | Send a template to contacts with chosen tags, through Brevo or Resend, at most N a day (warm-up). Pause, resume, cancel; see sent, delivered, opened, clicked, replied, bounced and spam reports. |
| Send email | A one-off email to up to 50 addresses: write it there or use a template. |
| Templates | Design emails from blocks (heading, text, image, button, video, divider, space) or paste your own HTML. Live preview on desktop and phone, test sends. `{{first_name\|there}}`, `{{name}}`, `{{business}}`, `{{email}}` personalise it. |
| Contacts | Add or import (CSV: email, name, business, tags). Unsubscribed, bounced and spam-reporting addresses are never emailed again, even if imported again. |
| Sent | Every campaign and one-off email with its status and events, plus the app's own emails (codes hidden). "Send again" on any of them. |
| Inbox | A copy of mail received at your @reyoz.com addresses, with Reply. Images are blocked until you choose to show them. |
| Settings | From addresses, footer, daily limits per service, connection status and the addresses to paste below. |

Data lives in the database, so production has its own templates and contacts: create them in the production admin.

**Limits.** Campaigns and one-off emails share each service's free allowance with the app's own emails. The defaults (Brevo
250 a day, Resend 80) leave room for sign-up codes and lead alerts. Over the limit, emails wait until the next day.

**Video.** No major email app plays video inside an email. A video block shows a picture (YouTube links get their thumbnail
automatically) that opens the video.

**Cold emails.** Every campaign email has an unsubscribe link and one-click unsubscribe headers (Gmail and Yahoo require them
for bulk senders). In the UK you may email companies without consent if you offer an opt-out, but sole traders and
partnerships count as individuals and need consent first. Start new campaigns at 20–50 a day and raise slowly.

### Production settings (Render › Environment)

```bash
RESEND_WEBHOOK_SECRET=whsec_...     # Resend › Webhooks › your endpoint › Signing secret
BREVO_WEBHOOK_TOKEN=...             # any long random string: openssl rand -hex 24
INBOUND_EMAIL_SECRET=...            # another long random string, also set in the Cloudflare worker
```

Images in emails go where Platform admin → **File storage** says: this server (the default, with a copy in the
database), Cloudflare R2, or Amazon S3 (or another S3-compatible service). See "Images on R2 or S3" below.

### Delivery events (delivered, opened, clicked, bounced, spam reports)

- **Resend:** Webhooks › Add endpoint › `https://reyoz.com/api/mail/webhooks/resend`. Events: `email.delivered`,
  `email.opened`, `email.clicked`, `email.bounced`, `email.complained`, `email.delivery_delayed`. Copy the signing
  secret into `RESEND_WEBHOOK_SECRET`.
- **Brevo:** Transactional › Settings › Webhook › `https://reyoz.com/api/mail/webhooks/brevo/<BREVO_WEBHOOK_TOKEN>`. Events:
  delivered, opened, clicked, hard bounce, soft bounce, spam, blocked, invalid email, unsubscribed.

Bounces and spam reports mark the contact so they're never emailed again.

### Received mail in the admin (Cloudflare Email Worker)

Email Routing keeps delivering to Gmail exactly as now; a small worker also posts a copy to the admin.

1. Cloudflare › Workers & Pages › Create › Worker, name it `reyoz-inbound`, and replace its code with
   [`deploy/cloudflare/inbound-email-worker.js`](../deploy/cloudflare/inbound-email-worker.js). Deploy.
2. Its Settings › Variables and Secrets:
   - `INBOUND_URL` = `https://reyoz.com/api/mail/inbound`
   - `INBOUND_EMAIL_SECRET` (type Secret) = the same value as on Render
   - `FORWARD_TO` = the Gmail address mail goes to now (it must stay a verified destination in Email Routing)
   - optional `FORWARD_ROUTES` = `{"billing@reyoz.com": "other@example.com"}` for different destinations per address
3. reyoz.com › Email › Email Routing › Routing rules: for each address (and the catch-all), Edit › Action
   **Send to a Worker** › `reyoz-inbound`. Add `news@reyoz.com` too if you send campaigns from it, so replies arrive.
4. Send a test email to hello@reyoz.com: it should reach Gmail and appear in Email › Inbox.

Attachments are listed by name; open them in Gmail. If the admin is down, mail still reaches Gmail.

### Images on R2 or S3

Choose the store in Platform admin → **File storage** and fill in its details. Saving uploads a test image, loads it
from the public address and deletes it; if any step fails, nothing changes. The details of both stores are kept
(secret keys encrypted), so switching later is one click. Values in `.env` (`R2_*`, `S3_*`, listed in
`app/object_storage.py`) are used when nothing is saved in the admin.

**Cloudflare R2** (10 GB free, no charge for downloads):
1. R2 › Create bucket `reyoz-media`.
2. The bucket › Settings › Public access › **Custom domain** › `media.reyoz.com` (better for email than the r2.dev address,
   which Cloudflare rate-limits and spam filters trust less).
3. R2 › Manage API tokens › Create › **Object Read & Write**, only this bucket. Copy the account ID, access key and
   secret into File storage.

**Amazon S3**:
1. S3 › Create bucket `reyoz-media` in your region (e.g. `eu-west-2`).
2. Make objects publicly readable: turn off "Block public access" for this bucket and add a bucket policy allowing
   `s3:GetObject` on `arn:aws:s3:::reyoz-media/*`, or put CloudFront in front of the bucket and use its address as
   the public address.
3. IAM › an access key for a user that may `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` on that bucket only.

Switching only changes where **new** images go. Images uploaded before keep working from where they are. Moving
them is optional: File storage → Files already uploaded → **Move them**. That copies each image your emails use into
the store in use and updates templates, campaigns and messages to the copies; the originals are never deleted,
so emails already sent keep showing their images.
