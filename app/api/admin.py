"""Owner dashboard API. Every route except tenant creation needs `Authorization: Bearer <admin_token>`.

Modules written alongside this one (ingest, brain, voice) are imported inside the functions that
use them, so the dashboard keeps working while one of them is missing or broken.
"""
import copy
import re
import logging
import secrets
from datetime import datetime, timedelta
from typing import Any, Literal, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field as PField

from .. import config, db, security
from ..auth import tenant_for_admin
from ..industry.fields import PROFILE_FIELDS, SERVICES, field_text

router = APIRouter()
log = logging.getLogger(__name__)

VOICES = {"uk": "bf_emma", "us": "af_heart"}
HIDDEN_KEYS = {"admin_token", "admin_token_hash", "vectors", "vector", "feed_token", "session_secret"}


# ---------- helpers ----------

def out(doc):
    """Make a Mongo doc JSON-safe: ISO datetimes, no secrets or vectors."""
    if isinstance(doc, dict):
        return {k: out(v) for k, v in doc.items() if k not in HIDDEN_KEYS}
    if isinstance(doc, list):
        return [out(v) for v in doc]
    if isinstance(doc, datetime):
        return doc.isoformat()
    return doc


def normalise_website(raw):
    """'Example.co.uk/about' -> ('https://example.co.uk', 'example.co.uk')."""
    raw = (raw or "").strip()
    if not raw:
        raise HTTPException(422, "Please enter your website address")
    if "://" not in raw:
        local = raw.split("/")[0].split(":")[0].lower() in ("localhost", "127.0.0.1")
        raw = ("http://" if local else "https://") + raw
    u = urlparse(raw)
    host = (u.hostname or "").lower().rstrip(".")
    if u.scheme not in ("http", "https") or not host or ("." not in host and host != "localhost"):
        raise HTTPException(422, "That doesn't look like a website address")
    netloc = host + (f":{u.port}" if u.port else "")
    return f"{u.scheme}://{netloc}", host


def domains_for(host):
    bare = host.removeprefix("www.")
    if bare == "localhost" or bare.replace(".", "").isdigit():
        return [bare]
    return [bare, "www." + bare]


def name_from_host(host):
    stem = host.removeprefix("www.").split(".")[0]
    return stem.replace("-", " ").title()


def _try_import(path):
    """Import a sibling module that may not exist yet; None if missing."""
    import importlib
    try:
        return importlib.import_module(path)
    except ImportError:
        return None


def start_job(tenant_id, fn_name, fresh=False):
    """Start a crawl/recrawl. -> (job_id, message)."""
    pipeline = _try_import("app.ingest.pipeline")
    fn = getattr(pipeline, fn_name, None) if pipeline else None
    if not fn:
        return None, "Website reading isn't available yet. You can fill in the profile by hand."
    if fn_name in ("start_crawl", "recrawl"):
        return fn(tenant_id, fresh=fresh), None
    return fn(tenant_id), None


def refresh_bank(tenant_id):
    """Rebuild pack answers from the profile and drop the live caches. -> rebuilt count or None."""
    bank = _try_import("app.brain.bank")
    if not bank:
        return None
    try:
        return bank.rebuild_bank(tenant_id) if hasattr(bank, "rebuild_bank") else None
    except Exception:
        log.exception("Answer Bank rebuild failed for %s", tenant_id)  # the profile edit is saved anyway
        return None
    finally:
        invalidate(tenant_id)


def invalidate(tenant_id):
    bank = _try_import("app.brain.bank")
    if bank and hasattr(bank, "invalidate"):
        bank.invalidate(tenant_id)


def embed_questions(questions):
    from ..embed import embed
    return embed(questions).tolist()


def clean_questions(questions):
    seen, result = set(), []
    for q in questions or []:
        q = (q or "").strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            result.append(q)
    return result


def default_forwarding():
    pack = _try_import("app.industry.roofing_guttering")
    return copy.deepcopy(getattr(pack, "FORWARDING_DEFAULT", None)) if pack else None


def owned(coll, item_id, tenant):
    doc = coll.find_one({"_id": item_id, "tenant_id": tenant["_id"]})
    if not doc:
        raise HTTPException(404, "Not found")
    return doc


# ---------- request models ----------

class TenantIn(BaseModel):
    website: str | None = None          # optional: they can add it later in Settings, and it's read then
    name: str | None = None
    region: Literal["uk", "us"] = "uk"
    email: str | None = PField(None, max_length=200)      # optional: the owner's login (else the sk_ key only)
    password: str | None = PField(None, max_length=200)
    owner_name: str | None = PField(None, max_length=80)
    ref: str | None = PField(None, max_length=40)          # referral code from a ?ref= link


class StrictMode(BaseModel):
    chat: bool
    voice: bool


class SettingsIn(BaseModel):
    website: str | None = None
    name: str | None = None
    region: Literal["uk", "us"] | None = None
    voice: str | None = None
    strict_mode: StrictMode | None = None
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


class OwnerAnswerIn(BaseModel):
    answer: str = PField(min_length=1)
    questions: list[str] | None = None   # extra paraphrases besides the visitor's question


class PublishIn(BaseModel):
    force: bool = False   # publish even if the eval score dropped


# ---------- tenant ----------

