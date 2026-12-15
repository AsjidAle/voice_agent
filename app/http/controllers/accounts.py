"""Login, sessions, switching business, and the owner's team page."""
from typing import Literal

from fastapi import BackgroundTasks, Depends, Header, Request
from pydantic import BaseModel, Field

from app.services import accounts
from app.utils import security, twofa
from app.utils.auth import tenant_for_admin, user_for_session

RoleName = Literal["owner", "manager", "rep"]


# ---------- request models ----------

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


# ---------- authentication & session ----------

def login(body: LoginIn, request: Request):
    return accounts.login(body.email, body.password, security.client_ip(request))


def logout(authorization: str = Header(default="")):
    return accounts.logout(authorization)


def auth_me(request: Request, user=Depends(user_for_session)):
    return accounts.session_view(user, request.state.session.get("tenant_id"))


def switch(body: SwitchIn, request: Request, user=Depends(user_for_session)):
    return accounts.switch_tenant(user, request.state.session, body.tenant_id)


def change_password(body: PasswordIn, request: Request, user=Depends(user_for_session)):
    return accounts.change_password(user, request.state.session, body.current, body.new)


# ---------- invites & 2FA ----------

def my_invites(user=Depends(user_for_session)):
    return {"invites": accounts.invites_for(user["_id"])}


def accept_invite(invite_id: str, request: Request, user=Depends(user_for_session)):
    """Join the business; this login then opens it."""
    return accounts.accept_invite_session(invite_id, user, request.state.session)


def decline_invite(invite_id: str, request: Request, user=Depends(user_for_session)):
    return accounts.decline_invite_session(invite_id, user, request.state.session)


def two_factor_status(request: Request, user=Depends(user_for_session)):
    return twofa.status(user, request.state.session)


def two_factor_setup(request: Request, user=Depends(user_for_session)):
    """Start: a new secret for the authenticator app, and a code emailed to the account."""
    return accounts.start_two_factor_setup(user, request.state.session)


def two_factor_setup_finish(body: TwoFactorSetupIn, request: Request, user=Depends(user_for_session)):
    return accounts.finish_two_factor_setup(user, request.state.session, body.email_code, body.code)


def two_factor_verify(body: TwoFactorIn, request: Request, user=Depends(user_for_session)):
    """Verify the 2FA code from the authenticator app for this session."""
    return accounts.verify_two_factor(user, request.state.session, body.code)


# ---------- email verification & password reset ----------

def verify_email(body: CodeIn, request: Request, user=Depends(user_for_session)):
    return accounts.verify_email_code(user, body.code)


def resend_email_code(request: Request, background_tasks: BackgroundTasks, user=Depends(user_for_session)):
    return accounts.resend_email_code(
        user,
        request.state.session,
        security.client_ip(request),
        background_tasks=background_tasks,
    )


def forgot_password(body: ForgotIn, request: Request, background_tasks: BackgroundTasks):
    return accounts.request_password_reset(body.email, security.client_ip(request), background_tasks)


def reset_password(body: ResetIn, request: Request):
    return accounts.complete_password_reset(body.token, body.password, security.client_ip(request))


# ---------- owner login & team ----------

def set_owner_login(body: OwnerLoginIn, request: Request, tenant=Depends(tenant_for_admin)):
    """Give the owner an email + password for this business (the sk_ key keeps working)."""
    return accounts.set_owner_login(tenant, request.state.role, body.email, body.password, body.name)


def get_team(tenant=Depends(tenant_for_admin)):
    return accounts.team_view(tenant)


def team_settings(body: TeamSettingsIn, tenant=Depends(tenant_for_admin)):
    """Multiple users are opt-in: the owner switches them on (and can switch back off)."""
    return accounts.update_team_settings(tenant, body.multi_user)


def invite(body: InviteIn, request: Request, tenant=Depends(tenant_for_admin)):
    return accounts.invite_team_member(tenant, body.email, body.name, body.role, request.state.user_id)


def cancel_invite(invite_id: str, tenant=Depends(tenant_for_admin)):
    return accounts.cancel_team_invite(tenant, invite_id)


def change_role(member_id: str, body: MemberPatch, request: Request, tenant=Depends(tenant_for_admin)):
    return accounts.change_member_role(
        tenant,
        member_id,
        body.role,
        impersonated_by=getattr(request.state, "impersonated_by", None),
    )


def remove_member(member_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return accounts.remove_team_member(
        tenant,
        member_id,
        impersonated_by=getattr(request.state, "impersonated_by", None),
    )
