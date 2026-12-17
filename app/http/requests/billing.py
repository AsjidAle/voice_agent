"""Request schemas for owner billing and subscription routes."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank

_CANCEL_REASONS = {
    "too_expensive",
    "not_enough_use",
    "seasonal",
    "wrong_answers",
    "missing_feature",
    "switching",
    "other",
}
_PAUSE_MONTHS = (1, 2, 3)


class CheckoutIn(BaseModel):
    plan_id: str = Field(min_length=1, max_length=60)
    interval: Literal["month", "year"] = "month"
    coupon: str | None = Field(None, max_length=60)

    @field_validator("plan_id")
    @classmethod
    def _clean_plan_id(cls, value: str) -> str:
        return require_non_blank(value, "Choose a plan")

    @field_validator("coupon")
    @classmethod
    def _clean_coupon(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip()
        return cleaned or None


class CancelIn(BaseModel):
    reason: str | None = Field(None, max_length=40)
    details: str | None = Field(None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _normalise_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value if value in _CANCEL_REASONS else "other"

    @field_validator("details")
    @classmethod
    def _clean_details(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()[:1000] or None


class PauseIn(BaseModel):
    months: int = 1

    @field_validator("months")
    @classmethod
    def _check_months(cls, value: int) -> int:
        if value not in _PAUSE_MONTHS:
            raise ValueError("Pause for 1, 2 or 3 months")
        return value


class CouponIn(BaseModel):
    code: str = Field(min_length=1, max_length=60)

    @field_validator("code")
    @classmethod
    def _clean_code(cls, value: str) -> str:
        return require_non_blank(value, "Enter a coupon code")
