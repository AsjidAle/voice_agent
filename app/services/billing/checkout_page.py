"""Server-rendered Paddle inline checkout page and payment-link redirect resolution."""
import re

from app.models import db, plans
from app.resources.views import checkout as checkout_view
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


def render_checkout_html(txn):
    """Return rendered checkout HTML for a valid transaction, or None if invalid/disabled."""
    if not is_valid_checkout_txn(txn):
        return None

    tenant = db.tenants.find_one(
        {"billing.pending_checkout.transaction_id": txn},
        {"billing.pending_checkout": 1},
    )
    pending = ((tenant or {}).get("billing") or {}).get("pending_checkout") or {}
    interval = pending.get("interval") or "month"
    plan = (
        plans.localise(plans.get(pending.get("plan_id")), pending.get("currency"))
        if pending
        else None
    )

    plan_name = None
    price_text = ""
    tagline = ""
    features = []
    if plan:
        plan_name = plan["name"]
        currency = plan.get("currency") or "usd"
        price_text = _format_money(plan["price"][interval], currency)
        tagline = plan.get("tagline") or ""
        features = [
            plans.FEATURE_LABELS[f]
            for f in (plan.get("features") or [])
            if f in plans.FEATURE_LABELS
        ]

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
    return checkout_view.render_checkout_page(
        brand=config.BRAND_NAME,
        attrs=attrs,
        env=env,
        plan_name=plan_name,
        price_text=price_text,
        interval=interval,
        tagline=tagline,
        features=features,
    )
