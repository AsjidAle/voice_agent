"""What our own receptionist says about the product: the assistant on our own website (config.SITE_AGENT_KEY, a
business on the platform like any other).

Its visitors are business owners deciding whether to sign up, from anywhere in the world, and they ask about the
product ("does it work for a dental clinic?", "is it available in Kenya?", "can I pay in euros?", "does it speak
Spanish?", "does it work on WhatsApp?"). A business's own website rarely answers those in so many words, and ours is
no different, so the answers are written here, each one checked against what the product does (the plans, the
regions at sign-up, the legal pages), and kept in that business's Answer Bank like any other starter answer:
approved from the start (they're the platform's own facts), there for the platform admin to edit or hide.

  ENTRIES            the answers and the ways each is asked (template keys "own_<topic>")
  entries()          the same, filled in, for bank.rebuild_bank
  topic(text)        which of them a message asks about, by its words (a country, a language, a kind of business,
                     a currency: the part that changes from one visitor to the next, which no list of example
                     questions covers)
  own_site_model.py  the small trained model that knows which of them a message is asking for, however it is put
  ensure()           at start-up: our business's bank has the current set

Nothing here states a price (app/brain/layers/pricing.py our_plans reads the live price list) and nothing claims a
certificate, a country or a channel the product doesn't have: where the honest answer is "not yet", it says so.
"""
import re

from app.utils import config

PREFIX = "own_"
# the questions the widget suggests on our own website (a business's own come from its category)
QUICK_REPLIES = ["What does {brand} do?", "How much does it cost?", "Book a demo", "Talk to someone"]


def quick_replies():
    return [q.replace("{brand}", config.BRAND_NAME or "Reyoz") for q in QUICK_REPLIES]


def is_ours(tenant):
    """Our own business on our own platform (the receptionist on the platform's website)."""
    key = config.SITE_AGENT_KEY
    return bool(key) and (tenant or {}).get("public_key") == key


def _site():
    return re.sub(r"^https?://", "", config.BRAND_URL or "").rstrip("/")


def _values():
    from app.services import questions as lead_questions
    return {"brand": config.BRAND_NAME, "site": _site(), "support": config.SUPPORT_EMAIL, "billing": config.BILLING_EMAIL,
            "hello": config.HELLO_EMAIL, "privacy": config.PRIVACY_EMAIL,
            "custom_max": str(lead_questions.MAX_CUSTOM)}


