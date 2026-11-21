# Billing, coupons, referrals and the platform admin

How businesses pay, what each plan unlocks, discount codes, the referral program, and the platform admin
that the people running the service use. Code: [app/billing/](../app/billing/), owner API
[app/api/billing.py](../app/api/billing.py), platform API [app/api/platform.py](../app/api/platform.py),
platform UI [static/platform/](../static/platform/). Collection shapes are in [app/models.py](../app/models.py).

```
 owner dashboard ──/api/admin/billing*──┐                       ┌── Stripe  (REST + signed webhooks)
                                        ├─ app/billing/service ─┼── Paddle  (Billing API v1 + signed webhooks)
 platform admin ───/api/platform/*──────┘        │              └── manual  (no payments, activates at once)
                                                 ▼
             tenants.billing ── entitlements.has_feature / limits / plan_of ── widget, team invites, …
```

## Plans and entitlements

Plans live in the `plans` collection and are seeded on startup **only when it's empty**; after that the
platform admin edits them (Plans screen). Prices are in **US dollars by default**, with a UK price in pounds
(`plan.prices.gbp`) for businesses in the UK:

| Plan | Month (US / UK) | Year (US / UK) | Features | Seats |
|---|---|---|---|---|
| Starter | $39 / £29 | $390 / £290 | chat, booking | 1 |
| Pro (highlighted) | $99 / £79 | $990 / £790 | chat, voice_replies, booking, human_handover, custom_branding, team | 3 |
| Business | $249 / £199 | $2,490 / £1,990 | Pro + live_calls, phone_number, voice_clone | 10 |
| Enterprise | contact sales | | everything, unlimited | ∞ |

