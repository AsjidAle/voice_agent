"""Request schemas for platform admin (/api/platform/*) routes."""
import re
from typing import Any, Literal
from urllib.parse import urlparse

from fastapi import HTTPException
from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from app.http.requests import (
    normalise_website,
    require_non_blank,
    validate_email,
    validate_new_password,
)
from app.models import plans
from app.services.billing import coupons, providers
from app.services.voice import telephony as twilio_service

RoleName = Literal["owner", "manager", "rep"]
Scope = Literal["new_only", "include_pending"]
Access = Literal["set", "temp", "email"]

_E164_RE = re.compile(r"\+[1-9]\d{7,14}")
_STORE_LIMITS = {
    "account_id": r"[0-9a-fA-F]{32}",
    "region": r"[a-z0-9-]{2,32}",
    "bucket": r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]",
    "access_key_id": r"[A-Za-z0-9+/=_-]{8,128}",
}
_STORE_LABELS = {
    "account_id": "Account ID",
    "region": "Region",
    "bucket": "Bucket",
    "access_key_id": "Access key ID",
    "secret_access_key": "Secret access key",
    "public_url": "Public address",
    "endpoint": "Endpoint",
}
_STORE_NAMES = {"r2": "Cloudflare R2", "s3": "Amazon S3"}
_STORE_URL_RE = re.compile(r"https?://[A-Za-z0-9.-]+(:\d{2,5})?(/[A-Za-z0-9._~/-]*)?")


def _clean_e164(raw: str, label: str) -> str:
    cleaned = re.sub(r"[\s().-]", "", (raw or "").strip())
    if not _E164_RE.fullmatch(cleaned):
        raise ValueError(f"{label}: enter a full E.164 phone number, e.g. +14409043909")
    return cleaned


