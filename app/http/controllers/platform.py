"""Platform admin API (/api/platform/*). Every route except backup file downloads requires platform_admin."""
from typing import Any, Literal

from fastapi import Body, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictInt

from app.models import business_categories
from app.services import (
    admin_dialer,
    assistant_rules as rules,
    backups,
    insights as insights_service,
    org_deletion,
    organisations as orgs,
    phone_admin,
    plan_admin,
    platform_users,
    promotions,
    storage_admin,
    system_checks,
    transfers,
    voice_engine,
)
from app.services.billing import providers
from app.services.brain import lead_quality
from app.services.voice import call_settings, recording
from app.utils import security
from app.utils.auth import platform_admin

RoleName = Literal["owner", "manager", "rep"]
Scope = Literal["new_only", "include_pending"]
Access = Literal["set", "temp", "email"]
IMPERSONATE_HOURS = 2


# ---------- request models ----------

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


# ---------- me, overview, insights & checklist ----------

def me(user=Depends(platform_admin)):
    return platform_users.me_view(user)


def overview(user=Depends(platform_admin)):
    return insights_service.overview()


def insights(user=Depends(platform_admin)):
    return insights_service.insights()


def checklist(user=Depends(platform_admin)):
    return system_checks.checklist()


def impersonate(body: ImpersonateIn, user=Depends(platform_admin)):
    return orgs.impersonate(body.tenant_id, body.user_id, user, IMPERSONATE_HOURS)


# ---------- organisations ----------

def deletion_settings(user=Depends(platform_admin)):
    return org_deletion.deletion_settings()


def list_orgs(q: str = "", plan: str = "", status: str = "", limit: int = 100, offset: int = 0, user=Depends(platform_admin)):
    return orgs.list_orgs(q, plan, status, limit, offset)


def create_org(body: OrgIn, user=Depends(platform_admin)):
    return orgs.create(body, user)


def delete_org(tenant_id: str, body: DeleteOrgIn, request: Request, user=Depends(platform_admin)):
    return orgs.delete(tenant_id, body.confirm_name, body.key, user, security.client_ip(request), now=body.now)


def erase_org(tenant_id: str, body: DeleteOrgIn, request: Request, user=Depends(platform_admin)):
    return orgs.erase(tenant_id, body.confirm_name, body.key, user, security.client_ip(request))


def restore_org(tenant_id: str, user=Depends(platform_admin)):
    return orgs.restore(tenant_id, user)


def get_org(tenant_id: str, user=Depends(platform_admin)):
    return orgs.view(tenant_id)


def suspend_org(tenant_id: str, body: SuspendIn, user=Depends(platform_admin)):
    return orgs.suspend(tenant_id, body.suspended, body.reason, user)


def add_member(tenant_id: str, body: MemberIn, user=Depends(platform_admin)):
    return orgs.add_member(tenant_id, body, user)


def change_member(tenant_id: str, member_id: str, body: RoleIn, user=Depends(platform_admin)):
    return orgs.change_member(tenant_id, member_id, body.role, user)


def remove_member(tenant_id: str, member_id: str, user=Depends(platform_admin)):
    return orgs.remove_member(tenant_id, member_id, user)


def set_org_plan(tenant_id: str, body: PlanSetIn, user=Depends(platform_admin)):
    return orgs.set_plan(tenant_id, body, user)


def set_org_overrides(tenant_id: str, body: OverridesIn, user=Depends(platform_admin)):
    return orgs.set_overrides(tenant_id, body.model_dump(), user)


def set_org_category(tenant_id: str, body: CategoryIn, user=Depends(platform_admin)):
    return orgs.set_category(tenant_id, body.category, user)


def set_org_region(tenant_id: str, body: RegionIn, user=Depends(platform_admin)):
    return orgs.set_region(tenant_id, body.region, user)


def set_widget_footer(tenant_id: str, body: WidgetFooterIn, user=Depends(platform_admin)):
    return orgs.set_widget_footer(tenant_id, body.mode, body.text, body.url, user)


def add_credit(tenant_id: str, body: CreditIn, user=Depends(platform_admin)):
    return orgs.add_credit(tenant_id, body.amount_cents, body.currency, body.reason, user)


def get_org_terms(tenant_id: str, user=Depends(platform_admin)):
    return orgs.referral_terms(tenant_id)


def put_org_terms(tenant_id: str, body: ScopedIn, user=Depends(platform_admin)):
    return orgs.set_referral_terms(tenant_id, body.terms, body.apply_to, user)


