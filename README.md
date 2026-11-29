# Voice Agent: master plan

A business pastes its website URL. We build a knowledge base from the site, the owner reviews and edits it, and we give them a widget to install. Their visitors can then **chat or talk by voice** with an agent that answers only from that knowledge. The agent can also **take phone calls and forward them** to a person. All models are free, open-source and self-hosted: no per-use API fees.

> **Launch vertical: roofing and guttering businesses.** See [docs/roofing-guttering.md](docs/roofing-guttering.md) for the services, profile fields, caller intents, starter answers, guardrails, call forwarding and go-to-market.
>
> Status: plan only, nothing built yet. Draft of 2026-11-14. **Runs on CPU servers only, with no GPU** (budget decision). See section 3.1 for how it stays fast and accurate.

---

## Run it locally

Follow **[SETUP.md](SETUP.md)**: system tools, the code, the local AI models (speech, speech to text, LLM, search, optional voice cloning), MongoDB, configuration, and checks for each step. It is written so a person or an AI assistant can follow it step by step on a fresh machine.

Short version, once the tools and models are installed:

```bash
docker start voice-agent-mongo
nohup llama-server -m models/llm/Qwen3-1.7B-Q4_K_M.gguf --port 8081 -c 4096 -t 8 -ngl 0 --reasoning-budget 0 --alias qwen3-4b > llama.log 2>&1 &
.venv/bin/uvicorn app.main:app --port 3200 --env-file .env
```

Then sign up a business at http://localhost:3200/signup, open the dashboard at http://localhost:3200/dashboard and the platform admin at http://localhost:3200/platform/.

| Folder | What's in it |
|---|---|
| [app/ingest/](app/ingest/) | Crawler, cleaning and chunking, roofing fact extraction, diff-aware re-crawl, domain verification |
| [app/industry/](app/industry/) | Roofing and guttering profile fields, intents, ~94 starter answers, guardrail patterns, forwarding defaults |
| [app/brain/](app/brain/) | Answer Bank, retrieval, guardrails, the reply loop, forwarding decisions, the publish eval |
| [app/voice/](app/voice/) | Kokoro TTS, Parakeet STT, pre-recorded audio, the `/voice` endpoint, the phone provider boundary (log-only) |
| [app/api/](app/api/) | Widget API and owner dashboard API |
| [static/](static/) | `widget.js` (embeddable, Shadow DOM), the owner dashboard, the demo page |

Contracts for every collection and module are in [app/models.py](app/models.py), and the HTTP routes in [app/main.py](app/main.py).

**Billing, coupons, referrals and the platform admin** (plans and feature entitlements, Stripe / Paddle / manual payments, discount codes, the referral program, and the operator UI at `/platform/`): the code is in `app/billing/` and `app/api/platform.py`.
**Crypto payments (planned):** how each payment is matched to the business that made it, processors, renewals and phases: see [docs/crypto-payments.md](docs/crypto-payments.md).

**Measured on an M1 Pro, CPU only** (real site: 94 pages, 58 approved answers; llama.cpp `-ngl 0 -t 8`):

| Reply path | Chat | Voice (upload → audio ready) |
|---|---|---|
| Answer Bank / fact / greeting / fallback | 10–40 ms | 110–260 ms (pre-recorded) |
| Emergency (safety line + forward) | ~95 ms | ~0.8 s (pre-recorded sentences + one new one) |
| Strict LLM, **Qwen3-1.7B** Q4_K_M (default) | 0.85–1.5 s | off by default (strict mode) |
| Strict LLM, Qwen3-4B-Instruct-2507 Q4_K_M | 1.8 s ("not found") – 3.8 s (answer) | off by default |
| Speech-to-text, Parakeet int8 | | 100–175 ms for a 2–5 s utterance |

The CPU LLM is limited by prompt reading (1.7B: ~245 tokens/s, 4B: ~110 tokens/s on 8 cores), so prompts are capped at 2 passages (~220 tokens). Use 8+ physical cores.

The Answer Bank only accepts a match when the visitor's specific terms (conservatory, solar, insured, sweeping…) also appear in the answer, so near-miss trades fall through to "the team will call you back" instead of getting the wrong answer.

