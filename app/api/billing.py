"""Owner billing + referrals API (owner-only via ROLE_RULES in app/auth.py) and provider webhooks.
Logic lives in app/billing; shapes in the HTTP contracts of app/main.py."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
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
def cancel(tenant=Depends(tenant_for_admin)):
    service.cancel(tenant)
    return out(service.owner_view(_fresh(tenant)))


@router.post("/api/admin/billing/resume")
def resume(tenant=Depends(tenant_for_admin)):
    service.resume(tenant)
    return out(service.owner_view(_fresh(tenant)))


@router.get("/api/admin/referrals")
def get_referrals(tenant=Depends(tenant_for_admin)):
    code = referrals.code_for(tenant)
    cur = entitlements.plan_of(tenant).get("currency") or "gbp"
    rows = list(store.referrals.find({"referrer_tenant_id": tenant["_id"], "status": {"$ne": "void"}})
                .sort("created_at", -1).limit(200))
    names = {t["_id"]: t.get("name") for t in db.tenants.find(
        {"_id": {"$in": [r["referee_tenant_id"] for r in rows]}}, {"name": 1})}
    return out({"code": code, "link": f"{config.PUBLIC_URL}/admin/?ref={code}#/start",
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
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    return {"ok": True, "applied": n}


@router.post("/api/billing/webhook/stripe", include_in_schema=False)
async def stripe_webhook(request: Request):
    return await _webhook("stripe", request)


@router.post("/api/billing/webhook/paddle", include_in_schema=False)
async def paddle_webhook(request: Request):
    return await _webhook("paddle", request)
