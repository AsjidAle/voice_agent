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
- Checkout: a transaction; the owner is sent to its `checkout.url`. Set a **default payment link** in
  Paddle > Checkout settings, or Paddle won't return one. Products and prices are created on the fly when a
  plan has no Paddle price id.
- Customer portal: `POST /customers/{id}/portal-sessions`. Cancel = cancel at the next billing period.
- Paddle has no simple customer balance API, so referral credit stays in our ledger (apply it by hand,
  e.g. as a Paddle adjustment, until that's automated).
- **Webhook**: Developer tools > Notifications > New destination, URL
  `https://<PUBLIC_URL>/api/billing/webhook/paddle`, events `subscription.*`, `transaction.completed`,
  `transaction.payment_failed`. Put the secret key in `PADDLE_WEBHOOK_SECRET`. Signature:
  `Paddle-Signature: ts=…;h1=…` = HMAC-SHA256 of `"{ts}:{body}"`, 5 minute tolerance.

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


## Switching payment provider

The provider used for **new** checkouts and trials is picked in the platform admin (Billing settings); `BILLING_PROVIDER`
is only the starting default. Businesses already subscribed stay on the provider they signed up with, so their invoices,
cancellations and webhooks keep working. A provider can only be switched on once its keys are set on the server. To add
another provider, write a module in `app/billing/providers/` with the same interface and list it in `registry()`.

## Free trial with a card

With Stripe or Paddle active, a new business starts with billing status `pending`: it has the free features until the owner
adds a card at checkout, which starts the 14-day trial (Stripe: `trial_period_days` + `payment_method_collection=always`;
Paddle: set the trial on the price in Paddle). The card is first charged when the trial ends unless they cancel. In manual
(test) mode the trial starts straight away.

## Crypto payments (planned)

See [crypto-payments.md](crypto-payments.md): one unique payment address per invoice so every payment is matched to its
business, stablecoins only (USDT, USDC and other major stablecoins), NOWPayments first, invoice-based renewals.
