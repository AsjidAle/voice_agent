"""The platform's own demo assistant, shown on the home page so visitors can try it.

It is created and kept up to date automatically on startup: a sample roofing and guttering business with a
full profile, the industry pack's answers approved, every feature switched on and no plan charges. Nothing to
configure. It's marked demo: True so it stays out of revenue, organisation lists and billing.
"""
import logging
import secrets
import threading
from urllib.parse import urlparse

from . import config, db

log = logging.getLogger(__name__)

DEMO_ID = "t_reyoz_demo"
NAME = "Hartley Roofing & Guttering"
FEATURES = ["chat", "voice_replies", "live_calls", "booking", "human_handover", "custom_branding", "team"]

PROFILE = {
    "business_name": NAME,
    "phone": "0113 496 0000",
    "email": "hello@example.com",
    "years_in_business": "18",
    "service_area": ["Leeds", "Bradford", "Wakefield", "Harrogate", "York", "Huddersfield", "Halifax"],
    "service_radius": "30 miles from Leeds",
    "outside_area_policy": "We can usually recommend a trusted roofer nearer to you.",
    "office_hours": "Mon-Fri 8am-5pm, Sat 9am-12pm",
    "emergency_available": True,
    "emergency_hours": "24/7",
    "on_call_phone": "07700 900000",
    "callback_minutes": "30",
    "services_offered": ["roof_repair", "reroof", "storm_insurance", "flat_roofing", "roofline", "chimney", "skylights",
                         "roof_inspection", "roof_cleaning", "gutter_cleaning", "gutter_repair", "gutter_install",
                         "gutter_guards", "downpipes"],
    "services_not_offered": ["solar panels", "commercial roofing"],
    "materials_brands": ["Marley", "Redland", "natural slate", "Firestone EPDM", "seamless aluminium gutters"],
    "free_estimate": True,
    "callout_fee": "No call-out fee for quotes. Emergency call-outs are £95, taken off the repair if you go ahead.",
    "price_ranges": {"gutter_cleaning": "£80 to £150 for a typical semi", "roof_repair": "£150 to £450 for most small repairs",
                     "reroof": "£6,000 to £12,000 for a semi, depending on materials",
                     "flat_roofing": "from £1,200 for a single garage roof"},
    "quote_process": "We visit, check the roof (with a drone if needed) and send a written quote within 48 hours.",
    "deposit": "No deposit for repairs; 20% for new roofs.",
    "lead_time": "Repairs within a week, new roofs usually 3 to 5 weeks.",
    "job_duration": "Most re-roofs take 2 to 4 days.",
    "weather_policy": "We don't strip roofs in rain or high winds; we'll rebook at no cost.",
    "warranty_workmanship": "10 years on new roofs and 1 year on repairs",
    "warranty_manufacturer": "up to 25 years on roofing materials",
    "credentials": ["NFRC member", "TrustMark", "Checkatrade"],
    "liability_insurance": "£5 million public liability",
    "insurance_claims_help": "We provide photos and a written report for your insurer and can deal with them directly.",
    "finance": "Spread the cost over 12 months interest-free on jobs over £1,000.",
    "payment_methods": "Card, bank transfer or cash",
    "cleanup_policy": "We leave the site tidy and run a magnet sweep for nails.",
}


def _hosts():
    hosts = set()
    for url in (config.PUBLIC_URL, config.BRAND_URL):
        h = (urlparse(url).hostname or "").lower()
        if h:
            hosts |= {h, h[4:] if h.startswith("www.") else "www." + h}
    return sorted(hosts)


def ensure():
    """Create or refresh the demo business. Safe to run on every start."""
    t = db.tenants.find_one({"_id": DEMO_ID})
    base = {"name": NAME, "website": config.BRAND_URL, "region": "uk", "vertical": "roofing_guttering", "demo": True,
            "verified": True, "domains": _hosts(), "strict_mode": {"chat": False, "voice": True},
            "call_enabled": True, "voice_enabled": True,
            "billing": {"plan_id": "free", "status": "none", "provider": None,
                        "overrides": {"features_add": FEATURES, "features_remove": [],
                                      "limits": {"messages_per_month": None, "call_minutes_per_month": None, "seats": None}}},
            "security": {"allow_subdomains": True}}
    if not t:
        from .api.admin import default_forwarding, VOICES
        db.tenants.insert_one({"_id": DEMO_ID, **base, "public_key": "pk_" + secrets.token_urlsafe(18),
                               "admin_token_hash": None, "voice": VOICES["uk"], "tone": "friendly",
                               "forwarding": default_forwarding(), "kb_version": 1, "install": None, "created_at": db.now()})
    else:
        db.tenants.update_one({"_id": DEMO_ID}, {"$set": base})
    now = db.now()
    fields = {k: {"value": v, "origin": "owner_edit", "pinned": True, "source_url": None, "confidence": 1.0, "updated_at": now}
              for k, v in PROFILE.items()}
    db.profiles.update_one({"_id": DEMO_ID}, {"$set": {"fields": fields, "review": [], "updated_at": now}}, upsert=True)
    from .api.admin import refresh_bank, invalidate
    refresh_bank(DEMO_ID)                         # pack answers from the profile
    db.answer_bank.update_many({"tenant_id": DEMO_ID, "source": "pack", "status": "suggested"},
                               {"$set": {"status": "approved", "updated_at": now}})
    invalidate(DEMO_ID)
    return db.tenants.find_one({"_id": DEMO_ID})


def public_key():
    t = db.tenants.find_one({"_id": DEMO_ID}, {"public_key": 1})
    return t and t.get("public_key")


def ensure_in_background():
    """Startup hook: building answers loads the embedding model, so don't hold up the server."""
    def run():
        try:
            ensure()
        except Exception:
            log.exception("Couldn't prepare the demo assistant")
        from . import site_snapshot
        site_snapshot.refresh()       # the landing page's snapshot needs the demo assistant's key
    threading.Thread(target=run, name="demo-setup", daemon=True).start()
