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
                        {"type": "transfer", "number": "+44...", "mode": "tap_to_call"|"callback", "handover_id"}
                          sent before {"type": "end", "reason": "forwarded"}: show a big tap-to-call button;
                          "callback": Twilio can ring the team then the caller (widget POSTs .../callback)
Handover to a person (docs/handover.md)                                   app/handover.py, app/api/handover.py
  Owner (any role; Bearer token)
    GET  /api/admin/handover?status=waiting|active|closed   (no status: waiting + active)
         -> {items: [Item], counts: {waiting, active}}
         Item = {id, conversation_id, channel, status, reason, urgent, to_number, customer: {name, phone},
                 last_message: {role, text, at, path?}|None, waiting_since, claimed_at, claimed_by_name,
                 closed_at, closed_reason}
    POST /api/admin/handover/{id}/claim     -> Item  (409 if someone else has it; the owner may take over)
    POST /api/admin/handover/{id}/message   {text} -> {message: {role: "human", text, at, name}}  (claims if waiting)
    POST /api/admin/handover/{id}/release   -> Item  back to the assistant (a short hand-back line is sent)
    POST /api/admin/handover/{id}/close     -> Item
    GET  /api/admin/handover/{id}/messages?after=<iso> -> {messages: [{role: "user"|"agent"|"human", text, at,
                                                           path?, name?}], status}
    GET  /api/admin/me                      counts.handover_waiting, invites (waiting for this person)
    Team: inviting an existing account makes an invitation (accounts.invites), never a membership: they accept it.
         DELETE /api/admin/team/invites/{id} (owner)   GET /api/auth/invites   POST /api/auth/invites/{id}/accept|decline
    Login lockouts (app/login_guard.py), checked before the password: 10 wrong per account / 30 per address in 15 min
  Widget (session header; ?visitor_id must own the conversation)
    GET  /api/widget/{key}/conversation/{id}/updates?visitor_id=&after=<iso>   rate-limit kind "poll"
         -> {status: "waiting"|"active"|"closed"|None, handover: {id, status, number, agent ("Sam from X"),
             callback: bool}|None, messages: [team messages + "released" lines after `after`], now}
    POST /api/widget/{key}/conversation/{id}/release   {visitor_id} -> {status: "closed", message|None}
    POST /api/widget/{key}/conversation/{id}/callback  {visitor_id} -> {ok, text}   Twilio bridge: rings the
         team, then the customer's number from the chat (never from the request); once per handover
  Chat Reply actions: {"type": "handover", "id", "status", "number", "since", "agent"}; Reply.path "handover"
  with text "" while a person has the conversation (nothing to show)
