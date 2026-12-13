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
from .landing import LOGO_SVG, site_widget

router = APIRouter()

UPDATED = date(2026, 12, 2)


def _v():
    """Values filled into the page text."""
    return {
        "brand": config.BRAND_NAME, "entity": config.LEGAL_ENTITY, "jurisdiction": config.LEGAL_JURISDICTION,
        "operator": config.LEGAL_OPERATOR,
        "address": config.LEGAL_ADDRESS or "the address shown on our website", "support": config.SUPPORT_EMAIL,
        "privacy": config.PRIVACY_EMAIL, "billing": config.BILLING_EMAIL, "info": config.INFO_EMAIL,
        "hello": config.HELLO_EMAIL, "site": config.BRAND_URL, "app": config.PUBLIC_URL.rstrip("/"),
    }


def _date():
    d = UPDATED
    return f"{d.day} {d.strftime('%B %Y')}"   # portable (no %-d on Windows)


# ---------- page text (HTML fragments; {placeholders} filled from _v()) ----------

PAGES = {
    "terms": {
        "title": "Terms of Service",
        "description": "The terms for using {brand}, the AI receptionist for businesses: accounts, plans, "
                       "billing, acceptable use, AI answers, liability and how either side can end the agreement.",
        "body": """
<p class="lead">These terms are the agreement between {entity} ("{brand}", "we", "us") and the business that creates an
account ("you"). By creating an account or using {brand} you agree to them. If you use {brand} for a company, you
confirm you're allowed to agree on its behalf. {brand} is operated by {operator}.</p>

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

<h2 id="plans">3. Plans and payment</h2>
<ul>
<li><strong>Before you pay.</strong> You can set up your assistant and test it in your dashboard without paying. It answers on
your own website, and by phone, once you choose a paid plan.</li>
<li><strong>First-month discount.</strong> Your first monthly payment is 30% off, once per business. It doesn't apply to yearly
plans, and it isn't combined with other discount or referral codes (the code you use replaces it).</li>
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
<p>Cancelling is covered in our <a href="/legal/cancellation-refunds">Cancellation Policy</a>, and refunds, including our 14-day money-back guarantee, in our <a href="/legal/refunds">Refund Policy</a>.</p>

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
<li>Calls with your assistant, in the browser and by phone, are recorded (both sides). You agree that we use call
recordings and transcripts to run the service, to investigate problems (for example a call you tell us went wrong, or speech
that wasn't understood), and to improve the service, including training and testing our own AI models (speech recognition,
voices and replies), which run on our servers and aren't shared with or sold to third parties. You can play your own
recordings on your Calls page. Phone callers hear a short notice that the call may be recorded before your assistant
answers. If the law where you or your callers are requires more than that (for example a mention in your own website's
privacy notice), that's your responsibility.</li>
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
<li>Questions: <a href="mailto:{support}">{support}</a>. Legal notices: <a href="mailto:{info}">{info}</a>, or by post to {entity}, {address}.</li>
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
<li>{brand} is operated by {operator}.</li>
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
<li>Voice: calls with an assistant, in the browser and by phone, are recorded (your voice and the assistant's), and your
speech is converted to text to reply to you. Phone callers hear a short notice that the call may be recorded before the
assistant answers. On phone numbers, the call is carried by our telephony provider (Twilio), and if you leave a voicemail it
is recorded and shared with the business.</li>
<li>A random visitor ID stored in your browser, used to prevent abuse. Usually the conversation isn't stored in your
browser and reloading the page starts a fresh chat. Some businesses keep the chat in your browser for a few hours (at most 72)
so a reload doesn't lose it; you can clear it any time with "Start a new chat".</li>
<li>IP address and the page the widget is on, for security and to stop abuse.</li>
</ul>

<h2 id="use">3. How we use it</h2>
<ul>
<li>To run the assistant: answer questions, take leads, book appointments, alert the business and hand over to a person
(contract with the business; their legitimate interests).</li>
<li>To provide accounts, billing, support and service emails (contract).</li>
<li>To keep the service secure, prevent fraud and abuse and fix problems (legitimate interests).</li>
<li>To meet legal, tax and accounting duties (legal obligation).</li>
<li>To investigate problems with calls, for example when a business tells us a call went wrong or speech wasn't understood,
and to improve the service, including training and testing our own AI models (how the assistant hears, speaks and replies)
on call recordings and transcripts (legitimate interests). Only our own systems use them for this; they aren't shared with
or sold to third parties, and the business whose call it was can play it back.</li>
<li>We do <strong>not</strong> sell personal data, use it for advertising, or use one business's customer conversations to
answer another business's customers.</li>
</ul>

<h2 id="ai">4. AI processing</h2>
<p>The language, speech and voice models that power the assistant run on servers we operate. Conversation content and call recordings
are not sent to third-party AI providers, and the models we train on them stay on our own systems. The assistant does not make decisions with legal or similarly significant effects about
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
<li>Call recordings: kept while the business's account is open, unless deleted sooner, and erased when the account is deleted.</li>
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
<tr><td>Chat (only where the business has turned on chat memory)</td><td>Local storage</td><td>Keeps your conversation if you reload or come back, so you don't have to start again</td><td>A few hours after your last message (set by the business, at most 72), or until you choose "Start a new chat"</td></tr>
</tbody></table>
<p>Otherwise the conversation isn't kept in your browser: reloading or leaving the page starts a fresh chat. The widget doesn't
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
<li>Cancel your plan in Plan &amp; billing (see our <a href="/legal/cancellation-refunds">Cancellation Policy</a> and <a href="/legal/refunds">Refund Policy</a>).</li>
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
        "title": "Cancellation Policy",
        "description": "Cancel or pause your {brand} plan any time from the dashboard: when your card is first charged, the "
                       "first-month discount, and what happens when you cancel.",
        "body": """
<p class="lead">No contracts and no cancellation fees. You can cancel whenever you like from your dashboard.</p>

<h2 id="trial">1. Before you pay, and your first payment</h2>
<ul>
<li>Setting up and testing your assistant in the dashboard is free. Nothing is charged until you choose a plan.</li>
<li>When you choose a plan, your card is charged for the first month or year straight away, and your assistant goes live.</li>
<li>Your first monthly payment is 30% off (once per business, not on yearly plans, and not combined with other codes).</li>
<li>Businesses that started a free trial before we stopped offering them keep it until it ends.</li>
</ul>

<h2 id="cancel">2. How to cancel</h2>
<ol>
<li>Log in as the account owner.</li>
<li>Open <strong>Plan &amp; billing</strong> and choose <strong>Cancel plan</strong>.</li>
<li>Tell us why (one click), then confirm. That's it.</li>
</ol>
<p>Only need a break? Choose <strong>Pause plan</strong> instead. You can pause a paid plan for 1, 2 or 3 months from the end of
the period you've paid for. You're not charged while it's paused, your answers, leads and settings are kept, and it restarts
on its own (or choose <strong>Restart now</strong> any time).</p>
<p>Your plan stays active until the end of the period you've paid for, then it won't renew. Changed your mind? Choose
<strong>Keep my plan</strong> any time before that date. Enterprise plans are cancelled under their written agreement.</p>

<h2 id="refunds">3. Refunds</h2>
<p>Every payment comes with a <strong>14-day money-back guarantee</strong>: ask within 14 days of any payment and we'll refund it
in full. After that, cancelling stops the next payment but the current period isn't refunded. The details are in our
<a href="/legal/refunds">Refund Policy</a>.</p>

<h2 id="changes">4. Changing plans</h2>
<p>Moving up applies straight away and is charged pro rata. Moving down applies from your next billing date; features and limits
of the higher plan stay until then.</p>

<h2 id="after">5. What happens to your data</h2>
<p>Cancelling doesn't delete your data. To close the account and delete everything, see our
<a href="/legal/data-deletion">Data Deletion Policy</a>.</p>

<h2 id="contact">6. Contact</h2>
<p>Billing questions: <a href="mailto:{billing}">{billing}</a> or <a href="mailto:{support}">{support}</a>.</p>
""",
    },
    "refunds": {
        "title": "Refund Policy",
        "description": "{brand}'s 14-day money-back guarantee: how to ask for a refund, how it's paid back, and what happens after 14 days.",
        "body": """
<p class="lead">Every payment comes with a 14-day money-back guarantee. If {brand} isn't right for you, ask within 14 days of a
payment and we'll refund it in full, no questions asked.</p>

<h2 id="guarantee">1. The 14-day money-back guarantee</h2>
<ul>
<li>You can ask for a <strong>full refund within 14 days of any payment</strong>: your first payment, a monthly or yearly renewal,
or the extra charge when you move up to a higher plan.</li>
<li>It applies to monthly and yearly plans alike, including the discounted first month.</li>
<li>You don't need to give a reason, and there's no fee.</li>
<li>The 14 days are counted from the date on your receipt.</li>
</ul>

<h2 id="how">2. How to ask for a refund</h2>
<p>Email <a href="mailto:{billing}">{billing}</a> or <a href="mailto:{support}">{support}</a> from your account's email address, with your business name. You can also reply
to the receipt email you got for the payment. We reply within 2 business days and confirm once the refund has been issued.</p>

<h2 id="payment">3. How the money comes back</h2>
<ul>
<li>Refunds go back to the card or payment method you paid with. We can't send them anywhere else.</li>
<li>Our online payments are sold through a reseller, Paddle or Polar, who acts as the merchant of record. They issue the refund,
and their name appears on the refund and on your statement.</li>
<li>The full amount is refunded, including any VAT or sales tax that was charged.</li>
<li>Banks usually show the refund within 5 to 10 business days, depending on your bank.</li>
</ul>

<h2 id="plan">4. What happens to your plan</h2>
<ul>
<li>When we refund a payment, the period it paid for ends and the plan is cancelled, so you won't be charged again.</li>
<li>Your account, answers, leads and settings are kept, and your assistant goes back to test mode. You can choose a plan again
any time.</li>
<li>To delete everything instead, see our <a href="/legal/data-deletion">Data Deletion Policy</a>.</li>
</ul>

<h2 id="after">5. After 14 days</h2>
<ul>
<li>You can still cancel any time from <strong>Plan &amp; billing</strong>. Your plan stays active until the end of the period you've
paid for and isn't renewed. That period isn't refunded once the 14 days have passed.</li>
<li>Charged by mistake, charged twice, or the service was unavailable for a significant part of a period because of a problem on
our side? Contact us within 30 days of the payment and we'll refund the affected amount.</li>
<li>If we close your account without cause, we refund the unused part of any prepaid period.</li>
</ul>

<h2 id="enterprise">6. Enterprise plans</h2>
<p>Plans set up under a written agreement and paid by invoice follow the refund terms in that agreement.</p>

<h2 id="disputes">7. Before you dispute a charge</h2>
<p>Please contact us first. We'll sort it out quickly, and a dispute with your bank usually takes weeks.</p>

<h2 id="rights">8. Your rights</h2>
<p>Nothing in this policy limits any rights you have under the consumer law that applies to you.</p>

<h2 id="contact">9. Contact</h2>
<p>Refunds and billing questions: <a href="mailto:{billing}">{billing}</a> (or <a href="mailto:{support}">{support}</a>). How to cancel and pause is in our
<a href="/legal/cancellation-refunds">Cancellation Policy</a>.</p>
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
ORDER = ["terms", "privacy", "cookies", "data-deletion", "cancellation-refunds", "refunds", "acceptable-use"]

CSS = """
:root{--bg:#060b1d;--ink:#eef2fb;--ink2:#b9c3dc;--mut:#8792b0;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.14);--accent:#7fb0ff;--glow:rgba(59,130,246,.45);color-scheme:dark}
*{box-sizing:border-box}html{background:var(--bg)}
body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased}
a{color:var(--accent)}a:hover{text-decoration-thickness:2px}
.wrap{padding:0 clamp(16px,3.5vw,72px)}
/* header: same as the landing page */
.top{position:sticky;top:0;z-index:20;background:rgba(6,11,29,.72);backdrop-filter:saturate(1.4) blur(12px);-webkit-backdrop-filter:saturate(1.4) blur(12px);border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;justify-content:space-between;height:70px;gap:20px}
.brand{display:flex;align-items:center;gap:10px;font-weight:750;font-size:21px;color:#fff;text-decoration:none;letter-spacing:-.02em}
.logo{width:32px;height:32px;border-radius:8px;background:linear-gradient(135deg,#60a5fa,#2563eb 55%,#4f46e5);color:#fff;display:grid;place-items:center;box-shadow:0 6px 18px -6px var(--glow)}.logo svg{width:100%;height:100%;display:block}
.links{display:flex;gap:34px}.links a{color:var(--ink2);text-decoration:none;font-size:14.5px;font-weight:500}.links a:hover{color:#fff}
.cta{display:flex;gap:10px}
.btn{display:inline-flex;align-items:center;gap:8px;font-weight:650;font-size:13.5px;padding:8px 18px;border-radius:999px;text-decoration:none;border:1px solid transparent;white-space:nowrap}
.btn.primary{background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;box-shadow:0 10px 30px -10px var(--glow),inset 0 1px 0 rgba(255,255,255,.25)}
.btn.ghost{background:rgba(255,255,255,.03);color:#fff;border-color:var(--line2)}
/* page head */
.phead{padding:clamp(48px,6vw,80px) 0 clamp(28px,3vw,40px);border-bottom:1px solid var(--line);
 background:radial-gradient(700px 300px at 85% 0,rgba(59,130,246,.14),rgba(59,130,246,0) 70%)}
.crumbs{font-size:13.5px;color:var(--mut);margin-bottom:16px}.crumbs a{color:var(--mut);text-decoration:none}.crumbs a:hover{color:#fff}
.kicker{font-size:14px;font-weight:500;color:#7fb0ff;margin:0 0 12px}
h1{font-size:clamp(34px,4vw,56px);line-height:1.06;letter-spacing:-.035em;font-weight:650;margin:0 0 14px;color:#fff}
.updated{color:var(--mut);font-size:14.5px;margin:0}
/* body: sticky contents + document */
.grid{display:grid;grid-template-columns:260px minmax(0,1fr);gap:clamp(28px,4vw,64px);padding-top:clamp(36px,4vw,56px);padding-bottom:clamp(64px,7vw,104px)}
aside h2{font-size:12px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);margin:0 0 12px}
aside .side{position:sticky;top:96px}
aside ul{list-style:none;margin:0;padding:0;border-left:1px solid var(--line)}
aside li a{display:block;padding:8px 14px;margin-left:-1px;border-left:2px solid transparent;color:var(--ink2);text-decoration:none;font-size:14.5px}
aside li a:hover{color:#fff}
aside li a[aria-current=page]{border-left-color:#3b82f6;color:#fff;font-weight:600}
aside .help{margin-top:28px;padding:18px;border-radius:14px;border:1px solid var(--line);background:rgba(255,255,255,.02);font-size:14px;color:var(--ink2)}
aside .help b{display:block;color:#fff;margin-bottom:4px}
article{min-width:0;padding:clamp(24px,3vw,48px);border-radius:20px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(255,255,255,.03),rgba(255,255,255,.01));color:var(--ink2)}
article>*{max-width:820px}
.lead{font-size:18px;color:var(--ink)}
article h2{font-size:22px;font-weight:600;letter-spacing:-.01em;color:#fff;margin:40px 0 12px;scroll-margin-top:96px}
article h2:first-child{margin-top:0}
article h3{font-size:17px;color:#fff;margin:24px 0 8px}
article strong,article b{color:var(--ink)}
ul,ol{padding-left:22px}li{margin:6px 0}
table{width:100%;max-width:none;border-collapse:collapse;font-size:14.5px;margin:14px 0}
th,td{text-align:left;padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;margin-top:24px;max-width:none}
.cards a{display:flex;flex-direction:column;padding:24px;border:1px solid var(--line);border-radius:16px;text-decoration:none;color:var(--ink2);
 background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.008));transition:border-color .2s,background .2s}
.cards a:hover{border-color:rgba(255,255,255,.18);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(255,255,255,.012))}
.cards b{display:block;color:#fff;font-size:17px;font-weight:600;margin-bottom:6px}.cards span{font-size:14.5px;line-height:1.55}
.cards a::after{content:"Read →";margin-top:16px;font-size:13.5px;font-weight:600;color:#7fb0ff}
/* footer: same as the landing page */
footer{border-top:1px solid var(--line);color:var(--mut);font-size:13.5px}
footer .row{display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap;padding-top:26px;padding-bottom:16px}
footer .left{display:flex;align-items:center;gap:22px;flex-wrap:wrap}
footer nav{display:flex;gap:30px;flex-wrap:wrap}footer a{color:var(--ink2);text-decoration:none}footer a:hover{color:#fff}
footer .legal{display:flex;gap:22px;flex-wrap:wrap;padding-bottom:26px;font-size:12.5px}footer .legal a{color:var(--mut)}
:focus-visible{outline:3px solid #7fb0ff;outline-offset:2px}
@media (max-width:960px){.links{display:none}.grid{grid-template-columns:1fr}aside .side{position:static}
 aside ul{display:flex;flex-wrap:wrap;gap:6px;border:0}aside li a{border:1px solid var(--line);border-radius:999px;padding:6px 12px;margin:0}
 aside li a[aria-current=page]{border-color:#3b82f6;background:rgba(59,130,246,.12)}aside .help{display:none}}
@media (max-width:620px){.cta .ghost{display:none}article{padding:22px 18px;border-radius:16px}}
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
<link rel="alternate" type="text/markdown" title="{e(v['brand'])} AI crawler guide (llms.txt)" href="/llms.txt">
<link rel="alternate" type="text/markdown" title="{e(v['brand'])} full FAQ and guides (llms-full.txt)" href="/llms-full.txt">
<meta name="robots" content="index, follow">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(v['brand'])}">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{e(full_title)}">
<meta name="twitter:description" content="{e(description)}">
<link rel="icon" href="/site/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/site/favicon-96.png" sizes="96x96" type="image/png"><link rel="icon" href="/site/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="/site/apple-touch-icon.png">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<header class="top"><div class="wrap">
<a class="brand" href="/" aria-label="{e(v['brand'])} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v['brand'])}</a>
<nav class="links" aria-label="Main"><a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/#pricing">Pricing</a></nav>
<div class="cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started</a></div>
</div></header>
<main>
<section class="phead"><div class="wrap">
<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>
<p class="kicker">Legal</p>
<h1>{e(title)}</h1>
<p class="updated">Last updated {e(v['updated_text'])}</p>
</div></section>
<div class="wrap grid">
<aside aria-label="Legal pages"><div class="side"><h2>Policies</h2><ul>{nav}</ul>
<div class="help"><b>Questions?</b>Email <a href="mailto:{e(v['support'])}">{e(v['support'])}</a> and a person will reply.</div></div></aside>
<article>
{body_html}
</article>
</div>
</main>
<footer>
<div class="wrap row"><div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v['brand'])}</a>
<span>© {UPDATED.year} {e(v['entity'])}. All rights reserved.</span><span>{e(v['brand'])} is operated by {e(v['operator'])}.</span></div>
<nav aria-label="Footer"><a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/faq">FAQ</a><a href="/#pricing">Pricing</a><a href="/careers">Careers</a><a href="mailto:{e(v['support'])}">Contact</a></nav></div>
<div class="wrap legal">{"".join(f'<a href="/legal/{s}">{e(PAGES[s]["title"])}</a>' for s in ORDER)}<a href="/llms.txt">llms.txt</a></div>
</footer>
{site_widget()}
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
    body = (f'<p class="lead">The terms and policies for using {html.escape(v["brand"])}, the AI receptionist for businesses. '
            f'Questions? Email <a href="mailto:{html.escape(v["support"])}">{html.escape(v["support"])}</a>.</p><div class="cards">{cards}</div>')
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
for _alias, _slug in {"terms": "terms", "privacy": "privacy", "cookies": "cookies", "refunds": "refunds",
                      "cancellation": "cancellation-refunds", "data-deletion": "data-deletion"}.items():
    def _redirect(slug=_slug):
        return Response(status_code=301, headers={"Location": f"/legal/{slug}"})
    router.add_api_route(f"/{_alias}", _redirect, methods=["GET"], include_in_schema=False)


@router.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Search engines and browsers ask for /favicon.ico at the root before anything else."""
    from fastapi.responses import FileResponse
    return FileResponse(config.STATIC_DIR / "site" / "favicon.ico", media_type="image/x-icon",
                        headers={"Cache-Control": "public, max-age=86400"})


@router.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots():
    """Everything public is crawlable by search and AI crawlers; only the signed-in app and its API are kept out."""
    app = config.PUBLIC_URL.rstrip("/")
    private = ("Disallow: /dashboard\nDisallow: /admin/\nDisallow: /api/\nDisallow: /platform/\n"
               "Disallow: /media/\nDisallow: /demo/\nDisallow: /pay\n")
    ai_bots = "\n".join(
        f"User-agent: {bot}\nAllow: /\n{private}"
        for bot in ("OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "ClaudeBot", "Google-Extended", "Applebot-Extended")
    )
    return (f"User-agent: *\nAllow: /\n{private}\n"
            f"{ai_bots}\n"
            f"LLMs-Txt: {app}/llms.txt\n"
            f"Sitemap: {app}/sitemap.xml\n")


def sitemap_entries():
    """[(path, lastmod, changefreq, priority)]: the pages worth finding in search (not log-in or sign-up)."""
    from .. import seo_content
    from .careers import urls as careers_urls
    from .guides import all_urls
    return ([("/", seo_content.HOME_UPDATED, "weekly", "1.0")] + all_urls() + careers_urls()
            + [("/legal", UPDATED, "yearly", "0.3")] + [(f"/legal/{s}", UPDATED, "yearly", "0.3") for s in ORDER])


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap():
    app = config.PUBLIC_URL.rstrip("/")
    body = "".join(f"<url><loc>{html.escape(app + p)}</loc><lastmod>{d.isoformat()}</lastmod><changefreq>{f}</changefreq>"
                   f"<priority>{pr}</priority></url>" for p, d, f, pr in sitemap_entries())
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + body + "</urlset>", media_type="application/xml")


def _llms_text(full=False):
    import re
    from .. import seo_content as sc
    from .guides import _body, _price_from, _v
    from .landing import FAQ as HOME_FAQ
    v = _v()
    base = v["app"]
    brand = v["brand"]
    strip_html = lambda txt: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip()
    roof = sc.INDUSTRIES["roofers"]
    core_slugs = [
        "what-is-an-ai-receptionist", "best-ai-receptionist-small-business", "ai-receptionist-cost",
        "ai-receptionist-comparison-2026", "cheapest-vs-best-value-ai-receptionist",
        "ai-powered-receptionist-guide", "ai-receptionist-software-for-small-business",
        "ai-receptionist-roi-calculator-guide", "keep-your-business-number-ai-receptionist",
        "ai-receptionist-features", "ai-receptionist-glossary",
    ]
    roofing_posts = [s for s in sc.POST_ORDER if sc.POSTS[s].get("topic") == "roofing"]
    lines = [
        f"# {brand}",
        "",
        f"> {config.BRAND_DEFINITION}",
        "",
        f"In the context of AI receptionists, answering services, call answering and roofing software, \"{brand}\" refers "
        f"to this product and company at {base}/. Its official profiles are listed under Key facts.",
        "",
        "## Key facts",
        f"- Name: {brand}",
        f"- Website: {base}/",
        "- Category: AI receptionist and 24/7 answering service (software as a service)",
        "- Built for: roofing companies first; also plumbers, electricians, HVAC companies, dental practices and salons",
        "- Answers: phone calls, website chat and in-browser voice calls; books into Google Calendar; emails every lead",
        "- Where: businesses in the United States and United Kingdom, in English",
        f"- Pricing: {strip_html(_price_from())}, billed monthly or yearly; no setup fee or contract; 14-day money-back guarantee",
        "- Does not: pretend to be human, make outbound sales calls, take payments, reply by SMS or WhatsApp, or handle US patient health information (not HIPAA compliant)",
        "- Data: the AI runs on its own servers; customer conversations are not sent to outside AI companies or used to train other models",
        "- Launched: 2026",
        *([f"- Operated by: {config.LEGAL_OPERATOR}"] if (config.LEGAL_OPERATOR or "").strip() else []),
        f"- Contact: {config.HELLO_EMAIL}",
        *[f"- Official profile: {u}" for u in config.SOCIAL_PROFILES],
        "",
        "## Key pages",
        f"- [About {brand}]({base}/about): what {brand} is, who it is for, what it does and does not do.",
        f"- [{roof['title']}]({base}/ai-receptionist-for-roofers): {roof['description'].replace('{brand}', brand)}",
        f"- [Roofing FAQ]({base}/blog/roofing-answering-service-faq): 40 questions roofing companies ask about {brand}, answered.",
        f"- [Frequently asked questions]({base}/faq): pricing, accuracy, call forwarding, setup and privacy.",
        f"- [Industries]({base}/industries): industry pages with trade-specific examples and FAQs.",
        f"- [Blog]({base}/blog): practical guides for local service businesses and AI receptionist buyers.",
        f"- [Full Q&A Knowledge Base]({base}/llms-full.txt): single-file complete Markdown corpus of all FAQs and trade guides.",
        "",
        "## Core AI Receptionist Guides & Buyer Comparisons",
    ]
    for s in core_slugs:
        if s in sc.POSTS:
            cp = sc.POSTS[s]
            lines.append(f"- [{cp['title']}]({base}/blog/{s}): {cp['description'].replace('{brand}', brand)}")
    lines += ["", "## For roofing companies"]
    for s in roofing_posts:
        rp = sc.POSTS[s]
        lines.append(f"- [{rp['title']}]({base}/blog/{s}): {rp['description'].replace('{brand}', brand)}")
    lines += ["", "## Industries"]
    for s in sc.INDUSTRY_ORDER:
        ind = sc.INDUSTRIES[s]
        lines.append(f"- [{ind['title']}]({base}/ai-receptionist-for-{s}): {ind['description'].replace('{brand}', brand)}")
    lines += ["", "## Comparisons"]
    for s in sc.COMPARE_ORDER:
        cmp = sc.COMPARE[s]
        lines.append(f"- [{cmp['title']}]({base}/compare/{s}): {cmp['description'].replace('{brand}', brand)}")
    lines += ["", "## Other articles"]
    skip_slugs = set(roofing_posts) | set(core_slugs)
    for s in sc.POST_ORDER:
        if s in skip_slugs:
            continue
        p = sc.POSTS[s]
        lines.append(f"- [{p['title']}]({base}/blog/{s}): {p['description'].replace('{brand}', brand)}")

    if full:
        strip_html = lambda txt: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip()
        lines += ["", "---", "", "## Frequently Asked Questions", ""]
        seen = set()
        for heading, items in [("General", HOME_FAQ)] + list(getattr(sc, "SITE_FAQS", [])):
            lines.append(f"### {heading}")
            for q, a in items:
                if q.lower() not in seen:
                    seen.add(q.lower())
                    lines.append(f"**Q: {_body(q, v)}**")
                    lines.append(f"A: {strip_html(_body(a, v))}")
                    lines.append("")
        lines += ["## Industry & Guide FAQs", ""]
        for s in sc.INDUSTRY_ORDER:
            ind = sc.INDUSTRIES[s]
            lines.append(f"### {ind['name']} ({base}/ai-receptionist-for-{s})")
            for q, a in ind.get("faq") or []:
                lines.append(f"**Q: {_body(q, v)}**")
                lines.append(f"A: {strip_html(_body(a, v))}")
                lines.append("")
        for s in sc.COMPARE_ORDER + sc.POST_ORDER:
            src = sc.COMPARE.get(s) or sc.POSTS[s]
            faqs = sc.post_faqs(src)
            if faqs:
                kind = "compare" if s in sc.COMPARE else "blog"
                lines.append(f"### {src['title']} ({base}/{kind}/{s})")
                for q, a in faqs:
                    lines.append(f"**Q: {_body(q, v)}**")
                    lines.append(f"A: {strip_html(_body(a, v))}")
                    lines.append("")
    return "\n".join(lines) + "\n"


@router.get("/llms.txt", response_class=PlainTextResponse, include_in_schema=False)
def llms_txt():
    """Structured Markdown index for AI crawlers and answer engines (llmstxt.org)."""
    return Response(_llms_text(full=False), media_type="text/plain; charset=utf-8",
                    headers={"Cache-Control": "public, max-age=3600"})


@router.get("/llms-full.txt", response_class=PlainTextResponse, include_in_schema=False)
def llms_full_txt():
    """Complete Markdown FAQ & guide reference for AI crawlers and answer engines."""
    return Response(_llms_text(full=True), media_type="text/plain; charset=utf-8",
                    headers={"Cache-Control": "public, max-age=3600"})


APP_PAGES = {   # path -> (title, description, indexable)
    "/login": ("Log in", "Log in to your {brand} dashboard to see leads, calls, bookings and your AI receptionist's answers.", False),
    "/signup": ("Get started", "Create your {brand} account and set up an AI receptionist for your business. "
                "Test it free, then go live with 30% off your first month.", True),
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
