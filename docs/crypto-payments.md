# Accepting crypto payments: plan

Status: **plan only, not built yet.** Decided: **stablecoins only** (USDT, USDC and the other major stablecoins); no Bitcoin
or other volatile coins. This document explains how Reyoz can take payments in crypto and, above all, how
we always know **which business paid**. Part 1 is in plain English. Part 2 is the technical design for whoever builds it,
written to fit the billing system that already exists ([billing.md](billing.md)).

---

## Part 1: how it works, in plain English

### The problem

With cards, Stripe or Paddle tells us "business X paid invoice Y". With crypto, money simply arrives in a wallet. If every
customer sends to **one shared wallet address**, all we see is "79 USDT arrived from address TQ3…", and that address
tells us nothing about who they are. Customers also often pay **from an exchange** (Binance, Coinbase, Kraken…), where the
sending address belongs to the exchange and is shared by thousands of people.

So you're right: with one address you can't reliably tell who paid. **The fix is to never use one address for everyone.**

### The answer: a new payment address for every invoice

When a business clicks **Pay with crypto**, we create an invoice and give it **its own, brand-new payment address**, used for
that one invoice and nothing else. We save "address A belongs to invoice 123 for Harrogate Roofing, £79" **before** they pay.

When money arrives at address A, there is only one possible payer: the business that invoice belongs to. It works like a bank
transfer reference, except **the address itself is the reference**, so the customer can't forget to type it.

```
 Business clicks "Pay £79 with crypto (USDC)"
            │
            ▼
 We create invoice #123  ──►  new address A (only for #123)  ──►  shown with a QR code + exact amount + 30-min timer
            │
 Customer sends USDC to A from any wallet or exchange
            │
            ▼
 Payment provider watches the blockchain: "A received 79.00 USDC, 3 confirmations"
            │
            ▼
 It calls our webhook: "invoice #123 paid"  ──►  we switch on the plan for Harrogate Roofing, email a receipt
```

Nobody has to work out who sent what. The match is automatic, just like cards.

### Who creates the addresses and watches the blockchain

We don't build that ourselves at first. We use a **crypto payment processor**. It's the crypto version of Stripe:

