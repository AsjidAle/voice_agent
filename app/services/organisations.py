"""Organisations (businesses) as the platform admin runs them: the list, one organisation in full, creating and
deleting them, their people, plan, limits, credit and referral terms.

Every change is written to the platform audit log and answers with the organisation as it now is (_changed), so the
platform admin's screen always shows the result of what was just done.
"""
import re
from datetime import timedelta
from urllib.parse import urlparse

from app.services import accounts
from app.models import business_categories, db
from app.utils import config
from app.http.controllers.base import ApiError, NotFound
from app.services.billing import coupons, credits, entitlements, referrals, service
from app.models import plans, billing_store as store
from app.utils.common import audit, find_or_404, out
from app.services.knowledge import start_job
from app.services.tenants import new_tenant, website_and_domains


def get(tenant_id):
    """The organisation, or 404."""
    return find_or_404(db.tenants, tenant_id, "Organisation not found")


def _changed(admin, action, tenant_id, details=None):
    """After a change: the audit log, then the organisation as it now is."""
    audit(admin, action, tenant_id, details)
    return view(tenant_id)


def owners_of(tenant_ids):
    ms = list(accounts.memberships.find({"tenant_id": {"$in": tenant_ids}}))
    us = {u["_id"]: u for u in accounts.users.find({"_id": {"$in": [m["user_id"] for m in ms]}}, {"email": 1})}
    out_ = {}
    for m in ms:
        e = out_.setdefault(m["tenant_id"], {"owners": [], "members": 0})
        e["members"] += 1
        if m["role"] == "owner" and m["user_id"] in us:
            e["owners"].append(us[m["user_id"]]["email"])
    return out_


def row(t, people):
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


def new_person(email, name, body, tenant):
    """-> (user, info for the admin). A person who already has an account just joins: their password stays theirs."""
    u = accounts.users.find_one({"email": email})
    if u:
        return u, {"email": email, "existing": True}
    u, extra = accounts.create_user_for(email, name, body.access, body.password, body.require_change)
    info = {"email": email, "existing": False, "access": body.access, "temp_password": extra.get("temp_password")}
    if body.access == "set":
        info["require_change"] = bool(body.require_change)
    if extra.get("link"):
        from app.utils import email_template
        from app.services import notify
        first = (name or "").split(" ")[0]
        text = (f"Hi{' ' + first if first else ''},\n\nYour {config.BRAND_NAME} account for {tenant.get('name') or 'your business'} is ready. "
                f"Choose your password here (the link works once, for {accounts.SETUP_LINK_DAYS} days):\n\nSet my password: {extra['link']}\n\n"
                f"Then sign in at {config.PUBLIC_URL.rstrip('/')}/login with {email}.\n\n{config.BRAND_NAME}")
        notify.send(tenant, "email", email, f"Your {config.BRAND_NAME} account is ready",
                    text, html=email_template.render(f"Your {config.BRAND_NAME} account is ready", text, label="Welcome", number=accounts.customer_number(u)), kind="account")
        info["emailed"] = True
    return u, info


def _location(tenant_id, t):
    """Where the business is and works, as its website said (the scraper). For the platform admin only: the
    owner isn't asked about it and the assistant doesn't use it (the team confirms each caller's address)."""
    from app.models.industry.fields import AREA_FIELDS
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



# ---------- the list and one organisation ----------

def list_orgs(q="", plan="", status="", limit=100, offset=0):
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
    people = owners_of([t["_id"] for t in rows])
    return out({"orgs": [row(t, people) for t in rows], "total": total})


def view(tenant_id):
    """One organisation in full: people, billing, usage, credit, referrals, widget footer and location."""
    t = get(tenant_id)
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
        "org": {**row(t, owners_of([tenant_id])), "suspended_reason": t.get("suspended_reason"),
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
        "assistant_name": (lambda: (__import__("app.services.identity", fromlist=["assistant_name"]).assistant_name(t) or None))(),
        "category": business_categories.for_tenant(t)["key"],
        "categories": [{"key": c["key"], "name": c["name"], "questions": c["questions"]}
                       for c in business_categories.all_categories()["items"]],
        "chat_memory_hours": entitlements.chat_memory_hours(t),
        "location": _location(tenant_id, t),
        "demo_origin": _demo_origin(t),
    })