# (topic, the ways it's asked, the answer). {brand}, {site}, {support}, {billing}, {hello}, {privacy}, {operator},
# and {custom_max} (questions of their own)
# are filled from config, the plans and the lead questions; an entry whose answer needs one that's blank is left out.
ENTRIES = [
    ("what_is_it",
     ["What is {brand}?", "What does {brand} do?", "What is this exactly?", "So what is this?", "What do you guys do?", "What do you do?",
      "I saw your ad on Facebook, what is this?", "I saw your ad on Instagram, what is this about?", "What is this service?",
      "I'm looking at your website and I'm not sure what you actually do", "Is this a chatbot?", "Give me the pitch",
      "In one sentence, what do you do?", "What am I looking at?", "Explain it to me like I'm five", "What does this do?",
      "I don't understand what this is", "What's this all about?"],
     "{brand} is an AI receptionist for your website. It talks to visitors the moment they arrive, answers their questions "
     "from information you've approved, and on the Pro plan puts them through to your phone while they're still on the page. If "
     "you can't pick up, it books them in or takes their details for you to ring back."),
    ("live_connect",
     ["Can it put the customer on the phone with me right away?", "If someone clicks my ad, can it put them on the phone with me?",
      "Can you connect them live?", "Can visitors talk to my team directly from the website?", "Does it ring my phone when someone is on the site?",
      "Can I speak to the visitor while they're still on my page?", "Will it transfer hot leads to me live?", "How does the live transfer work?",
      "Can a customer call me from my website?", "Can it connect a visitor to a real person on my team?", "How fast do I get connected to the lead?",
      "Can I take over the chat myself?", "Does it put callers through to me?"],
     "Yes, that's what it's built for. On the Pro plan, a visitor who wants to talk can be put through from your website to "
     "your phone while they're still on the page. Your team can also join the chat and type to them directly. If nobody picks up, "
     "the assistant comes back, takes their details and promises a call back."),
    ("missed",
     ["What happens if I don't pick up?", "And if I don't pick up?", "What if nobody answers?", "What if my receptionist is busy?",
      "What if I'm on another job when they call?", "And if we miss the call?", "What if I can't answer?", "What if no one from my team is available?",
      "What if I'm busy?"],
     "The assistant comes straight back to the visitor, says someone will ring them, takes their name, number and what they "
     "need, and can book them into your calendar. You get the details by email straight away, so you can ring them back."),
    ("ads",
     ["I'm spending money on Meta ads and the leads never answer", "My Facebook leads never pick up when I call them back",
      "Half my Google Ads leads are dead by the time we ring", "I pay for ads but nobody fills in the form", "Does it work with Facebook ads?",
      "We run Google Ads, would this help?", "People fill in the form and then ghost me", "My leads go cold", "I get clicks but no enquiries",
      "Can I use it on my ad landing page?", "We get a lot of leads but they don't convert"],
     "That's the problem {brand} is for. Instead of a form and a call back hours later, it talks to people the moment your ad "
     "brings them to your page, finds out what they need and, on the Pro plan, puts them through to your phone while they're still "
     "interested. It works on any page you can add the line of code to. If you can't pick up, it books them in or takes their details."),
    ("customer_sees",
     ["What does the customer see?", "What will my visitors see on the site?", "What does it look like on my website?",
      "What does it look like for the customer?", "Where does it appear on my site?"],
     "They see a chat button in the corner of your website, in your colours. They can type a question and get an answer in "
     "seconds, and on the Pro plan they can press Call and talk out loud, right from the page. You're using it now: this is the "
     "same assistant."),
    ("more_leads",
     ["Can you guarantee me 20 more leads a month?", "Do you guarantee more customers?", "Do you guarantee me more patients?",
      "How many more leads will I get?", "Will it increase my sales?", "What results can I expect?", "What's the return on investment?",
      "Will I get more bookings?", "Can you promise it will work?"],
     "I can't promise a number: that depends on your ads, your prices and your area. What it does is answer every visitor "
     "straight away and connect or book the ones who want to talk, so you get more from the visitors you already have. You can set "
     "it up and test it for free before you decide."),
    ("catch",
     ["What's the catch?", "What's the downside?", "What can't it do?", "What are the limitations?", "What are the disadvantages?",
      "What is it bad at?"],
     "Here's what to know first. It works in English only. Live calls and a phone number "
     "need the Pro plan, and each plan has a monthly allowance. It doesn't reply on WhatsApp or link to CRMs yet. When it doesn't "
     "know something, it says so and passes it to your team."),
    ("worth_it",
     ["That's too expensive", "That's a lot of money", "Why would I pay that much?", "I can't afford that", "I can get a chatbot for $20",
      "It's out of my budget", "Is it worth the money?"],
     "That's fair, it has to pay for itself. The test is simple: what is one extra customer worth to you, and how many go cold "
     "because nobody spoke to them in time? If winning one or two more a month covers it, it's worth trying. Setting up and "
     "testing it on your own site is free, and there's no contract."),
    ("setup_time",
     ["How long does it take to set up?", "How quickly can I be live?", "How long until it's running on my site?", "How fast can I get started?",
      "Is it hard to set up?", "Do I need a developer?", "Is it difficult to install?"],
     "About ten minutes. Paste your website address, check the answers it writes, then add one line of code to your site, or "
     "send that line to whoever looks after your website. Setting up and testing is free."),
    ("not_showing",
     ["I added the code but the chat isn't showing", "The widget isn't on my site after I pasted the code", "It still doesn't work",
      "I pasted the code and nothing happens", "The chat button doesn't appear on my website", "I already added the code but it's not working"],
     "Let's check the usual causes. Make sure the line of code is on the live version of your page and that you've published the "
     "change, then clear your site's cache and reload. Your assistant also has to be live in your dashboard. If it still doesn't "
     "show, email {support} with your website address."),
    ("voice_quality",
     ["Does it sound like a robot on calls?", "What does the voice sound like?", "Does it sound natural?", "Can I hear what it sounds like?"],
     "It speaks in a natural voice that you choose, keeps its answers short and passes callers to a person when they ask. The "
     "best way to judge is to press Call at the top of this chat and talk to it yourself."),
    ("how_it_works",
     ["How does it work?", "How does {brand} work?", "How does the assistant work?", "Tell me more about it",
      "Can you explain how it works?"],
     "Give {brand} your website address, review the answers it drafts and add the widget to your site. The AI answers "
     "visitors’ questions and asks what they need. On Pro, you can join the chat, visitors can "
     "also call from the page, and you can forward calls from your existing number. Depending on your setup, "
     "the AI can put callers through to you, book an appointment or take a message."),
    ("who_for",
     ["Would this suit a small HVAC company?", "Can a med spa use this?", "I run a dental practice, would this work for us?", "I'm a one man plumber, is this for me?", "Does it work for law firms?",
      "Which businesses is {brand} for?", "Does it work for my type of business?", "Is it suitable for my business?",
      "What kind of businesses use {brand}?", "Can my business use this?", "Is {brand} only for roofers?", "Who is {brand} for?",
      "Would this work for a small business?", "Is it for small businesses?"],
     "{brand} is built for local service businesses of any size, such as roofers, plumbers, electricians, heating "
     "engineers, dental practices and salons, and it works for any business that answers customer questions and takes "
     "enquiries or bookings. It learns from your own website and the answers you approve, so it talks about your business."),
    ("why_use",
     ["Why would I need this?", "What are the benefits?", "Why should I use {brand}?", "Is it worth it?", "How will it help my business?"],
     "It answers every call and chat straight away, day and night, so an enquiry that would have gone to voicemail, or to "
     "the next business on the list, reaches you with the details already taken."),
    ("which_parts",
     ["Can I use just the chat?", "Can I use just the phone assistant?", "Do I have to use both chat and calls?",
      "Can I have calls without the website chat?"],
     "The Starter plan is the website chat on its own. Calls in the browser and a phone number come with the Pro "
     "plan, which you can use with or without the chat on your site."),
    ("countries",
     ["Can I use it in Pakistan?", "I have a clinic in Lahore, can I use this?", "Do you work in Canada?", "Is it available in India?", "What about a phone number for Pakistan?",
      "Is {brand} available in my country?", "Which countries do you support?", "Can I use {brand} outside the UK and US?",
      "Do you work internationally?", "Where is {brand} available?", "Can I sign up from another country?", "Is it available worldwide?"],
     "{brand} is set up for businesses in the UK and the US today: those are the regions you choose from at sign-up, with "
     "prices in pounds or dollars and UK or US phone numbers. The website chat works on any website, in English. If you're "
     "based elsewhere, I can take your details and the team will tell you what's possible."),
    ("phone_numbers",
     ["Can I get a phone number in my country?", "Which countries can I get a phone number in?", "Can I keep my existing phone number?",
      "How does the phone number work?", "How do I connect my phone number?", "Can I use my own number?", "Do I get a new phone number?",
      "Can it answer my business phone?"],
     "On the Pro plan your assistant gets its own phone number and answers calls on it. "
     "You keep your existing number and forward calls to it, for example the ones you miss."),
    ("languages",
     ["Which languages does it support?", "Does it speak Spanish?", "Can it answer in other languages?", "Is it multilingual?",
      "Does it only work in English?", "Can my customers talk to it in French?", "My customers don't speak English, will it work?"],
     "English only for now: it understands and replies in English, in chat and on calls. If a customer writes in another "
     "language, it says so politely and asks them to carry on in English."),
    ("currency",
     ["Which currencies can I pay in?", "Can I pay in euros?", "Do you bill in my local currency?", "What currency are your prices in?",
      "Is the price in dollars?", "How much is that in my currency?"],
     "Plans are priced in US dollars, or in pounds for UK businesses. We don't bill in other currencies yet; a card in "
     "another currency still works, and your card provider converts the amount."),
    ("payment_methods",
     ["How can I pay?", "Which payment methods do you accept?", "Can I pay by PayPal?", "Can I pay by bank transfer?",
      "Do you take credit cards?", "Can I pay by invoice?", "Do you accept crypto?"],
     "You pay by credit or debit card at checkout, monthly or yearly. Enterprise plans can be paid by invoice."),
    ("tax",
     ["Do your prices include VAT?", "Is tax included in the price?", "Do you charge sales tax?", "Are prices plus VAT?",
      "Do you charge GST?"],
     "Prices exclude VAT and other sales taxes. Any that apply where you are get added at checkout."),
    ("setup_fee",
     ["Is there a setup fee?", "Are there any hidden fees?", "Do you charge for installation?", "Are there any extra charges?"],
     "No. There's no setup fee: setting up and testing is free, and you pay only for your plan once you put it live. "
     "Prices exclude VAT and other sales taxes."),
    ("discounts",
     ["Do you have any discounts?", "Is there a discount?", "Do you have a promo code?", "Do you offer a student discount?",
      "Are there any special offers?"],
     "We don't offer general or first-month discounts, though yearly plans work out cheaper than paying monthly. If you "
     "have a coupon code, you can apply it when choosing a plan."),
    ("invoices",
     ["Do I get an invoice?", "Can I get a VAT invoice?", "Do you send receipts?", "Where do I find my invoices?"],
     "You get a receipt by email for every payment. For a VAT invoice or anything else about billing, email {billing}."),
    ("free_trial",
     ["Can I try it first?",
      "Is there a free trial?", "Can I try it for free?", "Is it free to try?", "Can I test it before I pay?", "Do you have a free plan?",
      "Is there a free version?"],
     "You can set up your assistant and test it on your own business for free. When you're happy, choose a plan to put it "
     "live, and you can cancel any time."),
    ("refund",
     ["Can I get a 60 day money-back guarantee?", "I want a refund",
      "Do you offer refunds?", "Is there a money-back guarantee?", "Can I get my money back?", "What is your refund policy?",
      "What if I don't like it?", "What if it doesn't work for me?", "How do I get a refund?"],
     "Every payment comes with a 14-day money-back guarantee: email {billing} within 14 days of a payment and we refund it "
     "in full."),
    ("cancel",
     ["Am I locked into a contract?",
      "How do I cancel?", "Can I cancel any time?", "Is there a cancellation fee?", "How do I cancel my subscription?",
      "What happens if I cancel?"],
     "You can cancel any time from your dashboard. There's no contract and no cancellation fee."),
    ("pause",
     ["Can I pause my plan?", "I want to pause my subscription", "Can I put my account on hold?", "Can I take a break without cancelling?"],
     "Yes. You can pause a paid plan for one, two or three months from your dashboard. You're not charged while it's "
     "paused, and your answers, leads and settings are kept."),
    ("change_plan",
     ["How do I upgrade?", "How do I downgrade?", "Can I change plan later?", "Can I switch to a different plan?",
      "What happens if I move to a bigger plan?"],
     "You can change plan at any time under Plan & billing in your dashboard. Moving up applies straight away and is "
     "charged pro rata; moving down applies from your next billing date."),
    ("signup",
     ["I want it, what do I do next?", "OK, I'm in, what's next?",
      "How do I sign up?", "How do I get started?", "How can I buy it?", "Where do I sign up?", "I want to try it on my website",
      "How do I create an account?", "What's the next step to get it?", "I'm interested, how do I start?"],
     "You can start now: choose Get started on {site}, paste your website and check the answers it writes, then add one "
     "line of code to your site. Setting up and testing is free, and you only pay when you put it live. Or I can have the "
     "team contact you."),
    ("website_builders",
     ["Will it work with my WordPress site?",
      "Does it work with WordPress?", "Does it work with Wix?", "Does it work with Shopify?", "Does it work with Webflow?",
      "Does it work with Squarespace?", "Which website builders does it work with?", "Can I add it with Google Tag Manager?"],
     "Yes. It works on WordPress, Wix, Squarespace, Shopify, Webflow and any site where you can add a script tag, "
     "including through Google Tag Manager. It's one line of code."),
    ("install",
     ["How do I install it on my website?", "Where do I find my install code?", "Where do I paste the code?",
      "How do I add the chat to my site?", "How do I remove it from my website?"],
     "Your install code is one line, on the Install page of your dashboard, with steps for WordPress, Shopify, Wix and "
     "Google Tag Manager. Paste it into your site once and the chat button appears on every page; to take it off again, "
     "remove that line."),
    ("site_speed",
     ["Does it slow down my website?", "Will it affect my page speed?", "Is the script heavy?"],
     "No. The chat loads in the background after your page, so it doesn't hold your site up."),
    ("no_website",
     ["Does it work without a website?", "I don't have a website, can I still use it?", "Do I need a website?",
      "What if I have no website?"],
     "The chat sits on your website, so it needs one. The phone assistant doesn't: on the Pro plan it answers calls "
     "on its own number, and you can write its answers yourself in the dashboard instead of having them read from your site."),
    ("channels",
     ["Does it work on WhatsApp?", "Can it answer SMS messages?", "Does it work with Facebook Messenger?",
      "Can it reply to Instagram messages?", "Which channels does it cover?", "Does it answer emails?", "Can it text customers?"],
     "It answers on your website, by chat and by voice, and on a phone number. It doesn't reply on WhatsApp, text "
     "messages, Facebook Messenger, Instagram or email yet."),
    ("integrations",
     ["Does it work with Dentrix?", "Does it work with ServiceTitan?", "Does it connect to my practice management software?", "Does it work with my booking software?", "Does it work with Jobber?",
      "Does it integrate with my CRM?", "Do you integrate with HubSpot?", "Does it work with Salesforce?", "Is there a Zapier integration?",
      "Do you have an API?", "Do you have webhooks?", "Which integrations do you have?", "Can it send leads to my CRM?"],
     "Not directly yet. Leads reach you by email and in your dashboard, where you can export them as a CSV file, and "
     "bookings sync with Google Calendar. There's no link to CRMs, Zapier or an API at the moment."),
    ("calendars",
     ["Which calendars does it work with?", "Does it work with Google Calendar?", "Does it work with Outlook calendar?",
      "Does it sync with my calendar?", "Does it work with Calendly?", "Can it book into my Apple calendar?"],
     "It books straight into Google Calendar and only offers times you're free. Outlook and Apple calendars connect by "
     "their calendar address, so it can see when you're busy, and you can subscribe to a feed of your bookings. Calendly "
     "isn't supported."),
    ("notifications",
     ["How do I get notified about new leads?", "Can I get notified on my phone?", "Do you send text alerts?",
      "How will I know when someone enquires?", "Where do I see my leads?", "Do I get an email for each lead?"],
     "You get an email for every new lead, call message and hand-over request, and they're all in your dashboard. Text "
     "message alerts aren't available yet."),
    ("mobile_app",
     ["Do you have a mobile app?", "Is there an app for my phone?", "Can I use the dashboard on my phone?",
      "Is there an iPhone or Android app?", "Does the chat work on mobile phones?"],
     "There's no app to install. The chat and your dashboard both work in a phone's browser, and new leads reach you by "
     "email."),
    ("calls_at_once",
     ["What happens if two people call at the same time?", "How many calls can it take at once?",
      "Can it handle several chats at the same time?", "Do callers have to wait in a queue?", "What if the line is busy?"],
     "It answers chats side by side, so nobody waits in a queue. On the phone it takes up to three calls at once as "
     "standard, and a caller who can't get through can leave a voicemail."),
    ("outbound",
     ["Can it make outbound calls?", "Can it call my leads?", "Does it do cold calling?", "Can it call customers back?",
      "Can it make sales calls?"],
     "No. It answers incoming calls and chats; it doesn't make sales or follow-up calls. The only call it places is when "
     "a website visitor asks to be rung straight away: it connects them with your team."),
    ("recording",
     ["Does it record calls?", "Are calls recorded?", "Can I listen to the calls?", "Do I get a transcript of each call?",
      "Can I read the conversations?"],
     "Yes. Calls are recorded, and phone callers hear a short notice first. Every chat and call is in your dashboard with "
     "its transcript, and calls can be played back."),
    ("customise",
     ["Can I change its voice?", "Can I give it a name?", "Can I choose the tone it uses?", "Can it match my brand?",
      "Can I customise how it looks?", "Can it greet callers with my business name?", "Can it follow my tone of voice?"],
     "Yes. You choose its name, its voice and its tone, and the chat carries your colours, logo and business name. It "
     "introduces itself as your business's assistant."),
    ("hours",
     ["Does it work out of hours?", "Is it available 24/7?", "Can I set my business hours?", "What happens when we're closed?",
      "Does it answer at night and at weekends?"],
     "It answers calls and chats 24/7, including after you close. You set your office hours in the dashboard; outside those "
     "hours it answers from your approved information and takes the caller's message or enquiry. On plans with live chat "
     "handover or call transfer, it can put the caller through to your team; otherwise it sends their details for a callback."),
    ("accuracy",
     ["How do I know the AI won't lie to my customers?", "Does it ever make stuff up?", "What if it says something wrong?",
      "What if it gives a wrong answer?", "Does it make things up?", "Can I trust what it says?", "What if it gives the wrong price?",
      "How accurate is it?", "Does it hallucinate?"],
     "It's built not to guess. Prices, guarantees and promises only come from answers you've approved, and when it doesn't "
     "know, it says so and offers a call back from your team. Every conversation is in your dashboard for you to check."),
    ("own_prices",
     ["Can it tell them our fees?", "Will it tell people what we charge?",
      "Can it quote my prices?", "Can it tell customers my prices?", "Will it give price estimates?", "Can it give quotes to customers?"],
     "Yes. It gives the prices and price ranges you've approved, and never makes one up. For anything else it takes the "
     "details so your team can quote."),
    ("takes_payments",
     ["Can it take payments?", "Can it take card details over the phone?", "Can it take a deposit?", "Can it take orders?"],
     "No. It doesn't take payments, card details or orders. It answers questions, takes enquiries and books appointments, "
     "and hands anything else to your team."),
    ("lead_questions",
     ["Can it ask my own questions?", "Can it qualify leads?", "Can I choose what it asks customers?", "Can I set my own script?"],
     "Yes. It takes a name, a number and what the enquiry is about, and you choose what else it asks, including up to "
     "{custom_max} questions of your own."),
    ("training",
     ["How does it learn about my business?", "How do I train it?", "How do I add my own questions and answers?",
      "Can I edit its answers?", "What if my prices change?", "How do I update what it says?", "How do I add my FAQ?"],
     "It reads your website and writes a business profile and starter answers, and you approve, edit or hide each one in "
     "your dashboard. You can add your own questions and answers at any time, and anything it couldn't answer is listed "
     "for you to fill in."),
    ("team",
     ["Can I add team members?", "Can my staff use it too?", "How do I invite a colleague?", "Can more than one person log in?",
      "How many users can I have?"],
     "Team members are part of the Pro plan and above. The account owner invites people from Team in the dashboard and "
     "chooses what each of them can do."),
    ("privacy",
     ["What do you do with the chat data?", "Is patient data safe?",
      "Is it GDPR compliant?", "How do you handle data protection?", "Is my customers' data safe?", "What do you do with our data?",
      "Do you sell our data?", "Is it CCPA compliant?", "Can I delete my data?", "Do you have a privacy policy?"],
     "Only your team sees your customers' conversations. The AI runs on our own servers, so they aren't sent to outside AI "
     "companies, and you can ask us to delete your data at any time. Our privacy policy at {site}/legal/privacy explains "
     "how data is handled and people's rights under UK GDPR, EU GDPR and US state privacy laws."),
    ("hipaa",
     ["Is it HIPAA compliant?", "Can it handle patient health information?", "Do you sign a BAA?", "Is it suitable for medical records?"],
     "No: {brand} doesn't offer HIPAA compliance or a business associate agreement, so it shouldn't be used to collect or "
     "discuss patient health information. Clinics use it for practical questions like opening hours, prices and booking "
     "requests."),
    ("certifications",
     ["Are you SOC 2 certified?", "Do you have ISO 27001?", "Are you PCI compliant?", "What security certifications do you have?",
      "Have you had a penetration test?"],
     "We don't hold SOC 2 or ISO 27001 certification. Card payments are handled by our payment provider, so we never see "
     "or store full card numbers, and data is encrypted in transit."),
    ("security",
     ["Is it secure?", "Do you encrypt data?", "Is the chat encrypted?", "How do you keep our data secure?"],
     "Data is encrypted in transit, only your team sees your customers' conversations, and card payments are handled by "
     "our payment provider, so we never see or store full card numbers. We don't hold SOC 2 or ISO 27001 certification."),
    ("data_location",
     ["Where is my data stored?", "Is data stored in the EU?", "Is data stored in the UK?", "Where are your servers?",
      "Do you transfer data outside the UK?", "Is the data kept in the US?"],
     "Our privacy policy at {site}/legal/privacy sets out where data is processed and the safeguards used when it moves "
     "between countries. For anything specific to your business, I can have the team get back to you."),
    ("close_account",
     ["How do I delete my account?", "How do I close my account?", "Can you delete my account and all my data?"],
     "Cancelling stops your plan but keeps your data. To close the account and delete everything, the account owner "
     "emails {privacy} from their login email and asks us to close it."),
    ("company",
     ["Who owns your company?", "Who is behind this?", "Are you based in the US?",
      "Where is {brand} based?", "Are you a UK company?", "Are you a US company?",
      "Is {brand} a registered company?"],
     "I don't have the company's details to give you here, but the {brand} team can answer that: email {hello}."),
    ("trust",
     ["Is this a scam?", "Are you legit?", "Is {brand} a real company?", "Can I trust {brand}?", "How do I know this is genuine?"],
     "Yes, {brand} is genuine; you can set up and test your assistant for free before you pay "
     "anything, every payment has a 14-day money-back guarantee, and you can reach the team at {hello}."),
    ("contact",
     ["How do I contact support?", "What's your support email?", "How do I reach the {brand} team?", "Who do I contact about billing?",
      "I need help with my account"],
     "For help with your account, email {support}; for billing, {billing}. Or I can take your details and have the team "
     "get back to you."),
    ("login_help",
     ["I can't log in", "I forgot my password", "How do I reset my password?", "I can't get into my dashboard"],
     "On the login page, choose “Forgot your password?” to reset it by email. If that doesn't work, email {support}."),
    ("referral",
     ["Do you have a referral programme?", "Do I get anything for referring another business?", "Is there an affiliate programme?",
      "Can I refer a friend?"],
     "Yes. Every business gets a referral link, under Refer a business in the dashboard. A business that signs up with it "
     "gets a discount, and you get a reward once they're a paying customer; the current terms are shown there."),
    ("resellers",
     ["I run a marketing agency, can I use this for my clients?",
      "Do you have a reseller programme?", "Can I white label it?", "Do you have agency pricing?", "Can I resell {brand} to my clients?",
      "Do you offer a partner programme?", "Can I manage several clients' accounts?"],
     "There's no reseller or white-label programme at the moment. Each business has its own account and plan; if you look "
     "after several, I can take your details and have the team contact you."),
    ("multi_site",
     ["I have several locations", "Can it handle multiple locations?", "Do you have an enterprise plan?", "Do you offer custom plans?",
      "Is there a discount for several branches?", "We're a franchise, how does that work?"],
     "Starter and Pro each cover one website. For more branches or brands there's the Enterprise plan, priced "
     "around your branches and volume: I can take your details and have the team contact you."),
    ("honest_ai",
     ["Does it pretend to be human?", "Does it tell people it's an AI?", "Will my customers know it's a bot?",
      "Does it say it's a robot?"],
     "It never pretends to be a person. It introduces itself as your virtual assistant, and says plainly that it's an AI "
     "if anyone asks."),
    ("doubts",
     ["Nobody wants to talk to a robot",
      "My customers don't like talking to bots", "I don't trust AI", "Will it annoy my customers?", "People prefer a real person",
      "It sounds too good to be true"],
     "That's a fair worry. It says plainly that it's an AI, answers only from what you've approved, and hands over to your "
     "team whenever a customer asks for a person. You can try it on your own business for free before you decide."),
    ("replace_staff",
     ["Will I still need front desk staff?",
      "Will it replace my staff?", "Do I still need a receptionist?", "Will it take my receptionist's job?"],
     "It's there for the calls and chats your team can't get to: out of hours, when the line's busy, or when everyone's "
     "on a job. Anything that needs a person is handed to your team."),
    ("compare_service",
     ["Why not just hire someone?", "Isn't it cheaper to hire a receptionist?", "We already have a receptionist",
      "How is it different from a call answering service?", "I already use an answering service", "Why not just use voicemail?",
      "How is it better than a human receptionist?", "How does it compare to a virtual receptionist?"],
     "An answering service puts people on your phones, working from a script. {brand} is an AI receptionist: it answers "
     "every call and chat at once, 24/7, from answers you've approved, for a fixed monthly price, and hands over to your "
     "team when someone needs a person."),
    ("compare_chat",
     ["Is it better than Podium?", "Why should I pick you over GoHighLevel?", "How are you different from Intercom?", "Why are you better than the competition?",
      "How is it different from other chatbots?", "Why not just use ChatGPT?", "How do you compare to live chat tools?",
      "What makes {brand} different?", "I already have a chatbot on my site"],
     "I can't speak for other tools, but here's what {brand} is: a ready-made receptionist for a local business. It learns "
     "from your website, answers by chat and by phone from answers you've approved, takes enquiries and bookings, and "
     "hands over to your team when someone needs a person."),
    ("build_sites",
     ["Do you build websites?", "Can you make me a website?", "Do you make apps?", "Do you do web design or SEO?"],
     "No. {brand} doesn't build websites or apps. It adds an AI receptionist to the website you already have, and answers "
     "your phone on the Pro plan."),
    ("own_app",
     ["Does it work in my mobile app?", "Can I put the chat inside my own app?", "Is there an SDK for mobile apps?"],
     "No. The chat is made for websites: it works in any browser, on phones as well, but it can't be built into a "
     "mobile app."),
    ("difficult",
     ["Can it handle angry customers?", "What if someone is rude to it?", "What if someone abuses it?",
      "How does it deal with prank calls or spam?"],
     "It stays polite whatever is said. A complaint is taken down and passed to your team, anyone who asks for a person "
     "is handed over, and there's a limit on how many messages one visitor can send, which stops misuse."),
    ("proof",
     ["Who else uses it?", "Do you have any testimonials or reviews?", "Can you show me proof it works?",
      "Do you have case studies?"],
     "You're talking to it now: this assistant is {brand}, working on our own website. The best test is your own business: "
     "you can set it up and try it for free before you pay anything, and every payment has a 14-day money-back guarantee."),
    ("uptime",
     ["What's your uptime?", "Do you have an SLA?", "Is there a status page?", "What happens if your service goes down?"],
     "We work to keep {brand} running and secure, but we don't promise a set uptime or offer an SLA, and there's no public "
     "status page yet. If your business needs one, I can take your details and have the team contact you."),
    ("cookies",
     ["Does it use cookies?", "Do I need a cookie banner for it?", "Does the chat track my visitors?"],
     "It doesn't use advertising or tracking cookies, so no cookie banner is needed for {brand} itself. The chat keeps a "
     "random visitor ID in the browser to stop misuse and, if you turn on chat memory, the conversation for a few hours. "
     "Our Cookie Policy at {site}/legal/cookies lists everything."),
    ("sign_in",
     ["Do you support single sign-on (SSO)?", "Do you have two-factor authentication?", "How do my team sign in?"],
     "You sign in with your email address and a password. Single sign-on and two-step login aren't available for "
     "business accounts yet."),
    ("returning",
     ["Does it remember returning customers?", "Will it remember a visitor who comes back?",
      "Is the chat kept if someone reloads the page?"],
     "With chat memory, part of the Enterprise plan, a visitor who reloads the page or comes back within a few hours "
     "carries on the same conversation. It doesn't keep a profile of each customer beyond that; every conversation and "
     "lead is in your dashboard."),
    ("reports",
     ["Is there an analytics dashboard?", "Can it send me a daily report?", "Can I export conversations?",
      "What reports do I get?"],
     "Your dashboard's overview shows conversations, leads captured, calls answered and how much the AI answered, for the "
     "dates you pick, and you can export your leads as a CSV file. Conversations stay in your dashboard with their "
     "transcripts. There's no scheduled report by email; you get an email for each new lead."),
    ("turn_off",
     ["How do I turn the chat off?", "Can I switch the assistant off for a while?", "How do I disable the widget?"],
     "To take the chat off your site, remove the install line from your website. If you'd rather stop paying for a while, "
     "you can pause your plan for up to three months from your dashboard."),
    ("call_routing",
     ["Can it route calls to different staff?", "Can it transfer a call to my team?", "Who gets the call when it's urgent?"],
     "Yes. Under Call forwarding you choose who gets which calls and when: emergencies can go straight to an on-call phone, "
     "and other calls to your office or sales number in office hours. If nobody picks up, it takes a message. There's no "
     "menu of departments or extensions."),
    ("children",
     ["Do you collect children's data?", "Is it aimed at children?", "Is it suitable for under-16s?"],
     "{brand} is for businesses and isn't aimed at children under 16; we don't knowingly collect their data."),
]
KEYS = [k for k, _q, _a in ENTRIES]