- it creates the unique address for each invoice
- it shows the customer a payment page with a QR code
- it locks the exchange rate for a short time
- it watches the blockchain and waits for enough confirmations
- it tells our server "invoice 123 is paid" (a webhook, exactly like Stripe's)

The options, in short:

| Option | What it is | Good | Watch out |
|---|---|---|---|
| **NOWPayments** | Hosted processor | Hundreds of coins, stablecoins on cheap networks, webhooks, can send funds straight to your own wallet | Fee per payment (around 0.5%, check current pricing) |
| **Coinbase Commerce** | Hosted processor from Coinbase | Well-known brand, USDC and major coins, simple | Fewer coins; fee per payment (check current pricing) |
| **BTCPay Server** | Free, open-source software **you run yourself** | No fees to anyone, you hold your own keys | Built around Bitcoin; stablecoins only through plugins, so a weaker fit now that we're stablecoins-only |
| Cryptomus, OxaPay, CoinPayments | Other hosted processors | Similar features | Check reputation, fees and which countries they serve |

**Recommendation: NOWPayments.** Because we're taking many stablecoins on many networks, the processor with the widest
stablecoin and network list fits best. NOWPayments covers USDT and USDC on all the main networks, plus most other major
stablecoins. Coinbase Commerce is simpler but focuses on USDC and a few networks. Both need no blockchain expertise and fit our
billing code like another Stripe. Check the processor's current coin list before launch; the allow-list below is ours, so we
only show coins the processor supports **and** we've switched on.

### What we accept: stablecoins only

**Decided: stablecoins only.** A stablecoin is pegged to a normal currency, so £79 paid is still worth about £79 tomorrow.

**Starting allow-list** (switchable per coin and per network in the platform admin):

| Stablecoin | Pegged to | Networks to offer |
|---|---|---|
| **USDT** (Tether) | US dollar | Tron (TRC-20), Ethereum, BNB Chain, Polygon, Solana, Arbitrum, TON |
| **USDC** (Circle) | US dollar | Ethereum, Base, Polygon, Solana, Arbitrum, Optimism, Avalanche |
| **DAI / USDS** (Sky, formerly MakerDAO) | US dollar | Ethereum, Polygon, Base |
| **PYUSD** (PayPal USD) | US dollar | Ethereum, Solana |
| **FDUSD** (First Digital) | US dollar | BNB Chain, Ethereum |
| **TUSD**, **USDP** | US dollar | Ethereum (on, if the processor supports them) |
| **EURC** (Circle) | Euro | Ethereum, Base, Solana (for euro customers) |

Rules for "all stablecoins":
- **Only fiat-backed or well-collateralised stablecoins**, never algorithmic ones. Those can lose their peg overnight, as TerraUSD
  (UST) did in 2022.
- **Each coin and network can be switched off in seconds** from the platform admin, e.g. if a coin drifts away from $1 or a
  network has problems.
- **Cheapest networks are shown first** (Tron, Base, Polygon, Solana, BNB Chain). Ethereum mainnet is still offered, but labelled
  "higher network fee".
- **Our plans are in pounds; most stablecoins are dollars.** Each invoice converts the pound price at the live GBP/USD (or
  GBP/EUR) rate, locks it for 30 minutes, and records the rate for your accounts. US customers on dollar prices pay the exact
  amount.
- **No conversion needed to stay safe from price swings.** You can keep the stablecoins, or have the processor convert payouts to
  pounds or dollars if you prefer cash in the bank.

### The big difference from cards: crypto can't be charged automatically

With a card, Stripe charges it every month. With crypto, **nobody can take money from a wallet**; the customer has to send
it each time. So crypto plans work like this:

- **Pay per period, in advance.** Monthly or yearly. Yearly is the friendliest (one payment a year) and has the 2 months free.
- **Renewal reminders.** 7 days before the period ends we email a new invoice link and show it in the dashboard; reminders at
  3 days and on the day.
- **Grace period.** If it isn't paid when the period ends, the plan stays on for 3 days, then drops to the free features.
  Nothing is deleted.
- **Free trial.** The card rule ("add a card to start the trial") can't apply to crypto. Choose one of:
  - (a) crypto customers pay the first period up front and get the 14 days added on top, **or**
  - (b) they start the trial without paying, and the first invoice is due on day 14.

  We recommend (a): it stops trial abuse in the same way the card does.

### Problems that will happen, and what we do

| Situation | What happens |
|---|---|
| **Pays a bit less** (exchange took a withdrawal fee) | Under a small tolerance (e.g. 1% or 50p): accept as paid. More than that: invoice shows "underpaid by X", and they send the rest to the **same** address within 24 h. |
| **Pays too much** | Accept; the extra becomes **account credit** (we already have a credit ledger) and comes off the next invoice. |
| **Pays after the invoice expired** (rate was locked for 30 min) | Money still arrives at their unique address, so we still know who it is. Accept it at the new rate, or credit it, depending on the amount. |
| **Sends on the wrong network** (e.g. USDT on Ethereum to a Tron address) | Can sometimes be recovered by the processor, sometimes not. The pay page shows the network in big letters to prevent it. |
| **Sends to an old or different address of ours** | Because every address belongs to exactly one invoice, we still know who it is and handle it by hand from the admin panel. |
| **Wants a refund** | Crypto can't be pulled back. We ask for a refund address, check it, and send it ourselves (or through the processor). Refunds are in the same coin at the original amount. |
| **Says "I paid" but nothing shows** | Ask for the **transaction ID** (every exchange shows it). The admin panel looks it up and shows which invoice address it went to. |

### Legal, tax and safety

None of this is legal or tax advice; please check with an accountant before launch. The main points to raise with them:

- **Tax:** crypto received is income at its value **in pounds (or dollars) on the day it arrives**. VAT or sales tax on the
  plan still applies, exactly as with card payments. Every crypto invoice stores the fiat value and exchange rate for your
  records.
- **Rules about who you take money from:** hosted processors screen for sanctioned or stolen funds. If we ever self-host,
  we'd be responsible for that ourselves.
- **Your Terms:** the Terms and Refund Policy need a short crypto section covering network fees, rate locks, refunds in the
  same coin, and that renewals aren't automatic.
- **Stablecoin issuers can freeze coins** (Tether and Circle sometimes freeze addresses linked to crime). Good processors screen
  incoming funds; keep payouts moving to your own wallet or bank rather than letting large balances sit.
- **Keys:** Reyoz's servers must **never** hold the private keys that can spend your money. Funds go to your own wallet (a
  hardware wallet or multi-signature wallet for larger amounts); the server only ever needs read-only "watch" access.

