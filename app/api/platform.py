"""Platform admin API (the SaaS operator): /api/platform/*, every route needs a platform admin
session (auth.platform_admin). Every change is written to `platform_audit`. UI: static/platform/."""
import re
from urllib.parse import urlparse
import secrets
from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictInt

from .. import accounts, config, db, security, site_snapshot
from ..auth import platform_admin
from ..billing import coupons, credits, entitlements, plans, providers, referrals, service, store
from .admin import VOICES, default_forwarding, domains_for, normalise_website, out, start_job

router = APIRouter()
RoleName = Literal["owner", "manager", "rep"]
Scope = Literal["new_only", "include_pending"]


def audit(user, action, target, details=None):
    store.platform_audit.insert_one({"_id": db.new_id("pa"), "at": db.now(), "user_id": user["_id"],
                                     "email": user.get("email"), "action": action, "target": target, "details": details or {}})


def _org(tenant_id):
    t = db.tenants.find_one({"_id": tenant_id})
    if not t:
        raise HTTPException(404, "Organisation not found")
    return t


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
    key: str = Field(max_length=300)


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
    amount_cents: int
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

@router.get("/api/platform/me")
def me(user=Depends(platform_admin)):
    from .. import config
    return {**accounts.public_user(user), "voice_clone_enabled": config.VOICE_CLONE_ENABLED}


@router.get("/api/platform/overview")
def overview(user=Depends(platform_admin)):
    counts = {s: 0 for s in ("trialing", "active", "past_due", "canceled", "none")}
    by_plan = {}
    for t in db.tenants.find({"demo": {"$ne": True}}, {"billing": 1}):
        st = entitlements.status_of(t)
        counts[st] = counts.get(st, 0) + 1
        if st in entitlements.PAID:
            pid = (t.get("billing") or {}).get("plan_id")
            by_plan[pid] = by_plan.get(pid, 0) + 1
    since = db.now() - timedelta(days=30)
    names = {p["_id"]: p["name"] for p in store.plans.find({}, {"name": 1})}
    return out({"mrr_cents": service.mrr(), "counts": counts, "orgs_total": sum(counts.values()),
                "new_orgs_30d": db.tenants.count_documents({"created_at": {"$gte": since}, "demo": {"$ne": True}}),
                "users_total": accounts.users.count_documents({}),
                "referral_conversions_30d": store.referrals.count_documents({"converted_at": {"$gte": since}}),
                "referrals_total": store.referrals.count_documents({}),
                "by_plan": [{"plan_id": k, "name": names.get(k, k), "count": v} for k, v in sorted(by_plan.items(), key=lambda x: -x[1])],
                "recent_orgs": [_org_row(t, {}) for t in db.tenants.find({"demo": {"$ne": True}}).sort("created_at", -1).limit(6)],
                "provider": providers.status()["active"]})


# ---------- view as a business (impersonation) ----------

IMPERSONATE_HOURS = 2


class ImpersonateIn(BaseModel):
    tenant_id: str
    user_id: str | None = None   # a member to view as; default: the owner (or the business itself if nobody has a login)


@router.post("/api/platform/impersonate")
def impersonate(body: ImpersonateIn, user=Depends(platform_admin)):
    """A short dashboard session for one business, seen as one of its people. Recorded in the audit log."""
    t = db.tenants.find_one({"_id": body.tenant_id}, {"name": 1})
    if not t:
        raise HTTPException(404, "No such organisation")
    q = {"tenant_id": t["_id"], **({"user_id": body.user_id} if body.user_id else {"role": "owner"})}
    m = accounts.memberships.find_one(q)
    if body.user_id and not m:
        raise HTTPException(404, "That person isn't in this organisation")
    target = accounts.users.find_one({"_id": m["user_id"]}) if m else None
    token = "us_" + secrets.token_urlsafe(32)
    accounts.sessions.insert_one({"_id": accounts.hashlib.sha256(token.encode()).hexdigest(),
                                  "user_id": target["_id"] if target else user["_id"], "tenant_id": t["_id"],
                                  "impersonated_by": user["_id"], "impersonated_role": m["role"] if m else "owner",
                                  "created_at": db.now(), "expires_at": db.now() + timedelta(hours=IMPERSONATE_HOURS)})
    audit(user, "org.impersonate", t["_id"], {"as": target["email"] if target else "(business, no login)",
                                               "role": m["role"] if m else "owner"})
    return {"token": token, "as": target["email"] if target else None, "org": t.get("name"), "hours": IMPERSONATE_HOURS}


# ---------- insights: what needs attention, the funnel, revenue and usage ----------

SEVERITY = {"critical": 0, "warn": 1, "info": 2}


