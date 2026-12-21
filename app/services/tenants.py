"""The business itself: signing up, its website and domains, its settings, and the summary the dashboard opens with."""
import copy
import logging
import re
import secrets
from urllib.parse import urlparse

from app.services import accounts, questions
from app.models import db

from app.http.controllers.base import ApiError
from app.utils.security import new_admin_token
from app.utils.common import out, try_import

log = logging.getLogger(__name__)


VOICES = {"uk": "bf_emma", "us": "af_heart"}


def normalise_website(raw):
    """'Example.co.uk/about' -> ('https://example.co.uk', 'example.co.uk')."""
    raw = (raw or "").strip()
    if not raw:
        raise ApiError("Please enter your website address", 422)
    if "://" not in raw:
        local = raw.split("/")[0].split(":")[0].lower() in ("localhost", "127.0.0.1")
        raw = ("http://" if local else "https://") + raw
    u = urlparse(raw)
    host = (u.hostname or "").lower().rstrip(".")
    if u.scheme not in ("http", "https") or not host or ("." not in host and host != "localhost"):
        raise ApiError("That doesn't look like a website address", 422)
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


def default_forwarding():
    pack = try_import("app.models.industry.roofing_guttering")
    return copy.deepcopy(getattr(pack, "FORWARDING_DEFAULT", None)) if pack else None


def new_public_key():
    return "pk_" + secrets.token_urlsafe(18)


def new_verify_token():
    return "va-verify-" + secrets.token_urlsafe(12)


def website_and_domains(raw):
    """What the owner typed -> (website, its domains), or (None, []) when it's blank."""
    if not (raw or "").strip():
        return None, []
    website, host = normalise_website(raw)
    return website, domains_for(host)


def domains_from(entries):
    """Websites the owner listed -> every domain the assistant may run on (with and without www)."""
    hosts = {normalise_website(d)[1] for d in entries if (d or "").strip()}
    return sorted({d for h in hosts for d in domains_for(h)})


def new_tenant(name, website, domains, region, **extra):
    """A new business, ready to insert. -> (tenant, its dashboard key: shown once, only the hash is stored)."""
    admin_token, admin_hash = new_admin_token()
    return {"_id": db.new_id("t"), "name": name, "website": website, "domains": domains, "region": region,
            "vertical": "roofing_guttering", "public_key": new_public_key(), "admin_token_hash": admin_hash,
            "strict_mode": {"chat": False, "voice": True}, "voice": VOICES[region], "verified": False,
            "verify_token": new_verify_token(), "install": None, "forwarding": default_forwarding(), "kb_version": 0,
            "created_at": db.now(), **extra}, admin_token


# ---------- signing up ----------

def signup(body, background_tasks=None):
    """A new business from the sign-up form, with its owner's login when an email is given (confirmed with an
    emailed code). Checks everything before creating anything. -> what the sign-up page needs next."""
    website, domains = website_and_domains(body.website)
    # name None lets the crawl fill in the real name; the key is shown once and never stored
    tenant, admin_token = new_tenant((body.name or "").strip() or None, website, domains, body.region)
    owner = None
    if body.email:
        if accounts.users.find_one({"email": body.email}):
            raise ApiError("There's already an account with that email. Log in, then add a business.", 409)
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
    billing = try_import("app.services.billing.hooks")
    if billing and hasattr(billing, "on_tenant_created"):
        try:
            billing.on_tenant_created(tenant)   # trial plan, referral attribution
        except Exception:
            log.exception("billing hook failed for %s", tenant["_id"])
    # Do not spend crawl resources during signup. The verified user supplies the website in onboarding.
    job_id, message = None, "Confirm your email, then add your website to start setup."
    return {"tenant_id": tenant["_id"], "admin_token": admin_token, "session": session,
            "public_key": tenant["public_key"], "job_id": job_id, "message": message}


def _start_job(*args, **kwargs):
    from app.services.knowledge import start_job
    return start_job(*args, **kwargs)


# ---------- settings ----------

def enforce_voice_strict_mode():
    """Persist the policy for existing tenants while preserving their chat setting."""
    db.tenants.update_many(
        {"strict_mode.voice": {"$ne": True}},
        [{"$set": {"strict_mode": {"$mergeObjects": [
            {"$cond": [{"$eq": [{"$type": "$strict_mode"}, "object"]}, "$strict_mode", {}]},
            {"voice": True},
        ]}}}],
    )


