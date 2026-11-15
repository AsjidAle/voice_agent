"""FastAPI app: widget API, voice API, owner dashboard API, static files.

    .venv/bin/uvicorn app.main:app --port 3200

HTTP CONTRACTS
--------------
Widget (public key in the path, Origin must be an allowed domain)        app/api/widget.py
    GET  /api/widget/{key}/config      -> {name, greeting, region, voice_enabled, quick_replies: [str]}
    POST /api/widget/{key}/ping        {page}                       -> {ok}   records the install
    POST /api/widget/{key}/chat        {conversation_id?, visitor_id, text}
                                       -> {conversation_id, reply: Reply}     (Reply: app/models.py)
Voice                                                                       app/voice/routes.py
    POST /api/widget/{key}/voice       multipart: audio (webm/ogg/wav), conversation_id?, visitor_id
                                       -> {conversation_id, transcript, reply: Reply, audio_url, filler_url?}
    GET  /api/widget/{key}/greeting    -> {text, audio_url}
Owner dashboard (Authorization: Bearer <admin_token>)                       app/api/admin.py
    POST /api/tenants                  {website, name?, region}    -> {tenant_id, admin_token, public_key, job_id}
    GET  /api/admin/me | PATCH /api/admin/settings
    GET  /api/admin/jobs               POST /api/admin/crawl     POST /api/admin/recrawl
    GET  /api/admin/profile            PATCH /api/admin/profile  {key: value}   (owner_edit, pinned)
    POST /api/admin/profile/review/{key}   {keep: "current"|"crawled"}
    GET  /api/admin/answers?status=    POST /api/admin/answers   PATCH|DELETE /api/admin/answers/{id}
    POST /api/admin/answers/approve-pack
    GET  /api/admin/unanswered         POST /api/admin/unanswered/{id}/answer  {answer}
                                       POST /api/admin/unanswered/{id}/dismiss
    GET  /api/admin/leads              GET /api/admin/conversations[/{id}]
    GET|PUT /api/admin/forwarding      GET /api/admin/outbox
    POST /api/admin/publish            -> eval result + new kb_version
    GET  /api/admin/install            POST /api/admin/verify
Branding kit (dashboard)                                                    app/api/branding.py
    GET|PUT /api/admin/branding        Branding (below); PUT validates and fills text_color
    POST    /api/admin/branding/logo   multipart `file` (png/jpg/webp, <= 1 MB)  -> Branding
    DELETE  /api/admin/branding/logo   -> Branding
    POST    /api/admin/branding/detect -> {"suggested": Branding-like, "found": [str]}  (not saved)
    Branding = tenants.branding = {"color": "#rrggbb", "text_color": "#ffffff"|"#111111",
               "logo_url": "/media/<tenant>/brand/<sha>.<ext>"|None, "assistant_name": str|None,
               "launcher": "icon"|"logo", "position": "right"|"left"}
    Widget config (GET /api/widget/{key}/config) also returns {"branding": Branding,
               "call_enabled": bool} (call: premium feature; on for every plan while testing)
Voice & tone (dashboard)                                                    app/api/voice_settings.py
    GET|PUT /api/admin/voice           {voice, speed, tone}; PUT re-records the Answer Bank audio
    POST    /api/admin/voice/preview   {voice?, speed?, tone?} -> {text, url}  (greeting, cached)
Voice cloning (dashboard; the owner's own voice, with recorded consent)     app/api/voice_clone.py, app/voice/clone.py
    POST   /api/admin/voice/clone/script  -> {script_id, text, expires_at}  paragraph to read aloud: includes a
                                          consent sentence naming the speaker + business and 4 random words
    POST   /api/admin/voice/clone         multipart: audio (webm/ogg/wav, recorded in the browser), script_id,
                                          speaker_name, consent ("true") -> Clone   (checks the reading matches)
    GET    /api/admin/voice/clone         -> Clone | {"status": "none"}
    POST   /api/admin/voice/clone/preview -> {text, url}   greeting in the cloned voice
    DELETE /api/admin/voice/clone         deletes the samples, the voice and its recordings; voice falls back
    Clone = {"status": "processing"|"ready"|"failed", "id", "speaker_name", "created_at", "seconds",
             "message", "quality": {"score": 0..1, "notes": [str]}, "engine"}
    Using it: PUT /api/admin/voice {"voice": "clone"} once status is "ready" (tts voice spec "clone:<id>")
Calendar & bookings (dashboard)                                           app/api/calendar.py, app/booking.py
    GET|PUT /api/admin/calendar        settings + feed_url + next_slots preview
    POST    /api/admin/calendar/check  read the owner's busy iCal now
    GET     /api/admin/bookings        POST /api/admin/bookings/{id}/cancel
    GET     /api/calendar/{tenant}/{feed_token}.ics    private feed for Google/Outlook/Apple Calendar
    PUT     /api/admin/calendar        also {weekly: {"0": [["08:00","12:00"], ...]}} | {use_office_hours: true}
    POST    /api/admin/calendar/time-off {date, end_date?, all_day, start?, end?, note}   DELETE .../time-off/{id}
    GET     /api/admin/calendar/agenda?days=14   open hours, time off, bookings, busy events per day
Test playground (dashboard; test mode: nothing is saved)                  app/api/playground.py
    GET  /api/admin/test/start         -> {greeting, quick_replies, voice, published}
    POST /api/admin/test/chat          {session_id?, text, channel} -> {session_id, ms, reply, answer?, sources}
    POST /api/admin/test/reset         {session_id}      POST /api/admin/test/speak {text} -> {audio_url}
Live call (hands-free, in the browser)                                    app/voice/call.py
    WS /api/widget/{key}/call?visitor_id=&conversation_id=
      client -> server  binary: PCM16LE mono 16 kHz audio frames (any size, ~20-40 ms)
                        text:   {"type": "played", "id"} | {"type": "mute", "on": bool} | {"type": "hangup"}
      server -> client  {"type": "ready", "conversation_id"} | {"type": "state", "state": "listening"|"thinking"|"speaking"}
                        {"type": "user", "text"} | {"type": "agent", "text", "path", "actions"}
                        {"type": "audio", "id", "url", "last": bool}   one per sentence, play in order
                        {"type": "stop_audio"}   caller barged in: stop and drop queued audio now
                        {"type": "end", "reason"} | {"type": "busy", "text", "url"} | {"type": "error", "message"}
    /widget-call.js    window.VoiceAgentCall.start({base, key, visitorId, conversationId, session, container,
                       onEvent}) -> {hangup()};  (WS url carries ?session=) renders the call screen into `container` (shadow DOM)
Billing (owner only; docs/billing.md)                                      app/api/billing.py, app/billing/
    GET  /api/admin/billing            -> {plan: {id, name, price: {month, year}, currency, features, limits, custom},
                                          status, trial_ends_at, current_period_end, cancel_at_period_end, interval,
                                          provider, usage: {messages, call_minutes, seats}, credits: {balance_cents,
                                          currency, entries: [{at, amount_cents, reason}]}, discount: {code, description,
                                          ends_at}|null, plans: [{id, name, tagline, price, currency, features, limits,
                                          highlighted, contact_sales}], feature_labels, can_checkout, test_mode}
    POST /api/admin/billing/checkout   {plan_id, interval: "month"|"year", coupon?} -> {url} | {activated: true}
    POST /api/admin/billing/portal     -> {url} | {message}
    POST /api/admin/billing/coupon     {code} -> {valid, description?, error?}
    POST /api/admin/billing/cancel | /resume                      -> same as GET /api/admin/billing
    GET  /api/admin/referrals          -> {code, link, terms: {referee, referrer}, stats: {signed_up, converted, rewarded},
                                          referrals: [{name, status, signed_up_at, reward}], credits_balance_cents, currency}
    POST /api/billing/webhook/stripe | /paddle    provider webhooks (signed; idempotent)
Platform admin (user session with platform_admin)                           app/api/platform.py, /platform/
    GET  /api/platform/me | /overview | /billing/provider | /audit | /events
    GET|POST /api/platform/orgs        ?q=&plan=&status=  | {name, website?, region, owner_email, owner_name?, plan_id?}
    GET  /api/platform/orgs/{id}       POST .../suspend {suspended, reason}   PUT .../plan {plan_id | custom, status,
         interval, current_period_end?, trial_days?}   PUT .../overrides {features_add, features_remove, limits}
         POST .../credits {amount_cents, reason}   POST .../members {email, role}  PATCH|DELETE .../members/{member_id}
         GET|PUT|DELETE .../referral-terms   (PUT {terms, apply_to}; DELETE ?apply_to=)
    GET  /api/platform/users?q=        PATCH /api/platform/users/{id} {disabled?, platform_admin?, name?}
         POST /api/platform/users/{id}/reset-password -> {temp_password}
    GET|POST /api/platform/plans       PUT|DELETE /api/platform/plans/{id}   (DELETE archives a plan in use)
    GET|POST /api/platform/coupons     POST .../bulk {count, prefix, terms}   GET|PATCH|DELETE .../{id}
         POST .../{id}/issue {tenant_ids, message}
    GET|PUT /api/platform/referrals/program  (PUT {terms, apply_to: "new_only"|"include_pending"})
    GET  /api/platform/referrals?status=     POST /api/platform/referrals/{id}/status {status, give_reward}
Static
    /widget.js  /widget-call.js (loaded on first call)  /admin/  /platform/  /demo/  /media/<generated audio>
    widget.js <script> attributes: data-agent (public key, required), data-open (start open),
    data-no-ping (don't record an install, used by the demo page)
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config, db, security
from .api import admin, widget
from .middleware import SecurityHeaders, WidgetCORS
from .api import branding
from .api import calendar as calendar_api
from .api import voice_settings
from .api import voice_clone
from .api import playground
from .api import accounts as accounts_api
from .api import billing as billing_api
from .api import platform as platform_api
from . import accounts, billing
from .voice import call as call_routes
from .voice import routes as voice_routes

MEDIA_DIR = config.DATA_DIR / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app):
    security.migrate_plain_tokens()  # before the indexes: the old admin_token index is dropped there
    db.ensure_indexes()
    accounts.ensure_indexes()
    accounts.bootstrap_platform_admin()
    billing.setup()   # indexes, default plans, a trial for businesses made before billing
    # jobs run in this process's threads, so any still "running" died with the last process
    # (v0.1 runs one app process; a job queue with heartbeats replaces this when it scales out)
    db.jobs.update_many({"status": {"$in": ["queued", "running"]}},
                        {"$set": {"status": "error", "finished_at": db.now(),
                                  "message": "Interrupted because the server restarted. Please press "
                                             "\"Read my website again\"."}})
    voice_routes.start_warm()
    yield


app = FastAPI(title="Voice Agent", lifespan=lifespan)

# The widget runs on customers' sites: CORS only for each tenant's own websites (app/middleware.py);
# the origin, session and rate limits are enforced again per request in auth.tenant_for_widget.
app.add_middleware(WidgetCORS)
app.add_middleware(SecurityHeaders)

app.include_router(widget.router)
app.include_router(voice_routes.router)
app.include_router(call_routes.router)
app.include_router(admin.router)
app.include_router(branding.router)
app.include_router(calendar_api.router)
app.include_router(voice_settings.router)
app.include_router(voice_clone.router)
app.include_router(playground.router)
app.include_router(accounts_api.router)
app.include_router(billing_api.router)
app.include_router(platform_api.router)

app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")
app.mount("/admin", StaticFiles(directory=config.STATIC_DIR / "admin", html=True), name="admin")
app.mount("/platform", StaticFiles(directory=config.STATIC_DIR / "platform", html=True), name="platform")
app.mount("/demo", StaticFiles(directory=config.STATIC_DIR / "demo", html=True), name="demo")


@app.get("/widget.js", include_in_schema=False)
def widget_js():
    # Short cache so a widget update reaches customer sites quickly
    return FileResponse(config.STATIC_DIR / "widget.js", media_type="application/javascript",
                        headers={"Cache-Control": "public, max-age=300, must-revalidate"})


@app.get("/widget-call.js", include_in_schema=False)
def widget_call_js():
    return FileResponse(config.STATIC_DIR / "widget-call.js", media_type="application/javascript",
                        headers={"Cache-Control": "public, max-age=300, must-revalidate"})


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/admin/")


@app.get("/health")
def health():
    from . import llm
    return {"ok": True, "llm": llm.available()}
