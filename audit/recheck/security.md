# Security recheck — fd1ce6f

Rechecked 20 November 2026 against the preceding commit and `audit/security-findings.md`. No product edits, live account mutations, external requests, real provider transactions, model loads, or private recordings were used. Executed actual source functions extracted by AST with synthetic dependencies. These are isolated regressions, not full HTTP/provider acceptance tests.

Evidence: `audit/recheck/security_probes.py`, results `audit/recheck/security-probes.json`. Run `.venv/bin/python audit/recheck/security_probes.py`.

| Finding | Status | Result |
|---|---|---|
| SEC-01 suspension | Fixed in reviewed code; live acceptance unverified | HTTP/widget guard and browser socket guard reject suspension; existing calls poll suspension every 15 seconds. |
| SEC-02 webhook financial races | Partial | Duplicate event claims and credit-debit IDs fixed; external credit push and concurrent/out-of-order state changes remain unsafe. |
| SEC-03 DNS rebinding | Fixed for reviewed safe_client path | Actual pinned backend connected only to the synthetic checked public IP, rejected loopback; TLS/redirect network integration unverified. |
| SEC-04 profile review RBAC | Fixed | Actual needed_role returns manager. Rep-created answers now become suggested drafts. |
| SEC-05 private dynamic audio | Partial — still open | Personal name-only sentences still flow into public deterministic sentence cache. |
| SEC-06 tenant call cap | Fixed for simultaneous-slot race by source review | Database versioned CAS replaces separate check/reserve. New minute accounting issue remains. Multi-process live test unverified. |
| SEC-07 forwarded client IP | Partial — deployment risk remains | Appended actual public IP defeats forged prefix, but an untrusted direct peer can still supply the entire header. |
| B01 calendar recurrence | Partial — unsafe cases remain | Basic daily recurrence expands, but invalid calendar responses fail open and TZID casing breaks on case-sensitive environments. |

## Still required before release

### SEC-05 — Medium: private reply copies personal sentences into public media

`app/voice/tts.py:248` (`save_private`) splits the private reply into sentences, but at line 259 calls `is_personal(s)` **without the lead dictionary**. Its alternative `_PERSONALISH` only recognizes numbers and a thanks/name shape. Otherwise line 262 calls `_sentence_samples`, which writes public `/media` files with deterministic content names.

Actual classifier probe for `I've got your name as Alice.` with lead `{name: Alice}`:
- outer `is_personal(text, lead)` = true;
- inner `is_personal(sentence)` = false;
- inner `_PERSONALISH` = false;
- public sentence-cache branch = true.

Thus a private signed whole-reply URL does not prevent a public copy of this personal sentence. No real personal audio was generated. Fix by treating every sentence in a personal reply as private, or carry all sensitive-context information through classification. Also migrate/delete existing public personal files; only the new private directory is swept. Short names (<3 characters), transformed/spoken values, and other personal facts are further limitations of a positive pattern-based classifier. Prefer private-by-default dynamic audio with an explicit public fixed-answer cache.

### SEC-02 — High: financial processing still lacks end-to-end idempotency and state serialization

Good changes: `app/billing/service.py:169` claims a unique event before applying it; ten synthetic concurrent calls produced **one mine / nine busy**. `app/billing/credits.py:12` now accepts an event-derived unique ID; repeated debit insertion can no longer create a fresh ledger ID. Provider event timestamps are parsed and most stale updates are ignored.

Remaining source-confirmed paths:
1. `app/billing/credits.py:40` reads pending positive credits, calls the provider, then marks them applied. `app/billing/providers/stripe.py:176` sends the external balance transaction without an idempotency key. Two different payment events, simultaneous rewards, or a crash after the provider succeeds can push the same credit twice. Unique local ledger IDs do not fix this external side effect. Pass the stable ledger ID as provider idempotency key and claim/fence pending pushes.
2. `app/billing/service.py:105` excludes `checkout.completed` from stale-event rejection. An older checkout event can overwrite current state at lines 113–117. Same-timestamp or concurrent different events also read the same prior state then perform unconditional `$set` at line 144; last_event_at is not compared atomically in the database update. Serialize per subscription, use conditional version/timestamp updates, and reconcile ambiguous event ordering with provider state.
3. Stale claims can be taken after 600 seconds without a fencing token (`service.py:180`); a slow original worker may still finish. Event-keyed debit insertion helps, but does not make every side effect exactly-once. Avoid an unconditional exactly-once claim in documentation.

These remaining financial paths were reviewed statically; no real provider was called. Acceptance still needs duplicate distinct events, external-credit success followed by process crash, stale checkout after cancellation, and concurrent state changes.