def entries():
    """-> [{"template_key", "intent", "questions", "answer", "ours": True}] with the placeholders filled; an entry that
    needs a value we don't have (no operator set) is left out."""
    vals, out = _values(), []
    for key, questions, answer in ENTRIES:
        need = set(re.findall(r"\{([a-z_]+)\}", answer + " ".join(questions)))
        if any(not vals.get(n) for n in need):
            continue
        fill = lambda s: re.sub(r"\{([a-z_]+)\}", lambda m: vals[m.group(1)], s)   # noqa: E731
        out.append({"template_key": PREFIX + key, "intent": None, "questions": [fill(q) for q in questions],
                    "answer": fill(answer), "ours": True})
    return out


# ---------- which topic a message is about, by its words ----------

_COUNTRIES = (
    "afghanistan|albania|algeria|argentina|armenia|australia|austria|azerbaijan|bahrain|bangladesh|belarus|belgium|bolivia|"
    "bosnia|botswana|brazil|bulgaria|cambodia|cameroon|canada|chile|china|colombia|costa rica|croatia|cyprus|czechia|"
    "czech republic|denmark|dominican republic|ecuador|egypt|england|estonia|ethiopia|fiji|finland|france|georgia|germany|ghana|"
    "greece|guatemala|hong kong|hungary|iceland|india|indonesia|iran|iraq|ireland|israel|italy|jamaica|japan|jordan|kazakhstan|"
    "kenya|korea|kuwait|latvia|lebanon|libya|lithuania|luxembourg|malaysia|maldives|malta|mauritius|mexico|moldova|mongolia|"
    "morocco|mozambique|myanmar|namibia|nepal|netherlands|holland|new zealand|nigeria|northern ireland|norway|oman|pakistan|"
    "palestine|panama|paraguay|peru|philippines|poland|portugal|puerto rico|qatar|romania|russia|rwanda|saudi arabia|saudi|"
    "scotland|senegal|serbia|singapore|slovakia|slovenia|south africa|spain|sri lanka|sudan|sweden|switzerland|syria|taiwan|"
    "tanzania|thailand|trinidad|tunisia|turkey|t[uü]rkiye|uganda|ukraine|united arab emirates|uae|emirates|dubai|abu dhabi|"
    "united kingdom|uk|u\\.k\\.|britain|great britain|united states|usa|u\\.s\\.a?\\.?|us|america|the states|uruguay|uzbekistan|"
    "venezuela|vietnam|wales|yemen|zambia|zimbabwe|europe|the eu|eu|asia|africa|middle east|gulf|latin america|south america|"
    "north america|caribbean|oceania|scandinavia")
_ELSEWHERE = (r"(my|our|other|another|any|which|what|every|different|all|more) countr(y|ies)|abroad|overseas|international(ly)?|"
              r"worldwide|globally|global|outside (of )?(the )?(uk|us|usa|u\.s\.|united states|united kingdom|america|britain)|"
              r"anywhere (else|in the world)|everywhere|other regions|my region")
_PLACE = re.compile(rf"\b(in|from|for|to|across|within|inside|throughout)\s+(the\s+)?({_COUNTRIES})\b|\b({_ELSEWHERE})\b|"
                    rf"\b(i'?m|i am|we'?re|we are|based|located|living|live|operate|operating)\s+(in|from|out of)\s+\w", re.I)
_PLACE_ASK = re.compile(r"\b(available|availability|work|works|working|use|using|used|sign ?up|signup|register|operate|operates|"
                        r"support|supports|supported|offer|offered|serve|serves|cover|covers|covered|sell|launch\w*|get|have|"
                        r"customers|clients|users|business(es)?|companies|service|only|just|allowed|able|open|ship)\b", re.I)
_PHONE_WORD = re.compile(r"\b(phone|telephone|mobile|landline|toll[- ]?free|local) (number|line)s?\b|\bnumbers?\b|"
                         r"\b(phone|calling|call|voice) (agent|assistant|bot|answering)\b|\b(answer|take|handle)s? (my |our |the )?(phone )?calls\b",
                         re.I)

_LANGS = ("spanish|french|german|italian|portuguese|polish|romanian|urdu|hindi|punjabi|bengali|bangla|gujarati|tamil|telugu|"
          "marathi|malayalam|kannada|sinhala|nepali|pashto|arabic|farsi|persian|turkish|kurdish|russian|ukrainian|chinese|"
          "mandarin|cantonese|japanese|korean|vietnamese|thai|tagalog|filipino|dutch|greek|swedish|norwegian|danish|finnish|"
          "czech|slovak|hungarian|bulgarian|lithuanian|latvian|albanian|somali|swahili|amharic|hebrew|welsh|irish|gaelic|"
          "malay|indonesian|bahasa|afrikaans|zulu|yoruba|hausa|igbo|catalan|croatian|serbian")
_LANGUAGE = re.compile(rf"\b({_LANGS})\b(?!\s+(roast|restaurant|food|market|customers? only|company|business|firm|clients?|won|dong|lira|"
                       r"reals?|pesos?|rupees?))|"
                       r"\bmulti-?lingual\b|\bbilingual\b|\b(other|another|different|multiple|several|more|many|which|what|any|foreign|"
                       r"local|native|two|both) languages?\b|\blanguages?\b.{0,25}\b(support\w*|speak\w*|available|offer\w*|work\w*|"
                       r"handle\w*|understand\w*)\b|\b(support\w*|speak\w*|understand\w*|handle\w*)\b.{0,25}\blanguages?\b|"
                       r"\b(don'?t|do not|doesn'?t|can'?t|cannot) speak (much |any |good )?english\b|\b(only|just)\b.{0,15}\benglish\b|"
                       r"\benglish only\b|\bnon[- ]english\b|\b(other than|besides|apart from|as well as) english\b", re.I)

# money: codes that are also everyday words ("try", "real", "php", "won") only count spelled out
_SUPPORTED_MONEY = r"(pounds?|gbp|sterling|quid|(us |american )?dollars?|usd|bucks)"
_OTHER_MONEY = (r"(euros?|eur|rupees?|inr|pkr|lkr|npr|naira|ngn|rand|zar|yen|jpy|yuan|rmb|cny|riyals?|sar|qar|dirhams?|aed|dinars?|kwd|bhd|"
                r"pesos?|mxn|reais|brl|aud|cad|nzd|sgd|hkd|chf|francs?|kroner?|krona|sek|nok|dkk|zloty|pln|lira|"
                r"shillings?|kes|ugx|tzs|cedis?|ghs|taka|bdt|baht|thb|ringgit|myr|rupiah|idr|krw|vnd|shekels?|ils|"
                r"(australian|canadian|new zealand|singapore|hong kong) dollars?|brazilian reals?|korean won|vietnamese dong|"
                r"bitcoin|btc|crypto\w*|ethereum|usdt)")
_CURRENCY = re.compile(rf"\b(in|to|into|using|with|by|accept|take)\s+{_OTHER_MONEY}\b|\bcurrenc(y|ies)\b|[€₹₨₦¥₺₱]|"
                       rf"\b(pay|paying|bill|billed|charge|charged|invoice|invoiced)\b.{{0,15}}\bin\s+({_OTHER_MONEY}|{_SUPPORTED_MONEY})\b", re.I)
_CRYPTO = re.compile(r"\b(bitcoin|btc|crypto\w*|ethereum|usdt)\b", re.I)
_PAY_METHOD = (r"(paypal|paytm|sepa|purchase orders?|bank transfers?|wire transfers?|wire|ach|bacs|direct debit|standing order|invoices?|"
               r"cheques?|by check|a check|"
               r"checks|apple pay|google pay|(credit|debit) cards?|cards?|amex|american express|visa|mastercard|stripe|m-?pesa|upi|"
               r"easypaisa|jazzcash|payoneer|transferwise|wise|cash|bitcoin|btc|crypto\w*|ethereum|usdt)")
_PAY_HOW = re.compile(
    rf"\b(pay|paying|payment|payments|billed|bill (me|us)|charge (me|us))\b.{{0,30}}\b{_PAY_METHOD}\b|"
    rf"\b(you|u|reyoz|y'?all)( guys)? (take|accept|support|allow)s?\b.{{0,20}}\b{_PAY_METHOD}\b|"
    r"\b(paypal|bank transfers?|wire transfers?|direct debit|apple pay|google pay|amex|american express|crypto\w*|bitcoin|cards?)\b.{0,15}"
    r"\b(payments?|accepted|an option)\b|\bpayment (methods?|options?|types?)\b|\bways? (to|of) pay\w*\b|"
    r"\bhow (do|can|would|could|should) (i|we) pay\b|\bhow (to|do you take) pay(ment)?\b|"
    r"^\W*(paypal|bank transfer|crypto|bitcoin|direct debit|apple pay|google pay|amex)\W*$", re.I)
# "can it take card payments from my customers?" asks what the assistant does, not how they pay us
_TAKES_PAYMENTS = re.compile(r"\b(it|assistant|bot|agent|ai|receptionist)\b.{0,15}\b(take|accept|collect|process|handle)s?\b.{0,15}"
                             r"\b(payments?|deposits?|card details|cards?)\b|\bfrom (my|our|the) (customers?|clients?|callers?)\b|"
                             r"\b(integrat\w*|connect\w*|sync\w*|plug-?in)\b", re.I)
_TAX = re.compile(r"\b(vat|gst|sales tax|tax(es)?)\b(?!\s+(invoice|number|receipt|id|registration|returns?|accountants?|advis[eo]rs?|firm|"
                  r"office|season|questions?|queries|advice))", re.I)
_SETUP_FEE = re.compile(r"\b(set-?up|setup|installation|install|onboarding|joining|sign-?up|hidden|extra|additional|other|any other) "
                        r"(fee|fees|cost|costs|charge|charges)\b|\b(fee|charge|cost)s? (on top|to (set ?up|install|start|join))\b|"
                        r"\bcharge\w*\b.{0,15}\b(for|to) (install\w*|set ?up|setting (it )?up|onboarding)\b", re.I)
_DISCOUNTS = re.compile(r"\bdiscount\w*|\bpromo(tion|tional)?s?( codes?)?\b|\bcoupons?\b|\bvoucher\w*|\bspecial offers?\b|"
                        r"\bany (offers?|deals?)\b|\bblack friday\b", re.I)
_INVOICES = re.compile(r"\b(vat |tax )?(invoices?|receipts?)\b", re.I)
_INVOICE_ASK = re.compile(r"\b(get|have|send|sent|issue|issued|provide|download|find|see|need|give|do you|can i|will i|where)\b", re.I)
_TAX_ASK = re.compile(r"\b(includ\w*|inclusive|exclud\w*|exclusive|charge[ds]?|add(ed)?|on top|extra|price[ds]?|prices|pricing|pay)\b|"
                      r"(\b(with|without|before|after|plus|inc|ex)\b\.?|\+) ?(vat|gst|tax)\b", re.I)

_IT = r"(it|this|that|reyoz|the (assistant|bot|ai|agent|receptionist|widget|chat ?bot|chat|system|software|app|service|product|tool))"
_CHANNEL = r"(whats ?app|sms|text messages?|texts|imessage|messenger|facebook|instagram|insta|telegram|tiktok|e-?mails?|viber|wechat|line app)"
_CHANNELS = re.compile(rf"^\W*(facebook messenger|messenger|instagram|telegram|sms|imessage|viber|wechat)\W*$|\b{_IT}\b.{{0,40}}\b{_CHANNEL}\b|\b{_CHANNEL}\b.{{0,20}}\b(integrat\w*|support\w*|bot|channel|version|too|as well|"
                       rf"also)\b|\b(work|works|answer|answers|reply|replies|respond|responds|integrat\w*|connect\w*|available|use[ds]?)\b"
                       rf".{{0,20}}\b(on|with|to|via|through|over|in)\s+(my |our |a |the )?{_CHANNEL}\b|\bwhich channels\b|"
                       rf"\b(text|sms|message|email)s? (the |my |our )?(customers?|clients?|callers?|leads?|them|people)\b", re.I)
_NOTIFY = re.compile(r"\bnotif\w+|\b(text|sms|e-?mail|phone|push|lead|instant|whats ?app|message) alerts?\b|"
                     r"\balerts? (when|for|about|if|on my|to my)\b|\bget alerted\b|\bhow (will|do|would|can) (i|we) (know|find out|hear|get told|be told)\b.{0,40}"
                     r"\b(leads?|enquir\w+|inquir\w+|messages?|calls?|called|someone|somebody|customers?|bookings?|booked)\b|"
                     r"\bwhere do (i|we) (see|find|get) (my |our |the )?(leads|enquiries|inquiries|messages|bookings)\b|"
                     r"\b(leads?|enquir\w+|inquir\w+|messages?)\b.{0,25}\b(sent|go|goes|emailed|texted|delivered|forwarded|come|arrive)\b.{0,10}"
                     r"\b(to (me|us|my|our)|through)\b|\b(text|sms|email|e-mail|whats ?app) (me|us)\b.{0,30}\b(leads?|when|each|every|new)\b|"
                     r"\bhow do (i|we) (get|receive) (the |my |our )?(leads|enquiries|inquiries|messages)\b|"
                     r"\bhow (do|will|would) (the |my |our )?(leads|enquiries|inquiries|messages|bookings) (reach|get to|come to|arrive)\b|"
                     r"\b(summary|summaries|recap|report)\b.{0,25}\b(each|every|the|a) (call|chat|conversation|day|week)\b", re.I)
_INTEGRATIONS = re.compile(r"\b(hub ?spot|salesforce|zoho|pipedrive|zapier|make\.com|slack|microsoft teams|jobber|service ?titan|"
                           r"housecall( pro)?|go ?high ?level|ghl|monday\.com|notion|airtable|google sheets|mailchimp|quickbooks|xero|"
                           r"crm|crms|api|apis|webhooks?|integrat\w+|plug-?ins?|connect(s|ed)? (to|with) (my|our|other))\b", re.I)
