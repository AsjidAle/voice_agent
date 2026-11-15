"""Public, search-friendly pages: the legal pages (/legal/...), robots.txt, sitemap.xml, and the dashboard's
index.html with absolute canonical/Open Graph URLs filled in.

Pages are rendered on the server as plain HTML (no JavaScript needed), so search engines and link previews
see the full text. Company details come from app/config.py (BRAND_NAME, LEGAL_ENTITY, LEGAL_ADDRESS, ...).
The legal text is a solid starting point written for this product; have it reviewed by a lawyer before launch.
"""
import html
import json
from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from .. import config

router = APIRouter()

UPDATED = date(2026, 11, 15)


def _v():
    """Values filled into the page text."""
    return {
        "brand": config.BRAND_NAME, "entity": config.LEGAL_ENTITY, "jurisdiction": config.LEGAL_JURISDICTION,
        "address": config.LEGAL_ADDRESS or "the address shown on our website", "support": config.SUPPORT_EMAIL,
        "privacy": config.PRIVACY_EMAIL, "site": config.BRAND_URL, "app": config.PUBLIC_URL.rstrip("/"),
    }


def _date():
    d = UPDATED
    return f"{d.day} {d.strftime('%B %Y')}"   # portable (no %-d on Windows)


# ---------- page text (HTML fragments; {placeholders} filled from _v()) ----------

