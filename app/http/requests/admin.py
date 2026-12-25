"""Request schemas for owner dashboard admin routes."""
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, RootModel, field_validator, model_validator

from app.http.requests import (
    clean_questions,
    clean_spaces,
    domains_from,
    normalise_website,
    require_non_blank,
    validate_email,
    validate_new_password,
)
from app.models.industry.fields import AREA_FIELDS, DERIVED_FIELDS, PROFILE_FIELDS
from app.services import pricing

_LEAD_ALERT_EMAIL_RE = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,}")
_NOT_OWNER_PROFILE_FIELDS = set(AREA_FIELDS) | set(DERIVED_FIELDS)
_MAX_CUSTOM_QUESTIONS = 10
_MAX_QUESTION_TEXT = 200


class TenantIn(BaseModel):
    website: str | None = None
    name: str | None = None
    region: Literal["uk", "us"] = "uk"
    email: str | None = Field(None, max_length=200)
    password: str | None = Field(None, max_length=200)
    confirm_password: str | None = Field(None, max_length=200)
    owner_name: str | None = Field(None, max_length=80)
    accept_terms: bool = False
    ref: str | None = Field(None, max_length=40)

    @field_validator("website")
    @classmethod
    def _clean_website(cls, value: str | None) -> str | None:
        if not (value or "").strip():
            return None
        return normalise_website(value)[0]

    @field_validator("name", "owner_name")
    @classmethod
    def _clean_optional_name(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip()
        return cleaned or None

    @field_validator("ref")
    @classmethod
    def _clean_ref(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip().upper()[:40]
        return cleaned or None

    @field_validator("email")
    @classmethod
    def _clean_email(cls, value: str | None) -> str | None:
        if not (value or "").strip():
            return None
        return validate_email(value)

    @model_validator(mode="after")
    def _check_signup_requirements(self) -> "TenantIn":
        if self.email or self.password:
            if not self.email:
                raise ValueError("Enter a valid email address")
            validate_new_password(self.password or "")
            if self.password != self.confirm_password:
                raise ValueError("The two passwords don't match")
        if self.email and not self.accept_terms:
            raise ValueError("Tick the box to agree to the Terms and Privacy Policy.")
        return self


class StrictMode(BaseModel):
    chat: bool
    voice: bool


class LeadAlerts(BaseModel):
    email_on: bool = True
    email: str = Field("", max_length=254)

    @field_validator("email")
    @classmethod
    def _validate_alert_email(cls, value: str) -> str:
        email = value.strip()
        if email and not _LEAD_ALERT_EMAIL_RE.fullmatch(email):
            raise ValueError("That doesn't look like an email address. Enter one address, like leads@yourbusiness.com")
        return email


class SettingsIn(BaseModel):
    website: str | None = None
    name: str | None = None
    owner_name: str | None = Field(None, max_length=80)
    region: Literal["uk", "us"] | None = None
    voice: str | None = None
    strict_mode: StrictMode | None = None
    lead_alerts: LeadAlerts | None = None
    domains: list[str] | None = None
    webhook: dict[str, Any] | None = None
    webhooks: list[dict[str, Any]] | None = None

    @field_validator("name", "owner_name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("website")
    @classmethod
    def _validate_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalise_website(value)[0]

    @field_validator("domains")
    @classmethod
    def _validate_domains(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return domains_from(value)


class ReviewIn(BaseModel):
    keep: Literal["current", "crawled"]


class AnswerIn(BaseModel):
    questions: list[str] = Field(min_length=1)
    answer: str = Field(min_length=1)
    status: Literal["suggested", "approved", "hidden"] = "approved"
    intent: str | None = None

    @field_validator("questions")
    @classmethod
    def _validate_questions(cls, value: list[str]) -> list[str]:
        cleaned = clean_questions(value)
        if not cleaned:
            raise ValueError("Add at least one question")
        return cleaned

    @field_validator("answer")
    @classmethod
    def _validate_answer(cls, value: str) -> str:
        return require_non_blank(value, "The answer can't be empty")


class AnswerPatch(BaseModel):
    questions: list[str] | None = None
    answer: str | None = None
    status: Literal["suggested", "approved", "hidden"] | None = None
    intent: str | None = None

    @field_validator("questions")
    @classmethod
    def _validate_questions(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = clean_questions(value)
        if not cleaned:
            raise ValueError("Add at least one question")
        return cleaned

    @field_validator("answer")
    @classmethod
    def _validate_answer(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return require_non_blank(value, "The answer can't be empty")


class IdsIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=200)

    @field_validator("ids")
    @classmethod
    def _clean_ids(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("Choose at least one item")
        return cleaned


class OwnerAnswerIn(BaseModel):
    answer: str = Field(min_length=1)
    questions: list[str] | None = None

    @field_validator("answer")
    @classmethod
    def _validate_answer(cls, value: str) -> str:
        return require_non_blank(value, "The answer can't be empty")

    @field_validator("questions")
    @classmethod
    def _clean_extra_questions(cls, value: list[str] | None) -> list[str] | None:
        return clean_questions(value) if value is not None else None


class PublishIn(BaseModel):
    force: bool = False


class LeadPatch(BaseModel):
    status: Literal["new", "retry", "contacted", "quoted", "won", "lost"] | None = None
    note: str | None = Field(None, max_length=1000)

    @field_validator("note")
    @classmethod
    def _clean_note(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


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

    @field_validator("domains")
    @classmethod
    def _validate_domains(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        domains = domains_from(value)
        if not domains:
            raise ValueError("Keep at least one website, or the chat won't load anywhere")
        return domains


class ProfilePatch(RootModel[dict[str, Any]]):
    @model_validator(mode="after")
    def _validate_fields(self) -> "ProfilePatch":
        unknown = [k for k in self.root if k not in PROFILE_FIELDS or k in _NOT_OWNER_PROFILE_FIELDS]
        if unknown:
            raise ValueError(f"Unknown fields: {', '.join(unknown)}")
        for key, value in self.root.items():
            if value is None or value == "":
                continue
            kind = PROFILE_FIELDS[key][1]
            if kind == "book":
                pricing.clean(value)
            elif kind == "map" and not isinstance(value, dict):
                raise ValueError(f"{key} must be an object")
            elif key == "email":
                validate_email(str(value))
            elif key in ("phone", "on_call_phone"):
                digits = re.sub(r"\D", "", str(value))
                if len(digits) < 7 or len(digits) > 15:
                    raise ValueError(f"{key} must be a valid phone number")
        return self


class IdentityValuesIn(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class BusinessFactsIn(BaseModel):
    values: dict[str, Any]

    @field_validator("values")
    @classmethod
    def _check_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 100:
            raise ValueError("Send your answers as a list of topics and values")
        return value


class QuestionsIn(BaseModel):
    caller: dict[str, Any] = Field(default_factory=dict)
    custom: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("custom")
    @classmethod
    def _validate_custom(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(value) > _MAX_CUSTOM_QUESTIONS:
            raise ValueError(f"You can add up to {_MAX_CUSTOM_QUESTIONS} of your own questions")
        for item in value:
            text = clean_spaces(str((item or {}).get("text") or ""))
            if len(text) > _MAX_QUESTION_TEXT:
                raise ValueError(f"Questions can be up to {_MAX_QUESTION_TEXT} characters")
        return value