_CALENDARS = re.compile(r"\b(calendly|google calendar|outlook|office 365|microsoft 365|apple calendar|icloud|ical|cal\.com|acuity)\b|"
                        r"\b(my|our|which|what) (calendar|diary)s?\b|\bcalendar (sync|integration)\b|\bsync\w*\b.{0,20}\bcalendar\b", re.I)
_BUILDERS = re.compile(r"\b(word ?press|wix|squarespace|shopify|webflow|go ?daddy|weebly|framer|ghost|joomla|drupal|magento|"
                       r"woo ?commerce|big ?commerce|google tag manager|gtm|html|react|next\.?js|vue|angular|php|"
                       r"(custom|own|hand)[- ]?(built|coded|made)? ?(web)?site|website builders?|page builders?|elementor|divi|"
                       r"clickfunnels|carrd|duda|hubspot cms)\b", re.I)
_SITE_SPEED = re.compile(r"\bslow\w*\b.{0,25}\b(site|website|page|pages|loading|load)\b|\b(page|site|website|loading|load) ?(speed|time|times)\b|"
                         r"\b(heavy|lightweight|bloat\w*)\b|\bcore web vitals\b|\b(affect|hurt|impact)\b.{0,20}\b(seo|performance|speed)\b", re.I)
_INSTALL = re.compile(r"\b(install|embed|add|put|set ?up)\b.{0,25}\b(on|to|in|into) (my|our|the|a) (web ?)?(site|page|pages)\b|"
                      r"\bhow (do|can|would|could|to)\b.{0,8}\b(i |we |you )?(install|embed|add|remove|uninstall)\b.{0,12}"
                      r"\b(it|this|the (widget|chat|chat ?bot|script|code|bot|assistant|button))\b|"
                      r"\b(embed|install\w*|widget|set-?up) (code|snippet|script|instructions|guide|steps)\b|"
                      r"\b(script|code|snippet)\b.{0,30}\b(go|goes|paste|put|add|install)\b|\bwhere do (i|we) (paste|put|add) (the |it|this)|"
                      r"\bwhere\b.{0,20}\b(find|get|is|'?s)\b.{0,20}\b(code|script|snippet)\b|"
                      r"\b(remove|uninstall|take off|get rid of)\b.{0,15}\b(the )?(widget|chat|script|code)\b|\b(one|single) line of code\b", re.I)
_NO_WEBSITE = re.compile(r"\b(without|no|don'?t have|do not have|haven'?t got|have no|need|needs|require[ds]?|got no)\s+(a |an |any |my own |our own )?"
                         r"(web ?site|site|web ?page)\b(?!\s+(built|made|designed|developed|design|developer|builder|done|for my))|"
                         r"\b(web ?site)\b.{0,15}\b(required|needed|necessary|a must)\b|"
                         r"\b(only|just) (have|got|use) (a |an )?(facebook|fb|instagram|insta|tiktok|google business)\b", re.I)
_MOBILE_APP = re.compile(r"\b(mobile|phone|iphone|android|ios|ipad|tablet) (apps?|application)\b|\bapps?\b.{0,20}\b(phone|iphone|android|"
                         r"mobile|ios|download|install|store)\b|\b(app|play) store\b|\b(dashboard|it|chat|widget)\b.{0,25}\bon (my |a |the |their )?"
                         r"(phones?|mobiles?|iphones?|android|tablets?|ipads?|smartphones?)\b|"
                         r"\bmobile[- ]?(friendly|responsive|optimi[sz]ed|version)\b|\b(is there|do you have|got) an app\b", re.I)
_IN_THEIR_APP = re.compile(r"\b(in|inside|into|within|to) (my|our) (own )?(mobile |ios |android |iphone |native )?app\b", re.I)
_AT_ONCE = re.compile(r"\b(two|2|three|several|multiple|many|lots of|more than one|different) (people|persons|callers|customers|clients|calls|"
                      r"chats|visitors|conversations)\b.{0,40}\b(same time|at once|simultaneous\w*|together|at a time)\b|"
                      r"\bhow many\b.{0,25}\b(calls|chats|conversations|callers|customers|people)\b.{0,30}\b(at once|same time|simultaneous\w*|"
                      r"at a time|handle|take|answer|manage)\b|\b(lines?|phone) (is|are|was) (busy|engaged)\b|\b(in a |the )?queue\b|"
                      r"\bconcurrent\w*\b|\b(calls|chats) at (once|the same time)\b|\bon hold\b", re.I)
_OUTBOUND = re.compile(rf"\b(outbound|outgoing|cold)[- ]?call\w*\b|\bmake (sales |outbound |outgoing |follow[- ]?up |marketing )?calls\b|"
                       rf"\b(can|could|will|would|does|do)\s+{_IT}\b.{{0,20}}\b(call|ring|phone|dial)s?\b.{{0,6}}\b(my |our |the )?(leads|prospects|"
                       rf"customers|clients|people|them)\b|\b(call|ring|phone|dial)s? (my |our |the )?(leads|prospects|customers|clients|people) ?"
                       rf"(back|up|for me)\b|\b(it|assistant|bot|agent|ai)\b.{{0,25}}\b(follow[- ]?up|chase|reminder|sales|marketing) calls?\b|"
                       rf"\bcalls? out\b", re.I)
_RECORDING = re.compile(r"\brecord(ed|ing|ings)?\b|\brecords\b(?=.{0,20}\b(calls?|conversations?|chats?|everything|audio)\b)|"
                        r"\btranscri(pt|pts|be|bed|ption|ptions)\b|\blisten (back )?to (the |my |our )?(calls?|conversations?)\b|"
                        r"\b(read|see|view|review)\b.{0,15}\b(the |my |our |all )?(conversations?|chats?|calls?|transcripts?)\b", re.I)
# about the conversation they're in ("is this call recorded?", "who can see this chat?"): the assistant's own answer
_THIS_CHAT = re.compile(r"\b(this|our) (call|chat|conversation)\b|\b(are|r) (you|u) record\w*|\bam i being recorded\b|\brecord\w* (me|this|us)\b|"
                        r"\bbeing recorded\b", re.I)
_CUSTOMISE = re.compile(r"\b(change|choose|pick|select|customi[sz]e|set|give|use|have|get|rename)\b.{0,20}\b(its|it a|it an|the assistant'?s|"
                        r"the bot'?s|a different|another|my own|our own|a custom|a (male|female)|the) (voice|accent|name|tone|personality|"
                        r"colou?rs?|logo|branding|greeting|avatar|look|appearance|style)\b|\b(male|female|british|american|different) (voice|accent)s?\b|"
                        r"\btone of voice\b|\bgreet\w*\b.{0,35}\b(my|our|the) (business|company)('?s)? name\b|\bmatch(es)? (my|our) brand\w*\b|"
                        r"\b(white|own)[- ]?brand\w*|\bcustomi[sz]\w+\b|\bbrand(ed|ing)\b|\b(its|the) (name|voice)\b.{0,15}\b(chang\w+|custom\w*|different)\b",
                        re.I)
_HOURS = re.compile(rf"\b{_IT}\b.{{0,45}}\b(out of hours|after hours|24/7|24 hours|round the clock|at night|overnight|nights|weekends?|"
                    rf"evenings?|bank holidays?|holidays|closed|all day)\b|\b(out of hours|after hours|at night|overnight)\b.{{0,35}}"
                    rf"\b(it|calls?|enquir\w+|chats?|happens?|answer\w*|work\w*)\b|\bwhat happens\b.{{0,25}}\b(out of hours|after hours|at night|"
                    rf"overnight|when (we'?re|we are|i'?m|i am|the office is|the shop is) (closed|shut|busy|asleep|away))\b|"
                    rf"\b(set|change|add|configure|edit|update)\b.{{0,15}}\b(business|office|opening|working|my|our) hours\b|"
                    rf"\bwhen (we'?re|we are|i'?m|i am) (closed|shut|asleep|away|on holiday)\b|"
                    rf"\b(after|outside|once|when) (the )?(business|office|opening|working|shop) (hours|timing)\b|"
                    rf"\b(after|when|once|if|as soon as) (i|we|you) (close|closed|shut|shutdown|finish|stop)\b|"
                    rf"\b(after|outside) (my|our|your) (business|office|opening|working|shop) (hours|timing)\b", re.I)
_ACCURACY = re.compile(r"\b(make|makes|making|made) (things |stuff |it |answers |prices |something |anything )?up\b|\bhallucinat\w+|"
                       r"\bwrong (answers?|prices?|info\w*|things?|details)\b|\b(get|gets|got|give|gives|gave|say|says|said|tell|tells|told)\b.{0,20}"
                       r"\b(it |something |things |an answer |a price |anything )?wrong\b|\b(how )?accurate\b|\baccuracy\b|"
                       r"\bcan (i|we) (trust|rely on) (it|what|the|its|that it)\b|\b(makes?|making) (a )?mistakes?\b|\breliab\w+|"
                       r"\b(can|does|will|would|could) (it|the (assistant|bot|ai|agent)) (ever |just )?(lie|guess|invent)\b|\bmisinform\w*|"
                       r"\b(liable|liability|responsible)\b.{0,30}\b(wrong|mistakes?|errors?)\b", re.I)
# "wrong answer", "that's not right": about what was just said to them, not a question about the product
_JUST_WRONG = re.compile(r"^\W*((that'?s|that is|thats|this is|you'?re|you are|ur|it'?s|its)\s+)?(the |a |so |just )?(wrong|incorrect|not right|"
                         r"not correct|false)\b", re.I)
_TAKES_ORDERS = re.compile(rf"\b(can|could|will|would|does|do)\s+{_IT}\b.{{0,15}}\b(take|accept|collect|process|handle)s?\b.{{0,15}}"
                           rf"\b(payments?|deposits?|card details|cards?|orders?)\b|\b(take|collect)s? (payments?|deposits?|card details)\b.{{0,20}}"
                           rf"\b(over the phone|on the call|in the chat|from (my|our) (customers?|clients?|callers?))\b", re.I)
_LEAD_QUESTIONS = re.compile(rf"\b(qualif\w+|pre-?qualif\w+|screen\w*) (the |my |our )?(leads?|callers?|customers?|enquir\w+)\b|"
                             rf"\b(ask|asks)\b.{{0,20}}\b(custom|my own|our own|specific|different|extra|more|the right) questions?\b|"
                             rf"\b(my|our) own (script|questions?)\b|\b(choose|change|set|decide|control)\b.{{0,20}}\bwhat (it|the \w+) asks\b|"
                             rf"\bcustom (questions?|script|fields?)\b", re.I)
_OWN_PRICES = re.compile(rf"\b(can|could|will|would|does|do)\s+{_IT}\b.{{0,30}}\b(quote|quotes|quoting|give|gives|tell|tells|share|shares|state|"
                         rf"mention|discuss)\b.{{0,25}}\b(prices?|quotes?|estimates?|pricing|costs?|rates?)\b|"
                         rf"\b(can|could|will|would|does)\s+{_IT}\s+(quote|price)\b|\b(quote|give|tell)\b.{{0,15}}\b(my|our) (prices?|rates?|price list)\b|"
                         rf"\b(my|our) (prices?|rates?|price list)\b.{{0,30}}\b(customers?|callers?|clients?|people|visitors?)\b", re.I)
_TRAINING = re.compile(r"\b(train|teach)\b.{0,10}\b(it|the (assistant|bot|ai|agent)|your (ai|assistant|bot))\b|"
                       r"\b(it|assistant|bot|ai|agent)\b.{0,15}\b(learns?|learnt|learned|trained|taught|knows?)\b|\bhow (is|was) it trained\b|"
                       r"\btraining\b.{0,15}\b(it|the (assistant|bot|ai)|take|takes|long|time|needed|required)\b|"
                       r"\b(add|upload|import|give it|feed)\b.{0,25}\b(faqs?|answers?|questions?|knowledge|information|info|content|documents?|"
                       r"docs|pdfs?|files?|data|price list|prices)\b|\b(edit|change|update|correct|fix|control|approve|review)\b.{0,20}"
                       r"\b(its|the|what it) ?(answers?|says|replies|responses|knowledge)\b|\bknowledge ?base\b|"
                       r"\b(my|our) prices? (change|go up|update)\w*|\bhow does it know\b|\bwhere does it get\b", re.I)
_SECURITY = re.compile(r"\bencrypt\w*|\b(is|are|how) (it|this|that|reyoz|you|the \w+) (secure|safe from hackers)\b|\bhow secure\b|"
                       r"\b(keep|kept)\b.{0,20}\b(data|information|conversations?)\b.{0,10}\b(secure|safe)\b|\b((been|get|got|be|being) hacked|hackers?|data breach\w*|breached)\b|"
                       r"\bsecurity (measures|practices|features|policy)\b", re.I)
_PRIVACY = re.compile(r"\b(gdpr|ccpa|cpra|pdpa|popia?|lgpd|pipeda|dpdp|data protection|data privacy|privacy (policy|notice|laws?|rules|act)|dpa|"
                      r"data processing agreement|sub-?processors?|data retention)\b|\bthird[- ]part(y|ies)\b|"
                      r"\bhow long\b.{0,20}\b(keep|store|hold|retain)\b.{0,15}\b(data|conversations?|details|information|chats?)\b|\b(sell|share|use)\b.{0,15}\b(our|my|customer|customers'?|the|client) (data|details|"
                      r"conversations|information)\b|\b(data|conversations?|information|chats?|details)\b.{0,25}\b(safe|secure|private|"
                      r"confidential|protected|encrypted)\b|\bwho (can|could|will|gets to) (see|read|access|view|listen)\b|"
                      r"\b(train(ed|ing)?|training) (your |the |an? )?(ai|model)s?\b.{0,20}\b(on|with|using) (our|my|customer)\b|"
                      r"\b(you|reyoz)\b.{0,10}\btrain\w*\b.{0,20}\b(on|with|using) (our|my|customer|customers'?|the|client|their)\b|"
                      r"\b(hosted|run|runs|running) (by you|on your own|in-?house|locally)\b|"
                      r"\b(open ?ai|chatgpt|third[- ]part(y|ies))\b.{0,30}\b(data|conversations?|see|sent|share\w*)\b|\bdelete (my|our|the) data\b", re.I)
_CLOSE_ACCOUNT = re.compile(r"\b(delete|close|remove|deactivate|erase)\b.{0,12}\b(my|our|the) (account|profile)\b|"
                            r"\baccount\b.{0,15}\b(deleted|closed|removed|deactivated)\b", re.I)
_HIPAA = re.compile(r"\b(hipaa|hippa|baa|business associate|phi|patient (health )?(data|information|info|records?)|medical records?|"
                    r"health (data|information|records?))\b", re.I)
_CERTS = re.compile(r"\b(soc ?2|soc ?ii|iso ?27001|iso ?27k|iso certif\w*|pci( dss)?|pen(etration)?[- ]?test\w*|security (audit|certif\w*|"
                    r"standards?)|certifications?|certified|accreditations?|cyber essentials)\b", re.I)
_DATA_WHERE = re.compile(r"\b(where|which country|what country)\b.{0,35}\b(data|servers?|hosted|stored|kept|processed)\b|"
                         r"\b(data|servers?|information|conversations)\b.{0,30}\b(stored|hosted|located|kept|processed|held|transfer\w*|leave|"
                         r"leaves|sent|residen\w+)\b.{0,30}\b(eu|europe|uk|us|usa|america|country|abroad|outside|overseas|in)\b|"
                         r"\bdata residen\w+|\bhosted (in|on)\b|\bdata cent(er|re)s?\b|\btransfer\w* data\b", re.I)
