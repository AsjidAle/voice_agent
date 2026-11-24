# Kelviq: set up and go live

Kelviq (kelviq.com) runs the hosted checkout and the recurring subscriptions; card payments go through Stripe behind it.
It sits next to Paddle and Polar: switch new checkouts to it in **Platform admin › Billing settings**, and businesses
already paying through another provider stay where they are. Code: `app/billing/providers/kelviq.py`.

Do everything in **Sandbox** first, test a payment, then repeat the same steps in **Production**. Sandbox and production
are separate: their keys, plans and webhooks don't carry across.

---

## 1. Make the plans in Kelviq

Kelviq sells a plan by its **identifier** plus a period (monthly or yearly).

1. Kelviq dashboard (Sandbox mode) › **Product catalog** › your product › **Plans** › **Create plan**.
2. Make one Kelviq plan for each Reyoz plan businesses can buy (see Platform admin › Plans).
3. **Identifier:** use the Reyoz plan's id, e.g. `starter`, `pro`, `business`. Then nothing else is needed. If you use a
   different identifier, paste it into the Reyoz plan editor (Plans › edit › *Payment provider price ids* › Kelviq).
4. **Prices:** turn on **Monthly** and **Yearly**, with the same amounts as in Reyoz. Add a localised price for each
   currency you sell in (GBP for UK businesses, USD, …).
5. **Publish** the plan.

Free trials are set by Reyoz at checkout, so the plans don't need one.

**Tax (important):** by default Kelviq **adds tax on top** of the price at checkout. Reyoz prices include tax, as with
Paddle and Polar, so on **each plan**: open it › **⋯** (top right) › **Tax behavior** (or click *"Tax added at checkout"*
under the plan name) › switch on **Include tax in prices** › tick **every currency** (USD, GBP, EUR…) › save. This is a
dashboard setting only: the API can't change it for plan checkouts.

**Prices:** the USD price must be the Reyoz USD price and the GBP localised price the Reyoz GBP price (Platform admin ›
Plans). Kelviq shows each buyer the price for where they are.

## 2. Server API key

Kelviq › **Developers › API keys** (dashboard in Sandbox mode) › create a **Server API key**. Copy it.

## 3. Webhook

Kelviq › **Developers › Webhooks** › **Add endpoint**:

- **URL:** `https://reyoz.com/api/billing/webhook/kelviq`
- **Events:** `checkout.completed`, `subscription.created`, `subscription.updated`, `subscription.plan_changed`,
  `subscription.paused`, `subscription.resumed`, `subscription.cancelled`, `invoice.paid`, `invoice.payment_failed`
- Save, then copy the **signing secret** (starts with `kq_whsec_`).

## 4. Render settings

Render › reyoz-app › **Environment**:

```bash
KELVIQ_ENV=sandbox                 # production when you go live
KELVIQ_API_KEY=...                 # the server API key from step 2
KELVIQ_WEBHOOK_SECRET=kq_whsec_... # from step 3
```

Save. Render restarts the app.

## 5. Switch it on and test

1. Platform admin › **Billing settings**: the Kelviq card shows both keys as **Set**. Choose **Kelviq** under
   *Payment provider for new sign-ups*.
2. Sign up a test business (or use one), go to **Plan & billing**, choose a plan and pay with the test card
   `4242 4242 4242 4242`, any future date, any CVC.
3. You land back on Plan & billing with the plan active. In Platform admin › Organisations, the business shows
   **Kelviq**, its plan and *Active*.
4. Try **Manage billing** (opens Kelviq's billing portal), a plan change, and **Cancel plan** (stays active until the
   period ends).

Other test cards: `4000 0000 0000 0002` (declined), `4000 0000 0000 0341` (saves, then renewals fail: tests past-due).
To test renewals quickly, ask Kelviq support (hi@kelviq.com) to turn on *daily billing* for your sandbox.

## 6. Go live

Repeat steps 1–3 with the dashboard in **Production** mode (plans, a production server API key, a production webhook
with its own secret), then on Render set `KELVIQ_ENV=production` and the production key and secret.

---

## How it works

- Each business becomes a Kelviq customer whose **customer id is the Reyoz business id**, so every webhook names the
  business directly.
- Checkout goes to Kelviq's hosted page, with the owner's email filled in and locked. Discount codes and the first-month
  offer are created at Kelviq automatically (Kelviq codes are upper-case letters and digits, so `spring-20` becomes
  `SPRING20` there).
- A plan change can make Kelviq replace the subscription with a new one; Reyoz follows the new one, and the old
  ("superseded") one is ignored.
- Kelviq has no documented API to pause a plan or undo a cancellation, so those go through **Manage billing** (Kelviq's
  portal). The webhooks keep Reyoz in step.

## If something goes wrong

| Symptom | Check |
| :--- | :--- |
| "Kelviq refused the request" at checkout | The plan identifier exists and is **published** in this mode, with a price for that period and currency |
| Paid, but the plan didn't switch on | Kelviq › Webhooks › delivery log: a 400 means the secret on Render doesn't match this endpoint |
| Works in sandbox, not in production | Production needs its own key, plans and webhook (step 6) |