def _validate_store(provider: str, store: "StoreIn") -> None:
    raw = store.model_dump()
    if not any(str(v or "").strip() for v in raw.values()):
        return
    name = _STORE_NAMES[provider]
    for field_name, val in raw.items():
        if field_name == "secret_access_key":
            continue
        cleaned = re.sub(r"\s+", "", str(val or ""))
        if cleaned and field_name in _STORE_LIMITS and not re.fullmatch(_STORE_LIMITS[field_name], cleaned):
            raise ValueError(f"{name}: the {_STORE_LABELS[field_name].lower()} doesn't look right")
        if cleaned and field_name in ("public_url", "endpoint"):
            cleaned = cleaned.rstrip("/")
            if not _STORE_URL_RE.fullmatch(cleaned):
                raise ValueError(
                    f"{name}: the {_STORE_LABELS[field_name].lower()} must be a full address, e.g. https://media.example.com"
                )
            if field_name == "public_url" and not cleaned.startswith("https://"):
                raise ValueError(
                    f"{name}: the public address must start with https:// (email apps don't load http images)"
                )
        setattr(store, field_name, cleaned)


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

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return require_non_blank(value, "Give the organisation a name")

    @field_validator("website")
    @classmethod
    def _clean_website(cls, value: str | None) -> str | None:
        if not (value or "").strip():
            return None
        return normalise_website(value)[0]

    @field_validator("owner_email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("owner_name")
    @classmethod
    def _clean_owner_name(cls, value: str) -> str:
        return value.strip()


    @field_validator("plan_id")
    @classmethod
    def _clean_plan_id(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip()
        return cleaned or None

    @model_validator(mode="after")
    def _check_set_password(self) -> "OrgIn":
        if self.access == "set":
            validate_new_password(self.password or "")
        return self


class DemoOriginIn(BaseModel):
    origin: str = Field(max_length=300)
    expires_minutes: int = Field(default=60, ge=5, le=1440)

    @field_validator("origin")
    @classmethod
    def _clean_origin(cls, value: str) -> str:
        raw = value.strip().rstrip("/")
        parsed = urlparse(raw)
        try:
            host = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Enter a valid website origin, for example https://example.com") from exc
        if (parsed.scheme not in ("http", "https") or not host or parsed.username or parsed.password
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise ValueError("Enter only the website origin, for example https://example.com")
        netloc = host.lower().rstrip(".") + (f":{port}" if port else "")
        return f"{parsed.scheme}://{netloc}"


class DeleteOrgIn(BaseModel):
    confirm_name: str = Field(max_length=200)
    key: str = Field(max_length=300)
    now: bool = False

    @field_validator("confirm_name", "key")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class DeleteUserIn(BaseModel):
    confirm_email: str = Field(max_length=320)
    key: str = Field(max_length=300)
    delete_orgs: bool = False

    @field_validator("confirm_email", "key")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class SuspendIn(BaseModel):
    suspended: bool
    reason: str = Field("", max_length=300)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        return value.strip()


class MemberIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=80)
    role: RoleName = "rep"
    access: Access = "temp"
    password: str | None = Field(None, max_length=200)
    require_change: bool = True

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return value.strip()


class RoleIn(BaseModel):
    role: RoleName


class PlanSetIn(BaseModel):
    plan_id: str | None = None
    custom: dict[str, Any] | None = None
    status: Literal["trialing", "active", "past_due", "canceled", "none"] = "active"
    interval: Literal["month", "year"] = "month"
    current_period_end: str | None = None
    trial_days: int | None = Field(None, ge=1, le=365)

    @field_validator("current_period_end")
    @classmethod
    def _validate_period_end(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            coupons.parse_date(value)
        except HTTPException as exc:
            raise ValueError(str(exc.detail)) from exc
        return value

    @model_validator(mode="after")
    def _check_plan_or_custom(self) -> "PlanSetIn":
        if not self.plan_id and not self.custom:
            raise ValueError("Choose a plan")
        if self.custom:
            try:
                plans.clean({"features": plans.FEATURES, "limits": {}, **self.custom})
            except HTTPException as exc:
                raise ValueError(str(exc.detail)) from exc
        return self


class WidgetFooterIn(BaseModel):
    mode: Literal["default", "custom", "hidden"] = "default"
    text: str = ""
    url: str = ""

    @field_validator("text")
    @classmethod
    def _clean_text(cls, value: str) -> str:
        return " ".join(value.split())[:80]

    @field_validator("url")
    @classmethod
    def _clean_url(cls, value: str) -> str:
        url = value.strip()
        if len(url) > 300:
            raise ValueError("That link is too long (300 characters at most)")
        return url

    @model_validator(mode="after")
    def _validate_custom(self) -> "WidgetFooterIn":
        if self.mode != "custom":
            self.text = ""
            self.url = ""
            return self
        if not self.text:
            raise ValueError("Enter the text to show under the chat")
        url = self.url
        if url:
            if not re.match(r"^https?://", url, re.I):
                if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I) and not re.match(r"^[^:/]+:\d", url):
                    raise ValueError("Use a web address starting with https://")
                url = "https://" + url
            host = urlparse(url).hostname or ""
            if not re.match(r"^https?://[^\s<>\"']+$", url, re.I) or "." not in host:
                raise ValueError("That link doesn't look like a web address")
            self.url = url
        return self


class AssistantNameIn(BaseModel):
    assistant_name: str | None = None


class OverridesIn(BaseModel):
    features_add: list[str] = []
    features_remove: list[str] = []
    limits: dict[str, StrictInt | None] = {}

    @model_validator(mode="after")
    def _validate_overrides(self) -> "OverridesIn":
        self.features_add = [f for f in self.features_add if f in plans.FEATURE_LABELS]
        self.features_remove = [
            f for f in self.features_remove if f in plans.FEATURE_LABELS and f not in self.features_add
        ]
        for key, val in self.limits.items():
            if key not in plans.LIMIT_KEYS:
                raise ValueError(f"Unknown limit: {key}")
            if val is not None and val < 0:
                raise ValueError(f"{plans.LIMIT_LABELS[key]}: use a whole number, or null for unlimited")
        return self


class CreditIn(BaseModel):
    amount_cents: int = Field(ge=-1_000_000, le=1_000_000)
    currency: Literal["gbp", "usd"] | None = None
    reason: str = Field(min_length=1, max_length=200)

    @field_validator("amount_cents")
    @classmethod
    def _non_zero(cls, value: int) -> int:
        if not value:
            raise ValueError("Enter an amount: more than 0 to give credit, less than 0 to take it back")
        return value

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, value: str) -> str:
        return require_non_blank(value, "Enter a reason")


class UserPatch(BaseModel):
    disabled: bool | None = None
    platform_admin: bool | None = None
    name: str | None = Field(None, max_length=80)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class ScopedIn(BaseModel):
    apply_to: Scope
    terms: dict[str, Any] = {}


class IssueIn(BaseModel):
    tenant_ids: list[str] = Field(min_length=1)
    message: str = Field("", max_length=1000)

    @field_validator("tenant_ids")
    @classmethod
    def _clean_tenant_ids(cls, value: list[str]) -> list[str]:
        cleaned = [tid.strip() for tid in value if tid and tid.strip()]
        if not cleaned:
            raise ValueError("Choose at least one organisation")
        return cleaned

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value: str) -> str:
        return value.strip()


