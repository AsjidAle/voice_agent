"""Roofing and guttering business profile: the structured facts. Shared by ingestion (fills them),
the dashboard (owner confirms them) and the brain (answers from them). See docs/roofing-guttering.md §3.

kind: "text" | "list" | "bool" | "map" (service key -> text)
sensitive: never guessed by the LLM; only regex-found on the site or entered by the owner.
"""

SERVICES = {
    # key: (label, category, keywords found on websites)
    "roof_repair":     ("Roof repairs", "roofing", ["roof repair", "leak", "slipped tile", "missing tile", "flashing", "valley"]),
    "reroof":          ("New roofs / re-roofing", "roofing", ["new roof", "re-roof", "reroof", "roof replacement", "replacement roof"]),
    "storm_insurance": ("Storm damage and insurance work", "roofing", ["storm", "hail", "insurance claim", "wind damage"]),
    "flat_roofing":    ("Flat roofing", "roofing", ["flat roof", "epdm", "tpo", "grp", "fibreglass", "felt", "torch on", "rubber roof"]),
    "roofline":        ("Fascias, soffits and roofline", "roofing", ["fascia", "soffit", "bargeboard", "roofline", "dry verge"]),
    "chimney":         ("Chimney work", "roofing", ["chimney", "lead work", "leadwork", "repointing"]),
    "skylights":       ("Skylights and roof windows", "roofing", ["skylight", "velux", "roof window", "roof light"]),
    "roof_inspection": ("Roof inspections and surveys", "roofing", ["inspection", "roof survey", "drone survey"]),
    "roof_cleaning":   ("Roof cleaning and moss removal", "roofing", ["roof cleaning", "moss removal", "soft wash"]),
    "gutter_cleaning": ("Gutter cleaning", "guttering", ["gutter cleaning", "gutter clean", "gutter vac", "clear gutters"]),
    "gutter_repair":   ("Gutter repairs", "guttering", ["gutter repair", "leaking gutter", "sagging gutter"]),
    "gutter_install":  ("New gutters / replacement", "guttering", ["seamless gutter", "new gutter", "gutter installation", "gutter replacement", "guttering installation"]),
    "gutter_guards":   ("Gutter guards", "guttering", ["gutter guard", "leaf guard", "gutter mesh", "gutter brush"]),
    "downpipes":       ("Downpipes / downspouts", "guttering", ["downpipe", "downspout", "soakaway"]),
}

PROFILE_FIELDS = {
    # key: (label, kind, sensitive, help for the owner)
    "business_name":         ("Business name", "text", False, ""),
    "phone":                 ("Main phone", "text", True, ""),
    "email":                 ("Email", "text", True, ""),
    "reviews_url":           ("Reviews link", "text", False, "Google, Trustpilot, Checkatrade..."),
    "years_in_business":     ("Years in business", "text", True, "e.g. 15"),
    "address":               ("Address", "text", True, ""),
    "service_area":          ("Areas covered", "list", True, "Towns, counties, postcode districts or ZIP codes"),
    "service_radius":        ("Radius from base", "text", True, "e.g. 25 miles from Leeds"),
    "outside_area_policy":   ("Outside the area", "text", False, "What to tell people outside your area"),
    "office_hours":          ("Office hours", "text", True, "e.g. Mon–Fri 8am–5pm, Sat 9am–1pm"),
    "emergency_available":   ("Emergency call-outs", "bool", True, ""),
    "emergency_hours":       ("Emergency hours", "text", True, "e.g. 24/7"),
    "on_call_phone":         ("On-call mobile", "text", True, "Where emergencies are forwarded"),
    "callback_minutes":      ("Emergency callback promise (minutes)", "text", True, "e.g. 30"),
    "services_offered":      ("Services offered", "list", False, "Service keys from SERVICES"),
    "services_not_offered":  ("Services NOT offered", "list", False, "e.g. solar panels, commercial"),
    "materials_brands":      ("Materials and brands", "list", False, "e.g. Marley, Redland, GAF, seamless aluminium"),
    "free_estimate":         ("Free quotes / estimates", "bool", True, ""),
    "callout_fee":           ("Call-out / inspection fee", "text", True, ""),
    "price_ranges":          ("Price ranges", "map", True, "Per service, e.g. gutter_cleaning: £80–£150 for a semi"),
    "quote_process":         ("How quotes work", "text", False, "Visit, photos, how long it takes"),
    "deposit":               ("Deposit", "text", True, ""),
    "lead_time":             ("Typical wait before a job starts", "text", True, ""),
    "job_duration":          ("How long jobs take", "text", False, "It depends on the job and the size of the roof, so give a rough guide for each. One per line."),
    "weather_policy":        ("Bad weather policy", "text", False, ""),
    "warranty_workmanship":  ("Workmanship guarantee", "text", True, "e.g. 10 years"),
    "warranty_manufacturer": ("Manufacturer warranty", "text", True, "e.g. up to 25 years on materials"),
    "credentials":           ("Accreditations", "list", True, "e.g. NFRC, TrustMark, GAF Master Elite"),
    "license_number":        ("Licence number", "text", True, "US: contractor's license"),
    "liability_insurance":   ("Public liability insurance", "text", True, "e.g. £5m public liability"),
    "insurance_claims_help": ("Help with insurance claims", "text", True, "What you do for customers with a claim"),
    "finance":               ("Finance options", "text", True, ""),
    "payment_methods":       ("Payment methods", "text", False, ""),
    "cleanup_policy":        ("Clean-up", "text", False, "e.g. we leave the site tidy, magnet sweep for nails"),
    "permits":               ("Permits / building regs", "text", False, ""),
}
