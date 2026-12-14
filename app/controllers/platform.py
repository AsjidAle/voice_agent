"""Platform admin API (the SaaS operator): /api/platform/*, every route needs a platform admin
session (auth.platform_admin), except a backup's download, which needs the signed 5-minute link a platform admin
asked for. Every change is written to `platform_audit`. UI: static/platform/."""
from typing import Any, Literal

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictInt

from app.controllers.base import ApiError, NotFound
from app.services import accounts
from app.models import db
from app.utils import security
from app.utils.auth import platform_admin
from app.services.billing import providers
from app.models import billing_store as store
from app.services import organisations as orgs, plan_admin, platform_users, promotions, system_checks
from app.services import assistant_rules as rules, backups, phone_admin, storage_admin, voice_engine
from app.services import insights as insights_service
from app.utils.common import audit, out

RoleName = Literal["owner", "manager", "rep"]
Scope = Literal["new_only", "include_pending"]


# ---------- models ----------

Access = Literal["set", "temp", "email"]


class OrgIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    website: str | None = Field(None, max_length=300)
    region: Literal["uk", "us"] = "uk"
    owner_email: str = Field(max_length=200)
    owner_name: str = Field("", max_length=80)
    plan_id: str | None = None
    # how a new owner gets in (accounts.create_user_for): the admin's own password, a one-time one, or an email link
    access: Access = "temp"
    password: str | None = Field(None, max_length=200)
    require_change: bool = True


class DeleteOrgIn(BaseModel):
    confirm_name: str = Field(max_length=200)
    key: str = Field(max_length=300)       # the deletion key, or the admin's own password when none is set
    now: bool = False                      # erase at once (a hard delete) instead of scheduling it


class DeleteUserIn(BaseModel):
    confirm_email: str = Field(max_length=320)
    key: str = Field(max_length=300)       # as for deleting a business
    delete_orgs: bool = False              # also erase businesses where they're the only member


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
    plan_id: str | None = None          # an existing plan, or
    custom: dict[str, Any] | None = None  # a new custom plan just for this org {name, price, currency, features, limits}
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
    limits: dict[str, StrictInt | None] = {}   # strict: true/false or "3" aren't numbers of hours


class CreditIn(BaseModel):
    # negative takes credit back; $/£10,000 either way at most (a positive amount reaches Stripe balances)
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


# ---------- me + overview ----------

def me(user=Depends(platform_admin)):
    from app.utils import config
    return {**accounts.public_user(user), "voice_clone_enabled": config.VOICE_CLONE_ENABLED}


def overview(user=Depends(platform_admin)):
    return insights_service.overview()


def insights(user=Depends(platform_admin)):
    """Everything the overview shows beyond the headline numbers (app/services/insights.py)."""
    return insights_service.insights()


def checklist(user=Depends(platform_admin)):
    return system_checks.checklist()


# ---------- view as a business (impersonation) ----------

IMPERSONATE_HOURS = 2


class ImpersonateIn(BaseModel):
    tenant_id: str
    user_id: str | None = None   # a member to view as; default: the owner (or the business itself if nobody has a login)


def impersonate(body: ImpersonateIn, user=Depends(platform_admin)):
    """A short dashboard session for one business, seen as one of its people. Recorded in the audit log."""
    return orgs.impersonate(body.tenant_id, body.user_id, user, IMPERSONATE_HOURS)


# ---------- insights: what needs attention, the funnel, revenue and usage ----------


# ---------- system checklist: is this server ready for real customers? ----------


# ---------- organisations ----------


def deletion_settings(user=Depends(platform_admin)):
    from app.services import org_deletion
    a = db.platform_settings.find_one({"_id": "delete_key_attempts"}) or {}
    return out({"enabled": True, "confirm_with": org_deletion.confirm_with(), "grace_days": org_deletion.grace_days(),
                "locked_until": a.get("locked_until") if a.get("locked_until") and a["locked_until"] > db.now() else None})


def list_orgs(q: str = "", plan: str = "", status: str = "", limit: int = 100, offset: int = 0,
              user=Depends(platform_admin)):
    return orgs.list_orgs(q, plan, status, limit, offset)


def create_org(body: OrgIn, user=Depends(platform_admin)):
    return orgs.create(body, user)


def delete_org(tenant_id: str, body: DeleteOrgIn, request: Request, user=Depends(platform_admin)):
    return orgs.delete(tenant_id, body.confirm_name, body.key, user, security.client_ip(request), now=body.now)


