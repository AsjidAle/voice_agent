"""Request schemas for owner dashboard admin routes."""
from typing import Literal

from pydantic import BaseModel, Field


class TenantIn(BaseModel):
    website: str | None = None
    name: str | None = None
    region: Literal["uk", "us"] = "uk"
    email: str | None = Field(None, max_length=200)
    password: str | None = Field(None, max_length=200)
    owner_name: str | None = Field(None, max_length=80)
    accept_terms: bool = False
    ref: str | None = Field(None, max_length=40)


class StrictMode(BaseModel):
    chat: bool
    voice: bool


class LeadAlerts(BaseModel):
    email_on: bool = True
    email: str = Field("", max_length=254)


class SettingsIn(BaseModel):
    website: str | None = None
    name: str | None = None
    voice: str | None = None
    strict_mode: StrictMode | None = None
    lead_alerts: LeadAlerts | None = None
    domains: list[str] | None = None


class ReviewIn(BaseModel):
    keep: Literal["current", "crawled"]


class AnswerIn(BaseModel):
    questions: list[str] = Field(min_length=1)
    answer: str = Field(min_length=1)
    status: Literal["suggested", "approved", "hidden"] = "approved"
    intent: str | None = None


class AnswerPatch(BaseModel):
    questions: list[str] | None = None
    answer: str | None = None
    status: Literal["suggested", "approved", "hidden"] | None = None
    intent: str | None = None


class IdsIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=200)


class OwnerAnswerIn(BaseModel):
    answer: str = Field(min_length=1)
    questions: list[str] | None = None


class PublishIn(BaseModel):
    force: bool = False


class LeadPatch(BaseModel):
    status: Literal["new", "retry", "contacted", "quoted", "won", "lost"] | None = None
    note: str | None = Field(None, max_length=1000)


class SecurityIn(BaseModel):
    domains: list[str] | None = None
    allow_subdomains: bool | None = None
    allow_localhost: bool | None = None
    daily_messages: int | None = Field(None, ge=10, le=200_000)
    daily_call_minutes: int | None = Field(None, ge=0, le=20_000)
    calls_at_once: int | None = Field(None, ge=1, le=50)
    ip_daily_messages: int | None = Field(None, ge=5, le=5000)
    ip_hourly_messages: int | None = Field(None, ge=2, le=1000)
    ip_daily_call_minutes: int | None = Field(None, ge=1, le=1000)
    ip_daily_calls: int | None = Field(None, ge=1, le=100)
