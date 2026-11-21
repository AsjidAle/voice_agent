# Two payment providers: Paddle + Polar as a safety net

The goal: **if one payment provider stops working for you** (account restricted or frozen, an outage, keys revoked, a
review that drags on), **you switch to the other in one click and keep taking payments.** Customers already paying are
moved over safely, with no double charge.

This guide covers everything, in order:

1. [How the safety net works](#1-how-the-safety-net-works)
2. [Before you start: business, documents and money](#2-before-you-start-business-documents-and-money)
3. [Paddle: sandbox (test) setup](#3-paddle-sandbox-test-setup) (already done)
4. [Polar: account creation, from Pakistan](#4-polar-account-creation-from-pakistan)
5. [Polar: sandbox (test) setup](#5-polar-sandbox-test-setup)
6. [Render: the environment variables](#6-render-the-environment-variables)
7. [Platform admin: what to set](#7-platform-admin-what-to-set)
8. [Test both providers end to end](#8-test-both-providers-end-to-end)
9. [Going live with both](#9-going-live-with-both)
10. [The failover runbook: when something goes wrong](#10-the-failover-runbook-when-something-goes-wrong)
11. [Edge cases and limits](#11-edge-cases-and-limits)
12. [Monthly fire drill](#12-monthly-fire-drill)

> Written 21 November 2026 from Paddle's and Polar's own documentation. Both change their forms and rules from time to time;
> if a screen looks different, follow what the provider asks for. Paddle's go-live steps are in
> [../paddle-go-live/README.md](../paddle-go-live/README.md), background in [../billing.md](../billing.md).

---

## 1. How the safety net works

Your platform already supports several payment providers side by side (Paddle, Polar, Stripe, and Manual for testing).

| Idea | What it means |
|---|---|
| **Active provider** | The one **new** checkouts use. You choose it in the platform admin → **Billing settings**. One click, no redeploy |
| **Each business stays on its provider** | A business that subscribed through Paddle keeps being billed by Paddle (renewals, cancel, plan changes, invoices) even after you switch new checkouts to Polar |
| **Retire a provider** | The emergency switch. Every business still paying through a retired provider sees **"Please re-enter your card to keep your plan"** in Plan & billing. They pay through the active provider, **with no charge until the period they've already paid for ends**, and the app then **cancels their old subscription automatically**, so nobody is charged twice |
| **Both stay connected** | Webhooks from both providers keep working. Late messages from a retired provider about an old subscription are ignored, so they can't undo the new one |

```
Normal:             new checkouts ──► Paddle          (Polar ready, tested, waiting)

Paddle has trouble: 1. Billing settings → new sign-ups: Polar        (new customers pay through Polar)
                    2. Paddle card → Retire                           (Paddle customers asked to re-enter their card)
                    3. Each moves: Polar subscription starts free until their paid Paddle period ends,
                       and the app cancels the Paddle subscription
```

**What the safety net can't do:** move saved cards from one provider to the other. Cards are held by Paddle or Polar, never
by you, and no provider hands them over. So moving a paying customer always needs them to re-enter their card once. The app
makes that one click and free until their paid period ends.

### Paddle and Polar side by side

| | Paddle | Polar |
|---|---|---|
| Type | Merchant of record: it sells to your customer and handles VAT and sales tax | Merchant of record, the same |
| Checkout | **Our own checkout page** (`/checkout/…`) with Paddle's card form inside | **Polar's hosted checkout page** (polar.sh). The customer goes there and comes back |
| Email asked at checkout? | No (pre-filled) | No (pre-filled and locked) |
| Fees (approx.) | 5% + 50¢ | 5% + 50¢ on the free plan, **+1.5% for non-US cards** (lower rates on paid plans, $20 to $400 a month) |
| Payouts to Pakistan | Payoneer or bank wire ✅ | Through Stripe Connect: **confirm with Polar first** (section 4) ⚠️ |
| Product review | Software as a service: normal review | AI chat and voice tools are a "closer review" category ⚠️ |
| Sandbox | sandbox-vendors.paddle.com | sandbox.polar.sh |

Because of the two ⚠️ items, **keep Paddle as your main provider and Polar as the backup**, and start Polar's account and
review early, so it's approved *before* you ever need it.

---

## 2. Before you start: business, documents and money

Both providers check who you are and what you sell. Prepare once, use for both.

### 2a. Decide how you sell: individual or company

| Option | Good for | Notes |
|---|---|---|
| **Individual / sole proprietor** (your own name, "trading as Reyoz") | Starting fast | Both accept individuals. Use exactly the name on your CNIC |
| **Pakistani company** (SMC-Pvt Ltd or Pvt Ltd, registered with SECP) | Looking established, separating money | Takes 1 to 3 weeks with SECP. The company needs its own bank account |
| **US LLC** (e.g. through Stripe Atlas) | Only if Polar can't pay out to Pakistan, or you later want Stripe | About $500 plus yearly costs and US tax filings. Not needed for Paddle |

Whatever you choose, **use the same legal name everywhere**: CNIC or company papers, Paddle, Polar, the payout account,
and `LEGAL_ENTITY` on the website.

### 2b. Documents to have ready

- [ ] CNIC or passport (clear scan, all corners visible)
- [ ] Proof of address in your name (utility bill or bank statement, last 3 months)
- [ ] Company only: SECP incorporation certificate and NTN
- [ ] NTN (FBR tax number), for the US tax forms (W-8BEN / W-8BEN-E)
- [ ] A support email on your domain that you answer: `support@reyoz.com`

### 2c. Bank and payout accounts

| Provider | Payout method from Pakistan |
|---|---|
| Paddle | **Payoneer** (recommended) or a USD bank wire to your Pakistani bank |
| Polar | Through **Stripe Connect Express**: a bank account in your country, in local currency (PKR), in your own name. Payoneer or Wise only work if they give a real local bank account that Stripe accepts |

### 2d. Website requirements (both providers check these)

Do the website steps in [../paddle-go-live/README.md](../paddle-go-live/README.md), **Step 1**. In short:
- The refund policy gives **at least 14 days on every payment**: done, at `/legal/refunds`
- `LEGAL_ENTITY`, `LEGAL_ADDRESS`, `LEGAL_JURISDICTION=Pakistan` set on Render
- Pricing, Terms, Privacy and Refund policy reachable without logging in (already true)

### 2e. Tax in Pakistan

Both providers pay you as an exporter of software. Register with **FBR (NTN)** and **PSEB** for the lower tax rate on IT
export income, bring payouts home through a bank, and keep each provider's monthly payout statements. Details are in
[../billing.md](../billing.md) ("Tax in Pakistan"). Confirm with a tax adviser.

---

## 3. Paddle: sandbox (test) setup

**Already done**, and working. For reference, the full steps are in [../billing.md](../billing.md) (section 1 of the
Paddle guide). The values you set on Render:

```
PADDLE_ENV=sandbox
PADDLE_CLIENT_TOKEN=test_…
PADDLE_API_KEY=pdl_sdbx_apikey_…        (permissions: products, prices, discounts, transactions,
                                          customers, addresses, customer portal sessions, subscriptions: write)
PADDLE_WEBHOOK_SECRET=pdl_ntfset_…
```

Paddle dashboard (sandbox): default payment link `https://reyoz.com/pay`; webhook `https://reyoz.com/api/billing/webhook/paddle`.

---

## 4. Polar: account creation, from Pakistan

### 4a. Check two things with Polar *before* you invest time

Send Polar support a short message (from the site's chat or the support email in their docs):

> Hi, I'm based in Pakistan and run Reyoz, an AI receptionist (SaaS) for roofing businesses: it answers website chats and
> voice calls for the business and books visits. Before I set up my account:
> 1. Can you pay out to a seller based in Pakistan (Stripe Connect Express), and to what kind of account?
> 2. Is an AI receptionist (chat and voice answering for a business, no voice cloning, no content generation for end users)
>    acceptable under your Acceptable Use Policy?

**Why:**
- Polar's list of payout countries includes Pakistan, but it pays through Stripe Connect, and Stripe's own public docs don't
  list Pakistan for cross-border payouts. Get it in writing.
- Polar's policy puts "chatbot generators" and AI voice tools under "closer review, may not be accepted". A clear
  description up front avoids a rejection later.

If either answer is **no**, Polar can't be your backup from Pakistan. See [Edge cases](#11-edge-cases-and-limits) for
the alternative.

### 4b. Create the production account

1. Go to **https://polar.sh** and sign up (email, Google or GitHub). Use your domain email, e.g. `asjid@reyoz.com`.
2. **Create an organization:** name `Reyoz`, slug `reyoz`.
3. **Organization details / profile:** website `https://reyoz.com`, support email `support@reyoz.com`, billing email `billing@reyoz.com`, and a clear
   description: *"AI receptionist software (SaaS) for roofing businesses: answers website chats and calls, captures leads
   and books visits. Monthly and yearly subscriptions."*
4. **Finance → Payout account:** start the **Stripe Connect** onboarding:
   - Country: **Pakistan**. If it isn't offered, stop and see section 11.
   - Type: individual or company (same as Paddle)
   - Personal details exactly as on your CNIC, ID upload, and a selfie if asked
   - Bank account in your name (local PKR account)
5. **Account review:** Polar reviews every organization before its first payout. Answer their questions quickly; it's the
   main thing that sets the speed.
6. **Tax form:** if asked, W-8BEN (individual) or W-8BEN-E (company), with your NTN as the foreign tax number.

### 4c. Speeding it up

- Start Polar **now**, while Paddle is your main provider. A backup that's still under review is no backup.
- Use the same name and address as on Paddle and your documents.
- Answer review emails within hours.
- Keep the website complete (pricing, legal pages, working sign-up, no "coming soon").

---

## 5. Polar: sandbox (test) setup

The sandbox is a **separate** Polar account at **https://sandbox.polar.sh**, with fake money and test cards. Do this the same
day as 4b; it doesn't need approval.

1. **Sign up** at https://sandbox.polar.sh and **create an organization** (`Reyoz Sandbox`).
2. **Access token** (this is what the app uses to talk to Polar):
   - **Settings → Developers → New token** (an *Organization Access Token*)
   - Name: `reyoz-server`. Expiry: the longest offered, with a reminder in your calendar
   - Scopes: tick every scope for **products, checkouts, discounts, subscriptions, customers, customer sessions, orders**
     (read and write)
   - Copy it (starts with `polar_oat_`). → **`POLAR_ACCESS_TOKEN`**
3. **Webhook:**
   - **Settings → Webhooks → Add endpoint**
   - URL: `https://reyoz.com/api/billing/webhook/polar`
   - Format: **Raw**
   - Events: every **subscription** event (created, active, updated, canceled, uncanceled, past_due, paused, resumed,
     revoked) and **order.paid**
   - Save, then copy the **secret** (starts with `whsec_`). → **`POLAR_WEBHOOK_SECRET`**
4. **Products:** nothing to do. The app creates a monthly and a yearly product for each plan the first time someone buys it.
   (If you'd rather make them yourself, use the exact plan prices and paste the product IDs into the plan editor, section 7.)
5. **Test card:** `4242 4242 4242 4242`, any future expiry, any CVC.

---

## 6. Render: the environment variables

**Render → reyoz-app → Environment.** Both providers' keys live here at the same time; that's what makes switching instant.

| Variable | Sandbox (testing) | Live (real money) | Where it comes from |
|---|---|---|---|
| `PUBLIC_URL` | `https://reyoz.com` | `https://reyoz.com` | Your site address, no trailing slash |
| `PADDLE_ENV` | `sandbox` | `live` | |
| `PADDLE_CLIENT_TOKEN` | `test_…` | `live_…` | Paddle → Developer tools → Authentication |
| `PADDLE_API_KEY` | `pdl_sdbx_apikey_…` | `pdl_live_apikey_…` | Same page, API keys |
| `PADDLE_WEBHOOK_SECRET` | sandbox `pdl_ntfset_…` | live `pdl_ntfset_…` | Paddle → Notifications → your destination |
| `POLAR_ENV` | `sandbox` | `production` | |
| `POLAR_ACCESS_TOKEN` | sandbox `polar_oat_…` | production `polar_oat_…` | Polar → Settings → Developers |
| `POLAR_WEBHOOK_SECRET` | sandbox `whsec_…` | production `whsec_…` | Polar → Settings → Webhooks → your endpoint |
| `BILLING_PROVIDER` | optional | optional | Only a default. The platform admin choice wins |

Rules:
- **Change a provider's values together.** A sandbox token with `POLAR_ENV=production` (or `test_` with `PADDLE_ENV=live`)
  breaks that provider.
- Paddle and Polar can be in **different** modes. For example, Paddle live while Polar is still in sandbox waiting for approval.
- After saving, wait for Render's redeploy to show **Live**.
- Keep a private copy of every value (a password manager), so you can restore them quickly.

`render.yaml` lists all of these, so a fresh Render setup asks for them.

---

## 7. Platform admin: what to set

Open **https://reyoz.com/platform/** → **Billing settings**.

1. **Provider cards:** each provider shows whether its keys are **Set**, its mode (Sandbox / Live / Production), its
   **webhook URL** (copy it into the provider), and how many businesses are paying through it.
2. **Payment provider for new sign-ups:** pick your main one (**Paddle**). Polar shows **Ready** once its keys are set.
3. **System checklist** (left menu) warns you if no **backup provider** is ready, or if businesses are still paying through
   a retired provider.
4. **Plans → each plan → Payment provider price ids:** leave Paddle and Polar empty (the app makes prices and products
   itself). Only fill them if you made products by hand, and **never mix sandbox and live IDs**.

---

## 8. Test both providers end to end

Do this in the **sandbox** for both, before going live and after any change.

### 8a. Paddle

1. Billing settings → new sign-ups: **Paddle**.
2. Sign up a new test business, Plan & billing → choose a plan → our checkout page opens → pay with `4242 4242 4242 4242`.
3. Check: "You're all set" → back in the dashboard → plan **Active** (or Trialing) within seconds.
4. Try: **Invoices & payment method**, **Cancel** then **Keep my plan**, a plan change, pause and restart, the declined
   card `4000 0000 0000 0002`.

### 8b. Polar

1. Billing settings → new sign-ups: **Polar**.
2. Sign up another test business, choose a plan → **Polar's checkout page** opens with the email already filled in → pay
   with `4242 4242 4242 4242`.
3. Check: you return to Plan & billing and the plan shows **Active** (or Trialing) within seconds. In the Polar sandbox
   dashboard: the customer, the subscription and the order. **Settings → Webhooks →** deliveries show **200**.
4. Try the same: portal, cancel / keep, plan change, pause / restart.

### 8c. The failover drill (the important one)

1. Billing settings → new sign-ups: **Paddle**. Subscribe test business **A** through Paddle.
2. Switch new sign-ups to **Polar**.
3. On the **Paddle** card, press **Retire** and confirm.
4. Log in as business A → **Plan & billing** shows *"Please re-enter your card to keep your plan"* → **Re-enter card** →
   Polar's checkout shows **no charge today** (a free period until A's paid Paddle period ends) → pay with the test card.
5. Check:
   - A shows the same plan, now billed by Polar
   - In Paddle sandbox, A's subscription is **cancelled** (at period end)
   - A's billing history (platform admin → Organisations → A) shows `moved.old_subscription_cancelled`
   - The Paddle card says 0 paying businesses
6. Undo: switch new sign-ups back to **Paddle**, then press **Bring back** on the Paddle card.

---

## 9. Going live with both

1. **Paddle live:** follow [../paddle-go-live/README.md](../paddle-go-live/README.md) (Steps 2 to 6).
2. **Polar live**, once the production account is approved and payouts are connected:
   - In the **production** dashboard (polar.sh), repeat section 5 steps 2 and 3: a production access token, and a
     production webhook endpoint with the same URL and events.
   - On Render: `POLAR_ENV=production`, the production `POLAR_ACCESS_TOKEN` and `POLAR_WEBHOOK_SECRET`.
   - Do **one real purchase** through Polar yourself (switch new sign-ups to Polar for 10 minutes, buy the cheapest plan
     with your own card, refund it in Polar, switch back to Paddle).
3. Leave **Paddle as the provider for new sign-ups**, and Polar **Ready** as the backup.

The app keeps sandbox and live products, prices and discounts apart, for both providers, so switching modes never mixes
them up.

---

## 10. The failover runbook: when something goes wrong

### Scenario A: Paddle restricts, freezes or closes your account

1. **Platform admin → Billing settings → new sign-ups: Polar.** New customers can pay again within a minute.
2. **Paddle card → Retire.** Every business paying through Paddle is asked to re-enter their card.
3. **Email those businesses.** The Paddle card shows how many; open **Organisations** to see each business's provider. Suggested text:
   > We've moved to a new payment provider. Please open Plan & billing in your dashboard and press **Re-enter card**. Your
   > plan stays the same and you won't be charged until your current period ends.
4. Watch the **System checklist**: "Nobody is still paying through Paddle" turns green as they move.
5. If Paddle's API can't be reached, the app can't cancel the old subscriptions itself. The business's billing history shows
   `moved.old_subscription_cancel_failed` with what to do. Cancel those in Paddle by hand once you have access, or ask
   Paddle support to. Paddle usually stops charging a restricted account anyway.

### Scenario B: Paddle is down for a few hours

- Switch **new sign-ups to Polar** only. Don't retire Paddle: existing Paddle customers keep renewing when it's back.
- Switch back when Paddle is up.

### Scenario C: webhooks stop arriving (plans stay "Pending" after paying)

- Check the provider's webhook delivery log (Paddle → Notifications; Polar → Settings → Webhooks).
- Common causes: the secret on Render doesn't match the endpoint (e.g. after recreating it), `PUBLIC_URL` changed, the endpoint
  was disabled after repeated failures (Polar disables after 10 in a row: re-enable it), or the site was down.
- Both providers retry failed deliveries; once fixed, the plans switch on by themselves.

### Scenario D: a key expired or was revoked

- The provider card shows **Missing** or checkouts fail with a permission error. Make a new key with the same permissions,
  update it on Render, wait for the redeploy.

### Scenario E: Polar (the backup) has a problem

- Nothing to do while Paddle is the main provider. Fix Polar calmly, then run the drill (8c) again.

### Bringing a provider back

Switch new sign-ups to it, then press **Bring back** on its card. Businesses that already moved stay where they are.

---

## 11. Edge cases and limits

| Situation | What happens |
|---|---|
| A customer on a retired provider never re-enters their card | Their old subscription keeps running at the old provider until it ends or the provider stops it. When it ends, the plan ends (status canceled) and they see the plans to choose again |
| A customer re-enters their card twice | Once the first checkout has gone through, the banner disappears, so there's nothing to pay again. If they had two checkout tabs open and paid in both, refund and cancel the extra one in the provider's dashboard |
| Moving during a free trial | The rest of the trial carries over to the new provider |
| Moving while **past due** (last payment failed) | No free period: the new provider charges straight away, which settles them |
| First-month 30% offer | Not given again when moving an existing subscriber |
| Coupons | Each provider has its own copy; the app creates it at the new provider on first use |
| Referral credit | Stays in the app's own ledger, whichever provider is used |
| Pausing | Works with both. A pause at the old provider doesn't carry over: they re-enter their card and pause again if they want |
| Currencies | USD everywhere, GBP for UK businesses: both providers support both |
| Polar can't pay out to Pakistan (4a = no) | Use a different backup merchant of record that pays to Payoneer, such as **FastSpring** (larger company, slower sign-up), or form a **US LLC** and use Stripe as the backup. Each needs its own provider module, built like Polar's |
| Polar rejects the product type | Same as above |
| Paddle and Polar both unavailable | Switch new sign-ups to **Manual**: plans switch on without payment, and you invoice those businesses yourself later (e.g. by bank transfer). The platform keeps working |
| Refunds | Done in the provider that took the payment (Paddle or Polar dashboard) |
| Checkout look | Paddle uses our own checkout page; Polar uses Polar's hosted page (light theme, your organization name and logo from Polar's settings) |

---

## 12. Monthly fire drill

Once a month, 15 minutes, in the **sandbox**:

- [ ] Both provider cards show keys **Set** and the right mode
- [ ] System checklist: "A backup payment provider is ready" is green
- [ ] Run the failover drill (8c) with a test business, then undo it
- [ ] Check the API keys / tokens aren't expiring in the next 30 days
- [ ] Check both webhook endpoints show recent **200** deliveries

---

## Quick checklist

**Accounts**
- [ ] Website fixes done (refund policy, legal details)
- [ ] Paddle sandbox ✅, Paddle live verified + domain approved
- [ ] Polar: support confirmed payouts to Pakistan and the product type
- [ ] Polar production account created, payout account connected, review passed
- [ ] Polar sandbox account, access token and webhook

**Render**
- [ ] `PADDLE_ENV`, `PADDLE_CLIENT_TOKEN`, `PADDLE_API_KEY`, `PADDLE_WEBHOOK_SECRET`
- [ ] `POLAR_ENV`, `POLAR_ACCESS_TOKEN`, `POLAR_WEBHOOK_SECRET`
- [ ] `PUBLIC_URL=https://reyoz.com`

**Platform admin**
- [ ] New sign-ups: Paddle. Polar shows Ready
- [ ] System checklist: backup provider ready
- [ ] Plans: no sandbox IDs pasted

**Tests**
- [ ] Paddle checkout (8a), Polar checkout (8b), failover drill (8c), all in sandbox
- [ ] One real purchase on each in live, refunded
