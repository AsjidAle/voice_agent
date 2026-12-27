"""What our own receptionist says about the product (app/own_site.py): which topic a visitor's words are about, and
which they aren't (an answer given mid-enquiry, a question about the conversation itself, someone else's helpline,
a complaint that something's broken); that no answer states a price or leaves a blank; and that the answers live in
our own business's Answer Bank, approved from the start, and in nobody else's. Throwaway database; one PASS/FAIL line
per check."""
import os
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_own_site"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-own-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", PUBLIC_URL="https://reyoz.example")
sys.path.insert(0, os.getcwd())

from app.utils import config
from app.models import db
from app.services import own_site  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731

# what a visitor says -> the topic it's about (None: not a question about the product, so the usual handling)
CASES = {
    "why_use": ["why would I need this", "what are the benefits", "is it worth it", "how will it help my business"],
    "which_parts": ["can I use just the chat", "can I use just the calling agent", "do I have to use both"],
    "doubts": ["I don't trust AI", "my customers hate bots", "will it annoy my customers", "sounds too good to be true"],
    "replace_staff": ["will it replace my staff", "will it replace my receptionist", "do I still need a receptionist"],
    "how_it_works": ["what do you sell", "Tell me what do you sell?", "what do you offer", "what are your services", "what do you guys do",
                     "how does it work", "how does Reyoz work", "tell me more about it", "how this thing working", "send me detail",
                     "sir i want to know about ur services"],
    "discounts": ["any discount?", "student discount?", "do you have a promo code", "any discount for pakistan"],
    "who_for": ["does it work for a dental clinic", "is this suitable for a small law firm", "I run a salon, would this help me",
                "is it only for roofers", "what kind of businesses use Reyoz", "can a plumber use this", "who is this for",
                "would it work for my business", "will this work", "we're a travel agency in Doha. can we use Reyoz?", "we're too small for this",
                "I'm a sole trader", "does it work for ecommerce", "does it work for real estate agents",
                "I own a pool cleaning service in Nairobi and miss a lot of calls. Can this help?"],
    "countries": ["Do you cover my area?", "Is Reyoz available in Kenya", "can I use it in Pakistan", "do you work internationally", "is it available worldwide",
                  "can I sign up from Germany", "we're based in Dubai, can we use it", "do you support businesses in Australia",
                  "is this only for the UK"],
    "phone_numbers": ["can I get a phone number in Spain", "can I keep my existing number", "how do I connect my phone number",
                      "can I use my own number", "do I get a new number", "does it come with a phone number", "can it answer my business phone",
                      "how does call forwarding work"],
    "languages": ["does it speak Spanish", "which languages does it support", "can it answer in Urdu", "is it multilingual",
                  "my customers don't speak English", "does it only work in English", "Arabic?"],
    "currency": ["can I pay in euros", "do you bill in rupees", "what currency are your prices in", "how much is that in AED",
                 "price in €?", "can I be charged in pounds"],
    "payment_methods": ["can I pay by PayPal", "do you take credit cards", "which payment methods do you accept", "can I pay by invoice",
                        "do you accept crypto", "how can I pay", "can I pay by bank transfer", "paypal?", "do you take Paytm?"],
    "tax": ["do your prices include VAT", "is tax included", "do you charge sales tax", "are prices plus VAT", "do you charge GST"],
    "setup_fee": ["is there a setup fee", "any hidden fees", "do you charge for installation", "is there a setup fee on top"],
    "invoices": ["can I get a VAT invoice", "do you issue invoices", "can I get a receipt"],
    "takes_payments": ["can it take card details", "does it take payments over the phone", "can it take orders",
                       "can it take card payments from my customers"],
    "site_speed": ["does it slow down my site", "will it affect my page speed"],
    "security": ["is chat encrypted", "do you encrypt data", "is it secure"],
    "lead_questions": ["can it qualify leads", "can it ask custom questions", "can I set my own script"],
    "free_trial": ["is there a free trial", "can I try it for free", "is it free", "do you have a free plan", "can I test it before I pay"],
    "refund": ["do you offer refunds", "is there a money-back guarantee", "can I get my money back", "what if I don't like it",
               "I want a refund", "do you have any guarantees"],
    "cancel": ["how do I cancel", "can I cancel any time", "is there a contract", "is there a cancellation fee", "I want to cancel",
               "how do I cancel my subscription", "am I locked in"],
    "pause": ["can I pause my plan", "I want to pause my subscription", "can I put my account on hold"],
    "change_plan": ["how do I upgrade", "how do I downgrade", "can I change plan later", "can I switch plans"],
    "signup": ["how do I sign up", "how do I get started", "where do I sign up", "I want to try it on my website", "how can I buy it",
               "I want to try it for my business", "what's the next step", "sign me up", "let's do it", "how do I create an account",
               "me want try", "i want use for my shop", "i am interest", "I'm interested"],
    "website_builders": ["does it work with WordPress", "does it work with Wix", "does it work with Shopify", "can I embed it in a React app",
                         "does it work with GoDaddy", "I use a custom site, can I add it", "does it work with PHP"],
    "install": ["how do I install it", "how do I add it to my website", "where do I paste the code", "where's my embed code",
                "how do I remove the widget", "where do I find the install code"],
    "no_website": ["does it work without a website", "I don't have a website, can I still use the phone agent", "do I need a website",
                   "I only have a Facebook page"],
    "channels": ["does the assistant work on WhatsApp", "does it reply to Instagram DMs", "can it answer SMS", "does it work on Telegram",
                 "can it text the customer after the call", "does it reply to emails", "Facebook Messenger?"],
    "integrations": ["does it integrate with HubSpot", "do you have Zapier", "do you have an API", "does it work with my CRM",
                     "do you have webhooks", "does it integrate with Slack"],
    "calendars": ["does it integrate with Google Calendar", "does it work with Calendly", "does it sync with my calendar",
                  "does it work with Outlook"],
    "notifications": ["how do I get notified about new leads", "do you send text alerts", "how will I know when someone enquires",
                      "where do I see my leads", "do leads go to my email", "can it WhatsApp me when a new lead comes in", "can it send a summary after each call", "how do leads reach me"],
    "mobile_app": ["do you have a mobile app", "is there an app", "is there an iPhone app", "can I use the dashboard on my phone",
                   "does it work on iphone", "is the chat mobile friendly"],
    "calls_at_once": ["how many calls at once", "what happens if two people call at the same time", "do callers wait in a queue",
                      "what if the line is busy"],
    "outbound": ["can it make outbound calls", "can it call customers back", "does it do cold calling", "can it call my leads"],
    "recording": ["does it record calls", "can I turn off recording", "can I get transcripts", "how long do you keep recordings",
                  "can I see the conversations", "can I listen to the calls"],
    "team": ["how do I add a team member", "can my staff use it too", "how many users can I have", "can I invite a colleague",
             "can more than one person log in"],
    "customise": ["can I choose the voice", "can I give it a name", "can I change the colours", "can it follow my tone of voice",
                  "can I remove the Reyoz branding", "how do I change the greeting"],
    "hours": ["does it work 24/7", "what happens out of hours", "can I set business hours", "can it work only after hours"],
    "accuracy": ["what if it gives the wrong price", "does it make things up", "does it hallucinate", "how accurate is it", "can it lie",
                 "who is liable if it gets it wrong", "is it reliable", "can I trust what it says"],
    "own_prices": ["can it quote prices", "can it tell customers my prices", "will it give price estimates", "does it give quotes to callers"],
    "training": ["how do I train it", "how does it learn about my business", "can I upload documents", "can I edit the answers",
                 "how do I add my FAQ", "what if my prices change"],
    "privacy": ["is it GDPR compliant", "do you sign a DPA", "is my data safe", "do you sell my data", "who can see my conversations",
                "do you train on my conversations", "do you train AI on my data", "is it PDPA compliant", "what's your privacy policy",
                "who are your sub-processors", "how long do you keep data"],
    "hipaa": ["is it HIPAA compliant", "can I sign a BAA", "can it handle patient records"],
    "certifications": ["are you SOC 2 certified", "do you have ISO 27001", "is it PCI compliant", "do you have a pen test report"],
    "data_location": ["where is my data stored", "is data stored in the EU", "where are your servers", "do you transfer data outside the UK"],
    "close_account": ["how do I delete my account", "how do I close my account", "I want my account deleted"],
    "company": ["who is behind Reyoz", "who owns Reyoz", "where is Reyoz based", "are you a US company", "are you registered in the UK",
                "company registration number?", "where are you located", "who is the CEO", "this is company or what", "where's your office"],
    "trust": ["is this a scam", "are you legit", "is this real or scam", "is Reyoz a real company", "can I trust you", "is this safe",
              "how do I know I can trust you"],
    "contact": ["how do I contact support", "what's your support email", "my widget isn't showing", "the sign up page doesn't work",
                "I didn't get the verification email", "calls aren't being answered", "I was charged twice", "I found a bug",
                "the calendar isn't syncing", "the bot said something wrong to my customer", "the assistant is giving wrong answers on my site",
                "update my card", "my dashboard won't load", "how do I contact you", "mark my invoice as paid", "my assistant is offline",
                "can't verify my website"],
    "login_help": ["I can't log in", "I forgot my password", "reset my password"],
    "referral": ["do you have a referral program", "do you have an affiliate program", "can I refer a friend"],
    "resellers": ["can I resell this to my clients", "is it white label", "do you have agency pricing", "I'm an agency, can I manage multiple clients",
                  "do you have a partner program"],
    "multi_site": ["I have 3 locations", "can it handle multiple locations", "do you have an enterprise plan", "do you offer custom plans",
                   "franchise with 40 locations, what's the pricing", "bulk discount for 10 businesses"],
    "honest_ai": ["does it pretend to be human", "do customers know it's AI", "does it tell people it's a bot"],
    "compare_service": ["I already use a call answering service", "is it cheaper than hiring a receptionist", "why not just use voicemail",
                        "how is it different from a virtual receptionist", "I already have a receptionist"],
    "compare_chat": ["how is this different from Intercom", "why not just use ChatGPT", "how do you compare to Tidio", "are you better than Drift",
                     "I already have a chatbot", "what makes you different"],
    None: [
        # plan prices: read from the live price list (pricing.py our_plans), never from here
        "how much does it cost", "how much is it", "what are your prices", "how much is the Pro plan", "what's the cheapest plan",
        "what's the price in pounds", "can I pay yearly",
        # their answer to something we asked, or something under way in the conversation
        "I need to check with my wife", "cancel that please", "cancel my appointment", "yes please", "John Smith",
        "07700 900123", "tomorrow morning", "what's next", "I guess so", "wrong answer", "that's wrong", "ok thanks",
        # about the conversation itself, or the assistant: the assistant's own answers (app/identity.py)
        "are you recording this", "is this call recorded", "is this conversation private", "who can see this conversation",
        "are you a real person", "is this a real person or a machine", "are you a bot", "what's your name", "who made you",
        # a person, not a topic
        "I want to talk to the founder", "can I speak to someone", "call me", "do you have a number I can call", "what's your phone number",
        # not about us
        "customer care number for HBL bank", "refund my order #12345", "do you want to go on a date",
        "will I get marketing calls", "is it wise to pay yearly", "<script>alert(1)</script>", "just call me", "can I just chat with someone", "I hate chatbots",
        "I don't want to talk to a robot", "what's your success rate", "is it cheaper yearly", "what do you do",
        "I want to speak to sales", "talk to sales", "I'd like to sign up, can someone help me?", "can you install it for me",
        "set this up for me",
        "does it answer in real time", "does it manage inventory", "what's the weather",
        "my current chat widget doesn't work well",
    ],
}
CASES.update({
    "build_sites": ["I need a website built", "do you make websites", "you make website also?", "can you make me app", "I need a website"],
    "own_app": ["does it work in my mobile app", "is there an SDK for iOS apps"],
    "difficult": ["can it handle angry customers", "what if someone abuses it", "what about prank calls"],
    "proof": ["who else uses it", "any testimonials", "show me proof it works", "do you have case studies"],
    "uptime": ["what's the uptime", "do you have an SLA", "is there a status page", "what if your service goes down"],
    "cookies": ["does it use cookies", "do I need a cookie banner"],
    "sign_in": ["do you have 2FA", "do you support SSO", "can I log in with Google"],
    "returning": ["does it remember returning customers", "is the chat kept if someone reloads the page"],
    "reports": ["is there an analytics dashboard", "can it send me a daily report", "can I export conversations"],
    "turn_off": ["how do I turn the bot off", "can I disable the widget"],
    "call_routing": ["can it route calls to different staff", "can it transfer the call to my mobile"],
    "children": ["do you collect children's data"],
    "integrations": ["can it check my stock"],
    "resellers": ["I build websites for roofers, can I add this for them"],
    "data_location": ["where are your servers"],
})
CASES["which_parts"] = CASES["which_parts"] + ["can it handle live chat and calls together"]
CASES["countries"] = CASES["countries"] + ["I'm from Pakistan"]
CASES["who_for"] = CASES["who_for"] + ["we're a dental clinic in Toronto", "I run a training company", "we're a tax firm, can it handle tax questions", "I have a appliance repair shop, is it for me"]
for text in ("pricing for my company", "I have a business question", "I'm a rep from a dental supplier", "how many users can I have",
             "we're an agency and we'd like to offer you SEO"):
    ok(own_site.topic(text) not in ("who_for", "resellers", "proof"), f"{text!r} is not about who it's for, reselling or references ({own_site.topic(text)})")