def erase_org(tenant_id: str, body: DeleteOrgIn, request: Request, user=Depends(platform_admin)):
    """Erase a business that's scheduled for deletion now, without waiting for its grace period."""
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


class CategoryIn(BaseModel):
    category: str = Field(..., max_length=40)


def set_org_category(tenant_id: str, body: CategoryIn, user=Depends(platform_admin)):
    return orgs.set_category(tenant_id, body.category, user)


class RegionIn(BaseModel):
    region: Literal["uk", "us"]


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
    """What deleting this person would touch (businesses they're alone in, or the only owner of)."""
    return platform_users.deletion_preview(user_id)


def delete_user(user_id: str, body: DeleteUserIn, request: Request, user=Depends(platform_admin)):
    """Delete a person's account for good. Confirmed like deleting a business."""
    return platform_users.delete(user_id, body.confirm_email, body.key, body.delete_orgs, user, security.client_ip(request))


def reset_password(user_id: str, user=Depends(platform_admin)):
    """A new one-time password, shown once; they choose their own at the next login."""
    return platform_users.reset_password(user_id, user)


# ---------- plans ----------

def list_plans(user=Depends(platform_admin)):
    return plan_admin.list_plans()


def create_plan(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return plan_admin.create(body, user)


def update_plan(plan_id: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    return plan_admin.update(plan_id, body, user)


def delete_plan(plan_id: str, user=Depends(platform_admin)):
    """Archive when any business uses it (or ever did, per billing events); delete otherwise."""
    return plan_admin.delete(plan_id, user)


# ---------- coupons ----------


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
    """Deactivate when it's been used (keeps the history); delete otherwise."""
    return promotions.delete_coupon(coupon_id, user)


def issue_coupon(coupon_id: str, body: IssueIn, user=Depends(platform_admin)):
    return promotions.issue_coupon(coupon_id, body.tenant_ids, body.message, user)


# ---------- referrals ----------

def get_program(user=Depends(platform_admin)):
    return promotions.program()


def put_program(body: ScopedIn, user=Depends(platform_admin)):
    return promotions.save_program(body.terms, body.apply_to, user)


def list_referrals(status: str = "", referrer: str = "", user=Depends(platform_admin)):
    return promotions.list_referrals(status, referrer)


def set_referral_status(referral_id: str, body: ReferralStatusIn, user=Depends(platform_admin)):
    return promotions.set_referral_status(referral_id, body.status, body.give_reward, user)


# ---------- provider + audit ----------

def provider_status(user=Depends(platform_admin)):
    return providers.status()


class ProviderIn(BaseModel):
    active: str


def switch_provider(body: ProviderIn, user=Depends(platform_admin)):
    """Switch the provider new checkouts use. Existing subscriptions stay on theirs."""
    if body.active not in providers.registry():
        raise HTTPException(422, "Unknown payment provider")
    if body.active != "manual" and not providers.get(body.active).configured():
        raise HTTPException(409, "Add this provider's keys on the server first (see the card below).")
    before = providers.active_name()
    providers.set_active(body.active)
    if body.active in providers.retired():          # using it again for new checkouts brings it back
        providers.set_retired(body.active, False)
    audit(user, "billing.provider", body.active, {"from": before})
    return providers.status()


class RetireIn(BaseModel):
    provider: str
    retired: bool


def retire_provider(body: RetireIn, user=Depends(platform_admin)):
    """Fallback switch: retire a provider (account restricted, outage). Its paying businesses are asked to re-enter their
    card with the active provider, free until their paid period ends; their old subscription is then cancelled."""
    if body.provider not in providers.registry() or body.provider == "manual":
        raise HTTPException(422, "Unknown payment provider")
    if body.retired and body.provider == providers.active_name():
        raise HTTPException(409, "Switch new sign-ups to another provider first, then retire this one.")
    providers.set_retired(body.provider, body.retired)
    audit(user, "billing.provider.retired" if body.retired else "billing.provider.restored", body.provider,
          {"subscribers": providers.subscribers().get(body.provider, 0)})
    return providers.status()


def audit_log(limit: int = 100, page: int = 1, user=Depends(platform_admin)):
    """Newest first, a page at a time. -> {entries, total, page, pages, limit}"""
    limit = max(1, min(limit, 1000))
    total = store.platform_audit.count_documents({})
    pages = max(1, -(-total // limit))
    page = max(1, min(page, pages))
    rows = store.platform_audit.find().sort([("at", -1), ("_id", -1)]).skip((page - 1) * limit).limit(limit)
    return out({"entries": list(rows), "total": total, "page": page, "pages": pages, "limit": limit})


def billing_events(request: Request, limit: int = 100, user=Depends(platform_admin)):
    return out({"events": list(store.billing_events.find().sort("at", -1).limit(max(1, min(limit, 1000))))})


# ---------- the assistant's identity, business-fact topics, caller questions (app/services/assistant_rules.py) ----------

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


# ---------- voice cloning & AI hardware engine ----------

def get_voice_engine(user=Depends(platform_admin)):
    return voice_engine.view()



class VoiceEngineIn(BaseModel):
    engine: str | None = None
    device: str | None = None
    openvoice_tau: float | None = Field(None, ge=0.0, le=1.0)
    f5_nfe_steps: int | None = Field(None, ge=8, le=64)
    enforce_gender: bool | None = None


def put_voice_engine(body: VoiceEngineIn, user=Depends(platform_admin)):
    return voice_engine.update(body, user)



class TwilioIn(BaseModel):
    account_sid: str = Field("", max_length=64)
    auth_token: str = Field("", max_length=128)     # blank: keep the saved one


class SignalWireIn(BaseModel):
    space_url: str = Field("", max_length=200)
    project_id: str = Field("", max_length=64)
    api_token: str = Field("", max_length=128)      # blank: keep the saved one
    signing_key: str = Field("", max_length=256)    # blank: keep the saved one


class TelephonyProviderIn(BaseModel):
    provider: Literal["twilio", "signalwire"]


class TelephonyProvidersIn(BaseModel):
    enabled: list[Literal["twilio", "signalwire"]] = Field(..., min_length=1, max_length=2)   # one of them, or both
    default: Literal["twilio", "signalwire"]                                                 # new numbers and calls


class AssignIn(BaseModel):
    number: str = Field(..., max_length=20)
    tenant_id: str | None = Field(None, max_length=64)   # None: free the number
    keep: bool = False                                    # with no tenant_id: keep it for the platform's own use
    provider: Literal["", "twilio", "signalwire"] = ""    # the account the number is in (blank: looked up)


class OutboundCallIn(BaseModel):
    from_number: str = Field(..., max_length=24)
    to_number: str = Field(..., max_length=24)
    mode: Literal["browser", "phone"] = "browser"
    my_number: str = Field("", max_length=24)
    contact_email: str = Field("", max_length=160)
    contact_name: str = Field("", max_length=120)
    business: str = Field("", max_length=160)
    provider: Literal["", "twilio", "signalwire"] = ""    # blank: the provider whose account has the From number


# ---------- phone calls (Twilio & SignalWire) ----------

def get_twilio(user=Depends(platform_admin)):
    return phone_admin.view()


def put_twilio(body: TwilioIn, user=Depends(platform_admin)):
    """Save the Twilio account (checked with Twilio first). The auth token is stored encrypted and never sent back."""
    return phone_admin.save_account(body.account_sid, body.auth_token, user)


def put_signalwire(body: SignalWireIn, user=Depends(platform_admin)):
    """Save the SignalWire account (checked via LaML API first). Secrets are stored encrypted and never sent back."""
    return phone_admin.save_signalwire(body.space_url, body.project_id, body.api_token, body.signing_key, user)


def put_telephony_provider(body: TelephonyProviderIn, user=Depends(platform_admin)):
    """Make this provider the default ('twilio' | 'signalwire'), putting it in use if it isn't already."""
    return phone_admin.switch_provider(body.provider, user)


def put_telephony_providers(body: TelephonyProvidersIn, user=Depends(platform_admin)):
    """Use Twilio, SignalWire or both at once, and which one new numbers and the admin's calls use by default."""
    return phone_admin.set_providers(body.enabled, body.default, user)


def assign_twilio_number(body: AssignIn, user=Depends(platform_admin)):
    """Give a number to a business and point it at this server, free it, or keep it for the platform."""
    return phone_admin.assign_number(body.number, body.tenant_id, user, keep=body.keep, provider=body.provider or None)


def get_admin_inbox(user=Depends(platform_admin)):
    """Mint a short-lived token for the Platform Admin incoming-call WebSocket and return any ringing calls."""
    from app.controllers import admin_dialer
    return admin_dialer.mint_inbox_token(user)


def list_admin_calls(contact_email: str = "", user=Depends(platform_admin)):
    from app.controllers import admin_dialer
    return {"calls": admin_dialer.list_history(contact_email=contact_email)}


def start_admin_call(body: OutboundCallIn, user=Depends(platform_admin)):
    """Place an outbound call from Platform Admin using any chosen From number."""
    from app.controllers import admin_dialer
    return admin_dialer.start_call(
        body.from_number, body.to_number, body.mode, body.my_number, user,
        contact_email=body.contact_email, contact_name=body.contact_name, business=body.business,
        provider=body.provider,
    )


def get_admin_call(call_id: str, user=Depends(platform_admin)):
    from app.controllers import admin_dialer
    return admin_dialer.get_call(call_id)


def analyze_admin_call(call_id: str, user=Depends(platform_admin)):
    """Run or re-run speech-to-text and AI strategy/notes extraction on a recorded call."""
    from app.controllers import admin_dialer
    res = admin_dialer.analyze_call_recording(call_id)
    if not res:
        raise HTTPException(404, "No recording found for that call")
    return res


def answer_admin_call(call_id: str, user=Depends(platform_admin)):
    """Answer a ringing inbound call to a Kept-for-us number in the browser."""
    from app.controllers import admin_dialer
    return admin_dialer.answer_inbound(call_id, user)


async def hangup_admin_call(call_id: str, user=Depends(platform_admin)):
    from app.controllers import admin_dialer
    return await admin_dialer.hangup_call_async(call_id, user)


# ---------- file storage (server disk, Cloudflare R2, Amazon S3) ----------

class StoreIn(BaseModel):
    region: str = Field("", max_length=40)
    account_id: str = Field("", max_length=64)
    access_key_id: str = Field("", max_length=128)
    secret_access_key: str = Field("", max_length=256)   # blank: keep the saved one
    bucket: str = Field("", max_length=63)
    public_url: str = Field("", max_length=300)
    endpoint: str = Field("", max_length=300)


class StorageIn(BaseModel):
    active: Literal["disk", "r2", "s3"]
    r2: StoreIn = Field(default_factory=StoreIn)
    s3: StoreIn = Field(default_factory=StoreIn)


def get_storage(user=Depends(platform_admin)):
    return storage_admin.view()


def put_storage(body: StorageIn, user=Depends(platform_admin)):
    """Save the R2 and S3 details and choose where new files go (checked end to end before switching)."""
    return storage_admin.save(body.active, body.r2.model_dump(), body.s3.model_dump(), user)


def move_storage_files(user=Depends(platform_admin)):
    """Optional: copy the email images already uploaded elsewhere into the store in use and point emails at the
    copies. The originals stay, so emails already sent keep their images."""
    return storage_admin.move_files(user)


def test_storage(provider: Literal["r2", "s3"], user=Depends(platform_admin)):
    """Check a store with its saved details without switching to it."""
    return storage_admin.test(provider)


# ---------- call recording (app/voice/recording.py) ----------

def get_recording(user=Depends(platform_admin)):
    from app.services.voice import recording
    n = db.db.calls.count_documents({"recordings.0": {"$exists": True}})
    waiting = db.db.calls.count_documents({"recordings": {"$elemMatch": {"r2": {"$exists": False}}}})
    bucket = (recording.r2() or {}).get("bucket")
    return {"settings": recording.settings(), "recorded_calls": n, "default_notice": recording.NOTICE,
            "r2_bucket": bucket, "r2_waiting": waiting}


def put_recording(body: dict = Body(...), user=Depends(platform_admin)):
    from app.services.voice import recording
    s = recording.save_settings(body, by=user.get("email"))
    audit(user, "recording.settings", "phone notice on" if s["phone_notice"] else "phone notice off")
    return get_recording(user)


# ---------- transfers to a person: on for everyone, or off (an AI-only receptionist; app/transfers.py) ----------

def get_transfers(user=Depends(platform_admin)):
    from app.services import transfers
    from app.models import plans
    rows = list(store.plans.find({"active": True}, {"name": 1, "features": 1, "custom": 1}).sort("sort", 1))
    return {"settings": transfers.settings(), "feature": transfers.FEATURE, "label": plans.FEATURE_LABELS[transfers.FEATURE],
            "plans": [{"id": p["_id"], "name": p.get("name"), "custom": bool(p.get("custom")),
                       "on": transfers.FEATURE in (p.get("features") or [])} for p in rows]}


def put_transfers(body: dict = Body(...), user=Depends(platform_admin)):
    from app.services import transfers
    on = bool(body.get("enabled"))
    transfers.set_platform(on, by=user.get("email"))
    audit(user, "transfers.platform", "on" if on else "off")
    return get_transfers(user)


# ---------- lead clean-up: details saved before the last check on them (app/brain/lead_quality.py) ----------

def get_lead_cleanup(user=Depends(platform_admin)):
    from app.services.brain import lead_quality
    return {"leads": out(lead_quality.review())}


def post_lead_cleanup(body: dict = Body(...), user=Depends(platform_admin)):
    from app.services.brain import lead_quality
    ids = [str(x) for x in (body.get("lead_ids") or [])][:1000]
    n = lead_quality.apply(ids, by=user.get("email"))
    audit(user, "leads.cleaned", f"{n} leads")
    return {"cleaned": n, **get_lead_cleanup(user)}


# ---------- business categories: the widget's questions for each kind of business (app/business_categories.py) ----------

def get_categories(user=Depends(platform_admin)):
    from app.models import business_categories as bc
    return {**bc.all_categories(), "in_use": bc.in_use(), "max_questions": bc.MAX_QUESTIONS,
            "question_chars": bc.QUESTION_CHARS, "name_chars": bc.NAME_CHARS}


def put_categories(body: dict = Body(...), user=Depends(platform_admin)):
    from app.models import business_categories as bc
    try:
        d = bc.save(body.get("items"), body.get("default"), by=user.get("email"))
    except ValueError as e:
        raise ApiError(str(e), 422)
    audit(user, "categories.saved", ", ".join(i["name"] for i in d["items"]))
    return get_categories(user)


# ---------- voice calls: silence check-ins and pronunciations (app/voice/call_settings.py) ----------

def get_voice_calls(user=Depends(platform_admin)):
    from app.services.voice import call_settings as cs
    return {"settings": cs.settings(fresh=True), "defaults": cs.DEFAULTS, "limits": cs.LIMITS,
            "max_pronunciations": cs.MAX_PRONUNCIATIONS}


def put_voice_calls(body: dict = Body(...), user=Depends(platform_admin)):
    from app.services.voice import call_settings as cs
    s = cs.save_settings(body, by=user.get("email"))
    audit(user, "voice_calls.settings", f"{s['silence_checks']} check-ins, {len(s['pronunciations'])} pronunciations")
    return get_voice_calls(user)


def preview_voice_calls(body: dict = Body(...), user=Depends(platform_admin)):
    """How a sentence will be said with the pronunciations as saved: {"text"} -> {"spoken"}."""
    from app.services.voice import call_settings as cs
    return {"spoken": cs.say_words(" ".join(str(body.get("text") or "").split())[:500])}


# ---------- backups (app/services/backups.py) ----------

class RestoreIn(BaseModel):
    confirm: str = Field("", max_length=20)


def get_backups(user=Depends(platform_admin)):
    return backups.listing()


def make_backup(user=Depends(platform_admin)):
    """Start a backup of the whole database in the background; it shows in the list when it's ready."""
    return backups.start_backup(user)


async def upload_backup(request: Request, user=Depends(platform_admin)):
    """A backup file sent as the request body (not a form), checked and added to the list. Restoring is a second step."""
    return await backups.upload(request, user)


def backup_link(name: str, user=Depends(platform_admin)):
    """A download link for the browser, valid for 5 minutes (downloads can't send the login header)."""
    return backups.download_link(name, user)


def backup_file(name: str, exp: str = "", sig: str = ""):
    path = backups.file_for(name, exp, sig)
    if not path:
        raise NotFound("This download link has expired. Start the download again from Backups.")
    return FileResponse(path, media_type="application/gzip", filename=name)


def restore_backup(name: str, body: RestoreIn, user=Depends(platform_admin)):
    """Replace the live data with a backup (a backup of the current data is made first). Type RESTORE to confirm."""
    if body.confirm.strip().upper() != "RESTORE":
        raise ApiError("Type RESTORE to confirm", 422)
    return backups.start_restore(name, user)


def delete_backup(name: str, user=Depends(platform_admin)):
    return backups.delete(name, user)