**Also in v0.1:**
- **Branding kit** (dashboard → Branding): colour, logo, assistant name, launcher and position, or detect them from the website.
- **Live call button** in the widget: a hands-free browser call with turn-taking and interruptions (`app/voice/call.py`, `static/widget-call.js`). It's a premium feature, on for every plan while testing (`CALL_FOR_ALL_PLANS=1`).
- **Calendar booking** (dashboard → Calendar & bookings): the agent offers free slots and books one. Features direct 2-way **Google Calendar** integration (OAuth 2.0, see [docs/google-calendar.md](docs/google-calendar.md)) so bookings appear instantly in the owner's Google Calendar and busy times block appointment slots. Also supports private iCal feed subscriptions and iCal busy blocking ([app/booking.py](app/booking.py), [app/google_calendar.py](app/google_calendar.py)).
- **Availability** (Calendar & bookings → Availability): weekly hours with several ranges per day (e.g. 8–12 and 1–5), and time off for single days, date ranges or some hours on those days. Time off blocks slots and appears as "Unavailable" in the iCal feed; the **Next 14 days** tab shows open hours, time off, bookings and busy events from the owner's calendar together.

**Security** ([app/security.py](app/security.py), dashboard → Security). The threat model is at the top of the module.
- **Website allowlist:** the widget only works on each business's own websites (optionally subdomains). Requests with no Origin are refused, and CORS headers are only sent back to allowed origins.
- **Session tokens:** short-lived and tied to the website. Chat, voice and calls must present one.
- **Rate limits:** per client IP and per business on every widget endpoint, failed dashboard logins and sign-ups.
- **Daily caps:** per business on messages, call minutes, and calls at the same time.
- **No internal fetches:** the crawler, logo detection and calendar reads refuse private and internal addresses, redirects included.
- **Hashed dashboard keys:** stored as hashes, and both keys can be rotated from the dashboard.
- **Headers:** a strict CSP and no framing for the dashboard, plus nosniff and HSTS on HTTPS.
- **Blocked-request log:** shown on the Security page, with a one-click "this is my website".

The checks add no measurable latency: chat replies still take about 22 ms on the server. For production, set:

```bash
PUBLIC_URL=https://reyoz.com   # turns DEV_MODE off: no localhost, no public sign-up
ADMIN_BOOTSTRAP_TOKEN=<random>            # code needed to create a business
SESSION_SECRET=<random 48+ chars>         # same value on every app server
TRUST_PROXY=1                             # behind Caddy/nginx, so rate limits see the real client IP
```

Limits are per process (in memory). With several app servers, move them to Redis.

**Not built yet:**
- Real phone numbers and call transfer. This needs a SIP provider account; `app/voice/phone.py` is the boundary.
- SMS and email delivery. Messages are logged until `SMTP_URL` is set, and land in `outbox`.
- Two-way Microsoft Outlook/365 Calendar API sync (Google Calendar 2-way sync is built; see [docs/google-calendar.md](docs/google-calendar.md)).
- Storm mode across tenants.
- Sites that need JavaScript to render (no Playwright yet).

---

## 1. The customer journey

```
 1. Sign up ──> 2. Paste URL ──> 3. We crawl and extract ──> 4. Owner reviews and edits the KB
                                                                       │
 8. Improve <── 7. Watch inbox <── 6. Go live <── 5. Install the widget (and add a phone number)
     └──────── unanswered questions and owner edits feed back into the KB (step 4) ────────┘
```

| Step | What the owner sees | What happens behind it |
|---|---|---|
| 1. Sign up | Email or Google login | Tenant and agent records created |
| 2. Paste URL | "Reading your website…" with a live page count | Crawl job queued, domain ownership check started |
| 3. Extract | Progress: pages, then facts, then FAQs | Crawl, clean, chunk and embed. The LLM extracts structured facts and FAQs |
| 4. Review | A **Business profile** form (hours, services, prices, contacts, policies) and a list of FAQs, each with a link to its source page and a confidence badge | Low-confidence fields are flagged "Please check" |
| 5. Install | Copy one `<script>` line. Guides for WordPress, Shopify, Wix, Webflow and Google Tag Manager | Widget key tied to the allowed domains |
| 6. Go live | "Installed ✓" once the widget pings us, plus a test playground | Live KB version published |
| 7. Inbox | Conversations, calls, leads, and **Questions I couldn't answer** | Transcripts, summaries and tags stored |
| 8. Improve | Answer an unanswered question once, and the agent knows it from then on | The answer becomes a Q&A entry, the KB re-publishes, and the eval suite runs |