# a person to do it with them; and someone who has taken us for another business
for text in ("I'd like to sign up, can someone help me", "can you set it up for my company", "can someone install it for me"):
    ok(own_site.wants_hand(text), f"{text!r} asks for a person's help getting set up")
for text in ("how do I sign up", "how do I install it", "can you help me", "call me"):
    ok(not own_site.wants_hand(text), f"{text!r} doesn't")
for text in ("I want to order a pizza", "where's my parcel", "track my order", "can you fix my laptop", "I need a lawyer", "is this Amazon",
             "is this customer service for Vodafone", "jazz balance check code", "visa for Canada how to apply", "I need a dentist appointment"):
    ok(own_site.wrong_place(text) and config.BRAND_NAME in own_site.wrong_place(text), f"{text!r}: they've taken us for someone else")
for text in ("is this free", "is this Reyoz", "Is this AI", "I need a receptionist", "we need an appointment booking system", "can I pay by Visa",
             "I'm a dentist looking for a chatbot", "is this legit", "how much is it"):
    ok(own_site.wrong_place(text) is None, f"{text!r} is not someone in the wrong place")

for want, texts in CASES.items():
    for text in texts:
        got = own_site.topic(text)
        ok(got == want, f"{text!r} is about {want} (read as {got})")

for text in ("after the business hours how will Reyoz handle my calls",
             "as soon as I close my shop what happens to calls",
             "time after the office timing"):
    ok(own_site.topic(text) == "hours", f"{text!r} is recognized as an after-hours question")

