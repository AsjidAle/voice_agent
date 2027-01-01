"""The business profile: the facts the assistant answers from, as the owner sees and edits them.

The owner never sees or edits where the business works (AREA_FIELDS: the platform admin's) or values kept in step
automatically (DERIVED_FIELDS). Every edit is pinned as the owner's (a re-crawl won't overwrite it), settles any open
review of that field, and rebuilds the Answer Bank answers that quote it.
"""
from app.models import db
from app.services import pricing, questions
from app.http.controllers.base import ApiError, NotFound
from app.models.industry.fields import AREA_FIELDS, DERIVED_FIELDS, PROFILE_FIELDS, SERVICES, field_text
from app.utils.common import out
from app.services.knowledge import refresh_bank

NOT_OWNER = set(AREA_FIELDS) | set(DERIVED_FIELDS)   # never shown to or edited by the owner


def coerce(key, value, region="uk"):
    """Owner input -> stored value for the field's kind."""
    kind = PROFILE_FIELDS[key][1]
    if value is None or value == "":
        return None
    if key in ("phone", "on_call_phone"):
        try:
            import phonenumbers
        except ImportError:
            digits = "".join(ch for ch in str(value) if ch.isdigit())
            if len(digits) < 7 or len(digits) > 15:
                raise ApiError("Enter a valid phone number, including its country code.", 422)
            if not str(value).lstrip().startswith("+"):
                prefix = {"uk": "44", "us": "1", "ca": "1", "au": "61", "in": "91", "ae": "971", "pk": "92"}.get(region, "")
                digits = prefix + digits.lstrip("0") if prefix else digits
            return "+" + digits
        try:
            parsed = phonenumbers.parse(str(value), (region or "uk").upper())
            if not phonenumbers.is_valid_number(parsed):
                raise ValueError
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        except Exception as exc:
            raise ApiError("Enter a valid phone number, including its country code.", 422) from exc
    if kind == "text":
        return str(value).strip() or None
    if kind == "book":
        from app.services import pricing
        return pricing.clean(value)
    if kind == "bool":
        if isinstance(value, str):
            return {"yes": True, "true": True, "no": False, "false": False}.get(value.strip().lower())
        return bool(value)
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
        items = {str(k): str(v).strip() for k, v in value.items() if v and str(v).strip()}
        return items or None
    return value


def owner_field(value, source_url=None):
    return {"value": value, "origin": "owner_edit", "pinned": True, "source_url": source_url,
            "confidence": 1.0, "updated_at": db.now()}


def schema(region="uk"):
    fields = [{"key": k, "label": field_text(k, region)[0], "kind": kind, "sensitive": sens, "help": field_text(k, region)[1]}
              for k, (_lbl, kind, sens, _hlp) in PROFILE_FIELDS.items() if k not in NOT_OWNER]
    services = [{"key": k, "label": lbl, "category": cat} for k, (lbl, cat, _kw) in SERVICES.items()]
    return {"fields": fields, "services": services}



def values(fields):
    """{key: Field} -> {key: value}."""
    return {k: (v or {}).get("value") for k, v in (fields or {}).items()}


def _doc(tenant_id):
    return db.profiles.find_one({"_id": tenant_id}) or {}


def view(tenant):
    """Everything the Business profile screen shows."""
    doc, region = _doc(tenant["_id"]), tenant.get("region") or "uk"
    stored = doc.get("fields") or {}
    fields = {k: v for k, v in stored.items() if k not in NOT_OWNER}
    if "price_book" not in fields:                     # older profiles: their price ranges, as price lines to edit
        book = pricing.lines(values(stored))
        if book:
            src = stored.get("price_ranges") or {}
            fields["price_book"] = {**{k: v for k, v in src.items() if k != "value"},
                                    "value": [{k: v for k, v in line.items() if k != "text"} for line in book]}
    return {"fields": out(fields), "review": out([r for r in doc.get("review") or [] if r.get("key") not in NOT_OWNER]),
            "updated_at": out(doc.get("updated_at")), "region": region, "schema": schema(region),
            "knowledge": questions.knowledge_status(tenant, values(fields))}   # mandatory facts and which are missing


def _save(tenant, updates, settled):
    """Write the changed fields, settle their reviews and rebuild the answers. -> the fresh view."""
    db.profiles.update_one({"_id": tenant["_id"]},
                           {"$set": {**updates, "updated_at": db.now()}, "$pull": {"review": {"key": {"$in": settled}}}},
                           upsert=True)
    return {**view(tenant), "rebuilt": refresh_bank(tenant["_id"])}


def update(tenant, body):
    """The owner's edits, {key: value}."""
    fields = _doc(tenant["_id"]).get("fields") or {}
    updates = {f"fields.{key}": owner_field(coerce(key, value, tenant.get("region") or "uk"), (fields.get(key) or {}).get("source_url"))
               for key, value in body.items()}
    if "price_book" in body:                           # keep the older per-service ranges in step
        book = updates["fields.price_book"]["value"]
        updates["fields.price_ranges"] = owner_field(pricing.ranges_from(book, tenant.get("region") or "uk") or None)
    return _save(tenant, updates, list(body))


def resolve_review(tenant, key, keep):
    """Settle "we read X on your website, you have Y": keep="crawled" takes the website's value, else ours stays."""
    doc = _doc(tenant["_id"])
    item = key not in NOT_OWNER and next((r for r in doc.get("review") or [] if r.get("key") == key), None)
    if not item:
        raise NotFound("No review item for that field")
    current = (doc.get("fields") or {}).get(key) or {}
    field = owner_field(item.get("crawled_value"), item.get("source_url")) if keep == "crawled" else \
        owner_field(current.get("value", item.get("current_value")), current.get("source_url"))
    return _save(tenant, {f"fields.{key}": field}, [key])
