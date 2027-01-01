"""The platform admin's overview: headline numbers, and the insights below them (what needs attention, the funnel,
revenue and usage), computed in one pass over the organisations. Read only."""
from datetime import timedelta

from app.services import accounts
from app.utils import config
from app.models import db
from app.services.billing import entitlements, providers, service
from app.models import billing_store as store
from app.utils.common import out
from app.services.organisations import row as org_row
from app.services.system_checks import system_checks

def overview():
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
                "recent_orgs": [org_row(t, {}) for t in db.tenants.find({"demo": {"$ne": True}}).sort("created_at", -1).limit(6)],
                "provider": providers.status()["active"]})


SEVERITY = {"critical": 0, "warn": 1, "info": 2}


def _days(dt, now):
    return max(0, int((now - dt).total_seconds() // 86400)) if dt else None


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


def insights():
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
            add("info", "unanswered", f"{open_q} customer questions the assistant couldn't answer: worth adding the answers to their Answer Bank.")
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

    from app.utils import llm
    health = {"llm": llm.available(),
              "email_failed_7d": db.outbox.count_documents({"channel": "email", "status": "error", "at": {"$gte": d7}}),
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


def audit_log(limit=100, page=1):
    """Newest first, a page at a time."""
    limit = max(1, min(limit, 1000))
    total = store.platform_audit.count_documents({})
    pages = max(1, -(-total // limit))
    page = max(1, min(page, pages))
    rows = store.platform_audit.find().sort([("at", -1), ("_id", -1)]).skip((page - 1) * limit).limit(limit)

    return out({
        "entries": list(rows),
        "total": total,
        "page": page,
        "pages": pages,
        "limit": limit,
    })


def billing_events(limit=100):
    capped = max(1, min(limit, 1000))
    rows = store.billing_events.find().sort("at", -1).limit(capped)
    return out({"events": list(rows)})