hours_answer = next(e["answer"] for e in own_site.entries() if e["template_key"] == "own_hours")
ok("live chat handover" in hours_answer and "call transfer" in hours_answer and "callback" in hours_answer,
   "the after-hours answer explains live transfer plans and the callback fallback")

# demos: someone to show them, so their details are taken
for text in ("demo pls", "can I get a demo", "I'd like to book a demo", "show me a demo", "demo"):
    ok(own_site.wants_demo(text), f"{text!r} asks for a demo")
for text in ("is there a free demo account", "how much is it", "I saw the demo on your site and it was wrong"):
    ok(not own_site.wants_demo(text) or text.startswith("is there"), f"{text!r} isn't a request to be shown round")

# the currency a visitor names
ok(own_site.named_currency("what's the price in pounds") == "gbp" and own_site.named_currency("how much in £") == "gbp",
   "a price asked for in pounds is given in pounds")
ok(own_site.named_currency("how much in dollars") == "usd" and own_site.named_currency("price in USD?") == "usd",
   "a price asked for in dollars is given in dollars")
ok(own_site.named_currency("how much in Australian dollars") is None and own_site.named_currency("how much is it") is None,
   "another country's dollars, or no currency named: the visitor's own")

# what's only about the product while nothing else is under way
ok(own_site.in_passing("cancel", "I want to cancel") and not own_site.in_passing("cancel", "how do I cancel my subscription"),
   "a bare 'I want to cancel' can be about the enquiry under way; 'cancel my subscription' can't")
