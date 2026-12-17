# Customer Owner Dashboard Improvements — Status & Changelog

The integration restores the dashboard backend changes and brings over the combined **Your assistant** screen, call pagination fix, and relocated password filter. Customers can see the assistant name on **Your assistant**. Only platform admins can change it. Customer identity and branding saves preserve the name, including when a platform admin changes it at the same time.

## Final changes on `main` (`f12ae92`)

- Leads and Calls support date ranges, pagination, and counts across all matching records. Leads CSV export includes all matching pages. Calls can load more results even when the current page has no matches for a dashboard filter.
- Sent notifications use pages of ten, with Previous and Next controls and a retry option. Account mail is excluded.
- The dashboard keeps the compact website status card, combined conversations list, discount code feedback, and simplified widget security screen.
- **Your assistant** combines Name, Voice & tone, and Identity. Customers see the saved name as read-only. The Platform Admin organisation screen is the only place to change it. The customer identity and branding endpoints reject rename attempts.
- The leaked password filter is restored at its relocated path.

### Your assistant screenshots

The earlier screenshots are from [PR #5](https://github.com/AsjidAle/voice_agent/pull/5). Its earlier combined screen allowed customers to edit the name. The current screenshots use the code from `main`, a sample business, and a light theme at the same viewport widths.

| View | Before the combined screen | Earlier combined screen | Current on `main` |
| --- | --- | --- | --- |
| Desktop, 1440 px | [Before](https://github.com/user-attachments/assets/f8c5b699-a5a5-46f1-b080-91e883a9e2e5) | [Earlier](https://github.com/user-attachments/assets/209ca00b-78e1-4081-8951-73ee2491d15d) | [Current](screenshots/dashboard/assistant-current-desktop.png) |
| Mobile, 390 px | [Before](https://github.com/user-attachments/assets/05fca32b-f09b-444e-8ae8-2cde4c2d3651) | [Earlier](https://github.com/user-attachments/assets/907279e4-2baf-4b42-b035-ba71e183ddf7) | [Current](screenshots/dashboard/assistant-current-mobile.png) |

![Current Your assistant screen on desktop](screenshots/dashboard/assistant-current-desktop.png)

![Current Your assistant screen on mobile](screenshots/dashboard/assistant-current-mobile.png)

### Comparison with the pre-integration GitHub `main`

These light theme captures compare the frontend from `f2d2c3e` with the final frontend using the same sample business and data. In Calls, the search matches a record on the second page. The final view offers **Load more** even when none of the first 200 calls match.

| Screen | Desktop before | Desktop after | Mobile before | Mobile after |
| --- | --- | --- | --- | --- |
| Your assistant | [Before](screenshots/dashboard/assistant-before-desktop.png) | [After](screenshots/dashboard/assistant-current-desktop.png) | [Before](screenshots/dashboard/assistant-before-mobile.png) | [After](screenshots/dashboard/assistant-current-mobile.png) |
| Calls with an older search result | [Before](screenshots/dashboard/calls-before-desktop.png) | [After](screenshots/dashboard/calls-current-desktop.png) | [Before](screenshots/dashboard/calls-before-mobile.png) | [After](screenshots/dashboard/calls-current-mobile.png) |

This document records both the initial dashboard improvements (merged in PR #3, `7b11086`) and the backend re-application onto the refactored `app/http/` + `app/services/` + `app/models/` architecture after `origin/main` (`be0867c`–`72558b7`) overwrote the backend files.

---

## Part 1: What Was Done Until Now (Frontend & Initial PR #3)

All nine customer dashboard improvements were implemented and merged in PR #3 (`feat/platform-only-assistant-name` -> `main`):

1. **Overview — Removed Knowledge Summary** (`static/admin/app.js`)
   - Removed `"What your assistant knows"` from `renderOverview()` and its skeleton placeholder from `skOverview()`.
2. **Overview → "Your website" Redesign** (`static/admin/app.js`, `static/admin/app.css`)
   - Replaced the tall checklist card with a compact `.web-card` (`renderProgress`, `viewOverview`) supporting `Not added`, `Not read yet`, `Queued`, `Reading website`, `Up to date` (with collapsed `"View reading details"` `<details>` preserved across 2s polling), and `Needs attention` (resume/restart/manual entry), plus `webInflight` and route-mounted guards.
3. **Leads — Date Filter** (`static/admin/app.js`, `static/admin/app.css`)
   - Added reusable `dateRangeControl` (All time, Today, Last 7 days, Last 30 days, Custom range with inline validation, Apply/Cancel, timezone label), multi-page fetch beyond 500 leads (`fetchMore`), full-dataset counts, and complete CSV export (`fetchAllForExport`).
4. **Calls — Date Filter** (`static/admin/app.js`, `static/admin/app.css`)
   - Reused `dateRangeControl` in `viewCalls`, added request versioning (`reqSeq`), `inflight` live-refresh guards, full-dataset counts, and `"Load more"` pagination beyond 200 calls.
5. **Conversations — Removed Channel Filter Tabs** (`static/admin/app.js`)
   - Removed the `All` / `Chat` / `Voice` segmented control and channel predicate in `viewConversations()` so all channels appear together while preserving search, outcome dropdown, handovers, recordings, and transcripts.
6. **Plan & Billing — Discount-Code Control Redesign** (`static/admin/app.js`, `static/admin/app.css`)
   - Replaced `.code-box` with `.coupon-form`: explicit `<label>`, `42px` input and solid `--accent` Apply button, inline `aria-live="polite"` feedback, edit-invalidation, `couponReqSeq` stale-response guard, and preservation of validated code/description across Monthly/Yearly redraws.
7. **Settings → "Notifications sent" Pagination** (`static/admin/app.js`, `static/admin/app.css`)
   - Updated `outboxList()` to paginate at 10 items/page with Previous/Next controls, `"Showing X–Y of N · Page P of T"`, empty-page recovery, inline retry, and `aria-live` announcements.
8. **Assistant Name Permissions** (`static/admin/app.js`, `static/platform/app.js`)
   - Removed assistant-name editing controls from customer Install/Branding and stale hint from Assistant identity; added `"Save assistant name"` in Platform Admin (`static/platform/app.js`).
9. **Install → Security Cleanup** (`static/admin/app.js`)
   - Removed `"Sessions and website key"` (`Reset all sessions` and `New website key`) from `renderSecurity()` while preserving backend session/key functionality and platform controls.

---

## Part 2: What Was Done Now (Re-Applying Backend Changes After Upstream Refactor)

When pulling `origin/main` (`72558b7`), all frontend changes in `static/admin/app.js`, `static/admin/app.css`, and `static/platform/app.js` were still intact, **but** the backend changes from PR #3 had been overwritten by `be0867c` (`Refactor Standarize code structure`) and subsequent controller/service refactors.

The following backend changes were re-applied onto the new `app/http/` + `app/services/` + `app/models/` structure on branch `feat/reapply-dashboard-backend`:

- **[`app/models/db.py`](file:///e:/Reyoz/voice_agent/app/models/db.py)**:
  - Restored compound index `("tenant_id", ASCENDING), ("at", DESCENDING), ("_id", DESCENDING)` on `outbox`.
- **[`app/services/inbox.py`](file:///e:/Reyoz/voice_agent/app/services/inbox.py)** & **[`app/http/controllers/admin.py`](file:///e:/Reyoz/voice_agent/app/http/controllers/admin.py)**:
  - Restored `_resolve_tz`, `_parse_iso_date`, and DST-safe `_date_bounds` in `inbox.py`.
  - Restored `date_from`, `date_to`, `tz`, `limit`, `offset`, MongoDB-level date filtering before limits, and full-dataset `counts` in `list_leads` and `list_calls`.
  - Restored `page` / `page_size` pagination, deterministic `(at DESC, _id DESC)` sort, `kind != "account"` exclusion, and pagination metadata in `list_outbox`.
- **[`app/services/branding.py`](file:///e:/Reyoz/voice_agent/app/services/branding.py)** & **[`app/services/identity.py`](file:///e:/Reyoz/voice_agent/app/services/identity.py)**:
  - Restored `403` (`"Only platform admins can change the assistant's name."`) enforcement in `put_branding` and `save_values`, moved `assistant_name` to read-only `platform` items in `business_view`, excluded it from `missing()`, and preserved existing `assistant_name` values on unrelated saves.
- **[`app/http/requests/platform.py`](file:///e:/Reyoz/voice_agent/app/http/requests/platform.py)**, **[`app/http/controllers/platform.py`](file:///e:/Reyoz/voice_agent/app/http/controllers/platform.py)**, **[`app/services/organisations.py`](file:///e:/Reyoz/voice_agent/app/services/organisations.py)**, & **[`app/routes/api.py`](file:///e:/Reyoz/voice_agent/app/routes/api.py)**:
  - Restored `AssistantNameIn`, `PUT /api/platform/orgs/{tenant_id}/assistant-name`, `organisations.set_assistant_name()`, and `"assistant_name"` in `organisations.view()`.

---

## Upstream Notes Observed on `origin/main` (`72558b7`)

While running isolated tests against `origin/main`, two pre-existing upstream import issues were observed in files outside this PR's scope (left untouched to keep the PR strictly scoped):
- `app/main.py` line 8 still imports `from app.controllers import ...` (moved to `app.http.controllers`).
- `app/http/controllers/billing.py` line 5 imports `from app.http.requests.billing import ...`, whereas the file in `origin/main` is named `app/http/requests/biling.py`.