def update_settings(tenant, changes, user_id=None):
    """Name, website, voice, domains... (not region: Platform admin -> the business). A new website clears what was read from the old one and reads the new."""
    owner_name = changes.pop("owner_name", None)
    if "strict_mode" in changes:
        changes["strict_mode"] = {**changes["strict_mode"], "voice": True}
    if "webhook" in changes:
        w = changes["webhook"] or {}
        changes["webhook"] = {"enabled": bool(w.get("enabled", True)), "url": str(w.get("url") or "").strip()[:500],
                              "secret": str(w.get("secret") or "").strip()[:200]}
    if "webhooks" in changes:
        clean = []
        for w in (changes["webhooks"] or [])[:10]:
            w = w or {}
            if str(w.get("url") or "").strip():
                clean.append({"id": str(w.get("id") or db.new_id("wh"))[:40], "name": str(w.get("name") or "Custom")[:80],
                              "provider": str(w.get("provider") or "custom")[:40], "enabled": bool(w.get("enabled", True)),
                              "url": str(w.get("url") or "").strip()[:500], "secret": str(w.get("secret") or "").strip()[:200]})
        changes["webhooks"] = clean
    if owner_name is not None and user_id:
        accounts.users.update_one({"_id": user_id}, {"$set": {"name": owner_name.strip()}})
    if "name" in changes:
        changes["name"] = changes["name"].strip() or tenant.get("name")
    if "lead_alerts" in changes:
        a = changes["lead_alerts"]
        changes["lead_alerts"] = {"email_on": bool(a.get("email_on", True)), "email": (a.get("email") or "").strip()}
    new_site = None
    if "website" in changes:
        website = changes["website"]
        host = (urlparse(website).hostname or "").lower().rstrip(".")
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
        pipeline = try_import("app.services.ingest.pipeline")
        if pipeline:
            pipeline.cancel_crawls(tenant["_id"])  # so a crawl of the old address can't write after the reset
        reset_crawled(tenant["_id"])
        result["job_id"], result["message"] = _start_job(tenant["_id"], "start_crawl")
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


# ---------- what the dashboard opens with ----------

def unpublished_changes(tenant):
    from app.services.publishing import unpublished_changes as changed
    return changed(tenant)


def _email_of(user_id):
    """The platform admin's email when they're viewing this dashboard as the business, else None."""
    if not user_id:
        return None
    a = accounts.users.find_one({"_id": user_id}, {"email": 1})
    return a and a["email"]


def _billing_status(tenant):
    ent = try_import("app.services.billing.entitlements")
    try:
        return ent.status_of(tenant) if ent else None
    except Exception:
        return None


def summary(tenant, user_id, role, impersonated_by=None):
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
        + len(questions.knowledge_status(tenant)["missing"]),   # plus required facts not filled in yet
        handover_waiting=db.handovers.count_documents({"tenant_id": tid, "status": "waiting"}),
    )
    host = urlparse(tenant.get("website") or "").hostname or ""
    user = accounts.users.find_one({"_id": user_id}) if user_id else None
    return {**out(tenant), "display_name": tenant.get("name") or name_from_host(host),
            "counts": counts, "voices": VOICES, "role": role,
            "user": accounts.public_user(user) if user else None,
            "orgs": accounts.orgs_for(user["_id"]) if user else [],
            "invites": accounts.invites_for(user["_id"]) if user else [],
            "has_login": bool(accounts.memberships.find_one({"tenant_id": tenant["_id"], "role": "owner"})),
            "billing_status": _billing_status(tenant), "unpublished_changes": unpublished_changes(tenant),
            "impersonated_by": _email_of(impersonated_by)}


def jobs(tenant):
    tid = tenant["_id"]
    items = list(db.jobs.find({"tenant_id": tid}).sort("started_at", -1).limit(20))
    counts = {
        "pages": db.pages.count_documents({"tenant_id": tid}),
        "chunks": db.chunks.count_documents({"tenant_id": tid}),
        "facts": len((db.profiles.find_one({"_id": tid}, {"fields": 1}) or {}).get("fields") or {}),
        "answers": db.answer_bank.count_documents({"tenant_id": tid, "status": {"$ne": "deleted"}}),
    }
    pipeline = try_import("app.services.ingest.pipeline")
    resume_stage, _ = pipeline.find_resume_target(tid) if pipeline and hasattr(pipeline, "find_resume_target") else (None, None)
    return {
        "jobs": out(items),
        "counts": counts,
        "can_resume": bool(resume_stage),
        "resume_stage": resume_stage,
    }


