"""Owner dashboard API. Every route except tenant creation needs `Authorization: Bearer <admin_token>`."""
from typing import Any, Literal

from fastapi import BackgroundTasks, Body, Depends, Header, Request
from pydantic import BaseModel, Field as PField

from app.http.controllers.base import invalid_input
from app.services import (
    answers,
    business_facts,
    identity,
    inbox,
    knowledge,
    overview as overview_service,
    profile,
    publishing,
    questions,
    site_security,
    tenants,
)
from app.utils import security
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

class TenantIn(BaseModel):
    website: str | None = None
    name: str | None = None
    region: Literal["uk", "us"] = "uk"
    email: str | None = PField(None, max_length=200)
    password: str | None = PField(None, max_length=200)
    owner_name: str | None = PField(None, max_length=80)
    accept_terms: bool = False
    ref: str | None = PField(None, max_length=40)


class StrictMode(BaseModel):
    chat: bool
    voice: bool


class LeadAlerts(BaseModel):
    email_on: bool = True
    email: str = PField("", max_length=254)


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
    questions: list[str] = PField(min_length=1)
    answer: str = PField(min_length=1)
    status: Literal["suggested", "approved", "hidden"] = "approved"
    intent: str | None = None


class AnswerPatch(BaseModel):
    questions: list[str] | None = None
    answer: str | None = None
    status: Literal["suggested", "approved", "hidden"] | None = None
    intent: str | None = None


class IdsIn(BaseModel):
    ids: list[str] = PField(min_length=1, max_length=200)


class OwnerAnswerIn(BaseModel):
    answer: str = PField(min_length=1)
    questions: list[str] | None = None


class PublishIn(BaseModel):
    force: bool = False


class LeadPatch(BaseModel):
    status: Literal["new", "retry", "contacted", "quoted", "won", "lost"] | None = None
    note: str | None = PField(None, max_length=1000)


class SecurityIn(BaseModel):
    domains: list[str] | None = None
    allow_subdomains: bool | None = None
    allow_localhost: bool | None = None
    daily_messages: int | None = PField(None, ge=10, le=200_000)
    daily_call_minutes: int | None = PField(None, ge=0, le=20_000)
    calls_at_once: int | None = PField(None, ge=1, le=50)
    ip_daily_messages: int | None = PField(None, ge=5, le=5000)
    ip_hourly_messages: int | None = PField(None, ge=2, le=1000)
    ip_daily_call_minutes: int | None = PField(None, ge=1, le=1000)
    ip_daily_calls: int | None = PField(None, ge=1, le=100)


# ---------- helpers ----------

def _draft_only(request: Request) -> bool:
    """Reps can write answers, while managers/owners approve what customers hear."""
    return getattr(request.state, "role", "owner") == "rep"


# ---------- tenant & settings ----------

def create_tenant(
    body: TenantIn,
    request: Request,
    background_tasks: BackgroundTasks,
    x_bootstrap_token: str = Header(default=""),
):
    return tenants.create_tenant(
        body,
        security.client_ip(request),
        x_bootstrap_token,
        background_tasks=background_tasks,
    )


def me(request: Request, tenant=Depends(tenant_for_admin)):
    return tenants.summary(
        tenant,
        request.state.user_id,
        request.state.role,
        getattr(request.state, "impersonated_by", None),
    )


def update_settings(body: SettingsIn, tenant=Depends(tenant_for_admin)):
    return tenants.update_settings(tenant, body.model_dump(exclude_none=True))


def jobs(tenant=Depends(tenant_for_admin)):
    return tenants.jobs(tenant)


# ---------- overview & crawling ----------

def overview(days: int = 7, tz: str = "UTC", tenant=Depends(tenant_for_admin)):
    return overview_service.overview(tenant, days, tz)


def crawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    return knowledge.start_job_response(tenant["_id"], "start_crawl", fresh=fresh)


def recrawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    return knowledge.start_job_response(tenant["_id"], "recrawl", fresh=fresh)


# ---------- profile ----------

def get_profile(tenant=Depends(tenant_for_admin)):
    return profile.view(tenant)


