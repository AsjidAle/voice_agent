"""Owner dashboard API. Every route except tenant creation needs `Authorization: Bearer <admin_token>`."""
from typing import Any, Literal

from fastapi import BackgroundTasks, Body, Depends, Header, Query, Request

from app.http.controllers.base import invalid_input, Forbidden
from app.http.requests.admin import (
    AnswerIn,
    AnswerPatch,
    BusinessFactsIn,
    IdentityValuesIn,
    IdsIn,
    LeadAlerts,
    LeadPatch,
    OwnerAnswerIn,
    ProfilePatch,
    PublishIn,
    QuestionsIn,
    ReviewIn,
    SecurityIn,
    SettingsIn,
    StrictMode,
    TenantIn,
)
from app.services import (
    answers,
    business_facts,
    identity,
    inbox,
    handover,
    knowledge,
    overview as overview_service,
    profile,
    publishing,
    questions,
    site_security,
    tenants,
)
from app.utils import security
from app.utils.auth import tenant_for_admin, conversation_diagnostics, platform_operator
from app.utils.conversation_views import conversation_view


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
    result = tenants.summary(
        tenant,
        request.state.user_id,
        request.state.role,
        getattr(request.state, "impersonated_by", None),
    )
    result["conversation_diagnostics"] = conversation_diagnostics(request)
    return result


def update_settings(body: SettingsIn, request: Request, tenant=Depends(tenant_for_admin)):
    return tenants.update_settings(tenant, body.model_dump(exclude_none=True), getattr(request.state, "user_id", None))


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


def patch_profile(body: ProfilePatch, tenant=Depends(tenant_for_admin)):
    return profile.update(tenant, body.root)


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

def list_leads(date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = Query(500, ge=1, le=5000), offset: int = Query(0, ge=0),
               tenant=Depends(tenant_for_admin)):
    return inbox.list_leads(tenant, date_from=date_from, date_to=date_to, tz=tz, limit=limit, offset=offset)


def update_lead(lead_id: str, body: LeadPatch, request: Request, tenant=Depends(tenant_for_admin)):
    return inbox.update_lead(
        tenant,
        lead_id,
        body.status,
        body.note,
        getattr(request.state, "role", "owner"),
        getattr(request.state, "user_id", None),
    )


def list_conversations(request: Request,
                       sort_by: Literal["all", "needs_response", "longest_waiting", "recently_responded", "newest", "oldest"] = "all",
                       q: str = Query("", max_length=200), tenant=Depends(tenant_for_admin)):
    return conversation_view(inbox.list_conversations(tenant, sort_by=sort_by, q=q), conversation_diagnostics(request))


def get_conversation(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    result = inbox.get_conversation(tenant, conversation_id)
    diagnostics = conversation_diagnostics(request)
    if not diagnostics:
        result["state"] = {"lead": (result.get("state") or {}).get("lead") or {}}
    return conversation_view(result, diagnostics)


def delete_conversation(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return inbox.delete_conversation(tenant, conversation_id, getattr(request.state, "user_id", None))


def start_conversation_handover(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    if not conversation_diagnostics(request):
        raise Forbidden("Only Super Admins can hand over a conversation from this view.")
    return handover.start_owner_handover(tenant, conversation_id, getattr(request.state, "user_id", None),
                                         getattr(request.state, "role", "owner"))


def list_calls(request: Request, date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = Query(200, ge=1, le=2000), offset: int = Query(0, ge=0),
               before_at: str | None = None, before_id: str | None = None,
               tenant=Depends(tenant_for_admin)):
    return conversation_view(inbox.list_calls(tenant, date_from=date_from, date_to=date_to, tz=tz, limit=limit, offset=offset,
                                               before_at=before_at, before_id=before_id),
                             conversation_diagnostics(request))


def list_outbox(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                tenant=Depends(tenant_for_admin)):
    return inbox.list_outbox(tenant, page=page, page_size=page_size)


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

def get_identity(request: Request, tenant=Depends(tenant_for_admin)):
    can_edit_name = platform_operator(request) or request.state.role in ("owner", "manager")
    return {**identity.business_view(tenant), "can_edit_assistant_name": can_edit_name}


def put_identity(body: IdentityValuesIn, request: Request, tenant=Depends(tenant_for_admin)):
    can_edit_name = platform_operator(request) or request.state.role in ("owner", "manager")
    if "assistant_name" in body.values and not can_edit_name:
        raise Forbidden("Only a business admin can change the assistant's name.")
    with invalid_input():
        return {**identity.save_values(tenant, body.values), "can_edit_assistant_name": can_edit_name}


def get_business_facts(tenant=Depends(tenant_for_admin)):
    return business_facts.business_view(tenant)


def put_business_facts(body: BusinessFactsIn, tenant=Depends(tenant_for_admin)):
    with invalid_input():
        return business_facts.save_values(tenant, body.values)


def get_questions(tenant=Depends(tenant_for_admin)):
    return questions.caller_view(tenant)


def put_questions(body: QuestionsIn, tenant=Depends(tenant_for_admin)):
    with invalid_input():
        return questions.save_tenant(tenant, body.caller, body.custom)