# ---------- admin controller workflows ----------

def create_tenant(body, client_ip, bootstrap_token, background_tasks=None):
    """Validate public/bootstrap signup rate limits and terms, create the tenant, and record legal consent."""
    from app.utils import config, security

    if not security.limiter.allow(f"signup:{client_ip}", 5 / 60, burst=5):
        raise ApiError("Too many sign-ups from this address. Try again later.", 429)

    need_code = bool(config.ADMIN_BOOTSTRAP_TOKEN) or not config.PUBLIC_SIGNUP
    valid_code = bool(
        config.ADMIN_BOOTSTRAP_TOKEN
        and secrets.compare_digest(bootstrap_token or "", config.ADMIN_BOOTSTRAP_TOKEN)
    )
    if need_code and not valid_code:
        raise ApiError("Invalid bootstrap token", 401)

    result = signup(body, background_tasks)
    if body.accept_terms and result.get("tenant_id"):
        from app.http.controllers.pages import _date

        db.tenants.update_one(
            {"_id": result["tenant_id"]},
            {
                "$set": {
                    "terms_accepted": {
                        "at": db.now(),
                        "email": body.email,
                        "ip": client_ip,
                        "version": _date(),
                        "includes": ["terms", "privacy", "call_recording"],
                    }
                }
            },
        )
    return result


def forwarding_view(tenant):
    from app.services import transfers

    why = transfers.why_not(tenant)
    reason = None
    if why:
        reason = "plan" if "plan" in why else "paused"

    return {
        "forwarding": out(tenant.get("forwarding") or default_forwarding() or {}),
        "default": out(default_forwarding()),
        "transfers": {"allowed": why is None, "reason": reason},
    }


def save_forwarding(tenant, forwarding_data):
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"forwarding": forwarding_data}})
    return {"forwarding": forwarding_data}


def install_info(tenant):
    from app.utils import config

    if not tenant.get("verify_token"):
        token = new_verify_token()
        db.tenants.update_one(
            {"_id": tenant["_id"], "verify_token": {"$exists": False}},
            {"$set": {"verify_token": token}},
        )
        fresh = db.tenants.find_one({"_id": tenant["_id"]}, {"verify_token": 1}) or {}
        tenant["verify_token"] = fresh.get("verify_token") or token

    snippet = (
        f'<script src="{config.WIDGET_URL}/widget.js" '
        f'data-agent="{tenant["public_key"]}" async></script>'
    )
    meta_tag = f'<meta name="voice-agent-verify" content="{tenant["verify_token"]}">'

    return {
        "snippet": snippet,
        "meta_tag": meta_tag,
        "public_key": tenant["public_key"],
        "install": out(tenant.get("install")),
        "verified": bool(tenant.get("verified")),
        "verified_at": out(tenant.get("verified_at")),
        "domains": tenant.get("domains", []),
        "website": tenant.get("website"),
        "demo_url": f"{config.PUBLIC_URL}/demo/?key={tenant['public_key']}",
    }


def verify_site(tenant):
    """Look for the verification meta tag on the business's home page and update verification state."""
    from app.utils import security

    mod = try_import("app.services.ingest.verify")
    if not mod or not hasattr(mod, "check"):
        return {"verified": bool(tenant.get("verified")), "message": "Domain check isn't available yet."}

    if not security.limiter.allow(f"verify:{tenant['_id']}", 2, burst=6):
        raise ApiError("That's a lot of checks. Try again in a minute.", 429)

    was_verified = bool(tenant.get("verified"))
    result, why = mod.check(tenant)
    mod.record(tenant, result)

    missing_msg = (
        "We couldn't find the tag on your home page any more, so your website isn't verified now. "
        "Add it back inside <head>, then press “Check now”."
        if was_verified
        else "We couldn't find the meta tag on your home page yet."
    )
    messages = {
        "found": None,
        "missing": missing_msg,
        "unreachable": f"We couldn't open your home page ({why}). Nothing has changed: try again in a few minutes.",
        "no_website": "Add your website's address in Settings first.",
    }

    now = db.tenants.find_one({"_id": tenant["_id"]}, {"verified": 1, "verified_at": 1}) or {}
    return {
        "verified": bool(now.get("verified")),
        "verified_at": out(now.get("verified_at")),
        "result": result,
        "was_verified": was_verified,
        "message": messages[result],
    }