@router.post("/api/tenants")
def create_tenant(body: TenantIn, request: Request, background_tasks: BackgroundTasks, x_bootstrap_token: str = Header(default="")):
    # each sign-up starts a crawl, so it's limited even with a valid setup code
    if not security.limiter.allow(f"signup:{security.client_ip(request)}", 5 / 60, burst=5):
        raise HTTPException(429, "Too many sign-ups from this address. Try again later.")
    need_code = bool(config.ADMIN_BOOTSTRAP_TOKEN) or not config.PUBLIC_SIGNUP
    if need_code and not (config.ADMIN_BOOTSTRAP_TOKEN and secrets.compare_digest(
            x_bootstrap_token, config.ADMIN_BOOTSTRAP_TOKEN)):
        raise HTTPException(401, "Invalid bootstrap token")
    if (body.website or "").strip():
        website, host = normalise_website(body.website)
    else:
        website, host = None, None
        if not (body.name or "").strip():
            raise HTTPException(422, "Add your business name, or your website so we can read it for you")
    admin_token, admin_hash = security.new_admin_token()
    tenant = {
        "_id": db.new_id("t"),
        "name": (body.name or "").strip() or None,   # None lets the crawl fill in the real name
        "website": website,
        "domains": domains_for(host) if host else [],
        "region": body.region,
        "vertical": "roofing_guttering",
        "public_key": "pk_" + secrets.token_urlsafe(18),
        "admin_token_hash": admin_hash,   # the key itself is shown once and never stored
        "strict_mode": {"chat": False, "voice": True},
        "voice": VOICES[body.region],
        "verified": False,
        "verify_token": "va-verify-" + secrets.token_urlsafe(12),
        "install": None,
        "forwarding": default_forwarding(),
        "kb_version": 0,
        "created_at": db.now(),
    }
    from .. import accounts
    owner = None
    if body.email or body.password:   # check before creating anything, so a bad email doesn't leave a half sign-up
        email = accounts.normal_email(body.email)
        accounts.check_new_password(body.password or "")
        if accounts.users.find_one({"email": email}):
            raise HTTPException(409, "There's already an account with that email. Log in, then add a business.")
    if body.ref:
        tenant["referred_by_code"] = body.ref.strip().upper()[:40]
    db.tenants.insert_one(tenant)
    session = None
    if body.email:
        owner = accounts.create_user(body.email, body.password, name=body.owner_name or "")
        accounts.users.update_one({"_id": owner["_id"]}, {"$set": {"email_verified": False}})   # confirmed with an emailed code
        accounts.add_member(tenant["_id"], owner["_id"], "owner")
        session = accounts.new_session(owner["_id"], tenant["_id"])
        # Send verification email out of the request lifecycle
        accounts.send_email_code(owner, tenant["_id"], background_tasks=background_tasks)
    billing = _try_import("app.billing.hooks")
    if billing and hasattr(billing, "on_tenant_created"):
        try:
            billing.on_tenant_created(tenant)   # trial plan, referral attribution
        except Exception:
            log.exception("billing hook failed for %s", tenant["_id"])
    if website:
        job_id, message = start_job(tenant["_id"], "start_crawl")
    else:
        job_id, message = None, "Add your website in Settings whenever you're ready and we'll read it."
    return {"tenant_id": tenant["_id"], "admin_token": admin_token, "session": session,
            "public_key": tenant["public_key"], "job_id": job_id, "message": message}


