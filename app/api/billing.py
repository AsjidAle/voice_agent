"""Owner billing + referrals API (owner-only via ROLE_RULES in app/auth.py) and provider webhooks.
Logic lives in app/billing; shapes in the HTTP contracts of app/main.py."""
from typing import Literal

import html
import re

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import config, db
from ..auth import tenant_for_admin
from ..billing import credits, entitlements, providers, referrals, service, store
from ..billing.providers.paddle import env_of as paddle_env_of
from ..services.common import out

router = ApiRouter()


class CheckoutIn(BaseModel):
    plan_id: str = Field(max_length=60)
    interval: Literal["month", "year"] = "month"
    coupon: str | None = Field(None, max_length=60)


class CancelIn(BaseModel):
    reason: str | None = Field(None, max_length=40)
    details: str | None = Field(None, max_length=1000)


class PauseIn(BaseModel):
    months: int = 1


class CouponIn(BaseModel):
    code: str = Field(max_length=60)


def _fresh(tenant):
    return db.tenants.find_one({"_id": tenant["_id"]})


@router.get("/api/admin/billing")
def get_billing(tenant=Depends(tenant_for_admin)):
    return out(service.owner_view(tenant))


@router.post("/api/admin/billing/checkout")
def checkout(body: CheckoutIn, request: Request, tenant=Depends(tenant_for_admin)):
    from .. import security
    # the owner's address lets a provider price by location (Kelviq picks the local currency from it)
    return service.checkout({**tenant, "_client_ip": security.client_ip(request)}, body.plan_id, body.interval,
                            (body.coupon or "").strip() or None)


@router.post("/api/admin/billing/portal")
def portal(tenant=Depends(tenant_for_admin)):
    return service.portal(tenant)


@router.post("/api/admin/billing/coupon")
def check_coupon(body: CouponIn, tenant=Depends(tenant_for_admin)):
    return service.check_coupon(tenant, body.code)


@router.post("/api/admin/billing/cancel")
def cancel(body: CancelIn | None = None, tenant=Depends(tenant_for_admin)):
    service.cancel(tenant)
    if body and body.reason:
        service.cancel_feedback(tenant, body.reason, body.details)
    return out(service.owner_view(_fresh(tenant)))


@router.post("/api/admin/billing/pause")
def pause(body: PauseIn, tenant=Depends(tenant_for_admin)):
    service.pause(tenant, body.months)
    return out(service.owner_view(_fresh(tenant)))


@router.post("/api/admin/billing/unpause")
def unpause(tenant=Depends(tenant_for_admin)):
    service.unpause(tenant)
    return out(service.owner_view(_fresh(tenant)))


@router.post("/api/admin/billing/resume")
def resume(tenant=Depends(tenant_for_admin)):
    service.resume(tenant)
    return out(service.owner_view(_fresh(tenant)))


@router.get("/api/admin/referrals")
def get_referrals(tenant=Depends(tenant_for_admin)):
    code = referrals.code_for(tenant)
    from ..billing import plans
    cur = plans.currency_for(tenant)
    rows = list(store.referrals.find({"referrer_tenant_id": tenant["_id"], "status": {"$ne": "void"}})
                .sort("created_at", -1).limit(200))
    names = {t["_id"]: t.get("name") for t in db.tenants.find(
        {"_id": {"$in": [r["referee_tenant_id"] for r in rows]}}, {"name": 1})}
    return out({"code": code, "link": f"{config.PUBLIC_URL}/signup?ref={code}",
                "terms": referrals.describe(referrals.effective_terms(tenant), cur),
                "stats": referrals.stats(tenant["_id"]),
                "referrals": [{"name": names.get(r["referee_tenant_id"]) or "A business", "status": r["status"],
                               "signed_up_at": r["created_at"], "reward": referrals.reward_text(r)} for r in rows],
                "credits_balance_cents": credits.balance(tenant["_id"]).get(cur, 0), "currency": cur})


async def _webhook(name, request):
    raw = await request.body()
    if len(raw) > 1_000_000:
        raise HTTPException(413, "Too large")
    try:
        n = await run_in_threadpool(service.handle_webhook, name, request.headers, raw)
    except providers.WebhookError as e:
        raise HTTPException(400, str(e))
    except service.RetryLater as e:     # the same event is being applied right now: the provider sends it again later
        raise HTTPException(503, str(e))
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    return {"ok": True, "applied": n}


@router.post("/api/billing/webhook/stripe", include_in_schema=False)
async def stripe_webhook(request: Request):
    return await _webhook("stripe", request)