def _demo_origin(tenant):
    security = tenant.get("security") or {}
    origin, expires = security.get("demo_origin"), security.get("demo_origin_expires_at")
    return {"origin": origin, "expires_at": expires} if origin and expires and expires > db.now() else None


def set_demo_origin(tenant_id, origin, expires_minutes, admin):
    """Temporarily allow one exact website origin for a platform-admin-recorded demo."""
    tenant = get(tenant_id)
    expires = db.now() + timedelta(minutes=expires_minutes)
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"security.demo_origin": origin,
                                                          "security.demo_origin_expires_at": expires}})
    from app.http.middlewares.asgi import invalidate_widget_tenant_cache
    invalidate_widget_tenant_cache(tenant["public_key"])
    return _changed(admin, "org.demo_origin.set", tenant_id, {"origin": origin, "expires_minutes": expires_minutes})


def clear_demo_origin(tenant_id, admin):
    tenant = get(tenant_id)
    db.tenants.update_one({"_id": tenant_id}, {"$unset": {"security.demo_origin": "",
                                                           "security.demo_origin_expires_at": ""}})
    from app.http.middlewares.asgi import invalidate_widget_tenant_cache
    invalidate_widget_tenant_cache(tenant["public_key"])
    return _changed(admin, "org.demo_origin.clear", tenant_id)


# ---------- view as a business ----------

def impersonate(tenant_id, user_id, admin, hours):
    """A short dashboard session for one business, seen as one of its people. Recorded in the audit log."""
    t = find_or_404(db.tenants, tenant_id, "No such organisation")
    m = accounts.memberships.find_one({"tenant_id": t["_id"], **({"user_id": user_id} if user_id else {"role": "owner"})})
    if user_id and not m:
        raise NotFound("That person isn't in this organisation")
    target = accounts.users.find_one({"_id": m["user_id"]}) if m else None
    if target and accounts.is_platform_owner(target) and not accounts.is_platform_owner(admin):
        raise ApiError("You can't view as the main platform admin. Choose another person in this business.", 403)
    token = accounts.new_session(target["_id"] if target else admin["_id"], t["_id"], hours=hours,
                                 impersonated_by=admin["_id"], impersonated_role=m["role"] if m else "owner")
    audit(admin, "org.impersonate", t["_id"], {"as": target["email"] if target else "(business, no login)",
                                               "role": m["role"] if m else "owner"})
    return {"token": token, "as": target["email"] if target else None, "org": t.get("name"), "hours": hours}


# ---------- creating and deleting ----------

def create(body, admin):
    """A new business with its owner. A blank website means no crawl (set it later in the dashboard)."""
    email = body.owner_email
    website, domains = website_and_domains(body.website)
    # the sk_ key isn't shown: the owner logs in with email
    tenant, _key = new_tenant(body.name.strip(), website, domains, body.region, created_by=admin["_id"])
    db.tenants.insert_one(tenant)
    try:
        u, owner = new_person(email, body.owner_name, body, tenant)
    except Exception:
        db.tenants.delete_one({"_id": tenant["_id"]})
        raise
    accounts.add_member(tenant["_id"], u["_id"], "owner", invited_by=admin["_id"])
    from app.services.billing import hooks
    hooks.on_tenant_created(tenant)
    if body.plan_id:
        service.set_plan(tenant["_id"], body.plan_id, "active", user_id=admin["_id"])
    job_id, message = start_job(tenant["_id"], "start_crawl") if website else (None, None)
    audit(admin, "org.create", tenant["_id"], {"name": tenant["name"], "owner": email, "plan_id": body.plan_id,
                                               "access": None if owner.get("existing") else body.access})
    return out({"org": row(get(tenant["_id"]), owners_of([tenant["_id"]])), "owner": owner,
                "job_id": job_id, "message": message})


def _deletion(fn, *args):
    """Run an org_deletion step; its refusals become API errors with the same words and status."""
    from app.services import org_deletion
    try:
        return fn(*args)
    except org_deletion.DeletionError as e:
        raise ApiError(str(e), e.status)