### SEC-07 — Medium: no trusted-peer boundary

`app/security.py:211` now scans XFF from the right, correctly rejecting a forged prefix when the edge appends the actual public client IP. However it does not first verify the immediate peer is a configured trusted proxy. Actual function probe: peer `8.8.8.8`, XFF `1.1.1.1` returns `1.1.1.1`. A configured CLIENT_IP_HEADER is likewise accepted unconditionally. `render.yaml` still enables trust and Uvicorn `--forwarded-allow-ips="*"`.

This remains deployment-dependent: a private, unreachable origin behind a header-normalizing edge may be safe, but that must be verified. Restrict trusted peers, preserve the real socket peer before framework proxy rewriting, reject invalid header addresses, and test actual production edge/direct-origin access. Do not claim a confirmed production bypass from this local probe.

### SEC-06 follow-up — Medium: reservations do not account for elapsed but unbilled call time

The simultaneous-call count is now correctly CAS-reserved (`app/security.py:275–299`). However `promised` sums **remaining** time (`ends_by - now`, line 286), while `call_minutes_left` only charges completed calls. Example: 60 seconds daily credit, first call reserves 60; 30 seconds later another call sees 30 remaining reserved and the full uncharged 60-second balance, so can reserve 30 more. If both finish, 90 seconds were consumed against a 60-second cap. `call.py:894` also releases the lease before charging elapsed time, opening a brief additional gap. A crashed worker's consumed time is never charged by lease expiry.

This is source-derived arithmetic, not a live load test. Reserve the full allocated budget until settlement, then atomically charge actual usage and release unused allocation. Separately confirm Mongo CAS behavior across workers. Do not reopen the original count-race finding merely because minute-budget accounting is wrong; these are distinct properties.

### B01 — High scheduling correctness: invalid documents still treated as an empty calendar

`app/booking.py:215` accepts the result of `parse_ics` as a successful fetch. `parse_ics('<html>Login required</html>')` actually returns `[]`, and therefore is stored with a fresh `good_at`; strict mode does not raise. Malformed/unrecognized documents need validation as VCALENDAR before accepting an empty calendar. Invalid RRULE also logs and falls back to the first event (`booking.py:310`), reopening later occurrences; propagate uncertainty to the strict booking path. The six-hour stale-good-cache policy can miss new appointments during outages: either fail closed on stale data or explicitly define the tolerated scheduling risk.

### B01 — Medium, Linux deployment: TZID parameter values are uppercased

`app/booking.py:263` uses `name.upper().split(';')`, turning `TZID=America/New_York` into `TZID=AMERICA/NEW_YORK`. `_ics_time` silently substitutes the business timezone if ZoneInfo lookup fails (`:335`). This Mac's case-insensitive zoneinfo filesystem masks the defect: the real local probe correctly returned 14:00 UTC for 09:00 New York. A case-sensitive ZoneInfo stand-in reproduced 09:00 UTC instead, a five-hour error when business timezone is UTC. This is an isolated portability simulation, **not a test executed on Linux**. Preserve parameter values exactly; normalize only property/parameter names. Add Linux CI cases with event timezone different from business timezone and spanning DST.

## Fixed code evidence and remaining acceptance

- SEC01: `auth.py:107`, `voice/call.py:322`, `voice/twilio.py:464`, and `Call.still_allowed/watchdog` (`call.py:746`) cover new HTTP calls, both socket types and ongoing calls. Polling interval is 15s. An in-flight chat response is not canceled; expected suspension semantics should be explicit.
- SEC03: `_PinnedBackend` (`security.py:352`) validates every resolved address and connects to the chosen numeric address; safe_client disables environment proxies (`:390`). Test returned numeric 8.8.8.8 to the fake connector and rejected 127.0.0.1 without invoking the connector. Real TLS/SNI, redirects, IPv6, dependency-version compatibility remain to validate.
- SEC04: `auth.py:32` now requires manager for profile conflict resolution; `api/admin.py:640` and `:742` draft rep-written answers. Isolated role regression passed.
- Request body size limiting is now early ASGI middleware (`middleware.py:35`), a useful improvement. Multipart/streaming framework behavior still needs integration tests.
- Conversation deletion now exists (`api/admin.py:826`). It does not delete `db.calls` records (which can contain phone caller `from`, visitor IDs and conversation references), and cannot delete leaked public sentence-cache files. Claims of complete erasure should remain unverified until every derivative, notification and backup path is tested. This is an additional privacy follow-up, not evidence that the old absent-route issue persists.

The recheck does not support an unconditional production security sign-off. Close the remaining audio, financial, proxy-boundary and calendar issues, then run integration tests on the intended deployment architecture.
