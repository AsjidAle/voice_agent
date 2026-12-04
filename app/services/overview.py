"""The dashboard home: the period's numbers (with the period before, for trends), a daily series, the setup checklist,
the latest website read and recent activity. Small aggregations only."""
from datetime import timedelta

from .. import db
from .common import out


def _per_day(coll, tid, field, since, extra=None):
    """{"2026-11-14": n, ...} for docs whose `field` is on or after `since` (UTC days)."""
    rows = coll.aggregate([
        {"$match": {"tenant_id": tid, field: {"$gte": since}, **(extra or {})}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": f"${field}"}}, "n": {"$sum": 1}}}])
    return {r["_id"]: r["n"] for r in rows}


def _mmss(secs):
    secs = int(secs)
    return f"{secs} s" if secs < 60 else f"{secs // 60} min {secs % 60:02d} s"


def overview(tenant, days=7):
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
    # minutes on calls, per day (the overview's chart can show any of these: the user picks one)
    mins = {r["_id"]: round((r["s"] or 0) / 60) for r in db.calls.aggregate([
        {"$match": {"tenant_id": tid, "started_at": {"$gte": start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$started_at"}},
                    "s": {"$sum": {"$ifNull": ["$duration_s", 0]}}}}])}
    series = [{"day": k, **{n: series_src[n].get(k, 0) for n in ("conversations", "leads", "calls", "bookings", "emergencies")},
               "call_minutes": mins.get(k, 0)} for k in keys[days:]]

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
        {"key": "install", "label": "Add it to your website", "done": bool(tenant.get("verified") or seen), "href": "#/widget/install"},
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
    return out({"days": days, "kpis": kpis, "series": series, "checklist": checklist, "activity": activity,
                "crawl": job and {"status": job.get("status"), "message": job.get("message"),
                                  "started_at": job.get("started_at"), "finished_at": job.get("finished_at"),
                                  "progress": job.get("progress")},
                "knowledge": {"pages": pages, "chunks": db.chunks.count_documents({"tenant_id": tid}),
                              "answers": counts["answers_approved"], "kb_version": tenant.get("kb_version") or 0}})