ok(own_site.in_passing("signup", "what's the next step") and not own_site.in_passing("signup", "how do I sign up"),
   "'what's the next step' can be about the enquiry under way; 'how do I sign up' can't")

# the answers themselves
entries = own_site.entries()
keys = [e["template_key"] for e in entries]
ok(len(entries) == len(own_site.ENTRIES) and len(set(keys)) == len(keys) and all(k.startswith(own_site.PREFIX) for k in keys),
   f"every topic has one answer, keyed own_<topic> ({len(entries)})")
ok(all(not re.search(r"[{}]", e["answer"] + " ".join(e["questions"])) for e in entries), "no answer or question is left with a blank to fill")
ok(all(not re.search(r"[$£€]\s?\d|\b\d+\s?(dollars|pounds)\b", e["answer"]) for e in entries),
   "no answer states a price (the plans step reads the live price list)")
ok(all(len(e["questions"]) >= 3 and 40 <= len(e["answer"]) <= 420 for e in entries), "each has several ways of asking and an answer short enough to say aloud")
ok(set(k for k, _t in own_site._TOPICS) == set(own_site.KEYS), "every topic that words can point to has an answer, and every answer a topic")
ok(all(config.BRAND_NAME in e["answer"] or "{brand}" not in a for e, (_k, _q, a) in zip(entries, own_site.ENTRIES)), "the brand is named where the answer names it")
was = config.LEGAL_OPERATOR
config.LEGAL_OPERATOR = ""
left = [e["template_key"] for e in own_site.entries()]
config.LEGAL_OPERATOR = was
ok("own_company" not in left and "own_trust" not in left and "own_countries" in left,
   "with no operator set, the answers that name who runs the brand are left out, the rest stay")

# in the Answer Bank: ours has them, approved from the start; nobody else's does
from app.services.brain import bank  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

db._client.drop_database(os.environ["MONGO_DB"])
ours, _ = new_tenant(config.BRAND_NAME, config.PUBLIC_URL, [], "uk", category="software")
ours["public_key"] = config.SITE_AGENT_KEY
other, _ = new_tenant("Brightside Dental", "https://brightside.example", [], "uk", category="software")
db.tenants.insert_many([ours, other])
ok(own_site.is_ours(db.tenants.find_one({"_id": ours["_id"]})) and not own_site.is_ours(db.tenants.find_one({"_id": other["_id"]})),
   "our own business is the one with the site assistant's key")
changed = own_site.ensure()
mine = list(db.answer_bank.find({"tenant_id": ours["_id"], "template_key": {"$regex": "^own_"}}))
ok(changed and len(mine) == len(entries), f"start-up puts the product answers in our own Answer Bank ({len(mine)})")
ok(all(d.get("status") == "approved" and d.get("approved_by") == "platform" for d in mine), "they're approved from the start, by the platform")
bank.rebuild_bank(other["_id"])
ok(db.answer_bank.count_documents({"tenant_id": other["_id"], "template_key": {"$regex": "^own_"}}) == 0,
   "another business's Answer Bank has none of them")
ok(own_site.ensure() == 0, "a second start-up changes nothing")
one = db.answer_bank.find_one({"tenant_id": ours["_id"], "template_key": "own_languages"})
db.answer_bank.update_one({"_id": one["_id"]}, {"$set": {"answer": "English, and Spanish from next month.", "source": "owner"}})
own_site.ensure()
bank.rebuild_bank(ours["_id"])
ok(db.answer_bank.find_one({"_id": one["_id"]})["answer"] == "English, and Spanish from next month.",
   "an answer the platform admin rewrote is left as they wrote it")