_COMPANY = re.compile(r"\bwho('?s| is| are) (behind|the (owner|founder|ceo|team behind|company behind|people behind|boss|director))\b|"
                      r"\bwho (owns|runs|founded|started|operates|is running) (reyoz|this|this company|the company|it|you)\b|"
                      r"\b(are you|is (reyoz|it|this)) (a |an )?(uk|u\.?k\.?|us|u\.?s\.?|american|british|english|pakistani|indian|european|"
                      r"registered|limited)\b|\bwhere( is| are|'?s) (reyoz|the company|your (company|office|team|hq|headquarters))\b|"
                      r"\bwhere are you (guys )?(based|located|from|registered)?\s*\??$|"
                      r"\b(which|what) country (are you|is (reyoz|the company))\b|\bcompany (registration|number|details|info\w*|name)\b|"
                      r"\bregistered (in|company|office|address)\b|\b(company|business) or what\b|\bwho are you guys\b|"
                      r"\b(your|the) (head ?office|hq|headquarters|registered office|office address)\b|"
                      r"\b(what'?s|what is|whats) your (postal |business |company |office |registered )?address\b", re.I)
_TRUST = re.compile(r"\bscam\w*|\bfraud\w*|\brip[- ]?off\b|\bphishing\b|\blegit\w*\b|\b(real|actual|genuine|proper) (company|business|firm|service)\b|"
                    r"\b(is|are) (this|it|reyoz|you|that) (even |really )?(safe|trust\w*|genuine|fake)\b|"
                    r"\bcan (i|we) trust (you|u|reyoz|this|your company|you guys|them)\b|\btrust ?worthy\b|"
                    r"\bhow do (i|we) know (you'?re|you are|this is|it'?s|reyoz is) (real|legit\w*|genuine|safe|not a scam)\b|"
                    r"\bhow do (i|we) know (i|we) can trust\b", re.I)
_LOGIN = re.compile(r"\b(can'?t|cannot|can not|unable to|won'?t let me|couldn'?t|trouble|problem|issue|issues)\b.{0,20}\b(log ?g?(ing)? ?in|sign(ing)? ?in|"
                    r"access\w*|get into)\b|\b(reset|forgot|forgotten|lost|change|recover)\b.{0,12}\b(password|passcode|login)\b|"
                    r"\blocked out\b|\bpassword\b.{0,20}\b(not working|wrong|reset|doesn'?t work|isn'?t working)\b", re.I)
# something of theirs isn't working: the support address, whatever else the message mentions
_PROBLEM = re.compile(
    r"\b(widget|chat|assistant|bot|script|code|agent|phone number|number|calls?|dashboard|integration|calendar|page|sign ?up|signup|login|link|"
    r"button|form|checkout|payment|recordings?|voice|e-?mails?|notifications?|leads?|bookings?)\b.{0,30}"
    r"\b(not|isn'?t|aren'?t|won'?t|doesn'?t|don'?t|stopped|never|no longer|keeps?)\b.{0,20}\b(show\w*|work\w*|load\w*|appear\w*|"
    r"answer\w*|ring\w*|connect\w*|sync\w*|respond\w*|being answered|display\w*|send\w*|sent|open\w*|play\w*|arriv\w*|com(e|ing) through|"
    r"crash\w*|fail\w*)\b|"
    r"\b(didn'?t|did not|haven'?t|have not|not|never)\b.{0,6}\b(get|got|receive[ds]?|getting|receiving|arrive[ds]?)\b.{0,25}"
    r"\b(e-?mails?|codes?|verification|leads?|notifications?|alerts?|invoices?|receipts?)\b|"
    r"\b(charged|billed) (twice|wrong\w*|incorrect\w*|again|too much|double)\b|\b(double|wrong\w*|incorrect\w*) (charge|charged|billed|payment)\b|"
    r"\b(said|gave|told|quoted|giving|saying|telling)\b.{0,30}\b(wrong|incorrect|false|rude)\b|"
    r"\b(bug|glitch)\b|\b(is|it'?s|its|are|seems?) (broken|down|not working|buggy)\b|\bnot working\b|"
    r"\b(assistant|bot|widget|chat|agent)\b.{0,15}\b(offline|missing|gone|disabled|disappeared)\b|"
    r"\b(can'?t|cannot|unable to|couldn'?t|won'?t let me)\b.{0,20}\b(verify|install|connect|set ?up|save|upload|publish|checkout|subscribe)\b|"
    r"\b(error|problem|issue|trouble)s? (with|on|in) (my |our |the |your )?(account|billing|widget|dashboard|login|payment|subscription|chat|"
    r"assistant|bot|phone number|number|calendar|install\w*|code|script|plan|invoice|sign ?up|signup|site|website|app|system|service)\b", re.I)
_HYPOTHETICAL = re.compile(r"^\W*(what if|what happens|what about|how|does|do|can|could|will|would|is there|are there|if|suppose|say)\b", re.I)
# "my current chat widget doesn't work well": what they use now, not ours
_THEIR_OLD = re.compile(r"\b(current|existing|old|other|previous|last) (chat|widget|bot|chat ?bot|provider|system|tool|service|"
                        r"receptionist|answering service)\b", re.I)
_SUPPORT = re.compile(
    r"\b(my|our) (account|subscription|billing|invoice|invoices|receipt|payment|card|plan)\b|"
    r"\b(contact|reach|email|get hold of|speak to|talk to|message|call) (your |the |reyoz )?(support|help ?desk|customer (service|support|care)|"
    r"tech(nical)? support|billing)\b|"
    r"\b(support|help ?desk|customer (service|support|care)|billing) (e-?mail|team|contact|address|number|line|ticket|hours|chat|phone)\b|"
    r"\b(is there|do you (have|offer)|get) (any |a |live |phone |email |human |24/7 )?(customer )?support\b|"
    r"\b(change|update)\b.{0,12}\b(my|our) (e-?mail|card|payment (method|details)|billing (details|address)|details)\b|"
    r"\b(help|support|assistance) with (my|our|the) (account|billing|subscription|widget|dashboard|install\w*|setup|set-?up)\b|"
    r"\bhow (do|can) (i|we) (contact|reach|get in touch with|email) (you|reyoz|the team|someone|your team)\b", re.I)
# someone else's helpline ("customer care number for HBL bank"): not ours to give
_NOT_OURS = re.compile(r"\b(customer (care|service|support)|help ?line|contact|phone|toll[- ]?free|whats ?app) (number|no\.?)\s+(for|of)\s+"
                       r"(?!reyoz\b|you\b|your\b|this\b|the team\b|support\b|billing\b|sales\b)\w+", re.I)
_REFERRAL = re.compile(r"\b(referrals?|refer(ring)? (a|an|another|other|my) (friend|business|company|client|customer)\w*|affiliates?|"
                       r"refer[- ]a[- ]friend|commission)\b", re.I)
_RESELL = re.compile(r"\bwhite[- ]?label\w*|\bresell\w*|\bresale\b|\b(agency|partner|reseller) (pricing|plan|plans|programme?|program|discount|"
                     r"scheme|account|deal)\b|\bsub-?accounts?\b|\b(several|multiple|many|all my|all our|\d+) clients?\b|"
                     r"\b(for|to) (my|our) clients\b|\b(i'?m|we'?re|i am|we are|as) an? (marketing |digital |web |seo |ad |ads |advertising |design |"
                     r"creative |lead[- ]gen(eration)? )?agency\b", re.I)
_MULTI_SITE = re.compile(r"\b(several|multiple|many|all my|all our|a few|two|three|four|five|six|ten|\d+) (locations|branches|franchises?|"
                         r"sites|web ?sites|brands|stores|shops|offices|businesses|clinics|practices|outlets|salons|restaurants)\b|"
                         r"\bfranchis\w+|\bcustom (plan|plans|pricing|package|quote)\b|\benterprise\b|\bbulk (discount|pricing|deal|order)\b|"
                         r"\bvolume (discount|pricing)\b|\bmore than one (location|branch|site|website|business|shop|store)\b", re.I)
_CHANGE_PLAN = re.compile(r"\b(upgrad|downgrad)\w+|\b(change|switch|move)\b.{0,15}\b(plan|plans|tier|package)\b|"
                          r"\b(move|go|switch) (up|down) (a |to )?(plan|tier)\b", re.I)
_TEAM = re.compile(r"\b(team ?members?|staff|colleagues?|employees?|co-?workers?|my team|our team|users?|seats?|logins?)\b.{0,40}"
                   r"\b(add|invite|access|log ?in|use|share|accounts?|allowed|included|limit)\b|"
                   r"\b(add|invite)\b.{0,25}\b(team ?members?|staff|colleagues?|employees?|users?|my (team|partner|wife|husband|manager|receptionist))\b|"
                   r"\bhow many (users|seats|people|logins|team members)\b|\bmulti-?user\b|\b(more than one|several|multiple) (users?|logins?|people) "
                   r"(can |could )?(log ?in|use|access)\b|\bmore than one person\b.{0,20}\b(log ?in|use|access)\b", re.I)
_HONEST = re.compile(r"\bpretend\w*\b.{0,15}\b(human|person|real|people)\b|\b(tell|tells|say|says|admit|admits|disclos\w+|know|knows|"
                     r"aware|realis\w+|realiz\w+)\b.{0,40}\b(an? )?(ai|bot|robot|machine|virtual|automated|not (a |an )?(human|person|real))\b|"
                     r"\b(sound|sounds|seem|seems|pass|passes)\b.{0,15}\b(human|like a (real )?person|robotic|natural)\b", re.I)
_COMPARE_SERVICE = re.compile(r"\b(answering service|call[- ]answering|call[- ]handling|call cent(er|re)|virtual receptionist|(human|real|"
                              r"actual|live|in-?house) receptionist|receptionist service|voice ?mail|answer ?phone|answering machine|"
                              r"ruby|smith\.?ai|moneypenny|answer ?connect|a (person|human|member of staff)|hiring (someone|a receptionist)|"
                              r"(a|my|our) (own |full[- ]time |part[- ]time )?receptionist)\b", re.I)
_COMPARE_CHAT = re.compile(r"\b(live chat|chat ?bots?|competitors?|alternatives?|other (tools|services|products|providers|companies|ai|bots)|"
                           r"intercom|tidio|drift|chatgpt|gpt|zendesk|crisp|tawk(\.to)?|freshchat|manychat|what makes (you|reyoz|it|this))\b", re.I)
_COMPARE_ASK = re.compile(r"\b(differen\w+|differ|better|best|compare[ds]?|comparison|versus|vs\.?|instead of|rather than|alternative to|"
                          r"why not|why (should|would) (i|we)|already (use|using|have|got|pay)|i (use|have|pay for)|we (use|have|pay for)|"
                          r"what makes|stand out|special|unique|advantage\w*|worth|replace[sd]?|replacing|switch\w*|cheaper than|"
                          r"same as|like)\b", re.I)
_SIGNUP = re.compile(r"\b(how|where)\b.{0,12}\b(do|can|could|would|should|to)\b.{0,6}\b(i|we|you)?\b.{0,6}\b(sign ?up|signup|register|get started|"
                     r"start|begin|buy|purchase|subscribe|order|join|create (an |my )?account|open an account|set (it|this) up|get (it|this|"
                     r"reyoz|one)|try (it|this)|use (it|this))\b|\b(i|we)('?d| would)? (want|like|wanna|need|wish)( to)? "
                     r"(sign ?up|signup|register|get started|buy|purchase|subscribe|start|join|try (it|this)|use (it|this)|get (it|this)|"
                     r"go ahead|proceed)\b|\b(i|we|me) (want|wanna|need|like)( to)? (try|use)( (it|this|for|on|in)\b|\W*$)|"
                     r"\bhow (i|we) can (buy|sign ?up|start|get|register|subscribe|purchase|use)\b|"
                     r"\b(sign ?up|signup|registration) (link|page|process|form)\b|\b(what'?s|what is|whats) (the )?next step\b|"
                     r"\binterested\b.{0,40}\b(next|how (do|to|can)|what now|start|begin|proceed)\b|\bwhat (do|should) (i|we) do (next|now|to start)\b|"
                     r"\bhow (do|does) (the )?(sign ?up|onboarding|setup|set ?up) work\b|"
                     r"\b(ready|want) to (start|buy|begin|sign ?up|get started|go ahead|proceed)\b|"
                     r"\b(let'?s|lets) (do it|do this|start|begin|get started)\b|\bi'?ll take it\b|\bsign me up\b|\b(get|getting) started\b|"
                     r"^\W*(yes )?(i'?m|i am|im|we'?re|we are) (very |really |quite |so )?interest(ed)?\W*$|"
                     r"\binterested in (reyoz|this|it|your (service|product|ai|bot|assistant|software))\W*$", re.I)
# "I'd like to sign up, can someone help me?", "can you install it for me?": a person to do it with them, so their
# details are taken (the usual steps) instead of the how-to
_WANTS_HELP = re.compile(r"\b(someone|somebody|anyone|a person|the team|you guys|sales)\b.{0,25}\b(help|call|ring|contact|show|walk|talk|speak|"
                         r"set (it|this) up|do it|install)\b|\b(help|call|ring|contact|show|walk) me\b|"
                         r"\b(do|set|install) (it|this)( up)? for (me|us|my \w+|our \w+)\b|\bcall ?-?back\b", re.I)
_FREE = re.compile(r"\b(free )?trial\b|\btry (it |this |you |that )?(out )?(for )?free\b|\b(is|are) (it|this|that|reyoz) free\b|"
                   r"\bfree (plan|version|tier|account|option|demo|to (use|try|start|set ?up|test))\b|\bfor free\b|\btest (it|this)\b.{0,20}"
                   r"\b(before|first|without)\b|\bbefore (i|we) (pay|buy|commit)\b|\bwithout paying\b|\bfree\?\s*$", re.I)
_REFUND = re.compile(r"\brefund\w*|\bmoney[- ]?back\b|\bget (my|our) money\b|\bguarantee[sd]?\b.{0,15}\b(money|refund|satisf\w+)\b|"
                     r"\b(any|a|what|your) guarantees?\b|"
                     r"\b(what if|if) (i|we) (don'?t|do not|didn'?t) like it\b|\bnot (happy|satisfied) with (it|the service|reyoz)\b", re.I)
_SHOP_ORDER = re.compile(r"\b(order|parcel|package|delivery|item|shipment|ticket|flight)\b", re.I)
_PAUSE = re.compile(r"\bpaus\w+|\b(on hold|freeze|suspend)\b.{0,20}\b(plan|subscription|account|membership|it)\b|"
                    r"\b(plan|subscription|account|membership)\b.{0,20}\b(on hold|freeze|suspend\w*)\b|\btake a break\b", re.I)
_CANCEL = re.compile(r"\bcancel\w*\b|\b(end|stop|terminate|quit|leave)\b.{0,12}\b(my |our |the )?(subscription|plan|contract|membership)\b|"
                     r"\b(lock(ed)?[- ]in|tied in|minimum (term|period|contract)|notice period|contracts?|commitment|long[- ]term)\b", re.I)
# "cancel that", "cancel my appointment": something in this conversation, not the subscription
_CANCEL_HERE = re.compile(r"\bcancel\w*\s+(that|this|it)\b(?!\s+(subscription|plan|account|membership|contract|service))|"
                          r"\bcancel\w*\s+(the|my|our)\s+(call|call ?back|request|enquiry|inquiry|appointment|booking|visit|demo|meeting|order|quote)\b",
                          re.I)