def _days(dt, now):
    return max(0, int((now - dt).total_seconds() // 86400)) if dt else None


# ---------- system checklist: is this server ready for real customers? ----------

def system_checks():
    """[{key, group, status ok|warn|bad, title, detail, fix}]: everything is safe to show (booleans and counts, no secrets)."""
    from .. import llm
    now = db.now()
    d7 = now - timedelta(days=7)
    prov = providers.status()
    active = prov["active"]
    live_url = config.PUBLIC_URL.startswith("https://")
    out_ = []

    def add(key, group, ok, title, detail, fix, level="bad"):
        out_.append({"key": key, "group": group, "status": "ok" if ok else level, "title": title, "detail": detail,
                     "fix": None if ok else fix})
    add("llm", "Assistant", llm.available(), "Local AI model is running",
        "Answers questions that aren't in a business's approved answers." if llm.available()
        else "Not reachable, so every assistant is in strict mode (approved answers only).",
        "Start llama-server (SETUP.md step 6) and check LLM_URL.", "warn")
    fails = db.jobs.count_documents({"kind": "crawl", "status": "error", "started_at": {"$gte": d7}})
    add("crawl", "Assistant", fails == 0, "Website reading works",
        f"{fails} failed website reads in the last 7 days." if fails else "No failed reads in the last 7 days.",
        "Open the businesses marked Stuck: most failures are blocked or misspelt websites.", "warn")
    email_fail = db.outbox.count_documents({"status": "error", "at": {"$gte": d7}})
    mail_on = bool(config.BREVO_API_KEY or config.SMTP_URL)
    add("smtp", "Email", mail_on, "Emails are sent",
        ("Sending through Brevo's API." if config.BREVO_API_KEY else "SMTP is set up.") if mail_on
        else "Email isn't set up: sign-up codes, password resets and lead alerts only reach the server log.",
        "Set BREVO_API_KEY and SMTP_FROM (or SMTP_URL) and restart.")
    if mail_on:
        add("smtp_fail", "Email", email_fail == 0, "No failed emails", f"{email_fail} emails failed in the last 7 days." if email_fail
            else "Nothing failed in the last 7 days.", "Check the SMTP login and the sender address.", "warn")
        stuck = db.outbox.count_documents({"channel": "email", "status": {"$in": ["queued", "sending"]},
                                           "at": {"$lt": db.now() - timedelta(minutes=10)}})
        add("mail_queue", "Email", stuck == 0, "Emails leave the queue",
            f"{stuck} emails have waited over 10 minutes (being retried, or no mail worker is running)." if stuck
            else "The mail worker is keeping up.",
            "Check the server log for [mail] lines. With MAIL_WORKER=external, start the worker: python -m app.notify", "warn")
    add("provider", "Payments", active != "manual", "A payment provider is switched on",
        f"New businesses pay through {active.title()}." if active != "manual" else "Manual mode: plans switch on without anyone paying.",
        "Add a provider's keys to .env (Paddle, Stripe, Polar or Kelviq), then choose it in Billing settings.", "warn")
    if active == "paddle":
        p = prov["providers"]["paddle"]
        add("paddle_keys", "Payments", p["api_key"] and p["client_token"] and p["webhook_secret"], "Paddle keys are set",
            "API key, client-side token and webhook secret are all set." if p["api_key"] and p["client_token"] and p["webhook_secret"]
            else "One or more of PADDLE_API_KEY, PADDLE_CLIENT_TOKEN, PADDLE_WEBHOOK_SECRET is missing.",
            "Add the missing PADDLE_* keys to .env and restart.")
        add("paddle_live", "Payments", p["env"] == "live", "Paddle is live", f"Paddle is in {p['env']} mode.",
            "When your domain is approved, switch to the live keys and PADDLE_ENV=live.", "warn")
    if active == "polar":
        p = prov["providers"]["polar"]
        add("polar_keys", "Payments", p["access_token"] and p["webhook_secret"], "Polar keys are set",
            "Access token and webhook secret are set." if p["access_token"] and p["webhook_secret"]
            else "POLAR_ACCESS_TOKEN or POLAR_WEBHOOK_SECRET is missing.",
            "Add them on the server (docs/payment-failover/README.md) and restart.")
        add("polar_live", "Payments", p["env"] == "production", "Polar is live", f"Polar is in {p['env']} mode.",
            "When your Polar account is approved, switch to the production token and POLAR_ENV=production.", "warn")
    if active == "kelviq":
        p = prov["providers"]["kelviq"]
        add("kelviq_keys", "Payments", p["api_key"] and p["webhook_secret"], "Kelviq keys are set",
            "API key and webhook secret are set." if p["api_key"] and p["webhook_secret"]
            else "KELVIQ_API_KEY or KELVIQ_WEBHOOK_SECRET is missing.",
            "Set KELVIQ_API_KEY and KELVIQ_WEBHOOK_SECRET in the server's .env and restart.")
        add("kelviq_live", "Payments", p["env"] == "production", "Kelviq is live", f"Kelviq is in {p['env']} mode.",
            "When you're ready to take real payments, switch to the production API key, webhook secret and KELVIQ_ENV=production.", "warn")
    backup = [n for n in ("paddle", "polar", "kelviq", "stripe") if n != active and prov["providers"][n]["configured"] and n not in prov["retired"]]
    if active != "manual":
        add("backup_provider", "Payments", bool(backup), "A backup payment provider is ready",
            f"Ready to switch to: {', '.join(b.title() for b in backup)}." if backup
            else "No second provider is set up, so a problem with the main one would stop new payments.",
            "Set up a second provider (docs/payment-failover/README.md).", "warn")
    for n in prov["retired"]:
        left = prov["subscribers"].get(n, 0)
        add(f"retired_{n}", "Payments", left == 0, f"Nobody is still paying through {n.title()}",
            f"{left} business{'es' if left != 1 else ''} still subscribed through retired {n.title()}." if left
            else f"{n.title()} is retired and has no subscribers left.",
            "They're asked to re-enter their card when they open Plan & billing. Email them if it's urgent.", "warn")
    if active == "stripe":
        p = prov["providers"]["stripe"]
        add("stripe_keys", "Payments", p["secret_key"] and p["webhook_secret"], "Stripe keys are set",
            "Secret key and webhook secret are set." if p["secret_key"] and p["webhook_secret"] else "STRIPE_SECRET_KEY or STRIPE_WEBHOOK_SECRET is missing.",
            "Add them to .env and restart.")
        add("stripe_live", "Payments", not p["test_keys"], "Stripe is live", "Using test keys." if p["test_keys"] else "Using live keys.",
            "Switch to live keys when you're ready to take real payments.", "warn")
    add("https", "Security", live_url, "Public address uses HTTPS", config.PUBLIC_URL,
        "Put the app behind Caddy with your domain and set PUBLIC_URL=https://… (SETUP.md, production).", "warn")
    add("session_secret", "Security", bool(config.SESSION_SECRET), "Session secret is set",
        "Set in .env." if config.SESSION_SECRET else "Not set: a random one is kept in the data folder, so sessions break if that's lost or you add a second server.",
        "Set SESSION_SECRET to a long random string (openssl rand -hex 32).", "warn")
    add("proxy", "Security", config.TRUST_PROXY or not live_url, "Real visitor addresses are seen",
        "TRUST_PROXY is on." if config.TRUST_PROXY else "Fine while running locally." if not live_url else "TRUST_PROXY is off behind a proxy, so rate limits see the proxy's address.",
        "Set TRUST_PROXY=1 when running behind Caddy or nginx.", "warn")
    add("legal", "Business details", bool(config.LEGAL_ADDRESS) and config.LEGAL_ENTITY != "Reyoz", "Company name and address are set",
        f"{config.LEGAL_ENTITY}, {config.LEGAL_ADDRESS}" if config.LEGAL_ADDRESS else "LEGAL_ADDRESS is empty, so the Terms don't show who you are.",
        "Set LEGAL_ENTITY, LEGAL_ADDRESS and LEGAL_JURISDICTION in .env (needed for Paddle's review).", "warn")
    from ..voice import twilio
    add("phone", "Phone calls", twilio.configured(), "Phone numbers can be connected",
        "Twilio is set up." if twilio.configured() else "Optional. Without Twilio, businesses can't get a phone number; website calls still work.",
        "Add your Twilio account under Phone calls (or TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in .env).", "warn")
    return out_


@router.get("/api/platform/checklist")
def checklist(user=Depends(platform_admin)):
    checks = system_checks()
    return {"checks": checks, "problems": sum(c["status"] != "ok" for c in checks),
            "blocking": sum(c["status"] == "bad" for c in checks)}


def _health(t, st, b, steps, crawl, convs, n30, prev30, active14, age, now):
    """One verdict per business: label, tone (bad/warn/ok/info/muted), rank (lower = look first) and why."""
    def v(label, tone, rank, reason):
        return {"label": label, "tone": tone, "rank": rank, "reason": reason}
    if st == "past_due":
        return v("Payment failed", "bad", 0, "Their last payment failed; they're in the grace period.")
    if st in ("active", "past_due") and convs and not active14:
        return v("At risk", "bad", 1, "Paying, but no conversations in the last 14 days.")
    if crawl.get("status") == "error" and not steps.get("published"):
        return v("Stuck", "warn", 2, "Their website couldn't be read, so setup can't finish.")
    if not steps.get("published") and age >= 2:
        return v("Stuck", "warn", 2, f"Signed up {age} days ago and hasn't published yet.")
    if steps.get("published") and not convs and age >= 3:
        return v("Not installed", "warn", 3, "Published, but no customer has used it: the widget isn't on their site.")
    if st == "trialing" and b.get("trial_ends_at") and b["trial_ends_at"] <= now + timedelta(days=3):
        return v("Trial ending", "warn", 4, "Their trial ends within 3 days.")
    if prev30 >= 10 and n30 < prev30 * 0.5:
        return v("Slowing down", "warn", 4, f"{n30} conversations this month, down from {prev30}.")
    if active14:
        return v("Healthy", "ok", 7, f"{n30} conversation{'s' if n30 != 1 else ''} in the last 30 days.")
    if age < 2:
        return v("New", "info", 5, "Signed up in the last 2 days.")
    return v("Quiet", "muted", 6, "No conversations in the last 14 days.")


def _pct_change(cur, prev):
    return None if not prev else round((cur - prev) / prev * 100)


@router.get("/api/platform/insights")
def insights(user=Depends(platform_admin)):
    """Everything the overview shows beyond the headline numbers, computed in one pass over the organisations."""
    now = db.now()
    d30, d14, d7, d90 = (now - timedelta(days=n) for n in (30, 14, 7, 90))
    tenants = list(db.tenants.find({"demo": {"$ne": True}}, {"name": 1, "website": 1, "created_at": 1, "billing": 1,
                                                            "kb_version": 1, "suspended": 1, "region": 1}))
    ids = [t["_id"] for t in tenants]

    def per_tenant(coll, match, field="tenant_id"):
        return {r["_id"]: r for r in coll.aggregate([{"$match": {field: {"$in": ids}, **match}},
                                                    {"$group": {"_id": "$" + field, "n": {"$sum": 1}, "last": {"$max": "$created_at"}}}])}
    conv_all, conv_30, conv_14 = per_tenant(db.conversations, {}), per_tenant(db.conversations, {"created_at": {"$gte": d30}}), \
        per_tenant(db.conversations, {"created_at": {"$gte": d14}})
    d60 = now - timedelta(days=60)
    conv_prev = per_tenant(db.conversations, {"created_at": {"$gte": d60, "$lt": d30}})
    spark = {}
    for r in db.conversations.aggregate([{"$match": {"tenant_id": {"$in": ids}, "created_at": {"$gte": d14}}},
                                         {"$group": {"_id": {"t": "$tenant_id", "d": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}}},
                                                     "n": {"$sum": 1}}}]):
        spark.setdefault(r["_id"]["t"], {})[r["_id"]["d"]] = r["n"]
    spark_days = [(now - timedelta(days=13 - i)).strftime("%Y-%m-%d") for i in range(14)]
    leads_30 = per_tenant(db.leads, {"created_at": {"$gte": d30}})
    calls_30 = {r["_id"]: r for r in db.calls.aggregate([{"$match": {"tenant_id": {"$in": ids}, "started_at": {"$gte": d30}}},
                                                          {"$group": {"_id": "$tenant_id", "n": {"$sum": 1}}}])}
    unanswered = per_tenant(db.unanswered, {"status": "open"})
    last_crawl = {r["_id"]: r for r in db.jobs.aggregate([
        {"$match": {"tenant_id": {"$in": ids}, "kind": "crawl"}}, {"$sort": {"started_at": -1}},
        {"$group": {"_id": "$tenant_id", "status": {"$first": "$status"}, "message": {"$first": "$message"}}}])}
    owners = {}
    for m in accounts.memberships.find({"tenant_id": {"$in": ids}, "role": "owner"}):
        owners.setdefault(m["tenant_id"], m["user_id"])
    users = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": list(owners.values())}}, {"email": 1, "email_verified": 1, "last_login_at": 1})}

    attention, top, customers = [], [], []
    plan_names = {p["_id"]: p["name"] for p in store.plans.find({}, {"name": 1})}
    funnel = {"signed_up": 0, "email_confirmed": 0, "website_read": 0, "published": 0, "live_on_site": 0, "paying": 0}
    for t in tenants:
        tid, b, name = t["_id"], t.get("billing") or {}, t.get("name") or "Unnamed"
        st, age = entitlements.status_of(t), _days(t.get("created_at"), now) or 0
        owner = users.get(owners.get(tid)) or {}
        crawl = last_crawl.get(tid) or {}
        convs = (conv_all.get(tid) or {}).get("n", 0)
        add = lambda sev, kind, text: attention.append({"severity": sev, "kind": kind, "org_id": tid, "org": name,
                                                        "owner": owner.get("email"), "text": text, "status": st})
        if t.get("created_at") and t["created_at"] >= d30:      # funnel: businesses that signed up in the last 30 days
            steps = [True, not owner or accounts.email_verified(owner),   # older key-only businesses have no login to confirm
                     crawl.get("status") == "done", bool(t.get("kb_version")), convs > 0, st in ("active", "past_due")]
            for key, _ok in zip(funnel, steps):                          # cumulative: each step needs the ones before it
                if not all(steps[:list(funnel).index(key) + 1]):
                    break
                funnel[key] += 1
        if t.get("suspended"):
            customers.append({"org_id": tid, "org": name, "website": t.get("website"), "owner": owner.get("email"), "status": st,
                              "plan": plan_names.get(b.get("plan_id")), "created_at": t.get("created_at"), "steps": {},
                              "conversations": 0, "conversations_prev": 0, "leads": 0, "spark": [0] * 14, "last_activity": None,
                              "health": {"label": "Suspended", "tone": "muted", "rank": 9, "reason": "Account suspended."}})
            continue
        if st == "past_due":
            add("critical", "past_due", "Payment failed. They're in the grace period: check the card or contact them.")
        if st == "trialing" and b.get("trial_ends_at") and b["trial_ends_at"] <= now + timedelta(days=3):
            left = max(0, round((b["trial_ends_at"] - now).total_seconds() / 86400))
            add("warn", "trial_ending", f"Trial ends {'today' if left == 0 else f'in {left} day' + ('s' if left > 1 else '')}"
                + ("" if b.get("subscription_id") else " and no card added yet") + ". A good moment to check in.")
        if b.get("status") == "pending" and age >= 2:
            add("warn", "no_card", f"Signed up {age} days ago but hasn't chosen a plan, so their assistant isn't live yet.")
        if owner and not accounts.email_verified(owner) and age >= 1:
            add("info", "unverified", f"Hasn't confirmed their email ({owner.get('email')}) after {age} day{'s' if age != 1 else ''}.")
        if crawl.get("status") == "error":
            add("warn", "crawl_failed", f"Their website couldn't be read: {crawl.get('message') or 'unknown error'}")
        elif not t.get("kb_version") and age >= 2:
            add("warn", "not_published", f"Signed up {age} days ago and still hasn't published the assistant.")
        if t.get("kb_version") and convs == 0 and age >= 3:
            add("info", "not_installed", "Published, but no customer has used it yet: the widget is probably not on their website.")
        if st in ("active", "past_due") and convs and not conv_14.get(tid):
            add("warn", "gone_quiet", f"Paying, but no conversations for {_days((conv_all[tid] or {}).get('last'), now)} days. Churn risk.")
        open_q = (unanswered.get(tid) or {}).get("n", 0)
        if open_q >= 10:
            add("info", "unanswered", f"{open_q} customer questions the assistant couldn't answer are waiting for them.")
        if st in ("active", "trialing"):
            lim = (entitlements.limits(t) or {}).get("messages_per_month")
            used = service.usage(t)["messages"] if lim else 0
            if lim and used >= 0.8 * lim:
                add("info", "near_limit", f"Used {used:,} of {lim:,} messages this period: offer a bigger plan.")
        n30 = (conv_30.get(tid) or {}).get("n", 0)
        prev30 = (conv_prev.get(tid) or {}).get("n", 0)
        steps = {"email": not owner or accounts.email_verified(owner), "website": crawl.get("status") == "done",
                 "published": bool(t.get("kb_version")), "used": convs > 0, "paying": st in ("active", "past_due")}
        last = (conv_all.get(tid) or {}).get("last")
        customers.append({"org_id": tid, "org": name, "website": t.get("website"), "owner": owner.get("email"), "status": st,
                          "plan": plan_names.get(b.get("plan_id")), "created_at": t.get("created_at"), "steps": steps,
                          "conversations": n30, "conversations_prev": prev30, "leads": (leads_30.get(tid) or {}).get("n", 0),
                          "spark": [(spark.get(tid) or {}).get(d, 0) for d in spark_days], "last_activity": last,
                          "health": _health(t, st, b, steps, crawl, convs, n30, prev30, bool(conv_14.get(tid)), age, now)})
        if n30:
            top.append({"org_id": tid, "org": name, "conversations": n30, "leads": (leads_30.get(tid) or {}).get("n", 0),
                        "calls": (calls_30.get(tid) or {}).get("n", 0), "status": st})
    attention.sort(key=lambda a: (SEVERITY[a["severity"]], a["org"]))
    top.sort(key=lambda r: -r["conversations"])

    def daily(coll, field, match=None):
        rows = coll.aggregate([{"$match": {"tenant_id": {"$in": ids}, field: {"$gte": d30}, **(match or {})}},
                               {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$" + field}}, "n": {"$sum": 1}}}])
        return {r["_id"]: r["n"] for r in rows}
    conv_d, lead_d, call_d = daily(db.conversations, "created_at"), daily(db.leads, "created_at"), daily(db.calls, "started_at")
    days = [(now - timedelta(days=29 - i)).strftime("%Y-%m-%d") for i in range(30)]
    activity = [{"day": d, "conversations": conv_d.get(d, 0), "leads": lead_d.get(d, 0), "calls": call_d.get(d, 0)} for d in days]

    weeks = []
    for i in range(8):
        start = now - timedelta(days=7 * (8 - i))
        weeks.append({"week": start.strftime("%Y-%m-%d"), "signups": sum(1 for t in tenants if t.get("created_at")
                                                                         and start <= t["created_at"] < start + timedelta(days=7))})

    ended = [t for t in tenants if (t.get("billing") or {}).get("trial_started_at") and (t["billing"].get("trial_ends_at") or now) < now
             and t["billing"]["trial_ends_at"] >= d90]
    converted = sum(1 for t in ended if entitlements.status_of(t) in ("active", "past_due"))
    churned = len(store.billing_events.distinct("tenant_id", {"at": {"$gte": d30}, "$or": [
        {"type": "subscription.canceled"}, {"details.status": "canceled"}]}))
    mrr = service.mrr()
    paying = sum(1 for t in tenants if entitlements.status_of(t) in ("active", "past_due"))
    d60 = now - timedelta(days=60)

    def collected(start, end):
        out_ = {}
        for e in store.billing_events.find({"type": "payment.succeeded", "at": {"$gte": start, "$lt": end}}, {"details": 1}):
            dd = e.get("details") or {}
            cur = (dd.get("currency") or "usd").lower()
            out_[cur] = out_.get(cur, 0) + int(dd.get("amount_cents") or 0)
        return out_
    compare = {
        "signups": [sum(1 for t in tenants if t.get("created_at") and t["created_at"] >= d30),
                    sum(1 for t in tenants if t.get("created_at") and d60 <= t["created_at"] < d30)],
        "conversations": [db.conversations.count_documents({"tenant_id": {"$in": ids}, "created_at": {"$gte": d30}}),
                          db.conversations.count_documents({"tenant_id": {"$in": ids}, "created_at": {"$gte": d60, "$lt": d30}})],
        "leads": [db.leads.count_documents({"tenant_id": {"$in": ids}, "created_at": {"$gte": d30}}),
                  db.leads.count_documents({"tenant_id": {"$in": ids}, "created_at": {"$gte": d60, "$lt": d30}})],
        "collected": [collected(d30, now + timedelta(seconds=1)), collected(d60, d30)],
        "new_paying": len(store.billing_events.distinct("tenant_id", {"type": "checkout.completed", "at": {"$gte": d30},
                                                                      "tenant_id": {"$in": ids}})),
    }
    customers.sort(key=lambda c: (c["health"]["rank"], -c["conversations"]))

    from .. import llm
    health = {"llm": llm.available(),
              "email_failed_7d": db.outbox.count_documents({"status": "error", "at": {"$gte": d7}}),
              "emails_logged_only": not (config.BREVO_API_KEY or config.SMTP_URL),
              "crawl_errors_7d": db.jobs.count_documents({"kind": "crawl", "status": "error", "started_at": {"$gte": d7}}),
              "blocked_requests_7d": sum(e.get("count", 0) for e in db.security_events.find({"last_at": {"$gte": d7}}, {"count": 1}))}
    checks = system_checks()
    return out({"system": {"problems": sum(c["status"] != "ok" for c in checks), "blocking": [c["title"] for c in checks if c["status"] == "bad"]},
                "compare": compare, "customers": customers, "attention": attention[:60], "attention_total": len(attention), "funnel": funnel, "activity": activity,
                "signups_weekly": weeks, "top_orgs": top[:8],
                "revenue": {"mrr_cents": mrr, "arr_cents": {c: v * 12 for c, v in mrr.items()},
                            "arpa_cents": {c: round(v / paying) for c, v in mrr.items()} if paying else {},
                            "paying": paying, "trials_ended_90d": len(ended), "trials_converted_90d": converted,
                            "churned_30d": churned},
                "totals_30d": {"conversations": sum(conv_d.values()), "leads": sum(lead_d.values()), "calls": sum(call_d.values())},
                "health": health})


# ---------- organisations ----------

def _owners(tenant_ids):
    ms = list(accounts.memberships.find({"tenant_id": {"$in": tenant_ids}}))
    us = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": [m["user_id"] for m in ms]}}, {"email": 1})}
    out_ = {}
    for m in ms:
        e = out_.setdefault(m["tenant_id"], {"owners": [], "members": 0})
        e["members"] += 1
        if m["role"] == "owner" and m["user_id"] in us:
            e["owners"].append(us[m["user_id"]]["email"])
    return out_


def _org_row(t, people):
    b = t.get("billing") or {}
    plan = plans.get(b.get("plan_id")) if b.get("plan_id") else None
    p = people.get(t["_id"], {"owners": [], "members": 0})
    return {"id": t["_id"], "name": t.get("name") or "", "website": t.get("website"), "region": t.get("region"),
            "created_at": t.get("created_at"), "suspended": bool(t.get("suspended")),
            "plan": {"id": plan["_id"], "name": plan["name"], "custom": bool(plan.get("custom"))} if plan else None,
            "status": entitlements.status_of(t), "interval": b.get("interval"), "provider": b.get("provider"),
            "trial_ends_at": b.get("trial_ends_at"), "current_period_end": b.get("current_period_end"),
            "owners": p["owners"], "members": p["members"], "referral_code": t.get("referral_code"),
            "referred_by_code": t.get("referred_by_code"), "kb_version": t.get("kb_version") or 0,
            "deletion": {"purge_at": t["deletion"]["purge_at"], "by": t["deletion"].get("by")} if t.get("deletion") else None}


@router.get("/api/platform/orgs")
def list_orgs(q: str = "", plan: str = "", status: str = "", limit: int = 100, offset: int = 0,
              user=Depends(platform_admin)):
    query = {"demo": {"$ne": True}}   # the home page's demo assistant isn't a customer
    if q.strip():
        rx = re.compile(re.escape(q.strip()), re.I)
        uids = [u["_id"] for u in accounts.users.find({"email": rx}, {"_id": 1}).limit(200)]
        tids = [m["tenant_id"] for m in accounts.memberships.find({"user_id": {"$in": uids}}, {"tenant_id": 1})]
        query["$or"] = [{"name": rx}, {"website": rx}, {"_id": q.strip()}, {"_id": {"$in": tids}},
                        {"referral_code": q.strip().upper()}]
    if plan:
        query["billing.plan_id"] = plan
    rows = list(db.tenants.find(query).sort("created_at", -1))
    if status:
        rows = [t for t in rows if entitlements.status_of(t) == status]
    total = len(rows)
    rows = rows[max(0, offset):max(0, offset) + max(1, min(limit, 500))]
    people = _owners([t["_id"] for t in rows])
    return out({"orgs": [_org_row(t, people) for t in rows], "total": total})


def _new_person(email, name, body, tenant):
    """-> (user, info for the admin). A person who already has an account just joins: their password stays theirs."""
    u = accounts.users.find_one({"email": email})
    if u:
        return u, {"email": email, "existing": True}
    u, extra = accounts.create_user_for(email, name, body.access, body.password, body.require_change)
    info = {"email": email, "existing": False, "access": body.access, "temp_password": extra.get("temp_password")}
    if body.access == "set":
        info["require_change"] = bool(body.require_change)
    if extra.get("link"):
        from .. import email_template, notify
        first = (name or "").split(" ")[0]
        text = (f"Hi{' ' + first if first else ''},\n\nYour {config.BRAND_NAME} account for {tenant.get('name') or 'your business'} is ready. "
                f"Choose your password here (the link works once, for {accounts.SETUP_LINK_DAYS} days):\n\nSet my password: {extra['link']}\n\n"
                f"Then sign in at {config.PUBLIC_URL.rstrip('/')}/login with {email}.\n\n{config.BRAND_NAME}")
        notify.send(tenant, "email", email, f"Your {config.BRAND_NAME} account is ready",
                    text, html=email_template.render(f"Your {config.BRAND_NAME} account is ready", text, label="Welcome"), kind="account")
        info["emailed"] = True
    return u, info


@router.post("/api/platform/orgs")
def create_org(body: OrgIn, user=Depends(platform_admin)):
    """A new business with its owner. A blank website means no crawl (set it later in the dashboard)."""
    email = accounts.normal_email(body.owner_email)
    website, domains = None, []
    if (body.website or "").strip():
        website, host = normalise_website(body.website)
        domains = domains_for(host)
    _, admin_hash = security.new_admin_token()    # the sk_ key isn't shown: the owner logs in with email
    tenant = {"_id": db.new_id("t"), "name": body.name.strip(), "website": website, "domains": domains,
              "region": body.region, "vertical": "roofing_guttering", "public_key": "pk_" + secrets.token_urlsafe(18),
              "admin_token_hash": admin_hash, "strict_mode": {"chat": False, "voice": True}, "voice": VOICES[body.region],
              "verified": False, "verify_token": "va-verify-" + secrets.token_urlsafe(12), "install": None,
              "forwarding": default_forwarding(), "kb_version": 0, "created_at": db.now(), "created_by": user["_id"]}
    if body.access == "set":     # check the password before anything is created
        accounts.check_new_password(body.password or "")
    db.tenants.insert_one(tenant)
    try:
        u, owner = _new_person(email, body.owner_name, body, tenant)
    except HTTPException:
        db.tenants.delete_one({"_id": tenant["_id"]})
        raise
    accounts.add_member(tenant["_id"], u["_id"], "owner", invited_by=user["_id"])
    from ..billing import hooks
    hooks.on_tenant_created(tenant)
    if body.plan_id:
        service.set_plan(tenant["_id"], body.plan_id, "active", user_id=user["_id"])
    job_id, message = start_job(tenant["_id"], "start_crawl") if website else (None, None)
    audit(user, "org.create", tenant["_id"], {"name": tenant["name"], "owner": email, "plan_id": body.plan_id,
                                              "access": None if owner.get("existing") else body.access})
    return out({"org": _org_row(_org(tenant["_id"]), _owners([tenant["_id"]])), "owner": owner,
                "job_id": job_id, "message": message})


@router.get("/api/platform/deletion")
def deletion_settings(user=Depends(platform_admin)):
    from .. import org_deletion
    a = db.platform_settings.find_one({"_id": "delete_key_attempts"}) or {}
    return out({"enabled": org_deletion.enabled(), "grace_days": org_deletion.grace_days(),
                "locked_until": a.get("locked_until") if a.get("locked_until") and a["locked_until"] > db.now() else None})


@router.post("/api/platform/orgs/{tenant_id}/delete")
def delete_org(tenant_id: str, body: DeleteOrgIn, request: Request, user=Depends(platform_admin)):
    """Schedule (or, with DELETE_GRACE_DAYS=0, do) the deletion of a business. Needs the deletion key (app/org_deletion.py)."""
    from .. import org_deletion
    ip = security.client_ip(request)
    try:
        rec = org_deletion.schedule(tenant_id, body.confirm_name, body.key, user, ip)
    except org_deletion.DeletionError as e:
        audit(user, "org.delete.refused", tenant_id, {"reason": str(e)[:200], "ip": ip})
        raise HTTPException(e.status, str(e))
    audit(user, "org.delete", tenant_id, {"purge_at": rec["purge_at"], "ip": ip})
    return out({"purge_at": rec["purge_at"], "erased": org_deletion.grace_days() == 0})


@router.post("/api/platform/orgs/{tenant_id}/restore")
def restore_org(tenant_id: str, user=Depends(platform_admin)):
    from .. import org_deletion
    try:
        org_deletion.restore(tenant_id)
    except org_deletion.DeletionError as e:
        raise HTTPException(e.status, str(e))
    audit(user, "org.restore", tenant_id)
    return get_org(tenant_id, user)


@router.get("/api/platform/orgs/{tenant_id}")
def get_org(tenant_id: str, user=Depends(platform_admin)):
    t = _org(tenant_id)
    ms = list(accounts.memberships.find({"tenant_id": tenant_id}))
    us = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": [m["user_id"] for m in ms]}})}
    members = [{"member_id": m["_id"], "user_id": m["user_id"], "email": us[m["user_id"]]["email"],
                "name": us[m["user_id"]].get("name") or "", "role": m["role"], "disabled": bool(us[m["user_id"]].get("disabled")),
                "pending": bool(us[m["user_id"]].get("must_change_password")),
                "last_login_at": us[m["user_id"]].get("last_login_at")} for m in ms if m["user_id"] in us]
    b = t.get("billing") or service.empty()
    plan = entitlements.plan_of(t)
    cur = plan.get("currency") or "gbp"
    ref_in = store.referrals.find_one({"referee_tenant_id": tenant_id})
    ref_out = list(store.referrals.find({"referrer_tenant_id": tenant_id}).sort("created_at", -1).limit(100))
    names = {x["_id"]: x.get("name") for x in db.tenants.find(
        {"_id": {"$in": [r["referee_tenant_id"] for r in ref_out] + ([ref_in["referrer_tenant_id"]] if ref_in else [])}}, {"name": 1})}
    return out({
        "org": {**_org_row(t, _owners([tenant_id])), "suspended_reason": t.get("suspended_reason"),
                "team": t.get("team") or {}},
        "members": members,
        "billing": {**b, "effective_status": entitlements.status_of(t), "effective_plan": plans.public(plan),
                    "features": entitlements.features(t), "limits": entitlements.limits(t),
                    "overrides": b.get("overrides") or {"features_add": [], "features_remove": [], "limits": {}}},
        "usage": service.usage(t),
        "credits": credits.view(tenant_id, cur),
        "referral": {"code": referrals.code_for(t), "override": t.get("referral_terms"),
                     "effective_terms": referrals.effective_terms(t),
                     "referred_by": {**ref_in, "referrer_name": names.get(ref_in["referrer_tenant_id"])} if ref_in else None,
                     "referred": [{**r, "referee_name": names.get(r["referee_tenant_id"])} for r in ref_out]},
        "events": list(store.billing_events.find({"tenant_id": tenant_id}).sort("at", -1).limit(30)),
        "widget_footer": t.get("widget_footer") or {"mode": "default", "text": "", "url": ""},
        "chat_memory_hours": entitlements.chat_memory_hours(t),
        "location": _location(tenant_id, t),
    })


def _location(tenant_id, t):
    """Where the business is and works, as its website said (the scraper). For the platform admin only: the
    owner isn't asked about it and the assistant doesn't use it (the team confirms each caller's address)."""
    from ..industry.fields import AREA_FIELDS
    fields = (db.profiles.find_one({"_id": tenant_id}, {"fields": 1}) or {}).get("fields") or {}
    zip_ = "ZIP codes" if t.get("region") == "us" else "postcodes"
    labels = {"address": "Address", "base_location": "Base", "service_area": f"Areas covered (towns, {zip_})",
              "areas_excluded": "Areas not covered", "service_radius": "Radius", "outside_area_action": "Outside the area",
              "outside_area_policy": "What they tell people outside the area"}
    rows = []
    for key in ("address",) + AREA_FIELDS:
        f = fields.get(key) or {}
        if f.get("value") in (None, "", []):
            continue
        rows.append({"key": key, "label": labels[key], "value": f["value"],
                     "source_url": f.get("source_url"), "origin": f.get("origin")})
    return rows


@router.post("/api/platform/orgs/{tenant_id}/suspend")
def suspend_org(tenant_id: str, body: SuspendIn, user=Depends(platform_admin)):
    _org(tenant_id)
    if body.suspended:
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"suspended": True, "suspended_reason": body.reason,
                                                            "suspended_at": db.now()}})
    else:
        db.tenants.update_one({"_id": tenant_id}, {"$unset": {"suspended": 1, "suspended_reason": 1, "suspended_at": 1}})
    audit(user, "org.suspend" if body.suspended else "org.unsuspend", tenant_id, {"reason": body.reason})
    return get_org(tenant_id, user)