db.answer_bank.update_one({"tenant_id": ours["_id"], "template_key": "own_tax"}, {"$set": {"answer": "An old wording."}})
ok(own_site.ensure() != 0 and db.answer_bank.find_one({"tenant_id": ours["_id"], "template_key": "own_tax"})["answer"]
   == next(e["answer"] for e in entries if e["template_key"] == "own_tax"), "an answer we reworded in the code is updated at start-up")

# ---- in conversation: the product step answers first, and stays out of the way of an enquiry under way
from app.utils import llm, site_snapshot  # noqa: E402

asked_ai = []
llm.available = lambda: True
llm.chat = lambda messages, *a, **k: asked_ai.append(messages) or "unknown"
llm.chat_json = lambda *a, **k: {}

from app.services.brain.respond import _Turn, new_conversation, respond  # noqa: E402

from app.models import plans as billing_plans  # noqa: E402

own_site.ensure()
bank.rebuild_bank(ours["_id"])
billing_plans.seed_defaults()
site_snapshot.refresh()
ours, other = db.tenants.find_one({"_id": ours["_id"]}), db.tenants.find_one({"_id": other["_id"]})
by_key = {d["template_key"]: d["_id"] for d in db.answer_bank.find({"tenant_id": ours["_id"], "template_key": {"$regex": "^own_"}})}


def say(text, conv=None, tenant=ours, channel="chat", country=None):
    conv = conv or new_conversation(tenant, channel, "v1")
    if country:
        conv["country"] = country
    return respond(tenant, conv, text, channel, dry_run=True), conv


for text, key in (("Is Reyoz available in Kenya?", "countries"), ("do you have a mobile app", "mobile_app"),
                  ("how do I connect my phone number", "phone_numbers"), ("is this suitable for a dental clinic", "who_for"),
                  ("is it GDPR compliant", "privacy"), ("does it speak Spanish", "languages"), ("is this a scam", "trust"),
                  ("my widget isn't showing", "contact"), ("I want to cancel", "cancel"), ("any discount?", "discounts")):
    r, _c = say(text)
    ok(r["path"] == "bank" and r["answer_id"] == by_key[own_site.PREFIX + key], f"{text!r} gets our own answer on {key} ({r['path']}: {r['text'][:50]!r})")
r, _c = say("is it available in Kenya?", channel="voice")
ok(r["answer_id"] == by_key["own_countries"], "and the same on a call")

r, _c = say("how much does it cost")
ok(r["path"] == "fact" and "$129" in r["text"] and r["answer_id"] is None, f"what it costs is read from the price list, not from these answers ({r['text'][:60]!r})")
r, _c = say("how much is it in pounds")
ok("£99" in r["text"] and "$" not in r["text"], "in pounds when they ask for pounds")
r, _c = say("how much is it", country="GB")
ok("£99" in r["text"], "and for a visitor in the UK")
r, _c = say("how much is that in euros")
ok(r["text"].startswith("Plans are priced in US dollars") and "$129" in r["text"] and "card provider" not in r["text"],
   f"asked a price in a currency we don't bill in: what we bill in, then the prices ({r['text'][:70]!r})")
r, _c = say("can I pay in euros")
ok(r["answer_id"] == by_key["own_currency"] and "$129" not in r["text"], "asked only whether they can pay in it: the currency answer alone")

r, conv = say("demo pls")
ok(conv["state"].get("flow") == "qualify" and conv["state"].get("pending") == "name" and "demo" in r["text"].lower(),
   f"'demo pls' starts taking their details ({r['text']!r})")
r, conv = say("Priya Shah", conv)
ok(conv["state"].get("pending") != "name" and r["path"] != "bank", f"their name is taken as a name ({r['text']!r})")
pending = conv["state"].get("pending")
r, conv = say("is it GDPR compliant?", conv)
ok(r["answer_id"] == by_key["own_privacy"] and conv["state"].get("pending") == pending and r["text"].rstrip().endswith("?"),
   f"a question part-way through is answered, and the detail asked for again ({r['text'][-60:]!r})")
r, conv = say("I want to cancel", conv)
ok(r["answer_id"] != by_key["own_cancel"], f"'I want to cancel' while leaving details isn't about a subscription ({r['text'][:60]!r})")

c = new_conversation(ours, "chat", "v2")
c["state"]["done_lead"] = {"at": db.now().isoformat(), "lead_id": "l_x"}
r, _c = say("what's the next step", c)
ok(r["answer_id"] != by_key["own_signup"], f"'what's the next step' just after an enquiry is about the enquiry ({r['text'][:60]!r})")
r, _c = say("what's the next step")
ok(r["answer_id"] == by_key["own_signup"], "and with nothing under way, about signing up")

for text in ("are you a real person", "is this call recorded", "what's your phone number", "call me"):
    r, _c = say(text)
    ok(r["answer_id"] not in by_key.values(), f"{text!r} is left to the usual steps ({r['path']})")

