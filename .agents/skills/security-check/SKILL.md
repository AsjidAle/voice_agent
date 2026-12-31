---
name: security-check
description: Defensive read-only security audit for XSS, SQL/NoSQL/command/prompt injection, open redirect, SSRF, auth/IDOR, secrets, CSRF/CORS, uploads, races. Use on /security-check.
---

# Defensive Security Audit

Read-only by default (no edits unless asked; no exploit scripts, payloads, or live/prod requests; **always redact secret values**). Default scope: `git status`/`git diff` unless a path/full scan is requested. Verify middleware/guards before flagging.

Check applicable categories:
- **XSS:** `dangerouslySetInnerHTML`, `innerHTML`, `document.write`, unsanitized HTML/Markdown/SVG, `javascript:`/`data:` URLs.
- **Injection:** SQL string concat; MongoDB/NoSQL untrusted objects (`$where`, `$ne`, `$set: body`); shell/command (`exec`, `spawn` `shell:true`, `os.system`, `subprocess` `shell=True`, `Deno.Command`); LLM prompt injection into system prompts/tools.
- **Open redirect & SSRF:** unvalidated redirect URLs; server `fetch()` to user URLs without scheme/host allowlist + loopback/private/metadata IP blocking.
- **Auth/IDOR:** handler-level auth, ownership checks on client IDs, webhook signatures, OAuth `state`, OTP expiry/reuse/rate limits, admin bypasses, AI/credit endpoint rate limits.
- **Secrets & exposure:** hardcoded keys/URIs/fallback secrets (`|| "dev"`), committed creds JSON, `NEXT_PUBLIC_*` leaks, stack traces/sensitive DB fields in responses.
- **CSRF/CORS/cookies:** cookie-auth mutations without origin/CSRF check, `*` CORS with credentials, missing `HttpOnly`/`Secure`/`SameSite`.
- **Files/races/config:** upload MIME/size limits, unbounded streams, path traversal (`path.join`/`open`), non-atomic token/credit check-then-deduct races, unsafe deser (`eval`, `new Function`, `pickle.loads`, `yaml.load`), disabled TLS, ReDoS.
- **Deps:** read-only audit (`npm audit --omit=dev` etc.) when manifests/lockfiles changed.

Output (sorted `Critical` → `Info`): `file:line`, **Category**, **Finding** (redacted), **Impact**, **Fix** — plus **Needs Manual Check** and **Not Checked** (never claim "100% secure").