Phone numbers (Twilio, optional; TWILIO_ACCOUNT_SID + TWILIO_AUTH_TOKEN)   app/voice/twilio.py, app/api/telephony.py
    GET|PUT /api/admin/telephony  (owner) {enabled, flow} -> {configured, enabled, phone_number, provider,
            webhook_url, status_callback_url, feature, flow, connected, notice}   turning calls on with no number
            gives the business the first free one for its country (app/services/phone_admin.py give_number)
    GET|PUT /api/platform/twilio, POST /api/platform/twilio/assign {number, tenant_id|null, keep}   platform admin:
            the account, and moving / freeing / keeping a number (kept: never given out, never repointed)
    POST /api/twilio/voice         signed webhook (A call comes in)   -> TwiML <Connect><Stream>
    WS   /api/twilio/stream/{tenant}   Twilio Media Streams (8 kHz mu-law JSON frames), token in customParameters
    POST /api/twilio/dial-status   signed <Dial action>: no answer -> voicemail <Record>
    POST /api/twilio/recording     signed <Record action>: voicemail link to the owner
    POST /api/twilio/status        signed status callback: call duration / end on the Calls page
  A website call put through to the team's phones (app/voice/web_transfer.py): the visitor holds in the browser
  while the ring plan rings; whoever presses 1 is joined to them live. WS /api/widget/{key}/call?transfer=1 starts
  a call that goes straight to ringing (the chat's "Call the team" button, after the visitor asked for a person).
    POST /api/twilio/web-answer    signed: a team member picked up -> who's waiting, "press 1" (<Gather>)
    POST /api/twilio/web-accept    signed: 1 pressed -> <Connect><Stream> to web-bridge
    POST /api/twilio/web-leg       signed status callback: that leg ended
    WS   /api/twilio/web-bridge/{tenant}   the team member's audio, relayed to and from the browser call
    /widget-call.js    window.VoiceAgentCall.start({base, key, visitorId, conversationId, session, container,
                       onEvent}) -> {hangup()};  (WS url carries ?session=) renders the call screen into `container` (shadow DOM)
Billing (owner only)                                                      app/api/billing.py, app/billing/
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
    GET|PUT /api/platform/storage      {active: disk|r2|s3, r2: {...}, s3: {...}}  POST .../test/{r2|s3}   where public
         files go (app/object_storage.py); R2/S3 are checked end to end before switching, secrets stored encrypted
         POST .../move   optional: copy the email images already uploaded elsewhere into the store in use, repoint
         templates, campaigns and messages (originals kept) -> {target, found, moved, failed, updated, existing}
    GET|POST /api/platform/backups     list | start one (background)   POST .../upload (raw .tar.gz body, 4 GB)
         POST .../{name}/link -> {url} (5 min, signed)   GET .../file/{name}?exp=&sig= (no session)
         POST .../{name}/restore {confirm: "RESTORE"} (background; backs up the current data first)   DELETE .../{name}
         app/services/backups.py
    POST /api/platform/orgs/{id}/delete {confirm_name, key, now}   now: erase at once (hard delete), else switched off and
         erased after DELETE_GRACE_DAYS   POST .../erase {confirm_name, key}: a scheduled one, now   key: the deletion key, or
         the admin's own password when PLATFORM_DELETE_KEY_HASH isn't set (app/org_deletion.py)
    GET  /api/platform/users/{id}/deletion -> {alone, needs_owner, ...}   DELETE /api/platform/users/{id}
         {confirm_email, key, delete_orgs}: their login for good (never yourself; businesses they're alone in with them)
    Platform admin APIs need a session with the two-step code entered (app/twofa.py): else 403 two_factor_setup |
         two_factor_required. GET /api/auth/2fa  POST /api/auth/2fa/setup -> {secret, uri} (+ an emailed code)
         POST /api/auth/2fa/setup/finish {email_code, code}   POST /api/auth/2fa/verify {code}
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
import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, db, security
from .api import admin, widget
from .api import base as api_base
from .middleware import BodyLimit, HeadAsGet, SecurityHeaders, WidgetCORS, WidgetHostOnly
from .api import branding
from .api import calendar as calendar_api
from .api import voice_settings
from .api import voice_clone
from .api import playground
from .api import pages
from .api import guides
from .api import careers as careers_api
from . import indexnow
from .api import landing
from .api import accounts as accounts_api
from .api import billing as billing_api
from .api import platform as platform_api
from .api import mail as mail_api
from . import accounts, billing, demo, mailer, notify
from .voice import call as call_routes
from .voice import routes as voice_routes
from .api import handover as handover_api
from .api import telephony as telephony_api
from .voice import twilio as twilio_routes
from .voice import web_transfer as web_transfer_routes
from .voice import admin_dialer as admin_dialer_routes

MEDIA_DIR = config.DATA_DIR / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


def _move_cvs():
    from . import careers
    try:
        if careers.move_merged_roles():
            logging.getLogger(__name__).info("Moved applications from merged roles")
        n = careers.move_cvs_to_storage()
        if n:
            logging.getLogger(__name__).info("Moved %s CVs to file storage", n)
    except Exception:   # noqa: BLE001 - tried again at the next start
        logging.getLogger(__name__).exception("Couldn't move CVs to file storage")


@asynccontextmanager
async def lifespan(_app):
    security.migrate_plain_tokens()  # before the indexes: the old admin_token index is dropped there
    db.ensure_indexes()
    from . import notify
    notify.detach_account_mail()   # account mail (resets, codes) never sits in a business's outbox
    from . import google_calendar
    google_calendar.migrate_legacy()   # one connected Google calendar -> the list of calendars
    accounts.ensure_indexes()
    from . import careers
    careers.ensure_indexes()
    threading.Thread(target=_move_cvs, daemon=True).start()   # CVs kept in the database -> the bucket
    accounts.bootstrap_platform_admin()
    branding.restore_media()   # logos kept in the database survive hosts that wipe the disk on restart
    billing.setup()   # indexes, default plans, a trial for businesses made before billing
    from . import platform_config
    platform_config.apply_on_start()   # config/platform.json: settings made in the local platform admin
    from .brain import bank
    bank.refresh_reworded()   # pack answers reworded since businesses' banks were filled
    from . import own_site
    try:
        own_site.ensure()     # our own receptionist's answers about the product (app/own_site.py)
    except Exception:         # noqa: BLE001 - never stops the app starting
        logging.getLogger(__name__).exception("Couldn't refresh our own receptionist's product answers")
    from . import site_snapshot
    if os.environ.get("DEMO_ENABLED", "1") == "1":   # 0 on web-only hosting: the static site has no live demo
        demo.ensure_in_background()   # the home page's live demo assistant
    site_snapshot.refresh_in_background()   # landing page data, served without database reads
    # jobs run in this process's threads, so any still "running" died with the last process
    # (v0.1 runs one app process; a job queue with heartbeats replaces this when it scales out)
    db.jobs.update_many({"status": {"$in": ["queued", "running"]}},
                        {"$set": {"status": "error", "finished_at": db.now(),
                                  "message": "Interrupted because the server restarted. Please press "
                                             "\"Read my website again\"."}})
    voice_routes.start_warm()
    voice_routes.start_private_sweeper()   # personal reply audio is deleted after a day
    notify.start()     # the mail worker: emails are sent here, never inside a request
    mailer.start()     # campaigns and one-off emails from the platform admin (app/mailer.py)
    from . import org_deletion
    org_deletion.start()   # erase businesses whose deletion grace period is over
    from .billing import referrals
    referrals.start()      # referral rewards whose 30-day wait is over
    indexnow.submit_in_background()   # tell Bing & co. about changed pages
    yield
    notify.stop()
    mailer.stop()


app = FastAPI(title="Voice Agent", lifespan=lifespan)
api_base.install(app)   # one response shape for the dashboard APIs (app/api/base.py)

# The widget runs on customers' sites: CORS only for each tenant's own websites (app/middleware.py);
# the origin, session and rate limits are enforced again per request in auth.tenant_for_widget.
app.add_middleware(WidgetCORS)
app.add_middleware(BodyLimit)          # oversized uploads are refused as they arrive (app/middleware.py)
app.add_middleware(SecurityHeaders)
app.add_middleware(WidgetHostOnly)     # the widget's own subdomain (WIDGET_URL) serves only the widget
app.add_middleware(HeadAsGet)          # outermost: HEAD gets the GET answer, minus the body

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
app.include_router(handover_api.router)
app.include_router(telephony_api.router)
app.include_router(twilio_routes.router)
app.include_router(web_transfer_routes.router)
app.include_router(admin_dialer_routes.router)
app.include_router(billing_api.router)
app.include_router(platform_api.router)
app.include_router(mail_api.router)
app.include_router(pages.router)
app.include_router(guides.router)
app.include_router(careers_api.router)
app.include_router(careers_api.api)
app.include_router(indexnow.router)
app.include_router(landing.router)

app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")
app.mount("/app", StaticFiles(directory=config.STATIC_DIR / "admin"), name="app")        # dashboard files
app.mount("/admin", StaticFiles(directory=config.STATIC_DIR / "admin", html=True), name="admin")  # old links
app.mount("/platform", StaticFiles(directory=config.STATIC_DIR / "platform", html=True), name="platform")
app.mount("/demo", StaticFiles(directory=config.STATIC_DIR / "demo", html=True), name="demo")
app.mount("/site", StaticFiles(directory=config.STATIC_DIR / "site"), name="site")   # landing page images (static/site/hero.jpg)


@app.get("/widget.js", include_in_schema=False)
def widget_js():
    # Short cache so a widget update reaches customer sites quickly
    return FileResponse(config.STATIC_DIR / "widget.js", media_type="application/javascript",
                        headers={"Cache-Control": "public, max-age=300, must-revalidate"})


@app.get("/widget-call.js", include_in_schema=False)
def widget_call_js():
    return FileResponse(config.STATIC_DIR / "widget-call.js", media_type="application/javascript",
                        headers={"Cache-Control": "public, max-age=300, must-revalidate"})


@app.get("/health")
def health():
    from . import llm
    return {"ok": True, "llm": llm.available()}