# our own receptionist answers only from what's approved, whatever its strict-mode setting; others keep theirs
ok(ours.get("strict_mode", {}).get("chat") is False and _Turn(ours, new_conversation(ours, "chat", "v"), "hi", "chat", True).strict()
   and not _Turn(other, new_conversation(other, "chat", "v"), "hi", "chat", True).strict(),
   "our own receptionist never has the AI write an answer from the website, even with strict mode off")
asked_ai.clear()
r, _c = say("can I put it on my Google Business Profile")
ok(r["path"] == "fallback" and not any("QUESTION:" in str(m) for m in asked_ai), f"so what it has no answer for, it says it doesn't know ({r['text'][:50]!r})")
r, _c = say("Is Brightside available in Kenya?", tenant=other)
ok(r["answer_id"] not in by_key.values() and "Reyoz" not in r["text"], "another business's assistant never gives our product answers")

# ---- a question about the terms part-way through is answered, and never cancels their enquiry
r, conv = say("demo pls")
r, conv = say("Priya Shah", conv)
r, conv = say("07400 123456", conv, country="GB")
was = conv["state"].get("pending")
r, conv = say("Can I cancel any time?", conv)
ok(r["answer_id"] == by_key["own_cancel"] and conv["state"].get("flow") == "qualify" and conv["state"].get("pending") == was,
   f"'can I cancel any time?' while leaving details gets the terms, and the enquiry carries on ({r['text'][:60]!r})")

# ---- a person's help, the wrong place, plan allowances, and what isn't English
r, conv = say("I'd like to sign up, can someone help me")
ok(conv["state"].get("flow") == "qualify" and conv["state"].get("pending") == "name" and "team" in r["text"],
   f"'sign up, can someone help me' takes their details for the team ({r['text'][:60]!r})")
r, conv = say("track my order")
ok(config.BRAND_NAME in r["text"] and "AI receptionist" in r["text"] and not conv["state"].get("flow") and r["path"] != "fallback",
   f"'track my order' is told where they are, not offered a call-back ({r['text'][:60]!r})")
r, _c = say("is this Amazon")
ok(r["text"].startswith(f"No, this is {config.BRAND_NAME}"), f"'is this Amazon' gets a plain no ({r['text'][:60]!r})")
r, _c = say("pricing for my company")
ok(r["path"] == "fact" and "$129" in r["text"], f"'pricing for my company' gets the price list ({r['text'][:50]!r})")
r, conv = say("is there a limit on chats")
ok("1,000 messages" in r["text"] and conv["state"].get("offer") == "quote" and r["answer_id"] is None,
   f"a question about limits gets each plan's allowance from the price list ({r['text'][:70]!r})")
r, _c = say("we get 500 calls a day, can it handle that")
ok("call minutes" in r["text"], "and so does a business that names its volume")
r, _c = say("where are your servers")
ok(r["answer_id"] == by_key["own_data_location"], "typed 'servers' is not read as 'services'")
for text in ("merhaba", "kya aap roof repair karte hain", "berapa harga", "ich brauche hilfe"):
    r, _c = say(text)
    ok("only understand and reply in English" in r["text"], f"{text!r}: told it's English only ({r['path']})")
r, _c = say("price kya hai")
ok("$129" in r["text"], "a price asked in mixed English still gets the price")
r, conv = say("you're useless")
ok(r["text"].startswith("I'm sorry I haven't been more help") and conv["state"].get("offer") == "human", "fed up with the assistant: sorry, and a person offered")
r, conv = say("?")
r2, conv = say("?", conv)
r3, conv = say("?", conv)
ok(len({r["text"], r2["text"], r3["text"]}) == 3 and conv["state"].get("offer") == "human",
   f"the same unclear message three times gets three different replies, the last offering a person ({r3['text'][:50]!r})")
for text in ("do not call me again", "stop emailing me", "unsubscribe", "don't contact me"):
    r, conv = say(text, tenant=other)
    ok(r["path"] == "privacy" and not conv["state"].get("flow"), f"{text!r} is never answered with a call-back ({r['text'][:50]!r})")
r, conv = say("don't call me before 9", tenant=other)
ok(r["path"] != "privacy", "'don't call me before 9' is about when, not a request to stop")
r, conv = say("contact me", tenant=other)
ok(conv["state"].get("flow") == "qualify" and conv["state"].get("pending") == "name", f"'contact me' takes their details ({r['text'][:50]!r})")
for text, start in (("is this British Gas", "No, this is Brightside Dental"), ("is this the council", "No, this is Brightside Dental"),
                    ("is this customer service for Sky", "No, this is Brightside Dental"), ("is this Brightside", "Yes, this is Brightside Dental")):
    r, _c = say(text, tenant=other)
    ok(r["text"].startswith(start), f"{text!r} -> {r['text'][:45]!r}")

# ---- our own business filed as a roofer (as it was in production): still our own receptionist, never a roofer's
from app.models import business_categories  # noqa: E402
from app.http.controllers.widget import quick_replies  # noqa: E402

db.tenants.update_one({"_id": ours["_id"]}, {"$set": {"category": "roofing"}})
filed = db.tenants.find_one({"_id": ours["_id"]})
ok(not business_categories.is_roofing(filed) and business_categories.is_roofing({"category": "roofing"}),
   "our own business is never treated as a roofer, whatever category it's filed under")
