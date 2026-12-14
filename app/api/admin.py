"""Owner dashboard API. Every route except tenant creation needs `Authorization: Bearer <admin_token>`.

Modules written alongside this one (ingest, brain, voice) are imported inside the functions that
use them, so the dashboard keeps working while one of them is missing or broken.
"""
import logging
import secrets
from typing import Any, Literal

from fastapi import BackgroundTasks, Body, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field as PField

from .base import ApiRouter, invalid_input
from ..services import answers, inbox, profile, publishing, site_security, tenants
from ..services import overview as overview_service
from ..services.common import audit, out, try_import
from ..services.knowledge import start_job
from ..services.tenants import default_forwarding, new_verify_token
from .. import config, db, security
from ..auth import tenant_for_admin


router = ApiRouter()
log = logging.getLogger(__name__)


# ---------- helpers ----------


# ---------- request models ----------

class TenantIn(BaseModel):
    website: str | None = None          # optional: they can add it later in Settings, and it's read then
    name: str | None = None
    region: Literal["uk", "us"] = "uk"
    email: str | None = PField(None, max_length=200)      # optional: the owner's login (else the sk_ key only)
    password: str | None = PField(None, max_length=200)
    owner_name: str | None = PField(None, max_length=80)
    accept_terms: bool = False          # the sign-up form's required tick box: Terms and Privacy Policy, incl. call recording
    ref: str | None = PField(None, max_length=40)          # referral code from a ?ref= link


class StrictMode(BaseModel):
    chat: bool
    voice: bool


class LeadAlerts(BaseModel):       # the email about each new lead: on or off, and where it goes ("" = the profile's email)
    email_on: bool = True
    email: str = PField("", max_length=254)


class SettingsIn(BaseModel):       # no region: chosen at sign-up, then only the platform admin changes it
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
    questions: list[str] | None = None   # extra paraphrases besides the visitor's question


class PublishIn(BaseModel):
    force: bool = False   # publish even if the eval score dropped


# ---------- tenant ----------


# ---------- jobs ----------


@router.post("/api/tenants")
def create_tenant(body: TenantIn, request: Request, background_tasks: BackgroundTasks, x_bootstrap_token: str = Header(default="")):
    # each sign-up starts a crawl, so it's limited even with a valid setup code
    if not security.limiter.allow(f"signup:{security.client_ip(request)}", 5 / 60, burst=5):
        raise HTTPException(429, "Too many sign-ups from this address. Try again later.")
    need_code = bool(config.ADMIN_BOOTSTRAP_TOKEN) or not config.PUBLIC_SIGNUP
    if need_code and not (config.ADMIN_BOOTSTRAP_TOKEN and secrets.compare_digest(
            x_bootstrap_token, config.ADMIN_BOOTSTRAP_TOKEN)):
        raise HTTPException(401, "Invalid bootstrap token")
    if body.email and not body.accept_terms:
        raise HTTPException(422, "Tick the box to agree to the Terms and Privacy Policy.")
    res = tenants.signup(body, background_tasks)
    if body.accept_terms and res.get("tenant_id"):   # what they agreed to, and when (the legal pages' date then)
        from .pages import _date
        db.tenants.update_one({"_id": res["tenant_id"]}, {"$set": {"terms_accepted": {
            "at": db.now(), "email": body.email, "ip": security.client_ip(request), "version": _date(),
            "includes": ["terms", "privacy", "call_recording"]}}})
    return res


@router.get("/api/admin/me")
def me(request: Request, tenant=Depends(tenant_for_admin)):
    return tenants.summary(tenant, request.state.user_id, request.state.role, getattr(request.state, "impersonated_by", None))


@router.patch("/api/admin/settings")
def update_settings(body: SettingsIn, tenant=Depends(tenant_for_admin)):
    return tenants.update_settings(tenant, body.model_dump(exclude_none=True))


@router.get("/api/admin/jobs")
def jobs(tenant=Depends(tenant_for_admin)):
    return tenants.jobs(tenant)


# ---------- overview ----------