### Decisions needed from you

1. **Processor:** NOWPayments (recommended for the widest stablecoin list) or Coinbase Commerce?
2. ~~Coins and networks~~ **Decided:** stablecoins only, using the allow-list above.
3. **Keep or convert:** keep the stablecoins in your wallet, or have the processor pay out in pounds/dollars?
4. **Trial for crypto customers:** (a) pay first period + 14 extra days, or (b) trial first, invoice on day 14?
5. **Monthly as well as yearly?** Yearly-only keeps reminders down; monthly is easier to start.
6. **Countries:** any you won't accept crypto from? Processors have their own restricted lists too.

---

## Part 2: technical design

### Fits the existing provider system

`app/billing/providers/` already has one interface for Stripe, Paddle and Manual, and the platform admin can switch the
provider for new checkouts. Crypto becomes another entry in `registry()`, but it is **invoice-based instead of
subscription-based**:

- `crypto_nowpayments` (or `crypto_coinbase`) are hosted processor adapters.
- Crypto is **offered alongside** the card provider at checkout ("Pay by card" / "Pay with crypto"). It doesn't replace it, so
  the switch in Billing settings stays for cards, and a separate toggle enables crypto.

| Provider method | Crypto behaviour |
|---|---|
| `create_checkout(tenant, plan, interval, coupon)` | Create a `billing_invoices` row, then create a processor invoice with `order_id = invoice._id` and our webhook URL; return its hosted pay URL. |
| `verify_and_parse_webhook(headers, body)` | Verify the processor's signature (NOWPayments: HMAC-SHA512 of the sorted JSON with the IPN secret; Coinbase Commerce: HMAC-SHA256 `X-CC-Webhook-Signature`). Map statuses to our events. |
| `cancel` / `resume` | Local only: there's nothing to stop at the processor. Cancel = no more renewal invoices. |
| `change_plan` | Upgrade: invoice for the pro-rated difference. Downgrade: from the next period. |
| `portal_url` | Our own page in the dashboard: invoices, receipts, the "Pay" button for open invoices. |
| `sync_coupon` | Not needed: the discount is applied to the invoice amount before the processor invoice is created. |

### Attribution: the core rule

1. **Every invoice gets its own deposit address**, made by the processor (hosted) or derived by us from an **xpub**
   (BTCPay / self-built). The address is stored on the invoice **before** it's shown to the customer.
2. **Every payment is matched by the address it arrived at**, never by sender address, amount, or a note typed by the customer.
3. The processor's webhook carries our `order_id`; we also check that the **address and amount in the webhook match** what we
   stored. A webhook that doesn't match is logged and ignored.
4. Addresses are **never reused**. A late payment to an old invoice address still belongs to that invoice's business (handled
   as "late" or "credit", see the table in Part 1).
5. A support lookup by **transaction ID** finds the receiving address, then the invoice, then the business.

Self-built option (only if we leave hosted processors): on EVM chains use per-invoice deposit addresses created with CREATE2
forwarders that sweep to the treasury, or a payment-router contract that tags each payment with the invoice id; on Tron and
Solana, per-invoice derived addresses or a memo/reference field. The server keeps **no private keys**. Watch the chains
through an indexer (e.g. Alchemy or QuickNode webhooks). This is considerably more work, and many networks, which is why we
start hosted.

### Data model

`billing_invoices` (new; also useful later for manual and enterprise invoices):

