"""Server-rendered Paddle inline checkout page and payment-link redirect resolution."""
import html
import re

from app.models import db, plans
from app.services.billing.providers.paddle import env_of as paddle_env_of
from app.utils import config

_TXN_RE = re.compile(r"txn_[a-z0-9]{10,40}")
_CURRENCY_SYMBOLS = {"gbp": "£", "usd": "$", "eur": "€"}


def _format_money(cents, currency):
    symbol = _CURRENCY_SYMBOLS.get(currency, currency.upper() + " ")
    value = (cents or 0) / 100
    if value == int(value):
        return f"{symbol}{value:,.0f}"
    return f"{symbol}{value:,.2f}"


def is_valid_checkout_txn(txn):
    return bool(_TXN_RE.fullmatch(txn or "") and config.PADDLE_CLIENT_TOKEN)


def pay_redirect_target(txn):
    if not is_valid_checkout_txn(txn):
        return "/dashboard#/billing"
    return f"/checkout/{txn}"


def _build_plan_summary(pending_checkout):
    esc = html.escape
    interval = pending_checkout.get("interval") or "month"
    plan = plans.localise(plans.get(pending_checkout.get("plan_id")), pending_checkout.get("currency")) if pending_checkout else None

    if not plan:
        return (
            '<p class="eyebrow">Your plan</p>'
            '<h1 id="plan-name">Your subscription</h1>'
            '<p class="price" id="headline"></p>'
        )

    currency = plan.get("currency") or "usd"
    price = _format_money(plan["price"][interval], currency)
    features_html = "".join(
        f"<li>{esc(plans.FEATURE_LABELS[f])}</li>"
        for f in (plan.get("features") or [])
        if f in plans.FEATURE_LABELS
    )
    tagline_html = f'<p class="tag">{esc(plan.get("tagline") or "")}</p>' if plan.get("tagline") else ""
    list_html = f'<ul class="feats">{features_html}</ul>' if features_html else ""

    return (
        f'<p class="eyebrow">Your plan</p>'
        f'<h1>{esc(plan["name"])}</h1>'
        f'<p class="price" id="headline"><b>{price}</b> <span>/ {interval}</span></p>'
        f"{tagline_html}"
        f"{list_html}"
    )


def render_checkout_html(txn):
    """Return rendered checkout HTML for a valid transaction, or None if invalid/disabled."""
    if not is_valid_checkout_txn(txn):
        return None

    esc = html.escape
    tenant = db.tenants.find_one(
        {"billing.pending_checkout.transaction_id": txn},
        {"billing.pending_checkout": 1},
    )
    pending = ((tenant or {}).get("billing") or {}).get("pending_checkout") or {}
    interval = pending.get("interval") or "month"
    summary = _build_plan_summary(pending)

    env = paddle_env_of(None, config.PADDLE_CLIENT_TOKEN)
    attrs = {
        "token": config.PADDLE_CLIENT_TOKEN,
        "env": env,
        "txn": txn,
        "customer": pending.get("customer_id") or "",
        "address": pending.get("address_id") or "",
        "interval": interval,
        "done": "/dashboard#/billing/done",
        "back": "/dashboard#/billing",
    }
    data_attrs = " ".join(f'data-{k}="{esc(v)}"' for k, v in attrs.items())
    brand = esc(config.BRAND_NAME)
    test_banner = '<span class="test">Test mode: use card 4242 4242 4242 4242</span>' if env != "live" else ""

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Checkout · {brand}</title><link rel="icon" href="/site/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/app/checkout.css?v=1"></head>
<body {data_attrs}><div class="backdrop">
<main class="sheet" role="dialog" aria-modal="true" aria-labelledby="pay-h">
  <a class="close" href="/dashboard#/billing" aria-label="Back to Plan &amp; billing">&times;</a>
  <section class="summary">
    <div class="brand"><img src="/site/favicon.svg" alt="" width="26" height="26"> {brand}</div>
    {summary}
    <dl class="totals" id="totals" hidden>
      <div><dt>Subtotal</dt><dd id="t-sub"></dd></div>
      <div id="r-disc" hidden><dt id="t-disc-l">Discount</dt><dd id="t-disc"></dd></div>
      <div><dt>Tax</dt><dd id="t-tax"></dd></div>
      <div class="due"><dt>Due today</dt><dd id="t-total"></dd></div>
    </dl>
    <p class="then" id="then"></p>
    <p class="fine">Cancel any time from Plan &amp; billing. <a href="/legal/refunds" target="_blank" rel="noopener">14-day money-back guarantee</a></p>
  </section>
  <section class="pay">
    <h2 id="pay-h">Payment</h2>{test_banner}
    <div class="frame" id="frame"><div class="checkout-frame"></div><p class="loading" id="msg">Loading secure payment form…</p></div>
    <p class="secure"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>
      Card details go straight to Paddle, our payment provider. We never see or store them.</p>
  </section>
  <div class="done" id="done" hidden><div class="tick">✓</div><h2>You're all set</h2><p>Payment received. Taking you back to your dashboard…</p></div>
</main></div>
<script src="https://cdn.paddle.com/paddle/v2/paddle.js"></script><script src="/app/pay.js?v=2"></script></body></html>"""