@router.post("/api/platform/orgs/{tenant_id}/members")
def add_member(tenant_id: str, body: MemberIn, user=Depends(platform_admin)):
    _org(tenant_id)
    email = accounts.normal_email(body.email)
    if body.access == "set" and not accounts.users.find_one({"email": email}):
        accounts.check_new_password(body.password or "")
    u, person = _new_person(email, body.name, body, _org(tenant_id))
    accounts.add_member(tenant_id, u["_id"], body.role, invited_by=user["_id"])
    if body.role != "owner":    # a second person: switch team members on for them
        db.tenants.update_one({"_id": tenant_id, "team.multi_user": {"$ne": True}}, {"$set": {"team.multi_user": True}})
    audit(user, "org.member.add", tenant_id, {"email": email, "role": body.role, "access": None if person.get("existing") else body.access})
    return {**get_org(tenant_id, user), **person, "temp_password": person.get("temp_password")}


def _member(tenant_id, member_id):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant_id})
    if not m:
        raise HTTPException(404, "Not found")
    return m


def _last_owner(tenant_id, m):
    return m["role"] == "owner" and accounts.memberships.count_documents({"tenant_id": tenant_id, "role": "owner"}) <= 1


@router.patch("/api/platform/orgs/{tenant_id}/members/{member_id}")
def change_member(tenant_id: str, member_id: str, body: RoleIn, user=Depends(platform_admin)):
    m = _member(tenant_id, member_id)
    if body.role != "owner" and _last_owner(tenant_id, m):
        raise HTTPException(409, "An organisation needs at least one owner")
    accounts.memberships.update_one({"_id": member_id}, {"$set": {"role": body.role}})
    audit(user, "org.member.role", tenant_id, {"user_id": m["user_id"], "from": m["role"], "to": body.role})
    return get_org(tenant_id, user)


