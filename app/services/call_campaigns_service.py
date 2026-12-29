"""Platform Admin call campaigns: the campaigns, the numbers each one calls, and the recorded voicemail drops.

The parallel dialer that works through a campaign lives in campaign_dialer_service.py; this module owns what is
stored. A campaign's contacts are keyed by phone number (unique per campaign), so the same person can be in several
campaigns, while "do not call" on one number keeps it from being dialled by any campaign.
"""
import csv
import hashlib
import hmac
import io
import re
import time
import wave
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from app.http.controllers.base import ApiError, NotFound
from app.models import db
from app.services import mail_admin, mailer
from app.utils import config, security
from app.utils.common import audit

E164_RE = re.compile(r"\+[1-9]\d{7,14}")
QUEUED = "pending"
CALLING = "calling"
DIAL_RESULTS = ("connected", "voicemail_left", "voicemail", "no_answer", "busy", "abandoned", "failed")
ADMIN_RESULTS = ("interested", "not_interested", "callback", "do_not_call", "wrong_number")
STATUSES = (QUEUED, CALLING) + DIAL_RESULTS + ADMIN_RESULTS
REQUEUE_DEFAULT = ("no_answer", "busy", "abandoned", "voicemail", "failed")
SOURCES = ("manual", "contacts", "google", "import")
MAX_CONTACTS_PER_ADD = 2000
VOICEMAIL_DIR = config.DATA_DIR / "call_voicemails"
VOICEMAIL_MAX_BYTES = 5 * 1024 * 1024
VOICEMAIL_LINK_S = 2 * 3600   # long enough for the provider to fetch it during a batch and for admin previews
_CONTENT_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}


def to_e164(raw, market="US"):
    """A loosely typed phone number as E.164, or "" when it can't be one. Mirrors normalizeLeadPhone in the
    platform UI: 00-prefixed and +-prefixed numbers keep their country, a leading 0 or the UK market means +44,
    and bare 10 or 11 digit numbers are North American."""
    text = str(raw or "").strip()
    digits = re.sub(r"\D", "", text)
    if not digits:
        return ""
    if text.startswith("+"):
        number = "+" + digits
    elif digits.startswith("00"):
        number = "+" + digits[2:]
    elif str(market or "").upper() == "UK" or digits.startswith("0"):
        number = "+44" + digits.lstrip("0")
    elif len(digits) == 10:
        number = "+1" + digits
    else:
        number = "+" + digits
    return number if E164_RE.fullmatch(number) else ""


def _clean(value, limit):
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


# Links that open automatically when a call connects must really be Google Maps, not any address an imported
# file carried: google.<tld>/maps, maps.google.<tld>, maps.app.goo.gl, goo.gl/maps and g.page short links.
_MAPS_HOST_RE = re.compile(r"(www\.)?google(\.[a-z]{2,3}){1,2}|maps\.google(\.[a-z]{2,3}){1,2}|maps\.app\.goo\.gl|goo\.gl|g\.page")
_MAPS_IN_TEXT_RE = re.compile(r"Maps:\s*(https://\S+)")


def web_url(value):
    """An http(s) website address, or "" (no javascript:, data: or bare words)."""
    url = _clean(value, 300)
    if url and "://" not in url and "." in url and " " not in url:
        url = "https://" + url
    parts = urlsplit(url)
    return url if parts.scheme in ("http", "https") and "." in (parts.hostname or "") else ""


def maps_url(value):
    url = web_url(value)
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not _MAPS_HOST_RE.fullmatch(host):
        return ""
    if host.startswith(("www.google.", "google.")) or host == "goo.gl":
        return url if parts.path.startswith("/maps") else ""
    return url