**Currency:** `plans.currency_for(tenant)` is pounds for UK businesses (sign-up region) and dollars for everyone else;
it's fixed in `billing.currency` at their first checkout so bills never switch currency. `plans.localise(plan,
currency)` returns the plan priced in that currency; Stripe/Paddle prices are created per currency automatically, or
set them per currency in `provider_price_ids_by_currency`. The landing page shows pounds to UK visitors (Cloudflare's
`CF-IPCountry`, else an `en-GB` browser) and dollars to everyone else. Plans seeded in pounds before this change
are migrated on startup (dollars become the main price, pounds the UK price).

New businesses get a **14-day trial of Pro** (`plans.TRIAL_PLAN`, `plans.TRIAL_DAYS`). On startup, businesses
created before billing existed get the same trial.

Feature keys are a contract other code depends on: `chat, voice_replies, live_calls, booking,
human_handover, phone_number, voice_clone, team, custom_branding`. Labels are in `plans.FEATURE_LABELS`.

```python
from app.billing.entitlements import has_feature, limits, plan_of
has_feature(tenant, "live_calls")   # bool
limits(tenant)                      # {messages_per_month, call_minutes_per_month, seats, websites}; None = unlimited
plan_of(tenant)                     # plan doc in force
```

- `trialing`, `active` and `past_due` (grace) get the plan's features. Anything else (trial over, cancelled)
  gets the **Free** fallback: chat only, 100 messages a month, 1 seat.
- A trial past its end with no subscription counts as over; so does a manual plan cancelled at period end
  once the period has passed.
- Per-organisation overrides win: `tenant.billing.overrides = {features_add, features_remove, limits}`.
- Plan docs (and billing for partial tenant docs) are cached for 5 seconds; these are called on hot paths.
- `tenant.team.seat_limit` (read by the team invite endpoint) is kept in step with the plan's seats.
- The widget's Call button uses `has_feature(tenant, "live_calls")`; `CALL_FOR_ALL_PLANS=1` (the default
  while testing) still turns it on for everyone.

Limits other than seats are informational for now (shown as usage); enforcement is up to the features
that use them.

## Payment providers

`BILLING_PROVIDER` picks one: `manual` (default), `stripe` or `paddle`. Keys come from the environment
only, are never logged, and the platform admin only sees whether each is set.

| Variable | |
|---|---|
| `BILLING_PROVIDER` | `stripe` \| `paddle` \| `manual` |
| `STRIPE_SECRET_KEY` | `sk_test_…` / `sk_live_…` |
| `STRIPE_WEBHOOK_SECRET` | `whsec_…` |
| `PADDLE_API_KEY` | |
| `PADDLE_WEBHOOK_SECRET` | the notification destination's secret |
| `PADDLE_CLIENT_TOKEN` | `test_…` / `live_…` client-side token, used by Paddle.js on `/pay` (safe to expose) |
| `PADDLE_ENV` | `sandbox` (default) \| `live` |

Every provider implements the same interface (`app/billing/providers/__init__.py`): `create_checkout`,
`change_plan`, `portal_url`, `cancel`, `resume`, `verify_and_parse_webhook` (→ normalised events),
`sync_coupon`, `apply_credit`. Webhooks are idempotent: processed event ids are kept in `webhook_events`
(90 days) and every applied event is logged in `billing_events`.

### Manual
No payment: choosing a plan activates it straight away (status `active`, period of 30 / 365 days). Use it
locally and for enterprise customers you invoice yourself (the platform admin can also set any plan by hand).
Discounts are only recorded on `tenant.billing.discount`; credits stay in the ledger.

### Stripe
- Checkout: a Checkout Session in subscription mode. If a plan has no Stripe price id
  (`provider_price_ids.stripe.month|year`, optional, set in the plan editor) a price is created on the fly
  and remembered (`plan.provider_auto`; cleared when the plan's price changes).
- A business still on its trial keeps the rest of the trial (`trial_end`, when at least 48 hours are left).
- Changing plan on a live subscription updates the subscription item with prorations.
- Customer portal: `POST /v1/billing_portal/sessions` (configure the portal in Stripe first).
- Credits are pushed to the customer balance; credit used on an invoice comes back as a negative ledger entry.
- **Webhook**: Developers > Webhooks > Add endpoint, URL `https://<PUBLIC_URL>/api/billing/webhook/stripe`,
  events `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`,
  `customer.subscription.deleted`, `invoice.paid`, `invoice.payment_failed`. Put the signing secret in
  `STRIPE_WEBHOOK_SECRET`. Signature: `Stripe-Signature: t=…,v1=…` = HMAC-SHA256 of `"{t}.{body}"`, 5 minute tolerance.

### Paddle (Billing, API v1)

How it works in this app:
- **Checkout:** we create a Paddle transaction, already linked to the business's Paddle customer (owner's email) and,
  when the profile address has a UK postcode or US ZIP, its address. The owner goes to our own checkout page,
  `https://<PUBLIC_URL>/checkout/txn_…`: our order summary on the left and Paddle's card form inline on the right
  (Paddle.js runs only on that page, never in the dashboard). With the customer and address attached, Paddle skips its
  email/country step. Our prices are created with quantity fixed at 1, so there's no quantity stepper. Paddle's default
  payment link, `https://<PUBLIC_URL>/pay`, also used in its abandoned-checkout emails, redirects to the same page.
- **Products and prices:** created in Paddle on the fly when a plan has no Paddle price id. You can also paste your own
  `pri_…` ids in the platform admin's plan editor.
- **Customer portal:** `POST /customers/{id}/portal-sessions`. Cancelling takes effect at the next billing period.
- **Credit:** Paddle has no simple customer-balance API, so referral credit stays in our ledger. Apply it by hand, for
  example as a Paddle adjustment, until that's automated.
- **Webhook:** `Paddle-Signature: ts=…;h1=…` = HMAC-SHA256 of `"{ts}:{body}"`, with a 5-minute tolerance.