_OF_THE_PLAN = re.compile(r"\b(subscription|plan|account|membership|contract|any ?time|fees?|renew\w*|billing|reyoz)\b", re.I)
_PHONE_HOW = re.compile(r"\b(keep|port|use|connect|transfer|bring|link|forward|divert|redirect|add|move)\w*\b.{0,15}\b(my|our)\b.{0,20}"
                        r"\b(number|phone|line|landline|mobile)\b|\b(own|existing|current|new|dedicated|local|business|second|separate) "
                        r"(phone |telephone |business )?number\b|\bphone number\b.{0,25}\b(work|works|cost|included|include|get|come)\b|"
                        r"\b(forward|divert|redirect)\w*\b.{0,15}\bcalls?\b|\b(get|buy|need|give me|included?|comes? with) (a|an|my own|our own) "
                        r"(new |local |uk |us |business |phone |dedicated )*(number|line)\b|\b(do|can|will|would) (i|we) (get|have) (a|an|my own|our own) "
                        r"(new |local |uk |us |business |phone |dedicated )*(number|line)\b|\bcall forwarding\b|"
                        r"\banswer (my|our) (business |office |mobile |main )?(phone|calls|line)\b", re.I)
_DEMO = re.compile(r"^\W*(can|could|may)?\s*(i|we)?\s*(want|need|get|have|see|book|request|like|would like|'d like)?\s*(to\s+)?(see|get|have|"
                   r"book|request|watch|schedule|arrange)?\s*(a|an|the|your|free|live|quick|short|product|\s)*\b(demo|demonstration|walk-?through)\b"
                   r"(\s+(please|pls|plz|now|today|first|of (it|this|the product|reyoz)|bro|sir))*\W*$|"
                   r"\b(book|schedule|arrange|request|get|see|have|want|need|like)\b.{0,20}\b(a |an |the |free |live |quick |product )?(demo|demonstration|"
                   r"walk-?through)\b|\bdemo (call|meeting|session|video|link)\b|\bshow me (how it works|a demo|around)\b", re.I)
_WHY_USE = re.compile(r"\bwhy (would|should|do) (i|we) (even )?(need|use|want|bother with|pay for|get|buy) (this|it|reyoz|that|one|an ai)\b|"
                      r"\bwhat('?s| is| are) the (main |real |key )?(benefits?|point|advantages?|value)\b|\b(is it|is this|is reyoz) (really )?worth "
                      r"(it|the money|paying for)\b|\bwhat (do|would|will) (i|we) (get out of|gain)\b|\bwhy reyoz\b|"
                      r"\bhow (does|will|would|can) (it|this|reyoz) (help|benefit) (me|us|my business|our business)\W*$", re.I)
_SIZE = re.compile(r"\btoo (small|big|large)\b|\b(small|tiny|one[- ](man|person)|family|solo|new|start-?up) (business|company|firm|team|shop|"
                   r"outfit|band|operation)\b.{0,30}\b(use|work|worth|suit\w*|fit|right|for|afford)\b|\bsole trader\b|"
                   r"\b(it'?s|its|i'?m|there'?s) (just|only) (me|myself|one person|the two of us)\b", re.I)
_WHICH_PARTS = re.compile(r"\b(just|only) (use |have |get |want |need |buy |take )*(the )?(chat ?bot|website chat|chat widget|widget|"
                          r"chat (part|side|feature)|chat)\b(?! (with|to)\b)|\b(just|only) (use |have |get |want |need |buy |take )*(the )?"
                          r"(calling|voice|phone|call) (agent|assistant|bot|part|side|answering|feature)\b|"
                          r"\b(calls?|phone|voice)\b.{0,15}\bwithout (the )?(chat|widget|website chat)\b|"
                          r"\b(chat|widget)\b.{0,15}\bwithout (the )?(calls?|phone|voice)\b|\b(have to|need to|must) (use|have|take|buy) both\b", re.I)
_DOUBTS = re.compile(r"\b(don'?t|do not|never|can'?t|hard to) (really )?(trust|believe in) (ai|bots?|robots?|chat ?bots?|machines?|automation)\b|"
                     r"\b(customers?|clients?|callers?|people|patients?|they)\b.{0,20}\b(hate|dislike|don'?t like|won'?t like|can'?t stand|"
                     r"prefer (a |to (talk|speak) to a )?(human|person|real))\b|\b(annoy|irritat|frustrat|put off|scare off|drive away)\w*\b.{0,20}"
                     r"\b(customers?|clients?|callers?|people|patients?)\b|\b(too|sounds?) good to be true\b|\b(sceptical|skeptical)\b", re.I)
_REPLACE_STAFF = re.compile(r"\breplac\w+\b.{0,25}\b(staff|receptionists?|team|employees?|people|humans?|jobs?|me|us|workers?)\b|"
                            r"\b(still|do i|do we) need (a|my|our) (receptionist|staff|team)\b|"
                            r"\b(take|taking|lose|losing|cost)\b.{0,12}\bjobs?\b", re.I)
_HOW_IT_WORKS = re.compile(
    rf"^\W*(so |ok |okay |and |but )?(how|what)\b.{{0,8}}\b(does|do|is|did)\s+{_IT}\s+(actually |really |even )?(work|works|do|does)\b\W*$|"
    rf"^\W*(so |ok |okay )?how\s+{_IT}\s+(thing\s+)?(work|works|working)\W*$|\bhow (it|this) (all )?works\b|"
    rf"\b(tell|know|learn|hear|explain)\b.{{0,12}}\b(more )?about (it|this|reyoz|(your|ur) (service|services|product|ai|assistant|bot|software))\b|"
    rf"\bwhat (exactly |is it |all )?(do|does|can)\s+(you|u|ya|y'?all|reyoz|this|it)( guys| people| all)?( actually| really| even)?\s+"
    rf"(sell|offer|provide|make|have to offer)\b(?! (for|about|with|if|when|to)\b)\W*$|"
    rf"\bwhat (do|does) (you|u|ya|y'?all) (guys|people|all|lot) do\b|"
    rf"\bwhat (are|r) (your|ur|the) (services|products|offerings?)\b|\bwhat (services|products) (do|does) (you|u|reyoz)\b|"
    rf"\b(the |your |ur )?(services|products) (that |which )?(do |does )?(you|u|reyoz) (provide|offer|sell|have)s?\b|"
    rf"\bwhat (is|'?s) (it|that) (you|u) (do|sell|offer)\b|"
    rf"^\W*(tell me more|more info\w*|more details?|details? (please|pls|plz))\W*$|\bwhat (is|'?s) (reyoz|this (thing|service|product))\b\W*$|"
    rf"^\W*(pls |plz |please |kindly |can you |could you )?(send|share|give) (me )?(the |more |some )?(details?|info\w*)\W*(please|pls|plz)?\W*$", re.I)
_TIME_CONFIRM = re.compile(
    r"^\W*(?:\d{1,2}(?:[:.]\d{2})?\s*(?:[ap]\.?m\.?|o'?clock)|"
    r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(?:day)?|today|tomorrow|tonight|"
    r"this (?:morning|afternoon|evening)|next week|that|this)(?:\s+(?:slot|time|day|date))?"
    r"\s+works?\s+(?:best\s+)?for\s+(?:me|us)\W*$",
    re.I,
)
_WHO_FOR = re.compile(
    rf"\b(work|works|working|suitable|suited|good|right|useful|fit|fits|built|designed|made|meant|ok|okay|ideal|helpful|relevant|"
    rf"applicable|appropriate)\b.{{0,12}}\b(for|with)\b.{{0,8}}\b(a|an|my|our|me|us|small|local|any|other|every|all|businesses|compan\w+|"
    rf"\w+s)\b|"
    rf"\bcan\b.{{0,45}}\buse (this|it|reyoz|your (service|product|software|platform|tool))\b|"
    rf"\bdo you (work with|serve|cater (to|for)|have (customers|clients) (like|who|that|in the)|help|do)\b.{{0,45}}\b(business\w*|compan\w+|"
    rf"firms?|agenc\w+|clinics?|practices?|salons?|shops?|stores?|contractors?|trades\w*|industr\w+|sectors?)\b|"
    rf"\b(i|we)('?m| am|'?re| are)? (run|own|have|manage|operate|got|work (at|for|in)|a|an|in the)\b.{{0,60}}"
    rf"\b(would|will|can|could|does|is|do)\b.{{0,15}}\b(this|it|reyoz|you|that)\b.{{0,20}}\b(work|help|use|useful|for (me|us)|suit\w*|fit|benefit)\b|"
    rf"\bis (this|it|reyoz|that) (only |just |also |mainly |really )?(for|aimed at|made for|meant for|built for)\b|"
    rf"\b(what|which) (kind|sort|type)s? of (business\w*|compan\w+|customers?|clients?|industr\w+)\b|"
    rf"\b(which|what) (business\w*|industr\w+|sectors?|trades?|compan\w+|niches?)\b.{{0,25}}\b(for|use|support|work|serve|cover)\b|"
    rf"\bwho (is|'?s) (this|it|reyoz|that) (for|aimed at)\b|\b(only|just) for (roofers|roofing|trades\w*|contractors)\b|"
    rf"\b(is|would|will) (it|this|reyoz) (be )?(for|right for|good for|worth it for|any good for|useful for) (me|us|my|our|a|an)\b|"
    rf"\bfor (my|our) (business|company|industry|trade|niche|sector|line of work|kind of business|type of business)\b|"
    rf"\b(can|could|will|would) (it|this|reyoz|that) help(\b.{{0,40}}\b(my|our|me|us|a|an)\b|\W*$)|"
    rf"\b(will|would|could) (this|it|reyoz) work( for (me|us))?\W*$|"
    rf"\b(does|do|will|would|can|could) (it|this|reyoz|that) work (for|with)\b", re.I)

_BUILD_SITES = re.compile(
    r"\b(you|u|ya|reyoz|y'?all|you guys)\b.{0,15}\b(build|make|create|design|develop|do|offer|sell)\w*\b.{0,15}"
    r"\b(web ?sites?|web ?pages?|landing pages?|apps?|web design|web development|seo|logos?|online (store|shop)s?)\b|"
    r"\b(build|make|create|design|develop) (me|us) (a |an |one |the |my |our )?(new )?(web ?site|web ?page|landing page|app|logo|"
    r"online (store|shop))\b|"
    r"(?<!do )(?<!does )(?<!would )(?<!will )(?<!should )(?<!if )\b(i|we) (need|want)( a| an| to (build|make|create|get))? "
    r"(a |an |new |my own |our own )*(web ?site|landing page|app|mobile app|online (store|shop))\b"
    r"(?! (chat|bot|widget|assistant|receptionist|for (it|this|reyoz)|to use))", re.I)
_OWN_APP = re.compile(r"\b(sdk|react native|flutter)\b|\b(ios|android|mobile|native) app\b.{0,30}\b(integrat\w*|embed\w*|add\w*|inside|sdk)\b", re.I)
_DIFFICULT = re.compile(
    r"\b(angry|rude|abusive|difficult|upset|aggressive|irate|nasty|annoyed|furious|drunk|hostile|awkward)\b.{0,25}"
    r"\b(customers?|callers?|clients?|people|visitors?|someone|somebody|patients?)\b|"
    r"\b(customers?|callers?|clients?|people|visitors?|someone|somebody|they)\b.{0,25}\b(swear\w*|abus\w*|shout\w*|(is|are|gets?|being) "
    r"(rude|angry|aggressive|abusive)|troll\w*|spam\w*|prank\w*|mess(es|ing)? (around|about)|waste\w* (its|my|our) time)\b|"
    r"\b(prank|spam|troll|nuisance|abusive) (calls?|callers?|chats?|messages?)\b|\bwhat if\b.{0,20}\b(abuses?|misuses?|spams?|trolls?) "
    r"(it|the (bot|assistant|chat|ai))\b", re.I)
_PROOF = re.compile(
    r"\btestimonials?\b|\bcase stud(y|ies)\b|\b(your|any|have|got|read|see|google|trustpilot|customer) reviews\b|"
    r"\breviews? (of|for|about|on) (reyoz|you|this|it)\b|\bwho (else )?(uses|is using|use|has used) (it|this|reyoz|you)\b|"
    r"\b(any|other|existing|current|how many|which) (customers|clients|users|businesses|companies)\b.{0,25}"
    r"\b(use|using|have|got|signed|do you have|on it)\b|\b(proof|evidence|prove)\b.{0,25}\b(works?|working|results?|it)\b|"
    r"\b(success stor(y|ies)|track record)\b|\b(customers?|businesses|clients) (like|similar to) (me|us|mine|ours)\b|"
    r"\b(references|referees)\b", re.I)
_UPTIME = re.compile(
    r"\buptime\b|\bdown ?time\b|\bSLA\b|\bservice[- ]level\b|\bstatus page\b|\boutages?\b|\bhow reliable\b|\breliability\b|"
    r"\b(your|the|reyoz'?s?) (service|system|servers?|platform|software)\b.{0,15}\b(goes?|is|are|went|be|go) (down|offline|unavailable)\b|"
    r"\b(goes?|is|went) (down|offline)\b.{0,20}\b(what happens|then what)\b", re.I)
_COOKIES = re.compile(r"\bcookies?\b|\btrack(s|ing)? (my |our |the |your )?(visitors?|users?|customers?)\b|\blocal ?storage\b", re.I)
_SIGN_IN = re.compile(r"\b(sso|single sign[- ]?on|saml|okta|2fa|mfa|two[- ]?factor|two[- ]?step|multi[- ]?factor|authenticator)\b|"
                      r"\b(sign|log) ?in with (google|microsoft|apple|facebook)\b|\b(google|microsoft) (sign|log)[- ]?in\b|"
                      r"\bhow (do|does|will|would) (my |our )?(team|staff|we|i|users?|colleagues?|employees?) (sign|log) ?in\b", re.I)
_RETURNING = re.compile(
    r"\b(remember|recogni[sz]e|know)s?\b.{0,25}\b(returning|repeat|previous|past|existing|regular)\b.{0,10}"
    r"\b(customers?|visitors?|callers?|clients?|users?|people)\b|\b(returning|repeat) (customers?|visitors?|callers?|clients?)\b|"
    r"\b(remember|recall)s?\b.{0,20}\b(previous|past|earlier|last|old) (chats?|conversations?|calls?|messages?)\b|"
    r"\bchat (memory|history)\b|\b(reload|refresh)\w*\b.{0,25}\b(chat|conversation)\b|"
    r"\b(chat|conversation)\b.{0,25}\b(reload|refresh|come back|comes back|leave the page|close the (tab|page))\w*\b|"
    r"\b(remember|recogni[sz]e)s? (me|them|a (customer|visitor|caller)|who (they|i) (are|am))\b.{0,30}"
    r"\b(next time|again|later|come back|comes back|return\w*|call back)\b", re.I)
_REPORTS = re.compile(
    r"\banalytics?\b|\b(daily|weekly|monthly|regular|email|e-mail|scheduled) (reports?|summar(y|ies)|digests?|stats|statistics|"
    r"round-?ups?)\b|\b(get|see|have|send|any|what|which|your|are there|is there)\b.{0,12}\breport(s|ing)?\b(?! (a|an|the|this|my|it) )|"
    r"\bstatistics\b|\bstats\b|\bmetrics\b|\bexport\w*\b.{0,20}\b(conversations?|chats?|transcripts?|calls?|data|leads|history)\b|"
    r"\bdownload\b.{0,20}\b(conversations?|chats?|transcripts?|leads|history)\b|"
    r"\b(track|measure|see|know)\b.{0,20}\b(performance|results|conversions?|how (it'?s|it is|well it'?s) (doing|working|performing)|roi)\b",
    re.I)