@router.get("/api/admin/overview")
def overview(days: int = 7, tz: str = "UTC", tenant=Depends(tenant_for_admin)):
    return overview_service.overview(tenant, days, tz)


@router.post("/api/admin/crawl")
def crawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    job_id, message = start_job(tenant["_id"], "start_crawl", fresh=fresh)
    return {"job_id": job_id, "message": message}


@router.post("/api/admin/recrawl")
def recrawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    job_id, message = start_job(tenant["_id"], "recrawl", fresh=fresh)
    return {"job_id": job_id, "message": message}


# ---------- profile ----------


@router.get("/api/admin/profile")
def get_profile(tenant=Depends(tenant_for_admin)):
    return profile.view(tenant)


@router.patch("/api/admin/profile")
def patch_profile(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    return profile.update(tenant, body)


@router.post("/api/admin/profile/review/{key}")
def resolve_review(key: str, body: ReviewIn, tenant=Depends(tenant_for_admin)):
    return profile.resolve_review(tenant, key, body.keep)


# ---------- answer bank ----------


def _draft_only(request):
    """Reps can write answers, but what the assistant says to customers is approved by a manager or the owner."""
    return getattr(request.state, "role", "owner") == "rep"


@router.get("/api/admin/answers")
def list_answers(status: str | None = None, tenant=Depends(tenant_for_admin)):
    return answers.list_answers(tenant, status)


@router.post("/api/admin/answers")
def create_answer(body: AnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.create_answer(tenant, body.questions, body.answer, body.status, body.intent, _draft_only(request))


@router.patch("/api/admin/answers/{answer_id}")
def update_answer(answer_id: str, body: AnswerPatch, tenant=Depends(tenant_for_admin)):
    return answers.update_answer(tenant, answer_id, body.model_dump(exclude_unset=True))


@router.delete("/api/admin/answers/{answer_id}")
def delete_answer(answer_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.delete_answer(tenant, answer_id, getattr(request.state, "user_id", None),
                                 getattr(request.state, "impersonated_by", None))


@router.post("/api/admin/answers/approve-pack")
def approve_pack(tenant=Depends(tenant_for_admin)):
    return answers.approve_pack(tenant)


# ---------- unanswered ----------

@router.get("/api/admin/unanswered")
def list_unanswered(status: str = "open", tenant=Depends(tenant_for_admin)):
    return answers.list_unanswered(tenant, status)


@router.post("/api/admin/unanswered/dismiss")
def dismiss_many(body: IdsIn, tenant=Depends(tenant_for_admin)):
    return {"dismissed": answers.set_status_many(tenant, body.ids, "dismissed")}


@router.get("/api/admin/price-gaps")
def price_gaps(tenant=Depends(tenant_for_admin)):
    return answers.price_gaps(tenant)


@router.post("/api/admin/price-gaps/resolve")
def resolve_price_gaps(body: IdsIn, tenant=Depends(tenant_for_admin)):
    """The owner added a price for these (or said they never will): they leave the list."""
    return {"resolved": answers.set_status_many(tenant, body.ids, "answered", fact_topic="price")}


@router.post("/api/admin/unanswered/{item_id}/reopen")
def reopen_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    return answers.set_status(tenant, item_id, "open")


@router.post("/api/admin/unanswered/{item_id}/answer")
def answer_unanswered(item_id: str, body: OwnerAnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    return answers.answer_unanswered(tenant, item_id, body.answer, body.questions, _draft_only(request))


@router.post("/api/admin/unanswered/{item_id}/dismiss")
def dismiss_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    return answers.set_status(tenant, item_id, "dismissed")


# ---------- inbox and security: request models ----------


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


@router.get("/api/admin/leads")
def list_leads(date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = Query(500, ge=1, le=5000), offset: int = Query(0, ge=0),
               tenant=Depends(tenant_for_admin)):
    return inbox.list_leads(tenant, date_from=date_from, date_to=date_to, tz=tz, limit=limit, offset=offset)


@router.patch("/api/admin/leads/{lead_id}")
def update_lead(lead_id: str, body: LeadPatch, request: Request, tenant=Depends(tenant_for_admin)):
    """Move a lead along the pipeline and/or add a note (kept with who-said-when, newest last)."""
    return inbox.update_lead(tenant, lead_id, body.status, body.note, getattr(request.state, "role", "owner"),
                             getattr(request.state, "user_id", None))


@router.get("/api/admin/conversations")
def list_conversations(tenant=Depends(tenant_for_admin)):
    return inbox.list_conversations(tenant)


@router.get("/api/admin/conversations/{conversation_id}")
def get_conversation(conversation_id: str, tenant=Depends(tenant_for_admin)):
    return inbox.get_conversation(tenant, conversation_id)


@router.post("/api/admin/conversations/{conversation_id}/delete")
def delete_conversation(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    """A customer's deletion request: the conversation and everything kept from it (app/services/inbox.py). Manager or owner."""
    return inbox.delete_conversation(tenant, conversation_id, getattr(request.state, "user_id", None))


@router.get("/api/admin/calls")
def list_calls(date_from: str | None = None, date_to: str | None = None, tz: str | None = None,
               limit: int = Query(200, ge=1, le=2000), offset: int = Query(0, ge=0),
               tenant=Depends(tenant_for_admin)):
    return inbox.list_calls(tenant, date_from=date_from, date_to=date_to, tz=tz, limit=limit, offset=offset)


@router.get("/api/admin/outbox")
def list_outbox(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                tenant=Depends(tenant_for_admin)):
    return inbox.list_outbox(tenant, page=page, page_size=page_size)


# ---------- security ----------

@router.get("/api/admin/security")
def get_security(tenant=Depends(tenant_for_admin)):
    return site_security.view(tenant)


@router.put("/api/admin/security")
def put_security(body: SecurityIn, tenant=Depends(tenant_for_admin)):
    return site_security.update(tenant, body.model_dump(exclude_none=True))


@router.post("/api/admin/keys/rotate-admin")
def rotate_admin_key(tenant=Depends(tenant_for_admin)):
    """New dashboard key; the old one stops working immediately (e.g. after a staff member leaves)."""
    return site_security.rotate_admin_key(tenant)


@router.post("/api/admin/keys/rotate-session")
def rotate_session(tenant=Depends(tenant_for_admin)):
    """End every visitor session for this business only (e.g. tokens are being replayed by a bot)."""
    return site_security.rotate_session(tenant)


@router.post("/api/admin/keys/rotate-public")
def rotate_public_key(tenant=Depends(tenant_for_admin)):
    """New widget key, if a copied snippet is being abused. The website's snippet must be updated."""
    return site_security.rotate_public_key(tenant)


# ---------- forwarding ----------

@router.get("/api/admin/forwarding")
def get_forwarding(tenant=Depends(tenant_for_admin)):
    from .. import transfers
    why = transfers.why_not(tenant)     # app/transfers.py: off for this plan, or paused for everyone
    return {"forwarding": out(tenant.get("forwarding") or default_forwarding() or {}),
            "default": out(default_forwarding()),
            "transfers": {"allowed": why is None, "reason": "plan" if why and "plan" in why else "paused" if why else None}}


@router.put("/api/admin/forwarding")
def put_forwarding(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"forwarding": body}})
    return {"forwarding": body}


# ---------- publish ----------

@router.post("/api/admin/publish")
def publish(body: PublishIn | None = None, tenant=Depends(tenant_for_admin)):
    return publishing.publish(tenant, bool(body and body.force))


@router.get("/api/admin/versions")
def versions(tenant=Depends(tenant_for_admin)):
    return publishing.versions(tenant)


# ---------- install ----------

@router.get("/api/admin/install")
def install(tenant=Depends(tenant_for_admin)):
    snippet = (f'<script src="{config.WIDGET_URL}/widget.js" '
               f'data-agent="{tenant["public_key"]}" async></script>')
    if not tenant.get("verify_token"):     # businesses made without one (the demo): give them one now, once
        tenant["verify_token"] = new_verify_token()
        db.tenants.update_one({"_id": tenant["_id"], "verify_token": {"$exists": False}}, {"$set": {"verify_token": tenant["verify_token"]}})
        tenant["verify_token"] = db.tenants.find_one({"_id": tenant["_id"]}, {"verify_token": 1})["verify_token"]
    meta = f'<meta name="voice-agent-verify" content="{tenant["verify_token"]}">'
    return {"snippet": snippet, "meta_tag": meta, "public_key": tenant["public_key"],
            "install": out(tenant.get("install")), "verified": bool(tenant.get("verified")),
            "verified_at": out(tenant.get("verified_at")),      # when the tag was last found (verified before: none)
            "domains": tenant.get("domains", []), "website": tenant.get("website"),
            "demo_url": f"{config.PUBLIC_URL}/demo/?key={tenant['public_key']}"}


@router.get("/api/admin/coverage")
def get_coverage(tenant=Depends(tenant_for_admin)):
    """Which questions each layer of a call can answer, and the ones it can't yet (app/brain/coverage.py)."""
    from ..brain import coverage
    return out(coverage.latest(tenant["_id"]))


@router.post("/api/admin/coverage")
def run_coverage(tenant=Depends(tenant_for_admin)):
    """Check again now (after answering some of the missing ones). A few seconds; limited, as it runs every question."""
    from ..brain import coverage
    if not security.limiter.allow(f"coverage:{tenant['_id']}", 1, burst=2):
        raise HTTPException(429, "That was checked a moment ago. Try again in a minute.")
    coverage.run(tenant)
    return out(coverage.latest(tenant["_id"]))


@router.post("/api/admin/verify")
def verify(tenant=Depends(tenant_for_admin)):
    """Look for the tag on the home page now: to verify, or to check it's still there later (a move or a rebuild of
    the website can drop it). Found: verified; gone: not any more; home page not opening: nothing changes."""
    mod = try_import("app.ingest.verify")
    if not mod or not hasattr(mod, "check"):
        return {"verified": bool(tenant.get("verified")), "message": "Domain check isn't available yet."}
    if not security.limiter.allow(f"verify:{tenant['_id']}", 2, burst=6):    # each check fetches their website
        raise HTTPException(429, "That's a lot of checks. Try again in a minute.")
    was = bool(tenant.get("verified"))
    result, why = mod.check(tenant)
    mod.record(tenant, result)
    msg = {"found": None,
           "missing": ("We couldn't find the tag on your home page any more, so your website isn't verified now. Add it "
                       "back inside <head>, then press “Check now”." if was else "We couldn't find the meta tag on your home page yet."),
           "unreachable": f"We couldn't open your home page ({why}). Nothing has changed: try again in a few minutes.",
           "no_website": "Add your website's address in Settings first."}[result]
    now = db.tenants.find_one({"_id": tenant["_id"]}, {"verified": 1, "verified_at": 1}) or {}
    return {"verified": bool(now.get("verified")), "verified_at": out(now.get("verified_at")), "result": result,
            "was_verified": was, "message": msg}


# ---------- caller questions (app/questions.py) ----------


@router.get("/api/admin/identity")
def get_identity(tenant=Depends(tenant_for_admin)):
    from .. import identity
    return identity.business_view(tenant)


@router.put("/api/admin/identity")
def put_identity(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    from .. import identity
    with invalid_input():
        return identity.save_values(tenant, body.get("values"))


@router.get("/api/admin/business-facts")
def get_business_facts(tenant=Depends(tenant_for_admin)):
    from .. import business_facts
    return business_facts.business_view(tenant)


@router.put("/api/admin/business-facts")
def put_business_facts(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    from .. import business_facts
    vals = body.get("values")
    if not isinstance(vals, dict) or len(vals) > 100:
        raise HTTPException(422, "Send your answers as a list of topics and values")
    with invalid_input():
        return business_facts.save_values(tenant, vals)


@router.get("/api/admin/questions")
def get_questions(tenant=Depends(tenant_for_admin)):
    from .. import questions
    return questions.caller_view(tenant)


@router.put("/api/admin/questions")
def put_questions(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    from .. import questions
    with invalid_input():
        return questions.save_tenant(tenant, body.get("caller"), body.get("custom"))
