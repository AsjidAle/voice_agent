"""The business logic behind the dashboard APIs, separate from HTTP.

    app/api/*        routes ("controllers"): read the request, check who's asking (Depends), call a service, return
                     its data. Responses and errors get their shape in one place: app/api/base.py.
    app/services/*   the rules: what can be changed, how, and what else has to happen (audit, caches, jobs). They raise
                     ApiError / NotFound / Forbidden (app/api/base.py) and never build HTTP responses.
    app/db.py, store collections, accounts      the data.

common.py           JSON-safe records, find_or_404 / owned (tenant-scoped) lookups, optional modules, the audit log
tenants.py          the business: sign-up, website and domains, settings, the dashboard's opening summary
knowledge.py        crawl jobs and Answer Bank rebuilds
profile.py          the business profile (what the owner sees and edits)
answers.py          the Answer Bank, questions it couldn't answer, price gaps
inbox.py            leads, conversations, calls, notifications
site_security.py    allowed domains, abuse limits, keys
publishing.py       publishing a version (required facts, quality check, audio)
overview.py         the dashboard home's numbers
organisations.py    the platform admin's businesses: list, detail, create/delete, people, plan, credit, view-as
platform_users.py   everyone with a login
plan_admin.py       plans
promotions.py       coupons and the referral program
assistant_rules.py  the assistant's identity, business-fact topics, caller questions (platform rules)
insights.py         the platform overview and insights
system_checks.py    the system checklist
phone_admin.py      the platform's Twilio account and numbers
voice_engine.py     the voice-cloning engine
"""