def delete_org_terms(tenant_id: str, apply_to: Scope, user=Depends(platform_admin)):
    return orgs.clear_referral_terms(tenant_id, apply_to, user)


# ---------- users ----------

def list_users(q: str = "", limit: int = 200, user=Depends(platform_admin)):
    return platform_users.list_users(q, limit)


def patch_user(user_id: str, body: UserPatch, user=Depends(platform_admin)):
    return platform_users.update(user_id, body.model_dump(exclude_none=True), user)


def user_deletion_preview(user_id: str, user=Depends(platform_admin)):
    return platform_users.deletion_preview(user_id)


def delete_user(user_id: str, body: DeleteUserIn, request: Request, user=Depends(platform_admin)):
    return platform_users.delete(
        user_id,
        body.confirm_email,
        body.key,
        body.delete_orgs,
        user,
        security.client_ip(request),
    )


def reset_password(user_id: str, user=Depends(platform_admin)):
    return platform_users.reset_password(user_id, user)


# ---------- plans ----------

def list_plans(user=Depends(platform_admin)):
    return plan_admin.list_plans()


def create_plan(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return plan_admin.create(body, user)


def update_plan(plan_id: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return plan_admin.update(plan_id, body, user)


def delete_plan(plan_id: str, user=Depends(platform_admin)):
    return plan_admin.delete(plan_id, user)


# ---------- coupons & referrals ----------

def list_coupons(q: str = "", batch: str = "", user=Depends(platform_admin)):
    return promotions.list_coupons(q, batch)


def get_coupon(coupon_id: str, user=Depends(platform_admin)):
    return promotions.coupon(coupon_id)


def create_coupon(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return promotions.create_coupon(body, user)


def bulk_coupons(body: BulkIn, user=Depends(platform_admin)):
    return promotions.bulk_coupons(body.count, body.prefix, body.terms, user)


def patch_coupon(coupon_id: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return promotions.update_coupon(coupon_id, body, user)


def delete_coupon(coupon_id: str, user=Depends(platform_admin)):
    return promotions.delete_coupon(coupon_id, user)


def issue_coupon(coupon_id: str, body: IssueIn, user=Depends(platform_admin)):
    return promotions.issue_coupon(coupon_id, body.tenant_ids, body.message, user)


def get_program(user=Depends(platform_admin)):
    return promotions.program()


def put_program(body: ScopedIn, user=Depends(platform_admin)):
    return promotions.save_program(body.terms, body.apply_to, user)


def list_referrals(status: str = "", referrer: str = "", user=Depends(platform_admin)):
    return promotions.list_referrals(status, referrer)


def set_referral_status(referral_id: str, body: ReferralStatusIn, user=Depends(platform_admin)):
    return promotions.set_referral_status(referral_id, body.status, body.give_reward, user)


# ---------- billing providers, audit & events ----------

def provider_status(user=Depends(platform_admin)):
    return providers.status()


def switch_provider(body: ProviderIn, user=Depends(platform_admin)):
    return providers.switch_active_provider(body.active, user)


def retire_provider(body: RetireIn, user=Depends(platform_admin)):
    return providers.retire_provider(body.provider, body.retired, user)


def audit_log(limit: int = 100, page: int = 1, user=Depends(platform_admin)):
    return insights_service.audit_log(limit=limit, page=page)


def billing_events(request: Request, limit: int = 100, user=Depends(platform_admin)):
    return insights_service.billing_events(limit=limit)


# ---------- assistant rules & voice engine ----------

def get_identity(user=Depends(platform_admin)):
    return rules.identity_view()


def put_identity(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return rules.save_identity(body.get("items"), user)


def reset_identity(user=Depends(platform_admin)):
    return rules.reset_identity(user)


def get_business_facts(user=Depends(platform_admin)):
    return rules.facts_view()


def put_business_facts(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return rules.save_facts(body.get("items"), user)


def reset_business_facts(user=Depends(platform_admin)):
    return rules.reset_facts(user)


def get_questions(user=Depends(platform_admin)):
    return rules.questions_view()


def put_questions(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return rules.save_questions(body.get("caller"), body.get("knowledge"), user)


def get_voice_engine(user=Depends(platform_admin)):
    return voice_engine.view()


def put_voice_engine(body: VoiceEngineIn, user=Depends(platform_admin)):
    return voice_engine.update(body, user)


# ---------- telephony & admin dialer ----------

def get_twilio(user=Depends(platform_admin)):
    return phone_admin.view()


def put_twilio(body: TwilioIn, user=Depends(platform_admin)):
    return phone_admin.save_account(body.account_sid, body.auth_token, user)


def put_signalwire(body: SignalWireIn, user=Depends(platform_admin)):
    return phone_admin.save_signalwire(body.space_url, body.project_id, body.api_token, body.signing_key, user)


def put_telephony_provider(body: TelephonyProviderIn, user=Depends(platform_admin)):
    return phone_admin.switch_provider(body.provider, user)


def put_telephony_providers(body: TelephonyProvidersIn, user=Depends(platform_admin)):
    return phone_admin.set_providers(body.enabled, body.default, user)


def assign_twilio_number(body: AssignIn, user=Depends(platform_admin)):
    return phone_admin.assign_number(
        body.number,
        body.tenant_id,
        user,
        keep=body.keep,
        provider=body.provider or None,
    )


def get_admin_inbox(user=Depends(platform_admin)):
    return admin_dialer.mint_inbox_token(user)


def list_admin_calls(contact_email: str = "", user=Depends(platform_admin)):
    return {"calls": admin_dialer.list_history(contact_email=contact_email)}


def start_admin_call(body: OutboundCallIn, user=Depends(platform_admin)):
    return admin_dialer.start_call(
        body.from_number,
        body.to_number,
        body.mode,
        body.my_number,
        user,
        contact_email=body.contact_email,
        contact_name=body.contact_name,
        business=body.business,
        provider=body.provider,
    )


def get_admin_call(call_id: str, user=Depends(platform_admin)):
    return admin_dialer.get_call(call_id)


def analyze_admin_call(call_id: str, user=Depends(platform_admin)):
    return admin_dialer.analyze_or_404(call_id)


def answer_admin_call(call_id: str, user=Depends(platform_admin)):
    return admin_dialer.answer_inbound(call_id, user)


async def hangup_admin_call(call_id: str, user=Depends(platform_admin)):
    return await admin_dialer.hangup_call_async(call_id, user)


# ---------- storage, recording, transfers, cleanup, categories & voice calls ----------

def get_storage(user=Depends(platform_admin)):
    return storage_admin.view()


def put_storage(body: StorageIn, user=Depends(platform_admin)):
    return storage_admin.save(body.active, body.r2.model_dump(), body.s3.model_dump(), user)


def move_storage_files(user=Depends(platform_admin)):
    return storage_admin.move_files(user)


def test_storage(provider: Literal["r2", "s3"], user=Depends(platform_admin)):
    return storage_admin.test(provider)


def get_recording(user=Depends(platform_admin)):
    return recording.admin_view()


def put_recording(body: dict = Body(...), user=Depends(platform_admin)):
    return recording.update_admin_settings(body, user)


def get_transfers(user=Depends(platform_admin)):
    return transfers.admin_view()


def put_transfers(body: dict = Body(...), user=Depends(platform_admin)):
    return transfers.update_platform(body, user)


def get_lead_cleanup(user=Depends(platform_admin)):
    return lead_quality.cleanup_view()


def post_lead_cleanup(body: dict = Body(...), user=Depends(platform_admin)):
    return lead_quality.apply_cleanup(body, user)


def get_categories(user=Depends(platform_admin)):
    return business_categories.admin_view()


def put_categories(body: dict = Body(...), user=Depends(platform_admin)):
    return business_categories.save_admin(body, user)


def get_voice_calls(user=Depends(platform_admin)):
    return call_settings.admin_view()


def put_voice_calls(body: dict = Body(...), user=Depends(platform_admin)):
    return call_settings.update_admin(body, user)


def preview_voice_calls(body: dict = Body(...), user=Depends(platform_admin)):
    return call_settings.preview_spoken(body)


# ---------- backups ----------

def get_backups(user=Depends(platform_admin)):
    return backups.listing()


def make_backup(user=Depends(platform_admin)):
    return backups.start_backup(user)


async def upload_backup(request: Request, user=Depends(platform_admin)):
    return await backups.upload(request, user)


def backup_link(name: str, user=Depends(platform_admin)):
    return backups.download_link(name, user)


def backup_file(name: str, exp: str = "", sig: str = ""):
    path = backups.get_backup_file_or_404(name, exp, sig)
    return FileResponse(path, media_type="application/gzip", filename=name)


def restore_backup(name: str, body: RestoreIn, user=Depends(platform_admin)):
    return backups.confirm_restore(name, body.confirm, user)


def delete_backup(name: str, user=Depends(platform_admin)):
    return backups.delete(name, user)