@router.delete("/api/platform/orgs/{tenant_id}/members/{member_id}")
def remove_member(tenant_id: str, member_id: str, user=Depends(platform_admin)):
    m = _member(tenant_id, member_id)
    if _last_owner(tenant_id, m):
        raise HTTPException(409, "An organisation needs at least one owner")
    accounts.memberships.delete_one({"_id": member_id})
    accounts.sessions.delete_many({"user_id": m["user_id"], "tenant_id": tenant_id})
    audit(user, "org.member.remove", tenant_id, {"user_id": m["user_id"], "role": m["role"]})
    return get_org(tenant_id, user)


@router.put("/api/platform/orgs/{tenant_id}/plan")
def set_org_plan(tenant_id: str, body: PlanSetIn, user=Depends(platform_admin)):
    """Change the plan by hand; `custom` makes a new enterprise plan just for this organisation."""
    _org(tenant_id)
    plan_id = body.plan_id
    if body.custom:
        p = plans.create({"features": plans.FEATURES, "limits": {}, **body.custom}, tenant_id=tenant_id)
        plan_id = p["_id"]
        audit(user, "plan.create_custom", plan_id, {"tenant_id": tenant_id, "price": p["price"]})
    if not plan_id:
        raise HTTPException(422, "Choose a plan")
    pe = coupons.parse_date(body.current_period_end) if body.current_period_end else None
    service.set_plan(tenant_id, plan_id, body.status, body.interval, pe, body.trial_days, user["_id"])
    audit(user, "org.plan", tenant_id, {"plan_id": plan_id, "status": body.status, "interval": body.interval})
    return get_org(tenant_id, user)