PAGES = {
    "terms": {
        "title": "Terms of Service",
        "description": "The terms for using {brand}, the AI receptionist for roofing and guttering businesses: accounts, plans, "
                       "billing, acceptable use, AI answers, liability and how either side can end the agreement.",
        "body": """
<p class="lead">These terms are the agreement between {entity} ("{brand}", "we", "us") and the business that creates an
account ("you"). By creating an account or using {brand} you agree to them. If you use {brand} for a company, you
confirm you're allowed to agree on its behalf.</p>

<h2 id="service">1. What {brand} does</h2>
<p>{brand} gives your business an AI receptionist. It reads the website you give us, builds a business profile and a
bank of answers that you approve, and then talks to your customers through a chat and voice widget on your website,
live calls in the browser and, on plans that include it, a phone number. It can take leads, book appointments into the
times you choose, and hand a conversation to a person on your team.</p>

<h2 id="accounts">2. Your account and your team</h2>
<ul>
<li>You must give accurate details and keep your login and dashboard key secret. You're responsible for what happens
under your account.</li>
<li>The owner of a business account can invite team members and choose their role (owner, manager or rep). Owners are
responsible for who they invite and what they allow them to do.</li>
<li>Tell us straight away at <a href="mailto:{support}">{support}</a> if you think someone else has access to your account.</li>
</ul>

<h2 id="plans">3. Trials, plans and payment</h2>
<ul>
<li><strong>Free trial.</strong> Paid plans start with a 14-day free trial. You add a payment card to start it; it isn't
charged during the trial. When the trial ends your plan starts automatically and the card is charged for the first billing
period, unless you cancel before then in Plan &amp; billing.</li>
<li><strong>Plans.</strong> Each plan includes the features and monthly limits shown on the Plan &amp; billing page at the
time you subscribe. Enterprise plans are agreed in writing.</li>
<li><strong>Billing.</strong> Paid plans are billed in advance, monthly or yearly, and renew automatically until cancelled.
Payments are processed by our payment providers (Stripe or Paddle). Where Paddle is used it acts as the merchant of record
and its buyer terms also apply to the purchase.</li>
<li><strong>Taxes.</strong> Prices exclude VAT and other sales taxes unless shown otherwise; these are added where required.</li>
<li><strong>Changes to plans.</strong> If you move to a higher plan the change applies straight away and the difference is
charged pro rata. We may change prices for future billing periods with at least 30 days' notice by email.</li>
<li><strong>Late payment.</strong> If a payment fails we'll tell you and try again. Your plan stays active for a short grace
period; if payment still fails we may move the account to the free fallback.</li>
<li><strong>Discounts and referrals.</strong> Coupon codes and referral rewards have the terms shown when they're offered,
can't be exchanged for cash and may be withdrawn if they're misused.</li>
</ul>
<p>Cancelling and refunds are covered in our <a href="/legal/cancellation-refunds">Cancellation &amp; Refund Policy</a>.</p>

<h2 id="ai">4. AI answers: what you're responsible for</h2>
<ul>
<li>The assistant is designed to answer only from your approved answers and business profile, and to hand over to your team
when it isn't sure. Even so, AI can be wrong. You're responsible for checking your profile and approved answers and keeping
them accurate, especially prices, opening hours, guarantees and anything about safety.</li>
<li>The assistant tells people it is a virtual assistant. Don't present it as a human, and don't use it to give
professional safety, legal or financial advice.</li>
<li>Emergencies: the assistant can alert your on-call number, but {brand} is not an emergency service and doesn't guarantee
that any message, call or alert is delivered.</li>
</ul>

<h2 id="use">5. Acceptable use</h2>
<p>You agree to follow our <a href="/legal/acceptable-use">Acceptable Use Policy</a>. In short: use {brand} lawfully, only on
websites and phone numbers you're allowed to use, tell callers about recording where the law requires it, and don't try to
break, overload or copy the service.</p>

<h2 id="data">6. Your data and your customers' data</h2>
<ul>
<li>You own your content: your website text, profile, answers, conversations, leads and recordings. You give us permission to
use it only to run, secure and improve the service for you.</li>
<li>For information about your customers (the people who chat with or call your assistant) you are the controller and we act
as your processor, following your instructions and our <a href="/legal/privacy">Privacy Policy</a>. You're responsible for
having a lawful basis to collect it and for your own privacy notice on your website.</li>
<li>How and when data is deleted is set out in our <a href="/legal/data-deletion">Data Deletion Policy</a>.</li>
</ul>

<h2 id="branding">7. "Powered by {brand}"</h2>
<p>The widget and call screen show a small "Powered by {brand}" link. Don't hide or remove it unless your plan or a written
agreement with us allows it.</p>

<h2 id="ip">8. Our service and intellectual property</h2>
<p>{brand}, its software, design and brand belong to us and our licensors. We give you a non-exclusive, non-transferable right
to use the service during your subscription. Feedback you send us may be used to improve {brand} without any obligation to you.</p>

<h2 id="availability">9. Availability and changes</h2>
<p>We work to keep {brand} running and secure but don't promise it will be uninterrupted or error-free. We may improve or change
features; if we remove something important from a paid plan we'll tell you in advance.</p>

<h2 id="termination">10. Ending the agreement</h2>
<ul>
<li>You can cancel at any time from Plan &amp; billing, and close your account by contacting us.</li>
<li>We may suspend or close an account that breaks these terms, puts others at risk, or isn't paid, telling you why where we
can. If we close an account without cause we'll refund any prepaid fees for the unused period.</li>
</ul>

<h2 id="liability">11. Liability</h2>
<ul>
<li>Nothing in these terms limits liability that can't be limited by law, such as for death or personal injury caused by
negligence, or for fraud.</li>
<li>We aren't liable for lost profits, lost business, lost jobs or bookings, or indirect losses, or for decisions made using
answers the assistant gave from content you approved.</li>
<li>Otherwise, our total liability in any 12 months is limited to the fees you paid us in those 12 months.</li>
<li>You'll cover us for claims caused by your content, your use of the service in breach of these terms, or your breach of law.</li>
</ul>

<h2 id="general">12. General</h2>
<ul>
<li>We may update these terms. For significant changes we'll email account owners at least 30 days before they take effect.</li>
<li>These terms are governed by the law of {jurisdiction}, and its courts have jurisdiction, unless the law where you're based
says otherwise.</li>
<li>Questions: <a href="mailto:{support}">{support}</a>. Post: {entity}, {address}.</li>
</ul>
""",
    },
    "privacy": {
        "title": "Privacy Policy",
        "description": "How {brand} collects, uses, stores and protects personal data for business accounts and for the people "
                       "who chat with or call our AI receptionists, and the rights you have under UK GDPR, EU GDPR and US state laws.",
        "body": """
<p class="lead">This policy explains what personal data {brand} handles, why, and the choices you have. It covers two groups:
<strong>businesses</strong> that use {brand}, and <strong>their customers</strong> who chat with or call an assistant.</p>

<h2 id="who">1. Who we are and our role</h2>
<ul>
<li>For business accounts (owners and team members), {entity} is the <strong>controller</strong>.</li>
<li>For people who talk to a business's assistant, that <strong>business is the controller</strong> and {brand} is its
<strong>processor</strong>. If you're a customer of one of those businesses, please contact them first; we'll help them answer
your request.</li>
<li>Contact: <a href="mailto:{privacy}">{privacy}</a> · {entity}, {address}.</li>
</ul>

<h2 id="collect">2. What we collect</h2>
<h3>Business accounts</h3>
<ul>
<li>Name, work email, a securely hashed password, role, and the businesses you belong to.</li>
<li>Business details: website address, the public content we read from it, profile facts, approved answers, branding,
calendar and forwarding settings, and phone numbers for alerts and transfers.</li>
<li>If you choose voice cloning: your voice recording, its consent statement and the voice model made from it.</li>
<li>Billing: plan, invoices and status. Card details are handled by Stripe or Paddle; we never see or store full card numbers.</li>
<li>Security data: IP address and request details used for rate limiting and blocking attacks.</li>
</ul>
<h3>People who chat with or call an assistant</h3>
<ul>
<li>Messages and call transcripts, and anything you choose to share such as your name, phone number, email, postcode,
address and details of the job.</li>
<li>Voice: your speech is converted to text to reply to you. On phone numbers, the call is carried by our telephony provider
(Twilio), and if you leave a voicemail it is recorded and shared with the business.</li>
<li>A random visitor ID stored in your browser, used to prevent abuse. The conversation itself isn't stored in your
browser: reloading or leaving the page starts a fresh chat.</li>
<li>IP address and the page the widget is on, for security and to stop abuse.</li>
</ul>

<h2 id="use">3. How we use it</h2>
<ul>
<li>To run the assistant: answer questions, take leads, book appointments, alert the business and hand over to a person
(contract with the business; their legitimate interests).</li>
<li>To provide accounts, billing, support and service emails (contract).</li>
<li>To keep the service secure, prevent fraud and abuse and fix problems (legitimate interests).</li>
<li>To meet legal, tax and accounting duties (legal obligation).</li>
<li>We do <strong>not</strong> sell personal data, use it for advertising, or use one business's customer conversations to
answer another business's customers.</li>
</ul>

<h2 id="ai">4. AI processing</h2>
<p>The language, speech and voice models that power the assistant run on servers we operate. Conversation content is not
sent to third-party AI providers. The assistant does not make decisions with legal or similarly significant effects about
anyone; it answers questions and passes details to the business.</p>

<h2 id="share">5. Who we share it with</h2>
<p>Only with service providers who help us run {brand}, under contracts that protect the data:</p>
<ul>
<li>Hosting and infrastructure providers (servers, database, backups).</li>
<li>Stripe and/or Paddle for payments.</li>
<li>Twilio for phone numbers, calls, call transfers and voicemail, when a business uses them.</li>
<li>Email and SMS delivery providers, for alerts and account emails.</li>
</ul>
<p>We may also disclose data where the law requires it, or to protect people's safety or our rights.</p>

<h2 id="transfers">6. International transfers</h2>
<p>Where data is processed outside the UK or EEA we use recognised safeguards such as the UK International Data Transfer
Agreement or the EU Standard Contractual Clauses.</p>

<h2 id="retention">7. How long we keep it</h2>
<ul>
<li>Account and business data: while the account is open, then deleted as described in our
<a href="/legal/data-deletion">Data Deletion Policy</a>.</li>
<li>Conversations, leads and bookings: kept for the business while its account is open, unless the business deletes them sooner.</li>
<li>Security logs: up to 30 days. Login sessions expire after 30 days.</li>
<li>Billing records: as long as tax law requires (usually 6 years in the UK).</li>
</ul>

<h2 id="rights">8. Your rights</h2>
<p>Depending on where you live (UK GDPR, EU GDPR, and US state laws such as the CCPA/CPRA), you can ask to access, correct,
delete or receive a copy of your data, object to or restrict some uses, and withdraw consent where we rely on it. US residents
can also ask what we've disclosed and won't be treated differently for exercising their rights. Email
<a href="mailto:{privacy}">{privacy}</a>; we reply within one month. You can also complain to your data protection authority
(in the UK, the Information Commissioner's Office, <a href="https://ico.org.uk" rel="noopener">ico.org.uk</a>).</p>

<h2 id="security">9. Security</h2>
<p>We use encryption in transit (HTTPS), hashed passwords and keys, per-website access rules, rate limiting, role-based access
for teams and audit logs for administrative actions. No system is perfectly secure; if a breach affects your data we'll tell
you and the authorities as the law requires.</p>

<h2 id="children">10. Children</h2>
<p>{brand} is for businesses and isn't aimed at children under 16. We don't knowingly collect their data.</p>

<h2 id="cookies">11. Cookies and browser storage</h2>
<p>See our <a href="/legal/cookies">Cookie Policy</a>. In short, we use only what's needed to make the service work.</p>

<h2 id="changes">12. Changes</h2>
<p>We'll post changes here and update the date at the top. If a change is significant we'll email account owners.</p>
""",
    },
    "cookies": {
        "title": "Cookie Policy",
        "description": "{brand} uses only essential browser storage to keep you logged in and keep chats going. No advertising or "
                       "tracking cookies. Here's exactly what is stored and why.",
        "body": """
<p class="lead">{brand} uses only essential storage. There are no advertising cookies and no cross-site tracking, so no
cookie banner is needed for {brand} itself.</p>
<h2 id="dashboard">1. In the {brand} dashboard</h2>
<table><thead><tr><th>Name</th><th>Type</th><th>Why</th><th>How long</th></tr></thead><tbody>
<tr><td>va_admin_token</td><td>Local storage</td><td>Keeps you logged in</td><td>Until you log out, or the session expires after 30 days</td></tr>
<tr><td>va_* preferences</td><td>Local storage</td><td>Remembers choices such as the sidebar, tabs and date range</td><td>Until cleared</td></tr>
<tr><td>va_ref</td><td>Local storage</td><td>Remembers a referral link until you sign up</td><td>Until sign-up</td></tr>
</tbody></table>
<h2 id="widget">2. In the chat widget on a business's website</h2>
<table><thead><tr><th>Name</th><th>Type</th><th>Why</th><th>How long</th></tr></thead><tbody>
<tr><td>Visitor ID</td><td>Local storage</td><td>A random ID used to stop abuse (such as too many messages)</td><td>Until cleared</td></tr>
</tbody></table>
<p>The conversation itself isn't kept in your browser: reloading or leaving the page starts a fresh chat. The widget doesn't
track you across websites and doesn't use the data for advertising.</p>
<h2 id="third">3. Payment pages</h2>
<p>When you pay, you go to Stripe's or Paddle's secure checkout, which sets its own cookies for security and fraud prevention
under their policies.</p>
<h2 id="control">4. Your choices</h2>
<p>You can clear local storage in your browser settings at any time. The service will ask you to log in again and the chat will
start a new conversation.</p>
""",
    },
    "data-deletion": {
        "title": "Data Deletion Policy",
        "description": "How to delete your {brand} account, team members, voice clone and conversation data, how customers of a "
                       "business can ask for their data to be deleted, and exactly how long deletion takes.",
        "body": """
<p class="lead">You stay in control of your data. This page explains what you can delete yourself, what we delete when an
account closes, and how long it takes.</p>

<h2 id="yourself">1. What you can delete yourself in the dashboard</h2>
<ul>
<li><strong>Answers and profile facts:</strong> owners can delete them in Answer Bank and Business profile.</li>
<li><strong>Team members:</strong> the owner can remove anyone in Team. Their access ends immediately and their sessions are signed out.</li>
<li><strong>Your cloned voice:</strong> Voice &amp; tone → Delete. We delete the recording, the voice model and the audio made
with it, and the assistant switches back to a standard voice.</li>
<li><strong>Time off, bookings and calendar links:</strong> in Calendar &amp; bookings.</li>
<li><strong>Your website:</strong> changing your website in Settings removes the pages and facts read from the old site.</li>
</ul>

<h2 id="account">2. Closing your account</h2>
<ol>
<li>Cancel your plan in Plan &amp; billing (see our <a href="/legal/cancellation-refunds">Cancellation &amp; Refund Policy</a>).</li>
<li>The account owner emails <a href="mailto:{privacy}">{privacy}</a> from the owner's login email asking us to close the account.
We may ask you to confirm before we go ahead.</li>
<li>We confirm by email when it's done.</li>
</ol>
<p>When an account is closed we delete its business profile, website content, answers, conversations, transcripts, leads,
bookings, recordings, voice clone, branding files and team memberships <strong>within 30 days</strong>. Copies in encrypted
backups are overwritten within a further <strong>90 days</strong>. We keep invoices and payment records only as long as tax law
requires, and minimal records needed to prevent fraud or abuse.</p>

<h2 id="visitors">3. If you chatted with or called a business's assistant</h2>
<p>The business is in charge of your data, so please ask them first; they can delete your conversation and lead details. If you
can't reach them, email <a href="mailto:{privacy}">{privacy}</a> with the business name and roughly when you contacted them. We'll
pass your request to the business and help them deal with it, normally within one month.</p>

<h2 id="third">4. Data held by our providers</h2>
<p>Payment records are kept by Stripe or Paddle, and call records and voicemails on phone numbers are kept by Twilio, under their
own retention rules. When an account closes we release its phone number and delete voicemail recordings we can control.</p>

<h2 id="contact">5. Questions</h2>
<p>Email <a href="mailto:{privacy}">{privacy}</a>. We aim to reply within 5 working days and complete requests within one month.</p>
""",
    },
    "cancellation-refunds": {
        "title": "Cancellation & Refund Policy",
        "description": "Cancel your {brand} plan any time from the dashboard. How the 14-day free trial works, when your card is first "
                       "charged, what happens when you cancel, and when refunds are given.",
        "body": """
<p class="lead">No contracts and no cancellation fees. You can cancel whenever you like from your dashboard.</p>

<h2 id="trial">1. Free trial</h2>
<ul>
<li>Every paid plan starts with 14 days free. You add a payment card to start the trial, and it isn't charged during it.</li>
<li>When the trial ends, your plan starts automatically and your card is charged for the first month or year.</li>
<li>Don't want to continue? Cancel in Plan &amp; billing before the trial ends and you won't be charged anything. You keep
access to your data.</li>
</ul>

<h2 id="cancel">2. How to cancel</h2>
<ol>
<li>Log in as the account owner.</li>
<li>Open <strong>Plan &amp; billing</strong> and choose <strong>Cancel plan</strong>.</li>
</ol>
<p>Your plan stays active until the end of the period you've paid for, then it won't renew. Changed your mind? Choose
<strong>Keep my plan</strong> any time before that date. Enterprise plans are cancelled under their written agreement.</p>

<h2 id="refunds">3. Refunds</h2>
<ul>
<li>Payments are for a billing period in advance and aren't refunded for part-used periods when you cancel.</li>
<li>If you're charged by mistake, charged twice, or the service was unavailable for a significant part of a period because of a
problem on our side, contact us within 30 days and we'll refund the affected amount.</li>
<li>If we close your account without cause, we refund the unused part of any prepaid period.</li>
<li>Yearly plans: if you cancel within 14 days of the first yearly payment and haven't used more than a month's worth of the
plan's limits, we'll refund the yearly payment in full.</li>
<li>Where Paddle is the seller, refunds are issued through Paddle. Nothing here limits rights you have under consumer law.</li>
</ul>

<h2 id="changes">4. Changing plans</h2>
<p>Moving up applies straight away and is charged pro rata. Moving down applies from your next billing date; features and limits
of the higher plan stay until then.</p>

<h2 id="after">5. What happens to your data</h2>
<p>Cancelling doesn't delete your data. To close the account and delete everything, see our
<a href="/legal/data-deletion">Data Deletion Policy</a>.</p>

<h2 id="contact">6. Contact</h2>
<p>Billing questions: <a href="mailto:{support}">{support}</a>.</p>
""",
    },
    "acceptable-use": {
        "title": "Acceptable Use Policy",
        "description": "The rules for using {brand}'s AI receptionist, chat widget, calls and phone numbers safely and lawfully.",
        "body": """
<p class="lead">To keep {brand} safe and reliable for every business and their customers, you agree not to use it in the ways below.
We may suspend accounts that do.</p>
<h2 id="lawful">1. Use it lawfully and honestly</h2>
<ul>
<li>Install the widget only on websites you own or are allowed to change, and connect only phone numbers you're allowed to use.</li>
<li>Don't mislead people: don't say the assistant is a human, and keep your business details, prices and promises accurate.</li>
<li>Follow the law on marketing, call recording and consent where you operate, including telling callers when calls or
voicemails are recorded.</li>
<li>Don't use {brand} for spam, unsolicited marketing calls or messages, or to contact people who've asked you not to.</li>
</ul>
<h2 id="content">2. Content</h2>
<ul>
<li>No unlawful, hateful, harassing or misleading content, and nothing that infringes others' rights.</li>
<li>Don't collect special category data (such as health or financial account details) through the assistant unless you have a
lawful basis and the right safeguards.</li>
<li>Voice cloning is only for your own voice, recorded with your consent. Never clone someone else's voice.</li>
</ul>
<h2 id="security">3. Security and fair use</h2>
<ul>
<li>Don't try to access other accounts, probe or break our security, get around plan limits, or overload the service.</li>
<li>Don't copy, resell or reverse engineer {brand}, or use it to build a competing product.</li>
<li>Don't use automated tools to send messages or calls to assistants except to test your own.</li>
</ul>
<h2 id="safety">4. Emergencies and safety</h2>
<p>{brand} is not an emergency service. Don't configure the assistant to give safety advice beyond telling people to stay safe and
contact the emergency services when there's danger to life.</p>
<h2 id="report">5. Reporting misuse</h2>
<p>Email <a href="mailto:{support}">{support}</a>.</p>
""",
    },
}
ORDER = ["terms", "privacy", "cookies", "data-deletion", "cancellation-refunds", "acceptable-use"]

