# Hand over to a human

A customer can ask for a real person, or the forwarding rules can decide to transfer (for example an
emergency). There are two layers:

1. **Handover in the chat and browser calls.** This is free and always available when the plan includes
   `human_handover`. A person on the team takes over the chat from the dashboard.
2. **Twilio phone numbers.** These are optional and need server keys and a number per business. They
   cover real phone calls answered by the assistant, real transfers to the team, voicemail, and a
   "call me now" bridge from the website.

Code: `app/handover.py` (rules), `app/api/handover.py` (owner queue and widget routes),
`app/voice/twilio.py` (phone), `app/api/telephony.py` (number settings). The API contracts are in
`app/main.py` and the data shapes in `app/models.py`.

## 1. Handover in the chat

```
visitor: "can I speak to a person?" ──> brain human()       ┐
forwarding rule says "forward" (e.g. emergency) ──> action() ┴─> handovers {status: waiting}
                                                                 + email/SMS to the owner with a link to
                                                                   /dashboard#/conversations/<id>
widget: "Connecting you to the team…" [Call 01234 567890] [Call me now*] [Keep chatting with the assistant]
        polls /conversation/<id>/updates every 2.5 s while waiting or active

dashboard: claim ──> active: the assistant stops replying; visitor messages are only stored
           message ──> conversation.messages {role: "human"} ──> widget shows "Sam from AntiAqua"
           release ──> closed: "I'm back. Is there anything else I can help with?" and the assistant answers again
           close   ──> closed
```
\* Only shown when Twilio can bridge the call (see below).

The rules:

- **One open handover per conversation.** A unique partial index (`open: true`) enforces it, so asking
  again doesn't open a second one.
- **The trigger reuses the existing logic.** The `human` intent (keywords + classifier) and
  `forwarding.decide()` decide when to hand over; nothing new detects intent. In chat a human request
  hands over at once. A "forward" rule (emergency, an existing job in office hours, and so on) hands
  over *and* keeps the qualification flow going, so the team gets the name and number while they come
  online.
- **While waiting, the assistant says one line and then stays quiet.** The exception is when it is taking
  details: an emergency flow carries on until the lead is saved. If nobody claims the handover within
  `WAIT_S` (3 minutes), the next visitor message gets "Sorry, nobody from the team is free just yet. I'll
  keep helping in the meantime." and the assistant answers normally. The handover stays waiting, so the
  team can still join.
- **While active, the assistant never replies.** `respond()` stores the visitor's message and returns a
  Reply with empty text and path `handover`.
- **Messages are appended with `$push`.** The brain no longer replaces the whole conversation document,
  so a team member's message written during a slow LLM turn is never lost.
- **Claiming:** any role (rep and up) can work the queue. If someone else has claimed a chat, others get
  a 409; the owner may step in and take it over.
- **Owner alerts** go through `notify.send` (the outbox). An emergency has the subject "URGENT: ... needs
  the team now", goes to the on-call number by SMS if one is set, and links straight to the conversation.
- **Plans:** `has_feature(tenant, "human_handover")` from `app.billing.entitlements` is used when that
  module exists. Without the module every plan has the feature. Without the feature the old behaviour
  stays: the assistant takes a message for a callback.

### Browser calls

When the brain says "forward" during a live browser call, a handover is opened as in chat. The call
then sends `{"type": "transfer", "number", "mode", "handover_id"}`, says "I've let the team know. Tap the
button on your screen to call them now." and ends with reason `forwarded`. The call screen shows a big
**Call 01234 567890** button. With `mode: "callback"` it also shows **Call me now instead**. The chat
behind the call screen shows the waiting banner and starts polling. The `forward_events` entry gets
`via: "handover"` and the `calls` record `forwarded: true`, so the Calls page shows "Forwarded".

## 2. Twilio phone numbers (optional)

Without `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN` this whole part is off. The webhooks return 404 and
everything else works as before.

### What it does

