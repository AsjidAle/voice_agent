"""The platform's own demo assistant, shown on the home page so visitors can try it.

It is created and kept up to date automatically on startup: a sample roofing and guttering business with a
full profile, the industry pack's answers approved, every feature switched on and no plan charges. Nothing to
configure. It's marked demo: True so it stays out of revenue, organisation lists and billing.
"""
import logging
import threading
from urllib.parse import urlparse

from app.utils import config
from app.models import db

log = logging.getLogger(__name__)

DEMO_ID = "t_reyoz_demo"
# The made-up business the demo and the landing page's pictures show. Not a real company: a real roofer's name there
# reads as if we work for them, or they for us. Change it here; the landing page takes all of it from these.
SAMPLE = "Tileford Roofing"
SAMPLE_SHORT = "Tileford"                    # "Sam from Tileford joined the chat", "Tileford assistant"
SAMPLE_SITE = "tilefordroofing.co.uk"        # only ever shown as text in the pictures, never linked
NAME = SAMPLE + " & Guttering"
FEATURES = ["chat", "voice_replies", "live_calls", "booking", "human_handover", "call_transfer", "custom_branding", "team"]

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
    "price_book": [
        {"id": "p_tiles", "service": "roof_repair", "job": "Replace slipped or broken tiles", "min": 90, "max": 180, "unit": "job", "property": "", "note": ""},
        {"id": "p_repair", "service": "roof_repair", "job": "Small roof repair or leak fix", "min": 150, "max": 450, "unit": "job", "property": "", "note": ""},
        {"id": "p_flash", "service": "roof_repair", "job": "Lead flashing replacement", "min": 250, "max": 600, "unit": "job", "property": "", "note": ""},
        {"id": "p_roof_semi", "service": "reroof", "job": "New roof", "min": 6000, "max": 12000, "unit": "job", "property": "semi", "note": "depending on materials"},
        {"id": "p_roof_bung", "service": "reroof", "job": "New roof", "min": 4500, "max": 9000, "unit": "job", "property": "bungalow", "note": "depending on materials"},
        {"id": "p_epdm", "service": "flat_roofing", "job": "EPDM rubber flat roof", "min": 1200, "max": 2200, "unit": "job", "property": "single garage", "note": ""},
        {"id": "p_flat_m2", "service": "flat_roofing", "job": "Flat roof replacement", "min": 75, "max": 110, "unit": "m2", "property": "", "note": ""},
        {"id": "p_chimney", "service": "chimney", "job": "Chimney repointing", "min": 350, "max": 800, "unit": "job", "property": "", "note": ""},
        {"id": "p_fascia", "service": "roofline", "job": "Fascias and soffits replacement", "min": 2500, "max": 4500, "unit": "job", "property": "semi", "note": ""},
        {"id": "p_velux", "service": "skylights", "job": "Velux window replacement", "min": 700, "max": 1400, "unit": "item", "property": "", "note": ""},
        {"id": "p_survey", "service": "roof_inspection", "job": "Roof survey with drone", "min": 150, "max": 250, "unit": "job", "property": "", "note": ""},
        {"id": "p_gc_semi", "service": "gutter_cleaning", "job": "Gutter cleaning", "min": 80, "max": 150, "unit": "job", "property": "semi", "note": ""},
        {"id": "p_gc_bung", "service": "gutter_cleaning", "job": "Gutter cleaning", "min": 60, "max": 110, "unit": "job", "property": "bungalow", "note": ""},
        {"id": "p_joint", "service": "gutter_repair", "job": "Gutter joint reseal", "min": 60, "max": 120, "unit": "job", "property": "", "note": ""},
        {"id": "p_downpipe", "service": "downpipes", "job": "Downpipe replacement", "min": 90, "max": 200, "unit": "item", "property": "", "note": ""},
    ],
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
        from app.services.tenants import default_forwarding, new_public_key, VOICES
        db.tenants.insert_one({"_id": DEMO_ID, **base, "public_key": new_public_key(),
                               "admin_token_hash": None, "voice": VOICES["uk"], "tone": "friendly",
                               "forwarding": default_forwarding(), "kb_version": 1, "install": None, "created_at": db.now()})
    else:
        db.tenants.update_one({"_id": DEMO_ID}, {"$set": base})
    now = db.now()
    from app.services import pricing
    profile = {**PROFILE, "price_ranges": pricing.ranges_from(PROFILE["price_book"], "uk")}   # kept in step, as a save does
    fields = {k: {"value": v, "origin": "owner_edit", "pinned": True, "source_url": None, "confidence": 1.0, "updated_at": now}
              for k, v in profile.items()}
    db.profiles.update_one({"_id": DEMO_ID}, {"$set": {"fields": fields, "review": [], "updated_at": now}}, upsert=True)
    from app.services.knowledge import refresh_bank, invalidate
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
        from app.utils import site_snapshot
        site_snapshot.refresh()       # the landing page's snapshot needs the demo assistant's key
    threading.Thread(target=run, name="demo-setup", daemon=True).start()
