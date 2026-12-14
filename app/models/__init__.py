"""Data contracts shared by every module. Change these only together with all their users.

All ids are strings. All timestamps are timezone-aware UTC datetimes (db.now()).

COLLECTIONS
-----------
tenants
    _id            "t_..."
    name           business name
    website        "https://example.co.uk"
    domains        ["example.co.uk", "www.example.co.uk"]    widget only works on these (+ localhost)
    region         "uk" | "us"                                 vocabulary, voice accent, phone format
    vertical       "roofing_guttering"
    public_key     "pk_..."   used by the widget, safe to expose
    admin_token    "sk_..."   owner dashboard bearer token, secret
    strict_mode    {"chat": bool, "voice": bool}               strict: never ask the LLM live
    voice          Kokoro voice id, e.g. "bf_emma" (uk) / "af_heart" (us), or "clone:<voice_clones id>"
    voice_speed    0.85..1.25 (default 1.0); audio keys use the spec "bf_emma~110" when not 1.0
    tone           "friendly"|"professional"|"calm"|"upbeat" (industry pack TONES)
    verified       bool                                         domain ownership confirmed (the tag was on the home page at the
                                                                last check; a check that finds it gone clears it)
    verified_at    when the tag was last found                  (businesses verified before this was kept: none)
    verify_token   "va-verify-..."                              for <meta name="voice-agent-verify">
    install        {"seen_at": dt, "page": url} | None           set by the widget's first ping
    forwarding     see industry pack FORWARDING_DEFAULT (rules + numbers); each rule has enabled: bool
    kb_version     int, bumped on publish
    timezone       optional IANA name; default Europe/London (uk) / America/New_York (us)
    branding       {"color": "#rrggbb", "text_color": "#ffffff"|"#111111", "logo_url": str|None,
                    "assistant_name": str|None, "launcher": "icon"|"logo", "position": "right"|"left"}
                   optional; defaults #1f6feb / icon / right. Logo files: DATA_DIR/media/<tenant>/brand/<sha1>.<ext>
                   (app/api/branding.py; branding_of(tenant) fills defaults)
    call_enabled   bool (default True while testing)            live call button; also needs feature live_calls unless CALL_FOR_ALL_PLANS
    telephony      {"provider": "twilio", "phone_number": "+44...", "enabled": bool}   optional (app/voice/twilio.py)
    created_at

profiles        one per tenant, the structured facts
    _id            tenant_id
    fields         {key: Field}, keys from industry pack PROFILE_FIELDS
        Field = {"value": any, "origin": "crawl"|"llm"|"owner_edit", "pinned": bool,
                 "source_url": str|None, "confidence": float 0..1, "updated_at": dt}
    review         [{"key", "kind": "conflict"|"low_confidence", "crawled_value", "current_value",
                     "source_url", "at", "quote"?}]   items the owner must confirm;
                                              quote = verbatim supporting text for LLM-proposed values
    updated_at

pages
    tenant_id, url, title, text, hash (sha256 of text), status "ok"|"error"|"stale",
    missed_crawls int, crawled_at

chunks
    _id, tenant_id, page_url, title, heading, text, hash, vector [float]*384, origin "crawl"|"upload",
    stale bool

coverage        one per tenant: what each layer of a call can answer (app/brain/coverage.py), after every crawl
    _id            tenant_id
    layers         {layer: {"asked", "answered", "missing": [questions]}}
    at

answer_bank
    _id            "ab_..."
    tenant_id
    questions      ["Do you do free quotes?", ...]  paraphrases; matched by embedding
    vectors        [[float]*384, ...]               one per question, same order
    answer         final text the agent says (templates already filled)
    template_key   industry pack key, "site:<hash>" for the website's own questions, or None for owner/LLM-written entries
    source         "pack"|"llm"|"owner"|"site"   site: the website's own FAQ (app/ingest/site_answers.py)
    layer          the layer of a call it belongs to (app/brain/layers), set on the website's own questions
    source_ids     chunk ids / profile keys the answer is based on
    status         "suggested"|"approved"|"hidden"|"deleted"   only "approved" is used live. "deleted": removed by the
                   business (kept on record, never listed, used or recreated by a rebuild), with deleted_at,
                   deleted_by (user id) and status_before_delete
    intent         industry intent key this answers (may trigger an action), or None
    audio          {voice_id: "/media/<file>.wav"}       pre-recorded by voice module
    hits           int
    pack_questions original pack paraphrases (so owner question edits can be diffed)
    hidden_reason  why a rebuild hid it, e.g. a required fact went blank
    updated_at

conversations
    _id "c_...", tenant_id, channel "chat"|"voice"|"phone", visitor_id,
    messages [{"role": "user"|"agent"|"human", "text", "path", "at", "answer_id"?, "sources"?, "layer"?}],
                   layer: on the assistant's replies, the layer that gave it (app/brain/layers: "pricing", "wrap_up"...)
                   decision: {"from", "to", "move", "why", "step", "expected"?, "gap"?} (app/brain/decide.py)
    stage          {"now": layer, "trail": [layers], "handover": {...}}   where the conversation is (app/brain/decide.py)
             role "human" = a team member during a handover (+ "by" user id|None, "name" first name|None);
             agent path "handover" = the waiting line, "released" = back to the assistant; user path "voicemail"
    state    {"flow": None|"qualify", "lead": {field: value}, "asked": [field], "fallbacks": int,
              "human_requests": int, "pending", "kind", "intent", "offer", "retries"}   (brain-internal)
    lead_id, outcome None|"lead"|"forwarded"|"message", created_at, updated_at
    call     {"started_at", "ended_at", "turns": int, "end_reason": "hangup"|"disconnect"|"goodbye"|
              "forwarded"|"silence"|"time_limit"|"error"}   last live call on this conversation (app/voice/call.py)

calls           one per live browser call (app/voice/call.py) or phone call (app/voice/twilio.py)
    _id "call_...", tenant_id, conversation_id, visitor_id, channel "web_call"|"phone"|"phone_bridge",
    call_sid?, from? (Twilio), dial_status?,
    started_at, ended_at (None while in progress), duration_s int, turns int,
    end_reason None|"hangup"|"disconnect"|"goodbye"|"forwarded"|"silence"|"time_limit"|"error",
    first_message_index int   index in conversations.messages where this call's messages start
    lead_id (conversation's at the end) | None, booking_id (conversation state's) | None, forwarded bool

unanswered
    _id, tenant_id, question, count, status "open"|"answered"|"dismissed", first_at, last_at,
    conversation_ids [..], answer_id, norm (normalised question), vector (for dedupe)

leads
    _id "l_...", tenant_id, conversation_id, channel, fields {name, phone, email, postcode, address,
    job, urgency, property_type, storeys, roof_type, insurance, preferred_time, heard_from},
    urgency "emergency"|"soon"|"planning", summary (one line), created_at, notified_at

forward_events
    _id, tenant_id, conversation_id, intent, decision "forward"|"message"|"none", to, reason, at,
    executed_at?, via? "handover"|"twilio_dial"|"callback_bridge", dial_status? (Twilio DialCallStatus)

handovers   a conversation handed to a person on the team (app/handover.py); one open per conversation
    _id "ho_...", tenant_id, conversation_id, channel, status "waiting"|"active"|"closed", reason, urgent bool,
    to_number (E.164, from the forwarding decision), customer {name, phone} (conversation state lead),
    created_at, claimed_at, claimed_by (user id | None for the sk_ key), claimed_by_name, closed_at,
    closed_reason "released"|"closed"|"visitor", last_customer_at, ai_resumed bool (nobody claimed it within
    WAIT_S: the assistant answers again), callback_at (Twilio bridge started), open: true while open
    (unique partial index on conversation_id)

jobs        background work (crawl, rebuild bank, record audio)
    _id "j_...", tenant_id, kind "crawl"|"bank"|"audio", status "queued"|"running"|"done"|"error"|"cancelled",
    progress {"done": int, "total": int, "stage": str}, message, started_at, finished_at

outbox      notifications (log-only until SMTP/SMS are configured)
    _id, tenant_id, channel "email"|"sms", to, subject, body, status "logged"|"sent"|"error", at

bookings    appointments the agent booked (app/booking.py)
    _id "b_...", tenant_id, title, start, end (UTC), customer {name, phone, email, postcode, address, job},
    conversation_id, lead_id, channel, status "confirmed"|"cancelled", created_at, cancelled_at?
    unique (tenant_id, start) among confirmed
    tenants.calendar = {enabled, title, slot_minutes, buffer_minutes, notice_hours, days_ahead,
                        max_per_day, hours (text, None = profile office hours), busy_ics_url, feed_token}

voice_scripts   reading scripts for voice cloning (app/api/voice_clone.py); TTL: removed a day after expiry
    _id "vs_...", tenant_id, text (shown to the owner), paragraph, words [4 random words], business_name,
    speaker_name|None, created_at, expires_at (created + 15 min), used_at|None   (one upload per script)

voice_clones    the owner's cloned voice (app/voice/clone.py); one per tenant (a newer one replaces it once ready)
    _id "vc_...", tenant_id, status "processing"|"ready"|"failed", speaker_name, created_at, ready_at,
    seconds (speech in the reading), message, quality {"score": 0..1, "notes": [str]}, engine,
    consent {speaker_name, script_id, script_text, transcript, checks {consent_score, name_heard,
             missing_words, overlap}, recorded_at, ip, user_agent, audio_sha256, audio_bytes, audio_mime}
    files: DATA_DIR/voices/<tenant>/<clone id>/ (original recording = evidence, reference clip, voice state),
    recordings: DATA_DIR/media/<tenant>/<clone id>/*.wav; all deleted with the clone

kb_versions
    _id, tenant_id, number, published_at, eval {"passed", "total", "failures": [...]}

BILLING (app/billing)
    tenants.billing   {plan_id, status "trialing"|"active"|"past_due"|"canceled"|"none", provider "stripe"|"paddle"|"manual",
                       customer_id, subscription_id, interval "month"|"year", current_period_end, trial_ends_at,
                       trial_started_at, cancel_at_period_end, discount {code, description, ends_at}|None,
                       overrides {features_add: [], features_remove: [], limits: {}}, last_payment_at}
    tenants.referral_code "ABC234" (unique, made lazily)   tenants.referred_by_code (from ?ref=)
    tenants.referral_terms  per-referrer override of the referral program (same shape, + version, updated_at)
    tenants.suspended bool, suspended_reason, suspended_at      (platform admin)
plans       _id slug, name, tagline, price {month, year} (cents), currency "gbp"|"usd", features [key], limits
            {messages_per_month, call_minutes_per_month, seats, websites} (None = unlimited), highlighted, contact_sales,
            custom (made for one org: tenant_id), active (False = archived), sort, provider_price_ids
            {stripe: {month, year}, paddle: {month, year}}, provider_auto (prices made on the fly), created_at, updated_at
coupons     _id "cp_...", code (uppercase, unique), description, kind "percent"|"amount"|"free_months"|"trial_days",
            value, currency, duration "once"|"repeating"|"forever", duration_months, max_redemptions, redeemed_count,
            expires_at, plan_ids [], issued_to [tenant_id] (empty = anyone), active, created_by, created_at,
            provider_ids {stripe: {coupon, promotion_code}, paddle: {discount, locked}}, batch?, sync_error?
coupon_redemptions  _id, coupon_id, code, tenant_id, at      unique (coupon_id, tenant_id)
referrals   _id "rf_...", referrer_tenant_id, referee_tenant_id (unique), code, status "signed_up"|"converted"|
            "rewarded"|"void", terms (snapshot: enabled, referee, referrer, tiers, version, source "program"|"override",
            at), referee_discount (coupon-like dict)|None, referee_discount_used_at, referrer_reward {kind, value,
            amount_cents, currency, credit_id, conversion_number}|None, created_at, converted_at, rewarded_at,
            paid_cents / paid_currency (the first payment: the reward is never more), reward_due_at (held until then,
            app/billing/referrals.py release_due), voided_at / void_reason
credits     _id "cr_...", tenant_id, amount_cents (+ credit, - used), currency, reason, referral_id, at, provider_applied
            pushing_at / first_try_at (push claim, app/billing/credits.py), applied_at, needs_check (couldn't confirm
            with the provider whether an old attempt landed: not re-sent until someone checks)
billing_settings  _id "referrals": the referral program {enabled, referee, referrer, tiers, version, updated_at, updated_by}
billing_events    _id, tenant_id, type, provider, event_id, details, at        log of every billing change
webhook_events    _id "<provider>:<event id>", type, at        processed webhooks (idempotency; TTL 90 days)
billing_checkouts _id "<provider>:<checkout id>", tenant_id, provider, plan_id, interval, price_id, coupon_code, at,
                  expires_at (TTL)       checkouts we started (Paddle): their webhooks are matched to a business here
platform_audit    _id, at, user_id, email, action, target, details           every platform admin change

MODULE INTERFACES
-----------------
app.ingest.pipeline.start_crawl(tenant_id, max_pages=None) -> job_id     runs in a background thread
app.ingest.pipeline.recrawl(tenant_id) -> job_id                          diff-aware re-crawl
app.ingest.pipeline.cancel_crawls(tenant_id)                               jobs.status -> "cancelled"
app.ingest.verify.check(tenant) -> (result, why)                          meta tag check: found|missing|unreachable|no_website
app.ingest.verify.record(tenant, result)                                  found: verified + verified_at; missing: unverified
app.ingest.verify.check_domain(tenant) -> bool                            both, one call

app.industry.roofing_guttering                                            constants + pure functions
    PROFILE_FIELDS, INTENTS, PACK, GUARDRAIL_PATTERNS, FORWARDING_DEFAULT, QUALIFY_FIELDS,
    VOCAB, GREETING, FALLBACK, fill_template(text, fields, region) -> str|None

app.brain.bank.rebuild_bank(tenant_id) -> int    (re)generate pack entries from the profile, keep owner edits
app.brain.bank.invalidate(tenant_id)             call after any answer_bank / chunk change
app.brain.respond.respond(tenant, conversation, text, channel, dry_run=False) -> Reply dict:
    {"text": str, "path": "bank"|"fact"|"llm"|"fallback"|"flow"|"safety"|"greeting",
     "answer_id": str|None, "sources": [..],
     "actions": [{"type": "forward", "to", "reason", "no_answer_seconds"} |
     {"type": "lead_saved", "lead_id"} | {"type": "end"} |
     {"type": "handover", "id", "status", "number", "since", "agent"}], "filler": bool}
    path "handover": text "" while a person has the conversation (the visitor's message is only stored).
    It mutates and saves the conversation (state with $set, new messages with $push).
app.handover: start(tenant, conv, channel, reason, to, urgent) -> (doc, created); visitor_turn(conv, text);
    claim / human_message / end(ho, "released"|"closed"|"visitor"); enabled(tenant) (plan feature "human_handover")

app.voice.tts.synthesize(text, voice) -> bytes (wav)          voice "clone:<id>[~pct]" -> app.voice.clone
app.voice.clone.enroll(tenant_id, wav_bytes) -> clone_id      clone.synthesize(clone_id, text, speed) -> wav
app.voice.clone.delete(tenant_id, clone_id)
app.voice.tts.cached_audio(tenant_id, answer) -> url|None   pre-recorded file for an answer
app.voice.stt.transcribe(audio_bytes, mime) -> str
app.voice.audio_cache.record_bank(tenant_id) -> job_id      pre-record all approved answers

app.notify.send(tenant, channel, to, subject, body) -> outbox id

app.billing.entitlements.has_feature(tenant, key) -> bool   keys: chat, voice_replies, live_calls, booking,
    human_handover, phone_number, voice_clone, team, custom_branding
app.billing.entitlements.limits(tenant) -> {messages_per_month, call_minutes_per_month, seats, websites}  (None = unlimited)
app.billing.entitlements.plan_of(tenant) -> plan doc (plans.FREE_PLAN when nothing is paid for)
app.billing.hooks.on_tenant_created(tenant)     trial, referral code, referral attribution
"""
