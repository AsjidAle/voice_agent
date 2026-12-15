"""The system checklist: is this server ready for real customers? Read only."""
from datetime import timedelta

from app.utils import config
from app.models import db
from app.services.billing import providers

def system_checks():
    """[{key, group, status ok|warn|bad, title, detail, fix}]: everything is safe to show (booleans and counts, no secrets)."""
    from app.utils import llm
    now = db.now()
    d7 = now - timedelta(days=7)
    prov = providers.status()
    active = prov["active"]
    live_url = config.PUBLIC_URL.startswith("https://")
    out_ = []

    def add(key, group, ok, title, detail, fix, level="bad"):
        out_.append({"key": key, "group": group, "status": "ok" if ok else level, "title": title, "detail": detail,
                     "fix": None if ok else fix})
    add("llm", "Assistant", llm.available(), "Local AI model is running",
        "Answers questions that aren't in a business's approved answers." if llm.available()
        else "Not reachable, so every assistant is in strict mode (approved answers only).",
        "Start llama-server (SETUP.md step 6) and check LLM_URL.", "warn")
    fails = db.jobs.count_documents({"kind": "crawl", "status": "error", "started_at": {"$gte": d7}})
    add("crawl", "Assistant", fails == 0, "Website reading works",
        f"{fails} failed website reads in the last 7 days." if fails else "No failed reads in the last 7 days.",
        "Open the businesses marked Stuck: most failures are blocked or misspelt websites.", "warn")
    email_fail = db.outbox.count_documents({"status": "error", "at": {"$gte": d7}})
    mail_on = bool(config.BREVO_API_KEY or config.SMTP_URL)
    add("smtp", "Email", mail_on, "Emails are sent",
        ("Sending through Brevo's API." if config.BREVO_API_KEY else "SMTP is set up.") if mail_on
        else "Email isn't set up: sign-up codes, password resets and lead alerts only reach the server log.",
        "Set BREVO_API_KEY and SMTP_FROM (or SMTP_URL) and restart.")
    if mail_on:
        add("smtp_fail", "Email", email_fail == 0, "No failed emails", f"{email_fail} emails failed in the last 7 days." if email_fail
            else "Nothing failed in the last 7 days.", "Check the SMTP login and the sender address.", "warn")
        stuck = db.outbox.count_documents({"channel": "email", "status": {"$in": ["queued", "sending"]},
                                           "at": {"$lt": db.now() - timedelta(minutes=10)}})
        add("mail_queue", "Email", stuck == 0, "Emails leave the queue",
            f"{stuck} emails have waited over 10 minutes (being retried, or no mail worker is running)." if stuck
            else "The mail worker is keeping up.",
            "Check the server log for [mail] lines. With MAIL_WORKER=external, start the worker: python -m app.services.notify", "warn")
    add("provider", "Payments", active != "manual", "A payment provider is switched on",
        f"New businesses pay through {active.title()}." if active != "manual" else "Manual mode: plans switch on without anyone paying.",
        "Add a provider's keys to .env (Paddle, Stripe, Polar or Kelviq), then choose it in Billing settings.", "warn")
    if active == "paddle":
        p = prov["providers"]["paddle"]
        add("paddle_keys", "Payments", p["api_key"] and p["client_token"] and p["webhook_secret"], "Paddle keys are set",
            "API key, client-side token and webhook secret are all set." if p["api_key"] and p["client_token"] and p["webhook_secret"]
            else "One or more of PADDLE_API_KEY, PADDLE_CLIENT_TOKEN, PADDLE_WEBHOOK_SECRET is missing.",
            "Add the missing PADDLE_* keys to .env and restart.")
        if not p.get("keys_match", True):
            add("paddle_pair", "Payments", False, "Paddle keys are from the same account",
                "The API key and the client-side token are from different accounts (one sandbox, one live).",
                "Paste the API key and client-side token from the same Paddle account (both sandbox or both live) and restart.")
        add("paddle_live", "Payments", p["env"] == "live", "Paddle is live", f"Paddle is in {p['env']} mode (going by the keys).",
            "When your domain is approved, paste the live keys (pdl_live_… and live_…) in place of the sandbox ones and restart.", "warn")
    if active == "polar":
        p = prov["providers"]["polar"]
        add("polar_keys", "Payments", p["access_token"] and p["webhook_secret"], "Polar keys are set",
            "Access token and webhook secret are set." if p["access_token"] and p["webhook_secret"]
            else "POLAR_ACCESS_TOKEN or POLAR_WEBHOOK_SECRET is missing.",
            "Add them to the server's .env and restart.")
        add("polar_live", "Payments", p["env"] == "live", "Polar is live", f"Polar is in {p['env']} mode (the token is from Polar's {p['env']} account).",
            "When your Polar account is approved, paste a production access token and webhook secret in place of the sandbox ones and restart.", "warn")
    if active == "kelviq":
        p = prov["providers"]["kelviq"]
        add("kelviq_keys", "Payments", p["api_key"] and p["webhook_secret"], "Kelviq keys are set",
            "API key and webhook secret are set." if p["api_key"] and p["webhook_secret"]
            else "KELVIQ_API_KEY or KELVIQ_WEBHOOK_SECRET is missing.",
            "Set KELVIQ_API_KEY and KELVIQ_WEBHOOK_SECRET in the server's .env and restart.")
        add("kelviq_live", "Payments", p["env"] == "live", "Kelviq is live", f"Kelviq is in {p['env']} mode (the API key is from Kelviq's {p['env']} account).",
            "When you're ready to take real payments, paste the production API key and webhook secret in place of the sandbox ones and restart.", "warn")
    backup = [n for n in ("paddle", "polar", "kelviq", "stripe") if n != active and prov["providers"][n]["configured"] and n not in prov["retired"]]
    if active != "manual":
        add("backup_provider", "Payments", bool(backup), "A backup payment provider is ready",
            f"Ready to switch to: {', '.join(b.title() for b in backup)}." if backup
            else "No second provider is set up, so a problem with the main one would stop new payments.",
            "Add a second provider's keys to .env so you can switch to it in Billing settings.", "warn")
    for n in prov["retired"]:
        left = prov["subscribers"].get(n, 0)
        add(f"retired_{n}", "Payments", left == 0, f"Nobody is still paying through {n.title()}",
            f"{left} business{'es' if left != 1 else ''} still subscribed through retired {n.title()}." if left
            else f"{n.title()} is retired and has no subscribers left.",
            "They're asked to re-enter their card when they open Plan & billing. Email them if it's urgent.", "warn")
    if active == "stripe":
        p = prov["providers"]["stripe"]
        add("stripe_keys", "Payments", p["secret_key"] and p["webhook_secret"], "Stripe keys are set",
            "Secret key and webhook secret are set." if p["secret_key"] and p["webhook_secret"] else "STRIPE_SECRET_KEY or STRIPE_WEBHOOK_SECRET is missing.",
            "Add them to .env and restart.")
        add("stripe_live", "Payments", not p["test_keys"], "Stripe is live", "Using test keys." if p["test_keys"] else "Using live keys.",
            "Switch to live keys when you're ready to take real payments.", "warn")
    add("https", "Security", live_url, "Public address uses HTTPS", config.PUBLIC_URL,
        "Put the app behind Caddy with your domain and set PUBLIC_URL=https://… (SETUP.md, production).", "warn")
    add("session_secret", "Security", bool(config.SESSION_SECRET), "Session secret is set",
        "Set in .env." if config.SESSION_SECRET else "Not set: a random one is kept in the data folder, so sessions break if that's lost or you add a second server.",
        "Set SESSION_SECRET to a long random string (openssl rand -hex 32).", "warn")
    add("proxy", "Security", config.TRUST_PROXY or not live_url, "Real visitor addresses are seen",
        "TRUST_PROXY is on." if config.TRUST_PROXY else "Fine while running locally." if not live_url else "TRUST_PROXY is off behind a proxy, so rate limits see the proxy's address.",
        "Set TRUST_PROXY=1 when running behind Caddy or nginx.", "warn")
    add("legal", "Business details", bool(config.LEGAL_ADDRESS) and config.LEGAL_ENTITY != "Reyoz", "Company name and address are set",
        f"{config.LEGAL_ENTITY}, {config.LEGAL_ADDRESS}" if config.LEGAL_ADDRESS else "LEGAL_ADDRESS is empty, so the Terms don't show who you are.",
        "Set LEGAL_ENTITY, LEGAL_ADDRESS and LEGAL_JURISDICTION in .env (needed for Paddle's review).", "warn")
    from app.services import backups
    ready = [b for b in backups.listing()["backups"] if b["status"] == "ready" and b["kind"] != "uploaded"]
    latest = max((str(b.get("made_at") or b.get("created_at") or "") for b in ready), default="")
    recent = bool(latest) and latest >= str(now - timedelta(days=7))
    add("backup", "Data", recent, "There's a recent backup",
        f"Latest backup: {latest[:16].replace('T', ' ')} UTC." if latest else "No backup has been made on this server yet.",
        "Platform admin → Backups → Make a backup, then download it and keep it somewhere else.", "warn")
    from app.http.controllers import twilio
    in_use = twilio.enabled_providers()
    ready_ = [p for p in in_use if twilio.configured(p)]
    names = {"twilio": "Twilio", "signalwire": "SignalWire"}
    tel_ok = bool(ready_)
    add("phone", "Phone calls", tel_ok, "Phone numbers can be connected",
        (" and ".join(names[p] for p in ready_) + (" are" if len(ready_) > 1 else " is") + " set up.") if tel_ok
        else "Optional. Without Twilio or SignalWire, businesses can't get a phone number; website calls still work.",
        "Add a Twilio or SignalWire account under Phone calls (or set TWILIO_* / SIGNALWIRE_* in .env).", "warn")
    if "signalwire" in ready_ and not twilio.signalwire_creds().get("signing_key"):
        add("phone_signing", "Phone calls", False, "SignalWire webhook signing key is set",
            "Without the Signing Key, incoming SignalWire webhooks will fail signature verification.",
            "Add your SignalWire Signing Key under Phone calls (or SIGNALWIRE_SIGNING_KEY in .env).", "warn")
    return out_


def checklist():
    checks = system_checks()
    return {"checks": checks, "problems": sum(c["status"] != "ok" for c in checks),
            "blocking": sum(c["status"] == "bad" for c in checks)}