@router.post("/api/billing/webhook/paddle", include_in_schema=False)
async def paddle_webhook(request: Request):
    return await _webhook("paddle", request)


@router.post("/api/billing/webhook/polar", include_in_schema=False)
async def polar_webhook(request: Request):
    return await _webhook("polar", request)


@router.post("/api/billing/webhook/kelviq", include_in_schema=False)
async def kelviq_webhook(request: Request):
    return await _webhook("kelviq", request)


# ---------- Checkout: our own page, with Paddle's card form inline ----------
# Paddle's default payment link (/pay?_ptxn=…, also in its abandoned-checkout emails) lands on /checkout/<txn>.
# Paddle.js runs only on this page (its own CSP in app/middleware.py), never in the dashboard.

_TXN = re.compile(r"txn_[a-z0-9]{10,40}")
_SYM = {"gbp": "£", "usd": "$", "eur": "€"}


@router.get("/pay", include_in_schema=False)
def pay_page(request: Request):
    txn = request.query_params.get("_ptxn") or ""
    if not _TXN.fullmatch(txn) or not config.PADDLE_CLIENT_TOKEN:
        return RedirectResponse("/dashboard#/billing", status_code=302)
    return RedirectResponse(f"/checkout/{txn}", status_code=302)


def _money(cents, cur):
    v = (cents or 0) / 100
    return f"{_SYM.get(cur, cur.upper() + ' ')}{v:,.0f}" if v == int(v) else f"{_SYM.get(cur, cur.upper() + ' ')}{v:,.2f}"


@router.get("/checkout/{txn}", include_in_schema=False)
def checkout_page(txn: str):
    if not _TXN.fullmatch(txn) or not config.PADDLE_CLIENT_TOKEN:
        return RedirectResponse("/dashboard#/billing", status_code=302)
    from ..billing import plans
    t = db.tenants.find_one({"billing.pending_checkout.transaction_id": txn}, {"billing.pending_checkout": 1})
    pc = ((t or {}).get("billing") or {}).get("pending_checkout") or {}
    plan = plans.localise(plans.get(pc.get("plan_id")), pc.get("currency")) if pc else None
    esc = html.escape
    interval = pc.get("interval") or "month"
    if plan:
        cur = plan.get("currency") or "usd"
        price = _money(plan["price"][interval], cur)
        feats = "".join(f"<li>{esc(plans.FEATURE_LABELS[f])}</li>" for f in plan.get("features") or [] if f in plans.FEATURE_LABELS)
        summary = (f'<p class="eyebrow">Your plan</p><h1>{esc(plan["name"])}</h1>'
                   f'<p class="price" id="headline"><b>{price}</b> <span>/ {interval}</span></p>'
                   + (f'<p class="tag">{esc(plan.get("tagline") or "")}</p>' if plan.get("tagline") else "")
                   + (f'<ul class="feats">{feats}</ul>' if feats else ""))
    else:   # an older link (e.g. from Paddle's reminder email): Paddle's totals fill the summary in
        summary = '<p class="eyebrow">Your plan</p><h1 id="plan-name">Your subscription</h1><p class="price" id="headline"></p>'
    env = paddle_env_of(None, config.PADDLE_CLIENT_TOKEN)      # Paddle.js goes by the client token: test_ / live_
    attrs = {"token": config.PADDLE_CLIENT_TOKEN, "env": env, "txn": txn,
             "customer": pc.get("customer_id") or "", "address": pc.get("address_id") or "", "interval": interval,
             "done": "/dashboard#/billing/done", "back": "/dashboard#/billing"}
    data = " ".join(f'data-{k}="{esc(v)}"' for k, v in attrs.items())
    brand = esc(config.BRAND_NAME)
    test = '<span class="test">Test mode: use card 4242 4242 4242 4242</span>' if env != "live" else ""
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Checkout · {brand}</title><link rel="icon" href="/site/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/app/checkout.css?v=1"></head>
<body {data}><div class="backdrop">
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
    <h2 id="pay-h">Payment</h2>{test}
    <div class="frame" id="frame"><div class="checkout-frame"></div><p class="loading" id="msg">Loading secure payment form…</p></div>
    <p class="secure"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>
      Card details go straight to Paddle, our payment provider. We never see or store them.</p>
  </section>
  <div class="done" id="done" hidden><div class="tick">✓</div><h2>You're all set</h2><p>Payment received. Taking you back to your dashboard…</p></div>
</main></div>
<script src="https://cdn.paddle.com/paddle/v2/paddle.js"></script><script src="/app/pay.js?v=2"></script></body></html>""",
                        headers={"Cache-Control": "no-store"})

