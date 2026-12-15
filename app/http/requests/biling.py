"""Request schemas for owner billing and subscription routes."""
from typing import Literal

from pydantic import BaseModel, Field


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