def patch_profile(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    return profile.update(tenant, body)


def resolve_review(key: str, body: ReviewIn, tenant=Depends(tenant_for_admin)):
    return profile.resolve_review(tenant, key, body.keep)


# ---------- answer bank ----------

def list_answers(status: str | None = None, tenant=Depends(tenant_for_admin)):
    return answers.list_answers(tenant, status)


def create_answer(body: AnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.create_answer(
        tenant,
        body.questions,
        body.answer,
        body.status,
        body.intent,
        _draft_only(request),
    )


def update_answer(answer_id: str, body: AnswerPatch, tenant=Depends(tenant_for_admin)):
    return answers.update_answer(tenant, answer_id, body.model_dump(exclude_unset=True))


def delete_answer(answer_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.delete_answer(
        tenant,
        answer_id,
        getattr(request.state, "user_id", None),
        getattr(request.state, "impersonated_by", None),
    )


def approve_pack(tenant=Depends(tenant_for_admin)):
    return answers.approve_pack(tenant)


# ---------- unanswered & price gaps ----------

def list_unanswered(status: str = "open", tenant=Depends(tenant_for_admin)):
    return answers.list_unanswered(tenant, status)


def dismiss_many(body: IdsIn, tenant=Depends(tenant_for_admin)):
    return {"dismissed": answers.set_status_many(tenant, body.ids, "dismissed")}


def price_gaps(tenant=Depends(tenant_for_admin)):
    return answers.price_gaps(tenant)


def resolve_price_gaps(body: IdsIn, tenant=Depends(tenant_for_admin)):
    return {"resolved": answers.set_status_many(tenant, body.ids, "answered", fact_topic="price")}


def reopen_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    return answers.set_status(tenant, item_id, "open")


def answer_unanswered(item_id: str, body: OwnerAnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.answer_unanswered(tenant, item_id, body.answer, body.questions, _draft_only(request))


def dismiss_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    return answers.set_status(tenant, item_id, "dismissed")


# ---------- inbox: leads, conversations, calls, outbox ----------

def list_leads(tenant=Depends(tenant_for_admin)):
    return inbox.list_leads(tenant)


def update_lead(lead_id: str, body: LeadPatch, request: Request, tenant=Depends(tenant_for_admin)):
    return inbox.update_lead(
        tenant,
        lead_id,
        body.status,
        body.note,
        getattr(request.state, "role", "owner"),
        getattr(request.state, "user_id", None),
    )


def list_conversations(tenant=Depends(tenant_for_admin)):
    return inbox.list_conversations(tenant)


def get_conversation(conversation_id: str, tenant=Depends(tenant_for_admin)):
    return inbox.get_conversation(tenant, conversation_id)


def delete_conversation(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return inbox.delete_conversation(tenant, conversation_id, getattr(request.state, "user_id", None))


def list_calls(tenant=Depends(tenant_for_admin)):
    return inbox.list_calls(tenant)


def list_outbox(tenant=Depends(tenant_for_admin)):
    return inbox.list_outbox(tenant)


# ---------- security ----------

def get_security(tenant=Depends(tenant_for_admin)):
    return site_security.view(tenant)


def put_security(body: SecurityIn, tenant=Depends(tenant_for_admin)):
    return site_security.update(tenant, body.model_dump(exclude_none=True))


def rotate_admin_key(tenant=Depends(tenant_for_admin)):
    return site_security.rotate_admin_key(tenant)


def rotate_session(tenant=Depends(tenant_for_admin)):
    return site_security.rotate_session(tenant)


def rotate_public_key(tenant=Depends(tenant_for_admin)):
    return site_security.rotate_public_key(tenant)


# ---------- forwarding ----------

def get_forwarding(tenant=Depends(tenant_for_admin)):
    return tenants.forwarding_view(tenant)


def put_forwarding(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    return tenants.save_forwarding(tenant, body)


# ---------- publish, install, coverage & verify ----------

def publish(body: PublishIn | None = None, tenant=Depends(tenant_for_admin)):
    return publishing.publish(tenant, bool(body and body.force))


def versions(tenant=Depends(tenant_for_admin)):
    return publishing.versions(tenant)


def install(tenant=Depends(tenant_for_admin)):
    return tenants.install_info(tenant)


def get_coverage(tenant=Depends(tenant_for_admin)):
    return knowledge.latest_coverage(tenant)


def run_coverage(tenant=Depends(tenant_for_admin)):
    return knowledge.run_coverage(tenant)


def verify(tenant=Depends(tenant_for_admin)):
    return tenants.verify_site(tenant)


# ---------- assistant identity, business facts & caller questions ----------

def get_identity(tenant=Depends(tenant_for_admin)):
    return identity.business_view(tenant)


def put_identity(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    with invalid_input():
        return identity.save_values(tenant, body.get("values"))


def get_business_facts(tenant=Depends(tenant_for_admin)):
    return business_facts.business_view(tenant)


def put_business_facts(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    return business_facts.save_from_payload(tenant, body)


def get_questions(tenant=Depends(tenant_for_admin)):
    return questions.caller_view(tenant)


def put_questions(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    with invalid_input():
        return questions.save_tenant(tenant, body.get("caller"), body.get("custom"))
