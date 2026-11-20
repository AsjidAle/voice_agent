# Taking Paddle live: the complete checklist

You've tested Paddle in the **sandbox** and it works. This guide takes you from there to accepting **real card payments**
on `https://reyoz.com`, in order:

1. [Fix the website before you apply](#step-1-fix-the-website-before-you-apply-30-minutes) (30 minutes)
2. [Register and get verified on Paddle](#step-2-register-and-get-verified-on-paddle) (about 1 hour of forms, then waiting)
3. [How to speed up approval](#step-3-how-to-speed-up-approval)
4. [Set up the live Paddle dashboard](#step-4-set-up-the-live-paddle-dashboard-after-approval-20-minutes) (20 minutes, after approval)
5. [Switch the platform to live](#step-5-switch-the-platform-to-live-15-minutes) (15 minutes)
6. [Make a real test purchase](#step-6-make-a-real-test-purchase-10-minutes) (10 minutes)
7. [After launch](#step-7-after-launch)

No code changes are needed to go live: everything is **Render environment variables**, the **Paddle dashboard** and the
**platform admin**. The code already keeps sandbox and live IDs apart.

> Written November 2026. Paddle changes its forms and review rules from time to time, so if a screen looks different, follow
> what Paddle asks for. The background (fees, payouts, Pakistan tax) is in [../billing.md](../billing.md), section
> "Paddle from Pakistan".

---

## What changes between sandbox and live

| | Sandbox (now) | Live (after this guide) |
|---|---|---|
| Paddle dashboard | `sandbox-vendors.paddle.com` | `vendors.paddle.com` |
| Login | Its own account | A **separate** account (your sandbox login doesn't carry over) |
| Cards | Test cards only (4242 …) | Real cards only. Test cards are refused |
| Domain approval | Not needed | **Required** before the payment link works |
| Client-side token | `test_…` | `live_…` |
| API key | `pdl_sdbx_apikey_…` | `pdl_live_apikey_…` |
| Webhook secret | Sandbox destination's `pdl_ntfset_…` | A **new** live destination's `pdl_ntfset_…` |
| Products and prices | Sandbox catalog | Live catalog (made automatically on the first purchase of each plan) |

Nothing made in the sandbox (keys, products, prices, customers, subscriptions, webhook destinations) exists in live. You set
everything up once more in the live account.

---

## Step 1: Fix the website before you apply (30 minutes)

Paddle's reviewers open **https://reyoz.com** and check it before approving you. Checked on 20 Nov 2026:

| Requirement | Status |
|---|---|
| Live on your own domain with HTTPS | ✅ `https://reyoz.com` |
| Clearly says what you sell (an AI receptionist, software as a service) | ✅ Home page |
| Prices visible without logging in | ✅ Home page pricing section |
| Terms, Privacy and Refund policy linked in the footer, no login needed | ✅ `/legal/terms`, `/legal/privacy`, `/legal/cancellation-refunds` |
| Terms name Paddle as the merchant of record | ✅ |
| **Refund policy gives at least 14 days on every payment** | ❌ **Must fix.** Today it only offers 14 days on *yearly* plans |
| Your real legal name and address in the Terms | ⚠️ Set them on Render (below) |
| A working support email on your domain | ⚠️ Check it below |

### 1a. Fix the refund policy (blocker)

Paddle requires a refund window of **14 to 90 days** and rejects "no refunds" or "all sales final" wording. Open
`app/api/pages.py`, find the `cancellation-refunds` page, section **3. Refunds**, and add this as the first bullet:

```html
<li>You can ask for a full refund within 14 days of any payment, monthly or yearly. Email us at {support email}
and we'll refund it in full, no questions asked.</li>
```

Then remove or soften the bullet that says payments "aren't refunded for part-used periods", so the two don't
contradict each other. Deploy, then open https://reyoz.com/legal/cancellation-refunds and check the new wording is there.

### 1b. Put your legal identity on the site

On **Render → your service (reyoz-app) → Environment**, set these and save. Render redeploys automatically.

| Variable | Value | Why |
|---|---|---|
| `LEGAL_ENTITY` | Your exact legal name, e.g. `Muhammad Adnan Mustafa (trading as Reyoz)`, or `Reyoz (Private) Limited` if you register a company | Shown in the Terms. Must match what you enter in Paddle |
| `LEGAL_ADDRESS` | Your full address, e.g. `House 1, Street 2, Lahore, Pakistan` | Shown in the Terms. Paddle compares it with your verification details |
| `LEGAL_JURISDICTION` | `Pakistan` | The code defaults to "England and Wales", which is wrong for you |
| `SUPPORT_EMAIL` | `support@reyoz.com` | Shown on the site and in emails |
| `PRIVACY_EMAIL` | `privacy@reyoz.com` | Shown in the Privacy policy |

After the redeploy, open https://reyoz.com/legal/terms and check that your name, address and Pakistan appear.

### 1c. Make sure the support email works

Send a message to `support@reyoz.com` from another address and reply to it. Paddle and your customers will use it, and an
address that bounces makes the review fail.

---

## Step 2: Register and get verified on Paddle

Have these ready before you start:

- [ ] **CNIC or passport**: a clear photo or scan, valid, with the name exactly as you'll type it
- [ ] **Proof of address** (in case Paddle asks): a recent utility bill or bank statement in your name
- [ ] **Business details**: individual or company, legal name, address, website `https://reyoz.com`, and a one-line
      description, e.g. *"AI receptionist software (SaaS) that answers website chats and calls for roofing businesses,
      sold as monthly and yearly subscriptions"*
- [ ] **Payout account**: Payoneer (recommended from Pakistan), or a bank account that accepts USD wires (account title,
      IBAN, SWIFT/BIC, bank name and address). It **must be in the same name** as the Paddle account
- [ ] **NTN** (your tax number from FBR), for the US tax form

### 2a. Create the live account

1. Go to **https://login.paddle.com/signup**.
2. Sign up with the email you want to own the account. Use one on your domain (e.g. `adnan@reyoz.com`); it looks more
   trustworthy to reviewers than a free email.
3. Confirm the email, then log in at **https://vendors.paddle.com**.

### 2b. Verify your account

1. Open **Get started** (or the banner asking you to verify).
2. Fill in **business details**: entity type (individual / sole trader, or company), legal name, address, website
   `https://reyoz.com`, product description, and the expected monthly sales (an honest estimate is fine).
3. Fill in the **account owner's details**: full name, date of birth and home address, exactly as on your CNIC or passport.
4. **Identity check**: upload your ID, and take a selfie if asked. Make sure the photo is sharp and all four corners show.
5. Submit.

### 2c. Submit your domain for approval

1. Go to **Checkout → Website approval** (sometimes under *My account → Settings → Website approval*).
2. Add `reyoz.com` and submit.
3. Only `reyoz.com` is needed today, because the app and the checkout both run there. If you ever move the app to another
   host (e.g. `app.reyoz.com`), submit that host too.

You already started this: Paddle showed "The domain for your URL is pending approval". If it was rejected, the email says
why. Fix the website and resubmit.

### 2d. Payouts

1. Go to **Business account → Payouts → Payout settings**.
2. Add **Payoneer** (you connect your Payoneer account) or **bank wire** details.
3. Optional: change the minimum payout (default $100).

### 2e. Tax form

Paddle asks non-US sellers for a US tax form:
- **W-8BEN** if you signed up as an individual
- **W-8BEN-E** if you signed up as a company

Use your **NTN** as the "foreign tax identifying number". Pakistan has no tax treaty article to claim for this, so leave
the treaty section empty unless your tax adviser says otherwise.

### How long it takes

Usually **a few business days** for verification and domain approval together, if nothing is missing. Each round of "please
fix X" adds days, which is why Step 1 comes first. You'll get an email for each decision.

---

## Step 3: How to speed up approval

1. **Do Step 1 before you submit anything.** The refund policy is the most common reason for rejection, and a rejection
   followed by a resubmission is the biggest delay.
2. **Make every name match.** Use the same legal name on your CNIC, in Paddle, in `LEGAL_ENTITY` on the site, and on your
   Payoneer or bank account. Mismatches trigger manual checks.
3. **Submit verification and domain approval on the same day**, so they're reviewed together.
4. **Make the site obviously a finished product.** Real pricing, working sign-up, no "coming soon", no placeholder text,
   working footer links. Reviewers often try the sign-up page.
5. **Use your domain email** for the account and support, and answer Paddle's emails within hours, not days. Each reply
   restarts their queue.
6. **Describe the product plainly:** "software as a service for roofing businesses". Paddle only sells software, and a
   clear description avoids questions.
7. **If it's been 3+ business days with no news**, reply to Paddle's onboarding email, or use the help chat in the
   dashboard, and ask politely for a status update. Include your account email.
8. **Don't open several accounts** or resubmit repeatedly. That looks suspicious and slows things down.

---

## Step 4: Set up the live Paddle dashboard (after approval, 20 minutes)

Wait until **Checkout → Website approval** shows `reyoz.com` as **Approved**. Everything below is in the **live**
dashboard (`vendors.paddle.com`). Save each value somewhere safe as you go; you'll paste them into Render in Step 5.

### 4a. Default payment link

1. **Checkout → Checkout settings → Default payment link**
2. Enter `https://reyoz.com/pay` and **Save**. It saves now that the domain is approved.

The app sends owners to its own checkout page (`/checkout/…`). This link is still required: Paddle won't create a checkout
without it, and its "you left your checkout" emails use it. `/pay` forwards to our checkout page.

### 4b. Statement description and recovery (same page)

- **Statement description:** `REYOZ`. Customers see it on their card statement next to Paddle's name, which avoids "I
  don't recognise this charge" disputes.
- **Checkout recovery:** **on**. **Apply discount:** off.
- **Styling** tab: optionally your brand colour.

### 4c. Client-side token

1. **Developer tools → Authentication → Client-side tokens → New**
2. Name it `reyoz-web` and copy the token (starts with `live_`). → **`PADDLE_CLIENT_TOKEN`**

### 4d. API key

1. **Developer tools → Authentication → API keys → New API key**
2. Name: `reyoz-server`. Expiry: the longest allowed, and put a reminder in your calendar a week before it expires.
3. Permissions: **write** for each of:
   - Products
   - Prices
   - Discounts
   - Transactions
   - Customers
   - Addresses
   - Customer portal sessions
   - Subscriptions
4. Copy the key (starts with `pdl_live_apikey_`). **It's shown only once.** → **`PADDLE_API_KEY`**

### 4e. Webhook (notification destination)

1. **Developer tools → Notifications → New destination**
2. **URL:** `https://reyoz.com/api/billing/webhook/paddle`
3. **Events:** tick all `subscription.*` events (created, updated, activated, trialing, past_due, paused, resumed,
   canceled), plus `transaction.completed` and `transaction.payment_failed`.
4. Save, open the destination, and copy its **secret key** (starts with `pdl_ntfset_`). → **`PADDLE_WEBHOOK_SECRET`**

### 4f. Catalog: nothing to do

Leave the live catalog empty. The app creates each plan's product and price in Paddle the first time someone buys it,
with the right amount, currency (USD, or GBP for UK businesses) and quantity fixed at 1.

If you'd rather make prices yourself in **Catalog**, use the exact plan amounts, set **Quantity minimum 1, maximum 1**, and
paste the `pri_…` IDs into the plan editor (Step 5c).

---

## Step 5: Switch the platform to live (15 minutes)

### 5a. Render environment variables

**Render → reyoz-app → Environment.** Replace the sandbox values with the live ones from Step 4:

| Variable | Sandbox value (now) | Live value |
|---|---|---|
| `PADDLE_ENV` | `sandbox` | `live` |
| `PADDLE_CLIENT_TOKEN` | `test_…` | `live_…` (4c) |
| `PADDLE_API_KEY` | `pdl_sdbx_apikey_…` | `pdl_live_apikey_…` (4d) |
| `PADDLE_WEBHOOK_SECRET` | sandbox `pdl_ntfset_…` | live `pdl_ntfset_…` (4e) |
| `PUBLIC_URL` | `https://reyoz.com` | unchanged: `https://reyoz.com`, no trailing slash, exactly the approved domain |
| `BILLING_PROVIDER` | `paddle` (if set) | unchanged: `paddle` |

**Change all four Paddle values together.** A `test_` token with `PADDLE_ENV=live` (or the other way round) breaks
checkout. Save, and wait for Render's redeploy to finish ("Live" in the Events tab).

Keep a copy of the sandbox values. You can switch back for testing by putting them back.

### 5b. Platform admin: check the switch

1. Open **https://reyoz.com/platform/** and log in with your platform admin account.
2. **Billing settings:**
   - Paddle shows **API key ✓, client token ✓, webhook secret ✓**, and environment **live**.
   - The webhook URL shown is `https://reyoz.com/api/billing/webhook/paddle` (the same as in 4e).
   - **Payment provider for new sign-ups** is **Paddle**.

### 5c. Platform admin: the plan editor's price IDs

**Plans** → open each plan → **Payment provider price ids**:
- If the **Paddle monthly / yearly** boxes contain sandbox IDs (`pri_…` from your sandbox catalog), **clear them** (or
  paste the live `pri_…` IDs if you made prices yourself in 4f). Sandbox IDs don't exist in live and would make that
  plan's checkout fail.
- If they're empty, leave them empty.

The app's *automatic* sandbox products, prices and coupons are kept apart from live ones, so nothing else needs clearing.

### 5d. Test businesses from the sandbox

Businesses that "paid" in the sandbox have sandbox subscriptions, which don't exist in live. Their **Manage billing**,
**Cancel** and plan changes will fail, and they'd count in your revenue figures. In the platform admin, open
**Organisations** and **Suspend** each test business, or just leave them alone if they're only your own test accounts.
Real customers who sign up after the switch are unaffected.

### 5e. Prices and currency

Check **Plans** shows the prices you want to charge, in USD and the UK (GBP) price. The live checkout charges exactly
these. Changing a price later makes new Paddle prices automatically. Existing subscribers keep their old price until you
move them.

---

## Step 6: Make a real test purchase (10 minutes)

1. Sign up a **new** business on https://reyoz.com with a different email.
2. **Plan & billing → choose the cheapest plan (monthly).**
3. Our checkout page opens: summary on the left, Paddle's card form on the right, **no "Test mode" label**.
4. Pay with **your own real card**.
5. Check:
   - [ ] You see "You're all set" and land back in the dashboard.
   - [ ] **Plan & billing** shows the plan as **Active** within a few seconds. If not, see Troubleshooting.
   - [ ] Paddle **Transactions** shows the payment, and **Subscriptions** shows the subscription.
   - [ ] **Developer tools → Notifications →** your destination shows deliveries with **200** responses.
   - [ ] You received Paddle's receipt email.
   - [ ] **Manage billing** opens Paddle's customer portal.
6. **Refund it:** Paddle → **Transactions** → the payment → **Refund**. Then cancel the subscription from **Plan & billing →
   Cancel**, or in Paddle.

You're live. 🎉

---

## Step 7: After launch

- **Payouts** arrive monthly once you're over the minimum. Move them from Payoneer to your Pakistani bank account and keep
  Paddle's payout statements as export records (PSEB / FBR, see [../billing.md](../billing.md)).
- **API key expiry:** when the key from 4d is about to expire, make a new one with the same permissions, update
  `PADDLE_API_KEY` on Render, then delete the old key.
- **Failed renewals** show as **Past due** in Plan & billing and the platform admin. Paddle retries the card
  automatically.
- **Disputes and chargebacks** are handled by Paddle, who emails you if they need anything.

---

## Troubleshooting

| What you see | Cause and fix |
|---|---|
| "Cannot create a transaction … no default payment link" | 4a isn't saved in the **live** dashboard, or the domain isn't approved yet |
| "The domain for your URL is pending approval" | Wait for **Website approval**, or fix what the rejection email lists (Step 1) and resubmit |
| "Paddle isn't set up on this server yet" | `PADDLE_API_KEY` or `PADDLE_CLIENT_TOKEN` missing on Render, or the redeploy isn't finished |
| Checkout page shows Paddle's "Something went wrong" | Token and environment don't match (`test_` token with `PADDLE_ENV=live`), or a plan has a sandbox `pri_` ID (5c) |
| Card form asks for email and country | The API key lacks **Customers** / **Addresses** write (4d), or the business profile address has no postcode. It still works, just with one more step |
| Paid, but the plan still shows Pending | The webhook isn't arriving: check 4e's URL, that the events are ticked, and that `PADDLE_WEBHOOK_SECRET` is the **live** destination's key. Paddle's delivery log shows the error |
| A Paddle request fails with "forbidden" | The API key is missing a permission from 4d. Make a new key with all of them |
| Live card declined | A real decline from the customer's bank. Try another card; Paddle shows the reason under **Transactions** |

---

## Quick checklist

- [ ] Refund policy: 14 days on every payment (1a), deployed
- [ ] `LEGAL_ENTITY`, `LEGAL_ADDRESS`, `LEGAL_JURISDICTION=Pakistan`, `SUPPORT_EMAIL`, `PRIVACY_EMAIL` on Render (1b)
- [ ] Support email answers (1c)
- [ ] Live account created and verified (2a, 2b)
- [ ] `reyoz.com` submitted and **approved** (2c)
- [ ] Payouts and tax form done (2d, 2e)
- [ ] Default payment link `https://reyoz.com/pay` saved in live (4a)
- [ ] Statement description `REYOZ` (4b)
- [ ] `live_` client token, live API key with all 8 permissions, live webhook destination (4c to 4e)
- [ ] Render: `PADDLE_ENV=live` + the three live values, redeployed (5a)
- [ ] Platform admin shows live keys and Paddle selected (5b)
- [ ] Sandbox `pri_` IDs cleared from plans (5c)
- [ ] Sandbox test businesses removed (5d)
- [ ] Real purchase made, checked and refunded (Step 6)