_TURN_OFF = re.compile(
    r"\b(turn|switch|shut)\b.{0,6}\b(it|this|the (bot|chat|chat ?bot|widget|assistant|ai|receptionist|agent)|reyoz)\b.{0,6}\boff\b|"
    r"\b(turn|switch|shut) off\b.{0,15}\b(it|this|the (bot|chat|chat ?bot|widget|assistant|ai|receptionist|agent)|reyoz)\b|"
    r"\b(disable|deactivate|hide|mute)\b.{0,10}\b(it|this|the (bot|chat ?bot|chat widget|widget|assistant|ai receptionist|chat button|"
    r"chat))\b(?! (memory|history))|\b(stop|pause)\b.{0,6}\b(the |my |our )(bot|chat ?bot|chat widget|widget|assistant|chat)\b"
    r"(?! (memory|history|from))", re.I)
_CALL_ROUTING = re.compile(
    r"\b(route|routing|transfer|forward|divert|redirect|put|pass|send|connect|escalate)\w*\b.{0,12}\b(the |a |my |our |an? )?"
    r"(calls?|callers?)\b.{0,25}\b(to|onto|through)\b.{0,15}\b(me|us|my|our|staff|team|different|right|a person|someone|departments?|"
    r"extensions?|mobile|cell|phone|number|the)\b|\bcall (transfer|transfers|routing)\b|\bwarm transfer\b|"
    r"\b(extensions?|ivr|phone menu|press (1|one))\b|\bwho (gets|takes|answers|receives) (the |an? )?(urgent |emergency )?calls?\b|"
    r"\b(forward|transfer|put)\w*\b.{0,10}\b(calls?|callers?|them)\b.{0,10}\b(through|on|over)\b", re.I)
_CHILDREN = re.compile(r"\b(child(ren)?('s)?|kids'?|minors?|under[- ]?(13|16|18)s?|coppa)\b.{0,30}\b(data|info\w*|privacy|collect\w*|"
                       r"allowed|safe|suitable|aimed)\b|\b(data|info\w*|aimed at|suitable for)\b.{0,20}\b(child(ren)?|kids|minors)\b", re.I)
# "can it check my stock?", "look up an order in our system": something it would have to be connected to
_LOOKUPS = re.compile(r"\b(check|look ?up|see|read|access|pull|query|search)\b.{0,15}\b(my|our|the|an?) (stock|inventory|orders?|"
                      r"order status|database|crm|system|booking system|pos|records|customer (records|accounts))\b", re.I)
# an agency or a web designer asking for their clients: "I build websites for roofers, can I add this for them?"
_FOR_CLIENTS = re.compile(r"\b(i|we) (build|make|design|develop|manage|run|host|do|look after) (the )?(web ?sites|sites|apps|marketing|seo|"
                          r"ads|web design|social media)\b.{0,40}\b(for|to) (\w+ ){0,2}(clients?|customers?|roofers|plumbers|businesses|"
                          r"contractors|companies|them|trades\w*|dentists|salons)\b", re.I)
# "can it handle live chat and calls together?": both parts of the product at once
_BOTH_PARTS = re.compile(r"\b(chat|chats)\b.{0,15}\b(and|&|plus)\b.{0,12}\b(calls?|phone|voice)\b.{0,15}\b(together|at once|same time|both|"
                         r"as well)\b|\b(calls?|phone|voice)\b.{0,15}\b(and|&|plus)\b.{0,12}\bchats?\b.{0,15}\b(together|at once|same time|"
                         r"both|as well)\b|\bboth (the )?(chat|calls?|phone) and (the )?(chat|calls?|phone)\b", re.I)
# a question about what a plan costs is the price list's ("pricing for my company"), never "who is it for"
_PRICE_ASKED = re.compile(r"\b(pric\w+|costs?|how much|rates?|charges?|fees?|quote)\b", re.I)
# who they are, said on its own: "I'm from Pakistan", "we're a dental clinic in Toronto", "I have an appliance repair shop"
_SELF_PLACE = re.compile(rf"^\W*((hi|hello|hey)\b[\s,.!]*)?(i|we)('?m| am|'?re| are)? ?(am |are )?(from|in|based in|located in|"
                         rf"living in|calling from|writing from) (the )?({_COUNTRIES})\W*$", re.I)
_BIZ_NOUN = (r"(business|company|firm|agency|clinic|practice|surgery|salon|spa|shop|store|studio|restaurant|caf[eé]|bakery|garage|"
             r"workshop|hotel|gym|school|nursery|pharmacy|start-?up|consultancy|contractors?|plumbers?|roofers?|electricians?|"
             r"builders?|landscapers?|gardeners?|cleaners?|dentists?|doctors?|lawyers?|solicitors?|accountants?|realtors?|"
             r"estate agents?|brokers?|photographers?|mechanics?|locksmiths?|painters?|carpenters?|joiners?|handym[ae]n|vets?|"
             r"opticians?|physio\w*|chiropractors?|therapists?|barbers?|hairdressers?|beauticians?|tutors?|coach(es)?|"
             r"trainers?|freelancers?|sole trader|trades(man|men|person|people))")
_SELF_BIZ = re.compile(rf"^\W*((hi|hello|hey)\b[\s,.!]*)?(i|we)('?m| am|'?re| are| run| own| have| manage| operate|'?ve got| work (at|for|in))"
                       rf"\b.{{0,50}}\b{_BIZ_NOUN}\b(?!\s+(question|enquiry|inquiry|proposal|opportunity|idea|account|plan|card|email|"
                       rf"partner))[^?]{{0,30}}$", re.I)
_SELLER = re.compile(r"\b(offer|provide|sell|supply|supplier|rep|representative|partnership|collaborat\w*|backlinks?|guest post|seo|"
                     r"proposal|opportunity|invest\w*)\b", re.I)

# in the order they're tried: the narrow ones first ("can I get a phone number in Spain?" is about numbers, then
# countries; "is it for dentists in Spain?" about countries before kinds of business), and something of theirs that
# isn't working before anything else it mentions ("the calendar isn't syncing" wants support, not the calendar answer)
def _not_us(text):
    """"...if it's not for us": the people asking, not the country ("in the us", "a us company" are)."""
    return re.sub(r"(?<!\bthe )(?<!\bin )(?<!\ba )(?<!\bfrom )\bus\b", "ourselves", text)


_TOPICS = [
    ("hipaa", lambda t: _HIPAA.search(t)),
    ("certifications", lambda t: _CERTS.search(t)),
    ("security", lambda t: _SECURITY.search(t)),
    ("sign_in", lambda t: _SIGN_IN.search(t)),
    ("login_help", lambda t: _LOGIN.search(t)),
    ("contact", lambda t: _PROBLEM.search(t) and not _HYPOTHETICAL.search(t) and not _THEIR_OLD.search(t)),
    ("uptime", lambda t: _UPTIME.search(t)),
    ("children", lambda t: _CHILDREN.search(t)),
    ("cookies", lambda t: _COOKIES.search(t)),
    ("close_account", lambda t: _CLOSE_ACCOUNT.search(t)),
    ("data_location", lambda t: _DATA_WHERE.search(t)),
    ("privacy", lambda t: _PRIVACY.search(t) and not _THIS_CHAT.search(t)),
    ("honest_ai", lambda t: _HONEST.search(t) and re.search(rf"\b{_IT}\b|\bcustomers?\b|\bcallers?\b|\bpeople\b", t, re.I)),
    ("refund", lambda t: _REFUND.search(t) and not _SHOP_ORDER.search(t)),
    ("pause", lambda t: _PAUSE.search(t)),
    ("change_plan", lambda t: _CHANGE_PLAN.search(t)
     and not re.search(r"\b(my|the|that) (phone |cell |mobile |contact )?(number|details|email|name|address)\b", t, re.I)),
    ("cancel", lambda t: _CANCEL.search(t) and not _CANCEL_HERE.search(t)),
    ("free_trial", lambda t: _FREE.search(t)),
    ("setup_fee", lambda t: _SETUP_FEE.search(t)),
    ("tax", lambda t: _TAX.search(t) and _TAX_ASK.search(t)),
    ("currency", lambda t: _CURRENCY.search(t) and not _CRYPTO.search(t)),
    ("takes_payments", lambda t: _TAKES_ORDERS.search(t)),
    ("payment_methods", lambda t: _PAY_HOW.search(t) and not _TAKES_PAYMENTS.search(t)),
    ("invoices", lambda t: _INVOICES.search(t) and _INVOICE_ASK.search(t) and not re.search(r"\b(my|our|your) (invoice|receipt)", t, re.I)),
    ("referral", lambda t: _REFERRAL.search(t)),
    ("resellers", lambda t: (_RESELL.search(t) or _FOR_CLIENTS.search(t))
     and not re.search(r"\b(offer|sell|pitch|provide|show) (you|u|your (team|company|business))\b", t, re.I)),
    ("multi_site", lambda t: _MULTI_SITE.search(t)),
    ("discounts", lambda t: _DISCOUNTS.search(t)),
    ("difficult", lambda t: _DIFFICULT.search(t)),
    ("proof", lambda t: _PROOF.search(t) and not re.search(r"\b(can|could|may|do|will) (i|we)\b", t, re.I)),
    ("replace_staff", lambda t: _REPLACE_STAFF.search(t)),
    ("doubts", lambda t: _DOUBTS.search(t)),
    ("compare_service", lambda t: _COMPARE_SERVICE.search(t) and _COMPARE_ASK.search(t)),
    ("compare_chat", lambda t: _COMPARE_CHAT.search(t) and _COMPARE_ASK.search(t)),
    ("calendars", lambda t: _CALENDARS.search(t)),
    ("notifications", lambda t: _NOTIFY.search(t)),
    ("channels", lambda t: _CHANNELS.search(t)),
    ("integrations", lambda t: _INTEGRATIONS.search(t) or _LOOKUPS.search(t)),
    ("reports", lambda t: _REPORTS.search(t)),
    ("returning", lambda t: _RETURNING.search(t)),
    ("build_sites", lambda t: _BUILD_SITES.search(t)),
    ("no_website", lambda t: _NO_WEBSITE.search(t)),
    ("website_builders", lambda t: _BUILDERS.search(t)),
    ("site_speed", lambda t: _SITE_SPEED.search(t)),
    ("turn_off", lambda t: _TURN_OFF.search(t)),
    ("install", lambda t: _INSTALL.search(t) and not _WANTS_HELP.search(t)),
    ("own_app", lambda t: _IN_THEIR_APP.search(t) or _OWN_APP.search(t)),
    ("mobile_app", lambda t: _MOBILE_APP.search(t) and not _IN_THEIR_APP.search(t)),
    ("which_parts", lambda t: _BOTH_PARTS.search(t)),
    ("calls_at_once", lambda t: _AT_ONCE.search(t)),
    ("call_routing", lambda t: _CALL_ROUTING.search(t)),
    ("outbound", lambda t: _OUTBOUND.search(t)),
    ("phone_numbers", lambda t: _PHONE_HOW.search(t) or (_PLACE.search(t) and _PHONE_WORD.search(t))),
    ("languages", lambda t: _LANGUAGE.search(t)),
    ("countries", lambda t: (_PLACE.search(_not_us(t)) and _PLACE_ASK.search(t)) or _SELF_PLACE.search(t)
     or re.search(r"\b(cover|serve|available in|work in|operate in) (my|our) (area|country|region|city|town|state)\b", t, re.I)),
    ("recording", lambda t: _RECORDING.search(t) and not _THIS_CHAT.search(t)),
    ("team", lambda t: _TEAM.search(t)),
    ("customise", lambda t: _CUSTOMISE.search(t)),
    ("accuracy", lambda t: _ACCURACY.search(t) and not _JUST_WRONG.search(t)),
    ("lead_questions", lambda t: _LEAD_QUESTIONS.search(t)),
    ("own_prices", lambda t: _OWN_PRICES.search(t)),
    ("training", lambda t: _TRAINING.search(t)),
    ("hours", lambda t: _HOURS.search(t)),
    ("company", lambda t: _COMPANY.search(t)),
    ("trust", lambda t: _TRUST.search(t)),
    ("contact", lambda t: _SUPPORT.search(t) or (_PROBLEM.search(t) and not _THEIR_OLD.search(t))),
    ("signup", lambda t: (_SIGNUP.search(t) or _WHERE_START.search(t)) and not _WANTS_HELP.search(t)),
    ("how_it_works", lambda t: _HOW_IT_WORKS.search(t) and not _WANTS_HELP.search(t)),
    ("which_parts", lambda t: _WHICH_PARTS.search(t)),
    ("why_use", lambda t: _WHY_USE.search(t)),
    ("who_for", lambda t: _SIZE.search(t)),
    ("who_for", lambda t: _WHO_FOR.search(t) and not _PRICE_ASKED.search(t) and not _TIME_CONFIRM.match(t)),
    ("who_for", lambda t: _SELF_BIZ.search(t) and not _SELLER.search(t) and len(t.split()) <= 14),
]


# "where do I paste my website?", "where do I put my link?": the first step of signing up
_WHERE_START = re.compile(r"\b(where|how)\b.{0,25}\b(paste|put|enter|add|type|give|submit)\b.{0,20}\b(my|our|the) (web ?site|site|url|link|web ?address|domain)\b", re.I)


def wants_demo(text):
    """'demo pls', 'can I get a demo?', 'I'd like to book a demo': someone to show them, so their details are taken."""
    return bool(_DEMO.search(text or ""))


def topic(text):
    """-> the topic ("countries", "languages", …) a message asks about, by its words, or None."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t or len(t) > 240 or _NOT_OURS.search(t):
        return None
    for key, test in _TOPICS:
        if test(t):
            return key
    return None


# a topic hidden by the platform admin is answered by the next best one, never by guesswork
INSTEAD = {"free_trial": "signup"}
# answered from the live plans, which no written answer may contradict (pricing.our_plans)
_PLAN_WORD = r"\b(plans?|package|tier|starter|pro|business plan|enterprise)\b"
_WHICH_PLAN = re.compile(r"\b(which|what) (plan|package|tier|one|subscription)\b(?!s)|\b(right|best) (plan|package|one) for\b|"
                         r"\b(starter|pro) (or|vs\.?|versus) (starter|pro)\b.{0,20}\bfor\b|\brecommend\w*\b.{0,20}\b(plan|package|one)\b", re.I)
_IN_PLAN = re.compile(r"\b(includ\w*|comes? with|have|has|get|gets|need|needs|with|without|for|on|in|does|do)\b", re.I)
# what a visitor calls a plan's feature -> its key (app/models/plans.py FEATURES)
PLAN_FEATURES = [
    ("phone_number", "a phone number for the assistant", r"\b(phone|own|dedicated|business) (number|line)\b|\bnumber\b"),
    ("call_transfer", "putting callers through to your team", r"\b(transfer\w*|put(ting)? (them |callers? |people |me |customers? )?through|forward\w*|connect\w*)\b"),
    ("live_calls", "live calls on your website", r"\b(live |voice |phone )?call(s|ing)?\b|\bvoice\b"),
    ("booking", "booking", r"\b(book\w*|appointments?|calendar|scheduling)\b"),
    ("team", "team members", r"\b(team|staff|colleagues?|users?|logins?)\b"),
    ("custom_branding", "removing our branding", r"\b(branding|white ?label|logo|powered by)\b"),
    ("human_handover", "your team joining the chat", r"\b(human|person|hand ?over|take over|join the chat)\b"),
    ("chat", "website chat", r"\bchat\b"),
]


def plan_question(text):
    """A question only the plans can answer. -> ("feature", key, what to call it) for "which plan has live calls?" /
    "does Starter include booking?", ("pick", None, None) for "which plan do I need?", or None."""
    t = text or ""
    which, named = bool(_WHICH_PLAN.search(t)), bool(re.search(_PLAN_WORD, t, re.I))
    if not (which or named) or re.search(r"\bhow much\b|\bpric\w+|\bcosts?\b|\bdifferen\w+|\blimits?\b|\bhow many\b", t, re.I):
        return None
    if _IN_PLAN.search(t):
        for key, label, words in PLAN_FEATURES:
            if re.search(words, t, re.I) and not (which and re.search(r"\b(i|we)('?m| am|'?re| are)? (a|an|run|own|have)\b", t, re.I)):
                return "feature", key, label
    return ("pick", None, None) if which else None


# the answers that land with someone the product is for: followed, once, by the next step (introduce_owner.next_step)
PITCH = {"ads", "live_connect", "missed", "more_leads", "who_for", "why_use", "worth_it", "compare_service", "compare_chat"}
# said instead of the same answer over again to someone it didn't persuade
SECOND = {
    "compare_chat": "The difference is what happens after the question is answered. {brand} tries to get your team on the phone with that "
                    "person while they're still on your page, and if nobody can pick up it books them in or takes their details. "
                    "You can test it free and compare it with what you have now.",
    "worth_it": "I hear you. Cheaper tools will answer questions. What you're paying for here is the live part: on the Pro plan your "
                "phone rings while the customer is still on your page. If you only want the chat and bookings, Starter costs less. "
                "Either way, you can test it on your own site before you pay anything.",
}
HOW_TO = {"signup", "install", "how_it_works"}      # answered with how to do it themselves


def wants_help(text):
    """'I'd like to sign up, can someone help me?': a person to do it with them, not the how-to."""
    return bool(_WANTS_HELP.search(text or ""))