| | |
|---|---|
| Inbound call | `POST /api/twilio/voice` returns `<Connect><Stream>`. The WebSocket `/api/twilio/stream/{tenant}` runs the same VAD → Parakeet → brain (channel `phone`) → Kokoro pipeline as the browser call, converting 8 kHz μ-law to and from the pipeline's PCM (the encoder is bit-exact with `audioop`). Barge-in sends Twilio a `clear`. Playback is tracked with `mark` events. |
| Limits | The same as browser calls: server call slots, the tenant's `calls_at_once`, and daily call minutes. The call is capped at the smaller of `CALL_MAX_S` and the minutes left today. When busy, callers go to voicemail. Frames over 64 KB are dropped. |
| Caller ID | When it's a valid number for the region, the caller's number fills `lead.phone`, so the assistant doesn't ask for it. |
| Transfer | When the brain says "forward", the reply is played, then the live call's TwiML is swapped through the REST API (`POST /Calls/{CallSid}.json`) for `<Say>Please hold.</Say><Dial timeout="no_answer_seconds" callerId="<business number>">`. |
| No answer | `<Dial action>` → `/api/twilio/dial-status`. No answer, busy or failed goes to voicemail (`<Record>`, up to 2 min). `/api/twilio/recording` then emails the owner the recording link and adds it to the transcript. |
| Call me now | `POST /api/widget/{key}/conversation/{id}/callback` rings the team number first. When they answer, it `<Dial>`s the customer. The customer's number always comes from the chat (lead state), never from the request, so the endpoint can't be used to ring strangers. It runs once per handover. |
| Status | `/api/twilio/status` records the final duration and end state on the `calls` record. |
| Security | Every webhook checks `X-Twilio-Signature` (base64 HMAC-SHA1 of the public URL + the sorted POST params with the auth token). The media stream carries a 2-minute HMAC token in `customParameters`. Our own callback URLs carry a signature over (tenant, conversation). Secrets are never logged. |

### Setting it up

1. **Twilio account:** sign up at twilio.com and upgrade from trial (trial calls play a notice and can
   only reach verified numbers).
2. **Server environment** (`.env`):
   ```
   TWILIO_ACCOUNT_SID=AC...
   TWILIO_AUTH_TOKEN=...
   PUBLIC_URL=https://agent.example.com   # must be the exact public https address Twilio calls
   ```
   `PUBLIC_URL` matters: signatures are checked against it, and the stream URL is built from it
   (`wss://`). If the proxy (Caddy or nginx) doesn't pass WebSockets on `/api/twilio/stream/`, enable it.
3. **Buy a number:** Console → Phone Numbers → Buy a number with **Voice** capability.
   - UK numbers need a regulatory bundle: an address in the number's area, and for some types ID.
     Approval can take 1 to 3 working days.
   - US local numbers need no bundle for voice.
4. **Point the number at us:** Console → the number → Voice configuration:
   - "A call comes in": **Webhook**, `POST`, `https://agent.example.com/api/twilio/voice`
   - "Call status changes": `https://agent.example.com/api/twilio/status`

   Both URLs are returned by `GET /api/admin/telephony` (`webhook_url`, `status_callback_url`). The
   same webhook serves every business: the business is found by the number that was called (`To`).
5. **Connect it to the business:** `PUT /api/admin/telephony {"phone_number": "+441234567890", "enabled": true}`.
   This is owner only. A number can belong to only one business.
6. **Forwarding numbers:** set them in the forwarding settings (`numbers.on_call`, `office`, `sales`) or
   in the profile phone fields. Local formats like "01234 567890" are converted to E.164.

### Costs (approximate, Twilio list prices; check twilio.com/pricing)

| Item | UK | US |
|---|---|---|
| Local number | about $1.15 a month | about $1.15 a month |
| Inbound call (the assistant answering) | about $0.01 a minute | about $0.0085 a minute |
| Media Streams | about $0.004 a minute | about $0.004 a minute |
| Transfer or "call me now" leg (outbound) | about $0.014 a minute to landlines, $0.04 to mobiles | about $0.014 a minute |
| Voicemail recording | about $0.0025 a minute, plus storage | the same |

A transferred call pays for both legs (inbound plus the outbound `<Dial>`) for as long as the person
talks. A "call me now" bridge pays for two outbound legs. The speech recognition, brain and voice run on
our own CPU, so they cost nothing per minute.

### Testing without real calls

No real Twilio call has been made. The flows were checked with FastAPI's TestClient, using correctly
signed webhook requests, a mocked `httpx`, and synthetic μ-law frames over the media-stream WebSocket.
Before going live, make one real call to the number. Check that the greeting plays, that a
transfer rings the forwarding number, and that an unanswered transfer reaches voicemail.