@router.get("/api/admin/me")
def me(request: Request, tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    counts = {f"answers_{s}": db.answer_bank.count_documents({"tenant_id": tid, "status": s})
              for s in ("suggested", "approved", "hidden")}
    counts.update(
        pages=db.pages.count_documents({"tenant_id": tid}),
        unanswered_open=db.unanswered.count_documents({"tenant_id": tid, "status": "open"}),
        leads=db.leads.count_documents({"tenant_id": tid}),
        leads_new=db.leads.count_documents({"tenant_id": tid, "status": {"$in": [None, "new"]}}),
        conversations=db.conversations.count_documents({"tenant_id": tid}),
        review=len((db.profiles.find_one({"_id": tid}, {"review": 1}) or {}).get("review") or [])
        + len(_questions().knowledge_status(tenant)["missing"]),   # plus required facts not filled in yet
        handover_waiting=db.handovers.count_documents({"tenant_id": tid, "status": "waiting"}),
    )
    host = urlparse(tenant.get("website") or "").hostname or ""
    from .. import accounts
    user = accounts.users.find_one({"_id": request.state.user_id}) if request.state.user_id else None
    return {**out(tenant), "display_name": tenant.get("name") or name_from_host(host),
            "counts": counts, "voices": VOICES, "role": request.state.role,
            "user": accounts.public_user(user) if user else None,
            "orgs": accounts.orgs_for(user["_id"]) if user else [],
            "has_login": bool(accounts.memberships.find_one({"tenant_id": tenant["_id"], "role": "owner"})),
            "billing_status": _billing_status(tenant), "unpublished_changes": unpublished_changes(tenant),
            "impersonated_by": _impersonator(request)}


def _impersonator(request):
    """The platform admin's email when they're viewing this dashboard as the business, else None."""
    admin_id = getattr(request.state, "impersonated_by", None)
    if not admin_id:
        return None
    from .. import accounts
    a = accounts.users.find_one({"_id": admin_id}, {"email": 1})
    return a and a["email"]


def unpublished_changes(tenant):
    """Has the profile or the Answer Bank changed since the last publish? (always True before the first one)"""
    tid = tenant["_id"]
    last = db.kb_versions.find_one({"tenant_id": tid}, {"published_at": 1}, sort=[("number", -1)])
    if not tenant.get("kb_version") or not last:
        return True
    since = {"$gt": last["published_at"]}
    return bool(db.profiles.find_one({"_id": tid, "updated_at": since}, {"_id": 1})
                or db.answer_bank.find_one({"tenant_id": tid, "updated_at": since}, {"_id": 1}))


def _billing_status(tenant):
    ent = _try_import("app.billing.entitlements")
    try:
        return ent.status_of(tenant) if ent else None
    except Exception:
        return None


@router.patch("/api/admin/settings")
def update_settings(body: SettingsIn, tenant=Depends(tenant_for_admin)):
    changes = body.model_dump(exclude_none=True)
    if "name" in changes:
        changes["name"] = changes["name"].strip() or tenant.get("name")
    if "domains" in changes:
        hosts = {normalise_website(d)[1] for d in changes["domains"] if d.strip()}
        changes["domains"] = sorted({d for h in hosts for d in domains_for(h)})
    new_site = None
    if "website" in changes:
        website, host = normalise_website(changes["website"])
        if website != tenant.get("website"):
            new_site = website
            changes["website"] = website
            changes["domains"] = sorted(set(changes.get("domains") or tenant.get("domains") or []) | set(domains_for(host)))
            changes["verified"] = False
        else:
            del changes["website"]
    if changes:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": changes})
    result = out(db.tenants.find_one({"_id": tenant["_id"]}))
    if new_site:
        pipeline = _try_import("app.ingest.pipeline")
        if pipeline:
            pipeline.cancel_crawls(tenant["_id"])  # so a crawl of the old address can't write after the reset
        reset_crawled(tenant["_id"])
        result["job_id"], result["message"] = start_job(tenant["_id"], "start_crawl")
    return result


def reset_crawled(tenant_id):
    """A new website: drop the old site's pages, passages and crawled facts. Owner edits, owner
    answers, leads and conversations stay."""
    db.pages.delete_many({"tenant_id": tenant_id})
    db.chunks.delete_many({"tenant_id": tenant_id, "origin": "crawl"})
    profile = db.profiles.find_one({"_id": tenant_id}) or {}
    kept = {k: f for k, f in (profile.get("fields") or {}).items() if f.get("origin") == "owner_edit" or f.get("pinned")}
    db.profiles.update_one({"_id": tenant_id}, {"$set": {"fields": kept, "review": [], "updated_at": db.now()}},
                           upsert=True)


# ---------- jobs ----------

@router.get("/api/admin/jobs")
def jobs(tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    items = list(db.jobs.find({"tenant_id": tid}).sort("started_at", -1).limit(20))
    counts = {
        "pages": db.pages.count_documents({"tenant_id": tid}),
        "chunks": db.chunks.count_documents({"tenant_id": tid}),
        "facts": len((db.profiles.find_one({"_id": tid}, {"fields": 1}) or {}).get("fields") or {}),
        "answers": db.answer_bank.count_documents({"tenant_id": tid}),
    }
    pipeline = _try_import("app.ingest.pipeline")
    resume_stage, _ = pipeline.find_resume_target(tid) if pipeline and hasattr(pipeline, "find_resume_target") else (None, None)
    return {
        "jobs": out(items),
        "counts": counts,
        "can_resume": bool(resume_stage),
        "resume_stage": resume_stage,
    }


# ---------- overview ----------

def _per_day(coll, tid, field, since, extra=None):
    """{"2026-11-14": n, ...} for docs whose `field` is on or after `since` (UTC days)."""
    rows = coll.aggregate([
        {"$match": {"tenant_id": tid, field: {"$gte": since}, **(extra or {})}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": f"${field}"}}, "n": {"$sum": 1}}}])
    return {r["_id"]: r["n"] for r in rows}


def _mmss(secs):
    secs = int(secs)
    return f"{secs} s" if secs < 60 else f"{secs // 60} min {secs % 60:02d} s"


@router.get("/api/admin/overview")
def overview(days: int = 7, tenant=Depends(tenant_for_admin)):
    """Dashboard home: KPIs for the period (with the period before, for trends), a daily series,
    the setup checklist, the latest website read and recent activity. Small aggregations only."""
    days = 30 if days >= 30 else 7
    tid = tenant["_id"]
    today = db.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=days - 1)
    prev = start - timedelta(days=days)

    series_src = {
        "conversations": _per_day(db.conversations, tid, "created_at", prev),
        "leads": _per_day(db.leads, tid, "created_at", prev),
        "calls": _per_day(db.calls, tid, "started_at", prev),
        "bookings": _per_day(db.bookings, tid, "created_at", prev, {"status": "confirmed"}),
        "emergencies": _per_day(db.leads, tid, "created_at", prev, {"urgency": "emergency"}),
    }
    keys = [(prev + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days * 2)]
    kpis = {}
    for name, per in series_src.items():
        vals = [per.get(k, 0) for k in keys]
        kpis[name] = {"value": sum(vals[days:]), "previous": sum(vals[:days])}
    series = [{"day": k, **{n: series_src[n].get(k, 0) for n in ("conversations", "leads", "calls")}}
              for k in keys[days:]]

    # how often the assistant answered rather than handing over ("fallback")
    paths = {r["_id"]: r["n"] for r in db.conversations.aggregate([
        {"$match": {"tenant_id": tid, "updated_at": {"$gte": start}}},
        {"$unwind": "$messages"},
        {"$match": {"messages.role": "agent", "messages.at": {"$gte": start}}},
        {"$group": {"_id": "$messages.path", "n": {"$sum": 1}}}])}
    replies = sum(paths.values())
    kpis["answer_rate"] = {"value": round(100 * (replies - paths.get("fallback", 0)) / replies) if replies else None,
                           "replies": replies}
    secs = sum(int(c.get("duration_s") or 0) for c in db.calls.find(
        {"tenant_id": tid, "started_at": {"$gte": start}}, {"duration_s": 1}))
    kpis["call_minutes"] = {"value": round(secs / 60)}

    counts = {f"answers_{s}": db.answer_bank.count_documents({"tenant_id": tid, "status": s})
              for s in ("suggested", "approved")}
    pages = db.pages.count_documents({"tenant_id": tid})
    review = len((db.profiles.find_one({"_id": tid}, {"review": 1}) or {}).get("review") or [])
    fields = (db.profiles.find_one({"_id": tid}, {"fields.on_call_phone": 1}) or {}).get("fields") or {}
    numbers = ((tenant.get("forwarding") or {}).get("numbers") or {})
    seen = db.conversations.find_one({"tenant_id": tid, "channel": {"$in": ["chat", "voice", "web_call"]}}, {"_id": 1})
    checklist = [
        {"key": "website", "label": "Read your website" if tenant.get("website") else "Add your website",
         "done": pages > 0, "href": "#/overview" if tenant.get("website") else "#/profile"},
        {"key": "profile", "label": "Check your business profile", "done": pages > 0 and review == 0, "href": "#/profile",
         "note": f"{review} to review" if review else None},
        {"key": "answers", "label": "Approve your answers", "href": "#/answers",
         "done": counts["answers_approved"] > 0 and counts["answers_suggested"] == 0,
         "note": f"{counts['answers_suggested']} waiting" if counts["answers_suggested"] else None},
        {"key": "publish", "label": "Publish your assistant", "done": bool(tenant.get("kb_version")), "href": "#/answers"},
        {"key": "install", "label": "Add it to your website", "done": bool(tenant.get("verified") or seen), "href": "#/install"},
        {"key": "forwarding", "label": "Set your on-call number", "href": "#/forwarding",
         "done": bool(numbers.get("on_call") or (fields.get("on_call_phone") or {}).get("value"))},
        {"key": "calendar", "label": "Turn on online booking", "done": bool((tenant.get("calendar") or {}).get("enabled")),
         "href": "#/calendar"},
    ]

    activity = []
    for l in db.leads.find({"tenant_id": tid}).sort("created_at", -1).limit(6):
        activity.append({"kind": "lead", "at": l.get("created_at"), "title": (l.get("fields") or {}).get("name") or "New lead",
                         "text": l.get("summary"), "urgency": l.get("urgency"), "channel": l.get("channel"),
                         "href": "#/leads"})
    for c in db.calls.find({"tenant_id": tid}).sort("started_at", -1).limit(6):
        activity.append({"kind": "call", "at": c.get("started_at"), "title": "Call",
                         "text": _mmss(c.get("duration_s") or 0) if c.get("ended_at") else "In progress",
                         "live": c.get("ended_at") is None, "href": "#/calls"})
    for b in db.bookings.find({"tenant_id": tid, "status": "confirmed"}).sort("created_at", -1).limit(6):
        activity.append({"kind": "booking", "at": b.get("created_at"), "title": (b.get("customer") or {}).get("name") or "Booking",
                         "text": b.get("title"), "start": b.get("start"), "href": "#/calendar"})
    activity = sorted((a for a in activity if a["at"]), key=lambda a: a["at"], reverse=True)[:8]

    job = db.jobs.find_one({"tenant_id": tid, "kind": "crawl"}, sort=[("started_at", -1)])
    top_unanswered = list(db.unanswered.find({"tenant_id": tid, "status": "open"}, {"question": 1, "count": 1, "last_at": 1})
                          .sort([("count", -1), ("last_at", -1)]).limit(4))
    return out({"days": days, "kpis": kpis, "series": series, "checklist": checklist, "activity": activity,
                "crawl": job and {"status": job.get("status"), "message": job.get("message"),
                                  "started_at": job.get("started_at"), "finished_at": job.get("finished_at"),
                                  "progress": job.get("progress")},
                "knowledge": {"pages": pages, "chunks": db.chunks.count_documents({"tenant_id": tid}),
                              "answers": counts["answers_approved"], "kb_version": tenant.get("kb_version") or 0},
                "unanswered": top_unanswered})


@router.post("/api/admin/crawl")
def crawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    job_id, message = start_job(tenant["_id"], "start_crawl", fresh=fresh)
    return {"job_id": job_id, "message": message}


@router.post("/api/admin/recrawl")
def recrawl(fresh: bool = False, tenant=Depends(tenant_for_admin)):
    job_id, message = start_job(tenant["_id"], "recrawl", fresh=fresh)
    return {"job_id": job_id, "message": message}


# ---------- profile ----------

import contextvars
_REGION = contextvars.ContextVar("region", default="uk")


def coerce(key, value):
    """Owner input -> stored value for the field's kind."""
    kind = PROFILE_FIELDS[key][1]
    if value is None or value == "":
        return None
    if kind == "text":
        return str(value).strip() or None
    if kind == "bool":
        if isinstance(value, str):
            return {"yes": True, "true": True, "no": False, "false": False}.get(value.strip().lower())
        return bool(value)
    if key == "outside_area_action":
        v = str(value).strip()
        if v not in ("take_details", "decline"):
            raise HTTPException(422, "Choose whether to take their details anyway or politely say no")
        return v
    if key in ("service_area", "areas_excluded"):      # tidy: split lists, drop "and surrounding areas", LS1-LS5 ...
        from ..industry.roofing_guttering import normalise_areas
        items = value if isinstance(value, list) else str(value).replace("\n", ",").split(",")
        return normalise_areas(items, _REGION.get() or "uk")[0] or None
    if kind == "list":
        if isinstance(value, str):
            value = value.replace("\n", ",").split(",")
        items = [str(v).strip() for v in value if str(v).strip()]
        if key == "services_offered":   # known keys, plus the owner's own (a known label typed in counts as that key)
            by_label = {lbl.lower(): k for k, (lbl, _c, _kw) in SERVICES.items()}
            seen, kept = set(), []
            for v in items:
                v = v if v in SERVICES else by_label.get(v.lower(), v[:60])
                if v.lower() not in seen and (v in SERVICES or len(kept) < 60):
                    seen.add(v.lower())
                    kept.append(v)
            items = kept
        return items or None
    if kind == "map":
        if not isinstance(value, dict):
            raise HTTPException(422, f"{key} must be an object")
        items = {str(k): str(v).strip() for k, v in value.items() if v and str(v).strip()}
        return items or None
    return value


def owner_field(value, source_url=None):
    return {"value": value, "origin": "owner_edit", "pinned": True, "source_url": source_url,
            "confidence": 1.0, "updated_at": db.now()}


def schema(region="uk"):
    fields = [{"key": k, "label": field_text(k, region)[0], "kind": kind, "sensitive": sens, "help": field_text(k, region)[1]}
              for k, (_lbl, kind, sens, _hlp) in PROFILE_FIELDS.items()]
    services = [{"key": k, "label": lbl, "category": cat} for k, (lbl, cat, _kw) in SERVICES.items()]
    return {"fields": fields, "services": services}


@router.get("/api/admin/profile")
def get_profile(tenant=Depends(tenant_for_admin)):
    doc = db.profiles.find_one({"_id": tenant["_id"]}) or {}
    from .. import questions
    values = {k: (v or {}).get("value") for k, v in (doc.get("fields") or {}).items()}
    return {"fields": out(doc.get("fields") or {}), "review": out(doc.get("review") or []),
            "updated_at": out(doc.get("updated_at")), "region": tenant.get("region") or "uk",
            "schema": schema(tenant.get("region") or "uk"),
            "knowledge": questions.knowledge_status(tenant, values)}   # mandatory facts and which are missing


@router.patch("/api/admin/profile")
def patch_profile(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    unknown = [k for k in body if k not in PROFILE_FIELDS]
    if unknown:
        raise HTTPException(422, f"Unknown fields: {', '.join(unknown)}")
    doc = db.profiles.find_one({"_id": tenant["_id"]}) or {}
    fields = doc.get("fields") or {}
    updates = {}
    _REGION.set(tenant.get("region") or "uk")
    notes = []
    from ..industry.roofing_guttering import normalise_areas
    for key in ("service_area", "areas_excluded"):
        if body.get(key):
            items = body[key] if isinstance(body[key], list) else str(body[key]).replace("\n", ",").split(",")
            notes += normalise_areas(items, tenant.get("region") or "uk")[1]
    for key, value in body.items():
        old = fields.get(key) or {}
        updates[f"fields.{key}"] = owner_field(coerce(key, value), old.get("source_url"))
    db.profiles.update_one(
        {"_id": tenant["_id"]},
        {"$set": {**updates, "updated_at": db.now()},
         "$pull": {"review": {"key": {"$in": list(body)}}}},   # an edit settles any open review
        upsert=True)
    rebuilt = refresh_bank(tenant["_id"])
    return {**get_profile(tenant), "rebuilt": rebuilt, "notes": notes[:8]}


@router.post("/api/admin/profile/area-check")
def area_check(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    """'What will my assistant say if someone asks about X?' Uses the saved profile, saves nothing."""
    place = re.sub(r"\s+", " ", str(body.get("place") or "")).strip()[:80]
    if not place:
        raise HTTPException(422, "Type a town or postcode to check")
    from .. import geo
    from ..brain import respond as R
    from ..industry.roofing_guttering import radius_parts
    conv = {"_id": "area-check", "state": R._blank_state(), "messages": []}
    reply = R.respond(tenant, conv, f"Do you cover {place}?", "chat", dry_run=True)
    f = _profile_values(tenant)
    miles, unit, _b = radius_parts(f.get("service_radius"))
    g = geo.coverage(place, tenant.get("region") or "uk", f.get("service_area") or [], f.get("areas_excluded") or [],
                     f.get("base_location") or _b, miles, unit or "miles")
    why = None
    if g:
        p = g.get("place") or {}
        found = (f"{p['label']} is {geo.spoken(p.get('town'))}" if p.get("kind") == "postcode" else p.get("label") or g["what"])
        why = {"status": g["status"], "found": found, "how": g["how"], "miles": g.get("miles")}
    return {"place": place, "reply": reply.get("text"), "path": reply.get("path"), "why": why}


def _profile_values(tenant):
    doc = db.profiles.find_one({"_id": tenant["_id"]}, {"fields": 1}) or {}
    return {k: (v or {}).get("value") for k, v in (doc.get("fields") or {}).items()}


def _geo_base(tenant, base_text=None):
    """The base the dashboard is working with: what's being typed, else what's saved. -> (centre, place)."""
    from .. import geo
    if base_text is not None:
        text = base_text
    else:
        from ..industry.roofing_guttering import radius_parts
        f = _profile_values(tenant)
        text = f.get("base_location") or radius_parts(f.get("service_radius"))[2]
    return geo.base_of(text, tenant.get("region") or "uk") if text else (None, None)


@router.get("/api/admin/geo/search")
def geo_search(q: str = "", base: Optional[str] = None, tenant=Depends(tenant_for_admin)):
    """The place picker: towns, postcodes / ZIPs and counties anywhere, nearest to the base first."""
    from .. import geo
    if not geo.available():
        return {"available": False, "results": []}
    centre, bp = _geo_base(tenant, base)
    cc = (bp or {}).get("cc") or geo.REGION_CC.get(tenant.get("region") or "")
    return {"available": True, "results": [geo.option(o) for o in geo.search(q[:80], cc=cc, near=centre, limit=8)]}


@router.get("/api/admin/geo/nearby")
def geo_nearby(radius: float = 15, unit: str = "miles", base: Optional[str] = None, tenant=Depends(tenant_for_admin)):
    """Towns within the radius of the base, nearest first: the "fill from my radius" list."""
    from .. import geo
    if not geo.available():
        return {"available": False, "places": []}
    centre, bp = _geo_base(tenant, base)
    if not centre:
        raise HTTPException(422, "Choose your base first")
    r = max(1.0, min(float(radius), 200.0))
    places = geo.nearby(centre, geo.to_miles(r, unit), limit=150)
    return {"available": True, "base": geo.option(bp) if bp else None,
            "places": [geo.option(p) for p in places]}


@router.post("/api/admin/geo/audit")
def geo_audit(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    """How the assistant reads each area entry (as typed, before saving): one place, which one?, or not a place."""
    from .. import geo
    if not geo.available():
        return {"available": False}
    region = tenant.get("region") or "uk"
    base_text = body.get("base_location")
    centre, bp = _geo_base(tenant, base_text)
    lists = {k: [str(x) for x in (body.get(k) or [])][:300] for k in ("service_area", "areas_excluded")}
    return {"available": True, "base": geo.option(bp) if bp else None,
            **{k: geo.audit(v, region, (bp or {}).get("label") if bp else None) for k, v in lists.items()}}


@router.post("/api/admin/profile/review/{key}")
def resolve_review(key: str, body: ReviewIn, tenant=Depends(tenant_for_admin)):
    doc = db.profiles.find_one({"_id": tenant["_id"]}) or {}
    item = next((r for r in doc.get("review") or [] if r.get("key") == key), None)
    if not item:
        raise HTTPException(404, "No review item for that field")
    current = (doc.get("fields") or {}).get(key) or {}
    if body.keep == "crawled":
        field = owner_field(item.get("crawled_value"), item.get("source_url"))
    else:
        field = owner_field(current.get("value", item.get("current_value")), current.get("source_url"))
    db.profiles.update_one({"_id": tenant["_id"]},
                           {"$set": {f"fields.{key}": field, "updated_at": db.now()},
                            "$pull": {"review": {"key": key}}})
    rebuilt = refresh_bank(tenant["_id"])
    return {**get_profile(tenant), "rebuilt": rebuilt}


# ---------- answer bank ----------

@router.get("/api/admin/answers")
def list_answers(status: str | None = None, tenant=Depends(tenant_for_admin)):
    query = {"tenant_id": tenant["_id"]}
    if status:
        query["status"] = status
    items = db.answer_bank.find(query, {"vectors": 0}).sort([("source", 1), ("updated_at", -1)])
    return {"answers": out(list(items))}


def insert_answer(tenant_id, questions, answer, status="approved", intent=None):
    """Create an owner-written Answer Bank entry. -> doc."""
    questions = clean_questions(questions)
    if not questions:
        raise HTTPException(422, "Add at least one question")
    doc = {"_id": db.new_id("ab"), "tenant_id": tenant_id, "questions": questions,
           "vectors": embed_questions(questions), "answer": answer.strip(), "template_key": None,
           "source": "owner", "source_ids": [], "status": status, "intent": intent,
           "audio": {}, "hits": 0, "updated_at": db.now()}
    db.answer_bank.insert_one(doc)
    invalidate(tenant_id)
    return doc


def _draft_only(request):
    """Reps can write answers, but what the assistant says to customers is approved by a manager or the owner."""
    return getattr(request.state, "role", "owner") == "rep"


@router.post("/api/admin/answers")
def create_answer(body: AnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    status = "suggested" if _draft_only(request) and body.status == "approved" else body.status
    return out(insert_answer(tenant["_id"], body.questions, body.answer, status, body.intent))


@router.patch("/api/admin/answers/{answer_id}")
def update_answer(answer_id: str, body: AnswerPatch, tenant=Depends(tenant_for_admin)):
    doc = owned(db.answer_bank, answer_id, tenant)
    changes = body.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is None:
        changes.pop("status")
    if "status" in changes:
        changes["hidden_reason"] = None   # an owner decision overrides the bank's automatic hiding
    if changes.get("answer") is not None:
        text = changes["answer"].strip()
        if not text:
            raise HTTPException(422, "The answer can't be empty")
        changes["answer"] = text
        if text != doc["answer"]:
            # owner wording wins over the pack template; old recordings no longer match
            changes.update(source="owner", audio={})
    else:
        changes.pop("answer", None)
    if changes.get("questions") is not None:
        questions = clean_questions(changes["questions"])
        if not questions:
            raise HTTPException(422, "Add at least one question")
        changes["questions"] = questions
        if questions != doc["questions"]:
            changes["vectors"] = embed_questions(questions)
    else:
        changes.pop("questions", None)
    changes["updated_at"] = db.now()
    db.answer_bank.update_one({"_id": answer_id}, {"$set": changes})
    invalidate(tenant["_id"])
    return out(db.answer_bank.find_one({"_id": answer_id}))


@router.delete("/api/admin/answers/{answer_id}")
def delete_answer(answer_id: str, tenant=Depends(tenant_for_admin)):
    doc = owned(db.answer_bank, answer_id, tenant)
    if doc.get("template_key"):
        # pack entries come back on rebuild, so tombstone them as hidden instead
        db.answer_bank.update_one({"_id": answer_id},
                                  {"$set": {"status": "hidden", "updated_at": db.now()}})
        result = {"ok": True, "hidden": True}
    else:
        db.answer_bank.delete_one({"_id": answer_id})
        result = {"ok": True, "deleted": True}
    invalidate(tenant["_id"])
    return result


@router.post("/api/admin/answers/approve-pack")
def approve_pack(tenant=Depends(tenant_for_admin)):
    res = db.answer_bank.update_many(
        {"tenant_id": tenant["_id"], "source": "pack", "status": "suggested"},
        {"$set": {"status": "approved", "updated_at": db.now()}})
    invalidate(tenant["_id"])
    return {"approved": res.modified_count}


# ---------- unanswered ----------

@router.get("/api/admin/unanswered")
def list_unanswered(status: str = "open", tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    items = list(db.unanswered.find({"tenant_id": tid, "status": status}, {"vector": 0}).sort(
        [("count", -1), ("last_at", -1)]).limit(200))
    answers = {a["_id"]: a for a in db.answer_bank.find(
        {"tenant_id": tid, "_id": {"$in": [i["answer_id"] for i in items if i.get("answer_id")]}}, {"answer": 1})}
    for i in items:
        if i.get("answer_id") in answers:
            i["answer"] = answers[i["answer_id"]].get("answer")
    counts = {r["_id"]: r["n"] for r in db.unanswered.aggregate([
        {"$match": {"tenant_id": tid}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    return {"unanswered": out(items), "counts": counts}


class IdsIn(BaseModel):
    ids: list[str] = PField(min_length=1, max_length=200)


@router.post("/api/admin/unanswered/dismiss")
def dismiss_many(body: IdsIn, tenant=Depends(tenant_for_admin)):
    r = db.unanswered.update_many({"tenant_id": tenant["_id"], "_id": {"$in": body.ids}, "status": "open"},
                                  {"$set": {"status": "dismissed"}})
    return {"dismissed": r.modified_count}


@router.post("/api/admin/unanswered/{item_id}/reopen")
def reopen_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    owned(db.unanswered, item_id, tenant)
    db.unanswered.update_one({"_id": item_id}, {"$set": {"status": "open"}})
    return {"ok": True}


@router.post("/api/admin/unanswered/{item_id}/answer")
def answer_unanswered(item_id: str, body: OwnerAnswerIn, request: Request, tenant=Depends(tenant_for_admin)):
    item = owned(db.unanswered, item_id, tenant)
    questions = clean_questions([item["question"], *(body.questions or [])])
    bank = _try_import("app.brain.bank")
    if _draft_only(request):          # a rep's answer waits for a manager's approval before customers hear it
        answer_id = insert_answer(tenant["_id"], questions, body.answer, status="suggested")["_id"]
        db.unanswered.update_one({"_id": item_id}, {"$set": {"status": "answered", "answer_id": answer_id}})
        return {"ok": True, "answer_id": answer_id, "needs_approval": True}
    if bank and hasattr(bank, "add_owner_answer") and not body.questions:
        answer_id = bank.add_owner_answer(tenant["_id"], item["question"], body.answer.strip())
        invalidate(tenant["_id"])
    else:
        answer_id = insert_answer(tenant["_id"], questions, body.answer)["_id"]
    db.unanswered.update_one({"_id": item_id},
                             {"$set": {"status": "answered", "answer_id": answer_id}})
    return {"ok": True, "answer_id": answer_id}


@router.post("/api/admin/unanswered/{item_id}/dismiss")
def dismiss_unanswered(item_id: str, tenant=Depends(tenant_for_admin)):
    owned(db.unanswered, item_id, tenant)
    db.unanswered.update_one({"_id": item_id}, {"$set": {"status": "dismissed"}})
    return {"ok": True}


# ---------- inbox ----------

LEAD_STATUSES = ("new", "contacted", "quoted", "won", "lost")


class LeadPatch(BaseModel):
    status: Literal["new", "contacted", "quoted", "won", "lost"] | None = None
    note: str | None = PField(None, max_length=1000)


@router.get("/api/admin/leads")
def list_leads(tenant=Depends(tenant_for_admin)):
    items = list(db.leads.find({"tenant_id": tenant["_id"]}).sort("created_at", -1).limit(500))
    for l in items:
        l.setdefault("status", "new")
    return {"leads": out(items), "statuses": list(LEAD_STATUSES)}


@router.patch("/api/admin/leads/{lead_id}")
def update_lead(lead_id: str, body: LeadPatch, request: Request, tenant=Depends(tenant_for_admin)):
    """Move a lead along the pipeline and/or add a note (kept with who-said-when, newest last)."""
    owned(db.leads, lead_id, tenant)
    if body.status and getattr(request.state, "role", "owner") == "rep":
        raise HTTPException(403, "Ask a manager or the owner to change a lead's status.")
    change = {}
    if body.status:
        change["$set"] = {"status": body.status, "status_at": db.now()}
    if body.note and body.note.strip():
        change["$push"] = {"notes": {"text": body.note.strip(), "at": db.now(), "by": getattr(request.state, "user_id", None)}}
    if change:
        db.leads.update_one({"_id": lead_id}, change)
    lead = db.leads.find_one({"_id": lead_id})
    lead.setdefault("status", "new")
    return out(lead)


@router.get("/api/admin/conversations")
def list_conversations(tenant=Depends(tenant_for_admin)):
    items = db.conversations.find({"tenant_id": tenant["_id"]}).sort("updated_at", -1).limit(300)
    result = []
    for c in items:
        msgs = c.get("messages") or []
        first_user = next((m["text"] for m in msgs if m.get("role") == "user"), "")
        paths = {}
        for m in msgs:
            if m.get("role") != "user" and m.get("path"):
                paths[m["path"]] = paths.get(m["path"], 0) + 1
        last = msgs[-1] if msgs else {}
        result.append({"_id": c["_id"], "channel": c.get("channel"), "outcome": c.get("outcome"),
                       "lead_id": c.get("lead_id"), "messages": len(msgs), "preview": first_user[:140],
                       "last": {"role": last.get("role"), "text": (last.get("text") or "")[:140]},
                       "turns": sum(1 for m in msgs if m.get("role") == "user"), "paths": paths,
                       "name": ((c.get("state") or {}).get("lead") or {}).get("name"),
                       "privacy_request": (c.get("privacy_request") or {}).get("status") == "open",
                       "created_at": c.get("created_at"), "updated_at": c.get("updated_at")})
    return {"conversations": out(result)}


@router.get("/api/admin/conversations/{conversation_id}")
def get_conversation(conversation_id: str, tenant=Depends(tenant_for_admin)):
    return out(owned(db.conversations, conversation_id, tenant))


@router.post("/api/admin/conversations/{conversation_id}/delete")
def delete_conversation(conversation_id: str, request: Request, tenant=Depends(tenant_for_admin)):
    """A customer's deletion request (the assistant records one when asked, app/brain/respond.py forget_me): remove the
    conversation and everything kept from it: its leads, handovers, routing events and notification copies. A
    booking keeps its time slot (so it isn't double-booked) but loses the customer's details. Manager or owner."""
    conv = owned(db.conversations, conversation_id, tenant)
    tid = tenant["_id"]
    lead_ids = [d["_id"] for d in db.leads.find({"tenant_id": tid, "conversation_id": conversation_id}, {"_id": 1})]
    if conv.get("lead_id") and conv["lead_id"] not in lead_ids:
        lead_ids.append(conv["lead_id"])
    removed = {
        "leads": db.leads.delete_many({"tenant_id": tid, "_id": {"$in": lead_ids}}).deleted_count,
        "handovers": db.handovers.delete_many({"tenant_id": tid, "conversation_id": conversation_id}).deleted_count,
        "forward_events": db.forward_events.delete_many({"tenant_id": tid, "conversation_id": conversation_id}).deleted_count,
        "notifications": db.outbox.delete_many({"tenant_id": tid, "body": {"$regex": re.escape(conversation_id)}}).deleted_count,
    }
    db.bookings.update_many({"tenant_id": tid, "$or": [{"conversation_id": conversation_id}, {"lead_id": {"$in": lead_ids}}]},
                            {"$set": {"customer": {}, "lead_id": None, "conversation_id": None, "anonymised_at": db.now()}})
    db.unanswered.update_many({"tenant_id": tid, "conversation_ids": conversation_id}, {"$pull": {"conversation_ids": conversation_id}})
    db.conversations.delete_one({"_id": conversation_id, "tenant_id": tid})
    try:
        from ..voice import tts
        tts.delete_private(tid, conversation_id)       # spoken replies that read back their details
    except Exception:
        log.exception("couldn't delete private audio for %s", conversation_id)
    log.info("conversation %s deleted for %s by %s (%s)", conversation_id, tid, getattr(request.state, "user_id", None), removed)
    return {"ok": True, "deleted": conversation_id, "removed": removed}


# ---------- security ----------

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


def security_view(tenant):
    s = security.settings(tenant)
    used = security.usage_today(tenant["_id"])
    events = [{"kind": e["kind"], "detail": e["detail"], "count": e["count"], "last_at": e["last_at"],
               "day": e["day"]} for e in security.recent_events(tenant["_id"])]
    return out({"domains": tenant.get("domains") or [], **s, "dev_mode": config.DEV_MODE,
                "usage_today": {"messages": used["messages"], "call_minutes": round(used["call_seconds"] / 60, 1)},
                "events": events})


@router.get("/api/admin/security")
def get_security(tenant=Depends(tenant_for_admin)):
    return security_view(tenant)


@router.put("/api/admin/security")
def put_security(body: SecurityIn, tenant=Depends(tenant_for_admin)):
    changes = body.model_dump(exclude_none=True)
    update = {f"security.{k}": v for k, v in changes.items() if k != "domains"}
    if "domains" in changes:
        hosts = {normalise_website(d)[1] for d in changes["domains"] if d.strip()}
        if not hosts:
            raise HTTPException(422, "Keep at least one website, or the chat won't load anywhere")
        update["domains"] = sorted({d for h in hosts for d in domains_for(h)})
    if update:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update})
    return security_view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/keys/rotate-admin")
def rotate_admin_key(tenant=Depends(tenant_for_admin)):
    """New dashboard key; the old one stops working immediately (e.g. after a staff member leaves)."""
    token, token_hash = security.new_admin_token()
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"admin_token_hash": token_hash}})
    return {"admin_token": token}


@router.post("/api/admin/keys/rotate-session")
def rotate_session(tenant=Depends(tenant_for_admin)):
    """End every visitor session for this business only (e.g. tokens are being replayed by a bot)."""
    security.rotate_session_secret(tenant["_id"])
    return {"ok": True}


@router.post("/api/admin/keys/rotate-public")
def rotate_public_key(tenant=Depends(tenant_for_admin)):
    """New widget key, if a copied snippet is being abused. The website's snippet must be updated."""
    key = "pk_" + secrets.token_urlsafe(18)
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"public_key": key}})
    return {"public_key": key}


@router.get("/api/admin/calls")
def list_calls(tenant=Depends(tenant_for_admin)):
    """Call log: live browser calls (calls collection) plus their caller, outcome and transcript."""
    calls = list(db.db.calls.find({"tenant_id": tenant["_id"]}).sort("started_at", -1).limit(200))
    convs = {c["_id"]: c for c in db.conversations.find(
        {"_id": {"$in": [c["conversation_id"] for c in calls]}}, {"messages": 1, "lead_id": 1, "outcome": 1, "state": 1})}
    lead_ids = [c.get("lead_id") or (convs.get(c["conversation_id"]) or {}).get("lead_id") for c in calls]
    leads = {l["_id"]: l for l in db.leads.find({"_id": {"$in": [x for x in lead_ids if x]}})}
    result = []
    for c, lead_id in zip(calls, lead_ids):
        conv = convs.get(c["conversation_id"]) or {}
        msgs = (conv.get("messages") or [])[c.get("first_message_index") or 0:]
        lead = leads.get(lead_id) or {}
        fields = lead.get("fields") or (conv.get("state") or {}).get("lead") or {}
        ended = c.get("ended_at")
        duration = c.get("duration_s")
        if duration is None and c.get("started_at"):
            duration = int(((ended or db.now()) - c["started_at"]).total_seconds())
        result.append({
            "_id": c["_id"], "conversation_id": c["conversation_id"], "started_at": c.get("started_at"),
            "ended_at": ended, "live": ended is None, "duration_s": duration, "turns": c.get("turns"),
            "end_reason": c.get("end_reason"), "caller": fields.get("name"), "phone": fields.get("phone"),
            "outcome": "booked" if c.get("booking_id") else "forwarded" if c.get("forwarded")
            else "lead" if lead_id else conv.get("outcome"),
            "summary": lead.get("summary"), "urgency": lead.get("urgency"),
            "first_question": next((m["text"] for m in msgs if m.get("role") == "user"), ""),
            "transcript": [{"role": m.get("role"), "text": m.get("text"), "path": m.get("path"), "at": m.get("at")}
                           for m in msgs[:200]]})
    return {"calls": out(result)}


@router.get("/api/admin/outbox")
def list_outbox(tenant=Depends(tenant_for_admin)):
    items = db.outbox.find({"tenant_id": tenant["_id"]}).sort("at", -1).limit(100)
    return {"outbox": out(list(items))}


# ---------- forwarding ----------

@router.get("/api/admin/forwarding")
def get_forwarding(tenant=Depends(tenant_for_admin)):
    return {"forwarding": out(tenant.get("forwarding") or default_forwarding() or {}),
            "default": out(default_forwarding())}


@router.put("/api/admin/forwarding")
def put_forwarding(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"forwarding": body}})
    return {"forwarding": body}


# ---------- publish ----------

def score(ev):
    total = (ev or {}).get("total") or 0
    return (ev.get("passed", 0) / total) if total else None


def run_eval(tenant_id):
    """-> {"passed", "total", "failures"} | {"skipped": True} | {"error": str}."""
    evals = _try_import("app.brain.evals")
    if not evals or not hasattr(evals, "run_eval"):
        return {"skipped": True}
    try:
        return evals.run_eval(tenant_id) or {"skipped": True}
    except Exception as e:
        log.exception("Eval failed for %s", tenant_id)
        return {"error": str(e)}


@router.post("/api/admin/publish")
def publish(body: PublishIn | None = None, tenant=Depends(tenant_for_admin)):
    tid = tenant["_id"]
    from .. import questions
    from .. import identity
    missing = questions.knowledge_status(tenant)["missing"]
    if missing:   # never overridable: these are the facts the assistant would otherwise have to guess
        return {"published": False, "blocked": True, "missing": missing, "kb_version": tenant.get("kb_version", 0),
                "message": "Fill in these required details in your Business profile first, so your assistant "
                           "never has to guess them: " + ", ".join(m["label"] for m in missing) + "."}
    who = identity.missing(tenant)
    if who:       # the platform made these identity items required (Assistant identity screen)
        return {"published": False, "blocked": True, "missing": who, "kb_version": tenant.get("kb_version", 0),
                "message": "Fill in your assistant's identity first: " + ", ".join(m["label"] for m in who) + "."}
    from .. import business_facts
    facts_gap = business_facts.missing(tenant)
    if facts_gap:   # the platform made these topics required (Business facts screen)
        return {"published": False, "blocked": True, "missing": facts_gap, "kb_version": tenant.get("kb_version", 0),
                "message": "Answer these in Business profile › More about your business first: "
                           + ", ".join(m["label"] for m in facts_gap) + "."}
    ev = run_eval(tid)
    force = bool(body and body.force)
    if ev.get("error") and not force:
        return {"published": False, "eval": ev, "kb_version": tenant.get("kb_version", 0),
                "message": "The quality check couldn't run. Try again, or publish anyway."}
    last = db.kb_versions.find_one({"tenant_id": tid}, sort=[("number", -1)])
    new_s, old_s = score(ev), score((last or {}).get("eval"))
    if new_s is not None and old_s is not None and new_s < old_s and not force:
        return {"published": False, "eval": out(ev), "kb_version": tenant.get("kb_version", 0),
                "message": f"Accuracy dropped from {old_s:.0%} to {new_s:.0%}. Fix the failures "
                           "or publish anyway."}
    number = (tenant.get("kb_version") or 0) + 1
    db.kb_versions.insert_one({"_id": db.new_id("kv"), "tenant_id": tid, "number": number,
                               "published_at": db.now(), "eval": ev})
    db.tenants.update_one({"_id": tid}, {"$set": {"kb_version": number}})
    invalidate(tid)
    return {"published": True, "eval": out(ev), "kb_version": number, "audio_job_id": record_audio(tid)}


def record_audio(tenant_id):
    """Start pre-recording approved answers if the voice module is installed. -> job_id or None."""
    audio = _try_import("app.voice.audio_cache")
    if not audio or not hasattr(audio, "record_bank"):
        return None
    try:
        return audio.record_bank(tenant_id)
    except Exception:
        log.exception("Couldn't start audio recording for %s", tenant_id)
        return None


@router.get("/api/admin/versions")
def versions(tenant=Depends(tenant_for_admin)):
    items = db.kb_versions.find({"tenant_id": tenant["_id"]}).sort("number", -1).limit(20)
    return {"versions": out(list(items))}


# ---------- install ----------

@router.get("/api/admin/install")
def install(tenant=Depends(tenant_for_admin)):
    snippet = (f'<script src="{config.PUBLIC_URL}/widget.js" '
               f'data-agent="{tenant["public_key"]}" async></script>')
    meta = f'<meta name="voice-agent-verify" content="{tenant["verify_token"]}">'
    return {"snippet": snippet, "meta_tag": meta, "public_key": tenant["public_key"],
            "install": out(tenant.get("install")), "verified": bool(tenant.get("verified")),
            "domains": tenant.get("domains", []), "website": tenant.get("website"),
            "demo_url": f"{config.PUBLIC_URL}/demo/?key={tenant['public_key']}"}


@router.post("/api/admin/verify")
def verify(tenant=Depends(tenant_for_admin)):
    mod = _try_import("app.ingest.verify")
    if not mod or not hasattr(mod, "check_domain"):
        return {"verified": bool(tenant.get("verified")), "message": "Domain check isn't available yet."}
    ok = bool(mod.check_domain(tenant))
    if ok:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"verified": True}})
    msg = None if ok else "We couldn't find the meta tag on your home page yet."
    return {"verified": ok or bool(tenant.get("verified")), "message": msg}


# ---------- caller questions (app/questions.py) ----------

def _questions():
    from .. import questions
    return questions

@router.get("/api/admin/identity")
def get_identity(tenant=Depends(tenant_for_admin)):
    from .. import identity
    return identity.business_view(tenant)


@router.put("/api/admin/identity")
def put_identity(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    from .. import identity
    try:
        return identity.save_values(tenant, body.get("values"))
    except ValueError as e:
        raise HTTPException(422, str(e))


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
    try:
        return business_facts.save_values(tenant, vals)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/api/admin/questions")
def get_questions(tenant=Depends(tenant_for_admin)):
    from .. import questions
    return questions.caller_view(tenant)


@router.put("/api/admin/questions")
def put_questions(body: dict[str, Any] = Body(...), tenant=Depends(tenant_for_admin)):
    from .. import questions
    try:
        return questions.save_tenant(tenant, body.get("caller"), body.get("custom"))
    except ValueError as e:
        raise HTTPException(422, str(e))
