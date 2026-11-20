# Security and abuse-resistance audit

Scope: read-only source review on 2026-11-19, plus isolated execution of two extracted functions with synthetic dependencies. No live tenant settings, payments, external services, calls, or models were changed or invoked. No secrets were copied. No applicable AGENTS.md found in this project. This is a bounded audit, not proof that no other vulnerabilities exist.

## SEC-01 — High: suspending a business does not stop its public assistant

**Evidence:** `app/auth.py:67` rejects suspended tenants for dashboard requests. `app/auth.py:99` (`tenant_for_widget`) checks origin, rate limits, billing, and session but never `suspended`; `app/billing/entitlements.py:80` (`can_go_live`) also does not check suspension. `app/voice/call.py:309` (`_tenant_for_ws`) similarly omits suspension. In contrast, inbound phone calls explicitly check it at `app/voice/twilio.py:366`. Platform suspension only sets fields (`app/api/platform.py:571`).

**Impact:** an abusive/compromised customer's assistant can continue answering and consuming resources after an operator suspends it; disabling dashboard access is not effective service containment.

**Status:** confirmed source defect; not exercised against a real suspended tenant.

**Reproduce safely:** on a disposable paid test tenant, obtain widget config, set suspension via operator UI, then request config/chat and connect a browser call with the previous token. Expected all are denied; current guards do not enforce this. Also test already-open sockets.

**Fix:** one shared tenant availability check for HTTP widget, browser WebSocket and telephony; terminate/recheck ongoing sessions when suspended. Add explicit operational kill switch tests.

## SEC-02 — High: webhook deduplication races and repeats financial side effects

**Evidence:** `app/billing/service.py:148` reads `webhook_events`, calls `apply_event`, and only then inserts the event receipt. `app/billing/service.py:133` calls `credits.add` for credit-used amounts. `app/billing/credits.py:12` creates a fresh ledger ID every time and has no event-level uniqueness. Concurrent requests or a crash between side effect and receipt can apply the same debit twice. The catch comment that events are safe twice is not true of this ledger mutation.

**Validation:** executed the actual `handle_webhook` AST-extracted function using fake provider/store dependencies and a two-thread barrier at `find_one`. The same synthetic event reached `apply_event` **twice**. This was isolated function validation, not a live payment/provider integration test.

**Fix:** durable event claim with retry state, transactionally coupled ledger changes or unique event-derived ledger keys; provider idempotency keys for external financial actions. Do not simply insert a success receipt before processing because a crash would then lose the event.

**Acceptance:** simultaneous duplicate delivery and crash/retry produce exactly one debit; out-of-order updates must not resurrect a canceled subscription. Source currently also applies subscription state without comparing event creation/version (`service.py:91`), so out-of-order delivery needs targeted provider-fixture testing.

## SEC-03 — High: outbound URL validation is vulnerable to DNS rebinding

**Evidence:** `app/security.py:256` resolves the hostname and validates returned addresses. `app/security.py:283` performs this as an HTTPX request hook; `app/security.py:287` then uses an ordinary HTTPX client, which independently resolves the hostname when connecting. The validated IP is not pinned to the connection. Redirect checking is present, but it does not close this resolution race.

**Impact:** a caller controlling the crawled domain's DNS could serve a public address during validation and a private/metadata address during connection. Severity depends on deployment egress controls and reachable internal services.

**Status:** confirmed design gap; no DNS-rebinding exploit or private network request attempted.

**Fix:** connect only to validated pinned addresses while preserving Host/SNI and certificate validation; reject every redirect target; add egress firewall restrictions. Test against a controlled DNS/HTTP fixture outside production.

## SEC-04 — Medium: a rep can update existing business facts through a POST route

**Evidence:** `app/auth.py:23` rules and default POST=rep do not cover `/api/admin/profile/review/{key}`. `app/api/admin.py:590` accepts that route and updates existing profile fields and rebuilds the bank. Normal profile PATCH requires manager by default. A conflict-resolution action is an update even though its HTTP method is POST.

**Validation:** isolated execution of actual `needed_role` returned `rep` for `POST /api/admin/profile/review/phone`, while `POST /api/admin/publish` returned manager.

**Impact:** reps can change existing authoritative facts through conflict resolution despite the declared manager-update policy. Separately, reps can create approved Answer Bank entries (`admin.py:633`) and answer unanswered questions (`admin.py:730`). Creation is explicitly allowed by the role policy, so this latter behavior is a policy/design decision, not claimed here as a privilege escalation; it should nevertheless be reviewed because these entries become trusted answer material.