def maps_link(doc):
    """The business's Google Maps profile: the saved link, else a Maps search for its name and place."""
    if doc.get("maps_url"):
        return doc["maps_url"]
    words = [doc.get("business") or doc.get("name") or "", doc.get("address") or doc.get("city") or ""]
    query = " ".join(w for w in words if w).strip() or doc.get("phone") or ""
    params = {"api": "1", "query": query}
    if doc.get("place_id"):
        params["query_place_id"] = doc["place_id"]
    return "https://www.google.com/maps/search/?" + urlencode(params)


def _number(value, low, high, cast=float):
    try:
        number = cast(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


class CallCampaignsService:
    """Campaign, contact and voicemail-drop storage for the platform admin's outbound calling."""

    def __init__(self):
        self.campaigns = db.db["call_campaigns"]
        self.contacts = db.db["call_campaign_contacts"]
        self.calls = db.db["call_campaign_calls"]
        self.voicemails = db.db["call_voicemails"]

    def ensure_indexes(self):
        self.contacts.create_index([("campaign_id", 1), ("phone", 1)], unique=True)
        self.contacts.create_index([("campaign_id", 1), ("status", 1), ("created_at", 1)])
        self.contacts.create_index([("phone", 1), ("status", 1)])
        self.calls.create_index([("campaign_id", 1), ("ended_at", -1)])

    # ---------- campaigns ----------

    def _counts_by_campaign(self, campaign_ids):
        counts = {cid: {} for cid in campaign_ids}
        rows = self.contacts.aggregate([
            {"$match": {"campaign_id": {"$in": list(campaign_ids)}}},
            {"$group": {"_id": {"c": "$campaign_id", "s": "$status"}, "n": {"$sum": 1}}},
        ])
        for row in rows:
            counts.setdefault(row["_id"]["c"], {})[row["_id"]["s"]] = row["n"]
        return counts

    def _present(self, doc, counts):
        total = sum(counts.values())
        return {
            "id": doc["_id"],
            "name": doc.get("name") or "",
            "from_number": doc.get("from_number") or "",
            "provider": doc.get("provider") or "",
            "lines": int(doc.get("lines") or 3),
            "ring_seconds": int(doc.get("ring_seconds") or 25),
            "voicemail_id": doc.get("voicemail_id") or "",
            "auto_voicemail": bool(doc.get("auto_voicemail")),
            "abandon_message": doc.get("abandon_message") or "",
            "notes": doc.get("notes") or "",
            "created_at": doc.get("created_at"),
            "updated_at": doc.get("updated_at"),
            "counts": counts,
            "total": total,
            "queued": counts.get(QUEUED, 0),
        }

    def list_campaigns(self):
        docs = list(self.campaigns.find({}).sort("created_at", -1))
        counts = self._counts_by_campaign([d["_id"] for d in docs])
        return {"campaigns": [self._present(d, counts.get(d["_id"], {})) for d in docs]}

    def campaign_doc(self, campaign_id):
        doc = self.campaigns.find_one({"_id": campaign_id})
        if not doc:
            raise NotFound("Campaign not found")
        return doc

    def get_campaign(self, campaign_id):
        doc = self.campaign_doc(campaign_id)
        return self._present(doc, self._counts_by_campaign([campaign_id]).get(campaign_id, {}))

    def _check_voicemail(self, voicemail_id):
        if voicemail_id and not self.voicemails.find_one({"_id": voicemail_id}, {"_id": 1}):
            raise ApiError("That voicemail recording no longer exists", 422)

    def create_campaign(self, fields, user):
        self._check_voicemail(fields.get("voicemail_id"))
        now = db.now()
        doc = {"_id": db.new_id("cc"), **fields, "created_at": now, "updated_at": now, "created_by": user.get("email")}
        self.campaigns.insert_one(doc)
        audit(user, "campaign.create", doc["_id"], {"name": doc["name"], "from": doc["from_number"]})
        return self.get_campaign(doc["_id"])

    def update_campaign(self, campaign_id, fields, user):
        self.campaign_doc(campaign_id)
        self._check_voicemail(fields.get("voicemail_id"))
        self.campaigns.update_one({"_id": campaign_id}, {"$set": {**fields, "updated_at": db.now()}})
        audit(user, "campaign.update", campaign_id, {"name": fields.get("name")})
        return self.get_campaign(campaign_id)

    def delete_campaign(self, campaign_id, user):
        doc = self.campaign_doc(campaign_id)
        self.contacts.delete_many({"campaign_id": campaign_id})
        self.calls.delete_many({"campaign_id": campaign_id})
        self.campaigns.delete_one({"_id": campaign_id})
        audit(user, "campaign.delete", campaign_id, {"name": doc.get("name")})
        return {"ok": True}

    # ---------- contacts ----------

    def present_contact(self, doc):
        return {
            "id": doc["_id"],
            "phone": doc.get("phone") or "",
            "name": doc.get("name") or "",
            "business": doc.get("business") or "",
            "email": doc.get("email") or "",
            "city": doc.get("city") or "",
            "address": doc.get("address") or "",
            "website": doc.get("website") or "",
            "category": doc.get("category") or "",
            "rating": doc.get("rating"),
            "reviews": doc.get("reviews") or 0,
            "maps_link": maps_link(doc),
            "context": doc.get("context") or "",
            "source": doc.get("source") or "manual",
            "status": doc.get("status") or QUEUED,
            "attempts": int(doc.get("attempts") or 0),
            "last_called_at": doc.get("last_called_at"),
            "last_error": doc.get("last_error") or "",
            "notes": doc.get("notes") or "",
        }

    def list_contacts(self, campaign_id, status="", q="", page=0):
        self.campaign_doc(campaign_id)
        filt = {"campaign_id": campaign_id}
        if status in STATUSES:
            filt["status"] = status
        if q.strip():
            rx = re.escape(q.strip()[:80])
            filt["$or"] = [{field: {"$regex": rx, "$options": "i"}} for field in ("phone", "name", "business", "email", "city")]
        page = max(0, int(page or 0))
        rows = self.contacts.find(filt).sort("created_at", 1).skip(page * 100).limit(100)
        return {
            "contacts": [self.present_contact(r) for r in rows],
            "total": self.contacts.count_documents(filt),
            "page": page,
            "statuses": list(STATUSES),
        }

    def do_not_call_numbers(self, phones=None):
        filt = {"status": "do_not_call"}
        if phones is not None:
            filt["phone"] = {"$in": list(phones)}
        return set(self.contacts.distinct("phone", filt))

    def add_contacts(self, campaign_id, rows, source, user):
        """Adds rows ({phone, name, business, ...}) to a campaign. Numbers already in the campaign are skipped, rows
        without a usable number are reported back, and a number marked do-not-call anywhere arrives as do-not-call."""
        self.campaign_doc(campaign_id)
        source = source if source in SOURCES else "manual"
        cleaned, invalid, seen = [], [], set()
        for row in list(rows or [])[:MAX_CONTACTS_PER_ADD]:
            phone = to_e164(row.get("phone"), row.get("market") or "US")
            if not phone:
                invalid.append(_clean(row.get("phone"), 40) or _clean(row.get("name"), 40) or "(blank)")
                continue
            if phone in seen:
                continue
            seen.add(phone)
            cleaned.append({
                "phone": phone, "name": _clean(row.get("name"), 120), "business": _clean(row.get("business"), 160),
                "email": _clean(row.get("email"), 160).lower(), "city": _clean(row.get("city"), 80),
                "address": _clean(row.get("address"), 240), "website": web_url(row.get("website")),
                "maps_url": maps_url(row.get("maps_url")), "place_id": _clean(row.get("place_id"), 200),
                "category": _clean(row.get("category"), 80), "rating": _number(row.get("rating"), 0, 5),
                "reviews": _number(row.get("reviews"), 0, 10_000_000, int) or 0,
                "context": _clean(row.get("context"), 2000),
            })
        existing = set(self.contacts.distinct("phone", {"campaign_id": campaign_id, "phone": {"$in": list(seen)}}))
        blocked = self.do_not_call_numbers(seen)
        now = db.now()
        fresh = [row for row in cleaned if row["phone"] not in existing]
        # one millisecond apart (Mongo's date precision) so "oldest first" dials them in the order they were given
        docs = [{
            "_id": db.new_id("ccx"), "campaign_id": campaign_id, **row, "source": source,
            "status": "do_not_call" if row["phone"] in blocked else QUEUED,
            "attempts": 0, "created_at": now + timedelta(milliseconds=i), "updated_at": now,
        } for i, row in enumerate(fresh)]
        if docs:
            self.contacts.insert_many(docs, ordered=False)
        audit(user, "campaign.contacts.add", campaign_id, {"added": len(docs), "source": source})
        return {"added": len(docs), "duplicates": len(cleaned) - len(docs), "invalid": invalid[:50],
                "invalid_count": len(invalid)}

    @staticmethod
    def parse_pasted(text, market="US"):
        """One contact per line: a phone number, then optionally a name and a business, split by commas or tabs."""
        rows = []
        for line in str(text or "").splitlines():
            parts = [p.strip() for p in re.split(r"[,\t;]", line) if p.strip()]
            if parts:
                rows.append({"phone": parts[0], "name": parts[1] if len(parts) > 1 else "",
                             "business": parts[2] if len(parts) > 2 else "", "market": market})
        return rows

    @staticmethod
    def parse_csv(text, market="US"):
        """Rows from a CSV file, such as the Reyoz Lead Finder's "Export everything": its business, owner_*,
        maps_* and all_phones columns are understood, as are plain phone / name / business / website columns.
        Rows the extension marked as a duplicate of another find are left out."""
        reader = csv.DictReader(io.StringIO(str(text or "").lstrip("\ufeff")))
        rows = []
        for raw in reader:
            col = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if isinstance(v, str)}
            if col.get("duplicate_of"):
                continue
            # all_phones is space-joined and numbers have spaces in them, so split only where a new number starts
            extra = re.split(r"[,;|]|\s+(?=[+(])", col.get("all_phones", ""))
            phones = [col.get("phone"), col.get("maps_phone"), col.get("owner_phone")] + [x.strip() for x in extra]
            country = (col.get("market") or col.get("country") or "").upper()
            context = [col.get("details"), col.get("notes"), col.get("description"),
                       col.get("ad_text") and "Ad: " + col["ad_text"],
                       col.get("owner_status") and "Owner lookup: " + col["owner_status"]]
            rows.append({
                "phone": next((p for p in phones if p), ""),
                "name": col.get("name") or col.get("owner_name") or "",
                "business": col.get("business") or col.get("maps_name") or col.get("company") or "",
                "email": col.get("email") or col.get("owner_email") or "",
                "website": col.get("website") or col.get("maps_website") or "",
                "address": col.get("address") or "", "city": col.get("city") or "",
                "maps_url": col.get("maps_url") or "", "place_id": col.get("place_id") or "",
                "category": col.get("maps_category") or col.get("category") or "",
                "rating": col.get("maps_rating") or col.get("rating") or "",
                "reviews": col.get("maps_reviews") or col.get("reviews") or "",
                "context": " \u00b7 ".join(c for c in context if c),
                "market": "UK" if country in ("UK", "GB") else market if not country else "US",
            })
            if len(rows) >= MAX_CONTACTS_PER_ADD:
                break
        return rows

    def mail_contact_rows(self, q="", tag="", stage="", source=""):
        """Email contacts that have a phone number, filtered the way the Email > Contacts list is. Their details
        (which the Lead Finder import fills with the Maps link, rating and category) come along as context."""
        filt = mail_admin._contacts_filter(q, tag, "", stage, "", source, "")
        filt["phone"] = {"$nin": ["", None]}
        fields = {"phone": 1, "name": 1, "business": 1, "city": 1, "website": 1, "market": 1, "details": 1, "notes": 1}
        rows = []
        for r in mailer.contacts.find(filt, fields).limit(MAX_CONTACTS_PER_ADD):
            details = r.get("details") or ""
            found = _MAPS_IN_TEXT_RE.search(details)
            rows.append({**r, "email": r["_id"], "maps_url": found.group(1) if found else "",
                         "context": " \u00b7 ".join(x for x in (details, r.get("notes")) if x)})
        return rows

    def update_contact(self, campaign_id, contact_id, status=None, notes=None):
        changes = {"updated_at": db.now()}
        if status is not None:
            if status not in STATUSES or status == CALLING:
                raise ApiError("That isn't a status you can set", 422)
            changes["status"] = status
        if notes is not None:
            changes["notes"] = str(notes).strip()[:2000]
        doc = self.contacts.find_one_and_update({"_id": contact_id, "campaign_id": campaign_id}, {"$set": changes},
                                                return_document=True)
        if not doc:
            raise NotFound("Contact not found")
        return self.present_contact(doc)

    def remove_contact(self, campaign_id, contact_id):
        res = self.contacts.delete_one({"_id": contact_id, "campaign_id": campaign_id, "status": {"$ne": CALLING}})
        if not res.deleted_count:
            raise NotFound("Contact not found, or it's being called right now")
        return {"ok": True}

    def requeue(self, campaign_id, statuses, user):
        self.campaign_doc(campaign_id)
        chosen = [s for s in (statuses or REQUEUE_DEFAULT) if s in DIAL_RESULTS]
        res = self.contacts.update_many({"campaign_id": campaign_id, "status": {"$in": chosen}},
                                        {"$set": {"status": QUEUED, "updated_at": db.now()}})
        audit(user, "campaign.contacts.requeue", campaign_id, {"statuses": chosen, "count": res.modified_count})
        return {"requeued": res.modified_count}

    # ---------- what the dialer needs ----------

    def claim_next(self, campaign_id, count, contact_ids=None):
        """Marks up to `count` queued contacts as being called and returns them, oldest first. contact_ids picks
        specific queued contacts instead. Numbers marked do-not-call anywhere are never picked."""
        blocked = self.do_not_call_numbers()
        filt = {"campaign_id": campaign_id, "status": QUEUED, "phone": {"$nin": list(blocked)}}
        if contact_ids:
            filt["_id"] = {"$in": list(contact_ids)}
        picked = []
        for doc in self.contacts.find(filt).sort("created_at", 1).limit(count * 3):
            claimed = self.contacts.find_one_and_update(
                {"_id": doc["_id"], "status": QUEUED},
                {"$set": {"status": CALLING, "last_called_at": db.now(), "updated_at": db.now()}, "$inc": {"attempts": 1}},
                return_document=True)
            if claimed:
                picked.append(claimed)
            if len(picked) >= count:
                break
        return picked

    def record_outcome(self, contact_id, outcome, line_log):
        """Saves how one dial attempt ended: the contact's status and a row in the campaign's call log."""
        changes = {"status": outcome, "updated_at": db.now()}
        if line_log.get("error"):
            changes["last_error"] = line_log["error"][:300]
        self.contacts.update_one({"_id": contact_id, "status": CALLING}, {"$set": changes})
        self.calls.update_one({"_id": line_log["id"]}, {"$set": line_log}, upsert=True)

    def list_calls(self, campaign_id, limit=100):
        self.campaign_doc(campaign_id)
        rows = self.calls.find({"campaign_id": campaign_id}).sort("ended_at", -1).limit(max(1, min(limit, 200)))
        return {"calls": [{k: v for k, v in r.items() if k != "_id"} | {"id": r["_id"]} for r in rows]}

    # ---------- voicemail drops ----------

    @staticmethod
    def _sniff_audio(data):
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
            return "wav"
        if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
            return "mp3"
        return ""

    @staticmethod
    def _wav_seconds(data):
        try:
            with wave.open(io.BytesIO(data)) as wav:
                return round(wav.getnframes() / float(wav.getframerate() or 1), 1)
        except (wave.Error, EOFError):
            return None

    def _present_voicemail(self, doc):
        return {"id": doc["_id"], "name": doc.get("name") or "Voicemail", "format": doc.get("format"),
                "bytes": int(doc.get("bytes") or 0), "seconds": doc.get("seconds"),
                "created_at": doc.get("created_at"), "audio_url": self.voicemail_path_url(doc["_id"])}

    def list_voicemails(self):
        return {"voicemails": [self._present_voicemail(d) for d in self.voicemails.find({}).sort("created_at", -1)]}

    def upload_voicemail(self, data, name, user):
        if not data or len(data) < 1024:
            raise ApiError("That recording is empty. Record or choose a WAV or MP3 file.", 422)
        if len(data) > VOICEMAIL_MAX_BYTES:
            raise ApiError("Voicemail recordings can be up to 5 MB", 413)
        fmt = self._sniff_audio(data)
        if not fmt:
            raise ApiError("Use a WAV or MP3 file: phone providers can't play other formats", 415)
        if fmt == "wav" and self._wav_seconds(data) is None:
            raise ApiError("That WAV file couldn't be read", 422)
        vm_id = db.new_id("vm")
        VOICEMAIL_DIR.mkdir(parents=True, exist_ok=True)
        (VOICEMAIL_DIR / f"{vm_id}.{fmt}").write_bytes(data)
        doc = {"_id": vm_id, "name": _clean(name, 80) or "Voicemail", "format": fmt, "bytes": len(data),
               "seconds": self._wav_seconds(data) if fmt == "wav" else None, "created_at": db.now(),
               "created_by": user.get("email")}
        self.voicemails.insert_one(doc)
        audit(user, "campaign.voicemail.upload", vm_id, {"name": doc["name"], "bytes": len(data)})
        return self._present_voicemail(doc)

    def delete_voicemail(self, vm_id, user):
        doc = self.voicemails.find_one({"_id": vm_id})
        if not doc:
            raise NotFound("Voicemail not found")
        in_use = self.campaigns.count_documents({"voicemail_id": vm_id})
        if in_use:
            raise ApiError(f"{in_use} campaign(s) use this voicemail. Pick another one for them first.", 409)
        (VOICEMAIL_DIR / f"{vm_id}.{doc['format']}").unlink(missing_ok=True)
        self.voicemails.delete_one({"_id": vm_id})
        audit(user, "campaign.voicemail.delete", vm_id, {"name": doc.get("name")})
        return {"ok": True}

    @staticmethod
    def _voicemail_sig(vm_id, exp):
        return hmac.new(security._master(), f"call_vm|{vm_id}|{exp}".encode(), hashlib.sha256).hexdigest()[:24]

    def voicemail_path_url(self, vm_id):
        """A signed, expiring link to the recording: the phone provider fetches it without our login."""
        exp = int(time.time()) + VOICEMAIL_LINK_S
        return f"/api/platform/campaigns/voicemails/{vm_id}/audio?exp={exp}&sig={self._voicemail_sig(vm_id, exp)}"

    def voicemail_file(self, vm_id, exp=0, sig=""):
        try:
            fresh = int(exp) > time.time() and hmac.compare_digest(sig or "", self._voicemail_sig(vm_id, int(exp)))
        except ValueError:
            fresh = False
        if not fresh:
            raise ApiError("Invalid or expired voicemail link", 403)
        doc = self.voicemails.find_one({"_id": vm_id})
        path = VOICEMAIL_DIR / f"{vm_id}.{(doc or {}).get('format')}"
        if not doc or not path.is_file():
            raise NotFound("Voicemail not found")
        return path, _CONTENT_TYPES[doc["format"]]


call_campaigns_service = CallCampaignsService()