_SETUP_WORDS = re.compile(r"\b(sign(ing)? ?up|signup|set(ting)? (it |this |things |that )?up|setup|install\w*|get(ting)? started|"
                          r"onboard\w*|register\w*|get (it|this) (going|running|working|live))\b", re.I)


def wants_hand(text):
    """'I'd like to sign up, can someone help me?', 'can you set it up for my company?': a person to do it with them or
    for them, so their details are taken (the how-to alone answers a question they didn't ask)."""
    t = text or ""
    return bool(_WANTS_HELP.search(t) and (_SETUP_WORDS.search(t) or _SIGNUP.search(t) or _INSTALL.search(t)))


# Someone who thinks they're talking to another business: an order, a parcel, an appointment, a repair, a loan, a job,
# a phone company's helpline. Often a customer of a business that uses us, who followed the link under its chat.
_WRONG_PLACE = re.compile(
    r"\b(track|trace|where'?s|where is|status of|cancel|return|change|refund)\b.{0,12}\b(my |the |an? |this )?(order|parcel|package|"
    r"delivery|shipment|food)\b|"
    r"\b(my|the) (order|parcel|package|delivery|shipment|food|pizza|taxi|cab|ride|driver)\b.{0,25}\b(shipped|dispatched|arriv\w*|late|"
    r"delayed|coming|missing|lost|wrong|cold|status|yet|been)\b|\border (#|no\.?|number)? ?\w*\d{3,}\b|"
    r"\b(want|like|need|can i|could i) (to )?(order|get) (a |an |some |my )?(pizza|food|burger|takeaway|take-?out|taxi|cab|uber|ride|"
    r"flowers)\b|"
    r"\b(need|want|looking for|find( me)?|book( me)?|get( me)?|see) (a |an |some |the )?(dentist|doctor|gp|lawyer|solicitor|attorney|"
    r"plumber|roofer|electrician|mechanic|locksmith|vet|taxi|cab|hotel|flight|loan|mortgage|visa|passport|job|ride)\b"
    r"(?! (chat ?bot|bot|assistant|receptionist|website|site|answering|ai|phone (system|number)|appointment (system|booking|software)))|"
    r"\b(dentist|doctor|gp|dental|medical|hospital|vet|salon|hair|nail|spa|massage|haircut) appointment\b(?! (system|booking|software|"
    r"reminders?|requests?))|"
    r"\b(fix|repair|mend|service|unlock|replace)\b.{0,10}\bmy (laptop|computer|pc|phone|iphone|screen|car|van|roof|boiler|tv|"
    r"washing machine|fridge|sink|toilet|window|door|bike|watch|tablet)\b|"
    r"\b(i have|i'?ve got|we have|we'?ve got|there'?s|got) (a |an )?(roof |water |bad |small |big )?leak\b|"
    r"\b(my|our|the) (roof|ceiling|gutters?|guttering|chimney) (is|are|has|have|needs?) \w+|^\W*(gutter|roof) (cleaning|repairs?|leak)\W*$|"
    r"\b(balance (check|enquiry|inquiry|code)|check (my )?balance|recharge|top[- ]?up|sim card|data (bundle|package)|ussd|"
    r"mobile credit|airtime)\b|"
    r"\b(apply|application|how to apply|requirements?|eligib\w+)\b.{0,25}\b(visa|passport|loan|mortgage|credit card|scholarship|"
    r"admission|licen[cs]e|benefits?)\b|"
    r"\b(visa|passport|loan|mortgage|scholarship|admission)\b.{0,25}\b(apply|application|how to|requirements?|eligib\w+|process)\b|"
    r"\b(want|need|get|apply for) (a |an |some )?(loan|mortgage|credit card|visa|passport)\b|\b(need|want|looking for) (a |some )?"
    r"(job|employment)\b", re.I)
_OTHER_ORG = re.compile(r"\b(customer (service|care|support)|support|help ?line|help ?desk|office|number|line|website|chat) (for|of|at) "
                        r"(?P<org>[\w&'. -]{2,40}?)\W*$", re.I)
_IS_THIS_NAME = re.compile(r"^\W*(is (this|that|it)|are you|have i reached|am i (speaking|talking) (to|with)) (the )?"
                           r"(?P<org>[A-Z][a-z][\w&'.-]*( [A-Z&][\w&'.-]*){0,3})\W*$")
# names everyone knows, so "is this amazon" needs no capital letter (a caller's words arrive in lower case)
KNOWN_ORGS = (r"(amazon|google|microsoft|apple|facebook|meta|netflix|paypal|ebay|uber|lyft|vodafone|verizon|at&t|t-mobile|comcast|"
              r"xfinity|sky|bt|ee|o2|three|virgin media|british gas|royal mail|usps|ups|fedex|dhl|walmart|target|tesco|ikea|"
              r"shopify|whatsapp|instagram|tiktok|youtube|twitter|chatgpt|openai|jazz|telenor|zong|ufone|airtel|jio|daraz|"
              r"flipkart|hbl|hsbc|barclays|lloyds|natwest|chase|wells fargo|bank of america|safaricom|mtn|etisalat|du)")
_IS_THIS_KNOWN = re.compile(rf"^\W*(is (this|that|it)|are you|have i reached|am i (speaking|talking|through) (to|with)) (the )?"
                            rf"(?P<org>{KNOWN_ORGS})( (support|customer (service|care|support)|help ?line|help ?desk))?\W*$", re.I)
_NOT_AN_ORG = re.compile(r"^(free|legit|real|safe|secure|live|available|true|right|correct|possible|ok|okay|good|new|expensive|cheap|"
                         r"automated|recorded|private|confidential|human|working|open|closed|english|american|british)$", re.I)


def wrong_place(text):
    """-> what to say to someone who has taken us for another business, or None. "Is this Amazon?" names who they were
    after; "track my order", "I need a dentist appointment", "balance check code" are things we plainly don't do."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    v = _values()
    brand = v["brand"]
    if not t or len(t) > 200 or not brand:
        return None
    what = "we make an AI receptionist for businesses"
    m = _OTHER_ORG.search(t) or _IS_THIS_NAME.match(t) or _IS_THIS_KNOWN.match(t)
    org = (m.group("org") or "").strip(" .?!") if m else ""
    if org and org == org.lower():                       # as a caller's words arrive: "amazon", "hbl"
        org = org.upper() if len(org) <= 3 else org.title()
    if org and brand.lower() not in org.lower() and not _NOT_AN_ORG.match(org) \
            and not re.match(r"(?i)(you|your|this|the team|us|here|it|me|my|our)\b", org):
        return f"No, this is {brand}: {what}, so I can't help with {org} here."
    if _WRONG_PLACE.search(t) and not _NOT_OURS.search(t):
        return (f"That's not something I can help with here: this is {brand}, and {what}. If you were dealing with a "
                f"business that uses {brand} on its website, it's best to contact that business directly.")
    if _NOT_OURS.search(t):
        return f"I can't help with that here: this is {brand}, and {what}."
    return None


_PLANS_ASKED = re.compile(r"\b(what|which)( are| kind of| sort of)?( the| your)? (pricing )?(plans|packages|tiers|subscriptions)\b|"
                          r"\b(your|the|available|different) (pricing )?(plans|packages|tiers)\b\W*$|"
                          r"\b(plans|packages|tiers) (do|have|are) (you|there|available)\b|"
                          r"^\W*(the |your )?(pricing )?(plans|packages)( please| pls)?\W*$", re.I)


_AT_THE_RATE = re.compile(r"\b(at )?the rate( of)?\b", re.I)     # "@" said out loud: "name at the rate gmail dot com"


def price_asked(text):
    """'How much is it?', 'what plans do you offer?': the live price list answers (pricing.py our_plans). Not an
    email address read out ("my email is sam at the rate gmail dot com")."""
    t = text or ""
    if re.search(r"\be-?mail\b", t, re.I):
        t = _AT_THE_RATE.sub(" ", t)
    return bool(_PRICE_ASKED.search(t) or _PLANS_ASKED.search(t))


# "I didn't get that, could you elaborate?", "explain it in simple words", "what do you mean?": the last answer didn't
# land. Said again another way, never passed to the team as if it were a question we can't answer.
_EXPLAIN = re.compile(
    r"\b(elaborat\w+|explain\w*|clarif\w+|simplif\w+|break (it|that|this) down)\b|"
    r"\bin (simple|simpler|plain|other|easy|layman'?s?) (words|terms|english|language)\b|"
    r"\b(did ?n'?t|didnt|do ?n'?t|dont|did not|do not|could ?n'?t|couldnt|can'?t|cannot|still don'?t) (quite |really |fully )?"
    r"(get|understand|understood|follow|catch) (you|it|that|this|what|any|a word)\b|"
    r"\b(did ?n'?t|didnt|do ?n'?t|dont|did not|do not|still don'?t) (quite |really |fully )?(understand|follow)\b|"
    r"\b(not|isn'?t|wasn'?t) (very |really |that |so )?clear\b|\bwhat (do|did) (you|u) mean\b|\bi'?m (confused|lost)\b|"
    r"\b(that|this|it) (is|'?s|was) confusing\b|\b(tell|say) (me |us )?(a bit |a little |some |something )?more\b|"
    r"\bmore (detail|details|info|information)\b|\bsay (it|that) (again )?(another|a different) way\b", re.I)

EXPLAIN = [
    "Of course. Put simply, {brand} is an AI receptionist for your business. You give it your website address and it "
    "learns your services, prices and opening hours from it. From then on it answers your customers on your website "
    "chat and on your phone, day and night, takes their details and sends them to you. Would you like to hear how you "
    "set it up, or what it costs?",
    "Sure. There are three steps. One: you enter your website address and {brand} reads it. Two: you check the answers "
    "it has written and correct anything you like. Three: you add it to your website, and on the Pro plan to your "
    "phone number, and it starts answering your customers. Would you like to hear what it costs?",
]
EXPLAIN_HUMAN = ("I may not be explaining it well, and I'd like you to get a proper answer. Would you like someone from "
                 "the team to call you and walk you through it?")
# nothing we know matches what was said: say what we CAN help with, before a call back is offered
CLARIFY = ("Sorry, I didn't quite follow that. I can tell you how {brand} works, what it costs or how to set it up. Which would help?")
_WHAT_IT_DOES = re.compile(r"^\W*(the first( one)?|what (it|reyoz|that) does|what (do )?you do|the first option)\W*$", re.I)


def asks_to_explain(text):
    """'Could you elaborate?', 'I didn't understand': about the product in general, not one named topic."""
    t = text or ""
    return bool(_EXPLAIN.search(t)) and not price_asked(t) and topic(t) in (None, "how_it_works")


def explain(n):
    """The nth plainer explanation of the product (0, 1), or None when both have been given. -> text"""
    return EXPLAIN[n].replace("{brand}", config.BRAND_NAME) if 0 <= n < len(EXPLAIN) else None


def picked_what_it_does(text):
    return bool(_WHAT_IT_DOES.match(text or ""))


def about_here(text):
    """'Is this call recorded?', 'who can see this chat?': about the conversation they're in, not the product."""
    return bool(_THIS_CHAT.search(text or ""))


# "can I cancel any time?", "is there a cancellation fee?": the terms, whatever else is going on in the conversation
CANCEL_TERMS = re.compile(r"\bcancel\w*\b.{0,25}\b(any ?time|whenever|later|fees?|policy|charges?|notice|penalt\w+|easily|if i\b)|"
                          r"\b(fees?|penalt\w+|charges?|notice)\b.{0,20}\bcancel\w*", re.I)


def in_passing(key, text):
    """A topic that's only about the product while nothing else is going on in the conversation: "I want to cancel"
    after leaving their details is about those details, and "what's the next step?" after an enquiry is about the
    enquiry. -> True when the words alone don't say it's about a plan or signing up."""
    if key == "cancel":
        return not (_OF_THE_PLAN.search(text or "") or CANCEL_TERMS.search(text or ""))
    return key == "signup" and bool(re.search(r"\bnext\b|\bwhat (do|should) (i|we) do\b", text or "", re.I))


def named_currency(text):
    """'what's the price in pounds?' -> "gbp"; '…in dollars?' -> "usd"; else None (the visitor's own)."""
    t = text or ""
    if re.search(r"\b(pounds?|gbp|sterling|quid)\b|£", t, re.I):
        return "gbp"
    if re.search(r"\b((us |american )?dollars?|usd|bucks)\b|\$", t, re.I) \
            and not re.search(r"\b(australian|canadian|new zealand|singapore|hong kong)\s+dollars?\b", t, re.I):
        return "usd"
    return None


def ensure():
    """Start-up: our own business's Answer Bank has the current product answers (new ones added, reworded ones
    updated; anything the platform admin edited, hid or deleted is left as it is). -> entries changed."""
    from app.models import db
    from app.services.brain import bank
    key = config.SITE_AGENT_KEY
    t = db.tenants.find_one({"public_key": key}, {"_id": 1}) if key else None
    if not t:
        return 0
    have = {d["template_key"]: d for d in db.answer_bank.find(
        {"tenant_id": t["_id"], "template_key": {"$regex": f"^{PREFIX}"}},
        {"template_key": 1, "answer": 1, "questions": 1, "pack_questions": 1, "source": 1})}
    want = {e["template_key"]: e for e in entries()}
    same = set(have) == set(want) and all(
        (have[k].get("source") == "owner" or have[k]["answer"] == want[k]["answer"])
        and have[k].get("pack_questions", have[k].get("questions")) == want[k]["questions"] for k in want)
    return 0 if same else bank.rebuild_bank(t["_id"])


def ensure_in_background():
    """Start-up: ensure() off the request path, since new wording has to be embedded. Until it's done the earlier
    answers are given; a failure is printed and never stops the app."""
    import threading

    def run():
        try:
            from app.models import db
            from app.services import own_site_model
            from app.services.brain import bank
            from app.utils import embed
            n = ensure() + bank.refresh_reworded()
            t = db.tenants.find_one({"public_key": config.SITE_AGENT_KEY}, {"_id": 1}) if config.SITE_AGENT_KEY else None
            if t:
                own_site_model.rank(t["_id"], embed.embed_one("warm up"))      # trained now, not on a visitor's message
            if n:
                print(f"[own_site] {n} of our own product answers brought up to date")
        except Exception as e:      # noqa: BLE001
            print(f"[own_site] couldn't refresh our product answers: {e!r}")
    threading.Thread(target=run, name="own-site-answers", daemon=True).start()