def delete(tenant_id, confirm_name, key, admin, ip, now=False):
    """Erase a business now (now=True, a hard delete) or schedule its deletion (a grace period to Restore in).
    Confirmed with the deletion key, or the admin's password when no key is set (app/org_deletion.py)."""
    from app.services import org_deletion
    try:
        rec = _deletion(org_deletion.schedule, tenant_id, confirm_name, key, admin, ip, now)
    except ApiError as e:
        audit(admin, "org.delete.refused", tenant_id, {"reason": str(e.detail)[:200], "ip": ip})
        raise
    erased = now or org_deletion.grace_days() == 0
    audit(admin, "org.erase" if erased else "org.delete", tenant_id, {"purge_at": rec["purge_at"], "ip": ip})
    return out({"purge_at": rec["purge_at"], "erased": erased})


def erase(tenant_id, confirm_name, key, admin, ip):
    """Erase a business that's scheduled for deletion now, without waiting for its grace period to end."""
    from app.services import org_deletion
    try:
        n = _deletion(org_deletion.erase_now, tenant_id, confirm_name, key, admin, ip)
    except ApiError as e:
        audit(admin, "org.erase.refused", tenant_id, {"reason": str(e.detail)[:200], "ip": ip})
        raise
    audit(admin, "org.erase", tenant_id, {"records": n, "ip": ip})
    return out({"erased": True})


def restore(tenant_id, admin):
    from app.services import org_deletion
    _deletion(org_deletion.restore, tenant_id)
    return _changed(admin, "org.restore", tenant_id)


def suspend(tenant_id, suspended, reason, admin):
    get(tenant_id)
    if suspended:
        db.tenants.update_one({"_id": tenant_id}, {"$set": {"suspended": True, "suspended_reason": reason, "suspended_at": db.now()}})
    else:
        db.tenants.update_one({"_id": tenant_id}, {"$unset": {"suspended": 1, "suspended_reason": 1, "suspended_at": 1}})
    return _changed(admin, "org.suspend" if suspended else "org.unsuspend", tenant_id, {"reason": reason})


# ---------- people ----------

def _member(tenant_id, member_id):
    m = accounts.memberships.find_one({"_id": member_id, "tenant_id": tenant_id})
    if not m:
        raise NotFound("Not found")
    return m


def _keep_an_owner(tenant_id, m):
    """Refuse a change that would leave the organisation with no owner."""
    if m["role"] == "owner" and accounts.memberships.count_documents({"tenant_id": tenant_id, "role": "owner"}) <= 1:
        raise ApiError("An organisation needs at least one owner", 409)


def add_member(tenant_id, body, admin):
    tenant = get(tenant_id)
    email = body.email
    if body.access == "set" and not accounts.users.find_one({"email": email}):
        accounts.check_new_password(body.password or "")
    u, person = new_person(email, body.name, body, tenant)
    accounts.add_member(tenant_id, u["_id"], body.role, invited_by=admin["_id"])
    if body.role != "owner":    # a second person: switch team members on for them
        db.tenants.update_one({"_id": tenant_id, "team.multi_user": {"$ne": True}}, {"$set": {"team.multi_user": True}})
    org = _changed(admin, "org.member.add", tenant_id,
                   {"email": email, "role": body.role, "access": None if person.get("existing") else body.access})
    return {**org, **person, "temp_password": person.get("temp_password")}


def _not_the_owner(m, admin):
    """Only the main platform admin changes or removes their own place in a business."""
    if accounts.is_platform_owner(m["user_id"]) and not accounts.is_platform_owner(admin):
        raise ApiError("This is the main platform admin's account: only they can change it.", 403)


def change_member(tenant_id, member_id, role, admin):
    m = _member(tenant_id, member_id)
    _not_the_owner(m, admin)
    if role != "owner":
        _keep_an_owner(tenant_id, m)
    accounts.memberships.update_one({"_id": member_id}, {"$set": {"role": role}})
    return _changed(admin, "org.member.role", tenant_id, {"user_id": m["user_id"], "from": m["role"], "to": role})