CSS = """
:root{--bg:#f7f7f5;--panel:#fff;--ink:#1c2126;--mut:#5f6873;--line:#e3e5e8;--accent:#2458d6;color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--bg:#121417;--panel:#1b1e22;--ink:#e7e9ec;--mut:#9aa3ad;--line:#2d3238;--accent:#6d97ff}}
*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--accent)}a:hover{text-decoration-thickness:2px}
.top{background:var(--panel);border-bottom:1px solid var(--line)}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
.top .wrap{display:flex;align-items:center;justify-content:space-between;height:64px;gap:16px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;color:var(--ink);text-decoration:none;font-size:17px}
.logo{width:32px;height:32px;border-radius:9px;background:#2458d6;color:#fff;display:grid;place-items:center;font-size:15px}
.top nav a{color:var(--mut);text-decoration:none;font-size:14px;margin-left:18px}.top nav a:hover{color:var(--ink)}
.grid{display:grid;grid-template-columns:230px minmax(0,1fr);gap:40px;padding:40px 0 64px}
aside h2{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:0 0 10px}
aside ul{list-style:none;margin:0;padding:0;position:sticky;top:20px}
aside li a{display:block;padding:7px 10px;border-radius:8px;color:var(--ink);text-decoration:none;font-size:14.5px}
aside li a:hover{background:color-mix(in srgb,var(--ink) 5%,transparent)}
aside li a[aria-current=page]{background:color-mix(in srgb,var(--accent) 12%,transparent);color:var(--accent);font-weight:600}
article{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:36px 44px;min-width:0}
.crumbs{font-size:13px;color:var(--mut);margin-bottom:10px}.crumbs a{color:var(--mut)}
h1{font-size:34px;line-height:1.15;letter-spacing:-.02em;margin:0 0 6px}
.updated{color:var(--mut);font-size:14px;margin:0 0 24px}
.lead{font-size:17.5px}
h2{font-size:20px;margin:34px 0 10px;scroll-margin-top:20px}h3{font-size:16px;margin:20px 0 6px}
ul,ol{padding-left:22px}li{margin:6px 0}
table{width:100%;border-collapse:collapse;font-size:14.5px;margin:10px 0}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:20px}
.cards a{display:block;padding:18px;border:1px solid var(--line);border-radius:12px;text-decoration:none;color:var(--ink);background:var(--bg)}
.cards a:hover{border-color:color-mix(in srgb,var(--mut) 45%,var(--line))}.cards b{display:block;margin-bottom:4px}.cards span{color:var(--mut);font-size:14px}
footer{border-top:1px solid var(--line);background:var(--panel);font-size:14px;color:var(--mut)}
footer .wrap{display:flex;flex-wrap:wrap;gap:8px 18px;justify-content:space-between;padding:22px 20px}footer a{color:var(--mut)}
@media (max-width:800px){.grid{grid-template-columns:1fr;gap:16px;padding:20px 0 40px}aside ul{position:static;display:flex;flex-wrap:wrap;gap:4px}
article{padding:22px 18px}h1{font-size:27px}.top nav a:not(:last-child){display:none}}
"""


