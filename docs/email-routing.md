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
