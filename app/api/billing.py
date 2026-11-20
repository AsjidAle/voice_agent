"""Owner billing + referrals API (owner-only via ROLE_RULES in app/auth.py) and provider webhooks.
Logic lives in app/billing; shapes in the HTTP contracts of app/main.py."""
from typing import Literal

import html

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from .. import config, db
from ..auth import tenant_for_admin
from ..billing import credits, entitlements, providers, referrals, service, store
from .admin import out

router = APIRouter()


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
def checkout(body: CheckoutIn, tenant=Depends(tenant_for_admin)):
    return service.checkout(tenant, body.plan_id, body.interval, (body.coupon or "").strip() or None)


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


# ---------- Paddle's payment page: Paddle.js opens the checkout for ?_ptxn=<transaction> ----------

@router.get("/pay", include_in_schema=False)
def pay_page(request: Request):
    if not request.query_params.get("_ptxn") or not config.PADDLE_CLIENT_TOKEN:
        return RedirectResponse("/dashboard#/billing", status_code=302)
    attrs = {"token": config.PADDLE_CLIENT_TOKEN, "env": config.PADDLE_ENV, "done": "/dashboard#/billing/done",
             "back": "/dashboard#/billing/cancelled"}
    data = " ".join(f'data-{k}="{html.escape(v)}"' for k, v in attrs.items())
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Secure checkout · {html.escape(config.BRAND_NAME)}</title><link rel="icon" href="/site/favicon.svg" type="image/svg+xml">
<style>body{{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:#f7f7f5;color:#1c2126;
display:grid;place-items:center;min-height:100vh}}main{{text-align:center;padding:24px}}a{{color:#2458d6}}
.spin{{width:28px;height:28px;border:3px solid #dde3ee;border-top-color:#2458d6;border-radius:50%;margin:0 auto 14px;
animation:s 1s linear infinite}}@keyframes s{{to{{transform:rotate(360deg)}}}}</style></head>
<body {data}><main><div class="spin" aria-hidden="true"></div><p id="msg">Opening secure checkout…</p>
<p><a href="/dashboard#/billing">Back to Plan &amp; billing</a></p></main>
<script src="https://cdn.paddle.com/paddle/v2/paddle.js"></script><script src="/app/pay.js"></script></body></html>""",
                        headers={"Cache-Control": "no-store"})