The full setup, from opening the account to the first real payment, is in
[Paddle from Pakistan: account, approval and setup](#paddle-from-pakistan-account-approval-and-setup) below.

Switching provider: change `BILLING_PROVIDER` and restart. Businesses already paying keep their provider
(`tenant.billing.provider`); keep that provider's webhook secret set so their renewals still arrive.

Not tested against the real Stripe/Paddle APIs yet (only with mocked HTTP): do a sandbox run of checkout,
webhooks, portal, cancel and a plan change before going live.

## Coupons

Created in the platform admin (one code, or **bulk**: N unique single-use codes with a prefix).

| Field | |
|---|---|
| `kind` | `percent` (value %), `amount` (value in pence/cents, with `currency`), `free_months` (value months), `trial_days` (value days of trial) |
| `duration` | `once` (first payment), `repeating` (`duration_months`), `forever` |
| `max_redemptions`, `expires_at`, `plan_ids` | empty = no limit / never / any plan |
| `issued_to` | empty = anyone with the code; otherwise only those organisations |

Checkout validates the code (active, not expired or used up, right plan and currency, issued to this
business, not used by it before); `POST /api/admin/billing/coupon` checks one without buying. A business
can use a code once (`coupon_redemptions`). With Stripe or Paddle the coupon is created there too (Stripe
coupon + promotion code, Paddle discount) when it's made, or at its first checkout if that failed or it
was bulk-generated. In manual mode the discount is only recorded.

**Issue to organisations** adds them to `issued_to` and queues an email to each owner in `outbox` (like
the other notifications). Note that issuing a code that was open to anyone makes it only for the
organisations it's issued to.

## Referrals

Every business has a short referral code (made on first use). Its link is
`PUBLIC_URL/signup?ref=CODE`; sign-up stores `tenant.referred_by_code` and
`hooks.on_tenant_created` attaches the referral (unknown codes and your own code are ignored).

The program is one versioned doc (`billing_settings`, `_id: "referrals"`):

```json
{"enabled": true,
 "referee":  {"enabled": true, "kind": "percent|amount|free_months", "value": 20, "months": 3},
 "referrer": {"enabled": true, "kind": "credit_amount|free_months|percent_next_invoice", "value": 2000},
 "tiers": [{"after_conversions": 5, "referrer": {"enabled": true, "kind": "credit_amount", "value": 3000}}],
 "version": 4}
```

- Either side can be switched off ("only reward one side").
- An organisation can have its own terms (`tenant.referral_terms`, same shape; given keys win), e.g. a
  bigger reward for a business that has referred many.
- A referral keeps a **snapshot** of its terms (with the version) from the moment of sign-up.
- When the platform admin changes the program or an override they must choose `apply_to`:
  - `new_only`: only future sign-ups get the new terms.
  - `include_pending`: referrals not yet rewarded (`signed_up`, `converted`) are re-snapshotted too
    (their referee discount only if it hasn't been used). Rewarded and void referrals never change.
    A program change skips referrers that have their own terms.
- Life cycle: `signed_up` → (first payment over £0, or a manual activation) `converted` → referrer
  rewarded → `rewarded`. The platform admin can also mark converted / rewarded / void by hand.
- Referee discount: applied at their checkout (when they don't enter a coupon code).
- Referrer reward: credit in the `credits` ledger. `credit_amount` is a fixed amount; `free_months` is that
  many months of the referrer's plan price; `percent_next_invoice` is that percentage of their next
  invoice. Tiers apply from conversion `after_conversions + 1` on. Stripe: pushed to the customer balance.

## Platform admin

The people running the service. Set these and restart; the user is created (or promoted) on startup:

```bash
PLATFORM_ADMIN_EMAIL=you@yourcompany.com
PLATFORM_ADMIN_PASSWORD=a-long-password
```

Then open `/platform/` and log in with that email and password (normal users are refused there). It covers:
overview (MRR by currency, status counts, new organisations, referral conversions), organisations (search
and filter, detail with people, plan and billing, usage, credit, referrals; create one; add, re-role and
remove people; suspend; change plan, including a custom enterprise plan just for them; feature and limit
overrides), users (disable, platform admin, password reset), plans, coupons, referrals and billing
settings (which provider is active, whether its keys are set, webhook URLs). Every change is written to
`platform_audit` and shown in the Audit log.

**Overview** (`GET /api/platform/insights`) puts what needs acting on first:
- **Needs your attention**, grouped and most urgent first: failed payments, trials ending within 3 days, sign-ups with no
  card, websites that couldn't be read, businesses stuck before publishing, assistants published but never used by a
  customer (probably not installed), paying businesses with no conversations for 14 days (churn risk), 10 or more
  unanswered questions waiting, businesses at 80% or more of their message limit, and unconfirmed emails.
- **The sign-up funnel for the last 30 days**, cumulative: signed up, confirmed email, website read, published, used by a
  customer, paying.
- **Revenue:** MRR, ARR, average revenue per paying business, trial-to-paid conversion over 90 days, and cancellations in
  the last 30 days.
- **Trends:** conversations, leads and calls per day, sign-ups per week, and the busiest businesses.
- **System health:** the local LLM, email sending, failed website reads and blocked requests.

**View as:** each organisation has **View as owner**, and each person has **View as**. It opens that business's dashboard
in a new tab, exactly as they see it, for up to 2 hours:
- The session lives only in that tab and never replaces anyone's own login.
- A banner shows who you're viewing as, with **Stop viewing**, which ends the session.
- Changes you make are real. Changing their password and switching business are blocked while viewing.
- Every view is recorded in the Audit log as `org.impersonate`.


## Switching payment provider

The provider used for **new** checkouts and trials is picked in the platform admin (Billing settings); `BILLING_PROVIDER`
is only the starting default. Businesses already subscribed stay on the provider they signed up with, so their invoices,
cancellations and webhooks keep working. A provider can only be switched on once its keys are set on the server. To add
another provider, write a module in `app/billing/providers/` with the same interface and list it in `registry()`.

## Free trial with a card

With Stripe or Paddle active, a new business starts with billing status `pending`: it has the free features until the owner
adds a card at checkout, which starts the 14-day trial (Stripe: `trial_period_days` + `payment_method_collection=always`;
Paddle: the trial is part of the Paddle price, made automatically). The card is first charged when the trial ends unless they cancel. In manual
(test) mode the trial starts straight away.

## Crypto payments (planned)

See [crypto-payments.md](crypto-payments.md): one unique payment address per invoice so every payment is matched to its
business, stablecoins only (USDT, USDC and other major stablecoins), NOWPayments first, invoice-based renewals.


## Paddle from Pakistan: account, approval and setup

> **Going live?** Follow the ordered checklist in [paddle-go-live/README.md](paddle-go-live/README.md).
> **Backup provider:** Paddle + Polar side by side, and how to switch if one fails: [payment-failover/README.md](payment-failover/README.md).

A step-by-step guide for a founder in Pakistan, from opening a Paddle account to taking the first real payment in this
app. Stripe doesn't accept businesses based in Pakistan, so Paddle is the card provider to use. Paddle is a **merchant of
record**: it sells to your customers on your behalf, and handles VAT, sales tax, invoices, card fraud and chargebacks
worldwide. It then pays you what's left.

> Checked in November 2026, mostly from Paddle's developer docs plus third-party guides for the Pakistan-specific parts.
> Paddle changes its terms, fees and onboarding from time to time, so confirm fees, payout options and anything about tax
> on Paddle's own pages and with a Pakistani tax adviser before relying on them.

### At a glance

| | |
|---|---|
| Can a Pakistan-based seller use Paddle? | Yes. Pakistan isn't on Paddle's list of unsupported (sanctioned) seller countries. Paddle only sells software, so a SaaS like this qualifies |
| Fees | About **5% + $0.50 per sale**, with no monthly fee. Paddle generally keeps its fee when you refund a sale |
| Payouts | Monthly, to **Payoneer** or a **bank account by wire (SWIFT)**. Default minimum $100. Wires have a SWIFT fee (around $15), so Payoneer is usually cheaper from Pakistan |
| Who customers pay | Paddle. It appears on their card statement and invoice, and its buyer terms apply |
| Test environment | A separate **sandbox** account with test cards, separate keys and separate settings |
| Time to go live | Account verification plus a website/domain review, typically a few days. Thin or unclear websites get delayed or rejected |

### 0. Before you apply: get these ready

Paddle reviews you and your website before it lets you take real payments. Have all of this ready first.

**About you or your company**
- **Legal name and address.** You can apply as an **individual (sole proprietor)** or as a **company**, for example a
  private limited company registered with SECP. Use exactly the name and address on your documents.
- **ID:** a CNIC or passport for identity verification. The account owner fills in personal details such as date of birth
  and home address, and may be asked for ID or proof of address.
- **A support email on your own domain**, for example `support@reyoz.com`. Paddle and customers will use it.

**Your website** (Paddle checks the live site, not a demo)
1. **It's live on your real domain with HTTPS**, for example `https://reyoz.com`. This app's home page, pricing, sign-up and
   `/legal` pages are all served at `PUBLIC_URL`, so deploy it first (see [SETUP.md](../SETUP.md), "Running on a server").
2. **It clearly says what you sell:** an AI receptionist (software as a service) for roofing businesses. The home page does
   this.
3. **Pricing is visible without logging in:** the home page `#pricing` section (`/#pricing`).
4. **The legal pages are reachable from the site's menu or footer, without logging in:** Terms (`/legal/terms`), Privacy
   (`/legal/privacy`) and Refund policy (`/legal/cancellation-refunds`). The Terms already name Paddle as the merchant of
   record.
5. **Your company name is in the Terms.** Set these in `.env`, then restart:
   ```bash
   BRAND_NAME=Reyoz
   BRAND_URL=https://reyoz.com
   SUPPORT_EMAIL=support@reyoz.com
   PRIVACY_EMAIL=privacy@reyoz.com
   LEGAL_ENTITY=Your Name (trading as Reyoz)     # or "Reyoz (Private) Limited" if you register a company
   LEGAL_ADDRESS=Your full address, City, Pakistan
   LEGAL_JURISDICTION=Pakistan
   ```
6. **The refund policy offers at least 14 days.** Paddle wants a refund window of 14 to 90 days and no "all sales final"
   wording. Our policy currently refunds within 14 days **only for yearly plans**. Before you apply, add a general line, for
   example *"You can ask for a full refund within 14 days of any payment"*, in `app/api/pages.py`
   (`cancellation-refunds`).

**Payout details**
- **Payoneer (recommended):** a verified Payoneer account in your name, or your company's name, that matches the Paddle
  account.
- **Or a bank account that accepts USD wires:** account title, IBAN, bank SWIFT/BIC, and bank name and address. The title
  must match the Paddle account holder.

**Tax in Pakistan** (not Paddle's requirements, but plan for them; confirm with a tax adviser)
- **NTN:** register with FBR through IRIS and file an annual income tax return.
- **PSEB registration:** register with the Pakistan Software Export Board as an IT exporter. Software and IT-services export
  income brought home through banking channels is currently taxed as a **final tax of 0.25%** for PSEB-registered
  exporters, against **1%** otherwise (section 154A of the Income Tax Ordinance). Guides say this concession has been
  extended, but check the current Finance Act.
- **Bring the money home through a bank:** move payouts from Payoneer into your Pakistani bank account, so they count as
  foreign remittance or export proceeds. Keep Paddle's monthly payout statements, which show what was sold, the tax
  Paddle collected and its fees. They are your export records.

### 1. Open a sandbox account and test first (about 30 minutes)

Do the whole flow in the **sandbox** before touching the live account. Sandbox and live are completely separate: separate
logins, keys, products, webhooks and settings.

1. Sign up at **https://sandbox-login.paddle.com/signup**. The dashboard is at https://sandbox-vendors.paddle.com.
2. **Client-side token:** go to **Paddle > Developer tools > Authentication** (also shown as *My account > Settings >
   Authentication*), open **Client-side tokens**, choose **New**, and copy the `test_…` token.
3. **API key:** in the same place, open **API keys** and choose **New API key**. Give it read and write access to:
   **Products, Prices, Discounts, Transactions, Customers, Addresses, Customer portal sessions, Subscriptions**.
   (Customers and Addresses let checkout open straight on the card details, without asking for email and country.) Copy the key; it's only
   shown once.
4. **Default payment link:** go to **Paddle > Checkout > Checkout configuration**, find **Default payment link** and enter
   `https://<your PUBLIC_URL>/pay`. Paddle refuses to create any transaction until this is set. The sandbox doesn't need a
   domain approval, but it doesn't accept `localhost`, so test from your deployed site or an HTTPS tunnel such as
   `cloudflared tunnel` or `ngrok`.
5. **Webhook:** go to **Paddle > Developer tools > Notifications > New destination** and set:
   - URL: `https://<PUBLIC_URL>/api/billing/webhook/paddle`
   - Events: every `subscription.*` event, `transaction.completed` and `transaction.payment_failed`

   Save it, then copy the destination's **secret key**.
6. **Put the sandbox values in `.env` and restart the app:**
   ```bash
   PADDLE_ENV=sandbox
   PADDLE_API_KEY=...                 # the API key from step 3
   PADDLE_CLIENT_TOKEN=test_...       # from step 2
   PADDLE_WEBHOOK_SECRET=...          # from step 5
   PUBLIC_URL=https://your-domain-or-tunnel
   ```
7. **Switch the app to Paddle:** log in to the platform admin (`/platform/`), go to **Billing settings > Payment provider for
   new sign-ups** and choose **Paddle**. It's only selectable once the keys above are set. The page also shows which keys it
   can see and the webhook URL to use.
8. **Test it end to end:**
   - Sign up a test business at `/signup`, open **Plan & billing** and choose a plan. You land on `/pay` and Paddle's
     checkout opens.
   - Pay with Paddle's test card **4242 4242 4242 4242**, any name, any future expiry date and any 3-digit CVC (e.g. **100**).
     Other sandbox cards: **4000 0000 0000 0002** is declined, **4000 0038 0000 0446** asks for 3D Secure, and
     **4000 0027 6000 3184** pays once and then declines (handy for testing a failed renewal).
   - Check that you return to Plan & billing and the plan shows **Active**, or **Trialing** with a trial. That only happens
     once the webhook has arrived, which can take a few seconds.
   - In the platform admin's **Audit log** and the organisation's billing details you should see the subscription. In
     Paddle you should see the transaction and the subscription.
   - Also try: **Manage billing** (the Paddle customer portal), **Cancel** then **Keep my plan**, a plan change, a coupon
     code, and a declined test card. The plan should become **Past due** after `transaction.payment_failed`.

### 2. Open the live account and get verified

1. Sign up at **https://login.paddle.com/signup** with the email you want on the account. The dashboard is at
   https://vendors.paddle.com.
2. **Paddle > Get started > Verify your account:** enter your legal name (individual or company), address, website, and the
   account owner's personal details. Upload ID if asked.
3. **Website approval:** go to **Paddle > Checkout > Website approval** (or *My account > Settings > Website approval*),
   add your domain, for example `reyoz.com`, and submit it. Each host is approved separately: if the app runs on
   `app.reyoz.com`, submit that too.
   - The reviewers open the site and look for the points in step 0. Most rejections come from pricing behind a login,
     missing or unreachable legal pages, a refund policy without a clear 14 to 90 day window, an unclear product
     description, or a company name that doesn't match.
   - If you're rejected, the email says why. Fix it on the live site and resubmit.
4. **Payouts:** go to **Paddle > Business account > Payouts > Payout settings** and add your Payoneer account, or bank wire
   details. Set the minimum payout if you want something other than $100.
5. **Tax form:** Paddle may ask a non-US seller for a **W-8BEN** (individual) or **W-8BEN-E** (company). Use your Pakistani
   tax number (NTN) as the foreign tax ID.

### 3. Switch this app to live

Only after the account is verified and your domain shows **Approved**:

1. In the **live** dashboard, repeat sandbox steps 2 to 5:
   - a `live_…` client-side token
   - a live API key with the same permissions
   - the default payment link set to `https://<PUBLIC_URL>/pay`, whose domain must be the approved one
   - a new notification destination with its own secret key
2. Update `.env` and restart:
   ```bash
   PADDLE_ENV=live
   PADDLE_API_KEY=...                 # the live API key
   PADDLE_CLIENT_TOKEN=live_...
   PADDLE_WEBHOOK_SECRET=...          # the live destination's secret
   PUBLIC_URL=https://reyoz.com       # exactly the approved domain
   ```
3. Products and prices are created in Paddle the first time each plan is bought, in the currency the business is billed
   in (USD, or GBP for UK businesses).
4. Make one real purchase yourself on the cheapest plan, check it arrives as above, then refund it from Paddle.

### Troubleshooting Paddle

| Problem | Fix |
|---|---|
| "Paddle didn't return a checkout link" | Set the default payment link (Checkout > Checkout configuration). On live, the domain must be approved first |
| Checkout says "Something went wrong" on live | The live default payment link isn't set, the domain isn't approved, or `PADDLE_CLIENT_TOKEN` is a `test_` token while `PADDLE_ENV=live` (or the other way round) |
| `/pay` goes straight back to Plan & billing | `PADDLE_CLIENT_TOKEN` isn't set, or the link has no `_ptxn` |
| Paid, but the plan didn't change | The webhook isn't arriving. Check the destination URL is your public HTTPS `PUBLIC_URL`, the events are selected, and `PADDLE_WEBHOOK_SECRET` is that destination's key. Paddle shows delivery attempts per destination |
| "Paddle isn't set up on this server yet" | `PADDLE_API_KEY` or `PADDLE_CLIENT_TOKEN` is missing. Restart after editing `.env` |
| Can't select Paddle in the platform admin | Same as above: both keys must be set |
| A Paddle request fails with a permission error | The API key lacks a permission from sandbox step 3. Make a new key with all of them |

Sources used for this guide (check them for changes):
- Paddle developer docs: the [set-up checklist](https://developer.paddle.com/build/onboarding/set-up-checklist), the
  [default payment link](https://developer.paddle.com/build/transactions/default-payment-link),
  [Paddle.js sandbox setup](https://developer.paddle.com/paddlejs/methods/paddle-environment-set) and the
  [supported countries](https://developer.paddle.com/concepts/sell/supported-countries-locales.md).
- Paddle help pages on [domain approval](https://www.paddle.com/help/start/account-verification/what-is-domain-approval) and
  [why domains are rejected](https://www.paddle.com/help/start/account-verification/why-has-my-domain-been-rejected).
- Pakistan specifics: [Paddle vs Lemon Squeezy for Pakistan founders](https://jawadhassan.dev/blog/paddle-vs-lemonsqueezy-pakistan),
  [Paddle fees](https://agentaos.ai/answers/paddle-fees), and the
  [PSEB and FBR freelancer tax guide](https://www.pnytrainings.com/blog/business/pakistan-freelance-tax-guide-pseb-fbr).