@router.put("/api/platform/orgs/{tenant_id}/overrides")
def set_org_overrides(tenant_id: str, body: OverridesIn, user=Depends(platform_admin)):
    o = service.set_overrides(tenant_id, body.model_dump(), user["_id"])
    audit(user, "org.overrides", tenant_id, o)
    return get_org(tenant_id, user)


@router.put("/api/platform/orgs/{tenant_id}/widget-footer")
def set_widget_footer(tenant_id: str, body: WidgetFooterIn, user=Depends(platform_admin)):
    """The line under this business's chat widget (an upsell): "Powered by Reyoz", their own text and link, or nothing.
    Platform admin only: businesses can't change it from their dashboard."""
    _org(tenant_id)
    text, url = " ".join(body.text.split())[:80], body.url.strip()
    if len(url) > 300:
        raise HTTPException(422, "That link is too long (300 characters at most)")
    if body.mode == "custom":
        if not text:
            raise HTTPException(422, "Enter the text to show under the chat")
        if url and not re.match(r"^https?://", url, re.I):
            if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I) and not re.match(r"^[^:/]+:\d", url):
                raise HTTPException(422, "Use a web address starting with https://")   # javascript:, mailto: ...
            url = "https://" + url
        host = (urlparse(url).hostname or "") if url else ""
        if url and (not re.match(r"^https?://[^\s<>\"']+$", url, re.I) or "." not in host):
            raise HTTPException(422, "That link doesn't look like a web address")
    f = {"mode": body.mode, "text": text if body.mode == "custom" else "", "url": url if body.mode == "custom" else ""}
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"widget_footer": f}})
    audit(user, "org.widget_footer", tenant_id, f)
    return get_org(tenant_id, user)