---

## 2. Architecture

```mermaid
flowchart LR
  subgraph Customer site
    W[Widget JS<br/>chat + mic]
  end
  P[Phone caller] --> SIP[SIP trunk<br/>Telnyx/Twilio]
  W -- HTTPS/WebSocket --> API
  W -- WebRTC audio --> LK[LiveKit server]
  SIP --> LK
  LK --> VA[Voice agent worker<br/>VAD → STT → Brain → TTS]
  API[API + dashboard] --> BR
  VA --> BR[Brain<br/>retrieve → guard → answer → verify]
  BR --> AB[(Answer Bank<br/>approved answers + audio)]
  BR --> LLM[LLM server<br/>llama.cpp, CPU]
  BR --> VDB[(Qdrant<br/>chunks + vectors)]
  BR --> DB[(MongoDB<br/>tenants, facts, convos)]
  ING[Ingestion workers<br/>crawl → extract → embed] --> VDB
  ING --> DB
  API --> ING
  BR --> TOOLS[Tools: lead, booking,<br/>forward call, email/SMS]
```

**Services**

| Service | Language | Job |
|---|---|---|
| `dashboard` | Next.js (reuse `onboarding-next` auth, Chargebee and Mongo) | Onboarding, KB editor, inbox, analytics, billing |
| `api` | Python (FastAPI) | Widget API, chat streaming, KB CRUD, tokens for LiveKit |
| `ingest` | Python workers + queue (Redis) | Crawl, extract, chunk, embed, re-crawl schedule |
| `brain` | Python library used by `api` and `voice` | Retrieval, guardrails, generation, verification, tools |
| `voice` | Python, LiveKit Agents | Real-time audio pipeline for the widget and phone |
| `llm` | llama.cpp server (CPU) | Serves the open-source LLM: background jobs at low priority, live strict answers at high priority |

The services are in Python because every ML library we need is Python-first. The dashboard can live inside `onboarding-next` as a new product area, or run as its own app.

---

## 3. Open-source model stack

