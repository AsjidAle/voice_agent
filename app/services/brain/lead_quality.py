"""The last check on a lead's contact details before the team sees them, and the clean-up of leads saved before it.

Speech recognition and short answers put things in a lead that aren't details: "Like" as a name, "8" as a number,
"Leaking roof" as the number "as given". clean(fields, region) -> (fields, changes):
  - name: filler words around a name are dropped ("Like John" -> "John"); something that isn't a name -> "not given"
  - phone: a number that doesn't check out -> "not sure"; what was said is kept as phone_as_given only if it has
    digits enough to be part of one (else it's dropped)
  - email: the same, kept as given only if it has an "@"
Nothing else is touched. "not given" / "not sure" are left as they are.

Used when a lead is saved (layers/confirm_end.py) and by Platform admin -> Lead clean-up (review first, then apply).
"""
import re

from app.models import db
from app.services.brain import understand
from app.services.brain.layers.common import _EMAIL_RE, valid_phone

KEEP = {None, "", "not given", "not sure"}


def _name(value):
    """The name as it should be kept, or None when it isn't one. The conversation already checked it (and may have
    asked twice), so capitals aren't asked for again here: "will price" typed twice is their name."""
    return understand.looks_like_name(str(value), strict=False)


def _digits(text):
    return len(re.sub(r"\D", "", str(text or "")))


def clean(fields, region="uk"):
    """-> (cleaned copy, [(field, before, after)])"""
    f, changes = dict(fields or {}), []

    def put(key, new):
        old = f.get(key)
        if new is None:
            if key in f:
                f.pop(key)
                changes.append((key, old, None))
        elif new != old:
            f[key] = new
            changes.append((key, old, new))

    if f.get("name") not in KEEP:
        n = _name(f["name"])
        same = n and n.lower() == " ".join(str(f["name"]).split()).lower().rstrip(".!")
        put("name", f["name"] if same else (n or "not given"))    # as they wrote it, unless words came off it
    if f.get("phone") not in KEEP and not valid_phone(str(f["phone"]), region):
        bad = str(f["phone"])
        put("phone", "not sure")
        if _digits(bad) >= 5 and not f.get("phone_as_given"):
            put("phone_as_given", bad[:80])
    if f.get("phone_as_given") and _digits(f["phone_as_given"]) < 5:
        put("phone_as_given", None)
    if f.get("email") not in KEEP and not _EMAIL_RE.fullmatch(str(f["email"]).strip()):
        bad = str(f["email"])
        put("email", "not sure")
        if "@" in bad and not f.get("email_as_given"):
            put("email_as_given", bad[:80])
    if f.get("email_as_given") and "@" not in str(f["email_as_given"]):
        put("email_as_given", None)
    return f, changes


# ---------- the leads saved before this check (Platform admin -> Lead clean-up) ----------

def review(limit=500):
    """Leads whose details would change. -> [{lead_id, tenant_id, business, created_at, changes: [{field, before, after}]}]"""
    regions = {t["_id"]: (t.get("region") or "uk", t.get("name") or "") for t in db.tenants.find({}, {"region": 1, "name": 1})}
    out = []
    for lead in db.leads.find({}, {"tenant_id": 1, "fields": 1, "created_at": 1}).sort("created_at", -1):
        region, business = regions.get(lead.get("tenant_id"), ("uk", ""))
        _, changes = clean(lead.get("fields") or {}, region)
        if changes:
            out.append({"lead_id": lead["_id"], "tenant_id": lead.get("tenant_id"), "business": business,
                        "created_at": lead.get("created_at"),
                        "changes": [{"field": k, "before": b, "after": a} for k, b, a in changes]})
            if len(out) >= limit:
                break
    return out


def apply(lead_ids, by=None):
    """Clean the given leads (only those still needing it). The details before are kept on the lead
    (fields_before_cleanup) so nothing is lost. -> number changed"""
    regions = {t["_id"]: t.get("region") or "uk" for t in db.tenants.find({}, {"region": 1})}
    n = 0
    for lead in db.leads.find({"_id": {"$in": list(lead_ids or [])[:1000]}}, {"tenant_id": 1, "fields": 1}):
        fields, changes = clean(lead.get("fields") or {}, regions.get(lead.get("tenant_id"), "uk"))
        if changes:
            db.leads.update_one({"_id": lead["_id"]}, {"$set": {"fields": fields, "fields_before_cleanup": lead.get("fields"),
                                                                "cleaned_at": db.now(), "cleaned_by": by}})
            n += 1
    return n


def cleanup_view():
    from app.utils.common import out

    return {"leads": out(review())}


def apply_cleanup(body, user):
    from app.utils.common import audit

    ids = [str(x) for x in ((body or {}).get("lead_ids") or [])][:1000]
    cleaned = apply(ids, by=user.get("email"))
    audit(user, "leads.cleaned", f"{cleaned} leads")
    return {"cleaned": cleaned, **cleanup_view()}

