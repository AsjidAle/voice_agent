"""Request schemas for platform admin (/api/platform/*) routes."""
from typing import Any, Literal

from pydantic import BaseModel, Field, StrictInt

RoleName = Literal["owner", "manager", "rep"]
Scope = Literal["new_only", "include_pending"]
Access = Literal["set", "temp", "email"]


class OrgIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    website: str | None = Field(None, max_length=300)
    region: Literal["uk", "us"] = "uk"
    owner_email: str = Field(max_length=200)
    owner_name: str = Field("", max_length=80)
    plan_id: str | None = None
    access: Access = "temp"
    password: str | None = Field(None, max_length=200)
    require_change: bool = True


class DeleteOrgIn(BaseModel):
    confirm_name: str = Field(max_length=200)
    key: str = Field(max_length=300)
    now: bool = False


class DeleteUserIn(BaseModel):
    confirm_email: str = Field(max_length=320)
    key: str = Field(max_length=300)
    delete_orgs: bool = False


class SuspendIn(BaseModel):
    suspended: bool
    reason: str = Field("", max_length=300)


class MemberIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=80)
    role: RoleName = "rep"
    access: Access = "temp"
    password: str | None = Field(None, max_length=200)
    require_change: bool = True


class RoleIn(BaseModel):
    role: RoleName


class PlanSetIn(BaseModel):
    plan_id: str | None = None
    custom: dict[str, Any] | None = None
    status: Literal["trialing", "active", "past_due", "canceled", "none"] = "active"
    interval: Literal["month", "year"] = "month"
    current_period_end: str | None = None
    trial_days: int | None = Field(None, ge=1, le=365)


class WidgetFooterIn(BaseModel):
    mode: Literal["default", "custom", "hidden"] = "default"
    text: str = ""
    url: str = ""


class AssistantNameIn(BaseModel):
    assistant_name: str | None = None


class OverridesIn(BaseModel):
    features_add: list[str] = []
    features_remove: list[str] = []
    limits: dict[str, StrictInt | None] = {}


class CreditIn(BaseModel):
    amount_cents: int = Field(ge=-1_000_000, le=1_000_000)
    currency: Literal["gbp", "usd"] | None = None
    reason: str = Field(min_length=1, max_length=200)


class UserPatch(BaseModel):
    disabled: bool | None = None
    platform_admin: bool | None = None
    name: str | None = Field(None, max_length=80)


class ScopedIn(BaseModel):
    apply_to: Scope
    terms: dict[str, Any] = {}


class IssueIn(BaseModel):
    tenant_ids: list[str]
    message: str = Field("", max_length=1000)


class BulkIn(BaseModel):
    count: int = Field(ge=1, le=1000)
    prefix: str = Field("", max_length=20)
    terms: dict[str, Any]


class ReferralStatusIn(BaseModel):
    status: Literal["converted", "rewarded", "void"]
    give_reward: bool = True


class ImpersonateIn(BaseModel):
    tenant_id: str
    user_id: str | None = None


class CategoryIn(BaseModel):
    category: str = Field(..., max_length=40)


class RegionIn(BaseModel):
    region: Literal["uk", "us"]


class ProviderIn(BaseModel):
    active: str


class RetireIn(BaseModel):
    provider: str
    retired: bool


class VoiceEngineIn(BaseModel):
    engine: str | None = None
    device: str | None = None
    openvoice_tau: float | None = Field(None, ge=0.0, le=1.0)
    f5_nfe_steps: int | None = Field(None, ge=8, le=64)
    enforce_gender: bool | None = None


class TwilioIn(BaseModel):
    account_sid: str = Field("", max_length=64)
    auth_token: str = Field("", max_length=128)


class SignalWireIn(BaseModel):
    space_url: str = Field("", max_length=200)
    project_id: str = Field("", max_length=64)
    api_token: str = Field("", max_length=128)
    signing_key: str = Field("", max_length=256)


class TelephonyProviderIn(BaseModel):
    provider: Literal["twilio", "signalwire"]


class TelephonyProvidersIn(BaseModel):
    enabled: list[Literal["twilio", "signalwire"]] = Field(..., min_length=1, max_length=2)
    default: Literal["twilio", "signalwire"]


class AssignIn(BaseModel):
    number: str = Field(..., max_length=20)
    tenant_id: str | None = Field(None, max_length=64)
    keep: bool = False
    provider: Literal["", "twilio", "signalwire"] = ""


class OutboundCallIn(BaseModel):
    from_number: str = Field(..., max_length=24)
    to_number: str = Field(..., max_length=24)
    mode: Literal["browser", "phone"] = "browser"
    my_number: str = Field("", max_length=24)
    contact_email: str = Field("", max_length=160)
    contact_name: str = Field("", max_length=120)
    business: str = Field("", max_length=160)
    provider: Literal["", "twilio", "signalwire"] = ""


class StoreIn(BaseModel):
    region: str = Field("", max_length=40)
    account_id: str = Field("", max_length=64)
    access_key_id: str = Field("", max_length=128)
    secret_access_key: str = Field("", max_length=256)
    bucket: str = Field("", max_length=63)
    public_url: str = Field("", max_length=300)
    endpoint: str = Field("", max_length=300)


class StorageIn(BaseModel):
    active: Literal["disk", "r2", "s3"]
    r2: StoreIn = Field(default_factory=StoreIn)
    s3: StoreIn = Field(default_factory=StoreIn)


class RestoreIn(BaseModel):
    confirm: str = Field("", max_length=20)