@router.post("/api/platform/orgs/{tenant_id}/credits")
def add_credit(tenant_id: str, body: CreditIn, user=Depends(platform_admin)):
    t = _org(tenant_id)
    cur = body.currency or entitlements.plan_of(t).get("currency") or "gbp"
    credits.add(tenant_id, body.amount_cents, cur, body.reason)
    audit(user, "org.credit", tenant_id, {"amount_cents": body.amount_cents, "currency": cur, "reason": body.reason})
    return get_org(tenant_id, user)


@router.get("/api/platform/orgs/{tenant_id}/referral-terms")
def get_org_terms(tenant_id: str, user=Depends(platform_admin)):
    t = _org(tenant_id)
    return out({"override": t.get("referral_terms"), "effective": referrals.effective_terms(t), "program": referrals.program()})


@router.put("/api/platform/orgs/{tenant_id}/referral-terms")
def put_org_terms(tenant_id: str, body: ScopedIn, user=Depends(platform_admin)):
    n = referrals.save_override(tenant_id, body.terms, body.apply_to, user["_id"])
    audit(user, "referral.override.set", tenant_id, {"terms": body.terms, "apply_to": body.apply_to, "updated": n})
    return {**get_org_terms(tenant_id, user), "updated_referrals": n}


@router.delete("/api/platform/orgs/{tenant_id}/referral-terms")
def delete_org_terms(tenant_id: str, apply_to: Scope, user=Depends(platform_admin)):
    _org(tenant_id)
    n = referrals.clear_override(tenant_id, apply_to)
    audit(user, "referral.override.clear", tenant_id, {"apply_to": apply_to, "updated": n})
    return {**get_org_terms(tenant_id, user), "updated_referrals": n}


# ---------- users ----------

def _user_row(u, orgs):
    return {**accounts.public_user(u), "disabled": bool(u.get("disabled")), "created_at": u.get("created_at"),
            "last_login_at": u.get("last_login_at"), "orgs": orgs.get(u["_id"], [])}


def _user_orgs(user_ids):
    ms = list(accounts.memberships.find({"user_id": {"$in": user_ids}}))
    names = {t["_id"]: t.get("name") for t in db.tenants.find({"_id": {"$in": [m["tenant_id"] for m in ms]}}, {"name": 1})}
    res = {}
    for m in ms:
        res.setdefault(m["user_id"], []).append({"tenant_id": m["tenant_id"], "name": names.get(m["tenant_id"]) or "",
                                                 "role": m["role"], "member_id": m["_id"]})
    return res


@router.get("/api/platform/users")
def list_users(q: str = "", limit: int = 200, user=Depends(platform_admin)):
    query = {}
    if q.strip():
        rx = re.compile(re.escape(q.strip()), re.I)
        query = {"$or": [{"email": rx}, {"name": rx}]}
    us = list(accounts.users.find(query, {"password_hash": 0}).sort("created_at", -1).limit(max(1, min(limit, 1000))))
    orgs = _user_orgs([u["_id"] for u in us])
    return out({"users": [_user_row(u, orgs) for u in us], "total": accounts.users.count_documents(query)})


@router.patch("/api/platform/users/{user_id}")
def patch_user(user_id: str, body: UserPatch, user=Depends(platform_admin)):
    u = accounts.users.find_one({"_id": user_id})
    if not u:
        raise HTTPException(404, "Not found")
    changes = body.model_dump(exclude_none=True)
    if user_id == user["_id"] and (changes.get("disabled") or changes.get("platform_admin") is False):
        raise HTTPException(409, "You can't disable yourself or remove your own platform admin access")
    if "name" in changes:
        changes["name"] = changes["name"].strip()
    if changes:
        accounts.users.update_one({"_id": user_id}, {"$set": changes})
    if changes.get("disabled"):
        accounts.end_all_sessions(user_id)
    audit(user, "user.update", user_id, changes)
    u = accounts.users.find_one({"_id": user_id})
    return out(_user_row(u, _user_orgs([user_id])))


@router.post("/api/platform/users/{user_id}/reset-password")
def reset_password(user_id: str, user=Depends(platform_admin)):
    """A new one-time password, shown once; they choose their own at the next login."""
    if not accounts.users.find_one({"_id": user_id}):
        raise HTTPException(404, "Not found")
    temp = "-".join(secrets.token_urlsafe(4) for _ in range(3))
    accounts.users.update_one({"_id": user_id}, {"$set": {"password_hash": accounts.hash_password(temp),
                                                         "must_change_password": True}})
    accounts.end_all_sessions(user_id)
    audit(user, "user.reset_password", user_id)
    return {"temp_password": temp}


# ---------- plans ----------

def _plan_row(p):
    return {**plans.public(p), "active": p.get("active", True), "custom": bool(p.get("custom")), "tenant_id": p.get("tenant_id"),
            "sort": p.get("sort"), "provider_price_ids": p.get("provider_price_ids") or {}, "in_use": plans.in_use(p["_id"]),
            "updated_at": p.get("updated_at")}


@router.get("/api/platform/plans")
def list_plans(user=Depends(platform_admin)):
    rows = list(store.plans.find().sort([("custom", 1), ("sort", 1), ("price.month", 1)]))
    return out({"plans": [_plan_row(p) for p in rows], "feature_labels": plans.FEATURE_LABELS,
                "limit_labels": plans.LIMIT_LABELS, "trial": {"plan_id": plans.TRIAL_PLAN, "days": plans.TRIAL_DAYS},
                "intro_offer": plans.INTRO_OFFER["description"]})


