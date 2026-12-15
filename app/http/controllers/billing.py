"""Owner billing, referrals, provider webhooks, and inline Paddle checkout routes."""
from typing import Literal

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.services.billing import checkout_page as checkout_page_service, service
from app.utils import security
from app.utils.auth import tenant_for_admin
from app.utils.common import out


# ---------- request models ----------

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


# ---------- owner billing & referrals ----------

def get_billing(tenant=Depends(tenant_for_admin)):
    return out(service.owner_view(tenant))


def checkout(body: CheckoutIn, request: Request, tenant=Depends(tenant_for_admin)):
    return service.checkout_for_request(
        tenant,
        security.client_ip(request),
        body.plan_id,
        body.interval,
        coupon=body.coupon,
    )


def portal(tenant=Depends(tenant_for_admin)):
    return service.portal(tenant)


def check_coupon(body: CouponIn, tenant=Depends(tenant_for_admin)):
    return service.check_coupon(tenant, body.code)


def cancel(body: CancelIn | None = None, tenant=Depends(tenant_for_admin)):
    reason = body.reason if body else None
    details = body.details if body else None
    return service.cancel_and_view(tenant, reason=reason, details=details)


def pause(body: PauseIn, tenant=Depends(tenant_for_admin)):
    return service.pause_and_view(tenant, body.months)


def unpause(tenant=Depends(tenant_for_admin)):
    return service.unpause_and_view(tenant)


def resume(tenant=Depends(tenant_for_admin)):
    return service.resume_and_view(tenant)


def get_referrals(tenant=Depends(tenant_for_admin)):
    return service.referrals_view(tenant)


# ---------- provider webhooks ----------

async def stripe_webhook(request: Request):
    return await service.process_webhook_payload("stripe", request.headers, await request.body())


async def paddle_webhook(request: Request):
    return await service.process_webhook_payload("paddle", request.headers, await request.body())


async def polar_webhook(request: Request):
    return await service.process_webhook_payload("polar", request.headers, await request.body())


async def kelviq_webhook(request: Request):
    return await service.process_webhook_payload("kelviq", request.headers, await request.body())


# ---------- inline checkout pages ----------

def pay_page(request: Request):
    target = checkout_page_service.pay_redirect_target(request.query_params.get("_ptxn") or "")
    return RedirectResponse(target, status_code=302)


def checkout_page(txn: str):
    html_body = checkout_page_service.render_checkout_html(txn)
    if html_body is None:
        return RedirectResponse("/dashboard#/billing", status_code=302)
    return HTMLResponse(html_body, headers={"Cache-Control": "no-store"})