**Fix:** require manager for profile review and define authorization per operation rather than generic HTTP verb. Explicitly decide whether reps can publish authoritative answers or should create drafts requiring approval.

## SEC-05 — Medium: personalized voice replies are stored as publicly accessible deterministic media

**Evidence:** `app/voice/routes.py:92` and `:173` synthesize reply text with `tts.save`. `app/voice/tts.py:113` hashes voice+text with SHA-1; `:127` exposes `/media/<tenant>/<hash>.wav`; `:152` also caches individual sentences. `app/main.py:232` serves the media directory via unauthenticated StaticFiles. There is no per-visitor authorization or expiry here.

**Impact:** anyone holding a reply URL can replay it without a widget session. Known/guessable sentence text plus tenant and voice permits testing for a cached sentence, potentially exposing that personalized content was spoken. This is conditional on personal data appearing in spoken responses; this audit did not inspect or retrieve personal audio. Fixed public greeting/FAQ caching is appropriate, but private dynamic answers need a different policy.

**Status:** confirmed storage/access design; personal-data exposure not runtime demonstrated.

**Fix:** separate public fixed recordings from per-session generated audio; use opaque expiring authenticated URLs for dynamic content and retention cleanup. Do not use a content hash as access control.

## SEC-06 — Medium: concurrent browser calls can bypass a tenant's simultaneous-call cap

**Evidence:** `app/voice/call.py:330` checks `_by_tenant` in `_tenant_for_ws`, which is invoked in a threadpool at `:762`; reservation occurs later at `:770` on the event loop. Several connections can pass the check before any reserve a slot. Global `_active` check is on the event loop and still limits aggregate calls, so this is a tenant fairness/isolation issue, not an unlimited global-call claim.

**Status:** source-confirmed check/reservation race, not load-tested to avoid stressing running models.

**Fix:** reserve per-tenant and global capacity atomically in one owner/lock, release reliably; use distributed limits with multiple workers. Test barrier-synchronized opens against a cap of 1, with a second tenant checking unaffected capacity.

## SEC-07 — Medium, deployment-dependent: trusting arbitrary forwarded IPs weakens abuse limits

**Evidence:** `app/security.py:200` uses the first `X-Forwarded-For` value whenever TRUST_PROXY=1 without checking the immediate peer. `render.yaml` enables TRUST_PROXY and passes Uvicorn `--forwarded-allow-ips="*"`. Whether exploitable on the hosting service depends on whether its edge overwrites or appends user-supplied forwarding headers and whether the origin is reachable directly.

**Impact:** spoofing the first forwarded address can evade per-IP login/signup/widget rate limits. Tenant-wide caps still apply to widget endpoints.

**Status:** deployment risk, not a confirmed production exploit. No external requests made.

**Fix/acceptance:** only trust known proxy peers and a canonical edge-overwritten client-IP header; verify raw forged XFF requests at the actual edge and directly against origin. A forged prefix must not change the effective client address.

## Additional release checks and positive controls

- Widget tokens bind tenant+host, but are deliberately public and not visitor authentication. Session possession and Origin do not prove a human; non-browser clients can forge Origin. Keep shared compute/budget limits and anti-automation controls.
- Browser-call auth omits HTTP's `can_go_live` test (`call.py:309` versus `auth.py:110`). Default `CALL_FOR_ALL_PLANS=1` (`config.py:65`) further broadens access. Exploitability requires a valid host-bound session (e.g. an earlier paid session after billing changes). Centralize consistent entitlement enforcement and test unpaid/canceled transitions.
- Safe upload bounds are checked after FastAPI multipart parsing and webhook bounds after full `request.body()` (`api/billing.py` `_webhook`). Add ingress/body streaming limits; avoid treating a post-read length check as a memory/network bound.
- The legal deletion page says businesses can delete conversation/lead details (`api/pages.py:308`), but reviewed admin routes expose listing/detail and lead patch, not conversation/lead deletion. Account closure is described as a support workflow; no claim is made that automated deletion is mandatory, but the advertised self-service deletion capability needs implementation or correction and an audited support runbook.
- Positive controls observed: hashed dashboard/session tokens, tenant filters on normal dashboard record access, visitor+tenant checks on conversation/handover endpoints, Twilio signatures and stream tokens, webhook signature verification, URL redirect checks, restrictive dashboard CSP, voice-clone evidence stored outside public media, owner-only sensitive settings.
- Not tested: live Stripe/Paddle, real Twilio callbacks/toll fraud, production edge configuration, dependency CVEs, full authorization matrix, database exposure/backups, end-to-end deletion/export, external penetration test. These remain launch gates, not implied passes.
