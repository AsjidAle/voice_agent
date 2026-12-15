"""MongoDB access. Collections and their shapes are documented in app/models.py."""
from datetime import datetime, timezone
import secrets

from pymongo import ASCENDING, DESCENDING, MongoClient

from app.utils import config

_client = MongoClient(config.MONGO_URI, tz_aware=True)
db = _client[config.MONGO_DB]

tenants = db.tenants
profiles = db.profiles
pages = db.pages
chunks = db.chunks
answer_bank = db.answer_bank
conversations = db.conversations
calls = db.calls
unanswered = db.unanswered
leads = db.leads
forward_events = db.forward_events
jobs = db.jobs
outbox = db.outbox
kb_versions = db.kb_versions
bookings = db.bookings
voice_scripts = db.voice_scripts    # reading scripts for voice cloning, 15 min each (app/api/voice_clone.py)
voice_clones = db.voice_clones      # the owner's cloned voice + consent record (app/voice/clone.py)
usage = db.usage                    # per tenant per day: messages, call_seconds (app/security.py)
usage_ip = db.usage_ip              # per (tenant, ip) per day: messages, calls, call_seconds (anti-DDoS/anti-drain)
security_events = db.security_events  # blocked / limited requests, aggregated per day
handovers = db.handovers            # conversations handed to a person on the team (app/handover.py)
platform_settings = db.platform_settings  # platform-wide rules set in /platform/, e.g. "questions" (app/questions.py)
media_files = db.media_files  # copies of uploaded logos, restored to disk on startup (app/api/branding.py)
call_leases = db.call_leases  # live call slots + promised minutes per tenant, claimed atomically (app/security.py)
crawl_raw = db.crawl_raw      # raw crawled pages for same-day crawl resume (app/ingest/pipeline.py)


def now():
    return datetime.now(timezone.utc)


def new_id(prefix):
    return f"{prefix}_{secrets.token_urlsafe(9).replace('-', '').replace('_', '')[:12]}"


def ensure_indexes():
    tenants.create_index("public_key", unique=True)
    tenants.create_index("admin_token_hash", unique=True, sparse=True)  # keys are stored hashed
    security_events.create_index([("tenant_id", ASCENDING), ("day", ASCENDING), ("last_at", DESCENDING)])
    security_events.create_index("last_at", expireAfterSeconds=30 * 24 * 3600)
    usage_ip.create_index([("tenant_id", ASCENDING), ("ip", ASCENDING), ("day", ASCENDING)], unique=True)
    usage_ip.create_index("last_at", expireAfterSeconds=7 * 24 * 3600)
    pages.create_index([("tenant_id", ASCENDING), ("url", ASCENDING)], unique=True)
    chunks.create_index([("tenant_id", ASCENDING), ("page_url", ASCENDING)])
    answer_bank.create_index([("tenant_id", ASCENDING), ("status", ASCENDING)])
    answer_bank.create_index([("tenant_id", ASCENDING), ("template_key", ASCENDING)])
    conversations.create_index([("tenant_id", ASCENDING), ("updated_at", DESCENDING)])
    calls.create_index([("tenant_id", ASCENDING), ("started_at", DESCENDING)])
    unanswered.create_index([("tenant_id", ASCENDING), ("status", ASCENDING), ("last_at", DESCENDING)])
    leads.create_index([("tenant_id", ASCENDING), ("created_at", DESCENDING)])
    jobs.create_index([("tenant_id", ASCENDING), ("started_at", DESCENDING)])
    voice_scripts.create_index("expires_at", expireAfterSeconds=24 * 3600)  # kept a day after expiry
    voice_clones.create_index([("tenant_id", ASCENDING), ("created_at", DESCENDING)])
    handovers.create_index([("tenant_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)])
    handovers.create_index("conversation_id", unique=True, partialFilterExpression={"open": True})  # one open each
    calls.create_index("call_sid", sparse=True)
    outbox.create_index([("status", ASCENDING), ("next_at", ASCENDING)])   # the mail worker's queue
    outbox.create_index([("tenant_id", ASCENDING), ("at", DESCENDING), ("_id", DESCENDING)])
    # one confirmed booking per start time and calendar: two visitors can't grab the same slot. resource is the
    # Google calendar the booking went into when calendars are filled in order (empty = the business's one diary)
    for ix in bookings.list_indexes():
        if ix["name"] == "tenant_id_1_start_1" and ix.get("unique"):
            bookings.drop_index(ix["name"])       # the index from before several calendars
    bookings.create_index([("tenant_id", ASCENDING), ("start", ASCENDING), ("resource", ASCENDING)], unique=True,
                          partialFilterExpression={"status": "confirmed"}, name="one_booking_per_time_and_calendar")
    crawl_raw.create_index([("tenant_id", ASCENDING), ("url", ASCENDING)], unique=True)
    crawl_raw.create_index("created_at", expireAfterSeconds=24 * 3600)
    try:   # one business per phone number: two businesses turning on calls at once can't get the same one
        tenants.create_index("telephony.phone_number", unique=True, name="one_business_per_number",
                             partialFilterExpression={"telephony.phone_number": {"$gt": ""}})
    except Exception as e:   # two businesses already share a number: start anyway, the admin fixes it in Phone calls
        print(f"[db] one_business_per_number index not created: {e}", flush=True)
