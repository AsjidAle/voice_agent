# Reyoz: product knowledge for QA

This is what Reyoz does and how its parts fit together. It doesn't list test cases: it's the knowledge you need to
write your own. Where something only happens when an outside service calls us (a callback) or on a timer (a
scheduled job), that's called out, because you can't trigger those from a screen.

Deeper notes on single areas: [handover.md](handover.md) (hand-over to a person and phone calls),
[google-calendar.md](google-calendar.md), [email-routing.md](email-routing.md).

---

## 1. What the product is

Reyoz is an AI receptionist for small businesses, first of all roofing and guttering firms in the US and UK. A
business signs up, gives us its website, and gets an assistant that:

- answers its website visitors in a **chat widget**, by text or by voice;
- takes **live calls**, in the browser and on a real **phone number**;
- answers from what it knows about the business (its website, its profile and its approved answers);
- captures **leads** (name, number, what they need), spots **emergencies**, and **books** inspections into the
  business's calendar;
- **hands over to a person** on the team when the caller asks or a rule says so.

There are three kinds of people, each with their own area:

| Who | Where | What they do |
|---|---|---|
| **Visitors / callers** (the business's customers) | The widget on the business's website; its phone number | Ask questions, leave details, book, ask for a person |
| **Business users** | The dashboard, `/dashboard` (sign in at `/login`, sign up at `/signup`) | Set up and run their assistant, see leads, calls and conversations |
| **Platform admin** (us, Reyoz staff) | `/platform` | Manage every business, plans, billing, email, phone, storage, backups and platform-wide settings |

---

## 2. Key ideas to understand first

| Idea | What it means |
|---|---|
| **Business (organisation, tenant)** | One customer account. Everything (leads, answers, calls, settings) belongs to one business. A person can belong to several businesses and switch between them. |
| **Roles** | Within a business: **Rep** < **Manager** < **Owner**. Reps can work leads and conversations and write answers, but what the assistant says to customers is approved by a manager or the owner. Some screens are owner-only (for example widget **Security**). The platform admin is a separate kind of account. |
| **Region** | **UK** or **US**. Chosen at sign-up; after that only the platform admin can change it. It decides the currency (£ / $), spellings, "postcode" vs "ZIP code" and the default voice. |
| **Plan and features** | What a business can use depends on its plan (section 7). A feature a plan doesn't include is hidden or shows an upgrade prompt. |
| **Draft vs published** | Changes to what the assistant knows (profile, answers and so on) are a draft until **published**. The live widget and phone use the published version. A banner shows when there are unpublished changes. Publishing scores the assistant and can refuse if the score drops (it can be forced). |
| **Answer statuses** | **Suggested** (waiting for approval), **Approved** (used word for word), **Hidden** (not used). Deleted answers are gone for good and never come back from a website re-read. |
| **Strict mode** | Separate for chat and for voice/phone. When strict, the assistant only uses approved answers, profile facts, or "I'll get the team to call you"; it never writes its own answer. |
| **Website read (crawl)** | The assistant reads the business's website to fill the profile and suggest answers. It runs as a background job with progress. A new website address clears what was read from the old one. |
| **Public key / admin key** | The widget uses the business's public key (in the install code). Keys can be rotated from the dashboard; the old one stops working. |
| **Allowed websites** | The widget only works on websites the business has allowed, and the business proves it owns the website (Install screen). |

---

## 3. Business dashboard (`/dashboard`)

Sidebar order, as the business sees it.

| Screen | Address | What it's for |
|---|---|---|
| **Overview** | `#/overview` | Home: counts (conversations, leads, calls, bookings, answered by AI, emergencies), recent activity, setup progress, website read progress and "Read my website again". |
| **Leads** | `#/leads` | People the assistant captured: details, status, notes, emergencies. |
| **Calls** | `#/calls` | Browser and phone calls: duration, transcript, recording (if recording is on), whether it was forwarded. |
| **Conversations** | `#/conversations` | Every chat and call conversation. Also the **hand-over queue**: claim a conversation, type to the visitor as a person, release it back to the assistant or close it. |
| **Business profile** | `#/profile` (+ `#/profile/facts` "More about you") | Facts about the business: services, service area, office hours, prices and so on. Facts read from the website can be confirmed or changed. |
| **Questions & answers** | `#/answers` | Two tabs. **Answer Bank**: an **Answers** tab (suggested and approved together, suggested first, marked "Needs approval") and a **Hidden** tab; add, edit, approve, hide, delete; "Approve all starter answers". **Caller questions** (`#/answers/questions`): what the assistant asks when it takes someone's details. |
| **Your assistant** | `#/assistant` | **Identity** (name, how it introduces itself) and **Voice & tone** (voice, tone, preview; **voice clone**: record a script and the assistant speaks in that voice, on plans that include it). |
| **Playground** | `#/test` | Try the assistant by chat or call before customers do. Uses the draft, not the published version. |
| **Calendar** | `#/calendar` | Tabs: **Availability**, **Calendars** (connect Google calendars; an `.ics` feed), **Bookings** (cancel), **Next 14 days**, **Booking rules**. Office hours can drive booking hours. |
| **Forwarding** | `#/forwarding` | "Who gets the call, and when": rules for when to hand over or forward (for example emergencies, existing jobs in office hours). Emergencies go straight to the on-call phone. |
| **Phone number** | `#/phone` | The business's phone number settings: numbers to ring, no-answer time, office hours, a loop check. Needs a number assigned by the platform admin. |
| **Website widget** | `#/widget` | Tabs: **Install** (choose the allowed websites, add the code with a guide per platform, prove ownership, check it works), **Branding** (logo, colours; detect from the website), **Security** (owner only; key rotation). |
| **Settings** | `#/settings` | Strict mode, appearance (dark/light/system, saved on that device), password, the list of notifications sent. |
| **Billing** | `#/billing` | Plan, checkout, coupon, cancel, pause, resume, the payment provider's portal. |
| **Team** | `#/team` | Invite people, set roles, remove people, team settings. |
| **Referrals** | `#/referrals` | The business's referral link and the rewards it has earned. |

Signed-out pages: `/login`, `/signup` (with an optional `?plan=` and `?interval=` from the pricing page, and a
referral code `?ref=`), `/reset`, email confirmation by code (`#/start/verify`), two-factor sign-in.

---

## 4. The website widget (what visitors see)

The business adds one script tag to its website (`/widget.js`; `/widget-call.js` for calls). The widget:

- loads its **config** (name, colours, the questions it suggests, which depend on the business's **category**,
  and the line under the chat, which the platform admin controls);
- **chats**: the visitor types, the assistant replies; it can collect details and save a lead, book a slot, or
  say it'll get the team to call back;
- **voice replies**: the visitor talks, speech is transcribed, the reply is spoken (Pro and up);
- **live call in the browser** (Business and up): a full spoken conversation over a WebSocket;
- **chat memory**: on plans with it, the chat survives a page reload for a set number of hours;
- **hand-over to a person**: "Connecting you to the team…", then either a person types back or, after 3 minutes
  unclaimed, the assistant carries on. The visitor can also get a **Call** button, and **Call me now** (our phone
  rings them and connects them to the team), when the business has a phone number;
- **call from the website to the team** ("web transfer"): the visitor taps Call, holds, and the business's phone
  rings.

Only on allowed websites, only with a valid public key, and within the plan's monthly message and call-minute limits.

---

## 5. Phone calls (Twilio)

Off until the platform admin enters the Twilio account (Platform admin → Phone calls) and assigns a number to a
business. Then:

- an **incoming call** to the business's number is answered by the assistant (same brain as the widget);
- it can **transfer** to the team: the team member hears a short **whisper** ("call from Reyoz about…") and accepts;
  if nobody answers, the caller leaves a **voicemail**;
- the call is **recorded** if recording is on (with a spoken notice; the text is set by the platform admin);
- the call shows on **Calls**, and the owner gets an alert.

---

## 6. Notifications (emails to businesses and users)

Sign-up codes, password resets, lead cards, emergency alerts ("URGENT: … needs the team now"), call messages and
hand-over alerts are all emails. They are never sent inside the request: they go into a queue (the **outbox**) and a
background worker sends them (section 10). The business sees what was sent under Settings → Notifications sent.

Two email services: **Brevo** and **Resend**. Account emails (codes, resets) try Brevo first; alerts try Resend
first; each falls back to the other. With no email service configured, emails are stored as "logged" instead of
sent. SMS is not wired up yet.

---

## 7. Plans, billing, coupons, referrals

| Plan | Features | Main limits |
|---|---|---|
| **Free** | Website chat | 100 messages a month, 1 seat |
| **Starter** | Chat, booking | 1,000 messages, 1 seat, 1 Google calendar |
| **Pro** | + voice replies, hand-over to a person, custom branding, team | 5,000 messages, 3 seats, 2 calendars |
| **Business** | + live browser calls, phone number, chat memory | 20,000 messages, 1,000 call minutes, 10 seats, 3 websites, 5 calendars |
| **Enterprise** | Everything; custom limits; "contact sales" | Set per business |

These are the defaults: the platform admin can change plans, make custom plans for one business, and override
features and limits for one business.

- **Currency** follows the region: UK pays in £, US in $.
- **Payment providers:** Stripe, Paddle, Polar and Kelviq are built in. Only **one is active** at a time (Platform
  admin → Billing). Checkout and the "manage billing" portal go to the active provider; the result comes back to us
  by **webhook** (section 9).
- **Subscription actions:** checkout, cancel, pause, unpause, resume. Status includes trialing, active and others;
  period end and "cancels at period end" are shown.
- **Coupons:** percent off, amount off, free months, or a free trial (up to 365 days). Single or bulk; can be issued
  to a business.
- **Credit:** the platform admin can add account credit to a business.
- **Referrals:** a business shares its link; when the referred business pays, the referrer's reward waits **30 days**
  (refunds within 14 days cancel it) and is then released by a scheduled job. Terms can be set per business.

---

## 8. Platform admin (`/platform`)

Signs in separately, and every session needs a code from an authenticator app (two-step sign-in). Sidebar:

| Screen | What it's for |
|---|---|
| **Overview** | Platform-wide numbers, insights and a setup checklist. |
| **Businesses** (`#/orgs`) | Every business. Per business: summary, **View as owner** (opens their dashboard, logged in the audit log), suspend / unsuspend, **Region**, where they work, plan, features and limits, chat widget (category, the line under the chat), people, credit, referral terms, billing history, delete. Also create a business. |
| **Users** | Every user: edit, reset password, delete. |
| **Plans** | Create, edit, retire plans. |
| **Coupons** | Create (single or bulk), edit, delete, issue. |
| **Referrals** | Programme settings; approve / change the status of referrals. |
| **Billing** | Which payment provider is active, retired providers. |
| **Email** | Outreach email: templates (block editor or HTML), contacts (import, email check, tags, stage, market), campaigns (audience by tag, daily limit, test, start / pause / cancel), messages sent (status, resend), the **inbox** (copies of mail sent to @reyoz.com addresses), service settings and allowances. |
| **Phone calls** | The Twilio account; assign numbers to businesses. |
| **Storage** | Where files are kept (local disk or cloud: S3 / R2), test, move files. |
| **Backups** | Make, upload, download, restore, delete a full backup. |
| **Recording** | Call recording on or off, the spoken notice, how long recordings are kept. |
| **Voice calls** | Platform-wide call settings (silence check-ins, pronunciations), with a preview. |
| **Categories** | Kinds of business and the questions the widget suggests for each; the default category. |
| **Lead clean-up** | Leads saved with words that aren't details ("Like" as a name, "8" as a phone number), to clean up. |
| **Voice engine** | Which voice-cloning model is used, and the hardware it runs on. |
| **Identity / Facts / Questions** | Platform-wide defaults for the assistant's identity, the business facts it asks for, and the caller questions. Businesses start from these. |
| **System** | Health of the platform's parts. |
| **Audit** | Every change made by a platform admin, and billing events. |

**Deleting a business:** erase now, or switch it off and erase it after a grace period (**7 days** by default;
"Restore" brings it back until then). It needs the business's name and the admin's password (or a deletion key).
Too many wrong attempts lock deleting for a while.

---

## 9. Callbacks: things outside services call

None of these are triggered from a screen. To test them, the outside service has to be set up and pointed at the
server, or the request has to be sent the way that service sends it (each one is signed or carries a secret; an
unsigned or wrongly signed request is refused).

| Who calls | Address | When | Needs |
|---|---|---|---|
| **Twilio** (incoming call) | `POST /api/twilio/voice`, then a WebSocket `/api/twilio/stream/{business}` | A call to a business's number | Twilio account in Platform admin → Phone calls, a number assigned. Without Twilio these return 404 |
| **Twilio** (call progress) | `POST /api/twilio/status` | A call starts, rings, ends | As above |
| **Twilio** (transfer) | `POST /api/twilio/dial-status`, `/api/twilio/whisper`, `/api/twilio/whisper-accept` | The assistant transfers to the team; the team member hears the whisper and accepts; the result of the transfer | As above |
| **Twilio** (voicemail / recording) | `POST /api/twilio/recording` | A recording is ready | As above, recording on |
| **Twilio** (website → team call) | `POST /api/twilio/web-answer`, `/api/twilio/web-accept`, `/api/twilio/web-leg`, WebSocket `/api/twilio/web-bridge/{business}` | A visitor taps Call in the widget and is connected to the business's phone | As above, plus the business's number to ring |
| **Payment provider** | `POST /api/billing/webhook/stripe` · `/paddle` · `/polar` · `/kelviq` | Checkout completed, subscription changed, paid, failed, refunded, cancelled | The active provider's webhook pointed here, with its signing secret on the server. Only the active one matters |
| **Brevo / Resend** (delivery events) | `POST /api/mail/webhooks/brevo/{token}`, `POST /api/mail/webhooks/resend` | An outreach email is delivered, bounces, is marked spam, opened, clicked | Webhooks set in Brevo and Resend. Bounces and spam complaints stop that address being emailed again |
| **Cloudflare Email Worker** | `POST /api/mail/inbound` | Someone emails an @reyoz.com address | The worker in `deploy/cloudflare/`, with the shared secret ([email-routing.md](email-routing.md)) |
| **Google** (sign-in redirect) | `GET /api/admin/calendar/google/callback` | A business connects a Google calendar | Google OAuth client set up ([google-calendar.md](google-calendar.md)) |
| **Calendar apps** | `GET /api/calendar/{business}/{token}.ics` | The business's calendar app checks the bookings feed | The feed link from Calendar → Calendars |
| **Email recipients** | `GET` / `POST /u/{token}` (unsubscribe, incl. one-click), `/t/o/{id}.gif` (open), `/t/c/{id}/{n}` (click) | Someone opens, clicks or unsubscribes from an outreach email | Tracking on for that email |
| **Uptime monitor** | `GET /health` | Every few minutes | — |
| **Search engines** | the IndexNow key file at the site root | Bing and others confirm the site's changed pages | — |

---

## 10. Scheduled and background jobs

These run inside the app on their own, or from the server's cron. You see their results on screens, not the jobs
themselves.

| Job | When | What it does | Where you see it |
|---|---|---|---|
| **Notification sender** | Continuously | Sends queued emails (section 6). On failure retries after 30 s, 2 min, 10 min, 30 min; gives up after 5 tries | Settings → Notifications sent (queued / sent / error) |
| **Outreach email sender** | Continuously, one email every 0.6 s | Sends campaign and one-off emails from Platform admin → Email. Keeps within each service's daily allowance (Brevo 300, Resend 100 on free plans), holding back a reserve so sign-up codes and alerts always get through, and within each campaign's own daily limit. Retries after 1 min, 10 min, 1 h; gives up after 4 tries. A paused campaign's emails are held | Email → Campaigns and Messages |
| **Email address check** | After contacts are imported | Checks each new address's domain can receive mail | Email → Contacts (valid / risky / invalid / unknown) |
| **Website read** | When a business adds or changes its website, or presses "Read my website again" | Reads the site, fills the profile, suggests answers | Overview progress; Profile; Answers |
| **Business deletion** | When the app starts, then every hour | Erases businesses whose grace period is over | Platform admin → Businesses |
| **Referral rewards** | When the app starts, then every hour | Releases rewards whose 30-day wait is over | Referrals (business and platform admin) |
| **Audio clean-up** | Every hour | Deletes private reply audio older than 24 hours; deletes call recordings older than the retention set in Platform admin → Recording (none when kept forever); retries copying recordings to cloud storage | Calls (recordings disappear after the retention) |
| **Call recording** | After each call | Encodes and saves the recording, at low priority | Calls |
| **Nightly backup** | **02:30 UTC** every night (server cron) | A full backup; keeps the last 7 on the server; emails an encrypted copy | Platform admin → Backups; the backup email |
| **On app start** | Each restart or deploy | Website reads that were running are marked as failed ("Interrupted because the server restarted…"); the home page's live demo assistant is set up; the landing page data is refreshed; search engines are told about changed pages | Overview (a failed read); the home page |

Because the hourly jobs also run at start-up, a restart or deploy runs them straight away.

---

## 11. Public website

| Page | Address |
|---|---|
| Home, with a live demo assistant | `/` |
| Pricing | a section of the home page (`/#pricing`); its buttons go to `/signup?plan=…` |
| Industries and per-industry pages | `/industries`, `/ai-receptionist-for-{industry}` |
| Comparisons | `/compare/{name}` |
| Blog | `/blog`, `/blog/{post}` |
| Legal (Terms, Privacy and others) | `/legal`, `/legal/{page}` |
| Payment pages from the provider | `/pay`, `/checkout/{id}` |
| For search engines | `/robots.txt`, `/sitemap.xml` |

---

## 12. Where things are configured

| Setting | Where |
|---|---|
| Email services (Brevo, Resend), Twilio fallback keys, payment provider secrets, backup email and passphrase, `DELETE_GRACE_DAYS` | Server settings (environment) |
| Twilio account, payment provider, storage, recording, voice engine, categories, plans, coupons | Platform admin screens |
| Everything about one business | Its dashboard, or Platform admin → Businesses → the business |

Ask the developer which of the outside services (Twilio, the payment provider's webhooks, Brevo / Resend webhooks,
the Cloudflare worker, Google OAuth) are connected on the environment you test on. Anything not connected there can
only be checked on an environment where it is.
