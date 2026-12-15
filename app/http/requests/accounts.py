"""Request schemas for account authentication, sessions, 2FA, and team routes."""
from typing import Literal

from pydantic import BaseModel, Field

RoleName = Literal["owner", "manager", "rep"]


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class SwitchIn(BaseModel):
    tenant_id: str


class PasswordIn(BaseModel):
    current: str = Field("", max_length=200)
    new: str = Field(max_length=200)


class ForgotIn(BaseModel):
    email: str = Field(max_length=200)


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(max_length=200)


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


class TwoFactorIn(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class TwoFactorSetupIn(BaseModel):
    email_code: str = Field(min_length=6, max_length=12)
    code: str = Field(min_length=6, max_length=12)


class OwnerLoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)
    name: str = Field("", max_length=80)


class TeamSettingsIn(BaseModel):
    multi_user: bool


class InviteIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=80)
    role: RoleName = "rep"


class MemberPatch(BaseModel):
    role: RoleName
