"""Request schemas for account authentication, sessions, 2FA, and team routes."""
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank, validate_email, validate_new_password

RoleName = Literal["owner", "manager", "rep"]


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, value: str) -> str:
        return value.strip().lower()


class SwitchIn(BaseModel):
    tenant_id: str = Field(min_length=1)

    @field_validator("tenant_id")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        return require_non_blank(value, "Choose a business")


class PasswordIn(BaseModel):
    current: str = Field("", max_length=200)
    new: str = Field(max_length=200)

    @field_validator("new")
    @classmethod
    def _check_new_password(cls, value: str) -> str:
        return validate_new_password(value)


class ForgotIn(BaseModel):
    email: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return validate_email(value)


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(max_length=200)

    @field_validator("token")
    @classmethod
    def _clean_token(cls, value: str) -> str:
        return require_non_blank(value, "Invalid reset token")

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_new_password(value)


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)

    @field_validator("code", mode="before")
    @classmethod
    def _strip_spaces(cls, value):
        return re.sub(r"\s+", "", value) if isinstance(value, str) else value


class TwoFactorIn(BaseModel):
    code: str = Field(min_length=6, max_length=12)

    @field_validator("code", mode="before")
    @classmethod
    def _strip_spaces(cls, value):
        return re.sub(r"\s+", "", value) if isinstance(value, str) else value


class TwoFactorSetupIn(BaseModel):
    email_code: str = Field(min_length=6, max_length=12)
    code: str = Field(min_length=6, max_length=12)

    @field_validator("email_code", "code", mode="before")
    @classmethod
    def _strip_spaces(cls, value):
        return re.sub(r"\s+", "", value) if isinstance(value, str) else value


class OwnerLoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(min_length=1, max_length=200)
    name: str = Field("", max_length=80)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return value.strip()


class TeamSettingsIn(BaseModel):
    multi_user: bool


class InviteIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=80)
    role: RoleName = "rep"

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return value.strip()


class MemberPatch(BaseModel):
    role: RoleName