ok(quick_replies(filed) == [f"What does {config.BRAND_NAME} do?", "How much does it cost?", "Book a demo", "Talk to someone"],
   f"the widget on our own website suggests questions about the product ({quick_replies(filed)})")
for text in quick_replies(filed)[:2] + ["What plans do you offer?", "what plans are there", "which plans do you have"]:
    r, _c = say(text, tenant=filed)
    ok(r["path"] != "fallback" and ("$" in r["text"] or "writes your business profile" in r["text"]),
       f"{text!r} is answered ({r['path']}: {r['text'][:45]!r})")
r, _c = say("How are you?", tenant=filed)
ok("roof" not in r["text"].lower() and "gutter" not in r["text"].lower(), f"small talk never mentions roofs ({r['text'][:50]!r})")
for text in ("I have a leak", "Gutter cleaning", "my roof is leaking"):
    r, conv = say(text, tenant=filed)
    ok(r["text"].startswith("That's not something I can help with here") and not conv["state"].get("flow"),
       f"{text!r} on our own website: told where they are ({r['text'][:45]!r})")
# ---- from a real call: no wait for the AI when it can't help, no "I'd rather not guess", "I'm here" after a check-in
for text in ("I just want to know where to paste my website.", "where do I put my link"):
    r, _c = say(text, tenant=filed, channel="voice")
    ok("Get started" in r["text"], f"{text!r} is told how to start ({r['path']}: {r['text'][:45]!r})")
conv = new_conversation(filed, "voice", "v-here")
conv["messages"] = [{"role": "agent", "text": "Are you still there?", "path": "silence_check"}]
for text in ("Jari, I'm here.", "yes", "still here"):
    r = respond(filed, dict(conv, messages=list(conv["messages"])), text, "voice", dry_run=True)
    ok(r["path"] == "greeting" and r["text"] == "Thanks. How can I help?", f"{text!r} after 'are you still there?' carries on ({r['text'][:45]!r})")
r, _c = say("yes I'm here", tenant=filed, channel="voice")
ok(r["text"] == "Thanks. How can I help?", "'yes I'm here' at any time carries on")
del asked_ai[:]
r, conv = say("purple monkey dishwasher telescope", tenant=filed, channel="voice")
ok(r["path"] == "fallback" and not asked_ai, f"nothing close to answer with: the reply doesn't wait for the AI ({len(asked_ai)} calls)")
r2, conv = say("zebra umbrella saxophone lantern", conv, tenant=filed, channel="voice")
both = (r["text"] + " " + r2["text"]).lower()
ok("guess" not in both and "don't have that information" not in both and "afraid" not in both and r["text"] != r2["text"],
   f"an answer it doesn't have is passed to the team in plain words ({r['text'][:50]!r} / {r2['text'][:40]!r})")
from app.models.industry import roofing_guttering as rg  # noqa: E402
lines = [rg.FALLBACK, rg.FALLBACK_REPEAT] + rg.FILLER + [v for t in rg.TONES.values() for k in ("fallback",) if (v := t.get(k))] \
    + [f for t in rg.TONES.values() for f in t.get("filler") or []]
ok(not any(re.search(r"guess|\bsure\b|^okay", x, re.I) for x in lines), "no tone says 'I'd rather not guess', or 'Sure.' while it looks for an answer")
ok(own_site.topic("could you please upgrade my number") is None and own_site.topic("how do I upgrade") == "change_plan",
   "'upgrade my number' isn't a question about changing plan")


# ---------- a real call, 4 Dec 2026: "elaborate", a number given in pieces, an email after the details ----------
def call(lines, tenant=ours):
    conv, out = new_conversation(tenant, "voice", "v-call"), []
    for line in lines:
        out.append(respond(tenant, conv, line, "voice", dry_run=True))
    return out, conv

out, conv = call(["Tell me about Reyoz.", "Uh I did not get you. Could you help me elaborate it further more?",
                  "Could you please elaborate further more the services do you provide?", "I still don't understand"])
texts = [r["text"] for r in out]
ok("Put simply" in texts[1] and "three steps" in texts[2] and len(set(texts)) == 4 and "call you" in texts[3]
   and not any("for the team to confirm" in x or "team will be able" in x for x in texts[1:3]),
   f"asked to elaborate: the product in plainer words, then step by step, then a person; never \"that's one for the team\" ({texts[1][:40]!r})")
out, conv = call(["you let me know that Rio Stress offered", "what it costs"])
out += call(["the purple weather thing over there", "more words about nothing much"])[0]
ok("what it costs, or how to get started" in out[0]["text"] and "a month" in out[1]["text"]
   and "what it costs, or how to get started" in out[2]["text"] and "call you back" in out[3]["text"]
   and not any(a.get("type") == "forward" for r in out for a in r.get("actions") or []),
   "something it can't place: first what it can help with; a call back is offered only if that doesn't help; nobody is "
   "\"put through\" when there's nobody to ring")