```
{_id "inv_...", tenant_id, provider "crypto_nowpayments", kind "new"|"renewal"|"upgrade",
 plan_id, interval, period_start, period_end,
 amount_cents, currency "gbp"|"usd", discount_cents, credit_applied_cents,
 pay_currency "usdt"|"usdc"|"dai"|..., network "tron"|"base"|..., pay_address, pay_amount "79.000000", rate, rate_locked_until,
 processor_invoice_id, pay_url,
 status "open"|"seen"|"confirming"|"paid"|"underpaid"|"overpaid"|"expired"|"void"|"refunded",
 received_amount, txids [..], confirmations, paid_at, fiat_value_at_receipt_cents,   # for tax records
 fx_rate_gbp_usd,                                                                     # plan price -> stablecoin amount
 created_at, expires_at, reminders_sent [..]}
```

`tenant.billing` gets `provider: "crypto_*"`, `status` as today, `current_period_end`, `cancel_at_period_end`, and
`renewal: "manual"` (no automatic charge).

### Lifecycle

```
open ──(tx seen in mempool)──► seen ──(N confirmations)──► paid ──► activate/extend period, receipt, referral conversion
  │                               │
  │                               └──(amount short beyond tolerance)──► underpaid ──(top-up)──► paid
  └──(rate lock passed, nothing received)──► expired   (a payment arriving later is still matched by its address)
```

Confirmations to count as paid: decided per network. The processor default is fine to start (it handles this).

### Renewals (a small scheduler)

The app needs a background job (it doesn't have one yet; the same job can send trial-ending emails for card customers too):

- **Daily:**
  - for crypto businesses whose period ends in 7 days, create the renewal invoice and email the link
  - remind at 3 days and on the day
  - at period end + 3 days unpaid, set `status=past_due`, then `none` (free features), and email
- **Hourly:** re-check `seen`/`confirming` invoices against the processor's API, in case a webhook was missed.

### Dashboard and admin changes

- **Owner, Plan & billing:**
  - "Pay by card" / "Pay with crypto" on each plan.
  - Open invoices list: amount, coin and network, QR, address with a copy button, countdown, live status
    ("Waiting for payment… Seen on the network… 2 of 3 confirmations… Paid").
  - Receipts list. Banners for "Renewal due in 7 days" and "Underpaid by 3.20 USDC: send the rest to the same address".
- **Platform admin:**
  - A Crypto settings card: processor keys set or missing, the stablecoin allow-list (on/off per coin and network), tolerance %,
    grace days, trial rule.
  - All crypto invoices, with filters (underpaid, expired with funds, late).
  - **Lookup by transaction ID or address.**
  - Actions:
    - mark paid by hand, with a note (audit-logged)
    - apply as credit
    - record a refund, with the refund txid
    - void
- **Legal pages:** a crypto section in Terms and the Cancellation & Refund Policy.

### Security checklist

- Webhooks: verify the signature, check `order_id` + address + amount against our record, idempotent by processor event id
  (the `webhook_events` collection already exists).
- No private keys or seed phrases on the app server; processor API keys only in `.env`; payouts to a hardware or multisig wallet.
- Amounts stored as strings or integers in the smallest unit (never floats); fiat value recorded at receipt for accounting.
- Refunds always go to an address the customer gives, confirmed by email from the account owner; large refunds need a second
  approver in the platform admin.
- Rate limits on invoice creation, so nobody can mint thousands of addresses.

### Build phases

1. **Hosted processor, stablecoins:** `billing_invoices`, the NOWPayments (or Coinbase Commerce) adapter, the pay page in Plan &
   billing, webhooks, receipts, platform admin list + lookup + manual actions. Yearly plans first.
2. **Renewals:** the scheduler, reminders, grace period, monthly crypto plans, underpaid/overpaid handling, credits.
3. **Legal and tax polish:** crypto sections in Terms and the Refund policy, CSV export of crypto receipts with fiat values.
4. **Optional:** more stablecoins and networks as customers ask; a self-built watcher only if volume makes processor fees matter.

### Testing before launch

- Use the processor's **sandbox** (NOWPayments sandbox) and test stablecoins on test networks (e.g. test USDC on Base Sepolia).
- Scenarios:
  - exact pay
  - underpay within and beyond tolerance
  - overpay
  - pay after expiry
  - two payments to one address
  - wrong network
  - missed webhook (recovered by the hourly check)
  - duplicate webhook
  - forged webhook (rejected)
  - a renewal cycle with grace and lapse
  - refund