class BulkIn(BaseModel):
    count: int = Field(ge=1, le=1000)
    prefix: str = Field("", max_length=20)
    terms: dict[str, Any]

    @field_validator("terms")
    @classmethod
    def _validate_terms(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            coupons.clean(value)
        except HTTPException as exc:
            raise ValueError(str(exc.detail)) from exc
        return value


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

    @field_validator("active")
    @classmethod
    def _validate_provider(cls, value: str) -> str:
        if value not in providers.registry():
            raise ValueError("Unknown payment provider")
        return value


class RetireIn(BaseModel):
    provider: str
    retired: bool

    @field_validator("provider")
    @classmethod
    def _validate_provider(cls, value: str) -> str:
        if value not in providers.registry() or value == "manual":
            raise ValueError("Unknown payment provider")
        return value


class VoiceEngineIn(BaseModel):
    engine: str | None = None
    device: str | None = None
    openvoice_tau: float | None = Field(None, ge=0.0, le=1.0)
    f5_nfe_steps: int | None = Field(None, ge=8, le=64)
    enforce_gender: bool | None = None

    @field_validator("engine")
    @classmethod
    def _validate_engine(cls, value: str | None) -> str | None:
        if value is not None and value not in ("f5-tts", "openvoice", "auto"):
            raise ValueError("Unknown voice engine")
        return value

    @field_validator("device")
    @classmethod
    def _validate_device(cls, value: str | None) -> str | None:
        if value is not None and value not in ("auto", "mps", "cuda", "cpu"):
            raise ValueError("Unknown compute device")
        return value


class TwilioIn(BaseModel):
    account_sid: str = Field("", max_length=64)
    auth_token: str = Field("", max_length=128)

    @field_validator("account_sid")
    @classmethod
    def _validate_sid(cls, value: str) -> str:
        sid = value.strip()
        if sid and not re.fullmatch(r"AC[0-9a-fA-F]{32}", sid):
            raise ValueError("The Account SID starts with AC and is 34 characters long")
        return sid

    @field_validator("auth_token")
    @classmethod
    def _strip_token(cls, value: str) -> str:
        return value.strip()


class SignalWireIn(BaseModel):
    space_url: str = Field("", max_length=200)
    project_id: str = Field("", max_length=64)
    api_token: str = Field("", max_length=128)
    signing_key: str = Field("", max_length=256)

    @field_validator("space_url", "project_id", "api_token", "signing_key")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _validate_signalwire(self) -> "SignalWireIn":
        if not self.space_url and not self.project_id:
            return self
        space = twilio_service.normalize_space_url(self.space_url)
        if not space:
            raise ValueError("Enter a valid SignalWire Space URL, e.g. your-space.signalwire.com")
        if not twilio_service.valid_project_id(self.project_id):
            raise ValueError("Enter a valid SignalWire Project ID (UUID)")
        self.space_url = space
        return self


class TelephonyProviderIn(BaseModel):
    provider: Literal["twilio", "signalwire"]


class TelephonyProvidersIn(BaseModel):
    enabled: list[Literal["twilio", "signalwire"]] = Field(..., min_length=1, max_length=2)
    default: Literal["twilio", "signalwire"]

    @model_validator(mode="after")
    def _validate_providers(self) -> "TelephonyProvidersIn":
        ordered = [p for p in twilio_service.PROVIDERS if p in self.enabled]
        if not ordered:
            raise ValueError("Choose at least one provider")
        if self.default not in ordered:
            raise ValueError("The default provider has to be one you use")
        self.enabled = ordered
        return self


class AssignIn(BaseModel):
    number: str = Field(..., max_length=20)
    tenant_id: str | None = Field(None, max_length=64)
    keep: bool = False
    provider: Literal["", "twilio", "signalwire"] = ""

    @field_validator("number")
    @classmethod
    def _validate_number(cls, value: str) -> str:
        number = value.strip()
        if not _E164_RE.fullmatch(number):
            raise ValueError("Not a phone number")
        return number


class OutboundCallIn(BaseModel):
    from_number: str = Field(..., max_length=24)
    to_number: str = Field(..., max_length=24)
    mode: Literal["browser", "phone"] = "browser"
    my_number: str = Field("", max_length=24)
    contact_email: str = Field("", max_length=160)
    contact_name: str = Field("", max_length=120)
    business: str = Field("", max_length=160)
    provider: Literal["", "twilio", "signalwire"] = ""

    @field_validator("from_number")
    @classmethod
    def _validate_from_number(cls, value: str) -> str:
        return _clean_e164(value, "From number")

    @field_validator("to_number")
    @classmethod
    def _validate_to_number(cls, value: str) -> str:
        return _clean_e164(value, "To number")

    @model_validator(mode="after")
    def _validate_phone_mode(self) -> "OutboundCallIn":
        if self.mode == "phone":
            self.my_number = _clean_e164(self.my_number, "Your phone number")
            if self.my_number == self.to_number:
                raise ValueError("Your phone number and destination number cannot be the same")
        else:
            self.my_number = ""
        return self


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

    @model_validator(mode="after")
    def _validate_stores(self) -> "StorageIn":
        _validate_store("r2", self.r2)
        _validate_store("s3", self.s3)
        return self


class RestoreIn(BaseModel):
    confirm: str = Field("", max_length=20)

    @field_validator("confirm")
    @classmethod
    def _must_confirm_restore(cls, value: str) -> str:
        if value.strip().upper() != "RESTORE":
            raise ValueError("Type RESTORE to confirm")
        return "RESTORE"
