# Domain Email Routing Architecture (reyoz.com)

This document defines the email routing rules, purposes, and application integration for the `reyoz.com` domain.

## 1. Configured Routing Rules

| Email Address | Role / Purpose | Application Integration |
| :--- | :--- | :--- |
| **`support@reyoz.com`** | Primary customer support & helpdesk | `config.SUPPORT_EMAIL`<br>• Shown on landing page footer & FAQ<br>• Shown on all `/legal/*` pages<br>• Default Reply-To on customer alerts |
| **`billing@reyoz.com`** | Billing, payments, cancellation & refunds | `config.BILLING_EMAIL`<br>• Displayed on `/legal/cancellation-refunds`<br>• Displayed on `/legal/refunds`<br>• Merchant of record (Paddle/Polar) contact |
| **`noreply@reyoz.com`** | Outgoing system transactional sender | `config.SMTP_FROM`<br>• Sign-up verification codes<br>• Password reset links<br>• Automated team invite notifications |
| **`asjid@reyoz.com`** | Account owner & platform administrator | `PLATFORM_ADMIN_EMAIL`<br>• Google Cloud OAuth developer email<br>• Paddle / Polar merchant owner account<br>• Platform administrator login |
| **`hello@reyoz.com`** | General outreach & welcome inquiries | `config.HELLO_EMAIL`<br>• Marketing & partnership inquiries |
| **`info@reyoz.com`** | General business information | `config.INFO_EMAIL`<br>• General company & service information |
| **`Catch-all`** | Catch-all inbox protection | Forwards any unrouted `@reyoz.com` address (e.g., `privacy@reyoz.com`) so no message is ever dropped |

---

## 2. Environment Variables Configuration

In `.env` and production environments:

```bash
# Brand & Domain Email Suite
BRAND_NAME=Reyoz
BRAND_URL=https://reyoz.com
SUPPORT_EMAIL=support@reyoz.com
BILLING_EMAIL=billing@reyoz.com
INFO_EMAIL=info@reyoz.com
HELLO_EMAIL=hello@reyoz.com
PRIVACY_EMAIL=privacy@reyoz.com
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