| Role | Model | Runs on | License |
|---|---|---|---|
| LLM (live strict answers) | **Qwen3-4B** (or 1.7B), 4-bit | llama.cpp, CPU | Apache 2.0 |
| LLM (background: extraction, writing the Answer Bank) | Qwen3-8B, 4-bit (slow is fine here) | llama.cpp, CPU | Apache 2.0 |
| LLM alternative | Gemma 3 4B | llama.cpp, CPU | Gemma terms (commercial OK) |
| Embeddings | **bge-m3** (multilingual) or bge-small-en-v1.5 | CPU | MIT |
| Reranker | bge-reranker-v2-m3 | CPU | Apache 2.0 |
| Speech-to-text | **Parakeet TDT 0.6B v2** (English; v3 for other languages) or faster-whisper small | CPU | CC-BY-4.0 / MIT |
| Text-to-speech | **Kokoro-82M** (ONNX) | CPU | Apache 2.0 |
| Voice cloning (owner's own voice) | Kokoro + **OpenVoice v2** tone colour converter (ONNX), Perth watermark | CPU | MIT / MIT |
| Voice activity | Silero VAD | CPU | MIT |
| End-of-turn | Pipecat smart-turn or the LiveKit turn detector | CPU | BSD / Apache |
| Safety classifier | Llama Guard 3 1B or ShieldGemma 2B | CPU | Llama / Gemma terms |
| Crawler | Crawl4AI + Playwright, Trafilatura | CPU | Apache 2.0 |
| Vector DB | Qdrant (or Postgres + pgvector) | CPU | Apache 2.0 |
| Real-time voice | LiveKit server + Agents + SIP | CPU | Apache 2.0 |

Kokoro, Parakeet and the voice tools are already on this Mac, in `local-gen-worker/`.

### Decision: CPU only

The budget covers CPU servers only, so there's no GPU anywhere. Writing answers live with an LLM on CPU is slow (about 1.5–3 s) and is where hallucinations come from. So the design is built to **avoid calling the LLM while someone is waiting**. See section 3.1.

### 3.1 How CPU-only stays fast and doesn't make things up: the Answer Bank

The idea is to do the heavy LLM work **ahead of time, while nobody is waiting**, and have the owner approve it. During a live chat or call, the agent mostly *looks up* answers rather than *writing* them.

```
AHEAD OF TIME (background, slow is fine)             LIVE (visitor is waiting)
────────────────────────────────────────             ─────────────────────────
KB ─> LLM writes ~100–300 likely questions           question ─> embed + match the Answer Bank  (~30–80 ms)
      + short answers, each with its source              │
   ─> number check + groundedness check                  ├─ strong match ─> approved answer
   ─> owner approves / edits ("Answer Bank")             │                  voice: cached audio, plays instantly
   ─> Kokoro pre-records each answer as audio            ├─ fact question ─> template from facts ("We open at 9 am")
                                                         ├─ weak match ──> LLM path (strict, below)
                                                         └─ no match ────> "I'm not sure, I can connect you" + log
```

**Live paths, from most to least used:**

| Path | Share of questions (expected) | Hallucination risk | Voice: end of speech to first audio |
|---|---|---|---|
| 1. **Answer Bank hit:** owner-approved text and pre-recorded audio | 60–80% after a few weeks | **None.** The words were approved by the owner | **~0.3–0.5 s** (speech-to-text finish + match; audio is ready) |
| 2. **Facts template:** hours, address, phone, prices | 10–20% | **None.** The value is copied from a verified field | ~0.4–0.6 s (Kokoro on CPU, short sentence) |
| 3. **Strict LLM:** the answer must quote the source | 5–20% | Very low. Checked before it's spoken | Filler audio at ~0.4 s, then the answer at ~1.5–2.5 s |
| 4. **Fallback:** "I'm not sure, let me connect you" | the rest | None | ~0.3 s (pre-recorded) |

**How the Answer Bank grows:** every path 3 answer and every path 4 question goes to the owner's inbox. One click approves it into the Answer Bank. From then on, that question takes path 1: instant, and it can't be invented. Over the first weeks, the share of slow, riskier answers keeps shrinking.

**Strict LLM rules (path 3):**
- Model: **Qwen3-4B** (or Qwen3-1.7B if the server is small), 4-bit, on llama.cpp. The fixed system prompt is cached, so each turn only reads the question and **at most 3 short passages (~400 tokens)**.
- The model must answer in **at most 2 sentences**, mostly *quoting* the passage, and cite which passage it used.
- Before each sentence is shown or spoken: the **number and entity check** (section 5.3) runs, and so does a **quote-overlap check**: most of the sentence's content words must appear in the cited passage. If either check fails, the agent gives the fallback instead.
- **Strict mode** (the default for voice and phone, and an option for chat) turns path 3 off completely. The agent then only says approved, template or fallback answers, so it **can't** state anything the owner hasn't approved or the site doesn't say. It's less flexible, but nothing can be hallucinated.

**Hiding the LLM delay on voice:** when path 3 runs, a pre-recorded filler plays right away ("Good question, let me check that for you."). Its ~1.5 s covers most of the CPU thinking time, so the caller never hears silence.

### 3.2 What to expect, honestly

- **Hallucination:** in strict mode, **effectively zero**, because every sentence is owner-approved, copied from a verified fact, or "I don't know". With path 3 on, very low but not zero, which is why every path 3 answer is logged for the owner to review.
- **Latency:** most voice answers start in **under half a second**. Questions nobody predicted take 1.5–2.5 s, covered by the filler. No CPU-only system can make *every* new question instant. The Answer Bank turns new questions into instant ones over time.
- **"Intelligence"** here comes from **a clean KB and a well-stocked Answer Bank**, not from model size. On CPU, that's a strength: answers are predictable, consistent and owner-controlled.

### 3.3 CPU server sizing (budget)

| Stage | Server | Holds | ~Cost / month |
|---|---|---|---|
| Build + first customers | 1 × 8-core / 32 GB dedicated box (e.g. Hetzner AX range) | Everything: API, crawler, Qdrant, Mongo, Qwen3-4B, Parakeet, Kokoro, LiveKit | ~$50–70 |
| Growth | 2–3 boxes: one for crawl + background LLM, one or two for live chat and voice | ~10–20 live voice conversations | ~$150–250 |

Dedicated CPU boxes are several times cheaper than AWS on-demand for steady 24/7 load. The background LLM jobs (crawl extraction, writing the Answer Bank) run in a queue at low priority, so they never slow down live conversations.

---

## 4. Knowledge base: extract, edit, keep up to date

### 4.1 Ingestion pipeline

```
URL ─> verify domain ─> discover pages ─> fetch & render ─> clean ─> chunk ─> embed ─> index
                         (sitemap.xml,      (Playwright for   (strip nav,  (300–500 tokens,
                          links, max ~500)   JS sites)         footer, ads)  heading-aware)
                                                          └─> LLM extract ─> Business profile + FAQs
```

- **Domain ownership:** only crawl a site the customer owns, confirmed by a meta tag, a DNS TXT record, or the installed widget. This stops people scraping competitors' sites.
- Respect `robots.txt`, rate-limit to about 1 request per second, and identify our crawler with its own user agent.
- Also accept **PDF and DOCX uploads, pasted text, Google Docs, and manual Q&A pairs**.

### 4.2 Two kinds of knowledge

| Kind | Example | Stored as | Answered how |
|---|---|---|---|
| **Structured facts** | Hours, address, phone, prices, services, booking link, refund policy | `facts` (typed fields, each with `source_url`, `confidence`, `origin`) | Quoted directly. **Prices, hours and numbers only ever come from here** |
| **Unstructured knowledge** | Service descriptions, blog posts, about page, docs | `chunks` in Qdrant (text + vector + metadata) | Retrieval + LLM |

### 4.3 When the owner edits, and when the site changes

Every fact and chunk records its **origin**. Priority from high to low:

```
owner_edit  >  owner_qa (answered from the inbox)  >  upload  >  crawl
```

| Event | What we do |
|---|---|
| Owner edits a fact or FAQ | Save as `owner_edit` and pin it. Re-crawls never overwrite it |
| Owner adds a Q&A | Becomes a high-priority chunk and an eval test case |
| Owner deletes something | Tombstone it, so a re-crawl doesn't bring it back |
| Scheduled re-crawl (weekly, or "Refresh now") | Compare page content hashes. Re-embed only changed pages |
| Re-crawl finds a change to an **unpinned** fact | Update it automatically and log it in the change history |
| Re-crawl finds a change to a **pinned** fact | **Don't overwrite.** Create a "Your website now says X, your KB says Y. Which is right?" review item |
| A page disappears | Mark its chunks stale and ask the owner after 2 missed crawls |

**Draft vs live:** edits go to a draft KB version. **Publish** runs the eval suite (section 5.4), then makes the draft live. Every version is kept, so the owner can roll back with one click.

---

## 5. Guardrails and anti-hallucination

Defense in layers. Each layer is cheap, and together they cover the risks.

### 5.1 Before answering
1. **Safety classifier** (Llama Guard 1B) on the user's message to catch abuse, self-harm and illegal requests.
2. **Prompt-injection screen:** retrieved website text is wrapped as *data*, never instructions. Messages like "ignore previous instructions" are flagged.
3. **Tenant isolation:** every retrieval is filtered by `tenant_id` at the database level, not in the prompt.
4. **Topic scope:** the owner picks allowed topics, and off-topic questions get a polite redirect.

### 5.2 Retrieval gate
- Hybrid search (BM25 + vectors), then the reranker.
- **If the best rerank score is below the threshold, don't call the LLM.** Use the fallback instead: *"I'm not sure about that. I can connect you with the team or take a message."*
- Log every fallback to the **Unanswered questions** inbox.

### 5.3 While and after answering
| Check | How | Chat | Voice |
|---|---|---|---|
| Grounded-only prompt | "Answer only from CONTEXT. If it isn't there, say you don't know. Cite [source ids]." | ✅ | ✅ |
| **Number and entity check** | Every price, date, time, phone number, email, URL and percentage in the answer must appear in the retrieved context or the facts. If not, the sentence is blocked or regenerated | ✅ | ✅ per sentence, before TTS (~5 ms) |
| Groundedness check | A small model checks each sentence against its cited chunks | ✅ before display | ⚠️ async, logged only (latency) |
| Business rules | Never offer discounts, refunds or legal or medical advice unless the KB says so. Never make up policies | ✅ | ✅ |
| Escalation triggers | Asks for a human, anger, complaint, payment problem, emergency words, or 2 fallbacks in a row | Hand off | Forward the call |

### 5.4 Ongoing quality
- **Eval suite per tenant:** when the KB is built, auto-generate ~30 question → expected-fact pairs from it, plus 10 "should refuse" questions. Run it on every publish, and block publishing if accuracy drops.
- Thumbs up and down in chat, plus a post-call summary with a confidence score.
- Weekly email to the owner: top questions, unanswered questions and handoffs.

---

## 6. The agent: chat, voice, actions

### 6.1 Brain loop (shared by chat and voice)

```
message ─> safety ─> intent (question | action | human | smalltalk)
        ─> Answer Bank match ──strong──> approved answer (+ cached audio)
        ─> facts lookup ──hit──> templated answer
        ─> retrieve + rerank ──low score──> fallback + log
        ─> strict mode? ──yes──> fallback + log
        ─> LLM (≤2 sentences, quoting, streamed) ─> number + quote-overlap check ─> out, and log for the owner to review
```

Intent and tool selection (lead, booking, forward) use the embedding classifier and simple rules, not the LLM, so actions are instant too.

**Understanding layer** ([app/brain/understand.py](app/brain/understand.py), instant rules, no model call). It runs before the loop above:

- **Normalise:** texting slang and misspellings become plain words ("hw much 4 guttr cleanin" → "how much for gutter cleaning").
- **Unreadable messages:** emoji, punctuation or keyboard mash get "Sorry, I didn't catch that" and don't count as a failed answer.
- **Topic memory:** the conversation keeps the service and what about it (price, how long, how soon, guarantee). A follow-up
  is rewritten into a full question: "and for gutters?" → "How much is gutter cleaning?", and "how much is it?" after "Do
  you do flat roofs?" → "How much is a flat roof?".
- **Two questions in one message:** both get answered, in order.
- **Yes/no first:** "Are you open Sundays?" → "No, we're closed on Sundays…", and "50-year guarantee?" → "No: our
  workmanship guarantee is 10 years…".
- **Smarter yes and no:** a "yes please" to an answer that mentions the team starts a quote for the service being
  discussed. "No thanks", "thanks" and "bye" get the right reply.
- **Taking details:** an answer must look like a name, phone number or postcode, or it's handled as what it is:
  - a question is answered, then the assistant asks again
  - a complaint is taken as a complaint
  - "I have a question" lets them ask it
  - "sure" moves on
  - "actually my number is…" corrects the number already given
  - refusing skips the detail; refusing both phone and email ends politely
  - "that's all, thanks, bye" saves what we have if we can reach them, then says goodbye
- **Rethink:** a message every rule missed is restated by the local LLM, using the last few lines of the conversation, as
  one standalone question, and tried again once. This only happens on what would otherwise be "I'm not sure", so normal
  replies don't wait. The rewrite may not bring in a service nobody mentioned.

Speech reads phone numbers and postcodes digit by digit ("oh seven seven oh oh…", "L S 1, 4 A B").

**Layers** ([app/brain/layers/](app/brain/layers/__init__.py)). Everything the loop does is sorted into the stages of a
call, one file each: greeting → service check → project scope → style and color → color details → introduce the owner →
wrap-up (a price question goes to pricing and back) → confirm and end, with safety checks (first on every message) and
questions about the business (any stage) alongside. A turn tries its steps in one fixed order (`_Turn.STEPS`), each
step lives in its layer, and every reply is saved with the layer that gave it (`layer` on the message, `layer=` in the
call log). `python -m app.brain.layers` lists them. To change one layer: edit its file, run
`python tests/brain_replies.py record tests/brain_replies.jsonl`, and read `git diff tests/brain_replies.jsonl`: every
reply that changed, with its layer. `tests/check_brain_replies.py` fails until the new replies are recorded.

**Decisions** ([app/brain/decide.py](app/brain/decide.py)), around the layers, never changing what's said: before a
turn, where the conversation is and what it's waiting for; after it, which layer answered, how the conversation moved
(next, ahead, stay, aside, back, end), why in words, and the hand-over for the next stage (the service, the details in
hand by name only, the question being asked). Saved as `stage` on the conversation and `decision` on each reply; a
`gap` marks a layer that didn't know.

**From the website** ([app/ingest/site_answers.py](app/ingest/site_answers.py)). Each crawl also reads the site's own
questions and answers (FAQ markup, question blocks, question headings) into the Answer Bank, filed by layer, then
checks which questions each layer can answer ([app/brain/coverage.py](app/brain/coverage.py): `GET /api/admin/coverage`,
`python scripts/layer_coverage.py`). The ones it can't are what to add to make that layer clearer.

### 6.2 Tools the agent can call
| Tool | Example |
|---|---|
| `capture_lead(name, phone, email, need)` | "Can someone call me back?" |
| `book_appointment(slot)` | Via Cal.com (open source) or Google Calendar |
| `forward_call(reason)` / `handoff_chat` | "I want to speak to a person" |
| `send_summary(email/SMS)` | Sends the visitor what was agreed |
| `create_ticket` | Complaints and support issues |
| Webhook (later) | Order status and the customer's own systems |

### 6.3 Voice pipeline
```
mic/phone ─> Silero VAD ─> Parakeet STT (streaming) ─> end-of-turn model ─> Brain (streamed)
         <─ Kokoro TTS (sentence by sentence) <─ number check <─┘
barge-in: when the user starts talking, TTS stops instantly and the new turn begins
```
Targets (CPU only), measured from the end of the user's speech to the first audio:
- Answer Bank, fact, fallback and greeting replies: **< 0.5 s** (pre-recorded or short audio)
- Strict-LLM replies: filler at **< 0.5 s**, the real answer at **< 2.5 s**
- Speed up end-of-turn detection by using the smart-turn model instead of a long silence timeout (saves 300–500 ms)

### 6.4 Phone calls and call forwarding
> **Built (v0.1):** handover to a person in chat and browser calls, plus optional Twilio numbers (inbound calls answered by the assistant, `<Dial>` transfers with voicemail fallback, and a "call me now" bridge). Setup, webhook URLs, env vars and costs are in [docs/handover.md](docs/handover.md). The LiveKit SIP plan below is the longer-term option.

- Buy a number per tenant from a SIP trunk (Telnyx or Twilio). This is the one part that can't be free, at about $1/month per number plus about $0.01/min. Or the owner forwards their existing number to us.
- LiveKit SIP connects the call to the same voice agent.
- **Forwarding rules** (set by the owner):
  - *When:* business hours only, on the escalation triggers above, or on intents like "sales" or "booking".
  - *Where:* one number, a list (ring each in turn), or by department.
  - *How:* **warm transfer**. The bot tells the human a one-line summary, then connects the caller.
  - *If nobody answers:* the bot takes a message, then emails or texts it to the owner, with the transcript.
- A call-recording consent line plays at the start, configurable per country.

---

## 7. The widget

```html
<script src="https://cdn.<our-domain>/widget.js" data-agent="pk_live_xxxxx" async></script>
```

- Built with Preact, under 40 KB gzipped, rendered in **Shadow DOM** so the customer's CSS can't break it.
- Chat bubble with a **mic button** for voice over WebRTC. The server mints a short-lived LiveKit token.
- Branding (colour, avatar, greeting, position), language, and business-hours greeting.
- Security: the public key only works on **allowed domains**. Rate limits per visitor and per tenant, and a captcha after abuse.
- Install guides: plain HTML, WordPress plugin, Shopify app embed, Wix, Webflow, Google Tag Manager.

**After install:** the widget's first load pings `/install-check`, the dashboard shows **Installed ✓ on example.com**, and the owner gets the go-live checklist: test 5 questions, set forwarding, publish.

---

## 8. Data model (MongoDB + Qdrant)

| Collection | Key fields |
|---|---|
| `tenants` | plan, domains[], verified, limits |
| `agents` | tenant_id, name, voice, language, greeting, rules, forwarding |
| `sources` | tenant_id, type (crawl/upload/qa), url, hash, last_crawled, status |
| `facts` | tenant_id, key, value, origin, pinned, source_url, confidence, version |
| `answer_bank` | tenant_id, questions[] (paraphrases), answer, source_ids[], status (suggested/approved), audio_url per voice, hits |
| `kb_versions` | tenant_id, number, status (draft/live), eval_score, published_at |
| Qdrant `chunks` | tenant_id, source_id, text, vector, origin, version, stale |
| `conversations` | tenant_id, channel (chat/voice/phone), transcript, summary, outcome |
| `unanswered` | tenant_id, question, count, status, answer |
| `leads` / `calls` | contact data, recording URL, forwarded_to, duration |
| `eval_cases` | tenant_id, question, expected, must_refuse |

Mongo 7 Community has no vector search, which is why vectors go in Qdrant.

---

## 9. Build phases (one developer)

| Phase | Weeks | Deliverable | Done when |
|---|---|---|---|
| **0. Spikes** | 1 | Crawl 10 real business sites. Measure Qwen3-4B / 1.7B CPU latency with 400-token context, and Answer Bank match speed | We know realistic crawl quality and CPU timings |
| **1. KB + Answer Bank + chat MVP** | 2–5 | URL → KB → auto-written Answer Bank → owner approval screen → chat widget (strict mode), with the retrieval gate, number check and fallback | A real site answers 25/30 eval questions and refuses all 10 traps, with no invented facts |
| **2. Owner loop** | 6–7 | Editing, pinning, re-crawl diff, draft and publish, unanswered inbox, one-click "approve into Answer Bank" | An owner fixes an answer in under 1 minute |
| **3. Voice in widget** | 8–10 | LiveKit + VAD + smart-turn + Parakeet + Kokoro, pre-recorded Answer Bank audio, fillers, barge-in | Answer Bank replies start in < 0.5 s on CPU |
| **4. Phone + forwarding** | 11–13 | SIP numbers, warm transfer, messages, recording consent | A call is forwarded with a summary in under 5 s |
| **5. Actions + business** | 14–16 | Leads, booking, analytics, Chargebee plans, usage limits | First paying customer |
| **6. Scale** | later | More CPU boxes, multi-language, Shopify/WordPress apps, webhooks. A GPU only if revenue justifies it | Answer Bank covers 80%+ of questions |

---

## 10. Metrics to track

- **Answer rate:** questions answered without a fallback. Target above 85% after the first week.
- **Wrong-answer rate,** from thumbs-down and sampled transcripts. Target below 2%.
- **Handoff rate** and handoff reasons.
- **Voice latency** p50 and p95, and how often callers interrupt the agent (barge-ins).
- **Leads and bookings per 100 conversations.** This is the number owners pay for.
- Infrastructure cost per conversation-minute (see the cost model).

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| CPU latency too slow for voice | Answer Bank with pre-recorded audio for most replies, fillers for the rest, strict mode. Phase 0 measures it |
| Answer Bank misses many real questions | Every miss goes to the owner's inbox. Auto-suggest new entries from logs weekly |
| JS-heavy or bot-protected sites | Playwright rendering, then uploads and manual Q&A as a fallback |
| Hallucinated price, hours or policy | Facts-only numbers, number check, retrieval gate, eval on publish |
| Scraping sites the customer doesn't own | Domain verification before the crawl |
| Prompt injection via website text | Content treated as data, injection screen, tools need explicit intent |
| Call recording and privacy law | Consent prompt, retention settings, PII redaction in logs, GDPR delete |
| Telephony is not free | Price the phone plan separately, and let owners forward their own number |
| Model licences | Prefer Apache/MIT (Qwen3, Kokoro, bge). Review Gemma and Llama terms before shipping |