@router.post("/api/platform/plans")
def create_plan(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    p = plans.create(body, tenant_id=body.get("tenant_id") or None)
    audit(user, "plan.create", p["_id"], {"name": p["name"], "price": p["price"]})
    site_snapshot.refresh()   # the landing page shows prices from the snapshot
    return out(_plan_row(p))


@router.put("/api/platform/plans/{plan_id}")
def update_plan(plan_id: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    p = store.plans.find_one({"_id": plan_id})
    if not p:
        raise HTTPException(404, "Not found")
    fields = plans.clean(body, partial=True)
    sets = {**fields, "updated_at": db.now()}
    unset = {}
    if "price" in fields and fields["price"] != p["price"] or "currency" in fields and fields["currency"] != p.get("currency"):
        unset["provider_auto"] = 1     # prices made on the fly at Stripe/Paddle are for the old amount
    store.plans.update_one({"_id": plan_id}, {"$set": sets, **({"$unset": unset} if unset else {})})
    entitlements.invalidate(plan_id=plan_id)
    if "limits" in fields:
        for t in db.tenants.find({"billing.plan_id": plan_id}, {"_id": 1}):
            entitlements.sync_seats(t["_id"])
    audit(user, "plan.update", plan_id, {k: v for k, v in fields.items()})
    site_snapshot.refresh()   # the landing page shows prices from the snapshot
    return out(_plan_row(store.plans.find_one({"_id": plan_id})))


@router.delete("/api/platform/plans/{plan_id}")
def delete_plan(plan_id: str, user=Depends(platform_admin)):
    """Archive when any business uses it (or ever did, per billing events); delete otherwise."""
    p = store.plans.find_one({"_id": plan_id})
    if not p:
        raise HTTPException(404, "Not found")
    if plans.in_use(plan_id) or store.billing_events.find_one({"details.plan_id": plan_id}):
        store.plans.update_one({"_id": plan_id}, {"$set": {"active": False, "updated_at": db.now()}})
        audit(user, "plan.archive", plan_id)
        site_snapshot.refresh()   # the landing page shows prices from the snapshot
        return {"archived": True}
    store.plans.delete_one({"_id": plan_id})
    entitlements.invalidate(plan_id=plan_id)
    audit(user, "plan.delete", plan_id)
    site_snapshot.refresh()   # the landing page shows prices from the snapshot
    return {"deleted": True}


# ---------- coupons ----------

def _coupon_row(c):
    return {**{k: v for k, v in c.items() if k != "provider_ids"}, "id": c["_id"],
            "synced": sorted((c.get("provider_ids") or {}).keys()), "summary": coupons.describe(c)}


@router.get("/api/platform/coupons")
def list_coupons(q: str = "", batch: str = "", user=Depends(platform_admin)):
    query = {}
    if q.strip():
        query["$or"] = [{"code": re.compile(re.escape(q.strip()), re.I)}, {"description": re.compile(re.escape(q.strip()), re.I)}]
    if batch:
        query["batch"] = batch
    rows = list(store.coupons.find(query).sort("created_at", -1).limit(2000))
    return out({"coupons": [_coupon_row(c) for c in rows]})


@router.get("/api/platform/coupons/{coupon_id}")
def get_coupon(coupon_id: str, user=Depends(platform_admin)):
    c = store.coupons.find_one({"_id": coupon_id})
    if not c:
        raise HTTPException(404, "Not found")
    reds = list(store.coupon_redemptions.find({"coupon_id": coupon_id}).sort("at", -1))
    names = {t["_id"]: t.get("name") for t in db.tenants.find(
        {"_id": {"$in": [r["tenant_id"] for r in reds] + (c.get("issued_to") or [])}}, {"name": 1})}
    return out({**_coupon_row(c), "redemptions": [{**r, "name": names.get(r["tenant_id"])} for r in reds],
                "issued_to_orgs": [{"id": t, "name": names.get(t) or t} for t in c.get("issued_to") or []]})


@router.post("/api/platform/coupons")
def create_coupon(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    c = coupons.create(body, user["_id"])
    audit(user, "coupon.create", c["_id"], {"code": c["code"], "kind": c["kind"], "value": c["value"]})
    return out(_coupon_row(c))


@router.post("/api/platform/coupons/bulk")
def bulk_coupons(body: BulkIn, user=Depends(platform_admin)):
    batch, made = coupons.bulk(body.count, body.prefix, body.terms, user["_id"])
    audit(user, "coupon.bulk", batch, {"count": len(made), "prefix": body.prefix})
    return {"batch": batch, "codes": [c["code"] for c in made]}


@router.patch("/api/platform/coupons/{coupon_id}")
def patch_coupon(coupon_id: str, body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    c = store.coupons.find_one({"_id": coupon_id})
    if not c:
        raise HTTPException(404, "Not found")
    editable = {k: body[k] for k in ("description", "active", "max_redemptions", "expires_at", "plan_ids") if k in body}
    if c.get("redeemed_count") or c.get("provider_ids"):
        pass    # what it gives can't change once used or synced; only these fields
    else:
        editable.update({k: body[k] for k in ("kind", "value", "currency", "duration", "duration_months") if k in body})
    fields = coupons.clean({**c, **editable}, partial=True)
    fields = {k: v for k, v in fields.items() if k in editable}
    if "issued_to" in body:
        fields["issued_to"] = [str(t) for t in body["issued_to"] or []]
    store.coupons.update_one({"_id": coupon_id}, {"$set": fields})
    audit(user, "coupon.update", coupon_id, {k: v for k, v in fields.items()})
    return get_coupon(coupon_id, user)


@router.delete("/api/platform/coupons/{coupon_id}")
def delete_coupon(coupon_id: str, user=Depends(platform_admin)):
    """Deactivate when it's been used (keeps the history); delete otherwise."""
    c = store.coupons.find_one({"_id": coupon_id})
    if not c:
        raise HTTPException(404, "Not found")
    if c.get("redeemed_count"):
        store.coupons.update_one({"_id": coupon_id}, {"$set": {"active": False}})
        audit(user, "coupon.deactivate", coupon_id, {"code": c["code"]})
        return {"deactivated": True}
    store.coupons.delete_one({"_id": coupon_id})
    audit(user, "coupon.delete", coupon_id, {"code": c["code"]})
    return {"deleted": True}


@router.post("/api/platform/coupons/{coupon_id}/issue")
def issue_coupon(coupon_id: str, body: IssueIn, user=Depends(platform_admin)):
    c = store.coupons.find_one({"_id": coupon_id})
    if not c:
        raise HTTPException(404, "Not found")
    ids, sent = coupons.issue(c, body.tenant_ids, user["_id"], body.message)
    audit(user, "coupon.issue", coupon_id, {"code": c["code"], "tenant_ids": ids, "notifications": sent})
    return {**get_coupon(coupon_id, user), "notified": sent}


# ---------- referrals ----------

@router.get("/api/platform/referrals/program")
def get_program(user=Depends(platform_admin)):
    p = referrals.program()
    return out({**p, "preview": referrals.describe(p)})


@router.put("/api/platform/referrals/program")
def put_program(body: ScopedIn, user=Depends(platform_admin)):
    p, n = referrals.save_program(body.terms, body.apply_to, user["_id"])
    audit(user, "referral.program", "referrals", {"terms": body.terms, "apply_to": body.apply_to,
                                                  "version": p["version"], "updated": n})
    return out({**p, "preview": referrals.describe(p), "updated_referrals": n})


@router.get("/api/platform/referrals")
def list_referrals(status: str = "", referrer: str = "", user=Depends(platform_admin)):
    q = {}
    if status:
        q["status"] = status
    if referrer:
        q["referrer_tenant_id"] = referrer
    rows = list(store.referrals.find(q).sort("created_at", -1).limit(1000))
    ids = {r["referrer_tenant_id"] for r in rows} | {r["referee_tenant_id"] for r in rows}
    names = {t["_id"]: t.get("name") for t in db.tenants.find({"_id": {"$in": list(ids)}}, {"name": 1})}
    overrides = [{"id": t["_id"], "name": t.get("name"), "terms": t["referral_terms"]}
                 for t in db.tenants.find({"referral_terms": {"$exists": True}}, {"name": 1, "referral_terms": 1})]
    return out({"referrals": [{**r, "referrer_name": names.get(r["referrer_tenant_id"]),
                               "referee_name": names.get(r["referee_tenant_id"]),
                               "reward_text": referrals.reward_text(r)} for r in rows],
                "overrides": overrides})


@router.post("/api/platform/referrals/{referral_id}/status")
def set_referral_status(referral_id: str, body: ReferralStatusIn, user=Depends(platform_admin)):
    r = store.referrals.find_one({"_id": referral_id})
    if not r:
        raise HTTPException(404, "Not found")
    now, prev = db.now(), r["status"]
    if body.status == "void":
        store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "void", "voided_at": now}})
    elif body.status == "converted":
        store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "converted", "converted_at": r.get("converted_at") or now}})
        if body.give_reward:
            referrals.reward(store.referrals.find_one({"_id": referral_id}))
    else:
        store.referrals.update_one({"_id": referral_id}, {"$set": {"converted_at": r.get("converted_at") or now}})
        r = store.referrals.find_one({"_id": referral_id})
        r = referrals.reward(r, force=True) if body.give_reward and not r.get("referrer_reward") else r
        if r["status"] != "rewarded":
            store.referrals.update_one({"_id": referral_id}, {"$set": {"status": "rewarded", "rewarded_at": now}})
    audit(user, "referral.status", referral_id, {"from": prev, "to": body.status, "give_reward": body.give_reward})
    return out(store.referrals.find_one({"_id": referral_id}))


# ---------- provider + audit ----------

@router.get("/api/platform/billing/provider")
def provider_status(user=Depends(platform_admin)):
    return providers.status()


class ProviderIn(BaseModel):
    active: str


@router.put("/api/platform/billing/provider")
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


@router.put("/api/platform/billing/retired")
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


@router.get("/api/platform/audit")
def audit_log(limit: int = 100, user=Depends(platform_admin)):
    return out({"entries": list(store.platform_audit.find().sort("at", -1).limit(max(1, min(limit, 1000))))})


@router.get("/api/platform/events")
def billing_events(request: Request, limit: int = 100, user=Depends(platform_admin)):
    return out({"events": list(store.billing_events.find().sort("at", -1).limit(max(1, min(limit, 1000))))})


# ---------- questions (app/questions.py) ----------

# ---------- the assistant's identity (app/identity.py) ----------

@router.get("/api/platform/identity")
def get_identity(user=Depends(platform_admin)):
    from .. import identity
    p = identity.policy()
    return out({**p, "is_default": p["updated_at"] is None, "placeholders": ["{me}", "{assistant_name}", "{business_name}", "{platform}", "{value}"]})