def _fill(text, v):
    return text.format(**v)


def _layout(slug, title, description, body_html, v, crumbs):
    canonical = f"{v['app']}/legal" + (f"/{slug}" if slug else "")
    full_title = f"{title} | {v['brand']}"
    ld = [
        {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": description, "url": canonical,
         "dateModified": UPDATED.isoformat(), "inLanguage": "en-GB",
         "publisher": {"@type": "Organization", "name": v["entity"], "url": v["site"],
                       "contactPoint": {"@type": "ContactPoint", "email": v["support"], "contactType": "customer support"}}},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]},
    ]
    nav = "".join(f'<li><a href="/legal/{s}"{" aria-current=page" if s == slug else ""}>{html.escape(PAGES[s]["title"])}</a></li>'
                  for s in ORDER)
    crumbs_html = " › ".join(f'<a href="{u}">{html.escape(n)}</a>' for n, u in crumbs[:-1]) + f" › {html.escape(crumbs[-1][0])}"
    e = html.escape
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(canonical)}">
<meta name="robots" content="index, follow">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(v['brand'])}">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{e(full_title)}">
<meta name="twitter:description" content="{e(description)}">
<link rel="icon" href="data:,">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<header class="top"><div class="wrap">
<a class="brand" href="{e(v['site'])}"><span class="logo" aria-hidden="true">{e(v['brand'][:1])}</span>{e(v['brand'])}</a>
<nav aria-label="Main"><a href="/legal">Legal</a><a href="mailto:{e(v['support'])}">Contact</a><a href="/login">Log in</a></nav>
</div></header>
<div class="wrap grid">
<aside aria-label="Legal pages"><h2>Legal</h2><ul>{nav}</ul></aside>
<main><article>
<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>
<h1>{e(title)}</h1>
<p class="updated">Last updated {e(v['updated_text'])}</p>
{body_html}
</article></main>
</div>
<footer><div class="wrap">
<span>© {UPDATED.year} {e(v['entity'])}. All rights reserved.</span>
<span>{" · ".join(f'<a href="/legal/{s}">{e(PAGES[s]["title"])}</a>' for s in ORDER)}</span>
</div></footer>
</body>
</html>"""


def _values():
    v = _v()
    v["updated_text"] = _date()
    v["updated"] = v["updated_text"]
    return v


@router.get("/legal", response_class=HTMLResponse, include_in_schema=False)
@router.get("/legal/", response_class=HTMLResponse, include_in_schema=False)
def legal_index():
    v = _values()
    cards = "".join(f'<a href="/legal/{s}"><b>{html.escape(PAGES[s]["title"])}</b><span>{html.escape(_fill(PAGES[s]["description"], v))}</span></a>'
                    for s in ORDER)
    body = (f'<p class="lead">The terms and policies for using {html.escape(v["brand"])}, the AI receptionist for roofing and guttering '
            f'businesses. Questions? Email <a href="mailto:{html.escape(v["support"])}">{html.escape(v["support"])}</a>.</p><div class="cards">{cards}</div>')
    desc = f"{v['brand']} legal centre: terms of service, privacy policy, cookies, data deletion, cancellation and refunds, and acceptable use."
    return _layout("", "Legal", desc, body, v, [("Home", v["site"]), ("Legal", f"{v['app']}/legal")])


@router.get("/legal/{slug}", response_class=HTMLResponse, include_in_schema=False)
def legal_page(slug: str):
    page = PAGES.get(slug)
    if not page:
        raise HTTPException(404, "Not found")
    v = _values()
    return _layout(slug, page["title"], _fill(page["description"], v), _fill(page["body"], v), v,
                   [("Home", v["site"]), ("Legal", f"{v['app']}/legal"), (page["title"], f"{v['app']}/legal/{slug}")])


# short, memorable addresses
for _alias, _slug in {"terms": "terms", "privacy": "privacy", "cookies": "cookies", "refunds": "cancellation-refunds",
                      "cancellation": "cancellation-refunds", "data-deletion": "data-deletion"}.items():
    def _redirect(slug=_slug):
        return Response(status_code=301, headers={"Location": f"/legal/{slug}"})
    router.add_api_route(f"/{_alias}", _redirect, methods=["GET"], include_in_schema=False)


@router.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots():
    app = config.PUBLIC_URL.rstrip("/")
    return ("User-agent: *\nAllow: /$\nAllow: /legal\nAllow: /login\nAllow: /signup\nDisallow: /dashboard\nDisallow: /admin/\n"
            "Disallow: /api/\nDisallow: /platform/\nDisallow: /media/\n"
            f"Disallow: /demo/\n\nSitemap: {app}/sitemap.xml\n")


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap():
    app = config.PUBLIC_URL.rstrip("/")
    urls = [(f"{app}/", "weekly", "1.0"), (f"{app}/signup", "monthly", "0.8"), (f"{app}/login", "monthly", "0.5"),
            (f"{app}/legal", "monthly", "0.5")] + \
           [(f"{app}/legal/{s}", "yearly", "0.4") for s in ORDER]
    body = "".join(f"<url><loc>{html.escape(u)}</loc><lastmod>{UPDATED.isoformat()}</lastmod><changefreq>{f}</changefreq>"
                   f"<priority>{p}</priority></url>" for u, f, p in urls)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + body + "</urlset>", media_type="application/xml")


APP_PAGES = {   # path -> (title, description, indexable)
    "/login": ("Log in", "Log in to your {brand} dashboard to see leads, calls, bookings and your AI receptionist's answers.", True),
    "/signup": ("Start your free trial", "Create your {brand} account and get an AI receptionist for your roofing or guttering business "
                "in about ten minutes. 14 days free.", True),
    "/dashboard": ("Dashboard", "Your {brand} dashboard.", False),
    "/reset": ("Choose a new password", "Choose a new password for your {brand} account.", False),
}


def _app_page(path):
    """The dashboard's single-page app, with a title, description and canonical URL for this address."""
    title, desc, index = APP_PAGES[path]
    brand, app = config.BRAND_NAME, config.PUBLIC_URL.rstrip("/")
    text = (config.STATIC_DIR / "admin" / "index.html").read_text()
    text = (text.replace("{{TITLE}}", html.escape(f"{title} · {brand}")).replace("{{DESC}}", html.escape(desc.format(brand=brand)))
            .replace("{{CANONICAL}}", app + path).replace("{{ROBOTS}}", "index, follow" if index else "noindex, nofollow")
            .replace("{{APP_URL}}", app).replace("{{BRAND}}", html.escape(brand)))
    return HTMLResponse(text, headers={"Cache-Control": "no-cache"})


for _path in APP_PAGES:
    router.add_api_route(_path, lambda _p=_path: _app_page(_p), methods=["GET"], include_in_schema=False)
    router.add_api_route(_path + "/", lambda _p=_path: Response(status_code=301, headers={"Location": _p}),
                         methods=["GET"], include_in_schema=False)


@router.get("/admin/", include_in_schema=False)
def admin_index():
    """Old address: the page sends people on to /dashboard (keeping #/... deep links) or /login."""
    return _app_page("/dashboard")