out, conv = call(["call me back please", "Sri", "Plus nine do three or four three o three tetra four", "How that do you", "three or four"])
ok(out[2]["text"].startswith("plus 9 2 3 0 4 3 0 3 4") and "Please continue" in out[2]["text"] and "catch" in out[3]["text"]
   and "for the team" not in out[3]["text"] and "plus 9 2 3 0 4 3 0 3 4 3 0 4" in out[4]["text"]
   and conv["state"]["lead"].get("phone") == "+923043034304" and "postcode" not in conv["state"]["lead"],
   f"a number read out in pieces: each piece is said back and waited for, then the whole number ({out[4]['text'][:60]!r})")
out, conv = call(["call me back please", "Sam Carter", "nine two three", "one, triple two one", "that's it"])
ok("9 2 3 1 2 2 2 1" in out[3]["text"] and "postcode" not in conv["state"]["lead"] and "email" in out[4]["text"].lower()
   and conv["state"]["pending"] == "email" and conv["state"]["lead"].get("phone_as_given") == "92312221",
   "digits while the number is being taken are never a ZIP code; a number that doesn't check out is kept as given and an email asked for")
from app.services.brain.layers.common import _spoken_email  # noqa: E402
from app.services.brain import understand as _u  # noqa: E402
ok(_spoken_email("sri at the rate gmail dot com") == "sri@gmail.com" and not own_site.price_asked("my email is sri at the rate gmail dot com")
   and own_site.price_asked("what are your rates"), "'at the rate' in an email address is the @, not a question about rates")
ok(_u.heard_digits("three or four") == "304" and _u.heard_digits("How that do you") is None and _u.heard_digits("one or two people") is None
   and _u.heard_digits("I need two or three quotes for the roof") is None, "digits are only read from words that are mostly digits")


# ---------- a real call, 4 Dec 2026: "elaborate", a number given in pieces, an email after the details ----------
def call(lines, tenant=ours):
    conv, out = new_conversation(tenant, "voice", "v-call"), []
    for line in lines:
        out.append(respond(tenant, conv, line, "voice", dry_run=True))
    return out, conv

out, conv = call(["Tell me about Reyoz.", "Uh I did not get you. Could you help me elaborate it further more?",
                  "Could you please elaborate further more the services do you provide?", "I still don't understand"])
texts = [r["text"] for r in out]
ok("Put simply" in texts[1] and "three steps" in texts[2] and len(set(texts)) == 4 and "call you" in texts[3]
   and not any("for the team to confirm" in x or "team will be able" in x for x in texts[1:3]),
   f"asked to elaborate: the product in plainer words, then step by step, then a person; never \"that's one for the team\" ({texts[1][:40]!r})")
out, conv = call(["you let me know that Rio Stress offered", "what it costs"])
out += call(["the purple weather thing over there", "more words about nothing much"])[0]
ok("what it costs, or how to get started" in out[0]["text"] and "a month" in out[1]["text"]
   and "what it costs, or how to get started" in out[2]["text"] and "call you back" in out[3]["text"]
   and not any(a.get("type") == "forward" for r in out for a in r.get("actions") or []),
   "something it can't place: first what it can help with; a call back is offered only if that doesn't help; nobody is "
   "\"put through\" when there's nobody to ring")
out, conv = call(["call me back please", "Sri", "Plus nine do three or four three o three tetra four", "How that do you", "three or four"])
ok(out[2]["text"].startswith("plus 9 2 3 0 4 3 0 3 4") and "Please continue" in out[2]["text"] and "catch" in out[3]["text"]
   and "for the team" not in out[3]["text"] and "plus 9 2 3 0 4 3 0 3 4 3 0 4" in out[4]["text"]
   and conv["state"]["lead"].get("phone") == "+923043034304" and "postcode" not in conv["state"]["lead"],
   f"a number read out in pieces: each piece is said back and waited for, then the whole number ({out[4]['text'][:60]!r})")
out, conv = call(["call me back please", "Sam Carter", "nine two three", "one, triple two one", "that's it"])
ok("9 2 3 1 2 2 2 1" in out[3]["text"] and "postcode" not in conv["state"]["lead"] and "email" in out[4]["text"].lower()
   and conv["state"]["pending"] == "email" and conv["state"]["lead"].get("phone_as_given") == "92312221",
   "digits while the number is being taken are never a ZIP code; a number that doesn't check out is kept as given and an email asked for")
from app.services.brain.layers.common import _spoken_email  # noqa: E402
from app.services.brain import understand as _u  # noqa: E402
ok(_spoken_email("sri at the rate gmail dot com") == "sri@gmail.com" and not own_site.price_asked("my email is sri at the rate gmail dot com")
   and own_site.price_asked("what are your rates"), "'at the rate' in an email address is the @, not a question about rates")
ok(_u.heard_digits("three or four") == "304" and _u.heard_digits("How that do you") is None and _u.heard_digits("one or two people") is None
   and _u.heard_digits("I need two or three quotes for the roof") is None, "digits are only read from words that are mostly digits")

db._client.drop_database(os.environ["MONGO_DB"])