@router.put("/api/platform/identity")
def put_identity(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    from .. import identity
    try:
        identity.save_policy(body.get("items"), user["_id"])
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit(user, "identity.update", "identity", {"items": [i.get("key") for i in body.get("items") or []]})
    return get_identity(user)


@router.post("/api/platform/identity/reset")
def reset_identity(user=Depends(platform_admin)):
    from .. import identity
    identity.reset_policy()
    audit(user, "identity.reset", "identity", {})
    return get_identity(user)


# ---------- business facts: topics callers ask that no profile field covers (app/business_facts.py) ----------

@router.get("/api/platform/business-facts")
def get_business_facts(user=Depends(platform_admin)):
    from .. import business_facts
    p = business_facts.policy()
    return out({**p, "is_default": p["updated_at"] is None, "placeholders": ["{value}"]})


@router.put("/api/platform/business-facts")
def put_business_facts(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    from .. import business_facts
    try:
        business_facts.save_policy(body.get("items"), user["_id"])
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit(user, "business_facts.update", "business_facts", {"items": [i.get("key") for i in body.get("items") or []]})
    return get_business_facts(user)


@router.post("/api/platform/business-facts/reset")
def reset_business_facts(user=Depends(platform_admin)):
    from .. import business_facts
    business_facts.reset_policy()
    audit(user, "business_facts.reset", "business_facts", {})
    return get_business_facts(user)


@router.get("/api/platform/questions")
def get_questions(user=Depends(platform_admin)):
    from .. import questions
    from ..industry.fields import field_text
    p = questions.policy()
    return out({
        "caller": [{"key": k, "text": questions.builtin_text(k), "status": s} for k, s in p["caller"].items()],
        "knowledge": [{"key": k, "label": field_text(k, "uk")[0], "status": s} for k, s in p["knowledge"].items()],
        "locked": ["name", "phone"], "updated_at": p["updated_at"]})


@router.put("/api/platform/questions")
def put_questions(body: dict[str, Any] = Body(...), user=Depends(platform_admin)):
    from .. import questions
    try:
        questions.save_policy(body.get("caller"), body.get("knowledge"), user["_id"])
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit(user, "questions.update", "questions", {"caller": body.get("caller"), "knowledge": body.get("knowledge")})
    return get_questions(user)


# ---------- voice cloning & AI hardware engine ----------

@router.get("/api/platform/voice-engine")
def get_voice_engine(user=Depends(platform_admin)):
    from ..voice import clone, f5_clone
    cfg = clone.platform_settings()
    hw = f5_clone.hardware_info()
    return out({
        "engine": cfg["engine"],
        "device": cfg["device"],
        "openvoice_tau": cfg["openvoice_tau"],
        "f5_nfe_steps": cfg["f5_nfe_steps"],
        "enforce_gender": cfg["enforce_gender"],
        "hardware": hw,
        "engines": [
            {
                "id": "f5-tts",
                "name": "F5-TTS (Studio Zero-Shot Diffusion)",
                "description": "Studio-grade, pixel-perfect voice cloning. Matches cadence, rhythm, breathing, and pitch inflections.",
                "available": f5_clone.available(),
                "accelerated": hw["mps_available"] or hw["cuda_available"],
            },
            {
                "id": "openvoice",
                "name": "OpenVoice v2 + Kokoro (Timbre Converter)",
                "description": "Fast CPU timbre conversion. Kokoro base voice with pitch-matched tone-color transfer.",
                "available": (clone.MODEL_DIR / "ov_ref_enc.onnx").exists(),
                "accelerated": False,
            }
        ]
    })


class VoiceEngineIn(BaseModel):
    engine: str | None = None
    device: str | None = None
    openvoice_tau: float | None = Field(None, ge=0.0, le=1.0)
    f5_nfe_steps: int | None = Field(None, ge=8, le=64)
    enforce_gender: bool | None = None


@router.put("/api/platform/voice-engine")
def put_voice_engine(body: VoiceEngineIn, user=Depends(platform_admin)):
    from ..voice import clone
    updates = {}
    if body.engine is not None:
        if body.engine not in ("f5-tts", "openvoice", "auto"):
            raise HTTPException(422, "Unknown voice engine")
        updates["engine"] = body.engine
    if body.device is not None:
        if body.device not in ("auto", "mps", "cuda", "cpu"):
            raise HTTPException(422, "Unknown compute device")
        updates["device"] = body.device
    if body.openvoice_tau is not None:
        updates["openvoice_tau"] = body.openvoice_tau
    if body.f5_nfe_steps is not None:
        updates["f5_nfe_steps"] = body.f5_nfe_steps
    if body.enforce_gender is not None:
        updates["enforce_gender"] = body.enforce_gender

    if updates:
        updates["updated_at"] = db.now()
        updates["updated_by"] = user["_id"]
        db.platform_settings.update_one({"_id": "voice_engine"}, {"$set": updates}, upsert=True)
        audit(user, "voice_engine.update", "platform", updates)
        clone.warm()
    return get_voice_engine(user)



# ---------- phone calls (Twilio) ----------

class TwilioIn(BaseModel):
    account_sid: str = Field("", max_length=64)
    auth_token: str = Field("", max_length=128)     # blank: keep the saved one


class AssignIn(BaseModel):
    number: str = Field(..., max_length=20)
    tenant_id: str | None = Field(None, max_length=64)   # None: free the number


def _twilio_view():
    from ..voice import twilio
    doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    sid, token = twilio.creds()
    src = "saved" if doc.get("account_sid") and token and sid == doc.get("account_sid") else "env" if sid else None
    numbers = twilio.list_numbers() if sid and token else None
    owners = {t["telephony"]["phone_number"]: {"id": t["_id"], "name": t.get("name"), "enabled": bool(t["telephony"].get("enabled"))}
              for t in db.tenants.find({"telephony.phone_number": {"$nin": [None, ""]}}, {"name": 1, "telephony": 1})}
    hook = twilio.public_url("/api/twilio/voice")
    return {"configured": bool(sid and token), "source": src, "account_sid": sid or "",
            "token_hint": ("•" * 8 + token[-4:]) if token else "", "account_name": doc.get("account_name"),
            "webhook_url": hook, "status_callback_url": twilio.public_url("/api/twilio/status"),
            "numbers": None if numbers is None else [{**n, "connected": n["voice_url"] == hook, "business": owners.get(n["number"])}
                                                     for n in numbers],
            "businesses": [{"id": t["_id"], "name": t.get("name")} for t in db.tenants.find(
                {"deletion": {"$exists": False}}, {"name": 1}).sort("name", 1).limit(500)]}


@router.get("/api/platform/twilio")
def get_twilio(user=Depends(platform_admin)):
    return _twilio_view()


@router.put("/api/platform/twilio")
def put_twilio(body: TwilioIn, user=Depends(platform_admin)):
    """Save the Twilio account (checked with Twilio first). The auth token is stored encrypted and never sent back."""
    from ..voice import twilio
    sid = body.account_sid.strip()
    if not sid:                                     # remove: back to .env (if set)
        db.platform_settings.delete_one({"_id": "twilio"})
        twilio.forget_creds()
        audit(user, "twilio.remove", "twilio")
        return _twilio_view()
    if not re.fullmatch(r"AC[0-9a-fA-F]{32}", sid):
        raise HTTPException(422, "The Account SID starts with AC and is 34 characters long")
    doc = db.platform_settings.find_one({"_id": "twilio"}) or {}
    token = body.auth_token.strip() or (twilio._unseal(doc.get("auth_token_sealed")) if doc.get("account_sid") == sid else None)
    if not token:
        raise HTTPException(422, "Enter the Auth Token")
    ok, name = twilio.check_account(sid, token)
    if not ok:
        raise HTTPException(422, name)
    db.platform_settings.update_one({"_id": "twilio"}, {"$set": {
        "account_sid": sid, "auth_token_sealed": twilio.seal(token), "account_name": name,
        "updated_at": db.now(), "updated_by": user["_id"]}}, upsert=True)
    twilio.forget_creds()
    audit(user, "twilio.save", "twilio", {"account_sid": sid})
    return _twilio_view()


@router.post("/api/platform/twilio/assign")
def assign_twilio_number(body: AssignIn, user=Depends(platform_admin)):
    """Give a Twilio number to a business (or take it back) and point the number at this server."""
    from ..voice import twilio
    number = body.number.strip()
    if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
        raise HTTPException(422, "Not a phone number")
    if not any(n["number"] == number for n in (twilio.list_numbers() or [])):
        raise HTTPException(404, "That number isn't in the Twilio account")
    db.tenants.update_many({"telephony.phone_number": number},
                           {"$set": {"telephony.phone_number": None, "telephony.enabled": False, "telephony.webhooks_set": False}})
    if body.tenant_id:
        t = db.tenants.find_one({"_id": body.tenant_id})
        if not t:
            raise HTTPException(404, "No such business")
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"telephony.provider": "twilio", "telephony.phone_number": number,
                                                          "telephony.enabled": True}})
        ok = twilio.connect_number(db.tenants.find_one({"_id": t["_id"]}))
        db.tenants.update_one({"_id": t["_id"]}, {"$set": {"telephony.webhooks_set": bool(ok)}})
        if not ok:
            raise HTTPException(502, "Assigned, but Twilio didn't accept the webhook change. Try again in a moment.")
    audit(user, "twilio.assign", number, {"tenant_id": body.tenant_id})
    return _twilio_view()