def remove_member(tenant_id, member_id, admin):
    m = _member(tenant_id, member_id)
    _not_the_owner(m, admin)
    _keep_an_owner(tenant_id, m)
    accounts.memberships.delete_one({"_id": member_id})
    accounts.sessions.delete_many({"user_id": m["user_id"], "tenant_id": tenant_id})
    return _changed(admin, "org.member.remove", tenant_id, {"user_id": m["user_id"], "role": m["role"]})


# ---------- plan, limits, widget footer, credit ----------

def set_plan(tenant_id, body, admin):
    """Change the plan by hand; `custom` makes a new enterprise plan just for this organisation."""
    get(tenant_id)
    plan_id = body.plan_id
    if body.custom:
        p = plans.create({"features": plans.FEATURES, "limits": {}, **body.custom}, tenant_id=tenant_id)
        plan_id = p["_id"]
        audit(admin, "plan.create_custom", plan_id, {"tenant_id": tenant_id, "price": p["price"]})
    pe = coupons.parse_date(body.current_period_end) if body.current_period_end else None
    service.set_plan(tenant_id, plan_id, body.status, body.interval, pe, body.trial_days, admin["_id"])
    return _changed(admin, "org.plan", tenant_id, {"plan_id": plan_id, "status": body.status, "interval": body.interval})


def set_overrides(tenant_id, overrides, admin):
    o = service.set_overrides(tenant_id, overrides, admin["_id"])
    return _changed(admin, "org.overrides", tenant_id, o)


def set_category(tenant_id, key, admin):
    """The kind of business this is (Platform admin -> Business categories): the widget suggests its questions."""
    get(tenant_id)
    if not business_categories.exists(key):
        raise ApiError("That category doesn't exist any more. Reload the page.", 422)
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"category": key}})
    return _changed(admin, "org.category", tenant_id, {"category": key})


def set_region(tenant_id, region, admin):
    """UK or US: currency, spellings, postcodes or ZIP codes. The business picks it at sign-up; after that only the
    platform admin changes it, here."""
    get(tenant_id)
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"region": region}})
    return _changed(admin, "org.region", tenant_id, {"region": region})


def set_widget_footer(tenant_id, mode, text, url, admin):
    """The line under this business's chat widget (an upsell): "Powered by Reyoz", their own text and link, or nothing.
    Platform admin only: businesses can't change it from their dashboard."""
    get(tenant_id)
    f = {"mode": mode, "text": text if mode == "custom" else "", "url": url if mode == "custom" else ""}
    db.tenants.update_one({"_id": tenant_id}, {"$set": {"widget_footer": f}})
    return _changed(admin, "org.widget_footer", tenant_id, f)


def set_assistant_name(tenant_id, name, admin):
    """Set this business's assistant name. Platform admin only."""
    from app.http.controllers.base import invalid_input
    from app.services import identity
    get(tenant_id)
    cleaned = (name or "").strip() or None
    with invalid_input():
        identity.set_assistant_name(tenant_id, cleaned)
    return _changed(admin, "org.assistant_name", tenant_id, {"assistant_name": cleaned})


def add_credit(tenant_id, amount_cents, currency, reason, admin):
    t = get(tenant_id)
    cur = currency or entitlements.plan_of(t).get("currency") or "gbp"
    credits.add(tenant_id, amount_cents, cur, reason)
    return _changed(admin, "org.credit", tenant_id, {"amount_cents": amount_cents, "currency": cur, "reason": reason})


# ---------- referral terms for one organisation ----------

def referral_terms(tenant_id):
    t = get(tenant_id)
    return out({"override": t.get("referral_terms"), "effective": referrals.effective_terms(t), "program": referrals.program()})


def set_referral_terms(tenant_id, terms, apply_to, admin):
    n = referrals.save_override(tenant_id, terms, apply_to, admin["_id"])
    audit(admin, "referral.override.set", tenant_id, {"terms": terms, "apply_to": apply_to, "updated": n})
    return {**referral_terms(tenant_id), "updated_referrals": n}


def clear_referral_terms(tenant_id, apply_to, admin):
    get(tenant_id)
    n = referrals.clear_override(tenant_id, apply_to)
    audit(admin, "referral.override.clear", tenant_id, {"apply_to": apply_to, "updated": n})
    return {**referral_terms(tenant_id), "updated_referrals": n}
