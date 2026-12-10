"""Words for the search pages (app/api/guides.py): one page per industry, comparison guides and blog articles.

Written to be genuinely useful to the business owner reading them, about what the product really does. No
invented statistics or customer quotes. `{brand}` is filled in with config.BRAND_NAME. Bump a page's
`updated` date when you change its words: the sitemap and IndexNow use it to tell search engines.

Product facts in the articles match what the site's own assistant says (app/own_site.py: channels, languages,
calendars, data, HIPAA, what it can't do). Prices are never typed in: an article writes {plans_table} (every plan, in
dollars and pounds) or {price_from} ("from $99 a month ...") and {intro} (the first-month discount), filled from the
live plans when the page is shown. A post's `topic` puts it under a heading on /blog; `related` (and an industry's
`guides`) are 'blog/<slug>', 'compare/<slug>' or 'industry/<slug>' links shown as cards.
"""
from datetime import date

NEW = date(2026, 12, 6)     # the questions-answered articles, and the industry pages that link to them
NEW2 = date(2026, 12, 8)    # buyer questions, plumbers, HVAC, electricians, dental practices and salons
NEW3 = date(2026, 12, 8)    # roofing: ice dams, starting out, maintenance plans, home sales, flat roofs, solar, chimneys, permits
NEW4 = date(2026, 12, 9)    # search-console keyword targeting: electricians, plumbers, salons, roofers, comparisons, AI receptionist guide
NEW5 = date(2026, 12, 10)   # roofing buyer questions that support the roofer page: cost, example calls, worth it, switching

# when the home page and index pages last changed (sitemap lastmod)
HOME_UPDATED = NEW4

# ---------- industries: /ai-receptionist-for-<slug> ----------

INDUSTRIES = {
    "roofers": {
        "name": "Roofers", "updated": NEW4, "guides": ['blog/ai-receptionist-roofing-example-calls', 'blog/roofing-answering-service-cost', 'blog/is-ai-receptionist-worth-it-roofers',
                  'blog/will-homeowners-talk-to-ai-receptionist', 'blog/switch-roofing-answering-service-to-ai', 'blog/ai-virtual-assistant-for-roofers',
                  'blog/roofing-answering-service-faq', 'blog/roofing-sales-funnel', 'blog/roofing-missed-call-revenue-worksheet',
                                                       'blog/after-hours-roofing-leads-revenue', 'blog/roofing-lead-audit-call-your-own-company', 'blog/what-is-a-roofing-phone-call-worth',
                                                       'blog/how-roofers-get-more-leads', 'blog/roofing-answering-service-vs-ai-receptionist',
                                                       'blog/emergency-roof-tarp-leak-dispatch-workflow', 'blog/commercial-vs-residential-roofing-phone-intake',
                                                       'blog/hail-damage-roof-calls', 'blog/google-local-services-ads-roofers', 'blog/roofing-seo-local-search',
                                                       'blog/roof-repair-or-replace-conversation', 'blog/gutter-company-calls', 'blog/ice-dam-calls-roofers',
                                                       'blog/flat-roof-questions', 'blog/starting-a-roofing-company', 'blog/answering-service-for-roofers', 'blog/roof-leak-call-script',
                                                       'blog/storm-season-playbook-roofers', 'blog/roofing-price-questions',
                                                       'blog/google-business-profile-for-roofers', 'blog/get-more-roofing-reviews',
                                                       'blog/roofing-website-that-gets-calls', 'blog/qualify-roofing-leads-on-the-phone'],
        "seo_title": "Roofing Answering Service & AI Receptionist for Roofers",
        "title": "AI receptionist & 24/7 roofing answering service",
        "description": "A 24/7 roofing answering service and AI receptionist built for roofing companies. {brand} answers calls and "
                       "website chats while you're up a ladder, quotes from your price list, books inspections and puts leaks through to you.",
        "kicker": "For roofing and gutter companies",
        "lead": "You can't answer the phone from a roof. {brand} works as your 24/7 roofing answering service and AI receptionist: it "
                "picks up every call and website chat, answers from your own prices and service area, books the inspection and sends you the job.",
        "missed": [
            ("You're on a roof or driving between jobs", "The phone goes unanswered, and a homeowner with a leaking ceiling calls the next roofer on Google."),
            ("Storm nights bring a flood of calls", "Everyone wants a callback at once, and the ones you can't reach first are gone by morning."),
            ("Quote requests arrive after hours", "Website visitors ask about prices at 9pm. Without an answer, they shortlist someone else."),
        ],
        "handles": ["How much a gutter clean or roof repair usually costs, from your own price ranges",
                    "Whether you cover their town or ZIP code", "Free quotes, inspections and how long a quote takes",
                    "Shingle, tile, metal and flat roofs, fascia, soffits and chimneys", "Insurance and storm-damage work",
                    "Warranties and certifications you list"],
        "convo": [("c", "Hi, do you do gutter repairs in Denver? One's hanging off."),
                  ("a", "We do, and Denver is in our area. Most gutter repairs are $150 to $450, confirmed when we see it. "
                        "Can I take your name, number and ZIP code to book a visit?"),
                  ("c", "Sam Jones, 80211, (303) 555-0123."),
                  ("a", "Thanks Sam. I've sent that to the team and they'll confirm a time with you today.")],
        "urgent": "A leak through the ceiling or storm damage is treated as urgent: {brand} gives simple safety advice "
                  "(move valuables, catch drips, keep away from wet outlets and wiring), takes the address and puts the call straight "
                  "through to your on-call phone, or sends you an urgent alert right away.",
        "extra": """
<h2>What the roofing answering service includes</h2>
<ul class="ticks"><li>Every call answered 24/7 with your company name, including nights, weekends and storm surges</li>
<li>Website chat on your site, with the same answers as your phone line</li>
<li>Price questions answered from your own ranges, and only those</li>
<li>Your service area checked by town or ZIP code before anything is booked</li>
<li>Inspections booked into free slots in your Google Calendar</li>
<li>Your own qualifying questions, such as roof age, leak now or insurance claim</li>
<li>Active leaks and storm damage put through to your on-call phone</li>
<li>An email for every new lead, with the details and a summary, plus every transcript and call recording in your dashboard</li></ul>
<h2>Voicemail, a live answering service or {brand}</h2>
<table class="cmp"><thead><tr><th></th><th>Voicemail</th><th>Live answering service</th><th>{brand}</th></tr></thead><tbody>
<tr><td>A call at 2 a.m.</td><td>A message, if they leave one</td><td>Answered, sometimes at a higher rate</td><td>Answered</td></tr>
<tr><td>Ten callers after a storm</td><td>The mailbox fills up</td><td>Callers may queue</td><td>Every caller answered at once</td></tr>
<tr><td>"Roughly what does it cost?"</td><td>No answer</td><td>Usually a message for you</td><td>Answered from your price ranges</td></tr>
<tr><td>Booking the inspection</td><td>No</td><td>Varies by service</td><td>Booked into your calendar</td></tr>
<tr><td>Website chat</td><td>No</td><td>Usually a separate product</td><td>The same assistant</td></tr>
<tr><td>Pricing</td><td>Free</td><td>Often per minute or per call</td><td>A flat monthly plan</td></tr>
<tr><td>Languages</td><td>Any</td><td>Some offer Spanish</td><td>English only for now</td></tr></tbody></table>
<p>More detail: <a href="/blog/roofing-answering-service-vs-ai-receptionist">roofing answering service vs AI receptionist</a> and
<a href="/blog/ai-receptionist-roofing-example-calls">six example roofing calls</a>.</p>
<h2>What the roofing answering service costs</h2>
{plans_table}
<p>Phone answering is on the Business plan: you keep your number and forward the calls you want covered to your assistant's
number. There's no setup fee and no contract, and your first month is {intro}% off. See
<a href="/blog/roofing-answering-service-cost">how roofing answering services are priced</a>.</p>
""",
        "faq": [("How is {brand} different from a traditional roofing answering service?", "Generic call centers charge per minute, put storm callers on hold and just say someone will call back. {brand} is an AI roofing answering service built around your own price ranges, service-area ZIP codes, Google Calendar inspection slots and active-leak transfers for a fixed monthly plan."),
                ("Will it give homeowners the wrong price?", "No. It only quotes from the price ranges you set, always says the final "
                 "price is confirmed after an inspection, and if a customer names a price outside your range it passes them to you."),
                ("Can it book roof inspections?", "Yes. Connect your calendar and it offers real free slots, or it takes the details "
                 "and your team confirms the time."),
                ("Does it know which areas we cover?", "Yes. You list your towns and ZIP codes (or a radius) and it checks every "
                 "inquiry against them before booking."),
                ("What if a customer wants to talk to a person?", "It hands the conversation to your team and tells the customer "
                 "when to expect a reply. You can take over a live chat from your phone."),
                ("What happens when a homeowner calls with an active leak at night?", "{brand} treats it as urgent: it gives the safety "
                 "advice you approve, takes the address and puts the call through to your on-call phone, or sends you an urgent alert."),
                ("Can it handle lots of calls after a hailstorm?", "Yes. It answers website chats side by side and several phone calls at "
                 "once, so homeowners don't hear a busy tone; every lead is taken down the same way."),
                ("Do I have to change my phone number?", "No. You keep your number and forward calls to {brand}, for example only the "
                 "ones you miss, when you're busy or after hours."),
                ("Does it work with my roofing CRM?", "Not directly yet. Leads reach you by email and in your dashboard, where you can "
                 "export them as a CSV file; bookings sync with Google Calendar."),
                ("How much does it cost for a roofing company?", "A fixed monthly price, {price_from}, with {intro}% off your first "
                 "month, no setup fee and no contract. You can set it up and test it free before you pay."),
                ("Does it speak Spanish?", "Not yet. {brand} answers in English only, on calls and in chat.")],
    },
    "plumbers": {
        "name": "Plumbers", "updated": NEW4, "guides": ['blog/how-plumbers-get-more-calls', 'blog/plumbing-emergency-call-triage', 'blog/plumbing-price-questions-on-the-phone',
                                                         'blog/water-heater-replacement-questions', 'blog/sewer-line-drain-questions',
                                                         'blog/google-local-services-ads-calls', 'blog/after-hours-answering-options', 'blog/forward-calls-to-ai-receptionist'],
        "seo_title": "AI Receptionist for Plumbers & 24/7 Plumbing Answering Service",
        "title": "AI receptionist for plumbers",
        "description": "An AI receptionist for plumbers and 24/7 plumbing answering service. {brand} answers calls and chats, "
                       "triages burst pipes and leaks, quotes your rates, books service calls and sends you every lead.",
        "kicker": "For plumbers and plumbing contractors",
        "lead": "Plumbing calls don't wait for you to finish the job you're on. {brand} works as an AI receptionist for plumbers and "
                "24/7 plumbing answering service: it answers right away, triages urgent leaks, books routine jobs and gets emergencies to you in seconds.",
        "missed": [
            ("Your hands are full, literally", "Under a sink or in a crawl space, you can't take a call, and the customer calls the next plumber."),
            ("Emergencies come at night", "A burst pipe at 11pm needs an answer now, not a voicemail you hear at 7am."),
            ("Small jobs clog your day", "Questions about service call fees and availability take time you could spend on paid work."),
        ],
        "handles": ["Service call fees and hourly rates, from your own price list", "Leaks, clogged drains, faucets, toilets and showers",
                    "Water heater and heating questions you choose to answer", "Whether you cover their area",
                    "Booking routine jobs into your calendar", "Business hours and emergency availability"],
        "convo": [("c", "Water is coming through my kitchen ceiling!"),
                  ("a", "Sorry to hear that. If you can, turn off the water at the main shut-off valve (often near the water heater "
                        "or where the line comes in) and keep away from any wet outlets. What's your address? I'm getting you through to our plumber now."),
                  ("c", "1420 Park Avenue, 80218."),
                  ("a", "Thanks. I've marked this urgent and the plumber has your details. Please keep your phone close.")],
        "urgent": "Burst pipes, leaks through ceilings and no water are flagged urgent. {brand} gives the basic safety steps you "
                  "approve (main water shut-off, electrical safety), takes the address and number, and puts the call through to your on-call phone "
                  "or sends you an instant alert.",
        "faq": [("How is {brand} better than a traditional plumbing answering service?", "A traditional call center charges per minute and only takes a message. An AI receptionist for plumbers quotes your callout fees and guide ranges, checks ZIP codes, books Google Calendar slots and puts true burst-pipe emergencies straight through to your on-call phone."),
                ("Will it tell people to do repairs themselves?", "No. It only gives the safety steps you approve, like finding "
                 "the main water shut-off, and never attempts DIY advice beyond that."),
                ("Can it tell a dripping faucet from a burst pipe?", "Yes. You decide what counts as urgent, and it asks the right "
                 "questions before deciding whether to wake you."),
                ("Can it book routine plumbing jobs directly?", "Yes. Connect Google Calendar so it offers real free slots, or collect the caller's name, number, address and issue so your team confirms the time."),
                ("Do I have to change my business phone number?", "No. Keep your existing number and forward calls you miss, after-hours calls, or busy-line calls straight to {brand}."),
                ("Does it work on my website and my phone line?", "Yes. It answers your website chat, can speak with callers in "
                 "the browser, and with a phone number connected it answers real calls."),
                ("How much does an AI receptionist for plumbers cost?", "Plans start {price_from} with {intro}% off your first month, no setup fees and no lock-in contract."),
                ("How long does it take to set up?", "About ten minutes. It reads your website to learn your services and prices, "
                 "then you check its answers before it goes live.")],
    },
    "electricians": {
        "name": "Electricians", "updated": NEW4, "guides": ['blog/how-electricians-get-more-leads', 'blog/electrical-emergency-calls', 'blog/ev-charger-installation-questions', 'blog/electrical-panel-upgrade-questions',
                                                             'blog/google-local-services-ads-calls', 'blog/stop-missing-calls-on-the-job', 'blog/forward-calls-to-ai-receptionist'],
        "seo_title": "AI Receptionist for Electricians & Electrical Answering Service",
        "title": "AI receptionist for electricians & electrical contractors",
        "description": "An AI receptionist for electricians and 24/7 electrician answering service. {brand} answers electrical "
                       "calls and website chats, quotes from your rates, books jobs and forwards power-loss emergencies straight to you.",
        "kicker": "For electricians and electrical contractors",
        "lead": "Working on a live circuit isn't the moment to answer the phone. {brand} acts as your AI receptionist for electricians "
                "and 24/7 electrician answering service: it takes the call, answers everyday questions from your approved rates and books the job.",
        "missed": [
            ("You're mid-install", "Stopping to answer means losing your place, so calls go unanswered and customers move on."),
            ("Quote requests pile up", "EV chargers, rewiring and panel upgrades all start with the same questions."),
            ("Power cuts don't keep office hours", "Customers with no power want someone now, whatever the time."),
        ],
        "handles": ["Prices for common jobs like outlets, lighting and panel upgrades, from your ranges",
                    "EV charger and rewiring inquiries", "Electrical inspections and safety checks",
                    "Which areas you cover", "Your availability and booking a visit", "Licenses and certifications you list"],
        "convo": [("c", "How much to fit an EV charger?"),
                  ("a", "Most home EV charger installs are within the range on our price list, and the exact price depends on "
                        "your electrical panel and wire run, so we confirm it after a quick site visit. Shall I book one?"),
                  ("c", "Yes please, next week."),
                  ("a", "I have Tuesday at 10am or Thursday at 2pm. Which suits you?")],
        "urgent": "No power, burning smells or sparking outlets are urgent. {brand} tells the caller to shut off the main "
                  "breaker if it's safe and to call 911 if there's fire or smoke, then puts the call through "
                  "to you right away.",
        "faq": [("How does an electrician answering service handle emergency power-loss calls?", "{brand} identifies urgent keywords like power loss, burning smells, tripped main breakers or sparking outlets, shares the safety wording you approve, takes the address and transfers the call to your on-call electrician immediately."),
                ("Does {brand} work for both residential and commercial electrical contractors?", "Yes. You list your commercial and residential electrical services, service-area ZIP codes, license numbers and price ranges, and it qualifies callers before booking site visits."),
                ("Will it give electrical advice?", "Only the safety steps you approve, like shutting off the main breaker. It never "
                 "talks customers through repairs."),
                ("Can it quote EV charger installs and panel upgrades?", "It gives the price range you set and explains that the final price follows a "
                 "survey, then books the survey."),
                ("Do I have to change my business phone number?", "No. Forward unanswered, busy or after-hours calls from your existing line to {brand} so you pick up when you're free and never bleed calls on a job."),
                ("Can my team see every inquiry?", "Yes. Every chat, call and lead is in your dashboard, and you get an email for each "
                 "new lead."),
                ("How much does an AI receptionist for electricians cost?", "Plans start {price_from} with {intro}% off your first month, no per-minute surprise fees and no contract."),
                ("What if it doesn't know an answer?", "It says it will check with the team, takes the customer's details and adds "
                 "the question to your list so you can teach it the answer once.")],
    },
    "hvac": {
        "name": "Heating & air conditioning", "updated": NEW3, "guides": ['blog/hvac-no-heat-no-cool-call-script', 'blog/hvac-seasonal-call-rush', 'blog/hvac-maintenance-agreements', 'blog/heat-pump-questions-hvac',
                                                                           'blog/google-local-services-ads-calls', 'blog/after-hours-answering-options', 'blog/ai-receptionist-emergencies-angry-callers'],
        "title": "AI receptionist for HVAC and heating companies",
        "description": "A 24/7 AI receptionist for HVAC, heating and air conditioning companies. {brand} answers calls and "
                       "chats, books servicing, handles breakdowns and sends you every lead.",
        "kicker": "For HVAC, heating and air conditioning companies",
        "lead": "When the heating fails in winter or the air con dies in a heatwave, customers call whoever answers first. "
                "{brand} makes sure that's you, day or night.",
        "missed": [
            ("Seasonal rushes overwhelm the phone", "The first cold snap or heatwave brings more calls than any office can answer."),
            ("Servicing reminders turn into phone tag", "Booking annual services takes calls back and forth that eat into your day."),
            ("Breakdowns happen at night", "A family with no heating doesn't want to leave a message."),
        ],
        "handles": ["Service and repair prices from your ranges", "Booking annual servicing and maintenance plans",
                    "Furnace, heat pump and air conditioning inquiries", "New installation quotes",
                    "Whether you cover their area", "What to check before you arrive"],
        "convo": [("c", "Our furnace stopped working and we have a baby at home."),
                  ("a", "I'm sorry, that's worrying. Is the furnace showing an error code or a blinking light? I'm marking this as a "
                        "priority and passing it to our on-call technician now. What's your address?"),
                  ("c", "4 Elm Court, 80220. The light is blinking three times."),
                  ("a", "Thanks. The technician has your details and the blink code, and will call you shortly.")],
        "urgent": "No heating with vulnerable people at home, gas smells or carbon monoxide alarms are handled as emergencies. "
                  "For gas or CO it always tells the caller to leave the building and call the gas emergency line first, then "
                  "alerts you.",
        "faq": [("Will it give gas safety advice?", "For a gas smell or CO alarm it always gives the official emergency steps "
                 "first. Beyond that it only says what you approve."),
                ("Can it book annual services?", "Yes, into your calendar's free slots, or it takes the details for your team to "
                 "confirm."),
                ("Can it handle a seasonal rush?", "Yes. It answers every caller and chat at the same time, so nobody waits on hold."),
                ("Does it sound robotic on the phone?", "It uses a natural voice you choose, keeps answers short and passes callers to "
                 "a person whenever they ask.")],
    },
    "dentists": {
        "name": "Dental practices", "updated": NEW3, "guides": ['blog/dental-new-patient-phone-calls', 'blog/dental-practice-missed-calls', 'blog/dental-after-hours-calls',
                                                                 'blog/ai-receptionist-dental-hipaa', 'blog/dental-cancellations-no-shows', 'blog/dental-membership-plan-questions', 'blog/will-callers-know-its-ai', 'compare/ai-receptionist-vs-hiring-a-receptionist'],
        "title": "AI receptionist for dental practices",
        "description": "An AI receptionist for dental practices that answers calls and website chats 24/7, explains treatments "
                       "and fees from your price list, books appointments and flags urgent cases to your team.",
        "kicker": "For dental practices and clinics",
        "lead": "Your front desk is busy with patients in the room. {brand} answers the phone and website chat at the same "
                "time, helps new patients, books appointments and passes urgent cases to your team.",
        "missed": [
            ("The front desk is serving patients", "Calls go unanswered while the front desk checks someone in, and new patients book elsewhere."),
            ("Patients look you up in the evening", "Questions about fees and new patient appointments come in after you close."),
            ("The same questions, all day", "Office hours, fees, parking and financing options take staff time."),
        ],
        "handles": ["Treatment and fee questions from your own price list", "New patient registration and appointments",
                    "Office hours, location and parking", "Payment plans and financing you offer",
                    "Cosmetic treatments like whitening and aligners", "Rescheduling requests for your team"],
        "convo": [("c", "Are you taking new patients? I need a check-up."),
                  ("a", "Yes, we are. A new patient check-up includes an exam and is listed on our fees page. Would you like "
                        "the first available appointment?"),
                  ("c", "Yes, something on a Saturday if possible."),
                  ("a", "I can take your name, number and preferred time, and the team will confirm your Saturday appointment.")],
        "urgent": "Severe pain, swelling or a knocked-out tooth are flagged urgent and passed to your team right away. "
                  "{brand} never gives clinical advice: it tells patients to call 911 for breathing difficulty or "
                  "spreading swelling, and otherwise gets them to your team fast.",
        "faq": [("Does it give clinical advice?", "No. It answers practical questions from your information and passes anything "
                 "clinical to your team."),
                ("Can it book new patients?", "Yes. It takes their details and booking preference, or books straight into your "
                 "calendar if connected."),
                ("Where is patient information kept?", "Conversations stay with your practice, run on our own servers and are "
                 "never used to answer another business's patients."),
                ("Can it explain our fees?", "Yes, from the fees you add, and it always says when a price depends on an exam.")],
    },
    "salons": {
        "name": "Salons & beauty", "updated": NEW4, "guides": ['blog/salon-questions-before-booking', 'blog/salon-answer-phone-while-with-client', 'blog/salon-late-night-bookings-no-shows', 'blog/salon-cancellation-policy-wording', 'blog/barbershop-phone-calls-walk-ins',
                                                                'blog/does-my-website-need-a-chatbot', 'blog/add-chat-to-your-website'],
        "seo_title": "AI Receptionist for Salons & Beauty Businesses",
        "title": "AI receptionist for salons and beauty businesses",
        "description": "An AI receptionist for salons, barbers and beauty clinics. {brand} answers salon phone calls and "
                       "after-hours website chats 24/7, explains treatment prices and patch tests, and books appointments.",
        "kicker": "For hair salons, barbers and beauty clinics",
        "lead": "You can't put down the scissors every time the phone rings. {brand} works as an AI receptionist for salons: it "
                "answers every call and chat, explains your treatments and prices, and fills your calendar while you work.",
        "missed": [
            ("You're with a client", "Answering mid-cut is rude to the client in the chair, and ignoring the call loses a booking."),
            ("Bookings happen late at night", "People browse treatments in the evening and book with whoever replies."),
            ("Price questions take up the day", "How much is a balayage, how long does it take, do you do patch tests?"),
        ],
        "handles": ["Service prices and durations from your list", "Booking, rescheduling and cancellations",
                    "Patch tests and consultations", "Hours and location",
                    "Gift cards and packages you offer", "Which stylist or therapist does what"],
        "convo": [("c", "How much is a full head of highlights?"),
                  ("a", "Full head highlights start from the price on our list, depending on hair length, and take about two and a "
                        "half hours. New color clients need a quick patch test 48 hours before. Shall I book that first?"),
                  ("c", "Yes, this week please."),
                  ("a", "I have Wednesday at 4pm or Friday at 11am for the patch test. Which works?")],
        "urgent": "Reactions after a treatment are passed straight to your team, with the client told to seek medical help if "
                  "they have swelling or difficulty breathing.",
        "faq": [("Can it take bookings into my calendar?", "Yes. With Google Calendar connected it offers real free slots, and you can "
                 "connect Outlook or Apple calendar feeds to check busy times and subscribe to new bookings."),
                ("Can it explain patch tests and cancellation policies?", "Yes, using your own policy, and it books the patch test before color appointments."),
                ("Can it replace a salon answering service or front desk?", "If you're a solo stylist or small salon without a full-time receptionist, {brand} answers calls while you're with clients and takes bookings 24/7. Larger salons use it to cover evening inquiries and busy periods."),
                ("Does it work with Instagram?", "It runs on your website. Put your website link in your Instagram bio and it "
                 "answers people who click through."),
                ("How much does an AI receptionist for salons cost?", "Plans start {price_from} with {intro}% off your first month, no setup fees and no contract."),
                ("Can I set my own tone?", "Yes. Choose friendly, professional or formal, and give the assistant its own name.")],
    },
}
INDUSTRY_ORDER = ["roofers", "plumbers", "electricians", "hvac", "dentists", "salons"]

STEPS = [("Paste your website", "It reads your pages and learns your services, prices, area and hours."),
         ("Check what it will say", "Go through its answers and fill any gaps. Nothing goes live until you're happy."),
         ("Add it to your website", "One line of code, or connect a phone number so it answers your calls too.")]

# ---------- comparison guides: /compare/<slug> ----------

COMPARE = {
    "ai-receptionist-vs-answering-service": {
        "updated": NEW4,
        "seo_title": "AI Receptionist vs Answering Service: Cost, Speed & Which Books More",
        "title": "AI receptionist vs answering service: which is right for your business?",
        "short": "AI receptionist vs answering service",
        "description": "An honest comparison of AI receptionists vs human answering services for small businesses: per-minute vs fixed monthly cost, pick-up speed, approved pricing, emergency call transfers and bookings.",
        "lead": "Both an AI receptionist and a traditional answering service stop you missing calls. They work very differently in cost, "
                "pick-up speed, price quoting and appointment booking—and the right choice depends on what your callers actually need.",
        "related": ["compare/ai-receptionist-vs-virtual-receptionist", "compare/ai-receptionist-vs-hiring-a-receptionist",
                    "blog/what-is-an-ai-receptionist", "blog/roofing-answering-service-vs-ai-receptionist"],
        "rows": [("Pick-up speed & busy times", "First ring, 24/7; handles multiple calls and unlimited chats at once", "Shared operators; callers wait on hold during storm surges or seasonal rushes"),
                 ("What it knows", "Your prices, service areas, hours and approved answers from your website", "A static greeting script; detailed questions go to a message"),
                 ("Bookings", "Books open slots into Google Calendar or takes structured details", "Usually writes a callback message for your office to schedule later"),
                 ("Emergencies", "Triages urgent issues and transfers to your on-call phone with whisper", "Follows escalation notes; often adds extra transfer/dispatch fees"),
                 ("Website chat", "Included from the same approved profile", "Usually a separate service or not offered"),
                 ("Pricing model", "A fixed monthly plan ({price_from})", "Base fee plus per-minute or per-call overages (higher in busy months)"),
                 ("Unusual situations", "Hands them to your team with full notes and transcript", "A trained human operator can use judgment"),
                 ("Consistency", "Quotes only your approved prices and rules every time", "Depends on which agent picks up that shift")],
        "body": """
<h2>How an answering service and an AI receptionist differ day to day</h2>
<p>A traditional telephone answering service routes your missed or after-hours calls to a pool of remote operators in a call center.
They answer in your business name, read a short greeting script, type a message ("John called about a repair, call him back"),
and email or text it to you.</p>
<p>An AI phone receptionist answers the call directly with natural voice software trained on your own website and approved answers.
Instead of just taking a message, it answers common price and service-area questions right away, checks whether the caller's ZIP
code is in your patch, books an inspection slot into Google Calendar, and forwards true emergencies straight to your mobile.</p>
<h2>Cost comparison: per-minute call centers vs. flat-rate AI</h2>
<p>Most human answering services look affordable on their starter tier because the base fee only includes 50 to 100 minutes a
month. Once calls run three minutes each, or after a storm week or summer AC rush doubles your call volume, overage charges of
$1.25 to $2.50+ per minute quickly turn a small plan into a surprise $400–$900 monthly bill—including minutes spent on telemarketers
and wrong numbers.</p>
<p>An AI receptionist charges a predictable monthly plan ({price_from}) with clear monthly allowances and no surprise overage bills
for nights, weekends or holidays. See <a href="/blog/ai-receptionist-cost">what an AI receptionist costs</a> for the full breakdown.</p>
<h2>Call quality, approved prices and what happens when it's unsure</h2>
<p>Callers hang up on answering services when they ask two straightforward questions—<em>"Do you cover 80211?"</em> and
<em>"Roughly what does a callout cost?"</em>—and the operator replies, <em>"I'm just the answering service, someone will call you
back tomorrow."</em></p>
<p>{brand} learns your services, hours, service areas and price ranges directly from your website, and you review every answer before
it goes live. It only quotes prices you've approved, never invents discounts, and if a caller asks something outside your approved
answers, it honestly offers a team callback and logs the question in your dashboard so you can teach it once.</p>
<h2>Handling evening calls, emergency dispatch and sudden spikes</h2>
<p>When a hailstorm hits or pipes freeze overnight, twenty customers can try calling in the same fifteen minutes. A call center with
shared agents puts callers on hold—and a homeowner with water dripping through a ceiling doesn't wait on hold. An AI call
receptionist picks up every caller simultaneously on the first ring, filters out routine quotes from genuine emergencies, gives
your approved safety advice, and transfers active leaks or power losses straight to your on-call phone with whisper screening.</p>
<h2>When a human answering service is still the better fit</h2>
<ul><li>Calls routinely involve long, emotional or legally sensitive intake (such as medical triage or complex legal disputes).</li>
<li>You want an operator to improvise case-by-case negotiations outside fixed policies.</li>
<li>You already get very few calls and prefer a human voice to simply take basic name-and-number notes.</li></ul>
<h2>When an AI receptionist wins</h2>
<ul><li>You're on tools, up a roof, or with a client and can't stop to answer the phone.</li>
<li>Most callers ask repeatable questions about price ranges, availability, service areas and booking an appointment.</li>
<li>You want website chat, browser calls and phone answering sharing the exact same prices and calendar.</li>
<li>You want every call recorded, transcribed and summarized cleanly without paying per-minute overages.</li></ul>
<h2>Questions to ask before you choose</h2>
<ul><li>What will my bill look like in my busiest month of the year, not a quiet week?</li>
<li>Does the service just take messages, or can it check my ZIP codes and book into my calendar?</li>
<li>How quickly do emergency calls reach my on-call phone at 11pm?</li>
<li>Can I read every transcript and listen to call recordings from my dashboard?</li></ul>
""",
        "faq": [
            ("Is an AI receptionist cheaper than a human answering service?",
             "Usually yes, especially in busy months. Answering services normally charge per minute or per call, whereas {brand} charges a predictable monthly plan ({price_from}) with zero setup fees."),
            ("Can an AI receptionist transfer urgent calls to a real person?",
             "Yes. With call forwarding set up, {brand} spots urgent issues like an active roof leak, burst pipe or no heating and puts those callers through to your on-call phone right away with whisper screening."),
            ("Will an AI receptionist handle website chat as well as phone calls?",
             "Yes. {brand} answers phone calls, browser voice calls and website chat from the same approved profile and price book, whereas answering services normally charge separately or only answer the phone."),
            ("Can I keep my existing business phone number?",
             "Yes. You keep your current phone number and set conditional forwarding so {brand} answers only missed, busy or after-hours calls—or every call on a dedicated line."),
            ("Do callers know they are speaking with an AI receptionist?",
             "Yes—{brand} is built to be transparent that it is a virtual assistant, while keeping a natural, clear voice and handing callers to a person whenever they ask."),
        ],
    },
    "ai-receptionist-vs-voicemail": {
        "updated": date(2026, 12, 6),
        "seo_title": "AI receptionist vs voicemail",
        "title": "AI receptionist vs voicemail: why callers hang up and what to do instead",
        "short": "AI receptionist vs voicemail",
        "description": "Why many callers won't leave a voicemail, what that costs a small business, and how an AI receptionist "
                       "answers, qualifies and books the job instead.",
        "lead": "Voicemail is free, but it asks the customer to do the work: wait for the beep, leave details, and hope you call "
                "back before they find someone else.",
        "rows": [("Customer experience", "Answered right away, questions answered", "Hear a greeting, leave a message, wait"),
                 ("Details taken", "Name, number, ZIP code and the job, every time", "Whatever the caller remembers to say"),
                 ("Urgent calls", "Recognized and put through to you", "Sit in the inbox until you listen"),
                 ("After hours", "Handled like office hours", "Wait until the morning"),
                 ("Your time", "Read a summary", "Listen to every message and call back")],
        "body": """
<h2>Why callers don't leave messages</h2>
<p>Someone with a problem usually wants an answer, not a callback. If they reach voicemail, the easiest next step is to try the
next business in their search results. You rarely find out it happened.</p>
<h2>What an AI receptionist does instead</h2>
<p>{brand} answers the call, answers the question from your own information, takes the details in a consistent format and
either books the job or sends it to you as a ready-to-go lead. Urgent calls are put through to your phone right away.</p>
<h2>Keep voicemail as a backup</h2>
<p>You don't need to remove voicemail. Many businesses forward calls they can't answer to {brand} after a few rings, so they
still pick up when they're free.</p>
""",
        "faq": [
            ("Do I have to give up my existing business phone number?",
             "No. You can keep your existing number and forward calls to {brand} only when you can't pick up, after hours, or after a few rings."),
            ("What happens if a caller wants to leave an urgent message at night?",
             "{brand} captures their name, number, address and what happened, gives practical safety advice if needed, marks the lead urgent, emails you immediately and can forward to your on-call number."),
            ("Can customers just hang up if nobody answers voicemail?",
             "Yes—with voicemail, a caller who wants an immediate price or inspection time often calls the next company on Google. Answering live stops that leak."),
        ],
    },
    "ai-receptionist-vs-hiring-a-receptionist": {
        "updated": NEW,
        "seo_title": "AI receptionist vs hiring a receptionist",
        "title": "AI receptionist vs hiring a receptionist: cost, cover and when you need a person",
        "short": "AI receptionist vs hiring a receptionist",
        "description": "Hire a receptionist or use an AI receptionist? An honest comparison of cost, hours, cover, training and the jobs only a person can do.",
        "lead": "A good receptionist is worth their weight in gold. The question for most small businesses is whether the phone "
                "and website alone justify a full-time wage, and what happens to the calls outside their hours.",
        "related": ["blog/ai-receptionist-cost", "blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-virtual-receptionist"],
        "rows": [("Cost", "A fixed monthly plan", "A wage plus payroll taxes, paid time off, benefits, equipment and recruiting"),
                 ("Hours", "24/7, including nights, weekends and holidays", "Their working hours; evenings and weekends cost extra"),
                 ("Calls at once", "Several calls and any number of chats together", "One call at a time; the rest ring or wait on hold"),
                 ("Sick days and vacations", "None", "Someone has to cover, or calls go to voicemail"),
                 ("Getting started", "About ten minutes, learning from your website", "Recruiting, then weeks of learning your business"),
                 ("Judgement and empathy", "Follows your answers; hands difficult calls to your team", "Reads the situation and adapts"),
                 ("Other work", "Calls and website chat only", "Greets visitors, does admin, chases payments, orders stock"),
                 ("Website chat", "Included", "Usually not, or only in their hours")],
        "body": """
<h2>The real cost of hiring</h2>
<p>The salary is only part of it. Add payroll taxes, paid time off, health and retirement benefits, a desk, a phone, software, the
time it takes to recruit and train, and someone to cover lunch breaks, vacations and sick days. Then look at the hours: a
receptionist working nine to five covers about a quarter of the week. Calls at 7am, 7pm and on Sundays still go to voicemail.</p>
<p>An AI receptionist like {brand} costs {price_from}, answers every hour of every day, and takes several calls and
any number of website chats at once. See <a href="/blog/ai-receptionist-cost">what an AI receptionist costs</a> for the plans.</p>
<h2>When hiring a person is the right call</h2>
<ul><li>People walk in: a reception desk, a showroom, a waiting room.</li>
<li>Most calls need judgment: complaints, negotiations, upset or vulnerable callers.</li>
<li>The role is bigger than the phone: admin, invoicing, scheduling crews, chasing suppliers.</li>
<li>Your callers expect a familiar voice who knows them by name.</li></ul>
<h2>When an AI receptionist is the better fit</h2>
<ul><li>You're out on jobs and the phone rings while your hands are full.</li>
<li>Most calls are the same questions: prices, areas, availability, booking.</li>
<li>Lots of inquiries come in the evening and at weekends.</li>
<li>You can't justify a full-time wage for the phone alone.</li></ul>
<h2>Many businesses use both</h2>
<p>An AI receptionist doesn't have to replace anyone. It's often there for the calls and chats your team can't get to:
before opening, after closing, at lunch, or when the line is busy. Your receptionist handles the conversations that need a person,
and {brand} hands those over with the customer's details already taken.</p>
""",
        "faq": [
            ("Can {brand} work alongside an existing office manager or receptionist?",
             "Yes. Many businesses set up call forwarding so their office team picks up first during business hours, and {brand} catches overflow, lunch breaks, evenings and weekends."),
            ("What if two or three customers call at the exact same time?",
             "Unlike a single front-desk phone line, {brand} answers multiple calls and unlimited website chats at once without putting callers on hold."),
            ("How long does onboarding take compared to hiring?",
             "About ten minutes: paste your website URL, review the draft profile and prices, and go live when you're ready."),
        ],
    },
    "ai-receptionist-vs-virtual-receptionist": {
        "updated": NEW4,
        "seo_title": "AI Receptionist vs AI Virtual Receptionist: Key Differences",
        "title": "AI receptionist vs virtual receptionist: what's the difference?",
        "short": "AI receptionist vs virtual receptionist",
        "description": "What is an AI virtual receptionist vs a human virtual receptionist? Compare how both work on pricing, 24/7 hours, calendar bookings and call handling.",
        "lead": "The names sound alike, and many people search for an \"AI virtual receptionist\" when they mean automated software. "
                "Here is how a human virtual receptionist compares with an AI receptionist on cost, speed and bookings.",
        "related": ["blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-answering-service", "blog/ai-receptionist-cost"],
        "rows": [("Who answers", "Software, in your business's name", "A person at an answering company, in your business's name"),
                 ("Hours", "24/7 on every plan", "Set hours; nights and weekends often cost more"),
                 ("Pricing", "A fixed monthly plan ({price_from})", "Usually per minute or per call, with monthly minimums"),
                 ("Busy times", "Answers several calls and chats at once", "Callers may wait while agents are busy"),
                 ("What it knows", "Your prices, area and answers, from your website and your approved answers", "A script you provide"),
                 ("Bookings", "Books into your calendar or takes the details", "Depends on the service; often takes a message"),
                 ("Website chat", "Included", "Usually a separate product"),
                 ("Unusual calls", "Hands them to your team", "A person can use judgment")],
        "body": """
<h2>What people mean by an "AI virtual receptionist"</h2>
<p>Traditionally, a <strong>virtual receptionist</strong> meant a remote human agent at a call center answering calls for several
businesses at once. Today, when business owners search for an <strong>AI virtual receptionist</strong>, they are usually looking for
conversational AI software that answers business phone lines and website chats automatically—without per-minute call center fees.</p>
<h2>How a human virtual receptionist works</h2>
<p>You forward your calls to an answering company. One of their receptionists picks up in your business's name, follows a
script you've agreed, takes a message or books an appointment, and sends you the details. You pay for their time, usually by the
minute or by the call.</p>
<h2>How an AI receptionist works</h2>
<p>You forward your calls (or the ones you miss) to the AI phone receptionist. It answers right away, understands what the caller
wants, answers from information you've approved, checks their ZIP code, books an inspection slot or takes the lead details. It also
answers your website chat. See <a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is</a> for the full walkthrough.</p>
<h2>Which to choose</h2>
<p><strong>A human virtual receptionist</strong> suits businesses whose calls often need a human touch: sensitive conversations,
complicated intake, or callers who need a lot of reassurance.</p>
<p><strong>An AI receptionist</strong> suits businesses whose calls are mostly the same questions (prices, areas, availability,
booking) and who get inquiries at all hours. It costs the same at 3am as at 3pm, and every caller gets the same accurate answer.</p>
<h2>Questions to ask either provider</h2>
<ul><li>What does it cost in a busy month, not an average one?</li><li>What happens to a call when everyone is busy?</li>
<li>Can I read or listen to every conversation?</li><li>How do urgent calls reach me?</li>
<li>Is there a contract or a cancellation fee?</li></ul>
<p>With {brand} there's no contract and no setup fee: you set it up and test it free, and pay only when it goes live.</p>
""",
        "faq": [
            ("Is an AI virtual receptionist the same as an AI receptionist?",
             "Yes—both terms generally describe AI software that answers phone calls and website chats 24/7 for a business, as opposed to a human remote receptionist billed per minute."),
            ("Will an AI receptionist make up prices a virtual receptionist wouldn't?",
             "With {brand}, prices and guarantees only come from the business profile and Answer Bank entries you approve—it won't invent numbers or agree discounts."),
            ("What happens when an AI receptionist encounters a difficult call?",
             "You can configure forwarding rules so complaints, existing job inquiries or repeated requests to speak to a person route straight to your phone or get flagged for a callback."),
        ],
    },
    "ai-chatbot-vs-live-chat": {
        "updated": NEW,
        "seo_title": "AI chat vs live chat for small businesses",
        "title": "AI chat vs live chat: which gets a small business more leads?",
        "short": "AI chat vs live chat",
        "description": "Live chat needs someone watching it; an AI chat assistant answers on its own. Which suits a small business, and how to get more leads from either.",
        "lead": "Both put a chat button on your website. The difference is who answers: you and your team, or an assistant that "
                "knows your business and answers on its own.",
        "related": ["blog/does-my-website-need-a-chatbot", "blog/add-chat-to-your-website", "blog/website-visitors-to-booked-jobs"],
        "rows": [("Who answers", "An AI assistant, from your approved answers", "You or your team"),
                 ("Reply time", "Seconds, at any hour", "Minutes when someone is free; nothing when you're closed"),
                 ("Evenings and weekends", "Answered", "An offline form, if anything"),
                 ("Your time", "Read the summaries and leads", "Someone watching the chat all day"),
                 ("Complex questions", "Hands them to your team with the details", "Handled by a person"),
                 ("Leads", "Takes name, number and the job every time", "Depends on who's answering")],
        "body": """
<h2>The problem with live chat for a small business</h2>
<p>Live chat works when someone is watching it. In a small business that's rarely true: you're on a job, with a customer, or
closed. A visitor who types a question and gets no reply in a minute or two usually leaves, and an "offline, leave a message" form
is just a contact form with a new look.</p>
<h2>What an AI chat assistant changes</h2>
<p>An AI assistant replies in seconds, day and night, using your own prices, service area and answers. It takes the visitor's
details, books the visit or sends you the lead, and hands the conversation to you when someone needs a person. With {brand} you
can also take over a live chat yourself from your phone.</p>
<h2>When live chat is enough</h2>
<p>If you have staff at a desk all day, low chat volume, and most chats need a human decision, live chat on its own can work well.</p>
<h2>The best of both</h2>
<p>Let the assistant answer first, every time, and step in when you want to. Customers get an instant answer, and you only spend
time on the conversations that need you. See <a href="/blog/does-my-website-need-a-chatbot">does my website need a chatbot?</a>
for how to decide.</p>
""",
        "faq": [
            ("Can visitors talk out loud in the website widget as well as type?",
             "Yes. With {brand}, visitors can chat by typing, dictate a message or speak live in the browser without installing an app."),
            ("Can I jump into an active AI chat myself?",
             "Yes. When a visitor asks for a person—or whenever you choose in your dashboard—you can claim the conversation and reply live."),
        ],
    },

    "ai-receptionist-vs-phone-menu": {
        "updated": NEW3,
        "seo_title": "AI receptionist vs phone menu (IVR)",
        "title": "AI receptionist vs a phone menu (IVR): which one do callers prefer?",
        "short": "AI receptionist vs phone menu",
        "description": "\"Press 1 for sales\" vs a receptionist that answers the question: how an AI receptionist compares with a phone menu (IVR) for small service businesses.",
        "lead": "A phone menu sorts callers; it doesn't help them. For a small business, most callers just want an answer, a price or "
                "a booking, and every extra button is a chance to hang up.",
        "rows": [("What the caller does", "Asks their question in their own words", "Listens to options and presses buttons"),
                 ("Answers questions", "Yes, from your approved answers", "No, only routes the call"),
                 ("Books appointments", "Into free slots in your calendar", "No"),
                 ("Urgent calls", "Recognized and put through to you", "Only if the caller picks the right option"),
                 ("When nobody's free", "Takes the details as a lead", "Voicemail"),
                 ("Setup", "Paste your website, check the answers", "Record prompts, design the tree")],
        "body": """
<h2>Where phone menus make sense</h2>
<p>Large organizations with many departments use menus to route calls to the right team. A small roofing, plumbing or dental
business rarely has departments; it has a few people who are busy. The menu just adds a step before voicemail.</p>
<h2>What callers do with menus</h2>
<p>Many callers press zero, choose the wrong option or hang up. Someone with a leak doesn't want to listen to five options. They
want a person, or something that acts like one, to say "I can help with that".</p>
<h2>What an AI receptionist does instead</h2>
<p>{brand} answers in plain conversation: the caller says what they need, and it answers from your approved information, books the
appointment or takes the details, and puts urgent calls through to the right phone using your forwarding rules. There's no menu of
departments or extensions; routing is based on what the call is about and your office hours.</p>
<h2>Can I keep my phone menu?</h2>
<p>Yes. Some businesses keep a simple menu and send one option, or unanswered calls, to {brand}. Most small businesses find they
don't need the menu at all.</p>
""",
        "faq": [
            ("What is an IVR phone menu?",
             "An interactive voice response system plays recorded options, such as 'press 1 for sales', and routes the call based on the button pressed. It doesn't answer questions."),
            ("Is an AI receptionist better than a phone menu for a small business?",
             "For most small service businesses, yes: callers ask in their own words and get an answer, a booking or a transfer, instead of navigating options that often end in voicemail."),
            ("Can {brand} route calls to different people?",
             "Yes. Your forwarding rules can send emergencies to an on-call phone and other calls to your office in office hours. There's no menu of departments or extensions."),
        ],
        "related": ["compare/ai-receptionist-vs-voicemail", "compare/ai-receptionist-vs-answering-service",
                    "blog/forward-calls-to-ai-receptionist", "blog/will-callers-know-its-ai"],
    },
    "ai-receptionist-vs-contact-form": {
        "updated": NEW3,
        "seo_title": "AI chat assistant vs website contact form",
        "title": "AI chat assistant vs a website contact form: which turns more visitors into jobs?",
        "short": "AI assistant vs contact form",
        "description": "Why website contact forms lose service-business leads, and how an AI chat assistant that answers questions and books appointments compares, with when to keep the form.",
        "lead": "A contact form asks visitors to wait for an answer. Most of them have a question now, and the next website in their "
                "search results is one tap away.",
        "rows": [("Visitor's question", "Answered on the spot from your prices and info", "Waits for your reply"),
                 ("Price and area questions", "Answered from your approved ranges and ZIP codes", "Visitor guesses, or leaves"),
                 ("Booking", "Offers free slots from your calendar", "Back-and-forth by email or phone"),
                 ("After hours", "Same answers at 10pm", "Reply tomorrow, maybe"),
                 ("Lead details", "Name, number and your own questions, every time", "Whatever fields they fill in"),
                 ("Spam and misuse", "A message limit per visitor", "Common")],
        "body": """
<h2>Why forms lose leads</h2>
<p>A homeowner comparing roofers at night fills in three contact forms and books with whoever replies first, often by phone the next
morning. If you're on a roof until 4pm, that isn't you. Many visitors don't fill in a form at all, because they only wanted to know
whether you cover their town and roughly what it costs.</p>
<h2>What an AI chat assistant does</h2>
<p>{brand} answers the question in the moment, from your own prices, service area and policies; offers a free slot from your
calendar or takes the details; and emails you the lead with everything you need to follow up. Visitors can also talk to it by voice
in the browser.</p>
<h2>Keep the form too</h2>
<p>Some people prefer a form, and some inquiries, like a long commercial request with attachments, suit one. Keep it on your contact
page and add the assistant to every page.</p>
""",
        "faq": [
            ("Is a chatbot better than a contact form?",
             "For questions and bookings, an AI assistant that answers from your own information usually converts more visitors, because they get an answer immediately. Keep a form for people who prefer it."),
            ("Will an AI chat assistant slow down my website?",
             "{brand}'s chat loads in the background after your page, so it doesn't hold your site up."),
            ("Can visitors talk to {brand} by voice on my website?",
             "Yes. Visitors can type, dictate a message, or hold a spoken conversation in the browser without installing anything."),
        ],
        "related": ["blog/add-chat-to-your-website", "blog/does-my-website-need-a-chatbot",
                    "compare/ai-chatbot-vs-live-chat", "blog/roofing-website-chat"],
    },
}
COMPARE_ORDER = ["ai-receptionist-vs-answering-service", "ai-receptionist-vs-voicemail", "ai-receptionist-vs-hiring-a-receptionist",
                 "ai-receptionist-vs-virtual-receptionist", "ai-chatbot-vs-live-chat", "ai-receptionist-vs-phone-menu",
                 "ai-receptionist-vs-contact-form"]

# ---------- blog: /blog/<slug> ----------

POSTS = {
    "stop-missing-calls-on-the-job": {
        "date": date(2026, 11, 19), "updated": NEW, "topic": "leads",
        "title": "How to stop missing calls when you're on a job",
        "description": "Practical ways for contractors and small businesses to stop losing work to missed calls, from call "
                       "forwarding to an AI receptionist.",
        "body": """
<p class="lead">Every missed call is a customer deciding whether to wait for you or try someone else. Most of them don't wait.
Here are practical fixes, from free to fully automatic, in the order we'd try them.</p>
<h2>1. Find out when you actually miss calls</h2>
<p>Before changing anything, look at your phone's call log at the end of each day for a week and note the times of the calls you
didn't answer. Most businesses find their missed calls cluster: first thing in the morning, lunchtime, while driving between
jobs, and the hour after closing. Knowing the pattern tells you which fix matters most.</p>
<h2>2. Forward the calls you can't take</h2>
<p>Most phone networks let you forward unanswered calls to another number after a few rings (often called conditional call
forwarding). Point them at a colleague, an answering service or an AI receptionist rather than voicemail. You keep answering
when you're free; the backup only picks up when you can't.</p>
<h2>3. Stop relying on voicemail</h2>
<p>Many callers hang up at the beep. Someone with a leak, a broken furnace or a question about price wants an answer now, and the
next business in their search results is one tap away. If voicemail is your only backup, assume a good share of those callers
never leave a message.</p>
<h2>4. Answer your website, not just your phone</h2>
<p>Plenty of customers never call at all. They look at your website in the evening, have a question about price or availability,
and leave if they can't get an answer. A contact form that promises a reply "within 24 hours" loses to a competitor who answers
in seconds. A chat assistant that actually answers questions turns those visitors into leads.</p>
<h2>5. Make urgent calls stand out</h2>
<p>Decide what counts as urgent in your business (a leak, no heating, a client reaction after treatment) and make sure those calls
reach you even when routine questions can wait. Write the list down; it's also exactly what you'd tell a receptionist on their
first day.</p>
<h2>6. Take the same details every time</h2>
<p>A lead is only useful if you can act on it. Agree the details you need for every inquiry (name, number, ZIP code, what the job
is and how urgent) and make sure whoever or whatever answers takes all of them.</p>
<h2>7. Let an AI receptionist handle the routine</h2>
<p>{brand} answers calls and website chats with your own prices and information, books the job or takes the details, and puts
urgent calls through to you. It reads your website to learn your business, you check every answer before it goes live, and
setup takes about ten minutes. You see every conversation in your dashboard and get an email for each new lead.</p>
<h2>A simple plan for this week</h2>
<ul><li>Check your call log for a week.</li><li>Turn on forwarding for unanswered calls.</li>
<li>Write your list of urgent situations and the details you need from every caller.</li>
<li>Add an assistant to your website so evening visitors get answers too.</li></ul>
""",
    },
    "after-hours-call-script": {
        "date": date(2026, 11, 19), "updated": NEW, "topic": "leads",
        "seo_title": "After-hours call scripts for small businesses",
        "title": "What to say when a customer calls after hours (with scripts)",
        "description": "Simple after-hours phone and chat scripts for small businesses: what to say, what to ask, and how to "
                       "turn an after-hours inquiry into a booked job.",
        "body": """
<p class="lead">An after-hours inquiry is often a customer who needs help soon and is choosing who to call. A good reply does
three things: reassures them, answers their question, and agrees the next step. Here's a script you can use on the phone, in
chat or in a voicemail greeting.</p>
<h2>The four-part script</h2>
<ol><li><strong>Greet and reassure.</strong> "Hi, you've reached Oak Ridge Roofing. We're closed right now, but I can help you."</li>
<li><strong>Answer the question.</strong> Give the price range, confirm the area you cover, or say how soon you can usually visit.
Customers decide on answers, not on promises of a callback.</li>
<li><strong>Take the details.</strong> Name, phone number, ZIP code and a short description of the job. Read the number back.</li>
<li><strong>Agree the next step.</strong> "The team will call you before 9am to confirm a time." Then make sure they do.</li></ol>
<h2>Example: a price question</h2>
<p><em>"How much is a gutter cleaning?"</em><br>"Most gutter cleanings are between $120 and $220 depending on the size of the house, and we
confirm the exact price before we start. Can I take your ZIP code to check we cover you and book you in?"</p>
<h2>Example: an urgent problem</h2>
<p><em>"Water is coming through my ceiling."</em><br>"I'm sorry, that's stressful. If it's safe, move anything valuable and put
a bucket under the drip, and keep away from any wet outlets. What's your address? I'm passing this to our on-call roofer now."</p>
<p>For urgent calls, give one or two safety steps you're comfortable with, take the address, and get the details to whoever is
on call right away. Never leave an emergency waiting until the morning.</p>
<h2>Example: a question you can't answer</h2>
<p>"That's a good question for the team. I'll pass it on with your details, and they'll get back to you first thing." Then add
the answer to your notes so next time it can be answered right away.</p>
<h2>Mistakes to avoid</h2>
<ul><li>Promising a callback time you can't keep.</li><li>Giving an exact price for work you haven't seen.</li>
<li>Forgetting to ask for a ZIP code, so you can't tell if the job is in your area.</li>
<li>Long voicemail greetings. Keep it under fifteen seconds.</li></ul>
<h2>Making it automatic</h2>
<p>An AI receptionist like {brand} follows this script on every call and chat, at any hour, using your own prices and wording. It
recognizes urgent problems, puts them through to you, and sends you a summary of every new lead with the details already taken.</p>
""",
    },
    "add-chat-to-your-website": {
        "date": date(2026, 11, 19), "updated": NEW, "topic": "leads",
        "seo_title": "Add an AI chat assistant to your website in 10 minutes",
        "title": "How to add an AI chat assistant to your website in 10 minutes",
        "description": "Step-by-step: add an AI chat assistant to a WordPress, Wix, Squarespace, Shopify or Webflow website, "
                       "teach it your prices and services, and start capturing leads.",
        "body": """
<p class="lead">You don't need a developer. If you can edit your website, you can add an assistant that answers visitors around
the clock, from your own information, and sends you every lead.</p>
<h2>Before you start</h2>
<p>Have three things to hand: your website address, a rough price list for your most common jobs, and the list of towns or
ZIP codes you cover. Everything else the assistant can learn from your site.</p>
<h2>1. Let it learn your business</h2>
<p>Paste your website address into {brand}. It reads your pages and fills in your services, prices, service area and opening
hours, then drafts answers to the questions customers usually ask. Anything it isn't sure about is marked for you to check
rather than guessed.</p>
<h2>2. Check its answers</h2>
<p>Go through the business profile and the drafted answers and correct anything. Three things are worth a minute each:</p>
<ul><li><strong>Price ranges.</strong> The assistant only quotes from these and always says the final price is confirmed.</li>
<li><strong>Your service area.</strong> List towns and ZIP codes, or a radius, so it can tell customers whether you cover them.</li>
<li><strong>What counts as urgent.</strong> These get put through to you instead of waiting.</li></ul>
<p>Nothing reaches customers until you press publish.</p>
<h2>3. Add one line to your site</h2>
<p>You'll get a single line of code. Where it goes depends on your website builder:</p>
<ul><li><strong>WordPress:</strong> paste it into a header and footer plugin, or your theme's footer.</li>
<li><strong>Wix:</strong> Settings, then Custom code, then add it to all pages.</li>
<li><strong>Squarespace:</strong> Settings, then Advanced, then Code injection, in the footer.</li>
<li><strong>Shopify:</strong> edit theme.liquid and paste it just before the closing body tag.</li>
<li><strong>Webflow:</strong> Project settings, then Custom code, in the footer.</li>
<li><strong>Google Tag Manager:</strong> add it as a Custom HTML tag on all pages.</li></ul>
<p>If someone else looks after your website, send them the line; it takes them about a minute.</p>
<h2>4. Test it like a customer</h2>
<p>Open your website on your phone and ask the questions your customers ask: prices, areas, availability, and one urgent problem.
If an answer is missing or not quite right, add it once and the assistant uses it from then on.</p>
<h2>5. Watch the first week</h2>
<p>Read the conversations in your dashboard for the first few days. You'll quickly spot questions you hadn't thought of. Answer
them once and every future customer gets the answer instantly.</p>
""",
    },
    "questions-customers-ask-roofers": {
        "date": date(2026, 11, 19), "updated": NEW, "topic": "roofing",
        "seo_title": "10 questions homeowners ask roofers before booking",
        "title": "10 questions homeowners ask roofers before booking (and how to answer them)",
        "description": "The questions homeowners ask roofing companies before they book, with clear ways to answer each one "
                       "on the phone, on your website and in chat.",
        "body": """
<p class="lead">Homeowners usually ask the same questions before they choose a roofer. Answering them clearly, quickly and the
same way every time wins more jobs, because the customer stops shopping around once they have what they need.</p>
<h2>The ten questions</h2>
<ol><li><strong>Do you cover my area?</strong> List your towns and ZIP codes clearly on your website, and answer this first on
the phone. Nothing else matters if you can't get there.</li>
<li><strong>How much will it cost?</strong> Give honest ranges for common jobs (gutter cleaning, missing shingles, flat roof repair) and
explain that the exact price follows an inspection. Ranges build trust; refusing to give any figure sends people elsewhere.</li>
<li><strong>Are quotes free?</strong> If they are, say so plainly. If there's a charge for surveys, explain what's included.</li>
<li><strong>How soon can you come?</strong> Give your usual lead time, and explain how urgent jobs like leaks are handled.</li>
<li><strong>Are you insured?</strong> State your general liability coverage. Homeowners increasingly ask.</li>
<li><strong>Do you offer a guarantee?</strong> Say how long and what it covers, in plain words.</li>
<li><strong>Can you help with an insurance claim?</strong> Explain whether you provide reports and photos for insurers.</li>
<li><strong>Do you work on my type of roof?</strong> List the roofs and materials you work with: asphalt shingle, metal, tile, slate, flat, fascia,
soffits, chimneys.</li>
<li><strong>Will you tidy up afterwards?</strong> Customers care about their yards and driveways; tell them what you do.</li>
<li><strong>Can I see examples of your work?</strong> Link to photos and reviews, ideally from their area.</li></ol>
<h2>Write the answers down once</h2>
<p>Put these ten answers on one page of your website: it helps customers, and it's the content search engines show for questions
like "do roofers charge for quotes". It also means anyone answering your phone gives the same answer you would.</p>
<h2>Answer them where customers ask</h2>
<p>Customers ask these questions on the phone, in website chat, by text and on social media, often outside working hours. An AI
receptionist like {brand} uses your written answers on calls and chat, quotes only from your price ranges, checks your service area
and books the inspection, so every homeowner gets a clear answer even when you're up a ladder.</p>
""",
    },
    "website-visitors-to-booked-jobs": {
        "date": date(2026, 11, 19), "updated": NEW, "topic": "leads",
        "seo_title": "Turn website visitors into booked jobs: a checklist",
        "title": "Turning website visitors into booked jobs: a checklist for local businesses",
        "description": "A simple checklist to turn more website visitors into inquiries and booked jobs: clear prices, fast "
                       "answers, easy booking and follow-up.",
        "body": """
<p class="lead">Most local business websites get visitors who leave without getting in touch. Usually it isn't the design: it's
that the visitor couldn't quickly find out whether you can help, roughly what it costs, and how to book. Small changes fix that.</p>
<h2>The checklist</h2>
<h3>Can they tell you're right for them in five seconds?</h3>
<ul><li>Your main service and your area are in the first heading, not just your business name.</li>
<li>Your phone number is visible at the top of every page and tappable on a phone.</li>
<li>Your towns or ZIP codes are listed somewhere obvious.</li></ul>
<h3>Can they see what it costs?</h3>
<ul><li>Honest price ranges for your most common jobs.</li><li>What's included, and when a visit or inspection is needed first.</li></ul>
<h3>Is the next step obvious?</h3>
<ul><li>One clear action on every page: call, chat or book.</li><li>Booking takes under a minute, without a long form.</li>
<li>Forms ask only for what you need: name, number, ZIP code, the job.</li></ul>
<h3>Do questions get answered right away?</h3>
<ul><li>Someone (or something) replies within minutes, including evenings and weekends.</li>
<li>Urgent problems reach you immediately.</li></ul>
<h3>Do you follow up?</h3>
<ul><li>Every inquiry reaches you with the details already taken.</li><li>You reply the same day, ideally within the hour.</li>
<li>You ask happy customers for a review, which helps the next visitor decide.</li></ul>
<h2>Where to start</h2>
<p>If you only do two things this week, add price ranges to your services page and make sure evening visitors get an answer. Those
two fix the most common reasons visitors leave.</p>
<h2>Where an AI receptionist helps</h2>
<p>{brand} answers visitors' questions from your own information, checks they're in your area, books the visit or takes the details,
and emails you each lead, so the visitor who would have left becomes a job on your calendar.</p>
""",
    },

    # ---------- AI receptionists explained ----------
    "what-is-an-ai-receptionist": {
        "date": NEW, "updated": NEW4, "topic": "start",
        "seo_title": "What is an AI receptionist? How AI phone receptionists work",
        "title": "What is an AI receptionist, and how does it work?",
        "description": "What an AI receptionist (AI phone receptionist or artificial intelligence receptionist) does on live calls and website chat, how it learns your business, and when businesses use one.",
        "related": ["blog/ai-receptionist-cost", "blog/will-callers-know-its-ai", "compare/ai-receptionist-vs-virtual-receptionist",
                    "compare/ai-receptionist-vs-answering-service"],
        "body": """
<p class="lead">An <strong>AI receptionist</strong> (also called an <strong>artificial intelligence receptionist</strong>,
<strong>AI phone receptionist</strong>, <strong>AI call receptionist</strong>, or <strong>AI virtual receptionist</strong>) is
software that answers your business's phone calls and website chats for you. It talks to callers in plain English, answers
questions from your approved prices and policies, takes their details and books appointments—24 hours a day, with no hold music.</p>
<h2>What an AI receptionist does</h2>
<ul><li><strong>Answers every call and chat right away</strong>, including nights, weekends and the moments you're busy.</li>
<li><strong>Answers questions</strong> about your prices, services, opening hours and the areas you cover.</li>
<li><strong>Takes the details</strong> you need from every inquiry: name, number, address and what the job is.</li>
<li><strong>Books appointments</strong> into your calendar, or takes the request for your team to confirm.</li>
<li><strong>Spots urgent calls</strong>, like a roof leak, burst pipe or no heating, and gets them to you right away.</li>
<li><strong>Sends you everything</strong>: an email for each new lead and a dashboard with every conversation.</li></ul>
<h2>How an AI phone and call receptionist works on a call</h2>
<ol><li>A customer calls your normal business number. Calls you can't pick up—or all after-hours calls—forward automatically to the AI call receptionist.</li>
<li>It greets them in your business's name and listens. Speech is turned into text in real time as they talk.</li>
<li>It works out what they want (a price, a booking, an emergency) and replies strictly from the information you've approved.</li>
<li>It asks for the details you need, reads important numbers back, and either books a calendar slot or transfers urgent callers to your mobile.</li>
<li>You receive the structured lead by email, along with a full transcript and audio recording in your dashboard.</li></ol>
<p>On your website it runs inside a chat window, and visitors can speak to it out loud in their browser too.</p>
<h2>AI phone receptionists vs. simple website chatbots</h2>
<p>Older website chatbots rely on rigid multiple-choice buttons and can't pick up a ringing phone. Modern AI receptionists handle
natural two-way spoken phone conversations, understand messy caller descriptions, check ZIP codes live, handle interruptions, and
run your website chat from the exact same knowledge base.</p>
<h2>How it learns your business</h2>
<p>You don't write a script. With {brand} you paste your website address; it reads your pages and drafts your business profile
(services, prices, service area, hours) and answers to the questions customers usually ask. You check them, change anything that's
wrong, and nothing goes live until you're happy. When a customer asks something it can't answer, the question is added to a list
for you, so you can answer it once and it knows from then on.</p>
<h2>Which businesses get the most value from AI receptionists?</h2>
<p>Local businesses where the owner or staff can't sit by a desk all day see the fastest payback—especially when every missed call
costs a full job:</p>
<ul><li><a href="/ai-receptionist-for-roofers">AI receptionist &amp; roofing answering service for roofers</a> (inspections, hail damage and ceiling leaks)</li>
<li><a href="/ai-receptionist-for-plumbers">AI receptionist for plumbers</a> (burst pipes, water heaters and service callouts)</li>
<li><a href="/ai-receptionist-for-electricians">AI receptionist &amp; answering service for electricians</a> (power outages, EV chargers and panel upgrades)</li>
<li><a href="/ai-receptionist-for-hvac">AI receptionist for HVAC companies</a> (no-heat emergencies and seasonal rushes)</li>
<li><a href="/ai-receptionist-for-dentists">AI receptionist for dental practices</a> (new patient inquiries, fees and bookings)</li>
<li><a href="/ai-receptionist-for-salons">AI receptionist for salons and beauty businesses</a> (appointments, patch tests and late-night bookings)</li></ul>
<h2>AI receptionist vs. virtual receptionist vs. answering service</h2>
<p>A human "virtual receptionist" or answering service uses remote operators billed per minute or per call. An artificial
intelligence receptionist is automated software billed at a predictable monthly rate. Compare them side by side in
<a href="/compare/ai-receptionist-vs-virtual-receptionist">AI receptionist vs virtual receptionist</a> and
<a href="/compare/ai-receptionist-vs-answering-service">AI receptionist vs answering service</a>.</p>
<h2>What it can't do</h2>
<p>A good AI receptionist is honest about its limits. {brand}, for example:</p>
<ul><li>Only quotes prices you've approved, and says when a price depends on seeing the job.</li>
<li>Doesn't take card payments or deposits.</li><li>Doesn't make outbound sales calls or call leads back; you do that.</li>
<li>Speaks English only for now.</li><li>Isn't for collecting US patients' health information (it isn't HIPAA compliant).</li>
<li>Hands anything that needs judgment (a complaint, a negotiation) to your team.</li></ul>
<h2>Can AI replace a receptionist?</h2>
<p>For a business where nobody answers the phone while you're working, an AI receptionist <em>is</em> the receptionist. Where you
already have one, it covers what they can't: after hours, lunch breaks, vacations, and the second and third call when the line is
busy. People are still better at greeting walk-ins, calming an upset customer and doing office admin. See
<a href="/compare/ai-receptionist-vs-hiring-a-receptionist">AI receptionist vs hiring a receptionist</a>.</p>
<h2>Is it worth it?</h2>
<p>It's worth it if you miss calls or chats that would have become paid work. Count your missed calls for a week and multiply by how
often a caller books and what a typical job is worth. We walk through that sum in
<a href="/blog/ai-receptionist-cost">how much an AI receptionist costs</a>.</p>
""",
        "faq": [
            ("Is an AI phone receptionist the same as an artificial intelligence receptionist or AI virtual receptionist?",
             "Yes. Terms like AI receptionist, AI phone receptionist, AI call receptionist, artificial intelligence receptionist and AI virtual receptionist all refer to conversational AI software that answers phone calls and website inquiries for a business 24/7."),
            ("How does an AI receptionist learn my business without writing long scripts?",
             "Paste your website URL into {brand}. It reads your services, prices, hours and service area, then builds a draft profile and Answer Bank for you to approve before anything goes live."),
            ("Can callers tell whether an AI receptionist uses their own phone number?",
             "No change is needed for customers: forward unanswered or after-hours calls from your existing business number, or connect a dedicated local number in {brand}."),
            ("What does an AI receptionist do when someone asks a question it doesn't know?",
             "Instead of guessing, {brand} says it doesn't have that figure, offers a team callback, takes the caller's details and logs the question in your dashboard so you can answer it once."),
            ("Does an AI receptionist work outside of office hours?",
             "Yes—24 hours a day, 7 days a week, including holidays, nights and weekends, with no extra charge for after-hours calls."),
            ("How much do AI receptionists cost?",
             "{brand} starts {price_from}, with {intro}% off your first month, no setup fees and no long-term contract."),
        ],
    },
    "ai-receptionist-cost": {
        "date": NEW, "topic": "start",
        "seo_title": "How much does an AI receptionist cost?",
        "title": "How much does an AI receptionist cost? Prices, hidden fees and what a missed call costs you",
        "description": "What AI receptionists cost, how pricing works (per minute, per call or monthly), fees to check, and how to tell whether it pays for itself.",
        "related": ["compare/ai-receptionist-vs-hiring-a-receptionist", "compare/ai-receptionist-vs-answering-service",
                    "blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-virtual-receptionist"],
        "body": """
<p class="lead">Most AI receptionists cost a fixed monthly amount, usually far less than a member of staff and often less than a
human answering service. The better question is what you get for it, what the extras are, and whether it earns its keep in your
business.</p>
<h2>The three ways answering is priced</h2>
<ul><li><strong>Per minute.</strong> Common with human answering services. Cheap in a quiet month, expensive in a busy one,
which is exactly when you need it.</li>
<li><strong>Per call.</strong> Predictable for each call, but spam and wrong numbers often count too.</li>
<li><strong>A flat monthly plan</strong> with an allowance of messages and call minutes. The easiest to budget for, and the
usual model for AI receptionists, including ours.</li></ul>
<h2>What {brand} costs</h2>
{plans_table}
<p>There's no setup fee and no contract. You can set up your assistant and test it on your own business free, and only pay when
you put it live. Your first month is {intro}% off on a monthly plan, every payment has a 14-day money-back guarantee, and you can
cancel or pause from your dashboard at any time. Yearly plans cost less than paying monthly.</p>
<h2>Fees to check with any provider</h2>
<ul><li>Setup or onboarding fees.</li><li>A charge for the phone number.</li>
<li>What happens when you go over your minutes: a higher rate, or calls stop being answered?</li>
<li>Extra charges for nights, weekends or holidays.</li><li>Minimum contract length and cancellation fees.</li>
<li>Whether website chat is included or sold separately.</li></ul>
<h2>Is it cheaper than hiring a receptionist?</h2>
<p>Almost always, once you count everything a hire costs: wages, employer taxes, paid time off, benefits, recruiting, training and
cover for sick days. A person also covers only their working hours. A person brings things software can't, though, so we've
written an honest comparison: <a href="/compare/ai-receptionist-vs-hiring-a-receptionist">AI receptionist vs hiring a receptionist</a>.</p>
<h2>What does a missed call cost you?</h2>
<p>No one can give you a true figure for your business except you, but it's quick to estimate:</p>
<ol><li>Count the calls you miss in a normal week (your phone's call log shows them).</li>
<li>Estimate how many of those callers would have booked if someone had answered. Be conservative.</li>
<li>Multiply by the value of a typical job.</li></ol>
<p>For example, with made-up numbers: 6 missed calls a week, 1 in 4 would have booked, and a typical job worth $400 is
about $600 a week of work going elsewhere. Even a fraction of that covers a monthly plan. Website visitors who leave without asking
anything are on top of this, and they're harder to count.</p>
<h2>Is there a free AI receptionist?</h2>
<p>Some tools have free tiers, usually a basic chat widget with limits on what it knows or how many conversations it takes. Check
whether a free plan answers phone calls, learns your prices and books appointments, or just collects messages. With {brand} the
setup and testing are free, so you can see exactly how it answers your customers before you pay anything.</p>
""",
        "faq": [
            ("How much does {brand} cost per month?",
             "{brand} plans start {price_from}, with {intro}% off your first month on monthly billing and lower annual rates. Every paid plan has a 14-day money-back guarantee."),
            ("Is there a setup fee or long-term contract?",
             "No setup fee and no lock-in contract. You can build and test your assistant free before picking a plan, and cancel or pause any time from your dashboard."),
            ("Does website chat cost extra on top of the AI phone receptionist?",
             "No. Website chat, browser voice calls, lead capture and appointment booking are included on {brand} plans rather than billed as separate add-ons."),
            ("Can I test {brand} on my business before paying?",
             "Yes. Paste your website, review the drafted profile, prices and answers, and test conversations in the dashboard playground free before choosing a plan to go live."),
        ],
    },
    "will-callers-know-its-ai": {
        "date": NEW, "topic": "start",
        "seo_title": "Will callers know they're talking to an AI?",
        "title": "Will callers know they're talking to an AI? (and do you have to tell them?)",
        "description": "Whether customers can tell they're talking to an AI receptionist, whether you have to tell them, recording notices, and how to put callers at ease.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-emergencies-angry-callers", "blog/forward-calls-to-ai-receptionist"],
        "body": """
<p class="lead">Many callers won't notice at first: modern AI voices sound natural and answer quickly. But they should never be
misled. The approach that works best, and that the rules are heading toward, is simple: be open that it's an AI, and make it
good enough that nobody minds.</p>
<h2>Does an AI receptionist sound robotic?</h2>
<p>Not any more. Today's voices have natural rhythm and tone, and a good assistant keeps its answers short, like a person on the
phone would. What gives AI away is usually behavior rather than the voice: long-winded answers, talking over people, or not
understanding a simple question. With {brand} you choose the voice, the name and the tone (friendly, professional or formal), and
it keeps replies brief.</p>
<h2>Should you tell callers it's an AI?</h2>
<p>Yes. Customers who find out later that they were talking to a machine they believed was a person feel tricked, and that costs
more trust than it ever saves. {brand} introduces itself as your business's virtual assistant, never pretends to be a person,
and says plainly that it's an AI whenever someone asks. Anyone who wants a person can ask for one, and it hands them to your team
or takes their details for a call back.</p>
<h2>What the rules say</h2>
<p>The rules depend on where you and your callers are, and they're changing, so treat this as background rather than legal advice:</p>
<ul><li><strong>Being open about AI.</strong> Newer laws, like the EU's AI Act, require people to be told when they're interacting
with an AI system. Being upfront everywhere keeps you on the right side of them.</li>
<li><strong>Recording calls.</strong> Many places require callers to be told a call is recorded, and some US states require
everyone on the call to agree. {brand} records calls so you can play them back, and callers hear a short notice first.</li>
<li><strong>Outbound calls.</strong> In the US, the FCC has said AI-generated voices count as "artificial" voices under the rules
for robocalls. Those rules are about calls you <em>make</em>; an AI receptionist answers calls customers make to you.</li></ul>
<p>If you're in a regulated field (healthcare, legal, finance), check your own obligations before putting any AI on the phone.</p>
<h2>How to make callers comfortable</h2>
<ul><li>Give it a friendly name and a greeting in your business's name.</li>
<li>Make sure it answers the common questions properly: that's what callers care about.</li>
<li>Always offer a person: a transfer, or a call back at a time you'll keep.</li>
<li>Read a few transcripts each week and fix anything that sounds off.</li></ul>
<p>Most callers want one thing: their question answered and their problem solved. An honest assistant that does that, at 9pm on a
Sunday, beats a voicemail greeting every time.</p>
""",
    },
    "forward-calls-to-ai-receptionist": {
        "date": NEW, "topic": "start",
        "seo_title": "How to forward business calls to an AI receptionist",
        "title": "How to forward your business calls to an AI receptionist (and keep your number)",
        "description": "Keep your number and forward calls to an AI receptionist: all calls, missed calls or after hours. Phone codes, iPhone and Android settings, and testing.",
        "related": ["blog/after-hours-answering-options", "blog/stop-missing-calls-on-the-job", "blog/will-callers-know-its-ai"],
        "body": """
<p class="lead">You don't need a new number on your van or your website. You keep the number customers already have and forward
calls to the AI receptionist, either all of them or only the ones you can't take.</p>
<h2>Choose how calls reach it</h2>
<ul><li><strong>Only the calls you miss</strong> (conditional forwarding). Your phone rings as normal; if you don't answer within
a few rings, or you're on another call, it goes to the assistant instead of voicemail. The most popular option for contractors.</li>
<li><strong>Every call</strong> (unconditional forwarding). The assistant answers everything and puts urgent calls through to you.
Good for busy offices and for weekends.</li>
<li><strong>After hours only.</strong> Most business phone systems can forward on a schedule: you answer in the day, the
assistant answers at night.</li></ul>
<h2>On a cell phone</h2>
<p>Most networks accept these codes: dial them like a phone number, with the assistant's number in place of NUMBER (in the form
your network expects, often with the country code).</p>
<table class="cmp"><thead><tr><th>Forward when</th><th>Turn on</th><th>Turn off</th></tr></thead><tbody>
<tr><td>You don't answer</td><td>**61*NUMBER#</td><td>##61#</td></tr>
<tr><td>You're busy on another call</td><td>**67*NUMBER#</td><td>##67#</td></tr>
<tr><td>Your phone is off or has no signal</td><td>**62*NUMBER#</td><td>##62#</td></tr>
<tr><td>All three of the above</td><td>**004*NUMBER#</td><td>##004#</td></tr>
<tr><td>Every call</td><td>**21*NUMBER#</td><td>##21#</td></tr></tbody></table>
<p>These codes work on GSM-based carriers such as AT&amp;T and T-Mobile (and on most UK networks). On Verizon, dial *71 followed by the
number to forward calls you don't answer or are busy for, and *73 to turn it off. To change how long your phone rings first, many
networks accept **61*NUMBER**20# (20 seconds; 5 to 30 in steps of 5). If a code doesn't work, your network's help pages or support
line will have the right one.</p>
<p><strong>iPhone:</strong> Settings, then Phone (or Apps, then Phone), then Call Forwarding forwards every call. For only the
calls you miss, use the codes above. <strong>Android:</strong> open the Phone app, then Settings, then Calls or Supplementary
services, then Call forwarding, where you can set each case separately.</p>
<h2>On a landline or business phone system</h2>
<p>Office and internet phone systems have forwarding in their web portal or app, usually with "no answer", "busy" and schedule
options. Look for "call forwarding", "call routing" or "business hours rules", or ask your provider to set it up; it takes them a
few minutes.</p>
<h2>Avoid a loop</h2>
<p>If the assistant puts urgent calls through to you, point those at a number that doesn't forward back to the assistant (a
second phone, a colleague, or an on-call phone). Otherwise an urgent call you don't pick up goes straight back to where it started.
With {brand} you choose who gets which calls under Call forwarding, and if nobody answers, it takes a message.</p>
<h2>Test it before you rely on it</h2>
<ol><li>From another phone, call your business number and don't pick up. The assistant should answer.</li>
<li>Ask a price question and give a test name and number. Check the lead arrives by email.</li>
<li>Try an urgent problem and check it reaches you the way you expect.</li>
<li>Turn your phone off and call again, to check the "unreachable" case.</li></ol>
<p>On the {brand} Business plan your assistant has its own UK or US number to forward to. Setting up and testing is free.</p>
""",
    },
    "ai-receptionist-emergencies-angry-callers": {
        "date": NEW, "topic": "start",
        "seo_title": "Can an AI receptionist handle emergencies?",
        "title": "Can an AI receptionist handle emergencies, angry callers and price questions?",
        "description": "How a well-built AI receptionist handles the hard calls: emergencies, upset customers, price questions, unknowns and callers who want a person.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/will-callers-know-its-ai", "blog/after-hours-call-script"],
        "body": """
<p class="lead">Routine questions are the easy part. What business owners really want to know is what happens on the difficult
calls. Here's how a well-built AI receptionist should handle each one, and how {brand} does it.</p>
<h2>Emergencies</h2>
<p>You decide what counts as urgent in your business: water through a ceiling, no heating with a baby at home, a burning smell,
severe pain. When a caller describes one, the assistant gives only the safety steps you approve (turn off the main water valve, shut off
the breaker), takes the address and number, and gets it to you right away, by putting the call through to your on-call
phone or sending an urgent alert. For gas smells, carbon monoxide or fire, it tells the caller to follow the official emergency
steps first.</p>
<h2>Angry or upset callers</h2>
<p>It stays calm and polite whatever is said, doesn't argue and doesn't make promises to smooth things over. A complaint is taken
down in the caller's words and passed to your team, with their number, so the right person can call back. Anyone who asks for a
person is handed over.</p>
<h2>Price questions</h2>
<p>This is where cheap chatbots get businesses into trouble, by inventing a figure. {brand} only quotes prices and ranges you've
approved, says when the final price depends on seeing the job, and never agrees a discount. If there's no approved price for what
they ask, it says the team will quote and takes the details.</p>
<h2>Questions it doesn't know the answer to</h2>
<p>It says so, rather than guessing. It offers a call back from your team, takes the details, and adds the question to a list in
your dashboard. Answer it once and every future customer gets the answer.</p>
<h2>"Can I speak to a person?"</h2>
<p>It never pretends to be one. On a call it can put them through to your team, using the rules you set for who gets which calls
and when; if nobody picks up, it takes a message. In website chat you can take over the conversation yourself from your phone.</p>
<h2>Spam, sales calls and pranks</h2>
<p>It stays polite and brief whatever the caller is up to, and there's a limit on how many messages one visitor can send, which
stops anyone tying it up. You can see every conversation, so you'll know if someone is wasting its time.</p>
<h2>What it won't do</h2>
<ul><li>Take payments or card details.</li><li>Give medical, legal or detailed technical advice.</li>
<li>Agree prices, discounts or promises you haven't approved.</li><li>Make outbound sales calls.</li></ul>
<h2>Checking it yourself</h2>
<p>Every call and chat is in your dashboard with a transcript, and calls can be played back. Before you go live, try the hard calls
yourself: an emergency, an angry customer, a price you haven't listed. You'll see exactly what your customers will hear.</p>
""",
    },

    # ---------- never miss an inquiry ----------
    "after-hours-answering-options": {
        "date": NEW, "topic": "leads",
        "seo_title": "After-hours call answering: 5 options compared",
        "title": "After-hours call answering for small businesses: 5 options compared",
        "description": "Voicemail, your cell phone, an on-call rotation, an answering service or an AI receptionist: five ways to answer business calls after hours, compared.",
        "related": ["blog/after-hours-call-script", "blog/forward-calls-to-ai-receptionist", "compare/ai-receptionist-vs-answering-service"],
        "body": """
<p class="lead">Customers don't stop needing you at 5pm. Evenings and weekends are when homeowners notice the leak, browse for a
new furnace, or finally get around to booking. Here are the five ways to handle those calls, with the honest pros and cons of each.</p>
<h2>1. Voicemail</h2>
<p><strong>Good:</strong> free and already set up. <strong>Bad:</strong> many callers hang up at the beep and call the next
business; urgent problems wait until morning; you spend the first hour of the day returning calls. Fine as a last resort, poor as
your only plan. See <a href="/compare/ai-receptionist-vs-voicemail">AI receptionist vs voicemail</a>.</p>
<h2>2. Forward calls to your own cell phone</h2>
<p><strong>Good:</strong> customers reach a real person who knows the business. <strong>Bad:</strong> you're never off duty, you
take calls at dinner and on vacation, and you still miss the ones that come in while you're busy or asleep.</p>
<h2>3. An on-call rotation</h2>
<p><strong>Good:</strong> shares the load across the team, ideal for genuine emergencies. <strong>Bad:</strong> needs a team big
enough to rotate, and on-call pay; whoever is on call still fields routine price questions at 10pm.</p>
<h2>4. A human answering service</h2>
<p><strong>Good:</strong> a person answers in your business's name. <strong>Bad:</strong> usually charged per minute or per call,
with higher rates after hours; agents work from a script and often just take a message.</p>
<h2>5. An AI receptionist</h2>
<p><strong>Good:</strong> answers every call and website chat at any hour for a fixed monthly price, answers questions from your
own information, books the job and gets urgent calls to you. <strong>Bad:</strong> it follows your approved answers, so it hands
unusual situations to your team rather than improvising.</p>
<h2>At a glance</h2>
<table class="cmp"><thead><tr><th>Option</th><th>Cost</th><th>Answers questions</th><th>Urgent calls</th><th>Your evenings</th></tr></thead><tbody>
<tr><td>Voicemail</td><td>Free</td><td>No</td><td>Wait till morning</td><td>Free, but calls back in the morning</td></tr>
<tr><td>Your cell phone</td><td>Free</td><td>Yes</td><td>Straight to you</td><td>Always on call</td></tr>
<tr><td>On-call rotation</td><td>On-call pay</td><td>Yes</td><td>To whoever is on call</td><td>Shared</td></tr>
<tr><td>Answering service</td><td>Per minute or call</td><td>From a script</td><td>Passed on</td><td>Free</td></tr>
<tr><td>AI receptionist</td><td>Monthly plan</td><td>From your approved answers</td><td>Put through or alerted</td><td>Free</td></tr></tbody></table>
<h2>The combination most small businesses end up with</h2>
<p>Let the AI receptionist answer everything after hours, and only put genuine emergencies through to whoever is on call. Routine
inquiries are answered and booked while you sleep, urgent ones still reach a person, and you start the morning with a list of leads
instead of a voicemail inbox.</p>
<h2>Setting it up</h2>
<ol><li>Write down what counts as urgent in your business, and who should get those calls.</li>
<li>Decide what every caller should be told (your hours, when you'll call back) and asked (name, number, address, the job).</li>
<li>Set your phone to forward calls after hours: see <a href="/blog/forward-calls-to-ai-receptionist">how to forward your calls</a>.</li>
<li>Use our <a href="/blog/after-hours-call-script">after-hours call script</a> as a starting point for what it says.</li></ol>
""",
    },
    "how-fast-to-respond-to-leads": {
        "date": NEW, "topic": "leads",
        "seo_title": "How fast should you reply to a new lead?",
        "title": "How fast should you reply to a new lead? Speed, voicemail and the competitor who answers first",
        "description": "Why the business that replies first usually wins the job, how fast is fast enough, and how to reply in minutes even when you're on a job.",
        "related": ["blog/stop-missing-calls-on-the-job", "blog/follow-up-roofing-estimates", "compare/ai-receptionist-vs-voicemail"],
        "body": """
<p class="lead">When someone needs a roofer, a plumber or a dentist, they usually contact two or three businesses at once. Very
often, the first one to reply properly gets the job, not because they're cheapest, but because the customer's problem stops
feeling unsolved.</p>
<h2>What the research says</h2>
<p>A well-known study published in the Harvard Business Review in 2011 ("The Short Life of Online Sales Leads") looked at how
quickly companies responded to web inquiries. Firms that tried to contact a lead within an hour were nearly seven times as likely
to have a meaningful conversation with the decision maker as those that waited longer, and many companies took more than a day.
The exact numbers will differ for a local business, but the direction doesn't: interest fades fast.</p>
<h2>How fast is fast enough?</h2>
<ul><li><strong>Phone calls:</strong> answered live. A call that goes unanswered is often a customer already dialing the next number.</li>
<li><strong>Website chat:</strong> a reply within seconds. Visitors leave pages quickly.</li>
<li><strong>Contact forms and emails:</strong> within the hour in working hours, and first thing the next morning otherwise.</li></ul>
<h2>Why callers don't leave voicemails</h2>
<p>Leaving a message asks the customer to do the work and then wait, with no idea when, or whether, you'll call back. Someone with
a leak or a broken furnace would rather try another number. You rarely find out it happened, because a missed call with no message
looks like a wrong number.</p>
<h2>How to reply in minutes when you're on a job</h2>
<ol><li><strong>Let something answer for you.</strong> Forward unanswered calls to a colleague, an answering service or an AI
receptionist instead of voicemail.</li>
<li><strong>Answer the question, not just "we'll call you".</strong> A price range, whether you cover their area and when you can
come is what stops them shopping around.</li>
<li><strong>Take the same details every time</strong>, so you can call back ready, without a second round of questions.</li>
<li><strong>Get alerts where you'll see them.</strong> An email to your phone for every new lead, so you can call back from the
van between jobs.</li>
<li><strong>Block time for call-backs</strong>: first thing, at lunch and at the end of the day.</li></ol>
<h2>Measure it</h2>
<p>For a two weeks, note when each inquiry arrived and when you first replied. Most owners are surprised by the gaps, especially
at lunchtime and after 5pm. Fix the biggest gap first.</p>
<p>{brand} answers calls and chats in seconds at any hour, answers from your own prices and area, takes the details and emails you
each lead, so your reply time is zero even when you're up a ladder. You still make the call back; it makes sure there's someone to
call.</p>
""",
    },
    "does-my-website-need-a-chatbot": {
        "date": NEW, "topic": "leads",
        "seo_title": "Does a small business website need a chatbot?",
        "title": "Does a small business website need a chatbot? When it helps, when it doesn't",
        "description": "When a chatbot is worth adding to a small business website, the three kinds of chat, what a good one does and how to tell if it brings in work.",
        "related": ["compare/ai-chatbot-vs-live-chat", "blog/add-chat-to-your-website", "blog/website-visitors-to-booked-jobs"],
        "body": """
<p class="lead">Most visitors to a local business website leave without getting in touch. A chat assistant gives them a way to ask
the one question that's stopping them, at the moment they have it. Whether that's worth it depends on what your visitors need.</p>
<h2>You probably need one if</h2>
<ul><li>Visitors come in the evening or at weekends, when nobody answers the phone.</li>
<li>Customers ask the same questions before booking: price, area, availability.</li>
<li>You get inquiries you can't act on because they're missing details.</li>
<li>Your contact form promises a reply "within 24 hours".</li></ul>
<h2>You probably don't if</h2>
<ul><li>Visitors almost always know exactly what they want and book online already.</li>
<li>You have someone answering live chat all day and inquiries are low.</li></ul>
<h2>The three kinds of website chat</h2>
<ol><li><strong>Button menus</strong> ("Press 1 for prices"). Cheap, but they can't answer anything outside the menu.</li>
<li><strong>Live chat</strong>, answered by you or your team. Great when someone's watching; an offline form when they're not.
See <a href="/compare/ai-chatbot-vs-live-chat">AI chat vs live chat</a>.</li>
<li><strong>An AI assistant</strong> that has learned your business and answers in plain language, at any hour.</li></ol>
<h2>What a good one does</h2>
<ul><li>Answers real questions from your own information, including honest price ranges.</li>
<li>Checks the visitor is in your area before booking.</li>
<li>Takes name, number and the job, then books or sends you the lead.</li>
<li>Hands over to a person when asked, and never invents answers.</li>
<li>Loads after your page, so it doesn't slow your site down.</li></ul>
<h2>Mistakes that annoy visitors</h2>
<ul><li>Pop-ups that open by themselves and cover the page on a phone.</li>
<li>Asking for an email address before answering anything.</li>
<li>Pretending to be a person.</li><li>Answers that are vague or wrong, because it was never taught your business.</li></ul>
<h2>Is it working?</h2>
<p>After a month, check three numbers: how many chats you got, how many became leads, and how many of those leads came outside your
working hours. The last one is work you weren't getting before.</p>
<p>{brand} adds an AI assistant to your existing website with one line of code. It learns from your site, you approve its answers,
and it sends you every lead. Visitors can type or talk to it. See <a href="/blog/add-chat-to-your-website">how to add it in ten
minutes</a>.</p>
""",
    },

    # ---------- for your trade ----------
    "how-roofers-get-more-leads": {
        "updated": NEW2, "date": NEW, "topic": "roofing",
        "seo_title": "How roofing companies get more leads",
        "title": "How roofing companies get more leads (and stop losing the ones they already have)",
        "description": "How roofing companies get more leads: Google Business Profile, reviews, a website that answers questions, storm-season planning and never missing a call.",
        "related": ["blog/answering-service-for-roofers", "blog/storm-season-playbook-roofers",
                    "blog/google-business-profile-for-roofers", "industry/roofers"],
        "body": """
<p class="lead">Most roofing companies don't have a lead problem so much as a leak: calls that go unanswered while the crew is on a
roof, website visitors who leave without asking, and quotes that are never followed up. Fix those first, because they're the
cheapest leads you'll ever get. Then bring more in.</p>
<h2>1. Stop losing the leads you already get</h2>
<ul><li><strong>Answer every call.</strong> A homeowner with water coming through the ceiling calls the next roofer on Google if
you don't pick up. Forward unanswered calls to someone, or something, that answers.</li>
<li><strong>Answer website visitors.</strong> Many people look at roofers' websites in the evening. Give them prices, your area and
a way to book without waiting for the morning.</li>
<li><strong>Reply fast.</strong> The first roofer to respond properly often wins. See
<a href="/blog/how-fast-to-respond-to-leads">how fast to reply to a lead</a> and the
<a href="/blog/roofing-lead-response-first-five-minutes">first five minutes of a roofing lead</a>.</li></ul>
<p>To see where your own jobs leak, map <a href="/blog/roofing-sales-funnel">your roofing sales funnel</a> and put a number on it
with the <a href="/blog/roofing-missed-call-revenue-worksheet">missed-call revenue worksheet</a>.</p>
<h2>2. Make your Google Business Profile work</h2>
<ul><li>Pick the right primary category (roofing contractor) and add the services you actually do.</li>
<li>Set your service areas to the towns you want work in.</li>
<li>Add real photos of your jobs regularly: before and after, crews at work, your vans.</li>
<li>Answer every review, good and bad, briefly and politely.</li>
<li>Keep your hours and phone number accurate, and make sure that number is always answered.</li></ul>
<p>Step by step: <a href="/blog/google-business-profile-for-roofers">Google Business Profile for roofers</a>, then the rest
of <a href="/blog/roofing-seo-local-search">local SEO for roofers</a>.</p>
<h2>3. Ask every customer for a review</h2>
<p>Reviews are what homeowners read before they call. Ask every customer on the day the job is finished, while they're pleased,
and send a direct link so it takes them thirty seconds (asking only the ones you expect to be positive is against Google's rules).
See <a href="/blog/get-more-roofing-reviews">how roofers get more Google reviews</a> (and <a href="/blog/respond-to-negative-roofing-reviews">how to answer a bad one</a>), and turn happy customers into
<a href="/blog/roofing-referral-program">a steady source of referrals</a>. Mentioning the town and the job ("new roof in Littleton") helps the next customer from that
area.</p>
<h2>4. Build a website that answers questions</h2>
<ul><li>A page for each main service: roof repairs, replacements, flat roofs, gutters, chimneys.</li>
<li>A page for each main town or area you cover, with real jobs you've done there, not the same text with the name swapped.</li>
<li>Honest price ranges for common jobs. Homeowners who can't find any figure often go elsewhere.</li>
<li>Answers to the questions homeowners ask: see <a href="/blog/questions-customers-ask-roofers">the ten they ask most</a>.</li></ul>
<p>The full checklist: <a href="/blog/roofing-website-that-gets-calls">what a roofing website needs to get calls</a>, and <a
href="/blog/roofing-price-questions">how to answer price questions</a>.</p>
<h2>5. Plan for storm season before it arrives</h2>
<p>After a storm, calls arrive all at once, everyone wants a visit first, and the roofer who answers gets the work. Before the
season:</p>
<ul><li>Decide how you'll prioritise: active leaks and safety first, then inspections, then quotes.</li>
<li>Write what you'll tell people about waiting times, and keep it honest.</li>
<li>Make sure every call and message is answered and logged with the address and the damage, so nothing is lost in the rush.</li>
<li>If you do insurance work, say so, and explain what photos and reports you provide (see <a
href="/blog/roofing-insurance-claim-conversations">talking to homeowners about insurance claims</a>).</li></ul>
<p>The full plan: <a href="/blog/storm-season-playbook-roofers">storm season playbook for roofing companies</a>, and
<a href="/blog/local-roofers-vs-storm-chasers">how local roofers win against storm chasers</a>. When hail hits:
<a href="/blog/hail-damage-roof-calls">handling the flood of hail damage calls</a>.</p>
<p>An AI receptionist answers every caller at the same time, takes the details, and puts the urgent ones through to you, so a
storm night fills your calendar instead of your voicemail.</p>
<h2>6. Follow up every quote</h2>
<p>Many roofing quotes go unanswered simply because nobody followed up. A short, friendly follow-up wins jobs you'd otherwise lose:
see <a href="/blog/follow-up-roofing-estimates">how to follow up on roofing estimates</a>.</p>
<p>For recurring work between replacements, offer <a href="/blog/roof-maintenance-plans">a roof maintenance plan</a>.
Before the estimate comes the first call: <a href="/blog/qualify-roofing-leads-on-the-phone">the questions that qualify a
roofing lead</a>, and <a href="/blog/book-roof-inspections-online">letting homeowners book inspections online</a>.</p>
<h2>7. Spend on ads last, and track them</h2>
<p>Paid ads (including Google's Local Services Ads where they're available) can bring steady leads, but every one you pay for and
then miss is money thrown away. Fix answering and follow-up first, then ask every new customer how they found you, so you know
what's paying for itself.</p>
<p>If you do buy leads, start with <a href="/blog/google-local-services-ads-roofers">Google Local Services Ads for roofers</a>.
A simple way to keep score: <a href="/blog/track-roofing-leads">tracking roofing leads from first call to signed contract</a>,
and <a href="/blog/roofing-lead-sources-compared">how the main roofing lead sources compare</a>. To plan the year, see
<a href="/blog/roofing-revenue-calendar">the roofing revenue calendar</a>; to grow the value of every customer, see
<a href="/blog/roof-repair-to-replacement-pipeline">turning repair customers into future replacements</a>.</p>
""",
    },
    "follow-up-roofing-estimates": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How to follow up on roofing estimates (scripts)",
        "title": "How to follow up on roofing estimates without being pushy (with scripts)",
        "description": "A simple follow-up plan for roofing quotes: when to get in touch, what to say, how to handle 'we're getting other quotes', and when to stop.",
        "related": ["blog/how-roofers-get-more-leads", "blog/questions-customers-ask-roofers", "industry/roofers"],
        "body": """
<p class="lead">Homeowners rarely say no to a roofing quote. They go quiet: they're busy, comparing prices, waiting to talk to a
partner, or worried about the cost. A polite, well-timed follow-up answers the question that's holding them back, and wins work
that would otherwise drift to someone else.</p>
<h2>Before you follow up: send a good estimate</h2>
<ul><li>Send it the same day as the visit, or the next morning, while they remember you.</li>
<li>Explain the problem in plain words, with photos from their roof.</li>
<li>Say what's included, what isn't, the guarantee, and how long the job takes.</li>
<li>End with one clear next step: "Reply or call to book a start date."</li></ul>
<h2>A follow-up timeline that works</h2>
<table class="cmp"><thead><tr><th>When</th><th>How</th><th>What it's for</th></tr></thead><tbody>
<tr><td>Day 2</td><td>Phone call</td><td>Check they received it and answer questions</td></tr>
<tr><td>Day 5 to 7</td><td>Email or message</td><td>Something useful: photos of a similar job, a review, the guarantee</td></tr>
<tr><td>Day 14</td><td>Phone call</td><td>Ask directly where they are with it</td></tr>
<tr><td>Day 30</td><td>Short email</td><td>Leave the door open, then stop</td></tr></tbody></table>
<h2>What to say</h2>
<p><strong>Day 2 call:</strong> "Hi, it's Sam from Oak Ridge Roofing. I sent over the quote for your roof on Tuesday and wanted to
check it came through. Is there anything in it I can explain?"</p>
<p><strong>Day 5 to 7 email:</strong> "Here are a few photos of a similar repair we finished last month nearby, in case it helps to
see the finished result. Happy to answer any questions."</p>
<p><strong>Day 14 call:</strong> "I'm planning the schedule for the next few weeks. Are you still thinking about the work, or has
something changed?" Then listen.</p>
<p><strong>Day 30 email:</strong> "I won't keep chasing. If you'd like to go ahead later, just reply and I'll check the price is
still right."</p>
<h2>Handling the usual replies</h2>
<ul><li><strong>"We're getting other quotes."</strong> "That's sensible. When you compare, check the guarantee and whether the price
includes scaffolding and waste removal. Happy to go through ours."</li>
<li><strong>"It's more than we expected."</strong> Explain what drives the price, and if there's a smaller option (a repair now, a
replacement later), offer it honestly.</li>
<li><strong>"We need to wait."</strong> Ask when would be a good time to check in, and note it down.</li></ul>
<h2>Be easy to reach when they're ready</h2>
<p>Customers often decide in the evening, then call or visit your website with one last question. If nobody answers, the moment can
pass. {brand} answers those calls and website chats at any hour, from your own prices and answers, and sends you the details, so
the homeowner who's ready to go ahead at 9pm reaches you. The follow-ups themselves are yours to make: it doesn't make outbound calls.</p>
""",
    },
    "dental-practice-missed-calls": {
        "date": NEW, "updated": NEW2, "topic": "appointments",
        "seo_title": "How dental practices can answer more calls",
        "title": "How dental practices can answer more calls without more front-desk staff",
        "description": "Where dental practices miss calls, quick fixes for the front desk, and how an AI receptionist can help with practical questions and booking requests.",
        "related": ["industry/dentists", "blog/will-callers-know-its-ai", "compare/ai-receptionist-vs-hiring-a-receptionist"],
        "body": """
<p class="lead">The phone rings most when your front desk is busiest: first thing, at lunchtime and when patients are checking in
and out. Every call that goes unanswered could be a new patient booking somewhere else, or an existing one with a problem.</p>
<h2>Where practices miss calls</h2>
<ul><li>Reception is serving a patient at the desk.</li><li>The morning rush, when patients call about same-day problems.</li>
<li>Lunch breaks and staff vacations.</li><li>Evenings and weekends, when people finally have time to book.</li></ul>
<h2>Quick fixes</h2>
<ul><li><strong>Put the answers on your website</strong>: fees for common treatments, whether you're taking new patients,
finance options, parking and opening hours. Every question answered there is a call you don't have to take.</li>
<li><strong>Give urgent calls a clear path</strong>: tell patients in pain exactly what to do and when the practice can see them.</li>
<li><strong>Offer online booking requests</strong>, so evening visitors can ask for a slot instead of calling tomorrow.</li>
<li><strong>Set a call-back promise you can keep</strong>, like "the same morning", and keep it.</li></ul>
<h2>Where an AI receptionist helps</h2>
<p>An AI receptionist can take the practical calls and chats while your team looks after the patients in front of them: opening
hours, location and parking, whether you're taking new patients, fees from your price list, finance options, and booking or
rescheduling requests for your team to confirm. Urgent cases like severe pain or swelling are flagged and passed to your team
right away.</p>
<h2>What it should never handle</h2>
<p>Be clear about the line. {brand} doesn't give clinical advice: it passes anything clinical to your team. It also isn't HIPAA
compliant and doesn't sign business associate agreements, so it shouldn't be used to collect or discuss patients' health
information. Keep it to the practical questions and booking requests, which are most of the calls anyway. In the UK, data is
handled under UK GDPR, as set out in our privacy policy.</p>
<h2>A simple plan</h2>
<ol><li>Count the calls you miss in a week, and when.</li><li>Put fees and new-patient information on your website.</li>
<li>Let an assistant answer the practical questions on your website and the calls your team can't reach.</li>
<li>Review the conversations weekly, and add answers to anything patients ask that it didn't know.</li></ol>
""",
    },
    "salon-late-night-bookings-no-shows": {
        "date": NEW, "updated": NEW2, "topic": "appointments",
        "seo_title": "Salons: catch late-night bookings and cut no-shows",
        "title": "Salons: how to catch late-night booking requests and cut no-shows",
        "description": "How salons, barbers and beauty businesses answer booking requests at any hour and cut no-shows with deposits, reminders and clear policies.",
        "related": ["industry/salons", "blog/does-my-website-need-a-chatbot", "blog/add-chat-to-your-website"],
        "body": """
<p class="lead">Clients browse treatments late in the evening, after the salon has closed, and book with whoever replies first.
Then some of the appointments you do fill don't show up. Here's how to deal with both.</p>
<h2>Catch the evening bookings</h2>
<ul><li><strong>Make prices and durations easy to find.</strong> "How much is a balayage and how long does it take?" is the most
common question; put the answer on your website and Instagram.</li>
<li><strong>Link your booking page everywhere</strong>: your Instagram bio, Google Business Profile and every page of your site.</li>
<li><strong>Answer questions instantly.</strong> A client who can't get an answer at 10pm books somewhere that can. A chat assistant
on your website answers from your own price list and policies at any hour.</li>
<li><strong>Explain patch tests up front</strong>, so new color clients book the test before the appointment, not on the day.</li></ul>
<h2>Cut no-shows</h2>
<ul><li><strong>Take a deposit</strong> for long or high-value appointments, through your booking system. Clients who've paid
something turn up.</li>
<li><strong>Send reminders</strong> two days and a few hours before, by text or email. Most booking systems do this automatically.</li>
<li><strong>Make your cancellation policy clear when they book</strong>, not afterwards, and apply it consistently.</li>
<li><strong>Make rescheduling easy.</strong> Clients who can move an appointment in one message don't simply not come.</li>
<li><strong>Keep a waiting list</strong> and offer canceled slots to the next person right away.</li></ul>
<h2>Where {brand} fits</h2>
<p>{brand} answers your website chat and calls while you're with a client: it explains your services, prices, durations and patch
test policy, tells clients your cancellation terms, and books into your Google Calendar or takes the request for you to confirm. It
doesn't take deposits or send reminders, so keep those in your booking system; it makes sure the evening inquiry becomes a booking
in the first place.</p>
""",
    },
    "hvac-seasonal-call-rush": {
        "date": NEW, "topic": "trades",
        "seo_title": "How HVAC companies handle the seasonal call rush",
        "title": "How HVAC companies can handle the summer and winter call rush",
        "description": "How heating and air conditioning companies prepare for the first cold snap or heatwave: servicing, triage rules, wait times and answering every caller.",
        "related": ["industry/hvac", "blog/after-hours-answering-options", "blog/ai-receptionist-emergencies-angry-callers"],
        "body": """
<p class="lead">The first cold snap or heatwave brings more calls in a day than a normal week. Customers call whoever answers
first, and the companies that come out ahead are the ones that planned for it before it started.</p>
<h2>Before the season</h2>
<ul><li><strong>Fill the quiet months with servicing.</strong> Contact last year's customers in spring and fall to book
maintenance before the rush. A serviced system is less likely to break down in a heatwave.</li>
<li><strong>Offer maintenance plans</strong>, and decide how plan members are prioritised when it gets busy.</li>
<li><strong>Stock common parts</strong> for the systems you see most.</li></ul>
<h2>Write your triage rules</h2>
<p>When everyone wants a visit today, decide in advance who comes first, and write it down so whoever answers the phone applies it
the same way:</p>
<ol><li>Safety: gas smells, carbon monoxide alarms. The caller is told to leave and call the emergency line first.</li>
<li>Vulnerable people without heating or cooling: babies, elderly or unwell residents.</li>
<li>No heating or cooling at all.</li><li>Partial faults, noises, servicing and quotes.</li></ol>
<h2>Be honest about wait times</h2>
<p>Customers cope with waiting much better than with silence. Tell callers your current lead time, take their details, and give
simple checks they can do meanwhile: thermostat settings, the breaker, the furnace filter, and whether the outdoor unit is iced up or blocked.</p>
<h2>Answer every caller</h2>
<p>In a rush, the phone is the bottleneck. One person can take one call at a time; the rest go unanswered and try your competitor. An AI
receptionist answers every caller at the same time, asks your triage questions, takes the address and the error code, books
servicing into free slots and puts genuine emergencies through to your on-call technician.</p>
<h2>Cover nights and weekends</h2>
<p>Breakdowns don't wait for Monday. Decide what's handled after hours and by whom, and make sure routine calls are answered and
booked without waking anyone. See <a href="/blog/after-hours-answering-options">after-hours answering options</a>.</p>
<h2>After the rush</h2>
<p>Look back at what came in: how many calls, how many you missed, which questions came up again and again. Put those answers on
your website and in your assistant's answers before next season.</p>
""",
    },

    # ---------- for roofing companies ----------
    "answering-service-for-roofers": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Choosing a roofing answering service: 7 things to check",
        "title": "Choosing an answering service for your roofing company: what to check before you sign up",
        "description": "What a roofing company needs from an answering service: 24/7 cover, storm surges, leak triage, the right details and booked inspections.",
        "related": ["industry/roofers", "blog/roof-leak-call-script", "blog/storm-season-playbook-roofers",
                    "compare/ai-receptionist-vs-answering-service"],
        "body": """
<p class="lead">Most answering services are built for doctors' offices and law firms. A roofing company's calls are different:
they spike after storms, some are genuine emergencies, and the caller wants to know if you cover their area and roughly what it
costs before they'll book. Here's what to check before you pay anyone to answer your phone.</p>
<h2>1. It answers every call, at any hour, at the same time</h2>
<p>After a hailstorm or high winds, dozens of homeowners call in the same evening. A service with a handful of agents puts callers in
a queue, and a homeowner with water coming in won't wait. Ask what happens to the tenth caller in the same five minutes, and what
nights, weekends and holidays cost.</p>
<h2>2. It can tell a leak from a quote request</h2>
<p>"Water is dripping through my bedroom ceiling" and "I'd like a quote for a new roof next spring" need very different handling.
A good service asks a few triage questions, gives simple safety advice you've approved (move valuables, catch the drips, keep away
from wet wiring) and gets the emergency to your on-call phone. See our <a href="/blog/roof-leak-call-script">roof leak call
script</a> for the questions that matter.</p>
<h2>3. It takes the details you actually need</h2>
<p>A message that says "Call John back" is not a lead. Every call should come with:</p>
<ul><li>Name, phone number and the property's full address.</li><li>What's wrong, in the caller's words, and when it started.</li>
<li>Roof type if they know it (shingle, tile, metal, flat).</li><li>Whether it's storm damage and whether they're claiming on insurance.</li>
<li>How urgent it is, and when they're free for an inspection.</li></ul>
<h2>4. It answers questions instead of just taking messages</h2>
<p>Callers ask: do you cover my area, are inspections free, roughly what does a repair cost, are you licensed and insured, do you
help with insurance claims? A service working from a generic script says "someone will call you back". One that knows your answers
keeps the homeowner from calling the next roofer.</p>
<h2>5. It books the inspection</h2>
<p>The best outcome of a call is a time in your calendar, not a message. Check whether the service can see your free slots and book
inspections directly, or at least offer the caller a time window your team confirms.</p>
<h2>6. You can see every conversation</h2>
<p>You should be able to read or listen to every call, so you know what was promised and can fix anything that's wrong.</p>
<h2>7. The price makes sense in a storm month</h2>
<p>Per-minute pricing looks cheap in a quiet month and painful after a storm, which is exactly when you need it. A flat monthly price
is easier to plan around. See <a href="/blog/ai-receptionist-cost">what an AI receptionist costs</a>.</p>
<h2>Human answering service or AI receptionist?</h2>
<p>A human service brings judgment on unusual calls. An AI receptionist answers every caller at once, day and night, from your own
prices and service area, for a fixed price. Many roofing companies find that most of their calls are the same few questions, which
is where AI does well. We compare them honestly in <a href="/compare/ai-receptionist-vs-answering-service">AI receptionist vs
answering service</a>.</p>
<p>{brand} was built with roofers in mind: it quotes only from your price ranges, checks the caller is in your area, books
inspections, puts leaks through to you and answers your website chat too. You can set it up and test it free.</p>
""",
    },
    "roof-leak-call-script": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roof leak call script: what to ask and say",
        "title": "What to say when a homeowner calls with a roof leak (a call script for roofers)",
        "description": "A script for roof leak calls: the questions to ask, the safety advice to give, how to set expectations and the details your crew needs.",
        "related": ["blog/storm-season-playbook-roofers", "blog/answering-service-for-roofers", "blog/after-hours-call-script"],
        "body": """
<p class="lead">A homeowner with water coming through the ceiling is stressed and calling down a list of roofers. The one who
calms them down, asks the right questions and gives a clear next step usually gets the job. Here's a script anyone answering your
phone can follow.</p>
<h2>1. Reassure them first</h2>
<p>"I'm sorry, that's stressful. Let's get this taken care of. I just need a few quick details."</p>
<h2>2. Check it's safe</h2>
<ul><li>"Is the water near any lights or electrical outlets?" If it is: "Please keep away from them, and if it's safe to
do so, switch off that circuit at the breaker panel."</li>
<li>"Is the ceiling bulging or sagging?" If it is: "Please keep everyone out of that room until we get there."</li></ul>
<p>Only give safety advice you're comfortable with, and never ask a homeowner to go up on the roof.</p>
<h2>3. Help them limit the damage</h2>
<p>"If you can, move anything valuable out of the way, put a bucket or towels under the drip, and take a few photos of the damage.
Your insurer may ask for them."</p>
<h2>4. Ask the questions your crew needs</h2>
<ol><li>The full address of the property, and the best number to reach them on.</li>
<li>Where the water is coming in (which room, near a chimney, skylight or wall?).</li>
<li>When it started, and whether it's still coming in now.</li><li>Roof type if they know it (shingle, tile, metal, flat).</li>
<li>Was there a storm? Are they planning an insurance claim?</li><li>Is there access for a ladder, and any pets or gate codes?</li></ol>
<h2>5. Set expectations honestly</h2>
<p>"Our team will call you back within the hour to arrange a visit. If we can't get to you today, we'll talk you through a temporary
fix and book you in first thing." Only promise what you can deliver; a missed promise loses the job faster than an honest wait.</p>
<h2>6. Read the details back</h2>
<p>"Just to check: 12 Oak Street, water coming through the back bedroom ceiling since this afternoon, your number is... Is that
right?" A wrong digit in a phone number is a lost job.</p>
<h2>7. Get it to the right person, now</h2>
<p>An emergency shouldn't wait in an inbox. Put the call through to whoever is on call, or send an urgent alert with all the details.
Routine inquiries can wait for the morning; leaks can't.</p>
<h2>Making it automatic</h2>
<p>{brand} follows this script on every call and website chat, day and night. You decide what counts as urgent and what safety
advice it gives; it takes the address and details, and puts the call through to your on-call phone or sends you an urgent alert,
so a leak at 11pm reaches you instead of your voicemail.</p>
""",
    },
    "storm-season-playbook-roofers": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Storm season playbook for roofing companies",
        "title": "Storm season playbook for roofing companies: before, during and after the surge",
        "description": "How roofing companies prepare for storm season and handle the surge after hail and high winds: triage, wait times, trust and follow-up.",
        "related": ["blog/roof-leak-call-script", "blog/answering-service-for-roofers", "blog/roofing-insurance-claim-conversations",
                    "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">One storm can bring more calls in a night than a normal month. The roofing companies that come out ahead aren't
always the biggest; they're the ones that answered, triaged sensibly and kept homeowners informed. Here's a plan you can put in
place before the next one.</p>
<h2>Before the season</h2>
<ul><li><strong>Decide your triage order</strong>: active leaks and safety risks first, then tarping and temporary repairs, then
inspections, then quotes for full replacements.</li>
<li><strong>Line up materials and help</strong>: tarps, common shingles and flashing, and subcontractors you trust.</li>
<li><strong>Write your messages in advance</strong>: what you'll tell callers about wait times, temporary repairs and insurance.</li>
<li><strong>Make sure every call is answered</strong>, even when the whole crew is on roofs. Decide now who or what answers the
overflow; see <a href="/blog/answering-service-for-roofers">what to look for in an answering service</a>.</li>
<li><strong>Update your website</strong> with a storm damage page: what to do now, how inspections work, how you help with
insurance, and how to reach you.</li></ul>
<h2>During the surge</h2>
<ul><li><strong>Answer every caller, even if you can't come today.</strong> A homeowner who gets a clear answer and a time will
often wait for you; one who reaches voicemail calls someone else.</li>
<li><strong>Triage on the call</strong> with a few questions: is water coming in now, where, is anyone at risk? Our <a
href="/blog/roof-leak-call-script">roof leak call script</a> covers them.</li>
<li><strong>Be honest about wait times</strong>, and give simple advice while they wait.</li>
<li><strong>Log every inquiry with the address and the damage</strong>, so nothing gets lost in a pile of sticky notes.</li>
<li><strong>Group visits by area</strong> to fit more inspections into a day.</li></ul>
<h2>Be easy to trust</h2>
<p>After big storms, homeowners are warned about out-of-town "storm chasers". Make it easy to see you're local and legitimate: your
business address, license and insurance details where they apply, real reviews from the area, and a named person who'll visit. Never
pressure anyone to sign on the spot.</p>
<h2>Document everything</h2>
<p>Photos before, during and after, notes on what you found, and dates. Homeowners and insurers both need them, and it protects
you if there's a dispute.</p>
<h2>After the surge</h2>
<ul><li><strong>Work through the list</strong>: every inspection you couldn't do yet gets a call and a date.</li>
<li><strong>Follow up every estimate</strong>; many storm jobs are won on the second contact. See <a
href="/blog/follow-up-roofing-estimates">how to follow up on roofing estimates</a>.</li>
<li><strong>Ask every finished customer for a review</strong>, while the work is fresh.</li>
<li><strong>Look back</strong>: how many calls came in, how many were missed, how long people waited. Fix the biggest gap before
the next storm.</li></ul>
<p>{brand} answers every caller at the same time, whatever the hour, takes the address and the damage, books inspections into your
free slots and puts the urgent ones through to you, so a storm night fills your calendar instead of your voicemail.</p>
""",
    },
    "google-business-profile-for-roofers": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Google Business Profile for roofers: a setup guide",
        "title": "Google Business Profile for roofers: a step-by-step setup that brings in calls",
        "description": "How roofers set up a Google Business Profile that brings in calls: categories, service areas, services, photos, reviews and mistakes to avoid.",
        "related": ["blog/get-more-roofing-reviews", "blog/roofing-website-that-gets-calls", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">When a homeowner searches "roofer near me", the map results usually come before any website. Those results come
from Google Business Profiles. A complete, active profile is one of the cheapest ways a roofing company can get more calls.</p>
<h2>1. Claim and verify your profile</h2>
<p>Search for your business on Google Maps, or go to Google Business Profile and add it. Google will ask you to verify that you're
the owner, often with a short video showing your business, vehicles or tools. Use your real business name, exactly as it appears on
your signage and paperwork.</p>
<h2>2. Choose the right categories</h2>
<p>Your primary category matters most: <strong>Roofing contractor</strong> for most roofers. Add secondary categories only for
work you really do, such as gutter cleaning service or skylight contractor.</p>
<h2>3. Set it up as a service-area business</h2>
<p>If customers don't come to your premises, hide your address and list the towns or areas you serve instead. Keep the list to the
places you genuinely want work in.</p>
<h2>4. Add your services, with descriptions</h2>
<p>List each service (roof repair, roof replacement, flat roofs, gutters, chimney repairs, storm damage inspections) with a short,
plain description. It helps Google match you to more specific searches.</p>
<h2>5. Write a description that helps a homeowner decide</h2>
<p>What you do, where, how long you've been doing it, whether inspections are free, and any warranties or guarantees. Write for the
homeowner, not for Google.</p>
<h2>6. Add photos regularly</h2>
<p>Real photos of real jobs: before and after, your crew at work, your vans with your name on. Add a few every month; an active
profile looks like an active business.</p>
<h2>7. Make sure the phone is answered</h2>
<p>Your profile's main job is to make the phone ring. The phone number on it should be one that's always answered, including when
you're on a roof, and your hours should be accurate. A profile that sends calls to voicemail wastes all the work above.</p>
<h2>8. Get reviews, and reply to all of them</h2>
<p>Reviews affect both where you appear and whether people call. Ask every customer, and reply to every review, good or bad,
briefly and politely. See <a href="/blog/get-more-roofing-reviews">how roofers get more Google reviews</a>.</p>
<h2>Mistakes to avoid</h2>
<ul><li>Adding keywords or town names to your business name. It's against Google's guidelines and can get your profile suspended.</li>
<li>Using a virtual office or someone else's address.</li><li>Several profiles for the same business.</li>
<li>Letting your hours, phone number or website link go out of date.</li></ul>
""",
    },
    "get-more-roofing-reviews": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How roofers get more Google reviews",
        "title": "How roofers get more Google reviews (without being awkward about it)",
        "description": "A simple, rule-friendly way for roofing companies to get more Google reviews: when to ask, what to say, "
                       "how to reply to bad reviews, and what not to do.",
        "related": ["blog/google-business-profile-for-roofers", "blog/roofing-website-that-gets-calls", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">For a roofing company, reviews do two jobs: they help you show up in local search, and they're what a homeowner
reads before deciding whether to call. Most happy customers are glad to leave one; they just need to be asked at the right moment,
in a way that takes thirty seconds.</p>
<h2>When to ask</h2>
<p>On the day the job is finished, while the customer is looking at their new roof and the crew has just tidied up. Satisfaction is
highest then, and it drops quickly once life moves on.</p>
<h2>How to ask</h2>
<ul><li><strong>In person first</strong>: "We'd really appreciate a quick Google review. It helps other homeowners find us. I'll
text you the link."</li>
<li><strong>Then send the direct link</strong> by text or email the same day. In your Google Business Profile, look for "Ask for
reviews" to get a short link that opens the review box directly.</li>
<li><strong>One reminder</strong> a few days later is fine. More than that is pestering.</li></ul>
<h2>What to say in the message</h2>
<p>"Hi Sarah, thanks again for choosing us for your roof. If you have a minute, a Google review would really help us: [link]. Thank
you! – Mike, Oak Ridge Roofing"</p>
<h2>Ask everyone, not just the happy ones</h2>
<p>Google's rules don't allow "review gating" (only asking customers you think will be positive), and offering discounts or gifts
for reviews isn't allowed either. In the US, the FTC also bans fake reviews and buying reviews. Ask every customer, and let the
reviews be genuine. Honest reviews with the odd four-star are more believable anyway.</p>
<h2>Reply to every review</h2>
<p><strong>Good reviews:</strong> thank them by name and mention the job ("Glad the new roof is keeping you dry, Sarah").</p>
<p><strong>Bad reviews:</strong> reply calmly, without arguing, and offer to put it right offline: "We're sorry to hear this. Please
call me on [number] so I can look into it." Future customers read your reply as much as the complaint.</p>
<h2>Turn reviews into calls</h2>
<p>Put your best reviews on your website, next to the service they're about, and make sure the phone number on your profile is
answered every time. A homeowner who has just read ten great reviews and reaches voicemail still calls the next roofer.</p>
""",
    },
    "roofing-website-that-gets-calls": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roofing website: what it needs to get calls",
        "title": "What a roofing company website needs to turn visitors into inspections",
        "description": "The pages and features a roofing website needs to rank locally and turn visitors into booked inspections, with a checklist for this week.",
        "related": ["blog/google-business-profile-for-roofers", "blog/roofing-price-questions", "blog/questions-customers-ask-roofers",
                    "blog/add-chat-to-your-website"],
        "body": """
<p class="lead">A roofing website has one job: get the homeowner to call, chat or book an inspection. Most lose visitors because
they don't quickly answer three questions: do you work in my area, roughly what will it cost, and how do I book?</p>
<h2>The pages you need</h2>
<ul><li><strong>A home page</strong> that says what you do and where in the first heading: "Roof repairs and replacements in
Springfield and surrounding towns".</li>
<li><strong>A page for each main service</strong>: roof repair, roof replacement, flat roofs, storm damage, gutters, chimneys. Each
one describes the work, the signs a homeowner might notice, how long it takes and price ranges.</li>
<li><strong>A page for each main area</strong> you cover, with real jobs and photos from there. Not the same page with the town
name swapped: Google ignores those and homeowners notice.</li>
<li><strong>A storm damage page</strong>: what to do now, how your inspections work and how you help with insurance.</li>
<li><strong>A frequently asked questions page</strong>: see <a href="/blog/questions-customers-ask-roofers">the ten questions
homeowners ask roofers</a>.</li>
<li><strong>Reviews and a gallery</strong> of before and after photos.</li></ul>
<h2>What builds trust</h2>
<ul><li>License and insurance details where they apply, and any manufacturer certifications.</li>
<li>Your warranty or guarantee, in plain words.</li><li>A real address and real names and faces.</li>
<li>Financing options, if you offer them.</li></ul>
<h2>Make it easy to get in touch</h2>
<ul><li>Your phone number at the top of every page, tappable on a phone, and answered whenever it rings.</li>
<li>One clear button on every page: book a free inspection.</li><li>A short form: name, number, address and the problem.</li>
<li>An assistant that answers questions instantly, evenings and weekends included.</li></ul>
<h2>Show prices</h2>
<p>Homeowners compare. A roofer who gives honest ranges for common jobs gets the call; one who says nothing gets skipped. See <a
href="/blog/roofing-price-questions">how to answer price questions</a>.</p>
<h2>Technical basics</h2>
<ul><li>Fast on a phone, since most homeowners will visit on one.</li>
<li>A clear title and description on every page, with the service and the area.</li>
<li>Your business name, address and phone number the same everywhere online.</li>
<li>Structured data for a local business (schema.org has a RoofingContractor type), which most website builders and SEO plugins can add.</li></ul>
<h2>A checklist for this week</h2>
<ol><li>Put your service and area in your home page heading.</li><li>Add price ranges to your top three services.</li>
<li>Make your phone number tappable on every page.</li><li>Add five recent reviews and five before-and-after photos.</li>
<li>Make sure evening visitors get an answer: <a href="/blog/add-chat-to-your-website">add a chat assistant in ten minutes</a>.</li></ol>
""",
    },
    "roofing-price-questions": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How roofers should answer 'how much will it cost?'",
        "title": "How to answer \"how much will my roof cost?\" on the phone and on your website",
        "description": "How roofers can answer price questions honestly without quoting blind: give a range, explain what affects it, and book the inspection.",
        "related": ["blog/roofing-website-that-gets-calls", "blog/questions-customers-ask-roofers", "blog/follow-up-roofing-estimates"],
        "body": """
<p class="lead">"How much will it cost?" is the question almost every homeowner asks first. Answer "it depends, we'd need to see
it" and many will hang up and call someone who gives them a number. You can't quote a roof you haven't seen, but you can give an
honest range and a reason to book.</p>
<h2>Why a range beats "it depends"</h2>
<p>The homeowner isn't asking for a binding quote. They're checking whether you're in their budget and whether you're straight with
them. A range answers both. It also filters out people who were never going to afford the job, before you drive out.</p>
<h2>A three-part answer</h2>
<ol><li><strong>Give the range</strong>: "Most repairs like that are between [low] and [high]."</li>
<li><strong>Say what moves it</strong>: "It depends on the size of the area, the roof's pitch and what we find underneath."</li>
<li><strong>Offer the next step</strong>: "Inspections are free, and we'll give you a fixed price afterwards. Can I book you in?"</li></ol>
<h2>Know your own numbers</h2>
<p>Write down ranges for your most common jobs from your own past invoices, not from national averages: small repairs, replacing a
section, flashing and chimney work, gutters, flat roof repairs, full replacements by roof size. Update them when material prices
change.</p>
<h2>What to explain about the price</h2>
<ul><li>Roof size and pitch, and how easy it is to access.</li><li>Materials: shingle, tile, metal, flat-roof membranes.</li>
<li>What's underneath: rotten decking or damaged underlayment adds cost.</li>
<li>Removing the old roof, and disposal.</li><li>Permits, where they're needed.</li></ul>
<h2>On your website</h2>
<p>Put the same ranges on your service pages, with the same explanation. Homeowners who've seen a range before they call are
easier to talk to, and pages that answer cost questions are what people find when they search for them.</p>
<h2>Things never to do</h2>
<ul><li>Quote an exact price for work you haven't seen.</li><li>Give a lowball figure to get in the door.</li>
<li>Let different people on your team give different numbers for the same job.</li></ul>
<h2>Consistent answers, every time</h2>
<p>{brand} quotes only from the price ranges you set, always says the final price follows an inspection, and offers to book one.
If a homeowner asks about a job that isn't on your list, it doesn't guess: it takes the details for your team to quote.</p>
""",
    },
    "roofing-insurance-claim-conversations": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Talking to homeowners about roof insurance claims",
        "title": "How roofers can talk to homeowners about insurance claims (and stay on the right side of the rules)",
        "description": "How roofers can help homeowners with storm damage insurance claims: the first call, documentation, and the lines a contractor shouldn't cross.",
        "related": ["blog/storm-season-playbook-roofers", "blog/roof-leak-call-script", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">After a storm, many homeowners' first question isn't "how much?" but "will my insurance cover it?". Roofers who
can explain the process clearly win trust and work. Roofers who overpromise, or step into the insurer's role, can get into
trouble. Here's how to help without crossing the line. This is general guidance, not legal advice: rules differ by state and
country.</p>
<h2>On the first call</h2>
<ul><li>Ask whether the damage followed a storm, and when.</li>
<li>Suggest they take photos and check their policy, and that they contact their insurer promptly; many policies have time limits.</li>
<li>Explain what you do: "We'll inspect the roof, document the damage with photos and give you a written report and estimate
you can share with your insurer."</li>
<li>Don't promise the claim will be approved, or how much it will pay.</li></ul>
<h2>Documentation that helps homeowners</h2>
<ul><li>Dated photos of the damage, close up and wide, plus the roof as a whole.</li>
<li>A written report: what's damaged, likely cause, and what needs doing.</li>
<li>An itemised estimate.</li><li>Notes of any temporary repairs, like tarping, with photos.</li></ul>
<h2>Lines a contractor shouldn't cross</h2>
<ul><li><strong>Negotiating the claim for the homeowner.</strong> In many US states, only the homeowner or a licensed public
adjuster can do that, and a contractor acting as one without a license breaks the law.</li>
<li><strong>Waiving or covering the deductible.</strong> Several states prohibit it, and it can amount to insurance fraud.</li>
<li><strong>Inflating damage or estimates.</strong> It's fraud, and it puts the homeowner at risk too.</li>
<li><strong>Pressure to sign on the spot.</strong> Some states give homeowners the right to cancel storm-repair contracts within
a set period, especially for door-to-door sales.</li></ul>
<p>Check your own state's or country's rules, and if you're unsure, ask your trade association or a lawyer.</p>
<h2>What homeowners appreciate</h2>
<ul><li>A clear explanation of the steps: inspection, report, their claim, the insurer's adjuster, approval, the work.</li>
<li>Being available when the insurer's adjuster visits, if the homeowner wants you there.</li>
<li>Straight answers about timing and what happens if the insurer approves less than the estimate.</li></ul>
<h2>Answer the question before they ask someone else</h2>
<p>"Do you help with insurance claims?" is one of the most common questions after a storm, often asked at night. {brand} answers it
with your own approved wording, takes the address and the damage, and books the inspection, without promising anything about the
claim itself.</p>
""",
    },
    "roofing-markup-vs-margin": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roofing pricing: markup vs margin, worked out",
        "title": "Are you underpricing your roofing jobs? Markup vs margin, worked out",
        "description": "Why a 30% markup isn't a 30% margin, how to price roofing jobs so overheads are covered, and a worked "
                       "example you can redo with your own numbers.",
        "related": ["blog/roofing-price-questions", "blog/roofing-estimates-homeowners-accept", "blog/shared-roofing-leads-worth-it"],
        "body": """
<p class="lead">Plenty of roofing companies are busy all year and still wonder where the money went. Very often the answer is one
small mix-up in the pricing: treating markup and margin as the same thing. They aren't, and the gap between them comes straight out
of your pocket.</p>
<h2>The difference in one sentence</h2>
<p><strong>Markup</strong> is what you add on top of your costs, as a percentage of the costs. <strong>Margin</strong> is what you
keep, as a percentage of the price. Same dollar figure, two different percentages.</p>
<h2>A worked example</h2>
<p>Say a re-roof costs you 10,000 in materials, labor, disposal and permits. You want to keep 30% of what the customer pays.</p>
<p><strong>If you add a 30% markup:</strong> 10,000 + 3,000 = a price of 13,000. You keep 3,000 of 13,000, which is a margin of
about 23%, not 30%.</p>
<p><strong>To actually keep 30%:</strong> divide the cost by 0.70. 10,000 ÷ 0.70 = about 14,286. You keep 4,286, and 4,286 is 30%
of 14,286.</p>
<p>That's a difference of nearly 1,300 on one job. Across fifty jobs a year, it's the price of a new truck.</p>
<p>The quick rule: <em>price = cost ÷ (1 − the margin you want)</em>. For a 25% margin divide by 0.75; for 35%, divide by 0.65.</p>
<h2>The costs people forget</h2>
<p>The margin above only works if "cost" really is everything the job costs you. The ones that slip through most often:</p>
<ul><li>Time spent on the estimate visit, including driving there.</li><li>Dumpster rental and dump fees.</li>
<li>Fuel, vehicle wear and equipment.</li><li>Callbacks to fix small issues after the job.</li>
<li>Permits, and the time it takes to get them.</li><li>Extra decking or timber you find once the old roof is off.</li></ul>
<h2>Don't forget the overheads</h2>
<p>Insurance, the office, software, phones, marketing, your own salary. These don't belong to any one job, but every job has to
help pay for them. A simple way to check: add up a year of overheads and divide by the number of working days. That's what each
day on a roof has to cover before you make a dime of profit. If a three-day job only leaves enough margin to cover two days of
overheads, it's losing money, however busy it makes you feel.</p>
<h2>What to do with this</h2>
<ol><li>Take your last five finished jobs and work out the true cost of each, forgotten items included.</li>
<li>Divide what you kept by what you charged. That's your real margin.</li>
<li>Compare it to the margin you thought you were making.</li>
<li>Re-do your price ranges using <em>cost ÷ (1 − margin)</em>, and quote unknowns (like rotten decking) as a separate price
per sheet or per square, so a surprise doesn't eat the profit.</li></ol>
<p>It's twenty minutes with a calculator, and it's the most profitable twenty minutes you'll spend this month. Once your ranges are
right, give them out confidently: see <a href="/blog/roofing-price-questions">how to answer "how much will it cost?"</a>.</p>
""",
    },
    "roofing-estimates-homeowners-accept": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How to write roofing estimates homeowners accept",
        "title": "How to write a roofing estimate homeowners actually say yes to",
        "description": "What to put in a roofing estimate so homeowners understand it, trust it and sign it: scope, line items, "
                       "materials, warranty, exclusions, options and photos.",
        "related": ["blog/follow-up-roofing-estimates", "blog/roofing-markup-vs-margin", "blog/roofing-price-questions"],
        "body": """
<p class="lead">Put yourself in the homeowner's place. They've had three roofers round. Now three estimates sit on the kitchen
table: one is a single line with a total, one is four pages of jargon, and one explains what's wrong, what you'll do and what it
costs, with photos of their own roof. Which one gets signed?</p>
<h2>Start with what you found, not the price</h2>
<p>The first thing on the page should be a short, plain description of the problem: "Several shingles on the north slope are
missing and the flashing around the chimney has pulled away, which is where the water in the back bedroom is coming from." Add two
or three photos from the inspection. Most homeowners have never been on their roof; showing them is half the sale.</p>
<h2>Then what you'll do</h2>
<p>Describe the work in the order it happens: strip, check and replace decking where needed, underlayment, the new roof covering,
flashing, ventilation, clean-up. Name the materials and the brand where it matters, so they can compare like with like against
the other quotes.</p>
<h2>Split the price so it makes sense</h2>
<p>A single total invites the question "why so much?". A few clear lines (removal and disposal, materials, labor, flashing and
extras, permits) answers it before it's asked. You don't need to itemise every nail.</p>
<h2>Deal with the unknowns up front</h2>
<p>The biggest source of arguments is the surprise once the old roof is off. Put it in writing: "If any decking is rotten, we'll
replace it at [price] per sheet, and we'll show you before we do." A homeowner who's been warned accepts it; one who hasn't feels
cheated.</p>
<h2>Offer a choice, not an ultimatum</h2>
<p>Two or three options often do better than one: a repair now, a mid-range replacement, and a premium one with a longer warranty.
People like to choose, and it changes their question from "this roofer or another?" to "which of these?". Keep the options honest:
don't invent a bad one just to make the middle look good.</p>
<h2>The small print that builds trust</h2>
<ul><li>The warranty or guarantee on workmanship and materials, in plain words.</li>
<li>How long the job takes and when you could start.</li><li>Payment terms: deposit, stages, final payment.</li>
<li>What happens if the weather turns.</li><li>How long the price is valid for.</li>
<li>Your license and insurance details, where they apply.</li></ul>
<h2>Send it fast, and make it easy to say yes</h2>
<p>Same day, or the next morning. Finish with exactly how to go ahead: "Reply to this email or call [number] to book your start
date." Then make sure that number is answered when they call, which is often the evening they decide. After that, a polite
follow-up does the rest: see <a href="/blog/follow-up-roofing-estimates">how to follow up on roofing estimates</a>.</p>
""",
    },
    "shared-roofing-leads-worth-it": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Are paid roofing leads worth it? Do the math",
        "title": "Are paid roofing leads worth it? How to work out your real cost per job",
        "description": "Paid roofing leads look cheap until you count the ones you don't win. How to work out cost per job, why speed decides, and when to stop paying.",
        "related": ["blog/how-fast-to-respond-to-leads", "blog/how-roofers-get-more-leads", "blog/roofing-markup-vs-margin"],
        "body": """
<p class="lead">Lead services sell you homeowners who've asked for roofing quotes, often the same homeowner to several roofers
at once. Some roofers swear by them; others say they're a waste of money. Both can be right. It comes down to one number most
people never work out: what a <em>job</em> costs you, not what a lead costs you.</p>
<h2>Cost per lead is the wrong number</h2>
<p>Suppose leads cost 60 each and you win one in eight. Each job has cost you 8 × 60 = 480 in leads, before any other costs. If
your typical repair keeps you 400 of profit, you're paying to work. If your typical job is a replacement that keeps 3,000, the
same leads are a bargain.</p>
<p>The sum: <em>cost per job = cost per lead ÷ the share of leads you win</em>. Win one in five, and 60 leads cost 300 per job. Win
one in fifteen and it's 900.</p>
<h2>What changes your win rate</h2>
<p>With shared leads, the homeowner can hear from several companies within minutes. Two things usually decide who gets the
visit:</p>
<ul><li><strong>Who gets through first.</strong> A lead called back in five minutes is a very different lead from one called back
after lunch. If you're on a roof when it arrives, you've already lost the race unless something answers for you.</li>
<li><strong>Who answers the question properly.</strong> The homeowner wants to know if you cover them, roughly what it'll cost and
when you can come. The roofer who answers all three books the inspection.</li></ul>
<p>Then there's the other side: homeowners who call <em>you</em> back after the lead service passed on your details, often in the
evening. If that call goes to voicemail, you've paid for a lead and then let it go.</p>
<h2>Track it for a month</h2>
<p>Keep a simple list: every lead, where it came from, how long until you spoke to them, whether you inspected, whether you won.
After a month you'll know your cost per job by source, and whether speed is costing you work. It's usually obvious which sources to
keep.</p>
<h2>When to stop paying</h2>
<p>If a source's cost per job is more than you keep from an average job, stop, or fix your response time first and test again. And
put the money into leads you don't share: a Google Business Profile that's kept up, reviews, and a website that answers questions.
See <a href="/blog/how-roofers-get-more-leads">how roofing companies get more leads</a>.</p>
""",
    },
    "roof-inspection-checklist": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roof inspection checklist for roofing contractors",
        "title": "Roof inspection checklist: what to check, what to photograph and what to tell the homeowner",
        "description": "A practical roof inspection checklist for contractors: surface, flashing, edges, attic and gutters, plus how to photograph and explain it.",
        "related": ["blog/roofing-estimates-homeowners-accept", "blog/roofing-insurance-claim-conversations",
                    "blog/storm-season-playbook-roofers"],
        "body": """
<p class="lead">An inspection is where most roofing jobs are won or lost. Not because of what you find, but because of what the
homeowner understands afterwards. A consistent checklist means nothing is missed, the photos tell the story, and the estimate that
follows makes sense.</p>
<h2>Before you climb</h2>
<p>Walk round the house first. From the ground you can often see sagging lines, missing or lifted shingles or tiles, staining on
walls, and gutters pulling away. Ask the homeowner where they've seen water inside, when, and whether it's worse in certain weather
or wind directions. Their answers tell you where to look. Only go up when it's safe to: wet, icy or very steep roofs can wait.</p>
<h2>The roof surface</h2>
<ul><li>Missing, cracked, curled, lifted or slipped shingles or tiles.</li>
<li>Granules collecting in gutters and bare patches on shingles, a sign of age or hail.</li>
<li>Hail strikes: soft dents or bruises, often easier to see on metal vents and gutters first.</li>
<li>Moss, lichen and debris, especially in shady areas.</li><li>Soft or spongy spots underfoot, which can mean rotten decking.</li></ul>
<h2>Flashing and penetrations</h2>
<p>Most leaks start here, not in the middle of a slope. Check chimney flashing and mortar, skylights, vent pipes and their boots,
valleys, and where the roof meets a wall. Look for gaps, rust, cracked sealant and lifted edges.</p>
<h2>Edges and drainage</h2>
<ul><li>Gutters: secure, clear and falling toward the downpipes.</li><li>Drip edge, fascia and soffits: rot, gaps, signs of pests.</li>
<li>Flat sections: ponding water, blisters, splits in the membrane.</li></ul>
<h2>The attic</h2>
<p>If you can get in, it's often where the truth is. Look for daylight through the boards, water stains, damp or mouldy insulation,
rusty nails and signs of poor ventilation like condensation. Take a torch.</p>
<h2>Photograph like you'll need to explain it</h2>
<p>Take a wide shot of each slope, then close-ups of every problem, with something for scale. Photograph the good areas too, so the
homeowner sees the whole picture. Keep them in order: outside, roof, flashing, gutters, attic. If there's storm damage, dated photos
help the homeowner with their insurer.</p>
<h2>Explain it in five minutes</h2>
<p>Sit down with the homeowner and show them the photos on your phone or tablet. Three things: what's wrong, what happens if they
leave it, and what you recommend. Then say when they'll have the estimate, and send it when you said you would.</p>
<p>The calls that lead to inspections often come in when you're on another roof. {brand} answers them, takes the address and the
problem, and books the inspection into your free slots, so the checklist starts with a full calendar.</p>
""",
    },
    "roofing-slow-season-work": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roofing slow season: how to keep work coming in",
        "title": "Roofing in the slow season: seven ways to keep work coming in",
        "description": "How roofing companies keep crews busy when the phone goes quiet: past customers, maintenance plans, small jobs, home-sale inspections and more.",
        "related": ["blog/how-roofers-get-more-leads", "blog/get-more-roofing-reviews", "blog/roofing-website-that-gets-calls"],
        "body": """
<p class="lead">Every roofing company knows the feeling: the storm work has dried up, the weather's against you, and the phone
rings a fraction as often. The quiet months don't have to be lean ones, and what you do in them decides how busy the spring is.</p>
<h2>1. Call your past customers</h2>
<p>Everyone you've worked for in the last five years is someone who already trusts you. A short call or message offering a check-up
(gutters, flashing, a look at the attic after the winter) brings in small jobs, and small jobs find bigger ones.</p>
<h2>2. Sell maintenance plans</h2>
<p>An annual or twice-yearly inspection and gutter clean for a fixed price gives you booked work in the quiet months, and the
customer comes to you first when something does go wrong. Keep the plan simple: what's included, when, and the price.</p>
<h2>3. Gutters, repairs and small jobs</h2>
<p>These are the jobs that fill gaps between big ones. Make sure your website and Google profile say you do them, with prices.</p>
<h2>4. Inspections for home sales</h2>
<p>People buying and selling homes need roof reports. Get to know local real estate agents and home inspectors, and be the
roofer who turns a report around quickly.</p>
<h2>5. Commercial and property managers</h2>
<p>Landlords, property managers and small commercial buildings need regular maintenance, and they don't stop because it's winter.
One good relationship can fill a lot of quiet weeks.</p>
<h2>6. Fix the things you never have time for</h2>
<p>The quiet months are when to update your website, add the photos from last year's jobs, ask last year's customers for reviews,
redo your price ranges and train the crew. All of it brings in more work when demand returns.</p>
<h2>7. Answer every call you do get</h2>
<p>When the phone rings less, every call matters more, yet the quiet season is also when people take time off and calls go to
voicemail. Make sure someone, or something, answers each one and takes the details.</p>
<p>{brand} answers every call and website chat at any hour, from your own prices and service area, so the slow-season inquiries
become booked jobs and the spring rush doesn't catch you out.</p>
""",
    },
    "how-to-answer-the-phone-roofing-company": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How to answer the phone at a roofing company",
        "title": "How to answer the phone at a roofing company: a script anyone on your team can use",
        "description": "A phone script for roofing companies: the greeting, four questions to ask, handling price questions and ending every call with a booked time.",
        "related": ["blog/roof-leak-call-script", "blog/roofing-price-questions", "blog/answering-service-for-roofers"],
        "body": """
<p class="lead">In a lot of roofing companies the phone is answered by whoever's nearest: the owner on a ladder, a partner at home,
the office manager between invoices. Each of them says something different, and some calls go nowhere. A short script fixes that,
and it isn't about sounding scripted; it's about never forgetting the address.</p>
<h2>The greeting</h2>
<p>"Thanks for calling Oak Ridge Roofing, this is Mike. How can I help?" Name of the company, your name, an open question. Keep it
under five seconds. If you're answering from a roof with the wind howling, it's better to let a call go to someone who can talk
properly than to shout "yeah, hello?".</p>
<h2>Listen first</h2>
<p>Let them explain. Most homeowners have rehearsed what they're going to say. Interrupting with your questions right away
makes them feel like a ticket number.</p>
<h2>The four questions</h2>
<ol><li><strong>"What's the address of the property?"</strong> First, because it tells you if you cover them.</li>
<li><strong>"What's going on with the roof?"</strong> In their words, and since when.</li>
<li><strong>"Is water coming in now?"</strong> If yes, switch to the <a href="/blog/roof-leak-call-script">leak call script</a>.</li>
<li><strong>"What's the best number to reach you on?"</strong> Read it back.</li></ol>
<h2>When they ask about price</h2>
<p>They will. Give your honest range for that kind of job, say what affects it, and offer the inspection: "Most repairs like that
are between X and Y. We'll give you a fixed price once we've seen it, and the inspection is free." More on this in <a
href="/blog/roofing-price-questions">how to answer price questions</a>.</p>
<h2>End with a time, not "we'll call you"</h2>
<p>"I can get someone out on Thursday morning or Friday afternoon. Which suits you?" A booked time is a job in progress. "Someone
will call you back" is an invitation to keep phoning other roofers.</p>
<h2>Write it down every time</h2>
<p>Name, number, address, the problem, how urgent, the time booked. On paper, in your job software, anywhere the whole team can see
it. The lead you can't find later is the same as the lead you never got.</p>
<h2>And when nobody can answer</h2>
<p>Some calls will always come in when everyone's on a roof or it's 8pm. That's where {brand} comes in: it follows this script,
quotes from your own ranges, checks the address is in your area, books the inspection and sends you the details.</p>
""",
        "faq": [
            ("Should you quote an exact roofing price over the phone on the first call?",
             "No—give an honest range based on the job type and explain what depends on an inspection, then book a site visit or ask for details so you can follow up."),
            ("What is the single most important question on a roofing call?",
             "Ask for the ZIP code or street address early, followed by whether water is actively coming in, so you confirm service coverage and triage emergencies immediately."),
        ],
    },
    "best-ai-receptionist-small-business": {
        "date": NEW, "topic": "start",
        "seo_title": "How to choose the best AI receptionist for a small business",
        "title": "How to choose an AI receptionist for a small business (without risking made-up prices)",
        "description": "What actually separates a useful small-business AI receptionist from a generic chatbot: approved pricing guardrails, emergency routing, calendar sync and transparent plans.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-cost", "compare/ai-receptionist-vs-answering-service", "compare/ai-receptionist-vs-virtual-receptionist"],
        "body": """
<p class="lead">Almost every AI receptionist sounds convincing in a three-sentence marketing video. What matters is what happens when
a real customer calls at 9pm asking what a repair costs, whether you cover their ZIP code, or demanding to speak to the owner.</p>
<h2>1. Check whether it invents answers or sticks to your facts</h2>
<p>The biggest risk with generic AI bots on a business line is guessing: quoting a discount you never agreed, promising a warranty
you don't offer, or accepting work 50 miles outside your area. Look for an assistant built around strict approved facts—where guide
prices come only from your own price book, unsupported discounts are refused, and unknown questions turn into a callback request
instead of guesswork.</p>
<h2>2. Look at what happens in an emergency</h2>
<p>If someone calls about water coming onto electrical fittings, a burst pipe or zero heating in winter, taking a generic message
is the wrong answer. A trade-ready AI receptionist spots urgent keywords immediately, gives sensible short-term safety advice, marks
the lead urgent and forwards the call straight to your on-call phone.</p>
<h2>3. Make sure calls and website chat share one brain</h2>
<p>Running one tool for missed phone calls and a different widget for website chat doubles the work every time your hours or prices
change. Update a price or service area once in {brand} and both phone callers and web visitors hear the exact same answer.</p>
<h2>4. Test booking into your real calendar</h2>
<p>Check that it books directly into Google Calendar (or checks busy times from your Outlook or Apple calendar address),
respects buffer notice hours and time-off blocks, and only offers open slots rather than emailing back and forth.</p>
<h2>5. Check data privacy and cancellation terms</h2>
<ul><li>Can you test your real website and price book free before paying?</li>
<li>Are customer conversations kept isolated and excluded from training outside AI models?</li>
<li>Is pricing a clear monthly plan ({price_from}) with no lock-in contract or per-minute surprises?</li></ul>
""",
        "faq": [
            ("What makes {brand} different from a generic AI phone bot?",
             "{brand} answers strictly from your approved business profile, price book and Answer Bank, never agrees unauthorized discounts, detects trade emergencies for immediate forwarding, and runs on dedicated servers without sending customer conversations to third-party AI training."),
            ("Can a small business use both website chat and phone answering in one tool?",
             "Yes. Every {brand} setup shares one knowledge base, calendar and lead inbox across phone calls, browser voice calls and your website chat widget."),
            ("How do I know it won't take a booking when we're away?",
             "Connect Google Calendar (or link your Outlook or Apple calendar address to avoid clashes) and set office hours, notice time and time-off dates in the dashboard; slots that overlap existing events or blocked days are never offered."),
            ("Do I need technical skills to set it up?",
             "No. Paste your website URL to draft your profile and answers, edit anything in plain English, and copy one script tag onto WordPress, Wix, Squarespace, Shopify or any custom site."),
        ],
    },
    "ai-voice-agent-vs-missed-call-text-back": {
        "date": NEW, "topic": "leads",
        "seo_title": "Missed-call text-back vs AI voice receptionist",
        "title": "Missed-call text-back vs AI voice receptionist: which books more jobs?",
        "description": "Missed-call SMS sends customers a text when you can't answer. An AI voice receptionist picks up the call live. Compare how each converts urgent and everyday callers.",
        "related": ["blog/stop-missing-calls-on-the-job", "compare/ai-receptionist-vs-voicemail", "blog/how-much-does-a-missed-call-cost-trades"],
        "body": """
<p class="lead">Missed-call text-back is a popular first step: you miss a call, and your system texts the caller back saying sorry you
couldn't pick up. It's far better than silence—but it still leaves callers waiting when they're trying to pick someone today.</p>
<h2>Where missed-call SMS falls short</h2>
<ul><li><strong>Emergency callers won't wait for SMS ping-pong.</strong> Someone standing under a dripping ceiling or locked out of
heating calls the next business in their browser if nobody picks up.</li>
<li><strong>Many landlines can't receive texts.</strong> Older homeowners calling from a home phone never see your SMS reply at all.</li>
<li><strong>Questions still go unanswered.</strong> "Sorry I missed you, how can I help?" starts a slow text thread while a live
receptionist would have given your guide price and booked the inspection in 90 seconds.</li></ul>
<h2>What happens when an AI voice receptionist answers live</h2>
<p>When a call forwards to {brand} after a few rings (or whenever you're busy), the caller hears your business name immediately,
gets straight answers on pricing and area coverage, books an inspection slot or gets put straight through to your on-call phone if
it's urgent.</p>
<h2>When text-back is still useful</h2>
<p>Sending a confirmation summary by email or SMS <em>after</em> a live call or booking keeps the customer reassured and puts your
details in their inbox. Using both—answering the phone live first, then confirming in writing—closes the loop without losing impatient callers.</p>
""",
        "faq": [
            ("Is an AI voice receptionist better than missed-call text-back?",
             "Yes for callers ready to book right now or calling from a landline: an AI voice receptionist answers questions, checks ZIP codes, triages emergencies and books slots in one live call instead of starting a slow text conversation."),
            ("Can callers still reach me on the phone if I forward missed calls to {brand}?",
             "Yes. You keep picking up the calls you're free to take, and only missed, busy or after-hours calls route to {brand}—or get transferred back to you with whisper screening if it's an emergency."),
            ("Does it work for both cell phone and landline callers?",
             "Yes. Because {brand} answers the voice call itself, it works cleanly whether the customer calls from a cell phone or a landline."),
        ],
    },
    "how-much-does-a-missed-call-cost-trades": {
        "date": NEW, "topic": "leads",
        "seo_title": "What one missed call costs a trades business",
        "title": "What one missed call really costs a trades business (and how to stop the leak)",
        "description": "Why losing just one or two phone inquiries a week silently costs roofers, plumbers and HVAC companies thousands a year, and the math behind fixing it.",
        "related": ["blog/ai-receptionist-cost", "blog/stop-missing-calls-on-the-job", "blog/answering-service-for-roofers"],
        "body": """
<p class="lead">Most contractors know they miss calls while up a ladder, under a sink or driving between jobs. Because those callers
often hang up without leaving a voicemail, the lost revenue never shows up as a line item on your profit-and-loss sheet.</p>
<h2>Do the quick weekly sum for your own trade</h2>
<p>You don't need industry averages to measure this—open your phone's recent calls list from the past 7 days:</p>
<ol><li>Count every unknown number that went unanswered and didn't call twice.</li>
<li>Exclude obvious spam. Say 5 genuine local inquiries slipped past this week.</li>
<li>Ask conservatively: if 1 in 4 of those would have booked an average repair or maintenance visit, how much was that job worth?</li></ol>
<p>If an average small job is $350–$600, even two missed jobs a month can easily equal $700–$1,200+ walking straight
to the next listing on Google Maps—before you even count larger replacements or repeat referrals.</p>
<h2>Why "I'll call them back tonight" loses half the work</h2>
<p>Homeowners with a leak, clogged drain or furnace failure typically call down the search results list until someone answers and gives
them a clear next step. By 6pm when you climb down from the job, the earliest responder often already has the visit pencilled in.</p>
<h2>How to plug the gap without hiring office staff</h2>
<p>With {brand} ({price_from}, no lock-in contract), missed calls and website visitors get answered in seconds, your approved guide
prices and coverage area are shared accurately, inspections are booked straight into your open calendar slots, and genuine emergencies
come straight through to you.</p>
""",
        "faq": [
            ("How many missed calls does it take for an AI receptionist to pay for itself?",
             "On {brand} plans ({price_from}), winning even one extra repair or inspection booking a month that would otherwise have hung up usually covers the entire monthly subscription."),
            ("What if I already call missed numbers back at the end of the day?",
             "Calling back at 6pm still loses callers who needed a quick answer or booked with another firm earlier in the afternoon. Answering live captures the job before they keep dialing."),
            ("Will {brand} waste my minutes on cold callers and sales spam?",
             "{brand} recognizes sales pitches and telemarketers, ends them politely or leaves them as a low-priority message without ever forwarding them to your on-call phone."),
        ],
    },
    "ai-receptionist-for-small-roofing-company": {
        "date": NEW, "topic": "roofing",
        "seo_title": "AI receptionist for a small roofing company",
        "title": "The best AI receptionist setup for a small roofing company (1 to 10 vans)",
        "description": "How small roofing contractors set up call forwarding, price ranges, service-area ZIP codes and storm leak escalation without hiring a full-time office receptionist.",
        "related": ["industry/roofers", "blog/answering-service-for-roofers", "blog/roof-leak-call-script",
                    "blog/storm-season-playbook-roofers"],
        "body": """
<p class="lead">If you run a 1-to-10 van roofing business, you're usually stuck between two expensive options: miss calls while on the
roof, or pay $45,000+ a year for someone to sit by a phone that rings unevenly across seasons.</p>
<h2>Step 1: Lock down what the assistant can quote (and what it shouldn't)</h2>
<p>Homeowners almost always ask "roughly how much?" before booking an inspection. Put your standard guide ranges—such as gutter
cleaning, ridge cap repairs, flat roof per-square rates and emergency tarping fees—into {brand}'s price book. For
full re-roofs or unlisted work, it explains that final quotes require seeing the roof and books the survey instead of guessing.</p>
<h2>Step 2: Exclude areas and trades you don't touch</h2>
<p>List the towns and ZIP codes you cover—plus places you turn down—and explicitly add services you don't do (such as solar panels or
commercial scaffolding). Callers outside scope get a polite, honest answer before wasting survey mileage.</p>
<h2>Step 3: Route active leaks to your on-call phone, and everything else to your calendar</h2>
<ul><li><strong>Active leaks / storm damage / water near wiring:</strong> Instant safety guidance, details captured, emailed immediately,
and forwarded 24/7 to your on-call phone with whisper screening so you know who's calling before accepting.</li>
<li><strong>Standard quotes &amp; inspections:</strong> Booked directly into open survey slots in Google Calendar (and checked against Outlook or Apple calendar busy times).</li>
<li><strong>"Speak to a person" requests:</strong> Forwarded to the office during working hours, or scheduled for callback after hours.</li></ul>
""",
        "faq": [
            ("Can {brand} quote both fixed gutter jobs and per-square flat roofs?",
             "Yes. Your roofing price book supports fixed job ranges, per-square/foot rates, property types (such as ranch or two-story) and notes—all read cleanly to callers."),
            ("What if a homeowner says water is dripping onto their lights or breaker panel?",
             "{brand} treats wet wiring as an immediate hazard: it warns the caller to keep clear and switch off the circuit/power safely if they can, captures their address and escalates urgently."),
            ("Does it know the difference between an active emergency leak and a quote for next month?",
             "Yes. Active leaks and storm damage trigger urgent escalation rules 24/7, while routine replacements and gutter inquiries book standard estimate slots."),
            ("Can my estimator and I share the same dashboard on our phones?",
             "Yes. You can invite team members with role permissions (owner, manager, rep) to inspect leads, listen to call recordings and claim live website chats."),
        ],
    },
    "uk-ai-call-recording-gdpr-small-business": {
        "date": NEW, "topic": "start",
        "seo_title": "AI receptionists, call recording and UK GDPR",
        "title": "Call recording, AI receptionists and UK GDPR: what small businesses need to tell callers",
        "description": "Practical guidance for UK and international small businesses using an AI receptionist: call recording announcements, data deletion, retention limits and AI model privacy.",
        "related": ["blog/will-callers-know-its-ai", "blog/what-is-an-ai-receptionist", "blog/best-ai-receptionist-small-business"],
        "body": """
<p class="lead">Business owners often hesitate to use an AI phone assistant because they worry about compliance: telling callers calls
are recorded, protecting phone numbers and deleting customer records if asked.</p>
<h2>1. Inform callers before recording starts</h2>
<p>When an incoming phone call reaches {brand} with recording enabled, a clear pre-call announcement informs the caller immediately
that the call may be recorded for quality purposes before streaming audio begins—and you can turn call recording off in settings at any
time.</p>
<h2>2. Keep conversations off third-party AI training</h2>
<p>Under UK GDPR and customer confidentiality expectations, uploading customer names, addresses and phone calls into outside consumer
AI tools is a major risk. {brand} runs on dedicated servers, never trains outside AI companies' models on your callers, and never uses one
business's inquiries to answer another business's customers.</p>
<h2>3. Control retention and delete customer conversations cleanly</h2>
<p>You can configure how many days call recordings are kept, inspect transcripts in your protected dashboard with optional two-factor
authentication (2FA), and delete conversations directly when handling customer erasure requests.</p>
<p><em>Note: This guide covers technical product controls in {brand} and is practical information rather than formal legal advice.
Review your own business's privacy notice alongside our <a href="/legal/privacy">privacy policy</a>.</em></p>
""",
        "faq": [
            ("Does {brand} announce that calls are recorded?",
             "Yes. When phone call recording is enabled, {brand} plays a clear notice ('This call may be recorded for quality purposes') before connecting the call."),
            ("Are my customers' phone calls used to train ChatGPT or other outside AI models?",
             "No. {brand} runs on our own servers—conversations are never sent to outside AI companies for training and are never shared across businesses."),
            ("Can I turn call recording off or limit how long recordings are kept?",
             "Yes. Both recording toggles and automatic retention windows can be configured in your settings, or disabled completely if preferred."),
            ("Does {brand} support HIPAA for US medical records?",
             "No. As stated in our documentation, {brand} is not HIPAA compliant and should not be used to collect protected patient health information."),
        ],
    },
    "24-7-emergency-answering-plumbers-hvac-roofers": {
        "date": NEW, "topic": "trades",
        "seo_title": "24/7 emergency call handling for trades",
        "title": "How to run 24/7 emergency call handling without burning out your team",
        "description": "How plumbers, HVAC technicians, electricians and roofers filter real after-hours emergencies from routine price shoppers at 2am using smart forwarding rules.",
        "related": ["industry/plumbers", "industry/hvac", "blog/forward-calls-to-ai-receptionist",
                    "blog/after-hours-answering-options"],
        "body": """
<p class="lead">Putting your personal cell phone on Google Maps for "24/7 emergency service calls" gets work—until you wake up at 2:30am for
someone asking what fixing a dripping faucet costs or a solar lead-gen salesperson.</p>
<h2>Separate true emergencies from routine after-hours calls</h2>
<p>An effective 24/7 phone setup filters every call before your bedside phone ever rings:</p>
<ul><li><strong>True emergencies (burst pipe, gas/electrical leak risk, active ceiling collapse, zero heating in freezing weather):</strong>
Answered instantly, caller given basic safety steps, details logged and call transferred straight to the on-call technician with a brief
whisper summary (press 1 to connect, 2 to decline back to AI callback).</li>
<li><strong>Routine quotes &amp; maintenance at 11pm:</strong> Answered politely with your approved price guides, booked into tomorrow's
available calendar slots, and delivered to your inbox for morning—without waking anyone up.</li>
<li><strong>Telemarketers &amp; sales calls:</strong> Blocked from your forwarding list completely.</li></ul>
<h2>Always have a no-answer safety net</h2>
<p>Even on-call technicians occasionally sleep through one ring or sit in a basement without signal. With {brand}, if the on-call phone
doesn't accept the transfer within your chosen seconds, the call drops smoothly back to the AI to confirm the customer's details and
reassure them someone will call right back.</p>
""",
        "faq": [
            ("Will 2am sales calls or routine price questions wake up my on-call technician?",
             "No. Forwarding rules in {brand} only call your on-call number for genuine trade emergencies; non-urgent calls book into daytime slots and sales spam never transfers."),
            ("What happens if my on-call technician doesn't pick up a forwarded emergency call?",
             "If nobody answers within your timeout (or presses 2 to decline during whisper screening), {brand} takes back the call, captures/confirms the caller's number and location, and flags it urgent by email and SMS."),
            ("What trades does 24/7 emergency triage work for?",
             "{brand} supports dedicated trade flows including roofers, plumbers, electricians, HVAC companies, dental practices and salons."),
        ],
    },
    "roofing-voicemail-greeting": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roofing voicemail greeting: scripts that work",
        "title": "Roofing voicemail greetings that get callbacks (and when voicemail isn't enough)",
        "description": "Voicemail greeting scripts for roofing companies: daytime, after hours and storm season, what to leave out, and what to do about callers who hang up.",
        "related": ["blog/how-to-answer-the-phone-roofing-company", "blog/roof-leak-call-script",
                    "compare/ai-receptionist-vs-voicemail", "industry/roofers"],
        "body": """
<p class="lead">Someone who reaches a roofer's voicemail decides in about five seconds whether to leave a message or try the
next number. Your greeting is what they hear in those five seconds. Here's how to write one that keeps them on the line, and
the honest limit of what any greeting can do.</p>
<h2>What a good greeting does</h2>
<ul><li><strong>Says your company name first.</strong> The caller needs to know they dialed the right roofer before anything else.</li>
<li><strong>Says what happens next, and when.</strong> "We return calls within two hours on weekdays" is a promise someone can
plan around. "As soon as possible" isn't.</li>
<li><strong>Gives a leak a different path.</strong> A homeowner with water coming through the ceiling shouldn't wait in the same
line as someone pricing a roof for next spring.</li>
<li><strong>Stays under 20 seconds.</strong> Every extra sentence is another chance to hang up.</li></ul>
<h2>Three scripts you can use</h2>
<p><strong>During the day, when you're on a roof:</strong></p>
<blockquote><p>"You've reached Summit Roofing. We're out on a job right now. Leave your name, number and address, and we'll call
you back within two hours. If water is coming into your home, say 'leak' at the start of your message and we'll call you
first."</p></blockquote>
<p><strong>After hours:</strong></p>
<blockquote><p>"Thanks for calling Summit Roofing. The office opens at 7 tomorrow morning. Leave your name, number and address and
we'll call you then. If water is coming in right now, call our emergency line at 303-555-0145."</p></blockquote>
<p><strong>Storm season, when the phone won't stop:</strong></p>
<blockquote><p>"Thanks for calling Summit Roofing. We're getting a lot of calls after Tuesday's hail. Every message gets a call back,
in the order it came in, within 24 hours. Please leave your name, number and address. If water is coming in, say 'leak' and
we'll call you first."</p></blockquote>
<p>Swap in your own name, times and numbers. The storm version works because it's honest: people will wait a day if you tell them
it's a day. They won't wait for a call that was promised "shortly" and never came.</p>
<h2>What to leave out</h2>
<ul><li>A list of every service you offer. Nobody remembers it, and it pushes the "leave a message" part further away.</li>
<li>Your website address spelled out letter by letter.</li>
<li>"Your call is important to us." Callers have heard it too often for it to mean anything.</li>
<li>Promises you can't keep. If you can't call back within the hour, don't say you will.</li>
<li>"Text us instead," unless your number can actually receive texts. Many business landlines can't.</li></ul>
<h2>Then do what the greeting says</h2>
<p>A greeting is only as good as the callbacks behind it. Pick fixed times to clear voicemail (mid-morning, after lunch and
before you finish) and call back in order, leaks first. Call back the messages with no details too: a hang-up with a number
showing is still someone who wanted a roofer.</p>
<h2>The part a greeting can't fix</h2>
<p>Plenty of callers don't leave a message at all, however good the greeting. The homeowner with an urgent problem is the least
likely to wait for the beep, and they're the job you most want. You can measure this in a minute: count last week's missed
calls on your phone, then count the voicemails. The gap is people who left without a word.</p>
<p>Closing that gap means someone (or something) answers. The options are a receptionist, an answering service, or an AI
receptionist like {brand}. On the Business plan you forward the calls you don't pick up to your assistant's number. It answers
with your company name, answers price and service-area questions from the answers you've approved, takes the caller's name,
number and address, and books inspections into your Google Calendar. Urgent calls can go straight through to your on-call
phone, and you get an email for every lead. Voicemail stays as the backstop: if every line is busy, a caller can still leave
a message.</p>
""",
        "faq": [
            ("How long should a roofing company's voicemail greeting be?",
             "Under 20 seconds. Say the company name, what the caller should leave (name, number and address), when you'll call back, and what to do if water is coming in. Anything more makes people hang up before the beep."),
            ("Should a roofer's voicemail greeting mention prices?",
             "No. Prices on a greeting are either too vague to help or too specific to be right for every roof. Keep the greeting to who you are, what to leave and when you'll call back, and give price ranges when you speak to the caller."),
            ("What should a roofing voicemail say during storm season?",
             "Be honest about the wait: say you're busy after the storm, that every message gets a call back in order, and roughly when. Give active leaks a faster path, such as saying 'leak' at the start of the message or an emergency number."),
            ("Can an AI receptionist answer my roofing calls instead of voicemail?",
             "Yes. With {brand} on the Business plan, you forward the calls you don't answer to your assistant's number. It answers with your company name, answers questions from the answers you've approved, takes the caller's details and books inspections into Google Calendar. You get an email for every lead, and urgent calls can be put through to your on-call phone."),
            ("Do I lose my voicemail or my phone number if I use {brand}?",
             "No. You keep your own number and forward only the calls you choose, for example the ones you miss or after-hours calls. If every line is busy, a caller can still leave a voicemail."),
        ],
    },
    "qualify-roofing-leads-on-the-phone": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How to qualify roofing leads on the first call",
        "title": "Qualifying roofing leads on the first call: what to ask, and what not to",
        "description": "The questions that tell you on the first call whether a roofing lead is worth an inspection: address, the problem, roof age, insurance, timing and who decides.",
        "related": ["blog/questions-customers-ask-roofers", "blog/roof-inspection-checklist",
                    "blog/track-roofing-leads", "blog/how-to-answer-the-phone-roofing-company"],
        "body": """
<p class="lead">An inspection costs you an hour or two plus the drive. The first phone call decides whether you spend it.
Qualifying isn't about turning people away. It's about getting the handful of facts that tell you what kind of job this is,
how soon it's needed and who should go out.</p>
<h2>The questions, in the order that works</h2>
<ol><li><strong>"What's the address?"</strong> Ask this early. Finding out at minute ten that the house is an hour outside your area
wastes both your time and theirs.</li>
<li><strong>"What's going on with the roof?"</strong> Let them tell it their way: a leak, missing shingles after wind, hail, an old
roof they want replaced, a home inspector's report, an insurance company asking for an inspection.</li>
<li><strong>"Is water coming in right now?"</strong> A yes changes everything that follows. That's a same-day call, not a slot next
week. Our <a href="/blog/roof-leak-call-script">roof leak call script</a> covers what to say.</li>
<li><strong>"Do you know what kind of roof it is, and roughly how old?"</strong> Asphalt shingle, metal, tile or flat, and whether
it's 5 or 25 years old, tells you whether you're likely looking at a repair or a replacement.</li>
<li><strong>"Is it one story or two?"</strong> It tells the crew which ladder to bring and roughly how long the inspection will take.</li>
<li><strong>"Have you talked to your insurance company?"</strong> If there's a claim, ask whether an adjuster visit is booked.</li>
<li><strong>"When are you hoping to get this done?"</strong> "Before we sell in March" and "sometime next year" are very different
leads.</li>
<li><strong>"Will anyone else be part of the decision?"</strong> Ask it plainly and politely. Going over an estimate twice because a
spouse or co-owner wasn't there is a common way to lose a week.</li>
<li><strong>"How did you hear about us?"</strong> It's the only way you'll ever know which marketing pays for itself.</li></ol>
<h2>Questions to save for later</h2>
<p><strong>"What's your budget?"</strong> Most homeowners have no idea what a roof costs, and asking puts them on the defensive.
Give them a range for a typical job instead, and talk budget at the estimate. Leave credit, financing applications and detailed
material choices for the inspection too.</p>
<h2>Reading the answers</h2>
<table class="cmp"><thead><tr><th>What you hear</th><th>What it usually means</th><th>What to do</th></tr></thead><tbody>
<tr><td>"Water is dripping into the bedroom"</td><td>Urgent repair</td><td>Same-day visit or a tarp; safety advice now</td></tr>
<tr><td>"The roof is about 22 years old, no leaks"</td><td>Replacement shopper, comparing quotes</td><td>Book an inspection; follow up within days</td></tr>
<tr><td>"The buyer's inspector flagged it"</td><td>Deadline and price matter most</td><td>Ask the closing date; quick repair estimate</td></tr>
<tr><td>"The adjuster comes Thursday"</td><td>Insurance job</td><td>Inspect before then; offer to be there if the homeowner wants you</td></tr>
<tr><td>"I just want a ballpark"</td><td>Early research</td><td>Give an honest range, offer an inspection, follow up</td></tr></tbody></table>
<h2>Write it down the same way every time</h2>
<p>Use the same fields for every lead, whoever takes the call. When the office, the estimator and the crew all see the same nine
answers, nobody calls the homeowner back to ask what they already said. It also makes your
<a href="/blog/track-roofing-leads">lead tracking</a> almost automatic.</p>
<h2>When you can't take the call</h2>
<p>This is where qualifying usually falls apart: the phone rings while you're on a roof, and the lead you call back three hours
later has already booked someone else. {brand} answers those calls and website chats for you. It always takes a name, a number
and what the call is about, and you can add up to 10 questions of your own, such as the roof's age, the number of stories, the
insurance question and how they heard about you. Each lead reaches you by email with the answers, so you can see at a glance
which one to call first.</p>
""",
        "faq": [
            ("What questions should a roofer ask a new lead on the phone?",
             "The address (to check your service area), what's happening with the roof, whether water is coming in now, the roof type and rough age, the number of stories, whether there's an insurance claim, when they want the work done, who else is part of the decision, and how they heard about you."),
            ("Should I ask a homeowner their budget for a new roof?",
             "Not on the first call. Most homeowners don't know what a roof costs, and the question puts them on the defensive. Give an honest range for a typical job instead and discuss budget at the estimate."),
            ("How do I stop wasting time on roofing leads that won't buy?",
             "Ask the same qualifying questions on every call, check the service area first, find out the timeline and who decides, and make sure every decision-maker can be at the estimate. Track which lead sources turn into signed jobs and spend less on the ones that don't."),
            ("Can {brand} ask my qualifying questions for me?",
             "Yes. It always takes a name, a number and what the call is about, and you can add up to 10 questions of your own, such as roof age, number of stories, insurance or timing. It asks them on calls and in website chat, and every lead reaches you by email with the answers."),
            ("What happens when a caller is outside my service area?",
             "You tell {brand} the towns and ZIP codes you cover. When a caller is outside them, it says so honestly instead of booking an inspection you'd have to cancel."),
        ],
    },
    "book-roof-inspections-online": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Online booking for roof inspections: a setup guide",
        "title": "Letting homeowners book roof inspections online without wrecking your schedule",
        "description": "How roofing companies let homeowners book inspections online: which slots to offer, buffers for driving, what to ask at booking, and how to cut no-shows.",
        "related": ["blog/roof-inspection-checklist", "blog/qualify-roofing-leads-on-the-phone",
                    "blog/roofing-website-that-gets-calls", "industry/roofers"],
        "body": """
<p class="lead">Homeowners do a lot of their roofing research at night, after work. If booking an inspection means calling back
tomorrow, some of them never do. Online booking fixes that, as long as you set it up so the calendar still makes sense to the
person doing the driving.</p>
<h2>Offer windows, not exact times</h2>
<p>The inspection before might run long, and a roof always takes longer when it's steep or wet. "Between 9 and 11" is a promise
you can keep. "9:15" isn't. Homeowners are used to arrival windows from every other trade, and most prefer an honest window to a
precise time that slips.</p>
<h2>Decide which jobs can book themselves</h2>
<ul><li><strong>Yes:</strong> routine inspections, replacement estimates, gutter and minor repair quotes.</li>
<li><strong>No, call instead:</strong> active leaks (they need today, not the next open slot), commercial work, and meetings with
an insurance adjuster, whose time you have to agree with them.</li></ul>
<h2>Protect the driving</h2>
<p>Left alone, online booking scatters appointments across your whole area. A few rules keep the day workable:</p>
<ul><li>Give each part of town its own days or half-days, for example the north side on Tuesday and Thursday mornings.</li>
<li>Leave 30 minutes between appointments for the drive and the inspection that runs over.</li>
<li>Cap the number of inspections a day, so one estimator isn't booked solid while the paperwork piles up.</li>
<li>Close booking for the next morning once the evening is over, so nobody turns up to a surprise first appointment.</li></ul>
<h2>Ask what the inspector needs at booking</h2>
<ul><li>The full address, plus a gate code if there is one.</li>
<li>Whether someone will be home. You can look at most roofs from outside, but stains on a ceiling need someone to let you in.</li>
<li>Dogs in the yard.</li>
<li>Roof type and number of stories, if they know.</li>
<li>What's wrong, in their words, and photos if they have them.</li></ul>
<h2>Cut no-shows</h2>
<p>Confirm the booking right away, remind people the day before, and make rescheduling as easy as booking was. A homeowner who
can move an appointment in one step will move it. One who can't will just not be there. A quick call when you're on your way
catches the rest.</p>
<h2>Where {brand} fits</h2>
<p>{brand} books inspections into Google Calendar and only offers times you're actually free. It works in your website chat on
every plan, and on the phone on the Business plan, so a homeowner who finds you at 10pm can book then instead of calling
tomorrow. It asks your booking questions (address, access, stories, what's wrong), answers the usual questions first from the
answers you've approved, and sends you an email for every booking. Outlook and Apple calendars connect by their calendar
address, so it can see when you're busy. It doesn't take deposits or payments.</p>
""",
        "faq": [
            ("Should roofing companies let customers book inspections online?",
             "Yes, for routine inspections and estimates. Many homeowners research in the evening and will book a slot then rather than call the next day. Keep active leaks, commercial jobs and adjuster meetings on the phone."),
            ("How long should I block out for a roof inspection?",
             "Block what your inspections actually take, plus travel. Most residential inspections are done in under an hour on site, but steep, large or multi-level roofs take longer, so add a 30-minute buffer between appointments."),
            ("Can {brand} book roof inspections into my calendar?",
             "Yes. It books straight into Google Calendar and only offers times you're free. Outlook and Apple calendars connect by their calendar address so it can see when you're busy. Calendly isn't supported."),
            ("Can homeowners book a roof inspection at night or on weekends?",
             "With {brand}, yes. It answers website chat 24/7, and phone calls on the Business plan, so bookings come in whenever the homeowner is ready."),
            ("Should homeowners be able to book emergency leak repairs online?",
             "No. An active leak needs a call the same day, not the next open slot. {brand} treats a leak as urgent and gets it to your team or on-call phone, depending on how you set up call forwarding."),
        ],
    },
    "roofing-company-hire-receptionist": {
        "date": NEW, "topic": "roofing",
        "seo_title": "When should a roofing company hire a receptionist?",
        "title": "When should a roofing company hire a receptionist?",
        "description": "Signs your roofing company needs help on the phones, what an office hire really costs, and the cheaper options to try first when calls come in waves.",
        "related": ["compare/ai-receptionist-vs-hiring-a-receptionist", "blog/answering-service-for-roofers",
                    "blog/ai-receptionist-for-small-roofing-company", "industry/roofers"],
        "body": """
<p class="lead">Most roofing companies hire their first office person too late, after a season of missed calls, or for the wrong
job. Here are the signs it's time, what a hire really costs, and the options in between.</p>
<h2>Signs you need help with the phones</h2>
<ul><li>You return calls at 8pm, from the truck.</li>
<li>Voicemails pile up for days after every storm.</li>
<li>Your estimator takes calls in the middle of inspections, in front of the homeowner.</li>
<li>You can't say how many leads came in last month.</li>
<li>Customers mention they "called a few times" before they reached you.</li></ul>
<h2>It's usually three jobs, not one</h2>
<p>"Receptionist" at a roofing company tends to mean three different jobs:</p>
<ol><li><strong>Answering:</strong> picking up every call, answering the common questions, taking details, booking inspections.</li>
<li><strong>Scheduling:</strong> crews, materials, dumpsters, permits, weather delays.</li>
<li><strong>Admin:</strong> invoices, supplier accounts, insurance paperwork, chasing payments.</li></ol>
<p>Answering needs the longest hours (evenings, Saturdays, the week after a hailstorm) and the least judgment. Scheduling and admin
need someone who knows the business. That difference decides what you should hire for.</p>
<h2>What a hire really costs</h2>
<p>The Bureau of Labor Statistics puts the median receptionist wage at around $17 to $18 an hour, roughly $36,000 a year full
time. On top of that come payroll taxes, workers' comp, paid time off and any benefits, plus the weeks it takes to train someone
on roofing. Even then, one person covers office hours: the 7pm call and the Saturday morning leak still go to voicemail, and
lunch breaks, sick days and vacations need covering. Roofing is seasonal too. A full-time salary costs the same in a quiet
January as in a storm-filled May.</p>
<h2>The options, from cheapest up</h2>
<ol><li><strong>Tighten what you have.</strong> A clear <a href="/blog/roofing-voicemail-greeting">voicemail greeting</a> and fixed
callback times. Free, and it helps, but callers who won't leave a message are still lost.</li>
<li><strong>Family or a partner on the phones.</strong> Common in roofing, and it works until it doesn't.</li>
<li><strong>An answering service.</strong> People answer from a script and pass on messages, usually priced per minute or per call,
so a storm week costs more. See <a href="/blog/answering-service-for-roofers">what to look for</a>.</li>
<li><strong>An AI receptionist.</strong> Answers calls and website chats around the clock from the answers you've approved, takes
details and books inspections, for a fixed monthly price.</li>
<li><strong>A part-time office admin</strong> for scheduling and paperwork, with option 4 on the phones.</li>
<li><strong>A full-time office manager,</strong> when scheduling and admin alone fill the week.</li></ol>
<h2>A path that works for a lot of small roofers</h2>
<p>Put the answering on an AI receptionist first, because that's the part that loses jobs. Hire a person when the admin needs one,
and let them spend their day on the work that needs judgment instead of picking up the same five questions. When you do hire,
they inherit a list of every lead already taken down, rather than a pile of voicemails.</p>
""",
        "faq": [
            ("How much does it cost to hire a receptionist for a roofing company?",
             "The median receptionist wage in the US is around $17 to $18 an hour (Bureau of Labor Statistics), about $36,000 a year full time, before payroll taxes, workers' comp, paid time off, benefits and training. One person also covers only office hours."),
            ("Is an answering service or a receptionist better for a roofing company?",
             "It depends on the job. A receptionist can handle scheduling and admin as well as calls, but only during office hours. An answering service covers more hours but usually just takes messages and charges per minute or per call. An AI receptionist covers every hour for a fixed monthly price and can answer questions and book inspections."),
            ("Can an AI receptionist replace the office person at a roofing company?",
             "It can take over answering: calls, website chats, common questions, taking details and booking inspections. It doesn't do scheduling, invoicing or insurance paperwork. Anything that needs a person is handed to your team."),
            ("What can {brand} do that a part-time receptionist can't?",
             "Answer 24/7, including nights, weekends and holidays; take several calls at once (up to three as standard) and any number of website chats; and cost the same in storm season as in a quiet month. It answers only from the answers you've approved."),
            ("Will my customers know they're talking to an AI?",
             "{brand} never pretends to be a person. It introduces itself as your company's virtual assistant and says plainly that it's an AI if anyone asks. Anyone who wants a person is handed to your team."),
        ],
    },
    "local-roofers-vs-storm-chasers": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Local roofers vs storm chasers: how to win the job",
        "title": "How local roofers win against storm chasers after a hailstorm",
        "description": "After hail, out-of-town crews knock on every door. How a local roofing company earns the homeowner's trust, answers first and wins the job honestly.",
        "related": ["blog/storm-season-playbook-roofers", "blog/roofing-insurance-claim-conversations",
                    "blog/get-more-roofing-reviews", "blog/google-business-profile-for-roofers"],
        "body": """
<p class="lead">Within days of a big hailstorm, trucks with out-of-state plates show up. Some are honest crews who travel for
work; some aren't. Either way they're fast: they knock, they climb, they hand over a contract. A local company won't out-knock
them. It wins by being the one that answers, and by being visibly, checkably local.</p>
<h2>What homeowners are actually worried about</h2>
<ul><li>"Will this company still be around if the roof leaks in two years?"</li>
<li>"Is this a scam?"</li>
<li>"What do I owe if insurance pays?"</li>
<li>"Who do I call if something goes wrong?"</li></ul>
<p>Every one of these favors a local roofer, but only if you answer them before the person on the porch does.</p>
<h2>Be the first company that answers</h2>
<p>Door-knockers are already at the house. Your advantage is the homeowner who searches. After a storm, people call two or three
roofers from Google, and the first one that answers and books an inspection usually gets the job. That's also the week your phone
is busiest and you're least able to answer it. Plan for it before the storm; our
<a href="/blog/storm-season-playbook-roofers">storm season playbook</a> walks through how.</p>
<h2>Show you're local, specifically</h2>
<ul><li>A real street address on your website and Google Business Profile, not just a phone number.</li>
<li>Photos of finished jobs on streets people recognize, with the neighborhood named.</li>
<li>Your license number where your state requires one, and proof of insurance on request.</li>
<li>How long you've worked in the area.</li>
<li>Reviews that mention local neighborhoods. You can't write those, but you can
<a href="/blog/get-more-roofing-reviews">ask every customer</a> for one.</li>
<li>A written workmanship warranty, with your name on it, and who honors it.</li></ul>
<h2>Be the honest one about insurance</h2>
<p>Don't promise a "free roof." The homeowner pays their deductible. Several states prohibit contractors from waiving or covering
it, and anywhere it can amount to insurance fraud. Explain how the claim works, what the adjuster does and what happens if the claim
is denied. A homeowner who has just heard "don't worry about the deductible" from a stranger will notice the difference. Our guide
to <a href="/blog/roofing-insurance-claim-conversations">insurance claim conversations</a> has the wording.</p>
<h2>Help homeowners spot the red flags</h2>
<p>Saying these out loud builds trust, because the warnings protect the homeowner whoever they hire:</p>
<ul><li>Pressure to sign a contract on the spot, before any written inspection report.</li>
<li>A large payment up front, before materials arrive.</li>
<li>No local address, or a phone number that goes nowhere after the storm.</li>
<li>Offers to "take care of" the deductible.</li></ul>
<p>Homeowners also have rights here. The FTC's Cooling-Off Rule generally gives buyers three business days to cancel a sale made
at their home, and many states add their own rules for storm-repair contracts.</p>
<h2>Don't become a storm chaser yourself</h2>
<p>It's tempting to match them: scare-mongering door hangers, "your roof is definitely damaged" before anyone's been up there.
It works once and costs you the reputation you're competing on. Inspect, photograph, tell the truth, and let the homeowner decide.</p>
<h2>Answering the surge</h2>
<p>{brand} answers your calls and website chats while the crew is on roofs: up to three calls at once as standard and any number
of chats, for the same monthly price in a storm week as in a quiet one. Active leaks are treated as urgent and can go straight to
your on-call phone, and routine inspections are booked into your Google Calendar. Every lead reaches you by email, in the order
it came in.</p>
""",
        "faq": [
            ("What is a storm chaser roofer?",
             "A roofing company or crew that travels to areas hit by hail or wind, sells door to door, and moves on when the work dries up. Some do good work; the risk is that they may not be around to honor a warranty or fix a problem later."),
            ("How can homeowners tell a local roofer from a storm chaser?",
             "Look for a real local address, a state license number where required, proof of insurance, reviews that mention local neighborhoods, a written workmanship warranty, and no pressure to sign before a written inspection report."),
            ("Can a roofer waive my insurance deductible?",
             "Several states prohibit contractors from waiving or covering a deductible, and anywhere it can amount to insurance fraud. A reputable roofer will tell you the deductible is yours to pay."),
            ("How can a local roofing company handle the call surge after a hailstorm?",
             "Plan before the storm: an honest voicemail greeting, fixed callback times, and something that answers when you can't. {brand} answers calls and website chats 24/7, takes up to three calls at once as standard, books inspections into Google Calendar and gets active leaks to your on-call phone."),
            ("Does {brand} make outbound calls or follow up on storm leads for me?",
             "No. It answers incoming calls and chats; it doesn't make sales or follow-up calls. Every lead reaches you by email and in your dashboard so your team can follow up."),
        ],
    },
    "roof-financing-questions": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roof financing questions: how roofers should answer",
        "title": "How to answer roof financing questions on the phone",
        "description": "What homeowners ask about roof financing, how to answer without overpromising, and the advertising rules to know before you quote a monthly payment.",
        "related": ["blog/roofing-price-questions", "blog/roofing-estimates-homeowners-accept",
                    "blog/questions-customers-ask-roofers", "blog/roofing-markup-vs-margin"],
        "body": """
<p class="lead">A new roof is one of the biggest bills a homeowner will get, and plenty of them ask "do you do financing?" before
they ask anything else. A clear answer keeps the conversation going. A vague one loses the job, and a wrong one can get you into
trouble.</p>
<h2>The questions you'll hear</h2>
<ul><li>"Do you offer financing?"</li>
<li>"What would my monthly payment be?"</li>
<li>"Will applying hurt my credit?"</li>
<li>"Do you have zero percent?"</li>
<li>"Can I finance just the part insurance doesn't cover?"</li></ul>
<h2>Answers that work</h2>
<p><strong>"Do you offer financing?"</strong> If you do: "Yes, we work with [lender]. You can check what you qualify for online in a
few minutes, and the lender makes the decision." If you don't, say so, and mention that some homeowners use a home equity line of
credit or their own bank. A straight "no" beats a "we'll see."</p>
<p><strong>"What would my monthly payment be?"</strong> Don't guess. The payment depends on what the lender approves, the term and
the rate, and you know none of those yet. "That depends on what the lender offers you. Once we have your estimate, you can see your
exact options before you commit to anything."</p>
<p><strong>"Will applying hurt my credit?"</strong> Many lenders let homeowners prequalify with a soft credit check that doesn't
affect their score, and run a full check only when they accept an offer. Find out exactly how your lender works and say that,
nothing more.</p>
<p><strong>"Do you have zero percent?"</strong> If your lender offers a promotional plan, explain the condition that matters. Many
are "deferred interest": if the balance isn't paid off by the end of the promotion, interest is charged back to the start. A
homeowner who finds that out later won't recommend you.</p>
<p><strong>"Can I finance the deductible?"</strong> That depends on your lender, so check. The deductible itself is still theirs to
pay. Don't offer to absorb it, which several states prohibit.</p>
<h2>Careful with the numbers you advertise</h2>
<p>"As low as $149 a month" on a yard sign or website isn't just a price. Under the federal Truth in Lending Act (Regulation Z),
an ad that mentions certain credit terms, such as a monthly payment, the number of payments or a down payment, has to state the full
terms too, including the APR. Ask your lender for wording they've approved, and use it word for word.</p>
<p>Know what the financing costs you as well. Lenders often charge the contractor a fee on promotional plans. Build it into your
pricing knowingly, rather than finding out at the end of the year that your margin on financed jobs was thinner than you thought.
Our guide to <a href="/blog/roofing-markup-vs-margin">markup and margin</a> shows how to work it through.</p>
<h2>Put the answer everywhere people ask</h2>
<p>Write your financing answer once and use it everywhere: on the website, in the estimate, and in what whoever answers the phone
says. Homeowners ask at 9pm in a website chat as often as they do on the phone.</p>
<p>{brand} answers financing questions from the answers you've approved: which lender you work with, where to apply, that the
lender makes the decision. It never makes up a rate or a monthly payment. It doesn't take credit applications or payments. When
someone wants to talk it through, it takes their details for your team.</p>
""",
        "faq": [
            ("Should a roofing company offer financing?",
             "Many do, because a roof is a large and often unplanned expense. If you offer it, know your lender's process and costs, and give homeowners a clear, accurate answer. If you don't, say so plainly and mention alternatives such as their own bank."),
            ("Can I tell a homeowner their monthly payment for a new roof?",
             "Not before the lender has approved them, because the payment depends on the approved amount, term and rate. In advertising, mentioning a monthly payment triggers federal disclosure rules (Regulation Z), so use wording your lender has approved."),
            ("Does checking roof financing affect a homeowner's credit score?",
             "It depends on the lender. Many offer prequalification with a soft credit check that doesn't affect the score, and run a full check only when an offer is accepted. Confirm how your lender works before you say it."),
            ("Can {brand} answer financing questions for my roofing company?",
             "Yes, from the answers you've approved, such as which lender you use, where to apply and that the lender makes the decision. It never invents a rate or a monthly payment, and it takes the caller's details when they want to talk it through with your team."),
            ("Can {brand} take a deposit or a credit application?",
             "No. It doesn't take payments, card details or credit applications. It answers questions, takes inquiries and books appointments, and hands everything else to your team."),
        ],
    },
    "commercial-roofing-calls": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Commercial roofing calls and property managers",
        "title": "Answering calls from property managers and commercial roofing clients",
        "description": "What property managers and commercial clients expect when they call a roofer: a fast response, work orders, certificates of insurance and clear updates.",
        "related": ["blog/how-to-answer-the-phone-roofing-company", "blog/roof-inspection-checklist",
                    "blog/qualify-roofing-leads-on-the-phone", "industry/roofers"],
        "body": """
<p class="lead">A property manager with forty buildings calls differently from a homeowner. They aren't shopping on price first.
They need a roofer who answers, shows up, and sends paperwork that gets approved the first time. Get that right and one
relationship can be worth dozens of jobs a year.</p>
<h2>Who calls</h2>
<ul><li>Property managers for apartments, offices and retail centers.</li>
<li>Facility managers at schools, churches, warehouses and medical offices.</li>
<li>HOA boards and community association managers.</li>
<li>General contractors who need a roofing sub.</li>
<li>Building owners who manage their own property.</li></ul>
<h2>What they expect</h2>
<ul><li><strong>A fast response.</strong> A leak over a tenant's office is a phone call from the tenant to the manager every hour
until someone shows up.</li>
<li><strong>Their paperwork on your invoice.</strong> The work order or purchase order number, the building, sometimes the unit.
An invoice without it sits in accounts payable.</li>
<li><strong>A not-to-exceed amount.</strong> Many work orders come with an NTE: the most you can spend without asking. Go over it
without approval and you may not get paid for the difference.</li>
<li><strong>A certificate of insurance (COI)</strong> before you start, often naming the owner or management company as an
additional insured. Have your agent able to send one the same day.</li>
<li><strong>Vendor setup.</strong> A W-9, and sometimes an online vendor portal with its own compliance checks.</li>
<li><strong>Photos and a short written report.</strong> Before and after, so the manager can show the owner what they paid for.</li>
<li><strong>One point of contact</strong> who knows the history of their buildings.</li></ul>
<h2>What to capture on every commercial call</h2>
<ol><li>Company, caller and best callback number.</li>
<li>The property address, which building, and where on the roof if they know.</li>
<li>Whether water is coming into an occupied space right now.</li>
<li>Access: roof hatch or ladder, keys, who meets you on site, after-hours entry.</li>
<li>Work order or PO number, and any not-to-exceed amount.</li>
<li>Who receives the invoice, and where.</li></ol>
<h2>Route the calls deliberately</h2>
<p>Decide who handles commercial calls during office hours, who gets an active leak at night, and what happens when a tenant
calls you directly. Usually that means taking the details and letting the manager know, not dispatching on a tenant's word alone.</p>
<h2>Keep the relationship</h2>
<p>The best commercial work comes from maintenance agreements: inspections twice a year, a written report with photos, and a
simple forecast of which roofs will need replacing and roughly when. Managers plan budgets a year or more ahead, and the roofer
who helped them plan is the one they call.</p>
<h2>Where {brand} fits</h2>
<p>Under Call forwarding in {brand} you choose who gets which calls and when: urgent leaks straight to your on-call phone,
everything else to the office during the day. You can add up to 10 questions of your own, such as the property address, the work
order number, the not-to-exceed amount and site access, and every lead reaches you by email with the answers. There's no menu of
departments or extensions. Callers who ask for a person are handed to your team, and when nobody picks up, it takes a message.</p>
""",
        "faq": [
            ("What do property managers look for in a roofing contractor?",
             "Fast response to leaks, reliable attendance, a certificate of insurance on request, invoices that carry their work order or PO number, photos and short written reports, and one point of contact who knows their buildings."),
            ("What is an NTE on a roofing work order?",
             "NTE means not-to-exceed: the most the contractor can spend on the work order without asking for approval. Going over it without approval risks not being paid for the difference."),
            ("Why do commercial clients ask roofers for a certificate of insurance?",
             "To confirm the contractor carries liability and workers' compensation coverage before work starts. They often ask to be named as an additional insured on the certificate."),
            ("Can {brand} take the details commercial roofing clients give?",
             "Yes. You can add up to 10 questions of your own, such as the property address, work order number, not-to-exceed amount and site access, and call forwarding decides who gets urgent calls and when. Every lead reaches you by email with the answers."),
            ("Can {brand} send leads into my CRM?",
             "Not directly yet. Leads reach you by email and in your dashboard, where you can export them as a CSV file to import elsewhere. Bookings sync with Google Calendar."),
        ],
    },
    "track-roofing-leads": {
        "date": NEW, "topic": "roofing",
        "seo_title": "How to track roofing leads (a simple system)",
        "title": "Tracking roofing leads from first call to signed contract",
        "description": "A simple way for roofing companies to track every lead from first call to signed contract: the stages, the fields, the weekly numbers and lost reasons.",
        "related": ["blog/shared-roofing-leads-worth-it", "blog/follow-up-roofing-estimates",
                    "blog/qualify-roofing-leads-on-the-phone", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">Ask a roofing company owner how many leads came in last month and you'll often get a guess. That's fine until
you're deciding whether to keep paying for ads, or wondering why spring was slow. You don't need expensive software to know. You
need the same few fields, filled in every time.</p>
<h2>The stages</h2>
<ol><li><strong>New:</strong> a call, chat, form or referral, written down.</li>
<li><strong>Contacted:</strong> you've actually spoken to them.</li>
<li><strong>Inspection booked.</strong></li>
<li><strong>Inspected.</strong></li>
<li><strong>Estimate sent.</strong></li>
<li><strong>Won or lost,</strong> and if lost, why.</li></ol>
<p>Every lead sits in exactly one stage. If you can't say which, it's the stage before.</p>
<h2>The fields</h2>
<p>Date, name, phone, address and ZIP, where they heard about you, the job type, the estimate amount, the stage, the next action
with its date, and the lost reason. Ten columns. Anything more and nobody fills it in.</p>
<h2>Where to keep it</h2>
<p>A shared spreadsheet works for a small company with one estimator. Once several people quote, or you follow up on dozens of
estimates at once, a CRM built for contractors starts paying for itself. Either way, the system is only as good as the habit:
every lead goes in the same day, including the ones that seem like a waste of time.</p>
<h2>The weekly numbers</h2>
<p>Once a week, count:</p>
<ul><li>Leads by source.</li>
<li>How many you reached within a day.</li>
<li>How many became inspections, estimates and signed jobs.</li>
<li>Average job value.</li></ul>
<p>A worked example: in a month you get 60 leads, reach 45 of them, inspect 30, send 26 estimates and sign 9 jobs averaging
$11,000. One source cost $1,500 and brought 20 of those leads, 4 of which signed. That's $375 of marketing for every job won from
it, which tells you far more than its cost per lead. Our article on
<a href="/blog/shared-roofing-leads-worth-it">whether paid leads are worth it</a> goes further.</p>
<h2>Lost reasons are the useful part</h2>
<p>Record why every lost lead was lost: price, went with someone else, timing, insurance denied, or never reached. Most can only be
improved slowly. "Never reached" is different: it's usually a missed call or an after-hours inquiry nobody saw until the next day,
and you can fix it this month.</p>
<h2>The leads that never get written down</h2>
<p>The biggest gap in most lead lists isn't in the spreadsheet. It's the leads that never get into it: the missed call with no
voicemail, the website chat at 10pm, the message someone meant to write down.</p>
<p>{brand} closes that gap. Every call and chat it answers becomes a lead in your dashboard with the name, number, what it's about
and the answers to your own questions; ask "How did you hear about us?" and the source is recorded too. You get an email for
each lead, and you can export them as a CSV file for your spreadsheet or CRM. The dashboard's overview shows conversations, leads
captured and calls answered for the dates you pick.</p>
""",
        "faq": [
            ("What's a good close rate for roofing estimates?",
             "It varies widely by market, lead source and job type, so an industry figure tells you little. Compare your own close rate month to month and source by source; that shows where to spend and what to fix."),
            ("Does a roofing company need a CRM?",
             "Not at first. A shared spreadsheet with the same ten fields for every lead works for a small company. A contractor CRM pays off once several people quote or you're following up on many estimates at once."),
            ("How do I track where my roofing leads come from?",
             "Ask every caller how they heard about you and record it, use a separate phone number or form for each paid source if you can, and count signed jobs per source, not just leads."),
            ("Does {brand} connect to my roofing CRM?",
             "Not directly yet. Leads reach you by email and in your dashboard, and you can export them as a CSV file to import into a spreadsheet or CRM. There's no Zapier link or API at the moment."),
            ("Can {brand} ask callers how they heard about my roofing company?",
             "Yes. You can add up to 10 questions of your own, and 'How did you hear about us?' is a common one. The answer is saved with each lead."),
        ],
    },
    "roofing-website-chat": {
        "date": NEW, "topic": "roofing",
        "seo_title": "Roofing website chat: what homeowners ask",
        "title": "What homeowners type into a roofing company's website chat",
        "description": "The questions homeowners type into a roofing website's chat, when they type them, and how to answer each one so the chat turns into booked inspections.",
        "related": ["blog/roofing-website-that-gets-calls", "blog/does-my-website-need-a-chatbot",
                    "blog/roofing-price-questions", "blog/add-chat-to-your-website"],
        "body": """
<p class="lead">People who won't phone a roofer at 10pm will happily type a question. The same questions come up again and
again. Here they are, with the kind of answers that turn a chat into a booked inspection.</p>
<h2>When the chats come in</h2>
<p>Evenings and weekends, when people finally sit down with the problem. Also during the working day, from people at a desk who
can't make a phone call. Either way, nobody at your company is free to type back. That's why a chat that waits for a person to
reply loses so many of them.</p>
<h2>The questions, and answers that work</h2>
<p><strong>"How much for a new roof?"</strong> Give a real range for a typical home in your area, say what moves the price (size,
pitch, material, layers to tear off), and offer an inspection for an exact figure. "It depends" on its own ends the chat. More in
<a href="/blog/roofing-price-questions">how to answer price questions</a>.</p>
<p><strong>"Do you do free inspections?"</strong> Yes or no, plainly, and what the inspection includes.</p>
<p><strong>"Do you work in Littleton?"</strong> List your towns and ZIP codes so the answer is instant, and be honest when it's no.</p>
<p><strong>"My roof is leaking, can someone come today?"</strong> This isn't a chat question; it's an emergency. Get it to a person
straight away, with simple safety advice in the meantime: keep away from wet wiring and put a bucket under the drip.</p>
<p><strong>"Do you work with insurance?"</strong> Explain what you do (inspect, document the damage, meet the adjuster if the
homeowner wants) and what you don't.</p>
<p><strong>"Can you match my shingles?"</strong> Be honest. Older shingle colors are often discontinued, and a repair may not match
exactly. Say what you'd do about it.</p>
<p><strong>"How long does a replacement take?"</strong> For a typical house, often a day or two once work starts, weather permitting.
Say how far out you're booking, too.</p>
<p><strong>"Do you offer financing?"</strong> Your lender, where to apply, and that the lender decides. See
<a href="/blog/roof-financing-questions">financing questions</a>.</p>
<p><strong>"Are you licensed and insured?"</strong> Your license number and that you can send proof of insurance.</p>
<p><strong>"What warranty do I get?"</strong> The manufacturer's warranty and your own workmanship warranty, in plain words.</p>
<h2>What makes a chat work</h2>
<ul><li><strong>It answers first.</strong> Answer the question, then ask for details. A chat that demands a phone number before
saying anything is just a form.</li>
<li><strong>It asks for the right details:</strong> name, number, address, what's wrong.</li>
<li><strong>It never leaves someone waiting</strong> for a person who's up a ladder.</li>
<li><strong>It's honest about what it is.</strong> If it's an AI, it says so.</li></ul>
<h2>What to avoid</h2>
<ul><li>A chat window that pops open over the page someone is reading.</li>
<li>"Someone will reply shortly" at 11pm, when nobody will.</li>
<li>Answers nobody at the company has checked.</li></ul>
<h2>Where {brand} fits</h2>
<p>{brand} reads your website and writes starter answers to questions like these for you to approve, edit or hide. It answers
in your website chat around the clock (the Starter plan is the chat on its own), gives only the prices and ranges you've approved,
takes the homeowner's details and books inspections into your Google Calendar. Leaks are treated as urgent and passed to your
team. It's one line of code on WordPress, Wix, Squarespace, Shopify, Webflow or any site where you can add a script, and it loads
after your page, so it doesn't slow your site down.</p>
""",
        "faq": [
            ("Does a roofing website need a chat?",
             "It helps when someone answers it. Many homeowners research in the evening and will type a question they wouldn't phone about. A chat that answers straight away and books inspections turns those visits into leads; a chat that waits for a person mostly doesn't."),
            ("Should a roofing website chat give prices?",
             "Give honest ranges for common jobs and explain what changes the price, then offer an inspection for an exact figure. Answering 'it depends' with nothing else usually ends the conversation."),
            ("How does {brand} learn about my roofing company?",
             "It reads your website and writes a business profile and starter answers. You approve, edit or hide each one in your dashboard, add your own, and anything it couldn't answer is listed for you to fill in."),
            ("Does {brand}'s chat work on a WordPress or Wix roofing website?",
             "Yes. It works on WordPress, Wix, Squarespace, Shopify, Webflow and any site where you can add a script tag, including through Google Tag Manager. It's one line of code, and it doesn't slow your site down."),
            ("Can the chat book roof inspections?",
             "Yes. {brand} books inspections straight into Google Calendar, offering only times you're free, and emails you every booking."),
        ],
    },

    # ---------- questions buyers ask (December 2026) ----------
    "ai-receptionist-pros-and-cons": {
        "date": NEW2, "topic": "start",
        "seo_title": "AI receptionist pros and cons: an honest list",
        "title": "AI receptionist pros and cons: an honest list for small businesses",
        "description": "What an AI receptionist does well, where it falls short, and how to tell whether the trade-off is right for your small business before you pay for one.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-cost", "compare/ai-receptionist-vs-hiring-a-receptionist", "compare/ai-receptionist-vs-virtual-receptionist"],
        "body": """
<p class="lead">Most articles about AI receptionists are written to sell you one. This one is too, in the end, but we'd rather you
bought with your eyes open. Here's what an AI receptionist is good at, what it isn't, and how to decide.</p>
<h2>The pros</h2>
<h3>It answers every call and chat, at any hour</h3>
<p>The most common reason a small business loses work isn't price or reputation. It's that nobody picked up. An AI receptionist
answers on the first ring at 7am, at lunchtime, at 11pm and on a Sunday, and it never has a day off.</p>
<h3>It handles several conversations at once</h3>
<p>A person can take one call at a time. During a storm, a heatwave or a Monday morning rush, an AI receptionist answers callers
side by side, so nobody hears a busy tone and tries the next number.</p>
<h3>It gives the same answer every time</h3>
<p>It answers from the information you've approved: your services, your price ranges, your area and your hours. It doesn't have a
bad day, forget the new price list or round a quote down to win the job.</p>
<h3>Every lead arrives with the details taken</h3>
<p>Name, number, address or ZIP code, what the job is and how urgent. You don't have to listen to a rambling voicemail and call back
to ask what they meant.</p>
<h3>It costs a fraction of a person</h3>
<p>A full-time receptionist costs a salary plus payroll taxes and benefits, and still only covers office hours. An AI receptionist
is a fixed monthly price: {brand} costs {price_from}.</p>
<h2>The cons</h2>
<h3>Some callers would rather talk to a person</h3>
<p>Not everyone likes talking to an AI, and some will say so. A good one is upfront that it's an AI, keeps the conversation short
and offers to pass the caller to your team. You'll still lose the occasional caller who hangs up the moment they realize.</p>
<h3>It only knows what you've told it</h3>
<p>If your price list is out of date or a service isn't listed, it can't make up for it. The first couple of weeks are about
reading conversations and adding the answers it didn't have. That's work, though it's mostly a one-off.</p>
<h3>It can't use judgment the way an experienced person can</h3>
<p>It won't spot that a regular customer sounds unusually upset, or bend a policy because it's the right thing to do. It follows
your rules and hands anything unusual to your team.</p>
<h3>It doesn't do everything a receptionist does</h3>
<p>It answers incoming calls and chats, takes inquiries and books appointments. It doesn't chase unpaid invoices, make outbound
follow-up calls, sort the post or greet people at the door.</p>
<h3>Speech recognition isn't perfect</h3>
<p>Strong accents, a bad cell signal or a noisy job site can trip it up, the same as they would a person on the phone. A good system
reads back numbers and addresses so mistakes are caught on the call.</p>
<h2>Who it suits, and who it doesn't</h2>
<table class="cmp"><thead><tr><th>Usually a good fit</th><th>Usually not a good fit</th></tr></thead><tbody>
<tr><td>Owner-operators and small teams who are out on jobs</td><td>Businesses where most calls need expert judgment on the spot</td></tr>
<tr><td>Businesses that miss calls after hours or at busy times</td><td>Businesses that already answer every call, every time</td></tr>
<tr><td>Trades, clinics and salons with common, repeatable questions</td><td>US medical practices that need to collect health information (it would need a BAA)</td></tr>
<tr><td>Anyone whose customers ask the same ten questions</td><td>Customers who mostly don't speak English (it's English only for now)</td></tr></tbody></table>
<h2>How to decide</h2>
<ol><li>Count the calls you miss in a normal week, and what one new customer is worth to you.</li>
<li>Try one on your own business before paying. With {brand} you can set it up and test it free.</li>
<li>Call it yourself with the five questions customers ask most, and one awkward one.</li>
<li>Read every conversation in the first two weeks and fill the gaps.</li></ol>
""",
        "faq": [
            ("What are the main advantages of an AI receptionist?",
             "It answers every call and chat at any hour, handles several conversations at once, gives consistent answers from the information you've approved, takes the same details from every caller, and costs a fixed monthly price rather than a salary."),
            ("What are the disadvantages of an AI receptionist?",
             "Some callers prefer a person, it only knows what you've told it, it can't use judgment the way an experienced receptionist can, it doesn't do office tasks beyond calls and chats, and speech recognition can struggle with a bad line or a noisy background."),
            ("Will an AI receptionist replace my staff?",
             "For most small businesses it covers the calls staff can't get to: after hours, when the line is busy or when everyone is on a job. Anything that needs a person is handed to your team."),
            ("Does {brand} pretend to be a human?",
             "No. It introduces itself as your business's virtual assistant and says plainly that it's an AI if anyone asks. Callers who want a person are handed to your team."),
            ("Can I try {brand} before I pay?",
             "Yes. You can set it up on your own business and test it free. You only pay when you put it live, and every payment has a 14-day money-back guarantee."),
        ],
    },
    "questions-to-ask-before-buying-ai-receptionist": {
        "date": NEW2, "topic": "start",
        "seo_title": "12 questions to ask before buying an AI receptionist",
        "title": "12 questions to ask before you buy an AI receptionist (and our answers)",
        "description": "The questions that separate a useful AI receptionist from an expensive voicemail: accuracy, call transfers, booking, data, contracts and price. With our own answers.",
        "related": ["blog/best-ai-receptionist-small-business", "blog/ai-receptionist-pros-and-cons", "blog/will-callers-know-its-ai", "compare/ai-receptionist-vs-virtual-receptionist"],
        "body": """
<p class="lead">Every AI receptionist demo sounds impressive. The differences show up later: when a caller asks something
unusual, when there's an emergency, or when you try to cancel. Ask these twelve questions of any provider. We've answered them for
{brand} too, including where the answer is "not yet".</p>
<h2>About the answers it gives</h2>
<h3>1. Where do its answers come from?</h3>
<p>You want answers that come from your business, not from the internet in general. <strong>Our answer:</strong> {brand} reads
your website and drafts your profile and answers, and you approve, edit or hide each one before it goes live.</p>
<h3>2. What happens when it doesn't know?</h3>
<p>The worst answer is a confident guess. <strong>Our answer:</strong> it says it doesn't know, takes the details and offers a
callback from your team. Unanswered questions are listed in your dashboard for you to fill in.</p>
<h3>3. Can it quote prices without making them up?</h3>
<p><strong>Our answer:</strong> it only gives prices and ranges you've approved, says the final price is confirmed by your team,
and won't invent discounts.</p>
<h2>About calls</h2>
<h3>4. Can it put urgent calls through to me?</h3>
<p><strong>Our answer:</strong> yes. You choose which calls go where: emergencies to an on-call phone, other calls to your office
in office hours. With call whisper, you hear who's calling and why before you accept.</p>
<h3>5. Do I have to change my phone number?</h3>
<p><strong>Our answer:</strong> no. On the Business plan your assistant gets its own number, and you forward your existing number
to it, for example only the calls you miss. See <a href="/blog/forward-calls-to-ai-receptionist">how call forwarding works</a>.</p>
<h3>6. How many calls can it take at once?</h3>
<p><strong>Our answer:</strong> up to three calls at once as standard, plus as many website chats as come in.</p>
<h2>About bookings and leads</h2>
<h3>7. Can it book appointments into my calendar?</h3>
<p><strong>Our answer:</strong> it books straight into Google Calendar and only offers times you're free. Outlook and Apple
calendars connect by their calendar address so it can see when you're busy.</p>
<h3>8. How do leads reach me?</h3>
<p><strong>Our answer:</strong> by email for every new lead, and in your dashboard, where you can export them as a CSV file. There's
no CRM integration or text alert yet.</p>
<h3>9. Can I choose what it asks?</h3>
<p><strong>Our answer:</strong> it always takes a name, a number and what the inquiry is about, and you can add up to 10 questions of
your own.</p>
<h2>About data, contracts and price</h2>
<h3>10. Who sees my customers' conversations?</h3>
<p><strong>Our answer:</strong> only your team. The AI runs on our own servers, so conversations aren't sent to outside AI
companies or used to train other models. Calls are recorded, and callers hear a short notice first.</p>
<h3>11. Is there a contract or setup fee?</h3>
<p><strong>Our answer:</strong> no setup fee and no contract. You can cancel or pause from your dashboard, and every payment has a
14-day money-back guarantee.</p>
<h3>12. What does it really cost per month?</h3>
<p>Watch for per-minute charges, per-lead fees and "setup" costs that don't appear on the pricing page. <strong>Our answer:</strong>
a fixed monthly plan, priced below:</p>
{plans_table}
<h2>What it can't do yet</h2>
<p>Honesty saves you a refund. {brand} works in English only, for businesses in the US and UK. It doesn't reply by text message,
WhatsApp or social media, doesn't make outbound calls, doesn't take payments, and isn't HIPAA compliant.</p>
""",
        "faq": [
            ("What should I look for in an AI receptionist?",
             "Answers that come from your own approved information, an honest 'I don't know' instead of a guess, a way to put urgent calls through to you, calendar booking, the details you need on every lead, clear data handling, no long contract and a price with no hidden per-minute or per-lead fees."),
            ("Do AI receptionists make things up?",
             "Some can. Ask how the provider stops it. {brand} only gives prices, guarantees and promises from answers you've approved, and when it doesn't know something it takes the details for your team instead of guessing."),
            ("Can I keep my business phone number with an AI receptionist?",
             "Usually, yes. With {brand} you keep your number and forward calls to your assistant's number, for example only the ones you don't answer."),
            ("Does {brand} integrate with my CRM?",
             "Not directly yet. Leads reach you by email and in your dashboard, where you can export them as a CSV file, and bookings sync with Google Calendar."),
            ("Is there a contract with {brand}?",
             "No. There's no contract, no setup fee and no cancellation fee. You can cancel or pause your plan from your dashboard."),
        ],
    },
    "set-up-ai-receptionist-checklist": {
        "date": NEW2, "topic": "start",
        "seo_title": "How to set up an AI receptionist: a checklist",
        "title": "How to set up an AI receptionist: a checklist for your first week",
        "description": "A step-by-step checklist for setting up an AI receptionist well: the information it needs, urgent-call rules, test calls, call forwarding and the first week of reviews.",
        "related": ["blog/forward-calls-to-ai-receptionist", "blog/add-chat-to-your-website", "blog/ai-receptionist-emergencies-angry-callers",
                    "blog/questions-to-ask-before-buying-ai-receptionist"],
        "body": """
<p class="lead">An AI receptionist is only as good as what you teach it. The setup itself takes about ten minutes; the difference
between a good assistant and a frustrating one is the hour you spend checking its answers and the first week of reading
conversations. Here's the checklist we'd follow.</p>
<h2>Before you start: gather five things</h2>
<ul><li><strong>Your services</strong>, including the ones you don't do (customers ask).</li>
<li><strong>Price ranges</strong> for your most common jobs, and how a final price is confirmed.</li>
<li><strong>Your service area</strong>: towns, ZIP codes or a radius.</li>
<li><strong>Your hours</strong>, including holidays and when emergencies are covered.</li>
<li><strong>Your urgent list</strong>: the situations that should reach a person right away.</li></ul>
<h2>Day 1: set it up</h2>
<ol><li><strong>Paste your website.</strong> {brand} reads it and drafts your business profile and starter answers.</li>
<li><strong>Check every answer.</strong> Approve the right ones, fix the nearly right ones and hide anything you don't want said.
Pay most attention to prices, guarantees and anything that sounds like a promise.</li>
<li><strong>Add what your website doesn't say.</strong> Payment methods, warranty terms, how soon you can usually visit, whether you
do weekend work.</li>
<li><strong>Choose what it asks every lead.</strong> Name, number and the reason for the call are always taken. Add the questions
you'd ask yourself, up to 10, such as the address, the age of the system or how they heard about you.</li>
<li><strong>Set your call rules.</strong> Who gets emergencies, who gets everything else in office hours, and what happens when
nobody picks up.</li>
<li><strong>Connect your calendar</strong> if you want it to book: Google Calendar for booking, or an Outlook or Apple calendar
address so it sees when you're busy. Set slot length and time off.</li>
<li><strong>Choose its name, voice and tone</strong>, and add your logo and colors to the chat.</li></ol>
<h2>Day 1: test it like a customer</h2>
<p>Use the playground, then call it from your own phone. Try:</p>
<ul><li>Your five most common questions.</li><li>A price question for a job you do, and one you don't.</li>
<li>An address outside your area.</li><li>An emergency from your urgent list.</li>
<li>"Can I speak to a person?"</li><li>Something it can't possibly know.</li></ul>
<p>If an answer is wrong, fix it in your answers and call again. Don't go live until the emergency test reaches the right phone.</p>
<h2>Day 2: put it live</h2>
<ul><li><strong>Website:</strong> paste the one-line install code into your site, or ask whoever runs it. It works on WordPress, Wix,
Squarespace, Shopify, Webflow and through Google Tag Manager.</li>
<li><strong>Phone:</strong> turn on forwarding for the calls you miss, when you're busy, or after hours. Start with missed calls
only if you're nervous; widen it once you trust it.</li></ul>
<h2>Days 3 to 7: read everything</h2>
<p>Read every conversation for the first week. You're looking for three things: questions it couldn't answer (add the answer),
answers that were right but worded badly (edit them), and leads that should have been urgent (add them to your urgent list). Most
businesses find a handful of gaps in week one and very few after that.</p>
<h2>After the first month</h2>
<ul><li>Check your overview: conversations, leads, calls answered and how much it handled on its own.</li>
<li>Update prices whenever your own price list changes.</li>
<li>Before a busy season, add the questions that season brings.</li></ul>
""",
        "faq": [
            ("How long does it take to set up an AI receptionist?",
             "Setting up {brand} takes about ten minutes: paste your website, check the answers it drafts and add the install line. Plan another hour to check answers properly and test it, and some time in the first week reading conversations."),
            ("What information does an AI receptionist need?",
             "Your services, price ranges, service area, hours, the situations that count as urgent, and the details you want taken from every caller. Most of it can come from your website."),
            ("Should I forward all my calls to the AI receptionist?",
             "Start with the calls you miss: unanswered after a few rings, when your line is busy, and after hours. Once you trust its answers, you can send more."),
            ("How do I test an AI receptionist before going live?",
             "Ask it your most common questions, a price question, an address outside your area, an emergency, a request to speak to a person and something it can't know. Fix any wrong answers and test again, and make sure the emergency reaches the right phone."),
            ("Do I need technical skills to install {brand}?",
             "No. The website chat is one line of code with steps for WordPress, Shopify, Wix and Google Tag Manager, and phone answering uses your carrier's call forwarding."),
        ],
    },
    "google-local-services-ads-calls": {
        "date": NEW2, "topic": "leads",
        "seo_title": "Google Local Services Ads: answer every lead",
        "title": "Google Local Services Ads: why answering every call matters as much as your bid",
        "description": "How Google Local Services Ads leads work for home service businesses, why responsiveness affects your ranking, and how to answer every lead you pay for.",
        "related": ["blog/how-fast-to-respond-to-leads", "blog/how-much-does-a-missed-call-cost-trades",
                    "blog/google-business-profile-for-roofers", "blog/stop-missing-calls-on-the-job"],
        "body": """
<p class="lead">Local Services Ads, the listings with the Google Guaranteed or Google Screened badge at the top of the results,
charge you per lead rather than per click. That makes every unanswered call doubly expensive: you've paid for a customer who then
calls someone else.</p>
<h2>How Local Services Ads work, briefly</h2>
<ul><li>You pass Google's background and license checks for your trade, set a weekly budget and choose the job types and areas
you serve.</li>
<li>Customers call or message you straight from the ad. You pay for leads related to your services, not for clicks.</li>
<li>Leads that don't fit (a job type you don't offer, outside your area, a sales call) can often be disputed for a credit in
your account. Check Google's current rules, which change from time to time.</li></ul>
<h2>Why answering matters for your ranking</h2>
<p>Google says it ranks Local Services Ads on things like your distance from the customer, your reviews, your business hours and
your <strong>responsiveness to customer inquiries</strong>. In plain terms: businesses that pick up and reply quickly tend to be
shown more. Missed calls and slow replies don't just lose that lead; over time, they can mean fewer leads.</p>
<h2>Setting your hours honestly</h2>
<p>It's tempting to list 24/7 hours to appear in more searches. Only do it if someone or something really answers at 2am. A
customer who reaches voicemail at night is a lost lead and possibly a bad review. If an AI receptionist covers your nights, list
the hours it covers and make sure urgent calls reach your on-call phone.</p>
<h2>Answering every lead you pay for</h2>
<ol><li><strong>Pick up in seconds.</strong> Customers usually contact more than one business. The first one to answer usually gets
the job. See <a href="/blog/how-fast-to-respond-to-leads">how fast to respond to leads</a>.</li>
<li><strong>Reply to message leads within minutes</strong>, not at the end of the day.</li>
<li><strong>Take the same details every time</strong>: name, number, address, job type, urgency.</li>
<li><strong>Mark each lead's outcome</strong> in the Local Services dashboard (booked, not booked) so you can see your real cost
per job.</li>
<li><strong>Ask happy customers for a review.</strong> Reviews feed your ranking too.</li></ol>
<h2>Where an AI receptionist fits</h2>
<p>Forward the calls you can't take to {brand} and every Local Services lead is answered on the first ring, day or night. It
answers from your own prices and service area, books the job or takes the details, and emails you each lead. Urgent jobs go
straight to your phone. It doesn't reply inside the Local Services messaging inbox, so keep an eye on message leads yourself.</p>
<h2>Track it</h2>
<p>Ask every new customer how they found you, and compare Local Services leads, calls answered and jobs booked each month. If you're
paying for leads, the cheapest improvement is answering all of them.</p>
""",
        "faq": [
            ("Do I pay for missed calls on Google Local Services Ads?",
             "Google charges for leads related to your business, and its rules on which calls count change over time, so check its current help pages. Either way, a missed call is a customer you paid to reach who may now call a competitor."),
            ("How does Google rank Local Services Ads?",
             "Google says it considers factors such as your distance from the customer, your review score and number of reviews, your responsiveness to inquiries, your business hours and any serious complaints. Your budget affects how many leads you can get."),
            ("Can I dispute a bad Local Services lead?",
             "Often, yes. Leads for job types you don't offer, outside your area or that are spam can usually be disputed for a credit. Google publishes the current rules in its help center."),
            ("Can an AI receptionist answer Google Local Services calls?",
             "Yes. Forward the calls to {brand} and it answers every one, takes the details or books the job, and puts urgent calls through to you. It doesn't reply to message leads inside the Local Services inbox."),
        ],
    },

    # ---------- for plumbers, HVAC and electricians ----------
    "how-plumbers-get-more-calls": {
        "date": NEW2, "topic": "trades",
        "seo_title": "How plumbers get more calls: 10 ways that work",
        "title": "How plumbers get more calls: 10 ways that work for a small plumbing business",
        "description": "Practical, low-cost ways for a small plumbing business to get more calls: Google profile, reviews, Local Services Ads, a website that converts, and answering every call.",
        "related": ["industry/plumbers", "blog/plumbing-emergency-call-triage", "blog/plumbing-price-questions-on-the-phone",
                    "blog/google-local-services-ads-calls"],
        "body": """
<p class="lead">Most plumbing work starts with a search on a phone, often in a hurry. Getting more calls is about being in those
results, looking trustworthy at a glance, and answering when the customer calls. Here are ten things that work, roughly cheapest
first.</p>
<h2>1. Answer the calls you already get</h2>
<p>Before you spend a dollar on marketing, check how many calls you miss. Plumbers are under sinks, in crawl spaces and driving
between jobs. If a third of your calls go to voicemail, fixing that is worth more than any ad. Forward unanswered calls to someone
or something that picks up.</p>
<h2>2. Complete your Google Business Profile</h2>
<p>Pick the right primary category (Plumber), list every service, set your service area, add real photos of your van, team and work,
and keep your hours accurate. Post an update every couple of weeks. This is free and it's what customers see first.</p>
<h2>3. Get more reviews, steadily</h2>
<p>Ask every satisfied customer, by text with a direct link, the same day the job is done. A steady flow of recent reviews beats a
burst of old ones. Reply to every review, including the bad ones, calmly. Don't offer rewards for reviews or only ask the happy
customers you're sure of: Google's and the FTC's rules prohibit that.</p>
<h2>4. Make your website answer the big three questions</h2>
<p>Do you cover my area? Roughly what will it cost? How soon can you come? Put the answers on your home page, with your phone number
big enough to tap. Add a page for each main service (drain cleaning, water heaters, leak repair) and each main town you serve.</p>
<h2>5. Answer website visitors at night</h2>
<p>Many people research a dripping faucet or a slow drain in the evening. A chat assistant that answers questions and books the job
catches the ones who'd otherwise fill in a contact form on three websites.</p>
<h2>6. Try Google Local Services Ads</h2>
<p>You pay per lead, not per click, and the Google Guaranteed badge builds trust. It only pays off if you answer quickly: see
<a href="/blog/google-local-services-ads-calls">why answering matters for Local Services Ads</a>.</p>
<h2>7. Be known for emergencies (or clearly not)</h2>
<p>If you do emergency work, say so clearly, with your hours. If you don't, say that too and point people to what to do meanwhile.
Either way, have a plan for night calls. See our <a href="/blog/plumbing-emergency-call-triage">plumbing emergency triage guide</a>.</p>
<h2>8. Partner with people who see plumbing problems first</h2>
<p>Property managers, real estate agents, home inspectors and general contractors all need a plumber they trust. One good property
manager can be worth dozens of individual customers.</p>
<h2>9. Follow up on estimates</h2>
<p>Water heater replacements and repipes are considered purchases. A short call or text two days after the estimate wins jobs that
would otherwise drift.</p>
<h2>10. Track where calls come from</h2>
<p>Ask every new customer how they found you, and write it down. After three months you'll know which of the above actually pays.</p>
<h2>Where {brand} helps</h2>
<p>{brand} answers your calls and website chats when you can't: it gives your service call fee and price ranges, checks the ZIP code
against your area, books routine jobs into your calendar and puts burst pipes and leaks straight through to your phone.</p>
""",
        "faq": [
            ("How can a plumber get more customers without spending much?",
             "Answer every call, complete your Google Business Profile, ask every happy customer for a review the same day, make your website answer area, price and timing questions, and build relationships with property managers and real estate agents."),
            ("Are Google Local Services Ads worth it for plumbers?",
             "They can be, because you pay per lead and the Google Guaranteed badge builds trust. They only pay off if you answer leads quickly, since unanswered leads still cost money and Google considers responsiveness."),
            ("How many calls does a plumbing business miss?",
             "It varies, but owner-operators often miss a large share while working or driving. Check your call log for a week and count the unanswered calls; that number tells you whether answering is your biggest problem."),
            ("Can {brand} book plumbing jobs?",
             "Yes. It books routine jobs into Google Calendar using only your free slots, or takes the details for you to confirm, and sends urgent jobs like leaks straight to your phone."),
        ],
    },
    "plumbing-emergency-call-triage": {
        "date": NEW2, "topic": "trades",
        "seo_title": "Which plumbing calls are emergencies? A triage guide",
        "title": "Which plumbing calls are emergencies? A phone triage guide for plumbers",
        "description": "How to tell a true plumbing emergency from a next-day job on the phone, what to tell the customer to do right away, and how to get the call to whoever is on call.",
        "related": ["industry/plumbers", "blog/24-7-emergency-answering-plumbers-hvac-roofers", "blog/after-hours-call-script",
                    "blog/how-plumbers-get-more-calls"],
        "body": """
<p class="lead">To the customer, every plumbing problem feels like an emergency. To you, some are, some can wait until morning,
and some are next week. Deciding quickly and consistently on the phone protects your nights, your customers' homes and your
reputation.</p>
<h2>Ask these first</h2>
<ol><li><strong>Is water coming out right now, and can you stop it?</strong></li>
<li><strong>Is it near anything electrical?</strong> Outlets, the breaker panel, light fittings.</li>
<li><strong>Can you smell gas?</strong> If yes, this isn't a plumbing call yet: see below.</li>
<li><strong>Do you have any working toilet and water?</strong></li>
<li><strong>Is sewage coming up anywhere?</strong></li>
<li><strong>What's the address?</strong></li></ol>
<h2>Emergency, same day or tomorrow?</h2>
<table class="cmp"><thead><tr><th>Situation</th><th>Usually</th><th>Tell the customer</th></tr></thead><tbody>
<tr><td>Burst pipe or water pouring through a ceiling</td><td>Emergency</td><td>Shut off the main water valve; keep away from wet electrics</td></tr>
<tr><td>Sewage backing up into the house</td><td>Emergency</td><td>Stop running water and flushing; keep people and pets away</td></tr>
<tr><td>No water at all to the home</td><td>Emergency (check with the water utility first)</td><td>Ask neighbors; check the utility's outage page</td></tr>
<tr><td>Water heater leaking heavily</td><td>Emergency or same day</td><td>Turn off its cold water supply and power or gas, if they know how</td></tr>
<tr><td>Only toilet blocked, no other toilet</td><td>Same day</td><td>Don't keep flushing</td></tr>
<tr><td>No hot water, no leak</td><td>Same day or next day</td><td>Check the breaker or pilot light, if safe</td></tr>
<tr><td>Dripping faucet, slow drain, running toilet</td><td>Book it in</td><td>Turn off the fixture's shut-off valve if it's annoying</td></tr></tbody></table>
<h2>Gas smells are not a plumbing call</h2>
<p>If the customer smells gas, they should leave the house, avoid switching anything on or off, and call their gas utility's
emergency line or 911 from outside. Once the utility has made it safe, you can talk about the repair. Whoever answers your phone
should say this every time, word for word.</p>
<h2>Teach every customer where the main shut-off is</h2>
<p>Half of a burst pipe's damage happens while the customer looks for the valve. Common places: where the water line enters the house,
in the basement or crawl space, near the water heater, in a utility closet, or at the meter by the street. Put a short guide on
your website and mention it on every emergency call.</p>
<h2>Getting the call to the right person</h2>
<ul><li>Decide who's on call each night and weekend, and write it down.</li>
<li>Agree your emergency call-out fee and say it on the call, so there's no argument at the door.</li>
<li>Take the address and a callback number before anything else, in case the call drops.</li>
<li>Send routine jobs to the morning list rather than waking anyone up.</li></ul>
<h2>How {brand} handles it</h2>
<p>{brand} asks your triage questions on every call and chat, at any hour. For a burst pipe or sewage backup it gives the safety
steps you've approved, takes the address and puts the call through to your on-call phone, or sends an urgent alert. A dripping
faucet at midnight gets booked into a free slot instead, and you sleep.</p>
""",
        "faq": [
            ("What counts as a plumbing emergency?",
             "Burst pipes, water coming through ceilings or near electrics, sewage backing up into the house, a heavily leaking water heater and a complete loss of water (after checking for a utility outage). Dripping faucets, slow drains and most no-hot-water calls can usually wait for the next working day."),
            ("What should a customer do while waiting for an emergency plumber?",
             "Turn off the main water shut-off valve, keep away from wet outlets and electrics, move valuables, and catch what they can with buckets and towels. With a sewage backup, stop running water and flushing."),
            ("Should a plumber take calls about a gas smell?",
             "The first step isn't a plumber. The customer should leave the building, avoid switching anything on or off, and call the gas utility's emergency line or 911 from outside. The repair comes after the utility has made it safe."),
            ("Can {brand} tell which plumbing calls are urgent?",
             "Yes. You list what counts as urgent, and it asks the right questions, gives the safety advice you approve and puts urgent calls through to your on-call phone. Routine jobs are booked or taken down for the morning."),
        ],
    },
    "plumbing-price-questions-on-the-phone": {
        "date": NEW2, "topic": "trades",
        "seo_title": "How plumbers answer 'how much do you charge?'",
        "title": "How plumbers should answer \"how much do you charge?\" on the phone",
        "description": "How to answer plumbing price questions on the phone without scaring customers off or quoting blind: service call fees, flat-rate pricing, ranges and what to say.",
        "related": ["industry/plumbers", "blog/how-plumbers-get-more-calls", "blog/roofing-price-questions",
                    "blog/after-hours-call-script"],
        "body": """
<p class="lead">"How much do you charge?" is usually the first question, and the most common reason a call ends without a booking.
Say "it depends" and the customer calls the next plumber. Quote a number blind and you lose money or trust at the door. Here's a
middle way that works.</p>
<h2>Why customers ask first</h2>
<p>They're not trying to trap you. Most people have no idea whether a water heater costs $500 or $5,000, and they're scared of a
surprise bill. What they want is reassurance that you're fair and a sense of the size of the job. Give them that, and most will
book.</p>
<h2>Know your own pricing model, and say it plainly</h2>
<ul><li><strong>Service call or trip fee:</strong> what it costs for you to come out and diagnose, and whether it's credited against
the repair. Always say this upfront.</li>
<li><strong>Flat-rate pricing:</strong> a set price per task (replace a wax ring, install a garbage disposal). Easiest for customers
to understand.</li>
<li><strong>Time and materials:</strong> an hourly rate plus parts. Honest, but harder for customers to picture, so give a typical
total too.</li>
<li><strong>After-hours rates:</strong> if evenings and weekends cost more, say so before you go out.</li></ul>
<h2>The answer that works</h2>
<p>Use a range for the typical job, explain what moves it, and offer the next step:</p>
<p><em>"Most garbage disposal replacements are between $250 and $450 including the unit, depending on which model you want. Our
service call is $89, and it's credited if you go ahead. I can get someone out tomorrow morning. What's your ZIP code?"</em></p>
<p>That answer gives a number, sets expectations, shows the fee is fair and asks for the booking.</p>
<h2>Jobs you shouldn't price on the phone</h2>
<p>Hidden leaks, sewer line problems, repipes and anything involving digging. Explain why: "I'd be guessing, and I don't want to give
you a number that changes. The diagnostic is $X and you'll get a firm price before any work starts."</p>
<h2>Common questions, ready answers</h2>
<ul><li><strong>"Do you charge to come out?"</strong> Say the fee and whether it's credited.</li>
<li><strong>"Is it cheaper if I buy the parts?"</strong> Explain your policy on customer-supplied parts and warranties.</li>
<li><strong>"Do you give free estimates?"</strong> Many plumbers do for larger jobs (water heaters, repipes) and charge a diagnostic
for repairs. Say which is which.</li>
<li><strong>"Do you offer financing?"</strong> If you do, say for which jobs and who the lender is.</li>
<li><strong>"Can you match this other quote?"</strong> Ask what's included in it before you answer.</li></ul>
<h2>Put prices where customers can see them</h2>
<p>A short "typical prices" page on your website, with ranges and your service call fee, filters out bargain hunters and builds trust
with everyone else. It also means fewer calls that are only about price.</p>
<h2>Consistent answers, even when you're busy</h2>
<p>{brand} answers price questions on calls and chat from the ranges you set, always mentions your service call fee and says the
final price is confirmed on site. If a customer quotes a price outside your range or asks for a discount, it doesn't agree to it: it
takes the details for you.</p>
""",
        "faq": [
            ("Should plumbers give prices over the phone?",
             "Give a range for typical jobs and your service call fee, explain what changes the price, and confirm the final price on site. Avoid firm quotes for hidden leaks, sewer problems or anything you can't see."),
            ("What is a plumbing service call fee?",
             "A charge for coming out and diagnosing the problem. Many plumbers credit it against the repair if the customer goes ahead. Say the amount and whether it's credited before you book."),
            ("Is flat-rate pricing better than hourly for plumbers?",
             "Flat-rate prices are easier for customers to understand and compare, which helps on the phone. Hourly pricing is fair for unpredictable work, but give a typical total so customers can picture the cost."),
            ("Will {brand} quote my plumbing prices correctly?",
             "It only gives the prices and ranges you've approved, mentions your service call fee, says the final price is confirmed on site and won't agree to discounts. Anything it can't price is taken down for you."),
        ],
    },
    "hvac-no-heat-no-cool-call-script": {
        "date": NEW2, "topic": "trades",
        "seo_title": "No-heat and no-cool call script for HVAC companies",
        "title": "No heat or no AC: a call script for HVAC companies (with safety checks)",
        "description": "A phone script for HVAC no-heat and no-cool calls: safety questions first, simple checks the homeowner can do, how to prioritize and what to promise.",
        "related": ["industry/hvac", "blog/hvac-seasonal-call-rush", "blog/hvac-maintenance-agreements",
                    "blog/24-7-emergency-answering-plumbers-hvac-roofers"],
        "body": """
<p class="lead">A no-heat call on the first cold night or a no-AC call in a heatwave is stressful for the homeowner and busy for
you. A good script keeps people safe, fixes the easy problems over the phone, and books the rest in the right order.</p>
<h2>Step 1: safety first, every time</h2>
<ul><li><strong>"Is your carbon monoxide alarm going off, or does anyone feel dizzy, sick or have a headache?"</strong> If yes:
everyone out of the house now, and call 911 from outside.</li>
<li><strong>"Can you smell gas?"</strong> If yes: leave the house, don't switch anything on or off, and call the gas utility's
emergency line or 911 from outside.</li>
<li><strong>"Is anyone in the house very young, elderly or unwell?"</strong> This moves the call up your list.</li></ul>
<h2>Step 2: the five-minute checks</h2>
<p>A surprising number of calls are solved here. Ask the homeowner, only if they're comfortable:</p>
<ol><li><strong>Thermostat:</strong> is it set to heat (or cool), above (or below) the room temperature, and does the screen
work? Dead thermostat batteries are a classic.</li>
<li><strong>Breaker:</strong> has the furnace or air conditioner breaker tripped? Reset it once; if it trips again, leave it off.</li>
<li><strong>Furnace switch:</strong> the light-style switch near the furnace is often turned off by accident.</li>
<li><strong>Filter:</strong> a very dirty filter can stop a system. When was it last changed?</li>
<li><strong>Outdoor unit (AC):</strong> is it running? Is it iced up or blocked by leaves?</li></ol>
<p>If one of these fixes it, you've earned a loyal customer without a truck roll. Offer a tune-up booking anyway.</p>
<h2>Step 3: take the details your technician needs</h2>
<ul><li>Address and best callback number.</li><li>Type of system: gas furnace, heat pump, boiler, central AC, mini-split.</li>
<li>Approximate age and make, if they know.</li><li>Any error code or flashing light on the unit.</li>
<li>What happened: no air at all, air but not warm or cool, strange noise, water leaking.</li>
<li>Whether they're on a maintenance plan with you.</li></ul>
<h2>Step 4: prioritize honestly</h2>
<p>When everyone wants a visit today, apply your order the same way on every call: safety first, vulnerable people without heat or
cooling next, then no heat or cooling at all, then partial faults and servicing. Tell callers your real lead time. People cope with
"Thursday morning" far better than with silence.</p>
<h2>Step 5: what to say while they wait</h2>
<ul><li><strong>No heat:</strong> use safe electric space heaters with clearance from furniture, close doors to keep heat in
one room, and keep taps dripping in a hard freeze to protect pipes.</li>
<li><strong>No AC:</strong> close blinds, use fans, drink water, and spend the hottest hours somewhere cool if anyone's vulnerable.</li>
<li>Never suggest running a gas oven or grill indoors for heat.</li></ul>
<h2>Running the script at 2am</h2>
<p>{brand} follows your script on every call and chat, any hour. It asks the safety questions first and gives your approved
advice, walks through the simple checks, takes the system details and error code, books servicing into free slots, and puts true
emergencies through to your on-call technician.</p>
""",
        "faq": [
            ("What should I check before calling an HVAC company for no heat?",
             "Make sure the thermostat is set to heat and has working batteries, check the furnace breaker and the switch near the furnace, and look at the filter. If there's a gas smell or a carbon monoxide alarm, leave the house and call the utility or 911 from outside."),
            ("Is no heat an emergency?",
             "It's urgent when it's very cold, when pipes could freeze, or when young children, elderly or unwell people are in the home. A gas smell or carbon monoxide alarm is always an emergency for the utility or 911 first."),
            ("What details should an HVAC dispatcher take?",
             "The address, a callback number, the type and age of the system, any error code, what exactly is happening, whether anyone vulnerable is in the home, and whether they're on a maintenance plan."),
            ("Can {brand} follow my HVAC call script?",
             "Yes. It asks your safety questions first, gives the advice you approve, takes the system details and up to 10 questions of your own, books routine visits and puts emergencies through to your on-call phone."),
        ],
    },
    "hvac-maintenance-agreements": {
        "date": NEW2, "topic": "trades",
        "seo_title": "How to sell more HVAC maintenance agreements",
        "title": "How to sell more HVAC maintenance agreements (and keep the members you have)",
        "description": "How HVAC companies sell maintenance agreements that customers keep: what to include, how to price and explain them, when to offer them and how to book the visits.",
        "related": ["industry/hvac", "blog/hvac-seasonal-call-rush", "blog/hvac-no-heat-no-cool-call-script",
                    "blog/how-much-does-a-missed-call-cost-trades"],
        "body": """
<p class="lead">Maintenance agreements smooth out the seasons: steady work in spring and fall, loyal customers who call you first
when something breaks, and recurring revenue that makes a business worth more. The hard part is selling them without sounding
like an upsell.</p>
<h2>What a good agreement includes</h2>
<ul><li><strong>One or two tune-ups a year</strong>: heating in the fall, cooling in spring.</li>
<li><strong>Priority scheduling</strong> when it's busy. This is the benefit customers value most on the first cold night.</li>
<li><strong>A discount on repairs</strong>, often 10 to 15 percent.</li>
<li><strong>No overtime charge</strong>, or a reduced one, for members.</li>
<li><strong>Reminders</strong> so they never have to remember to book.</li></ul>
<p>Keep it simple. Two tiers at most. A customer should understand the plan in one sentence.</p>
<h2>Price it so it pays for itself, visibly</h2>
<p>Customers buy when the math is obvious: "Two tune-ups would normally cost more than the plan, and you get priority and a repair
discount on top." Monthly billing lowers the barrier; annual billing lowers your churn. Many companies offer both.</p>
<h2>When to offer it</h2>
<ol><li><strong>After a repair</strong>, when the customer has just felt the pain of a breakdown.</li>
<li><strong>At the end of every tune-up</strong>, with the technician's findings in hand.</li>
<li><strong>On install day</strong>, often with the first year included in the price of a new system.</li>
<li><strong>On the phone</strong>, when a caller asks how much a tune-up costs: "It's $X, or it's included in our plan, which also
gets you priority when it's busy."</li></ol>
<h2>How to explain it without the hard sell</h2>
<p>Talk about what they get, not what it is. Not "would you like our Comfort Club?" but "Members get seen first when it's busy, and
two tune-ups a year that keep the warranty valid and catch problems early." Then stop talking.</p>
<h2>Keep the members you've got</h2>
<ul><li>Actually deliver priority when it's busy. Nothing loses a member faster than waiting behind non-members.</li>
<li>Contact members to book their tune-up before they have to think about it.</li>
<li>Leave a short written report after each visit, so they see what they paid for.</li>
<li>Renew automatically, with a reminder before the charge.</li></ul>
<h2>Answer members first</h2>
<p>{brand} can tell callers what your plan includes and what it costs, using your wording, and it asks every caller whether they're
on a plan, so members are flagged on the lead you receive. It books tune-ups into free slots in your calendar. It doesn't make the
reminder calls or take payments: keep those in your field service software.</p>
""",
        "faq": [
            ("What should an HVAC maintenance agreement include?",
             "Usually one or two tune-ups a year, priority scheduling when it's busy, a discount on repairs, reduced or no overtime charges, and reminders to book. Keep it to one or two simple tiers."),
            ("How do you sell HVAC maintenance plans?",
             "Offer them after a repair, at the end of every tune-up, on install day and when callers ask about tune-up prices. Explain what members get, such as priority service and repair discounts, rather than pushing the plan's name."),
            ("Why do HVAC companies want maintenance agreements?",
             "They fill quiet months with tune-ups, keep customers loyal when something breaks, and bring recurring revenue that makes cash flow steadier and the business more valuable."),
            ("Can {brand} tell callers about my maintenance plan?",
             "Yes. It explains your plan and price in your own words, asks callers whether they're members so you can prioritize them, and books tune-ups into your calendar. It doesn't take payments or make reminder calls."),
        ],
    },
    "how-electricians-get-more-leads": {
        "date": NEW2, "topic": "trades",
        "seo_title": "How electricians get more leads: a practical guide",
        "title": "How electricians get more leads (without paying for shared ones)",
        "description": "Practical ways for small electrical contractors to get more residential leads: Google profile, reviews, EV charger and panel pages, partners and answering every call.",
        "related": ["industry/electricians", "blog/electrical-emergency-calls", "blog/ev-charger-installation-questions",
                    "blog/shared-roofing-leads-worth-it"],
        "body": """
<p class="lead">Electrical work has a trust problem the customer can't see past: they can't judge your work, only whether you seem
safe, licensed and reliable. The electricians who get the most leads make that obvious, then answer the phone.</p>
<h2>1. Make your license and insurance impossible to miss</h2>
<p>Put your license number, insurance and any certifications on your website, Google profile and van. "Licensed and insured" with a
number behind it beats any slogan.</p>
<h2>2. Build pages for the jobs people search for</h2>
<p>Homeowners don't search for "electrician" as much as for the job: EV charger installation, panel upgrade, generator hookup,
outlet not working, recessed lighting, ceiling fan installation. A page for each, with a typical price range, a photo and your
phone number, brings in searches that a single home page never will.</p>
<h2>3. Own your Google Business Profile</h2>
<p>Choose Electrician as your primary category, list every service, set your service area, and add photos of real jobs (tidy panels
are surprisingly persuasive). Keep hours accurate, especially if you take emergency calls.</p>
<h2>4. Ask for reviews that mention the job</h2>
<p>Ask every customer, the same day, with a direct link. Reviews that say "installed our EV charger" help you show up for that
search. Don't offer rewards or filter who you ask.</p>
<h2>5. Partner with people who need electricians</h2>
<p>General contractors, remodelers, HVAC companies, solar installers, property managers and EV dealerships all send electrical work
somewhere. One reliable referral partner can keep a small shop busy.</p>
<h2>6. Be clear about emergencies</h2>
<p>Say whether you take emergency calls and when. Have a plan for what callers hear at night. Our
<a href="/blog/electrical-emergency-calls">electrical emergency call guide</a> covers what to tell them.</p>
<h2>7. Think twice about shared leads</h2>
<p>Lead marketplaces sell the same homeowner to several contractors, and the one who calls back first usually wins. If you buy them,
you need to answer instantly. The money is often better spent on your own profile and website.</p>
<h2>8. Answer every call</h2>
<p>An electrician on a ladder with both hands in a panel can't take a call. Every one that goes to voicemail is a customer deciding
whether to wait. Forward the calls you miss to a person or an AI receptionist that can take the details or book the job.</p>
<h2>Where {brand} fits</h2>
<p>{brand} answers your calls and website chats when you're working: it explains your services and price ranges for EV chargers,
panel upgrades and repairs, checks the customer is in your area, books estimates into your calendar and puts urgent safety calls
through to you.</p>
""",
        "faq": [
            ("How do electricians find new customers?",
             "Through a complete Google Business Profile, steady reviews, website pages for specific jobs like EV chargers and panel upgrades, referral partners such as contractors and property managers, and by answering every call quickly."),
            ("Are shared lead services worth it for electricians?",
             "They can bring volume, but the same homeowner is often sold to several contractors, so only the fastest responder wins. Many small shops do better investing in their own Google profile, website and reviews."),
            ("What services should an electrician list on their website?",
             "List the jobs people search for: EV charger installation, panel upgrades, generator hookups, lighting, ceiling fans, outlet and switch repairs, rewiring and inspections, each with its own page and a typical price range."),
            ("Can {brand} answer calls for an electrical contractor?",
             "Yes. It answers calls and website chats from your own services and prices, books estimates, takes the details you choose, and puts urgent safety calls through to your phone."),
        ],
    },
    "electrical-emergency-calls": {
        "date": NEW2, "topic": "trades",
        "seo_title": "Electrical emergency calls: what to tell customers",
        "title": "Electrical emergency calls: what to tell a customer before you get there",
        "description": "How electricians should handle emergency calls: which situations need 911 or the utility first, safe advice to give on the phone, and how to prioritize what comes next.",
        "related": ["industry/electricians", "blog/how-electricians-get-more-leads", "blog/ai-receptionist-emergencies-angry-callers",
                    "blog/24-7-emergency-answering-plumbers-hvac-roofers"],
        "body": """
<p class="lead">Electrical problems can be dangerous in a way that most trade calls aren't. Whoever answers your phone needs to
know which calls are for the fire department or the utility first, what safe advice to give, and what can wait until morning.</p>
<h2>Calls where you're not the first call</h2>
<ul><li><strong>Fire, smoke or flames</strong> from an outlet, panel or appliance: get out and call 911.</li>
<li><strong>Someone has had an electric shock</strong> and is hurt: call 911. Don't touch them if they may still be in contact with
the source.</li>
<li><strong>A downed power line</strong>: stay well away (at least 35 feet is common advice), keep others away, and call 911 and
the utility.</li>
<li><strong>Power out across the street or neighborhood</strong>: it's usually the utility's problem. Check their outage map.</li></ul>
<p>Say these the same way on every call. Afterward, the customer may well need you, and they'll remember who kept them safe.</p>
<h2>Urgent: get someone out today</h2>
<ul><li>A burning smell from outlets, switches or the panel, with no visible fire.</li>
<li>Outlets or switches that are hot, buzzing, sparking or discolored.</li>
<li>Water near the panel or wiring, such as a leak or flooding.</li>
<li>A breaker that trips again straight after resetting.</li>
<li>Partial power loss in the house when neighbors have power.</li></ul>
<h2>Safe advice to give on the phone</h2>
<ul><li>Don't touch anything wet near electrics. Don't stand in water to reach the panel.</li>
<li>If it's safe to reach the panel and they know how, switch off the affected circuit, or the main breaker if told to.</li>
<li>Unplug appliances on the affected circuit if it's safe.</li>
<li>Don't reset a breaker that keeps tripping.</li>
<li>Don't use extension cords to run around the problem.</li></ul>
<p>Keep the advice to steps you're comfortable with any customer following, and agree on them with your team before anyone gives
them.</p>
<h2>Can wait until the next working day</h2>
<ul><li>One outlet or light not working, with no heat, smell or sparks.</li>
<li>Flickering in a single fixture.</li><li>Quotes for EV chargers, panel upgrades, lighting and remodels.</li></ul>
<h2>Details to take on every urgent call</h2>
<p>Address, callback number, what they see, hear or smell, whether power is off to part or all of the house, whether water is
involved, the age of the home if known, and whether anyone is vulnerable or relies on medical equipment that needs power.</p>
<h2>Answering safety calls at night</h2>
<p>{brand} answers every call and chat at any hour. You list what counts as urgent and the safety advice to give; it tells callers
when to call 911 or the utility first, gives your approved steps, takes the details and puts urgent calls through to your on-call
phone. Quotes and routine repairs are booked for working hours.</p>
""",
        "faq": [
            ("What counts as an electrical emergency?",
             "Fire or smoke, an electric shock injury and downed power lines need 911 and the utility first. A burning smell, hot or sparking outlets, water near wiring and a breaker that trips again immediately need an electrician the same day."),
            ("What should I do if my breaker keeps tripping?",
             "Unplug appliances on that circuit and reset it once. If it trips again straight away, leave it off and call an electrician. Don't keep resetting it or run extension cords from other circuits."),
            ("Should I call an electrician or the power company?",
             "If the power is out for your neighbors too, or a line is down, call the utility. If only your home or part of it is affected, or the problem is inside the house, call an electrician."),
            ("Can {brand} handle electrical emergency calls?",
             "It recognizes the situations you list as urgent, tells callers when to call 911 or the utility, gives the safety advice you approve, takes the details and puts the call through to your on-call phone."),
        ],
    },
    "ev-charger-installation-questions": {
        "date": NEW2, "topic": "trades",
        "seo_title": "EV charger installation: questions customers ask",
        "title": "EV charger installation: the questions customers ask electricians, answered",
        "description": "The questions homeowners ask before an EV charger installation, from panel capacity and permits to cost and charging speed, and how electricians can answer them quickly.",
        "related": ["industry/electricians", "blog/how-electricians-get-more-leads", "blog/electrical-emergency-calls",
                    "blog/does-my-website-need-a-chatbot"],
        "body": """
<p class="lead">EV charger installations are some of the most searched-for electrical jobs, and the customers ask the same
questions every time. Answer them well on your website and the phone, and you'll win the job before a competitor calls back.</p>
<h2>The questions, and how to answer them</h2>
<h3>"Do I need a Level 2 charger?"</h3>
<p>Level 1 plugs into a standard 120-volt outlet and adds only a few miles of range per hour. Level 2 uses a 240-volt circuit and
can recharge most cars overnight. Most owners who drive daily want Level 2.</p>
<h3>"Can my panel handle it?"</h3>
<p>The honest answer is "probably, but we need to check". A Level 2 charger usually needs a dedicated circuit, commonly 40 to 60
amps. Older homes with 100-amp panels may need a load calculation, a load management device or a panel upgrade. Ask for a photo of
the panel label: it often answers the question before a visit.</p>
<h3>"How much does it cost?"</h3>
<p>Give a range for a straightforward install (panel near the garage, enough capacity) and explain what pushes it up: distance from
the panel, running wire through finished walls, trenching to a driveway, or a panel upgrade. Say whether the charger itself is
included.</p>
<h3>"Do I need a permit?"</h3>
<p>In most places, yes, and the electrician usually pulls it. Say that you handle the permit and inspection; it reassures customers
that the job is done properly.</p>
<h3>"Which charger should I buy?"</h3>
<p>Recommend a few you're happy to install and warranty, and explain that the car's onboard charger limits charging speed, so a bigger
charger doesn't always mean faster charging.</p>
<h3>"Are there rebates?"</h3>
<p>Some utilities and states offer rebates or special EV rates. They change often, so point customers to their utility's website
rather than promising a figure.</p>
<h3>"How long does installation take?"</h3>
<p>A simple install is often done in a few hours. Panel upgrades and long runs take longer, and permits and inspections add days.</p>
<h2>Take the right details on the first call</h2>
<ul><li>Address and ZIP code.</li><li>Panel size (from the label), age of the home, and where the panel is.</li>
<li>Where they want the charger: garage, driveway, carport.</li><li>Rough distance from the panel.</li>
<li>Car make and model, and whether they've bought a charger.</li><li>Photos of the panel and the spot, if they can send them.</li></ul>
<h2>Answer these at 10pm too</h2>
<p>New EV owners research in the evening. {brand} answers these questions on your website chat and phone from your own wording and
price ranges, asks your qualifying questions (panel size, distance, charger bought) and books an estimate into your calendar. It
asks customers to email or bring photos rather than collecting them in the chat.</p>
""",
        "faq": [
            ("How much does it cost to install an EV charger at home?",
             "It depends on the distance from the panel, how the wire is run, whether the panel has capacity and whether a permit and charger are included. Electricians usually give a range for a straightforward install and confirm after seeing the panel."),
            ("Do I need a panel upgrade for an EV charger?",
             "Not always. Many homes have enough capacity. Older homes with 100-amp panels may need a load calculation, a load management device or an upgrade. An electrician can often tell from a photo of the panel label."),
            ("Do I need a permit to install an EV charger?",
             "In most areas, yes. A licensed electrician usually pulls the permit and arranges the inspection."),
            ("Can {brand} answer EV charger questions for my electrical business?",
             "Yes. It answers from your own wording and price ranges, asks the qualifying questions you choose, such as panel size and charger location, and books estimates into your calendar."),
        ],
    },

    # ---------- for dental practices and salons ----------
    "dental-new-patient-phone-calls": {
        "date": NEW2, "topic": "appointments",
        "seo_title": "Turn new-patient calls into booked appointments",
        "title": "How dental practices turn new-patient phone calls into booked appointments",
        "description": "The questions new dental patients ask on the phone (insurance, cost, first visit, payment plans) and how the front desk can answer them and book the appointment.",
        "related": ["industry/dentists", "blog/dental-practice-missed-calls", "blog/dental-after-hours-calls",
                    "blog/ai-receptionist-dental-hipaa"],
        "body": """
<p class="lead">A new patient's first phone call is usually shopping. They're calling two or three practices and booking with the
one that answers, sounds welcoming and gives clear answers. Here's how to be that practice.</p>
<h2>The questions new patients ask most</h2>
<h3>"Do you take my insurance?"</h3>
<p>Have a clear list of the plans you're in network with, and a simple answer for everything else: "We're out of network with that
plan, but we'll file the claim for you and most patients get part of the cost back." Put the list on your website too.</p>
<h3>"How much is a cleaning without insurance?"</h3>
<p>Give the price of a new-patient exam, X-rays and cleaning as a package if you can. Mention any membership plan for uninsured
patients; it's often what wins the booking.</p>
<h3>"Are you taking new patients?"</h3>
<p>If yes, say so with enthusiasm and offer a time. If there's a wait, say how long.</p>
<h3>"How soon can I get in?"</h3>
<p>Offer two specific times rather than asking when suits them. People book when they're given a choice.</p>
<h3>"What happens at the first visit?"</h3>
<p>Explain briefly: forms, X-rays, an exam and usually a cleaning, how long it takes and what to bring.</p>
<h3>"Do you offer payment plans or financing?"</h3>
<p>Say what you offer and for which treatments.</p>
<h2>A short script for the front desk</h2>
<ol><li>"Thanks for calling Oakfield Dental, this is Maria. How can I help?"</li>
<li>Answer the question they asked, clearly and briefly.</li>
<li>"We'd love to see you. I have Tuesday at 9 or Thursday at 3. Which works better?"</li>
<li>Take the name, phone number, email and insurance carrier.</li>
<li>"You'll get a confirmation and new-patient forms by email."</li></ol>
<h2>Where new-patient calls get lost</h2>
<ul><li>Calls during the morning check-in rush and at lunchtime.</li>
<li>Evening and weekend browsers who never call at all.</li>
<li>Voicemails returned the next day, after they've booked elsewhere.</li></ul>
<h2>Covering the gaps</h2>
<p>{brand} answers the practical new-patient questions on your website and calls your team can't reach: insurance accepted, fees
from your price list, new-patient availability, first-visit information, location and parking. It takes booking requests for your
team to confirm, or books into free slots in your calendar. It doesn't give clinical advice and isn't HIPAA compliant: read
<a href="/blog/ai-receptionist-dental-hipaa">what that means for a dental practice</a> before using it in the US.</p>
""",
        "faq": [
            ("What do new dental patients ask on the phone?",
             "Mostly whether you take their insurance, what an exam and cleaning costs without insurance, whether you're taking new patients, how soon they can get in, what happens at the first visit and whether you offer payment plans."),
            ("How can a dental office book more new patients?",
             "Answer every call, give clear answers about insurance and cost, offer two specific appointment times, put the same answers on your website, and cover evenings and busy times when calls would otherwise go to voicemail."),
            ("Should dental offices list prices on their website?",
             "Listing the price of a new-patient exam and cleaning, and any membership plan for uninsured patients, answers the most common question and makes shoppers more likely to book."),
            ("Can {brand} answer new-patient calls for a dental practice?",
             "It can answer practical questions such as insurance accepted, fees, availability and first-visit information, and take booking requests. It doesn't give clinical advice and isn't HIPAA compliant, so it shouldn't collect patients' health information."),
        ],
    },
    "dental-after-hours-calls": {
        "date": NEW2, "topic": "appointments",
        "seo_title": "Dental after-hours calls: a plan for practices",
        "title": "Dental after-hours calls: what patients should hear when the practice is closed",
        "description": "How dental practices handle after-hours calls: what to put in the message, which situations need the ER, how on-call works and how to catch next-day bookings.",
        "related": ["industry/dentists", "blog/dental-new-patient-phone-calls", "blog/ai-receptionist-dental-hipaa",
                    "blog/after-hours-answering-options"],
        "body": """
<p class="lead">Patients call a dental practice after hours for two reasons: something hurts, or they finally have time to book.
Your after-hours setup should look after the first group safely and not lose the second.</p>
<h2>Decide your after-hours policy first</h2>
<ul><li>Does a dentist take emergency calls, and until what time?</li>
<li>Do existing patients get a different route from new ones?</li>
<li>What's the fee for an emergency visit outside normal hours?</li>
<li>When will routine messages be returned? ("By 10am the next working day" is a promise patients can plan around.)</li></ul>
<p>Write it down. Whoever, or whatever, answers your phone after hours needs exactly the same rules.</p>
<h2>What the message should say</h2>
<ol><li>The practice is closed, and when it reopens.</li>
<li><strong>When to go to the emergency room or call 911</strong>: for example, facial swelling that affects breathing or swallowing,
uncontrolled bleeding, or an injury to the face or jaw.</li>
<li>How to reach the on-call dentist, if you have one, and for which problems.</li>
<li>How to request an appointment or leave a message for the morning.</li></ol>
<p>Agree on the wording with your dentists. It should come from the practice's own clinical judgment, not a template from the
internet.</p>
<h2>Common after-hours situations</h2>
<table class="cmp"><thead><tr><th>Situation</th><th>Usual route (as your dentists decide)</th></tr></thead><tbody>
<tr><td>Swelling affecting breathing or swallowing, uncontrolled bleeding, jaw injury</td><td>Emergency room or 911</td></tr>
<tr><td>Knocked-out adult tooth</td><td>On-call dentist straight away; time matters</td></tr>
<tr><td>Severe toothache, swelling, broken tooth with pain</td><td>On-call dentist or first appointment next day</td></tr>
<tr><td>Lost filling or crown, no pain</td><td>Next available appointment</td></tr>
<tr><td>Routine booking, cleaning, cosmetic questions</td><td>Booking request for the morning</td></tr></tbody></table>
<h2>Don't lose the evening bookings</h2>
<p>Many after-hours calls aren't emergencies at all. They're people who couldn't call during their own working day. If all they
hear is a recorded message, many won't call back. Give them a way to request an appointment there and then: online booking, a
website chat or an answering service that takes the request.</p>
<h2>Where {brand} fits, and where it doesn't</h2>
<p>{brand} can answer the practical after-hours questions on your website and phone (hours, location, insurance accepted, fees,
new-patient availability) and take booking requests for your team in the morning. It passes urgent situations you list to your
on-call phone and repeats your approved guidance on when to call 911. It doesn't give clinical advice or triage symptoms, and
it isn't HIPAA compliant, so it shouldn't collect details of a patient's condition. See
<a href="/blog/ai-receptionist-dental-hipaa">AI receptionists and HIPAA</a>.</p>
""",
        "faq": [
            ("What should a dental office after-hours message say?",
             "That the practice is closed and when it reopens, when to go to the emergency room or call 911, how to reach the on-call dentist and for which problems, and how to request an appointment or leave a message for the morning."),
            ("Is a toothache a dental emergency?",
             "A severe toothache with swelling needs attention soon, and swelling that affects breathing or swallowing needs the emergency room. Your practice's own dentists should set the rules your after-hours message gives."),
            ("How do dental practices handle after-hours calls?",
             "Usually with an on-call dentist for urgent problems, clear guidance on when to go to the ER, and a way to leave a message or request an appointment, returned at a set time the next working day."),
            ("Can {brand} answer a dental practice's phone after hours?",
             "It can answer practical questions, take booking requests and pass urgent calls to your on-call phone using your approved wording. It doesn't give clinical advice and isn't HIPAA compliant, so it shouldn't collect health details."),
        ],
    },
    "ai-receptionist-dental-hipaa": {
        "date": NEW2, "topic": "appointments",
        "seo_title": "Can a dental practice use an AI receptionist? HIPAA",
        "title": "Can a dental practice use an AI receptionist? HIPAA, BAAs and what's safe",
        "description": "What US dental and medical practices need to know about AI receptionists and HIPAA: when a vendor needs a BAA, what counts as health information, and safe ways to use one.",
        "related": ["industry/dentists", "blog/dental-new-patient-phone-calls", "blog/dental-after-hours-calls",
                    "blog/uk-ai-call-recording-gdpr-small-business"],
        "body": """
<p class="lead">AI receptionists can take a lot of pressure off a dental front desk. But in the US, anything that touches patient
health information brings HIPAA into play. Here's a plain-English guide to the question, including where {brand} stands. It isn't
legal advice: talk to your compliance adviser before you decide.</p>
<h2>The short version</h2>
<ul><li>HIPAA protects patients' <strong>protected health information (PHI)</strong>: health information that can be linked to a
person, held by a practice (a "covered entity") or by a vendor working for it.</li>
<li>A vendor that creates, receives, stores or sends PHI for your practice is a <strong>business associate</strong>, and you need
a <strong>business associate agreement (BAA)</strong> with it.</li>
<li>{brand} isn't HIPAA compliant and doesn't sign BAAs. So in the US it should only be used in ways that don't involve PHI.</li></ul>
<h2>What counts as PHI on a phone call?</h2>
<p>Clearly PHI: symptoms, diagnoses, treatment details, medical history, medications, insurance member IDs, and anything that ties a
named person to their care. "This is John Smith, my crown came off and I'm on blood thinners" is PHI.</p>
<p>Grey areas exist. Even a name and phone number tied to an appointment at a dental practice can be PHI in some situations. This
is exactly the question to ask your compliance adviser before an AI tool takes booking requests.</p>
<h2>Safer ways to use an AI receptionist without a BAA</h2>
<ul><li><strong>General questions</strong> that need no personal details: opening hours, location and parking, whether you're
taking new patients, which insurance plans you accept, typical fees, what happens at a first visit, payment options.</li>
<li><strong>Pointing people to the right place</strong>: your online booking system or patient portal (which should have its own
BAA), or your phone line during office hours.</li>
<li><strong>Clear instructions</strong> in the assistant's answers not to ask about symptoms or treatment, and to pass anything
clinical to your team.</li></ul>
<h2>If you need the AI to handle patient details</h2>
<p>Then you need a vendor that signs a BAA and can show how it protects PHI: encryption, access controls, audit logs, data
retention and breach procedures. Ask for the BAA before the demo, not after.</p>
<h2>Outside the US</h2>
<p>In the UK, patient data is special category data under UK GDPR, with its own rules. Practices there should check their lawful
basis and data processing agreements. Our <a href="/blog/uk-ai-call-recording-gdpr-small-business">UK call recording and GDPR
guide</a> covers the basics for small businesses.</p>
<h2>Where {brand} stands, plainly</h2>
<p>{brand} doesn't give clinical advice, isn't HIPAA compliant and doesn't sign BAAs. Conversations are only seen by your team, the
AI runs on our own servers rather than outside AI companies, and data is encrypted in transit. Many practices use it for the
practical questions that make up most calls. If you need patient details handled, choose a vendor with a BAA.</p>
""",
        "faq": [
            ("Is an AI receptionist HIPAA compliant?",
             "Some are and some aren't. A vendor that handles protected health information for a US practice must sign a business associate agreement. Ask for the BAA before you sign up. {brand} isn't HIPAA compliant and doesn't sign BAAs."),
            ("Does a dental office need a BAA with an AI answering service?",
             "Yes, if the service creates, receives, stores or sends protected health information for the practice. If it only answers general questions without patient details, discuss with your compliance adviser whether one is needed."),
            ("What can a dental practice use {brand} for?",
             "General questions that don't involve patient health information: hours, location, parking, insurance plans accepted, typical fees, new-patient availability and first-visit information. Anything clinical is passed to your team."),
            ("Is a patient's name and phone number PHI?",
             "It can be, when it's linked to their care at a healthcare provider. Whether booking requests count depends on the details, so ask your compliance adviser before using any tool without a BAA for them."),
        ],
    },
    "salon-questions-before-booking": {
        "date": NEW2, "topic": "appointments",
        "seo_title": "Questions salon clients ask before booking",
        "title": "The questions salon clients ask before booking (and the answers that win the booking)",
        "description": "The questions clients ask hair, nail and beauty salons before booking, from price and duration to patch tests and deposits, and how to answer them fast.",
        "related": ["industry/salons", "blog/salon-late-night-bookings-no-shows", "blog/salon-answer-phone-while-with-client",
                    "blog/does-my-website-need-a-chatbot"],
        "body": """
<p class="lead">Before a new client books, they want to know four things: what it costs, how long it takes, whether you can do what
they want, and when they can come in. Answer quickly and clearly and they book. Make them wait and they book the salon down the road.</p>
<h2>Price questions</h2>
<h3>"How much is a balayage / full set / cut and color?"</h3>
<p>Give a "from" price and what moves it: hair length and thickness, the stylist's level, extra services like toner or a treatment.
<em>"Balayage starts at $180 with a junior stylist and $240 with a senior stylist; longer or thicker hair can take it higher. We'll
confirm at your consultation."</em></p>
<h3>"Why is there a price range?"</h3>
<p>Explain plainly: longer hair takes more product and time. Clients accept ranges when you say why.</p>
<h2>Time and availability</h2>
<h3>"How long will it take?"</h3>
<p>Give a realistic time, including processing. Clients who've booked their lunch break for a three-hour service won't be back.</p>
<h3>"Do you have anything on Saturday?"</h3>
<p>Offer specific times, and offer a waiting list if you're full.</p>
<h2>Will you be able to do it?</h2>
<ul><li><strong>"Can you go from black to blonde in one session?"</strong> Be honest that it may take several, and suggest a
consultation.</li>
<li><strong>"Do you work with curly / textured hair?"</strong> Say which stylists specialize.</li>
<li><strong>"Can I bring a photo?"</strong> Always yes.</li></ul>
<h2>Policies</h2>
<ul><li><strong>Patch tests:</strong> many salons ask new color clients for a patch test at least 48 hours before, following the
color manufacturer's instructions. Say so when they book, not on the day.</li>
<li><strong>Deposits:</strong> say how much, for which services, and when it's refunded.</li>
<li><strong>Cancellations:</strong> your notice period and what happens if they miss it.</li>
<li><strong>Running late:</strong> how late is too late.</li></ul>
<h2>Practical</h2>
<p>Parking, payment methods, whether kids are welcome, accessibility, and gift cards. Small questions, but unanswered ones are
reasons to book elsewhere.</p>
<h2>Put the answers everywhere</h2>
<p>Your website, your Instagram highlights, your Google Business Profile and your booking page should all carry the same answers.
And have someone, or something, answering questions while you're with a client.</p>
<h2>Where {brand} fits</h2>
<p>{brand} answers these questions in your website chat and on the phone at any hour, from your own price list and policies, and
books into free slots in your Google Calendar or takes the request for you to confirm. It doesn't take deposits, so keep those in
your booking system.</p>
""",
        "faq": [
            ("What do salon clients ask before booking?",
             "Mostly price, how long the service takes, whether the salon can achieve the look they want, availability, patch test and deposit policies, cancellation rules, parking and payment methods."),
            ("Should salons show prices on their website?",
             "Yes. 'From' prices with a short explanation of what changes them answer the most common question and help clients book without calling."),
            ("Do I need a patch test before hair color?",
             "Many salons ask new color clients for a patch test at least 48 hours before, following the color manufacturer's instructions. Salons should explain their policy when the client books."),
            ("Can {brand} take salon bookings?",
             "Yes. It answers questions from your price list and policies and books into free slots in your Google Calendar, or takes the request for you to confirm. It doesn't take deposits."),
        ],
    },
    "salon-answer-phone-while-with-client": {
        "date": NEW2, "topic": "appointments",
        "seo_title": "How salons answer the phone while with a client",
        "title": "How to answer the salon phone when you're with a client",
        "description": "Options for salon owners and stylists who can't answer the phone mid-appointment: front desk, voicemail, online booking, answering services and AI receptionists.",
        "related": ["industry/salons", "blog/salon-questions-before-booking", "blog/salon-late-night-bookings-no-shows",
                    "compare/ai-receptionist-vs-voicemail"],
        "body": """
<p class="lead">Every stylist knows the moment: hands full of foils, phone ringing on the station. Answer it and your client feels
ignored. Leave it and a new client books somewhere else. Here are the options, from free to fully covered.</p>
<h2>Option 1: let it go to voicemail</h2>
<p><strong>Cost:</strong> free. <strong>Problem:</strong> many callers don't leave a message, and those who do often book elsewhere
before you call back between clients. If you use voicemail, keep the greeting short and point to your online booking link.</p>
<h2>Option 2: online booking, everywhere</h2>
<p><strong>Cost:</strong> usually part of your salon software. <strong>Good for:</strong> clients who know exactly what they want.
<strong>Not good for:</strong> questions ("will this work on my hair?"), new clients who aren't sure which service to choose, and
people who prefer to call.</p>
<h2>Option 3: a front desk</h2>
<p><strong>Cost:</strong> a wage. <strong>Good for:</strong> busy salons with several chairs, where a receptionist also checks
clients in, takes payments and sells retail. <strong>Problem:</strong> they still only work set hours, and they're busy at the same
moments you are.</p>
<h2>Option 4: an answering service</h2>
<p><strong>Cost:</strong> usually per minute or per call. <strong>Good for:</strong> taking messages. <strong>Problem:</strong> they
don't know your services, prices or stylists, so most can only say "someone will call you back".</p>
<h2>Option 5: an AI receptionist</h2>
<p><strong>Cost:</strong> a fixed monthly fee. <strong>Good for:</strong> answering questions from your own price list and policies,
booking into free slots, and doing it at 10pm as well as mid-color. <strong>Problem:</strong> some clients prefer a person, so
it should hand over when asked.</p>
<h2>A combination that works for most small salons</h2>
<ol><li>Online booking link in your Instagram bio, Google profile and website.</li>
<li>Prices, durations and policies on your website, so most questions are answered before anyone calls.</li>
<li>Calls you can't answer forwarded to an assistant that answers questions and books, not to voicemail.</li>
<li>Ten minutes at the end of the day to look over new bookings and messages.</li></ol>
<h2>Where {brand} fits</h2>
<p>Forward your missed calls to {brand} and add it to your website. It answers questions about your services, prices, durations
and policies, books into your Google Calendar or takes the request for you to confirm, and hands anyone who wants a person to you.
It says plainly that it's a virtual assistant, and it doesn't take payments or deposits.</p>
""",
        "faq": [
            ("How do hairstylists answer the phone while working?",
             "Most don't. They use online booking, a front desk, voicemail or an answering service, and increasingly an AI receptionist that answers questions and books appointments while they're with a client."),
            ("Is voicemail OK for a salon?",
             "It's free, but many callers don't leave a message and book elsewhere before you call back. Keep the greeting short and point callers to your online booking link."),
            ("Do salons need a receptionist?",
             "Busy salons with several chairs often do, for check-in, payments and retail. Smaller salons usually manage with online booking plus a way to answer calls they miss."),
            ("Can {brand} answer my salon's phone?",
             "On the Business plan, yes. Forward the calls you can't take and it answers questions from your price list and policies, books appointments and hands anyone who asks for a person to you."),
        ],
    },
    "hail-damage-roof-calls": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Hail damage calls: a guide for roofing companies",
        "title": "After a hailstorm: how roofing companies should handle the flood of hail damage calls",
        "description": "What homeowners ask after a hailstorm, what to say on the phone, how to book inspections fairly when everyone calls at once, and how to stay clear of storm-chaser habits.",
        "related": ["blog/storm-season-playbook-roofers", "blog/roofing-insurance-claim-conversations",
                    "blog/local-roofers-vs-storm-chasers", "blog/qualify-roofing-leads-on-the-phone"],
        "body": """
<p class="lead">A hailstorm can bring weeks of roofing work into a single afternoon, and most of it arrives by phone in the next
48 hours. The roofers who come out best are the ones who answer every call, book inspections in a sensible order and treat
homeowners honestly while storm chasers knock on doors.</p>
<h2>What homeowners ask after hail</h2>
<h3>"Do I even have damage?"</h3>
<p>Most homeowners can't see hail damage from the ground. Say so honestly: dented gutters, downspouts, vents or a car in the
driveway are hints, but only an inspection on the roof tells them. Tell them not to climb up themselves.</p>
<h3>"Will my insurance cover it?"</h3>
<p>You can't promise that, and shouldn't. What you can say: many homeowners' policies cover hail damage, the policy and the adjuster
decide, and many policies have a time limit for reporting storm damage, so it's worth checking their policy soon.</p>
<h3>"Do I call you or my insurance company first?"</h3>
<p>Many roofers suggest an inspection first, so the homeowner knows whether there's damage worth claiming. Explain your approach,
and that the decision to claim is theirs.</p>
<h3>"How soon can you come?"</h3>
<p>Give a real date. "Within the week" is fine if you mean it; "as soon as possible" isn't an answer.</p>
<h3>"Someone knocked on my door and offered a free roof. Is that real?"</h3>
<p>Never promise a free roof, and never offer to cover a deductible: in many states that's illegal. Explain what a legitimate
process looks like. See <a href="/blog/local-roofers-vs-storm-chasers">local roofers vs storm chasers</a>.</p>
<h2>What to take on every hail call</h2>
<ul><li>Name, phone number and full address (to group inspections by neighborhood).</li>
<li>Active leak right now: yes or no. Leaks jump the queue.</li>
<li>Roof type and rough age.</li><li>Visible damage: gutters, siding, windows, skylights.</li>
<li>Whether they've opened a claim, and the adjuster date if booked.</li>
<li>How they heard about you.</li></ul>
<h2>Book inspections in a sensible order</h2>
<ol><li><strong>Active leaks first</strong>: tarp now, inspect properly later.</li>
<li><strong>Adjuster dates</strong>: inspect before the adjuster visits if the homeowner wants you there.</li>
<li><strong>By neighborhood</strong>: cluster the rest by ZIP code so a crew inspects a street, not a county.</li>
<li><strong>Everyone else</strong>, with an honest date.</li></ol>
<h2>Keep everyone informed</h2>
<p>After a big storm, silence is what loses jobs. Confirm every booking, say when you'll arrive, and tell people on the waiting
list where they stand. A homeowner who hears nothing for four days signs with whoever knocks next.</p>
<h2>Answering every call on storm day</h2>
<p>You can't take 80 calls in an afternoon. {brand} can answer them side by side, around the clock: it tells homeowners how your
inspections work and how soon you can come, asks your hail questions (leak now, roof age, claim, adjuster date), books inspections
into free calendar slots or takes the details for your team, and puts active leaks straight through to your phone. It never
promises insurance outcomes or free roofs, because you only approve answers that don't.</p>
""",
        "faq": [
            ("How do I know if my roof has hail damage?",
             "Dented gutters, downspouts, vents or cars are signs that hail was big enough to matter, but most roof damage can only be seen up close. A roofing inspection tells you for sure. Don't climb onto the roof yourself."),
            ("Should I call my roofer or my insurance company first after hail?",
             "Many roofers suggest an inspection first so you know whether there's damage worth claiming. The decision to claim is yours, and many policies have a time limit for reporting storm damage, so check your policy soon."),
            ("Can a roofer pay my insurance deductible?",
             "Be wary of any roofer who offers to. In many states, waiving or covering a homeowner's deductible is illegal, and it's a common storm-chaser tactic."),
            ("How do roofing companies handle so many calls after a hailstorm?",
             "The best ones answer every call, take the same details each time, put active leaks first, book inspections by neighborhood and keep everyone informed. Many use an answering service or an AI receptionist like {brand} so no call goes to voicemail."),
        ],
    },
    "google-local-services-ads-roofers": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Google Local Services Ads for roofers: what works",
        "title": "Google Local Services Ads for roofers: are they worth it, and how to win more of the leads",
        "description": "How Google Local Services Ads work for roofing companies: cost per lead, the Google Guaranteed badge, disputing bad leads, ranking higher and answering every lead you pay for.",
        "related": ["blog/google-local-services-ads-calls", "blog/how-roofers-get-more-leads",
                    "blog/google-business-profile-for-roofers", "blog/shared-roofing-leads-worth-it"],
        "body": """
<p class="lead">Local Services Ads sit at the very top of Google when a homeowner searches "roofer near me", above the normal ads
and the map. For many roofing companies they're the best paid lead source there is, as long as you answer the leads you pay for.</p>
<h2>How they work for roofers</h2>
<ul><li>You pass Google's screening for roofing (background checks, license and insurance checks where required) and get a badge
such as Google Guaranteed.</li>
<li>You choose the job types (repair, replacement, inspection, gutters) and the areas you serve, and set a weekly budget.</li>
<li>Homeowners call or message you from the ad. You pay per lead, not per click, and the price per lead varies by market and job
type.</li>
<li>Leads that clearly don't fit, such as a job type you don't offer or an address outside your area, can often be disputed for a
credit. Check Google's current rules.</li></ul>
<h2>Are they worth it for a roofer?</h2>
<p>Do the simple math for your own business. If a roof replacement brings in thousands in profit and you close even a modest share
of the leads, the cost per lead is usually easy to cover. They're less attractive if most leads are small repairs in a market
with a high cost per lead, or if you can't answer quickly. Unlike <a href="/blog/shared-roofing-leads-worth-it">shared lead
services</a>, each lead comes to you alone, from a homeowner who chose you.</p>
<h2>How to show up more often</h2>
<p>Google says ranking depends on things like distance to the customer, your reviews, your business hours, your responsiveness to
inquiries and whether there are serious complaints about you. For roofers, that means:</p>
<ol><li><strong>Reviews, steadily.</strong> Ask every customer the same day the job is done. Reviews you collect through Local Services
Ads count there too. See <a href="/blog/get-more-roofing-reviews">how to get more roofing reviews</a>.</li>
<li><strong>Answer fast.</strong> Pick up calls on the first rings and reply to messages within minutes.</li>
<li><strong>Honest hours.</strong> List the hours someone really answers. If an AI receptionist covers nights and weekends,
those hours are real.</li>
<li><strong>The right job types</strong>, so you're not paying for leads you'll turn down.</li></ol>
<h2>Handle every lead the same way</h2>
<p>Take the address, the problem, whether water is coming in now, the roof type and age, any insurance claim and the timeline: the
same questions as in our <a href="/blog/qualify-roofing-leads-on-the-phone">guide to qualifying roofing leads</a>. Mark each lead
booked or not booked in the Local Services dashboard, and work out your real cost per signed job every month.</p>
<h2>The leak in most roofers' Local Services budget</h2>
<p>Missed calls. You pay to reach a homeowner who's looking for a roofer right now, and if you're on a roof when they call, they
tap the next ad. Forward the calls you can't answer to {brand}: it picks up on the first ring at any hour, answers from your prices
and service area, books the inspection or takes the details, and puts leaks through to you. It doesn't reply to messages inside the
Local Services inbox, so keep an eye on those yourself.</p>
""",
        "faq": [
            ("Are Google Local Services Ads worth it for roofing companies?",
             "For many roofers, yes: leads come from homeowners who chose you, you pay per lead rather than per click, and a roof replacement covers a lot of lead cost. They work best when you answer every lead quickly and choose your job types carefully."),
            ("How much do Local Services Ads cost for roofers?",
             "You pay per lead, and the price varies by market and job type. Set a weekly budget, track how many leads become signed jobs, and work out your real cost per job each month."),
            ("How do I rank higher in Google Local Services Ads as a roofer?",
             "Google says it considers your distance to the customer, reviews, business hours, responsiveness and any serious complaints. Collect reviews steadily, answer calls and messages fast, list honest hours and choose the right job types."),
            ("Can I get a refund for a bad Local Services lead?",
             "Often you can dispute leads that don't fit, such as job types you don't offer, addresses outside your area or spam, for a credit. Google's help center lists the current rules."),
            ("Can {brand} answer my Google Local Services calls?",
             "Yes. Forward the calls to {brand} and it answers every one at any hour, books inspections or takes the details, and puts urgent leaks through to you. Message leads in the Local Services inbox still need your reply."),
        ],
    },
    "roofing-answering-service-vs-ai-receptionist": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Roofing answering service vs AI receptionist",
        "title": "24/7 roofing answering service vs AI receptionist: which books more roof inspections?",
        "description": "Compare voicemail, a traditional live roofing call center and an AI receptionist built for roofers on price ranges, active leak forwarding, inspection booking and spam filtering.",
        "related": ["industry/roofers", "compare/ai-receptionist-vs-answering-service", "blog/ai-receptionist-for-small-roofing-company", "compare/ai-receptionist-vs-virtual-receptionist"],
        "body": """
<p class="lead">When a homeowner calls about a leak or a full roof replacement, you're usually either up a ladder, driving between
estimates or meeting an adjuster. Most contractors eventually try voicemail, a live answering call center or an AI receptionist
such as {brand}.</p>
<h2>Side-by-side comparison for roofing contractors</h2>
<table class="cmp">
<thead><tr><th>What happens on the call</th><th>Voicemail</th><th>Traditional call center</th><th>{brand} (AI for roofers)</th></tr></thead>
<tbody>
<tr><td><strong>Pick-up speed</strong></td><td>4–6 rings, then beep</td><td>Hold time during storms</td><td>First ring, multiple calls at once</td></tr>
<tr><td><strong>Roofing price questions</strong></td><td>None</td><td>"Someone will call you back"</td><td>Quotes from your approved roofing price book</td></tr>
<tr><td><strong>Service-area ZIP check</strong></td><td>No</td><td>Often takes out-of-area messages</td><td>Checks your towns, ZIP codes or radius live</td></tr>
<tr><td><strong>Roof inspection booking</strong></td><td>No</td><td>Usually takes a callback note</td><td>Books open slots into Google Calendar</td></tr>
<tr><td><strong>Midnight ceiling leak</strong></td><td>Waits until morning</td><td>Reads a flat script, takes a ticket</td><td>Gives safety advice and forwards to on-call with whisper</td></tr>
<tr><td><strong>Cold callers &amp; SEO spam</strong></td><td>Fills your inbox</td><td>You still pay per-minute</td><td>Taken as a message, not put through to you</td></tr>
<tr><td><strong>Monthly cost</strong></td><td>"Free" (costs lost jobs)</td><td>Base fee plus per-minute overages</td><td>Fixed plan ({price_from}, {intro}% off first month)</td></tr>
</tbody>
</table>
<h2>Where call centers lose roofing jobs</h2>
<p>An operator reading 40 unrelated scripts doesn't know the difference between ridge-cap damage, soffit rot or TPO ponding water.
Homeowners asking "roughly how much do gutter repairs cost?" or "do you inspect hail damage in 80211?" hate hearing "I'll pass a
note to the office." They hang up and ring the next roofer on Google.</p>
<h2>How a roofing-specific AI receptionist works instead</h2>
<p>{brand} starts from your own website, roofing price ranges, service-area list and up to 10 intake questions you choose
(active leak, roof age, stories, shingle/metal/flat, insurance claim). When it isn't sure—say a homeowner asks for an unusual roof
coating you haven't listed—it tells them honestly and captures a callback request rather than guessing.</p>
""",
        "faq": [
            ("Can an AI receptionist replace a traditional roofing answering service?",
             "Yes for most 1-to-20 van roofing companies. Unlike a generic call center, {brand} quotes your approved roofing ranges, checks ZIP codes, books Google Calendar inspection slots, filters sales spam and forwards active leaks 24/7 for a flat monthly plan ({price_from})."),
            ("Will homeowners still reach a real roofer if they have an active leak?",
             "Yes. You set call-forwarding rules so water coming through ceilings or around wet wiring is marked urgent and rings your on-call mobile with whisper screening (press 1 to connect, 2 to decline back to callback capture)."),
            ("Does it know the difference between residential shingles and commercial flat roofs?",
             "Yes, once you list your services and guide ranges in your roofing price book and intake questions; excluded roof types or areas are turned down politely."),
            ("What if a caller insists on speaking to a person?",
             "With a phone number connected, {brand} forwards to your chosen person during office hours using your rules, or logs a priority callback when you're off the clock."),
            ("Is there a per-minute surprise bill after a hailstorm?",
             "No surprise overage bills: plans follow clear monthly allowances with built-in daily caps and no lock-in contract."),
        ],
    },
    "emergency-roof-tarp-leak-dispatch-workflow": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "After-hours roof leak and tarping dispatch workflow",
        "title": "After-hours roof leak and emergency tarping calls: a dispatch workflow that protects your sleep",
        "description": "How small roofing companies separate true midnight ceiling leaks needing emergency tarping from non-urgent repair calls using triage rules and whisper screening.",
        "related": ["blog/roof-leak-call-script", "blog/24-7-emergency-answering-plumbers-hvac-roofers",
                    "blog/storm-season-playbook-roofers", "industry/roofers"],
        "body": """
<p class="lead">Offering 24/7 emergency roof leak repairs and tarping helps you win high-margin urgent work—until a homeowner rings at
1:30 am because two shingles lifted three weeks ago. The fix isn't turning your phone off; it's using clear triage rules before
your personal phone ever rings.</p>
<h2>Three-tier triage for out-of-hours roofing calls</h2>
<table class="cmp">
<thead><tr><th>Caller situation</th><th>Right response at midnight</th><th>Routing action</th></tr></thead>
<tbody>
<tr><td><strong>Water pouring through ceiling / near light fixtures or breaker box / tree strike</strong></td><td>Advise staying clear of wet wiring, placing a bucket and not climbing on the roof</td><td>Marked urgent, emailed immediately &amp; transferred to on-call phone with whisper</td></tr>
<tr><td><strong>Missing shingles, small damp spot, storm hail, no active drip inside</strong></td><td>Collect address, roof type, photos/damage notes &amp; tarping interest</td><td>Book first-morning inspection slot in Google Calendar; wake nobody</td></tr>
<tr><td><strong>General estimate request, gutter clean, commercial solicitation</strong></td><td>Share approved guide prices or service hours</td><td>Log lead for morning or discard telemarketer</td></tr>
</tbody>
</table>
<h2>Use whisper screening so you never answer blind at 2 am</h2>
<p>When {brand} forwards an urgent roof leak call, call whisper speaks a quick summary before connecting you—so you hear the
caller's issue first. Press <strong>1</strong> to speak to the homeowner live and confirm dispatch/tarping fees, or press
<strong>2</strong> if you're tied up so the assistant steps back in to confirm their number and schedule first-thing callback.</p>
<h2>Set clear emergency tarping boundaries in your Answer Bank</h2>
<ul><li>Add your after-hours emergency callout or temporary tarping range so callers aren't shocked on arrival.</li>
<li>Specify whether you require safe roof pitch / wind-speed limits before putting a ladder up in the dark.</li>
<li>List the exact ZIP codes or mile radius you will travel to after hours.</li></ul>
""",
        "faq": [
            ("How should a roofing company answer a midnight ceiling leak call?",
             "Verify whether water is near light fittings or electrical panels first, advise the homeowner to keep clear and avoid climbing onto the roof in the dark, capture their street address and phone number, and route active leaks to an on-call roofer."),
            ("What is whisper call screening on emergency roof leak transfers?",
             "Before connecting a forwarded emergency call, {brand} plays your on-call roofer a quick spoken summary of who is calling and why. Press 1 to take the call or 2 to send the caller back to the assistant for a recorded callback."),
            ("Does an AI receptionist give DIY roof repair advice to callers?",
             "No. In {brand}, safety guidance is strictly limited to simple precautions you approve—such as placing a bucket, moving valuables and staying clear of wet electrical fixtures."),
            ("What if the on-call roofer sleeps through the forwarded ring?",
             "If nobody picks up within your timeout, {brand} brings the caller back seamlessly, confirms their details and marks the lead urgent by email so it is top of the morning list."),
        ],
    },
    "commercial-vs-residential-roofing-phone-intake": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Commercial vs residential roofing phone intake",
        "title": "Residential vs commercial roofing phone intake: qualifying TPO flat roofs, HOAs and home leaks cleanly",
        "description": "Why residential shingle quotes and commercial flat-roof work orders need different intake questions, price-book entries and routing rules on your roofing phone line.",
        "related": ["blog/commercial-roofing-calls", "blog/qualify-roofing-leads-on-the-phone",
                    "blog/roofing-price-questions", "industry/roofers"],
        "body": """
<p class="lead">Roofing contractors who serve both homeowners and commercial buildings often lose profitable flat-roof work because
their phone intake asks a facility manager the wrong questions—or gives residential per-square pricing when the caller actually
needs a TPO membrane repair with a work order.</p>
<h2>Residential vs commercial roofing phone intake checklist</h2>
<table class="cmp">
<thead><tr><th>Intake step</th><th>Residential homeowner</th><th>Commercial / HOA / Property manager</th></tr></thead>
<tbody>
<tr><td><strong>Primary roofing systems</strong></td><td>Asphalt shingles, standing seam metal, clay/concrete tile, cedar, gutters</td><td>TPO, EPDM, PVC, modified bitumen, BUR, metal warehouse panels, parapet flashing</td></tr>
<tr><td><strong>Qualifying questions</strong></td><td>Active leak? Stories (1 vs 2+)? Roof age? Insurance claim or retail quote?</td><td>Building/unit address? Occupied interior leak? Roof hatch/ladder access? Work order/PO #? NTE limit?</td></tr>
<tr><td><strong>Pricing expectations</strong></td><td>Guide range for repair / gutter / full roof by size after inspection</td><td>Inspection fee, T&amp;M diagnostic rate or work-order NTE cap; COI readiness</td></tr>
<tr><td><strong>Best next step</strong></td><td>Book inspection slot in Google Calendar</td><td>Flag commercial account &amp; route urgent leaks to commercial project lead</td></tr>
</tbody>
</table>
<h2>Setting up both cleanly inside {brand}</h2>
<ol><li><strong>Separate price-book entries:</strong> List homeowner guide ranges alongside commercial service-call or diagnostic rates—or mark commercial re-roofs as "confirmed after site survey".</li>
<li><strong>Use up to 10 custom intake questions:</strong> Capture address/ZIP, roof type (shingle, metal or flat), urgency and optional commercial PO/access notes.</li>
<li><strong>Keep excluded work explicit:</strong> If you don't handle built-up coal-tar pitch or multi-story crane jobs, add that to your profile so out-of-scope callers get an honest answer immediately.</li></ol>
""",
        "faq": [
            ("Can one AI receptionist qualify both residential homeowners and commercial property managers?",
             "Yes. In {brand}, you add both residential and commercial guide ranges to your price book, configure custom intake questions for roof type, urgency and property access, and set call-forwarding rules by urgency and hours."),
            ("What should a roofer ask a commercial facility manager on the first phone call?",
             "Ask for the building address and exact unit/area, whether water is entering an occupied tenant space, roof access details (hatch, ladder or on-site escort), any work order or purchase order (PO) number, and their not-to-exceed (NTE) authorization."),
            ("Can {brand} quote per-square or per-square-foot commercial flat roof prices?",
             "Yes—your price book supports fixed repair ranges as well as per-unit guide rates with clear notes explaining that final written proposals follow a roof inspection."),
            ("Does {brand} push commercial work orders directly into Jobber or ServiceTitan?",
             "Not directly yet. Completed leads, transcripts and intake answers arrive by email and in your dashboard, where you can export leads as CSV files."),
        ],
    },

    # ---------- more for roofing companies (December 2026) ----------
    "roofing-seo-local-search": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Roofing SEO: how to rank in local search",
        "title": "Roofing SEO: how a small roofing company ranks in local search",
        "description": "Local SEO for roofing companies in plain English: Google Business Profile, service and city pages that aren't spam, reviews, citations, and turning visits into calls.",
        "related": ["blog/google-business-profile-for-roofers", "blog/roofing-website-that-gets-calls",
                    "blog/get-more-roofing-reviews", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">When a homeowner searches "roofer near me" or "roof repair Aurora", Google shows the map pack first and the websites
below it. Local SEO is the work of showing up in both. None of it is secret, and most of it is free; it just takes steady effort.</p>
<h2>1. The map pack: your Google Business Profile</h2>
<p>For most roofers, the map pack brings more calls than the website. Google says local ranking depends on relevance, distance and
prominence. You can't move your office, but you can control the rest:</p>
<ul><li>Primary category "Roofing contractor", with secondary categories only for work you really do (gutters, siding).</li>
<li>Every service listed, a service area that matches where you work, and accurate hours.</li>
<li>Real photos of your crews and jobs, added regularly.</li>
<li>Your real business name. Adding keywords ("Best Roofer Denver Roofing") breaks Google's guidelines and can get a profile suspended.</li>
<li>If customers don't visit your office, hide the address and show a service area instead.</li></ul>
<p>Step by step: <a href="/blog/google-business-profile-for-roofers">Google Business Profile for roofers</a>.</p>
<h2>2. Reviews: the strongest signal you control</h2>
<p>A steady flow of recent reviews helps both ranking and the homeowner's decision. Ask every customer, the same day, with a direct
link, and reply to every review. See <a href="/blog/get-more-roofing-reviews">how to get more roofing reviews</a>.</p>
<h2>3. Service pages: one page per job</h2>
<p>Homeowners search for the job, not the company: roof repair, roof replacement, storm damage, gutter installation, flat roofs,
metal roofs. Give each its own page with what the job involves, a typical price range, photos, FAQs and your phone number. A
single "Services" page with a bulleted list can't rank for all of those.</p>
<h2>4. City pages, done honestly</h2>
<p>A page for each main town you serve can help, but only if each one is genuinely useful: jobs you've done there, local roof types
and weather, how fast you get there, reviews from customers in that town. Copying one page and swapping the town name creates what
Google calls doorway pages, which its spam policies target. Five good city pages beat fifty thin ones.</p>
<h2>5. Citations and links</h2>
<ul><li>Use the same business name, phone number and website everywhere: Google, Bing, Apple Maps, Yelp, Facebook, the BBB,
your manufacturer's contractor directory and your local chamber of commerce.</li>
<li>Links from local websites (a sponsored youth team, a supplier's "find a contractor" page, a local news story) count for more
than any directory you pay for.</li></ul>
<h2>6. The technical basics</h2>
<ul><li>A fast site that works well on a phone. Most roofing searches happen on phones.</li>
<li>A clear title on every page ("Roof Repair in Aurora, CO | Oak Ridge Roofing").</li>
<li>Your phone number in text, not an image, so it can be tapped.</li>
<li>Structured data for your business (LocalBusiness or RoofingContractor), which many website builders add for you.</li></ul>
<h2>7. Turn visits into calls</h2>
<p>Ranking is only half the job. A visitor who can't find a price range, isn't sure you cover their town, or arrives at 10pm with a
question will go back to the results. Put answers on every page, make the phone number obvious, and give evening visitors a way to
get answers. {brand} adds a chat assistant to your site that answers from your own prices and service area and books inspections,
and it answers the calls your rankings bring in when you're on a roof.</p>
<h2>What not to waste money on</h2>
<ul><li>Guarantees of "page one in 30 days".</li><li>Buying links or reviews.</li>
<li>Hundreds of near-identical city pages.</li><li>Fake office addresses to appear in more towns. Google removes them.</li></ul>
""",
        "faq": [
            ("How do roofing companies rank higher on Google Maps?",
             "Complete your Google Business Profile with the right category, services, service area, hours and real photos, collect reviews steadily, use your real business name, and keep your name, phone number and website consistent across directories."),
            ("Do city pages help roofing SEO?",
             "They can, if each page is genuinely useful: jobs done in that town, local reviews, local roof types and response times. Copying one page and swapping the town name creates doorway pages, which Google's spam policies target."),
            ("How long does roofing SEO take to work?",
             "Profile and review improvements can help within weeks. Website rankings for competitive searches usually take months of steady work. Be wary of anyone guaranteeing page one quickly."),
            ("Should I put keywords in my roofing company's Google Business name?",
             "No. Google's guidelines say to use your real business name. Adding keywords or town names that aren't part of it can get your profile suspended."),
        ],
    },
    "roofing-referral-program": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "How to build a roofing referral program",
        "title": "How to build a roofing referral program that brings in steady work",
        "description": "How roofing companies get more referrals from past customers, real estate agents, home inspectors and other trades: what to offer, when to ask and how to track it.",
        "related": ["blog/how-roofers-get-more-leads", "blog/get-more-roofing-reviews",
                    "blog/track-roofing-leads", "blog/roofing-slow-season-work"],
        "body": """
<p class="lead">Referred customers are usually the easiest roofing jobs you'll ever win: they already trust you, they compare
fewer quotes and they cost nothing in advertising. Most roofers get some referrals by accident. A referral program makes them
happen on purpose.</p>
<h2>Where roofing referrals come from</h2>
<table class="cmp"><thead><tr><th>Source</th><th>Why they refer</th><th>How to earn it</th></tr></thead><tbody>
<tr><td>Past customers</td><td>Neighbors ask who did the roof</td><td>A great job, a clean site, and asking at the right moment</td></tr>
<tr><td>Real estate agents</td><td>Inspection reports flag roofs before closing</td><td>Fast, clear repair estimates that don't kill the deal</td></tr>
<tr><td>Home inspectors</td><td>Clients ask "who should I call?"</td><td>Being easy to reach and honest about what's needed</td></tr>
<tr><td>Other trades</td><td>Gutter, siding, solar, HVAC and painting crews see roofs daily</td><td>Referring work back to them</td></tr>
<tr><td>Property managers</td><td>They need a roofer they can rely on</td><td>Quick responses, clear invoices, photos of every job</td></tr></tbody></table>
<h2>Ask past customers at the right moments</h2>
<ol><li><strong>On the last day of the job</strong>, when the site is clean and they're pleased: "If any neighbors ask about the
roof, we'd love to help them too."</li>
<li><strong>When they leave a good review</strong>: thank them and mention you're happy to look at friends' roofs.</li>
<li><strong>A year later</strong>, with a check-in or a free gutter check.</li></ol>
<p>Leave yard signs up (with permission) for a week or two after the job. Neighbors are your best referral source.</p>
<h2>What to offer</h2>
<p>A thank-you for every referral that becomes a job works better than a points scheme nobody understands: a gift card, a donation to
a local cause, or a discount on future gutter work. Keep it simple and pay it quickly.</p>
<p>Check the rules first. Some professionals, such as real estate and insurance agents, may be limited by their own licensing rules
in accepting referral payments, so ask before offering them anything. And never tie a reward to a review: that's against Google's
and the FTC's rules.</p>
<h2>Make referred customers easy to recognize</h2>
<p>Ask "How did you hear about us?" on every call and write down the name of whoever referred them. Without it, you can't thank the
referrer, and they stop referring. It's also how you'll know whether the program works.</p>
<h2>Answer referred calls like VIPs</h2>
<p>A referred homeowner who reaches voicemail is a referral lost and a referrer embarrassed. {brand} answers every call and chat,
asks how they heard about you (one of up to 10 questions of your own), and the answer comes to you with the lead, so you know
whom to thank.</p>
""",
        "faq": [
            ("How do roofing companies get more referrals?",
             "Do great, clean work, ask happy customers on the last day of the job, leave yard signs up, build relationships with real estate agents, home inspectors, other trades and property managers, and thank every referrer quickly."),
            ("What should I give for a roofing referral?",
             "A simple thank-you for each referral that becomes a job, such as a gift card or a local donation. Check first whether the referrer's own licensing rules limit what they can accept, and never tie a reward to a review."),
            ("How do I track roofing referrals?",
             "Ask every new caller how they heard about you and record the referrer's name with the lead. Review it monthly to see which sources send jobs."),
            ("Can {brand} ask callers how they heard about us?",
             "Yes. Add it as one of up to 10 questions of your own, and the answer arrives with every lead by email and in your dashboard."),
        ],
    },
    "roofing-crm-small-company": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Do small roofing companies need a CRM?",
        "title": "Do small roofing companies need a CRM? What to track and how to start simply",
        "description": "When a small roofing company needs a CRM, what to track from first call to paid invoice, simple options from spreadsheets to roofing CRMs, and mistakes to avoid.",
        "related": ["blog/track-roofing-leads", "blog/follow-up-roofing-estimates",
                    "blog/qualify-roofing-leads-on-the-phone", "blog/roofing-company-hire-receptionist"],
        "body": """
<p class="lead">Every roofing company has a CRM, even if it's a notebook in the truck and a phone full of texts. The question is
whether it still works. Here's how to tell when it's time for something better, and what that should look like.</p>
<h2>Signs you've outgrown your current system</h2>
<ul><li>You've forgotten to follow up an estimate, and found out when the homeowner hired someone else.</li>
<li>Two people called the same lead, or nobody did.</li><li>You can't say how many inspections turned into signed jobs last month.</li>
<li>Job photos, measurements and insurance paperwork live in four different places.</li>
<li>You don't know which marketing brings the jobs.</li></ul>
<h2>What to track, from first call to paid</h2>
<ol><li><strong>Lead:</strong> name, phone, address, source, what they need, urgency.</li>
<li><strong>Inspection:</strong> date, who went, photos, measurements, notes.</li>
<li><strong>Estimate:</strong> amount, date sent, follow-up dates.</li>
<li><strong>Decision:</strong> won or lost, and why.</li>
<li><strong>Job:</strong> materials, crew, dates, permit, insurance claim details.</li>
<li><strong>Close-out:</strong> invoice, payment, warranty registration, review request.</li></ol>
<h2>Your options, simplest first</h2>
<table class="cmp"><thead><tr><th>Option</th><th>Good for</th><th>Watch out for</th></tr></thead><tbody>
<tr><td>A shared spreadsheet</td><td>Owner-operators and very small teams</td><td>Needs discipline; no reminders</td></tr>
<tr><td>A general small-business CRM</td><td>Simple pipelines and follow-up reminders</td><td>Nothing roofing-specific</td></tr>
<tr><td>A roofing CRM (for example AccuLynx, JobNimbus or Roofr)</td><td>Measurements, estimates, insurance jobs, crews</td><td>Cost and setup time; pick what you'll use</td></tr></tbody></table>
<h2>Mistakes to avoid</h2>
<ul><li>Buying the biggest system first. Start with the stages above; add features when you miss them.</li>
<li>Letting each person keep their own notes. One place, one set of fields.</li>
<li>Not recording why you lost a job. That's where your pricing and process lessons are.</li>
<li>Typing leads in by hand at 10pm. Get them in the same format from the start.</li></ul>
<h2>Where {brand} fits</h2>
<p>{brand} is the front door, not the CRM. It answers calls and website chats, asks the same questions every time and sends each
lead by email with the details. Leads are also in your dashboard, where you can export them as a CSV file to bring into a
spreadsheet or CRM. It doesn't connect directly to CRMs yet.</p>
""",
        "faq": [
            ("Does a small roofing company need a CRM?",
             "Once you're forgetting follow-ups, can't say how many inspections become jobs, or have job details scattered across phones and folders, a CRM helps. Owner-operators can start with a well-kept spreadsheet."),
            ("What should a roofing CRM track?",
             "Every stage from lead to paid: lead source and details, inspections, estimates and follow-ups, won or lost and why, job details, invoices, warranty registration and review requests."),
            ("What is the best CRM for roofers?",
             "The one your team will actually use. Roofing CRMs such as AccuLynx, JobNimbus and Roofr handle measurements, estimates and insurance jobs; simpler tools are fine for small teams."),
            ("Does {brand} integrate with roofing CRMs?",
             "Not directly yet. Leads reach you by email and in your dashboard, where you can export them as a CSV file to import into a spreadsheet or CRM."),
        ],
    },
    "gutter-company-calls": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Gutter companies: answer every call and quote fast",
        "title": "Gutter companies: how to answer every call and turn quote requests into booked jobs",
        "description": "What customers ask gutter cleaning and installation companies, how to price on the phone, seasonal call rushes, and how to stop losing quote requests to voicemail.",
        "related": ["industry/roofers", "blog/roofing-price-questions", "blog/how-fast-to-respond-to-leads",
                    "blog/stop-missing-calls-on-the-job"],
        "body": """
<p class="lead">Gutter work is fast, seasonal and price-sensitive. Customers often call three companies and book whoever answers
with a clear price. Here's how gutter cleaning and installation companies win more of those calls.</p>
<h2>What gutter customers ask</h2>
<ul><li><strong>"How much is a gutter cleaning?"</strong> Usually priced by the length of gutter, the number of stories and access.
Give a range for a typical home and say what changes it.</li>
<li><strong>"Do you clean the downspouts too?"</strong> Say exactly what's included: debris removed and bagged, downspouts
flushed, a photo report.</li>
<li><strong>"Do you install gutter guards?"</strong> Which types, a price range per foot, and what they do and don't prevent.</li>
<li><strong>"How much for new gutters?"</strong> Seamless aluminum, steel or copper, priced per foot, plus downspouts. Measure before
quoting firmly.</li>
<li><strong>"My gutter is pulling away from the house."</strong> Usually a repair visit, sometimes a sign of fascia rot to check.</li>
<li><strong>"Do I need to be home?"</strong> Many gutter cleanings don't need it; say so.</li></ul>
<h2>Answer with a price, then book</h2>
<p><em>"For a two-story home, cleaning is usually $180 to $280 including downspouts, confirmed when we see it. We have Tuesday or
Thursday next week. What's your address?"</em> Clear, honest and with a next step. Compare that with "we'll need to come out and
take a look", which sends the caller to the next company.</p>
<h2>Plan for the fall rush</h2>
<ul><li>Contact last year's customers in late summer to book fall cleanings before the rush.</li>
<li>Offer a twice-a-year plan (spring and fall) at a small discount.</li>
<li>Group bookings by neighborhood so a crew does five houses on one street.</li>
<li>Have a short answer ready for "how soon can you come?" when you're booked three weeks out.</li></ul>
<h2>Upsells that customers welcome</h2>
<p>A photo of a sagging section, a damaged downspout or worn shingles near the gutter line is worth a thousand words. Offer repairs
and guards with photos, not pressure. If you also do roofing, a gutter visit is the most natural way to spot roof work early.</p>
<h2>Don't let quote requests go to voicemail</h2>
<p>With small jobs, speed decides who wins. {brand} answers your calls and website chats from your own gutter prices: it gives the
range for their home, says what's included, checks their ZIP code, and books the visit into your calendar or takes the details for
you.</p>
""",
        "faq": [
            ("How do gutter companies price cleaning?",
             "Usually by the length of gutter, the number of stories and how easy the access is. Many give a range for a typical single- or two-story home and confirm on site."),
            ("How can a gutter company get more customers?",
             "Answer every call with a clear price range, book quickly, contact past customers before the fall rush, offer twice-a-year plans, collect reviews and group jobs by neighborhood."),
            ("Should gutter cleaning prices be on the website?",
             "Yes. Ranges for typical homes, and what's included, answer the most common question and help customers book without calling."),
            ("Can {brand} book gutter cleaning jobs?",
             "Yes. It answers price questions from your ranges, explains what's included, checks the customer is in your area and books into free slots in your calendar."),
        ],
    },
    "roof-repair-or-replace-conversation": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Roof repair or replacement? How to explain it",
        "title": "Repair or replace? How roofers can explain the choice to homeowners honestly",
        "description": "How roofing companies explain repair versus replacement to homeowners: the factors that decide it, how to show the evidence, and words that build trust instead of suspicion.",
        "related": ["blog/roofing-estimates-homeowners-accept", "blog/roof-inspection-checklist",
                    "blog/roofing-price-questions", "blog/roof-financing-questions"],
        "body": """
<p class="lead">"Do I need a new roof, or can you just fix it?" is the question behind most roofing calls, and the one homeowners
most suspect they'll be upsold on. Explaining it clearly, with evidence, is how you win their trust and the job.</p>
<h2>The factors that decide it</h2>
<table class="cmp"><thead><tr><th>Factor</th><th>Points to repair</th><th>Points to replacement</th></tr></thead><tbody>
<tr><td>Roof age</td><td>Well within its expected life</td><td>Near or past it</td></tr>
<tr><td>Damage</td><td>One area: a few shingles, flashing, a vent boot</td><td>Spread across the roof, or several leaks</td></tr>
<tr><td>Decking</td><td>Solid</td><td>Soft or rotten in several places</td></tr>
<tr><td>Past repairs</td><td>Few</td><td>Repair after repair</td></tr>
<tr><td>Materials</td><td>Matching shingles still available</td><td>Discontinued; patches won't match</td></tr>
<tr><td>Homeowner's plans</td><td>Selling soon, tight budget</td><td>Staying for years, wants it done once</td></tr>
<tr><td>Insurance</td><td>Small, uncovered damage</td><td>Covered storm damage across the roof</td></tr></tbody></table>
<h2>Show, don't tell</h2>
<p>Take photos of everything you saw: the damaged area, the shingle granules in the gutters, the soft decking, the cracked boots,
and a few photos of the good parts too. Homeowners can't climb up, so your photos are their only view. Walk them through on a
tablet or send them with the estimate.</p>
<h2>Give both options when both are reasonable</h2>
<p>"We can repair this area for about $650. Your roof is 19 years old, though, so expect more repairs in the next few years. A
replacement is about $14,000. Here's what I'd do in your position, and why." Offering the cheaper option when it's genuinely
reasonable is the single best way to be believed when you recommend a replacement.</p>
<h2>Words that build trust</h2>
<ul><li>"Here's what I found" instead of "you need".</li><li>"This has a few good years left if…" when it does.</li>
<li>"I wouldn't spend money on this yet" when that's the truth. Homeowners tell their neighbors about roofers who say that.</li></ul>
<h2>Answer the question before the visit</h2>
<p>Homeowners often ask on the first call. {brand} can explain the factors in your own words, give your price ranges for repairs and
replacements, ask the roof's age and the problem, and book the inspection, without ever promising a repair will be enough before
someone has looked.</p>
""",
        "faq": [
            ("How do I know if I need a roof repair or replacement?",
             "Roof age, how widespread the damage is, the condition of the decking, how many repairs you've had, whether matching materials exist and how long you'll stay in the home all matter. An inspection with photos shows which applies."),
            ("Is it cheaper to repair or replace a roof?",
             "A repair is cheaper now. On an older roof with repeated problems, a replacement can cost less over the years than a series of repairs. A good roofer shows you both options when both are reasonable."),
            ("How do I know a roofer isn't upselling me a new roof?",
             "Ask for photos of the damage, the roof's age and expected life, and a price for a repair as well as a replacement. Get a second opinion on major work."),
            ("Can {brand} answer repair or replacement questions?",
             "It explains the factors in your own wording, gives your approved price ranges, asks about the roof's age and the problem, and books an inspection. It never promises an outcome before someone has looked."),
        ],
    },
    "roofing-warranty-questions": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Roofing warranty questions homeowners ask",
        "title": "Roofing warranty questions homeowners ask, and how to answer them clearly",
        "description": "Manufacturer vs workmanship warranties, what voids a roof warranty, transfers when a house sells, and how roofing companies can explain their warranty in one minute.",
        "related": ["blog/questions-customers-ask-roofers", "blog/roofing-estimates-homeowners-accept",
                    "blog/local-roofers-vs-storm-chasers", "blog/roof-repair-or-replace-conversation"],
        "body": """
<p class="lead">Warranties come up on almost every roof replacement estimate, and most homeowners don't understand them. A roofer
who explains the warranty clearly, in a minute, looks more trustworthy than one with a longer warranty nobody can explain.</p>
<h2>The two warranties, explained simply</h2>
<ul><li><strong>Manufacturer warranty</strong>: covers defects in the materials. Basic warranties are often long but limited, and
can be prorated, paying less as the roof ages. Many manufacturers offer enhanced system warranties when a certified contractor
installs their full system and registers it.</li>
<li><strong>Workmanship warranty</strong>: the roofer's own promise to fix installation mistakes, such as leaks from flashing or
nailing. Its length varies widely between contractors, and it's only as good as the company behind it.</li></ul>
<p>Most leaks on newer roofs come from installation, not materials. That's why the workmanship warranty, and whether the company
will still be around, matters so much.</p>
<h2>Questions homeowners ask</h2>
<h3>"What does the warranty actually cover?"</h3>
<p>Give the one-sentence version of each, and hand over the written terms. Never say "lifetime" without saying what it means.</p>
<h3>"What would void it?"</h3>
<p>Common examples: unapproved alterations, another contractor's work on the roof, poor ventilation, satellite dishes or solar
mounts installed without following the manufacturer's rules, and not registering the warranty when that's required.</p>
<h3>"Does it transfer if I sell the house?"</h3>
<p>Many manufacturer warranties can transfer, sometimes once and sometimes with a fee or a deadline. Check your manufacturer's terms
and your own workmanship warranty, and say clearly what applies.</p>
<h3>"Do I need to register it?"</h3>
<p>Often, yes. Many roofers register it for the homeowner. Say whether you do.</p>
<h3>"What happens if you go out of business?"</h3>
<p>Be honest: the manufacturer's material warranty usually still applies; a workmanship warranty depends on the company. Enhanced
manufacturer warranties sometimes include some workmanship cover, which can be a selling point.</p>
<h2>A one-minute warranty explanation</h2>
<p><em>"Your shingles carry the manufacturer's warranty against defects, and because we're certified and install their full
system, we register an upgraded warranty for you. On top of that, our own workmanship warranty covers our installation for X years.
Here's the paperwork, and we register it within a week of finishing."</em></p>
<h2>Answer it before the estimate</h2>
<p>Homeowners comparing roofers often ask about warranties on the first call. {brand} answers from the warranty terms you approve,
in your words, and passes anything specific about a claim to your team.</p>
""",
        "faq": [
            ("What is the difference between a manufacturer and workmanship roof warranty?",
             "A manufacturer warranty covers defects in the roofing materials. A workmanship warranty is the roofer's own promise to fix installation mistakes, and it depends on the company being around to honor it."),
            ("What voids a roof warranty?",
             "Common causes include unapproved alterations, other contractors' work on the roof, poor ventilation, mounting equipment without following the manufacturer's rules, and not registering the warranty when that's required. Check the written terms."),
            ("Does a roof warranty transfer to a new owner?",
             "Many manufacturer warranties can transfer, sometimes once and sometimes with a fee or deadline. Workmanship warranties vary by contractor. Check both sets of terms."),
            ("Can {brand} explain my roofing warranty to customers?",
             "Yes. It answers warranty questions from the terms you approve, in your own wording, and passes claim-specific questions to your team."),
        ],
    },
    "roof-replacement-day-communication": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "What homeowners ask before a roof replacement",
        "title": "Before the crew arrives: answering homeowners' roof replacement questions (and fewer worried calls)",
        "description": "The questions homeowners ask before and during a roof replacement, from noise and nails to weather delays, and how roofers keep them informed so the phone stays quiet.",
        "related": ["blog/roofing-estimates-homeowners-accept", "blog/get-more-roofing-reviews",
                    "blog/questions-customers-ask-roofers", "blog/roofing-warranty-questions"],
        "body": """
<p class="lead">Between signing and the last nail, homeowners get nervous. Every unanswered worry becomes a phone call, usually
while you're on someone else's roof. A little communication up front prevents most of them and earns better reviews.</p>
<h2>Questions homeowners ask before install day</h2>
<ul><li><strong>"When exactly will you start?"</strong> Give a date and say how weather affects it.</li>
<li><strong>"How long will it take?"</strong> Most homes take one to a few days; say what you expect for theirs.</li>
<li><strong>"Do I need to be home?"</strong> Say when you need them (start and walkthrough) and when you don't.</li>
<li><strong>"What should I do to prepare?"</strong> Move cars, patio furniture and grills; take down wall hangings on top-floor
walls; cover items in the attic; keep pets inside and away from the work.</li>
<li><strong>"Will it be loud?"</strong> Yes, during working hours. Mention it to neighbors, and suggest anyone working from home
plan around it.</li>
<li><strong>"What about nails in my yard?"</strong> Explain your cleanup: tarps, magnetic sweeps and a final check.</li>
<li><strong>"Where will the dumpster go?"</strong> Say where, and how you protect the driveway.</li></ul>
<h2>During the job</h2>
<ul><li><strong>Weather:</strong> say what happens if rain is forecast. Crews don't open more roof than they can dry-in the same day.</li>
<li><strong>Rotten decking:</strong> explain in advance that replacing damaged decking may add cost, at a price per sheet agreed in the
contract, and that you'll show photos before replacing it.</li>
<li><strong>Daily update:</strong> a short text at the end of each day ("tear-off done, underlayment on, shingles tomorrow") stops
most calls before they happen.</li></ul>
<h2>After the job</h2>
<ul><li>A walkthrough, photos of the finished roof and the warranty paperwork.</li>
<li>The final invoice, explained.</li><li>A review request, the same day, while they're pleased.</li></ul>
<h2>Put it in writing once</h2>
<p>A one-page "what to expect" sheet sent with the signed contract answers most of these questions before they're asked. Put the
same answers on your website.</p>
<h2>When they call anyway</h2>
<p>{brand} answers "what should I do before install day?", "will it be loud?" and "how do you clean up nails?" from your own
answers, at any hour, and passes anything about a specific job, such as a changed start date, to your team.</p>
""",
        "faq": [
            ("How should I prepare for a roof replacement?",
             "Move cars, patio furniture and grills; take down wall hangings on top-floor walls; cover items in the attic; keep pets away from the work; and let neighbors know it will be noisy."),
            ("How long does a roof replacement take?",
             "Many homes are done in one to a few days, depending on size, complexity, decking repairs and weather. Your roofer should give an estimate for your home."),
            ("What happens if it rains during a roof replacement?",
             "Good crews only tear off what they can cover the same day and watch the forecast. Rain usually delays the job rather than damaging the home."),
            ("Can {brand} answer install-day questions for my customers?",
             "Yes. It answers general questions about preparation, noise, cleanup and timing from your own answers, and passes job-specific questions to your team."),
        ],
    },
    "metal-roofing-questions": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "Metal roofing questions homeowners ask",
        "title": "Metal roofing questions homeowners ask, and honest answers",
        "description": "The questions homeowners ask metal roofing contractors: cost vs shingles, noise, lightning, dents, lifespan, standing seam vs exposed fastener, and installing over shingles.",
        "related": ["blog/questions-customers-ask-roofers", "blog/roofing-price-questions",
                    "blog/roofing-warranty-questions", "blog/roof-repair-or-replace-conversation"],
        "body": """
<p class="lead">Homeowners considering a metal roof arrive with a list of worries, many of them myths. Answering them clearly on the
first call is how metal roofing contractors win the inspection.</p>
<h2>"Is it louder than shingles?"</h2>
<p>Installed over a solid roof deck with underlayment and an attic, a metal roof is usually not much louder in the rain than
shingles. The loud metal roofs people remember are often on barns and sheds with no deck underneath.</p>
<h2>"Does it attract lightning?"</h2>
<p>No more than other roofs. Lightning strikes the tallest object nearby, whatever it's made of, and a metal roof is noncombustible.</p>
<h2>"Will hail dent it?"</h2>
<p>Large hail can dent metal, depending on the gauge and profile. Some panels are impact-rated. Dents are often cosmetic rather than
leaks, and some insurers treat cosmetic damage differently, so homeowners should check their policy.</p>
<h2>"How long does it last?"</h2>
<p>Usually much longer than asphalt shingles, often several decades, depending on the metal, coating and installation. Give the
manufacturer's figures for the products you install.</p>
<h2>"Why does it cost more?"</h2>
<p>Materials and skilled labor cost more upfront. The case for metal is lifespan, low maintenance and, for some homes, energy
savings from reflective coatings. Give ranges for your common jobs and compare them honestly with shingles.</p>
<h2>"Standing seam or exposed fastener?"</h2>
<table class="cmp"><thead><tr><th></th><th>Standing seam</th><th>Exposed fastener</th></tr></thead><tbody>
<tr><td>Fasteners</td><td>Hidden under the seams</td><td>Screws through the panel face</td></tr>
<tr><td>Maintenance</td><td>Very little</td><td>Screws and washers need checking over time</td></tr>
<tr><td>Look</td><td>Clean, modern lines</td><td>More agricultural</td></tr>
<tr><td>Cost</td><td>Higher</td><td>Lower</td></tr></tbody></table>
<h2>"Can you put it over my shingles?"</h2>
<p>Sometimes, where the local building code and the manufacturer allow it and the deck is sound. Many contractors still prefer a
tear-off to inspect the decking. Explain what you recommend and why.</p>
<h2>"Can I put solar panels on it?"</h2>
<p>Standing seam roofs are well suited to clamp-on solar mounts that don't pierce the panels. Mention it; it's a selling point.</p>
<h2>Answer the myths before they shop elsewhere</h2>
<p>{brand} answers these questions on your website chat and phone in your own words, gives your price ranges for metal and shingle
jobs, and books the estimate.</p>
""",
        "faq": [
            ("Is a metal roof noisy in the rain?",
             "Installed over a solid deck with underlayment and an attic, a metal roof is usually not much louder than shingles. Noisy metal roofs are typically on buildings with no deck underneath."),
            ("Do metal roofs attract lightning?",
             "No more than other roofs. Lightning tends to strike the tallest nearby object regardless of material, and a metal roof is noncombustible."),
            ("How long does a metal roof last?",
             "Usually much longer than asphalt shingles, often several decades, depending on the metal, coating and installation. Check the manufacturer's figures for the specific product."),
            ("Can a metal roof go over shingles?",
             "Sometimes, if local building code and the manufacturer allow it and the deck is sound. Many contractors prefer a tear-off so they can inspect and repair the decking."),
        ],
    },
    "roofing-social-media-what-to-post": {
        "date": NEW2, "topic": "roofing",
        "seo_title": "What should a roofing company post on social media?",
        "title": "What should a roofing company post on Facebook and Instagram? 12 ideas that bring calls",
        "description": "Social media for roofing companies without a marketing team: 12 post ideas homeowners care about, how often to post, and how to turn comments and messages into inspections.",
        "related": ["blog/how-roofers-get-more-leads", "blog/get-more-roofing-reviews",
                    "blog/roofing-referral-program", "blog/roofing-seo-local-search"],
        "body": """
<p class="lead">Most roofing social media is either empty or full of stock photos. Homeowners don't follow roofers for
entertainment. They check your page before calling to see whether you're real, local and busy. Post for that.</p>
<h2>12 post ideas</h2>
<ol><li><strong>Before and after photos</strong> of every job, with the town ("New roof in Littleton").</li>
<li><strong>The problem you found</strong>: rotted decking, a failed vent boot, hail bruising. Short and clear.</li>
<li><strong>Your crew at work</strong>: real people, safety gear on.</li>
<li><strong>A 20-second video tip</strong>: how to spot missing shingles from the ground, when to clean gutters.</li>
<li><strong>Storm updates</strong>: "We're inspecting in Aurora this week after Tuesday's hail."</li>
<li><strong>Customer reviews</strong>, shared with permission.</li>
<li><strong>Answers to common questions</strong>: repair or replace, how long a roof lasts, what a warranty covers.</li>
<li><strong>Seasonal reminders</strong>: fall gutter cleaning, pre-winter checks.</li>
<li><strong>Behind the scenes</strong>: a delivery of materials, the morning meeting.</li>
<li><strong>Community</strong>: the team you sponsor, a local event.</li>
<li><strong>Certifications and training</strong>, explained in one line.</li>
<li><strong>A clear call to action</strong> on every post: "Free inspections: call or book on our website."</li></ol>
<h2>How often</h2>
<p>Two or three posts a week from real jobs is plenty. Consistency matters more than volume. Take photos on every job; that's your
content.</p>
<h2>Don't</h2>
<ul><li>Use fear: "Your roof could collapse!"</li><li>Post photos of customers' homes with addresses or house numbers visible without permission.</li>
<li>Promise insurance outcomes or free roofs.</li><li>Ignore comments and messages.</li></ul>
<h2>Turn messages into inspections</h2>
<p>Facebook and Instagram messages are leads, and they expect quick replies. Check them often, or point people to your website
chat or phone. {brand} doesn't reply on Facebook or Instagram, but when you send people to your website or phone, it answers
them at any hour, gives your price ranges and books the inspection.</p>
""",
        "faq": [
            ("What should roofers post on social media?",
             "Before and after photos with the town, problems found on real roofs, crew photos, short tips, storm updates, reviews, answers to common questions, seasonal reminders and a clear way to book on every post."),
            ("How often should a roofing company post on Facebook?",
             "Two or three posts a week from real jobs is plenty for most small roofing companies. Consistency matters more than volume."),
            ("Does social media bring roofing leads?",
             "It helps most as proof that you're real, local and busy when homeowners check you before calling. Reply to messages quickly and point people to your phone or website to book."),
            ("Can {brand} answer Facebook or Instagram messages?",
             "Not yet. It answers your website chat and phone calls, so point social media followers there to get answers and book at any hour."),
        ],
    },

    # ---------- roofing: seasonal, specialist and business questions (December 2026) ----------
    "ice-dam-calls-roofers": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Ice dam calls: what roofers should tell homeowners",
        "title": "Ice dam calls: what roofers should tell homeowners, and how to turn them into work",
        "description": "How roofers handle winter ice dam calls: what causes them, safe advice on the phone, what to avoid, and the fixes that stop them coming back.",
        "related": ["blog/roof-leak-call-script", "blog/roofing-slow-season-work",
                    "blog/emergency-roof-tarp-leak-dispatch-workflow", "blog/roof-repair-or-replace-conversation"],
        "body": """
<p class="lead">In cold climates, the first heavy snow is followed by a wave of calls about icicles, water stains on ceilings and
water running down walls. Most of them are ice dams. Handled well on the phone, they become winter repair work and spring
insulation, ventilation or re-roof jobs.</p>
<h2>What's happening, in words a homeowner understands</h2>
<p>Warm air from the house heats the roof and melts the snow on it. The water runs down to the cold eaves, refreezes and builds a
ridge of ice. More meltwater pools behind that ridge and works its way under the shingles and into the house.</p>
<h2>Questions to ask on the call</h2>
<ul><li>Is water coming inside right now? Where: ceiling, walls, around windows?</li>
<li>Is it near lights, outlets or the breaker panel?</li><li>How big are the icicles, and are they over doors or walkways?</li>
<li>Is the ceiling sagging or bulging?</li><li>Has it happened in past winters?</li>
<li>Address, roof type, stories and roughly how old the roof is.</li></ul>
<h2>Safe advice to give</h2>
<ul><li>Keep everyone away from a sagging ceiling and from water near electrics.</li>
<li>Catch drips, move valuables and photograph the damage for any insurance claim.</li>
<li>Keep people and cars out from under large icicles.</li>
<li><strong>Don't climb onto an icy roof, and don't chip at the ice</strong> with hammers, axes or shovels: it breaks shingles and
gutters and people fall.</li>
<li>A roof rake used from the ground can take snow off the lower part of the roof, if they can do it safely and clear of power lines.</li></ul>
<p>Avoid suggesting rock salt on the roof; it can damage roofing, gutters and plants. If you offer ice dam removal (for example with
low-pressure steam), say so and give your price.</p>
<h2>The real fix, for the spring</h2>
<p>Ice dams are a symptom of heat escaping into the attic. Long-term fixes usually involve air sealing and insulation in the attic,
balanced ventilation, and, when the roof is replaced, an ice barrier membrane along the eaves, which building codes in cold
climates usually require. Explain this on the visit, write it in the estimate, and follow up before next winter.</p>
<h2>Answering winter calls when you can't</h2>
<p>Snow days are when everyone calls at once. {brand} answers every caller, gives the safety advice you approve, asks your ice dam
questions, puts water-coming-in calls through to your phone and books inspections for the rest.</p>
""",
        "faq": [
            ("What causes ice dams on a roof?",
             "Heat escaping into the attic melts snow on the roof. The water refreezes at the cold eaves, forming a ridge of ice that traps more meltwater, which can then leak under the shingles."),
            ("Should I break up an ice dam myself?",
             "No. Climbing on an icy roof and chipping at ice is dangerous and damages shingles and gutters. A roof rake used safely from the ground can remove snow; professionals can remove the ice itself."),
            ("How do you stop ice dams permanently?",
             "Usually by air sealing and insulating the attic, improving ventilation, and installing an ice barrier membrane at the eaves when the roof is replaced. A roofer or insulation contractor can tell you which applies."),
            ("Can {brand} answer ice dam calls for my roofing company?",
             "Yes. It gives your approved safety advice, asks your questions, puts calls with water coming in through to your phone and books inspections for the rest."),
        ],
    },
    "starting-a-roofing-company": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Starting a roofing company: a first-year checklist",
        "title": "Starting a roofing company: a first-year checklist (licenses, insurance, first customers, phones)",
        "description": "A first-year checklist for starting a roofing company: licensing, insurance, pricing, suppliers, first customers and answering calls while you're on a roof.",
        "related": ["blog/how-roofers-get-more-leads", "blog/roofing-markup-vs-margin",
                    "blog/ai-receptionist-for-small-roofing-company", "blog/google-business-profile-for-roofers"],
        "body": """
<p class="lead">Most roofing companies are started by someone who already knows how to roof. The hard parts are the business ones:
paperwork, pricing, finding customers and answering the phone while you're doing the work. Here's a checklist for year one.</p>
<h2>1. Set up the business properly</h2>
<ul><li>Choose a business structure (many choose an LLC) and get an EIN. An accountant's hour is worth it here.</li>
<li>Open a separate business bank account from day one.</li>
<li>Check licensing: requirements vary widely by state and city. Some states license roofers specifically, some require a general
contractor license, some only local registration. Check your state's contractor licensing board and your city.</li></ul>
<h2>2. Get insured before the first job</h2>
<ul><li><strong>General liability</strong>: homeowners and property managers will ask for a certificate.</li>
<li><strong>Workers' compensation</strong>: required in most states once you have employees, and roofing rates are high, so price it
in early.</li>
<li><strong>Commercial auto</strong> for your truck and trailer.</li>
<li>A <strong>surety bond</strong> if your state or city requires one.</li></ul>
<h2>3. Know your numbers</h2>
<p>Work out your real cost per square (materials, labor, disposal, permits, overhead) and price for profit, not just to win. Our
guide to <a href="/blog/roofing-markup-vs-margin">markup vs margin</a> shows why many new roofers underprice without realizing it.</p>
<h2>4. Suppliers and materials</h2>
<p>Open accounts with a local supplier, ask about delivery to the roof, and get to know the rep. Manufacturer certification
programs, which can let you offer stronger warranties, usually come once you have a track record.</p>
<h2>5. Look trustworthy from day one</h2>
<ul><li>A Google Business Profile with real photos.</li><li>A simple website with services, area, price ranges and your license and
insurance.</li><li>A professional email address and a phone number that gets answered.</li><li>Lettered truck and yard signs.</li></ul>
<h2>6. Find the first customers</h2>
<ul><li>Friends, family and neighbors, then ask every one of them for a review.</li>
<li>Repairs and small jobs other roofers don't want. They turn into replacements later.</li>
<li>Real estate agents and home inspectors who need fast repair estimates.</li>
<li>Subcontracting for an established roofer while you build your own name.</li></ul>
<h2>7. Answer the phone, even from the roof</h2>
<p>As a one- or two-person company, you're the roofer, the estimator and the receptionist. Every missed call is a homeowner trying
the next name on Google. {brand} answers your calls and website chats while you work, quotes your price ranges, books inspections
and puts leaks through to you, for a fixed monthly price. You can set it up and test it free.</p>
<h2>8. Keep simple records</h2>
<p>Track every lead's source, every estimate and whether you won it. By the end of year one, you'll know what to spend on next year.
See <a href="/blog/track-roofing-leads">tracking roofing leads</a>.</p>
""",
        "faq": [
            ("Do I need a license to start a roofing company?",
             "It depends on your state and city. Some states license roofers specifically, some require a general contractor license and some only require local registration. Check your state's contractor licensing board and local rules."),
            ("What insurance does a roofing company need?",
             "Usually general liability, workers' compensation once you have employees (required in most states), commercial auto, and a surety bond where required."),
            ("How do new roofing companies get customers?",
             "Through friends and neighbors, reviews, a Google Business Profile, repairs other roofers don't want, real estate agents and home inspectors, and subcontracting while building their own name."),
            ("How can a small roofing company answer calls while working?",
             "Forward the calls you can't take to an answering service or an AI receptionist. {brand} answers calls and website chats, quotes your price ranges, books inspections and puts leaks through to you."),
        ],
    },
    "roof-maintenance-plans": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roof maintenance plans: recurring work for roofers",
        "title": "Roof maintenance plans: how roofers build recurring work and keep customers for life",
        "description": "How roofing companies design and sell roof maintenance plans: what to include, how to price them, who buys them and how they lead to repairs and replacements.",
        "related": ["blog/roofing-slow-season-work", "blog/roof-inspection-checklist",
                    "blog/hvac-maintenance-agreements", "blog/roofing-referral-program"],
        "body": """
<p class="lead">A roof replacement customer might not need you again for twenty years. A maintenance plan keeps you in touch every
year, fills quiet months, catches small problems before they're big ones, and makes you the first call after a storm.</p>
<h2>What to include</h2>
<ul><li>An annual or twice-yearly inspection with a photo report.</li>
<li>Gutter and valley cleaning.</li>
<li>Small repairs included up to a set limit: a few shingles, sealant, a vent boot.</li>
<li>Priority scheduling after storms.</li><li>A discount on larger repairs.</li></ul>
<p>Keep it to one plan, or two at most. Write down exactly what's included and what isn't.</p>
<h2>Who buys them</h2>
<ul><li><strong>Recent replacement customers</strong>: offer the first year free or discounted at signing.</li>
<li><strong>Owners of older roofs</strong> who aren't ready to replace and want to get the most from what they have.</li>
<li><strong>Property managers and landlords</strong>, who value documented inspections.</li>
<li><strong>Commercial and flat roof owners</strong>, where regular maintenance matters most.</li></ul>
<h2>Pricing</h2>
<p>Price the plan so the inspection and cleaning alone cover your cost and the visit, with a sensible margin. Monthly billing makes it
easy to say yes; annual billing keeps customers longer. Don't give so much repair work away that every visit loses money.</p>
<h2>Deliver it so they renew</h2>
<ul><li>Book the visits yourself; don't wait for them to remember.</li>
<li>Send photos after every visit: the customer can't see the roof, and the report is what they're paying for.</li>
<li>Actually give priority after storms.</li><li>Remind them before renewal with a summary of what you did.</li></ul>
<h2>The real payoff</h2>
<p>Plan customers trust you. When the roof does need a big repair or replacement, they don't shop around, and they refer neighbors.</p>
<h2>Answer plan questions at any hour</h2>
<p>{brand} explains your plan, what's included and its price in your own words, asks callers whether they're plan members so you
can prioritize them after a storm, and books inspections into your calendar. It doesn't take payments: keep billing in your
existing system.</p>
""",
        "faq": [
            ("What is a roof maintenance plan?",
             "A yearly agreement with a roofing company that usually includes regular inspections with photo reports, gutter cleaning, small repairs up to a limit, priority service after storms and discounts on larger repairs."),
            ("Are roof maintenance plans worth it?",
             "For older roofs, rental properties and flat or commercial roofs they often are, because small problems are caught early. For roofers, they bring recurring revenue and loyal customers."),
            ("How much should a roofer charge for a maintenance plan?",
             "Enough that the inspection, cleaning and travel are covered with a margin, without giving away so much repair work that visits lose money. Many roofers offer monthly and annual billing."),
            ("Can {brand} tell callers about my roof maintenance plan?",
             "Yes. It explains your plan and price in your own words, asks whether callers are members and books inspections into your calendar. It doesn't take payments."),
        ],
    },
    "roof-certification-home-sale": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roof certification calls for home sales",
        "title": "Roof certification and home-sale inspection calls: what to ask and how to answer fast",
        "description": "How roofing companies handle calls from home sellers, buyers and real estate agents about roof inspections and roof certification letters before closing.",
        "related": ["blog/roofing-referral-program", "blog/roof-inspection-checklist",
                    "blog/qualify-roofing-leads-on-the-phone", "blog/roof-repair-or-replace-conversation"],
        "body": """
<p class="lead">Home sales create urgent roofing calls with a deadline attached: an inspector flags the roof, a buyer wants a
credit, a lender or insurer wants to know how long it will last. The roofer who answers fast and clearly gets the job and the real
estate agent's next ten referrals.</p>
<h2>What these callers want</h2>
<ul><li><strong>Sellers</strong>: a repair estimate or a fix before closing, at a fair price.</li>
<li><strong>Buyers</strong>: an honest opinion on the roof's condition, often to negotiate.</li>
<li><strong>Agents</strong>: speed, a clear written report and no drama.</li>
<li><strong>Lenders and insurers</strong>: sometimes a roof certification, a letter from a roofer stating the roof's condition and
expected remaining life. Whether one is needed, and what it must say, depends on the lender, insurer and state.</li></ul>
<h2>Questions to ask on the first call</h2>
<ol><li>Are you the seller, the buyer or an agent? (Who's paying, and who gets the report?)</li>
<li>What's the closing date?</li><li>Do you have the home inspector's report? Can you email the roof section and photos?</li>
<li>What's needed: an inspection, a repair estimate, a repair, or a certification letter?</li>
<li>Address, roof type and approximate age.</li><li>Who will give access?</li></ol>
<h2>Be clear about what you certify</h2>
<p>Only certify what you've inspected, for a set period, with conditions written down. If the roof needs repairs first, say so and
quote them. A certification that turns out wrong costs far more than the job paid.</p>
<h2>Speed wins these jobs</h2>
<ul><li>Offer an inspection within a few days, and say when the written report will arrive.</li>
<li>Send photos and a short summary in plain language agents can forward.</li>
<li>Price separately: inspection or certification fee, and repairs.</li></ul>
<h2>Build the agent relationship</h2>
<p>Agents remember who made their deal close. Give them a direct number, reply fast, and put their name on the lead when they refer
someone. See <a href="/blog/roofing-referral-program">building a roofing referral program</a>.</p>
<h2>Never miss a deadline call</h2>
<p>{brand} answers these calls when you can't: it asks who's calling and the closing date, what they need and the address, explains
your inspection and certification process in your words, and books the visit or takes the details for you to call back first.</p>
""",
        "faq": [
            ("What is a roof certification?",
             "A letter from a roofing contractor stating the roof's condition and expected remaining life for a set period, sometimes requested by buyers, lenders or insurers during a home sale. Requirements vary by lender, insurer and state."),
            ("What should a roofer ask a home seller or buyer?",
             "Who they are in the sale, the closing date, the inspector's report, what exactly is needed (inspection, estimate, repair or certification), the address, roof type and age, and who will give access."),
            ("How fast do home-sale roof inspections need to happen?",
             "Usually within days, because closing dates are fixed. Say when you can inspect and when the written report will arrive."),
            ("Can {brand} handle real estate roof calls?",
             "Yes. It asks your questions, including the closing date and what's needed, explains your process in your words, and books the inspection or takes the details for a quick callback."),
        ],
    },
    "flat-roof-questions": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Flat roof questions: TPO, EPDM and ponding water",
        "title": "Flat roof questions customers ask: TPO, EPDM, ponding water and repairs",
        "description": "The questions homeowners and building owners ask about flat and low-slope roofs: TPO vs EPDM vs modified bitumen, ponding water, leaks, coatings and how long they last.",
        "related": ["blog/commercial-roofing-calls", "blog/commercial-vs-residential-roofing-phone-intake",
                    "blog/roof-maintenance-plans", "blog/metal-roofing-questions"],
        "body": """
<p class="lead">Flat and low-slope roofs bring a different set of questions: porches, garages, additions, row houses and
commercial buildings. Customers rarely know what membrane they have. Clear answers help you book the inspection.</p>
<h2>"What kind of flat roof do I have?"</h2>
<table class="cmp"><thead><tr><th>Type</th><th>What it is</th><th>Often used for</th></tr></thead><tbody>
<tr><td>TPO</td><td>A white or light single-ply membrane, heat-welded seams</td><td>Commercial roofs, reflective roofs</td></tr>
<tr><td>EPDM</td><td>Black rubber membrane, glued or taped seams</td><td>Homes, garages, commercial</td></tr>
<tr><td>Modified bitumen</td><td>Asphalt-based rolls, torched or self-adhered</td><td>Homes and small buildings</td></tr>
<tr><td>Built-up (tar and gravel)</td><td>Layers of asphalt and felt with gravel</td><td>Older commercial buildings</td></tr></tbody></table>
<p>Ask for a photo of the roof surface. It usually tells you which it is.</p>
<h2>"Water sits on my roof after it rains. Is that bad?"</h2>
<p>Some water is normal briefly. Water that's still there a couple of days after rain (ponding) speeds up wear, adds weight and finds
any weak seam. Causes include sagging decking, blocked drains or scuppers, and poor slope. Ask whether drains are clear, and book
an inspection.</p>
<h2>"Where is the leak coming from?"</h2>
<p>On flat roofs, water travels before it shows inside, so the stain is rarely under the hole. Seams, flashing at walls and curbs,
drains and penetrations (vents, HVAC units) are the usual suspects.</p>
<h2>"Can it be repaired, or does it need replacing?"</h2>
<p>Patches and seam repairs fix many leaks. Wet insulation under the membrane, widespread blistering or shrinkage and an old roof
point toward replacement. Explain what you'd check.</p>
<h2>"What about a roof coating?"</h2>
<p>Coatings can extend the life of a roof that's sound but aging, and some reflect heat. They don't fix wet insulation or failed
decking. Be honest about when a coating is a good idea.</p>
<h2>"How long will a new flat roof last?"</h2>
<p>It depends on the system, installation and maintenance. Give the manufacturer's figures for what you install, and explain that
regular inspections and clear drains add years.</p>
<h2>Answering flat roof questions</h2>
<p>{brand} answers these in your own words, asks for the building type, roof size, whether water is coming in and whether drains
are clear, and books the inspection. Urgent leaks over equipment or occupied space go straight to your phone.</p>
""",
        "faq": [
            ("What is the best material for a flat roof?",
             "It depends on the building, budget and climate. TPO, EPDM and modified bitumen are all common. A roofer can recommend one after seeing the roof and its drainage."),
            ("Is standing water on a flat roof a problem?",
             "Water that's still there a couple of days after rain speeds up wear, adds weight and finds weak seams. Clear drains and have the roof inspected for sagging or poor slope."),
            ("Can a flat roof be repaired instead of replaced?",
             "Often, yes: patches and seam repairs fix many leaks. Wet insulation, widespread blistering or an old roof usually point toward replacement."),
            ("Can {brand} answer flat roof questions for my company?",
             "Yes. It explains your flat roof services in your words, asks about the building, roof size and leaks, books inspections and sends urgent leaks to your phone."),
        ],
    },
    "solar-panels-roof-replacement": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Solar panels and roof replacement: detach and reset",
        "title": "Solar panels and a new roof: answering homeowners' detach-and-reset questions",
        "description": "What homeowners with solar panels ask before a roof replacement: who removes and reinstalls the panels, warranties, timing, cost and coordination.",
        "related": ["blog/roof-replacement-day-communication", "blog/roofing-warranty-questions",
                    "blog/metal-roofing-questions", "blog/roof-repair-or-replace-conversation"],
        "body": """
<p class="lead">More and more roof replacements start with "we have solar panels, is that a problem?" It isn't, but it adds a
step, a cost and some coordination. Roofers who explain it clearly win the job.</p>
<h2>The questions homeowners ask</h2>
<h3>"Do the panels have to come off?"</h3>
<p>For a full replacement under the array, yes. The panels and racking are removed, stored safely, and reinstalled after the new
roof is on. This is usually called detach and reset (or remove and reinstall).</p>
<h3>"Who does it?"</h3>
<p>Ideally, the original solar installer or a solar company you work with. Some roofing companies have their own trained crews.
Panel and inverter warranties may require that certain work is done by qualified or certified installers, so homeowners should
check theirs.</p>
<h3>"How much does it cost?"</h3>
<p>It depends on the number of panels, the racking and the roof. Give your range, or the solar partner's, and say whether it's
included in your estimate or billed separately.</p>
<h3>"How long will I be without solar?"</h3>
<p>Usually as long as the roof job plus scheduling for the reinstall. Coordinate dates in advance so the gap is short.</p>
<h3>"Will it affect my roof warranty?"</h3>
<p>Mounting penetrations need to be flashed properly. Explain how you handle them and what your workmanship warranty covers around
the array.</p>
<h3>"Should I replace the roof before adding solar?"</h3>
<p>If the roof is near the end of its life, often yes: replacing it first avoids paying for detach and reset a few years later.</p>
<h2>Coordinating the job</h2>
<ol><li>Get the homeowner's solar company details and system size.</li>
<li>Agree who removes, stores and reinstalls, and who handles permits or re-inspection where required.</li>
<li>Photograph the array before removal.</li><li>Flash every new mount properly.</li>
<li>Confirm the system is working after reinstall.</li></ol>
<h2>Take the solar details on the first call</h2>
<p>{brand} asks whether the home has solar panels (one of up to 10 questions of your own), explains your detach-and-reset process
in your words, gives your price ranges and books the inspection.</p>
""",
        "faq": [
            ("Do solar panels have to be removed to replace a roof?",
             "For a full replacement under the array, yes. The panels and racking are removed, stored and reinstalled after the new roof is installed."),
            ("Who removes solar panels for a roof replacement?",
             "Usually the original solar installer or a solar company the roofer works with; some roofers have trained crews. Check whether your panel and inverter warranties require qualified installers."),
            ("Should I replace my roof before installing solar?",
             "If the roof is near the end of its life, often yes, because replacing it later means paying to remove and reinstall the panels."),
            ("Can {brand} ask callers if they have solar panels?",
             "Yes. Add it as one of your own questions; it explains your detach-and-reset process in your words and books the inspection."),
        ],
    },
    "chimney-skylight-leak-calls": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Chimney and skylight leaks: what to ask on the phone",
        "title": "Chimney and skylight leaks: what roofers should ask on the phone",
        "description": "How roofers diagnose chimney and skylight leak calls on the phone: flashing, crowns, seals and condensation, what to ask and what to tell homeowners.",
        "related": ["blog/roof-leak-call-script", "blog/qualify-roofing-leads-on-the-phone",
                    "blog/roof-inspection-checklist", "blog/ice-dam-calls-roofers"],
        "body": """
<p class="lead">Chimneys and skylights cause a large share of roof leaks, and homeowners rarely know which part is failing. A few
good questions on the phone tell you what to bring and who should go out.</p>
<h2>Chimney leaks: the usual causes</h2>
<ul><li><strong>Flashing</strong>: the metal where chimney meets roof. Failed or poorly installed flashing is the most common cause.</li>
<li><strong>The crown</strong>: the concrete cap on top. Cracks let water into the masonry.</li>
<li><strong>The masonry</strong>: porous or damaged brick and mortar.</li>
<li><strong>The cap</strong>: a missing chimney cap lets rain straight down the flue.</li></ul>
<p>Some of these are roofing work and some are masonry or chimney-sweep work. Say which you handle.</p>
<h2>Skylight leaks: the usual causes</h2>
<ul><li>Flashing around the skylight.</li><li>A failed seal between the glass and frame.</li>
<li>Cracked glazing.</li><li><strong>Condensation</strong>, which looks like a leak but appears in cold weather, often without rain.</li></ul>
<h2>Questions to ask</h2>
<ol><li>Is water coming in right now? Where exactly: the ceiling beside the chimney, inside the fireplace, around the skylight
frame, or dripping from the glass?</li>
<li>Does it happen only in heavy rain, wind-driven rain, snow melt, or even on dry cold days? (Dry cold days suggest
condensation.)</li>
<li>How old is the roof, and was the chimney or skylight flashed when it was installed?</li>
<li>Any recent work on the chimney or roof?</li><li>Address, roof type and stories.</li></ol>
<h2>What to tell the homeowner meanwhile</h2>
<ul><li>Catch drips and keep water away from electrics.</li>
<li>Don't use the fireplace if water is coming down the flue, until it's checked.</li>
<li>Take photos and note when it leaks: it helps the diagnosis.</li></ul>
<h2>Repair or replace?</h2>
<p>Many chimney and skylight leaks are fixed with new flashing. An old skylight with failed seals is often better replaced,
especially when the roof is being replaced anyway. Mention it in your estimate.</p>
<h2>Ask the right questions every time</h2>
<p>{brand} can ask your leak questions on every call and chat (where the water appears, when it leaks, recent work), gives the
advice you approve, books the inspection and sends active leaks to your phone.</p>
""",
        "faq": [
            ("Why is my chimney leaking?",
             "Most often because of failed flashing where the chimney meets the roof. Cracked crowns, porous masonry and a missing chimney cap are other common causes."),
            ("Why is my skylight leaking?",
             "Usually flashing, a failed seal or cracked glazing. Water on the inside in cold, dry weather is often condensation rather than a leak."),
            ("Does a roofer or a chimney company fix chimney leaks?",
             "Roofers usually handle flashing; masonry, crowns and caps may be a chimney or masonry contractor's job. Many roofers do both or work with a partner."),
            ("Can {brand} ask my leak questions on the phone?",
             "Yes. It asks where and when the leak appears and any recent work, gives your approved advice, books the inspection and puts active leaks through to your phone."),
        ],
    },
    "roofing-permit-hoa-questions": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing permit and HOA questions homeowners ask",
        "title": "Do I need a permit or HOA approval for a new roof? Answering homeowners' questions",
        "description": "How roofers answer permit and HOA questions: when a re-roof needs a permit, who pulls it, inspections, HOA color and material approval, and timing.",
        "related": ["blog/roof-replacement-day-communication", "blog/roofing-estimates-homeowners-accept",
                    "blog/local-roofers-vs-storm-chasers", "blog/questions-customers-ask-roofers"],
        "body": """
<p class="lead">"Do we need a permit?" and "does the HOA have to approve it?" come up on most replacement estimates. A clear
answer shows you're a professional, and explains timing before it becomes a complaint.</p>
<h2>Permits</h2>
<h3>"Do I need a permit for a new roof?"</h3>
<p>In many cities and counties, a full re-roof needs a permit; small repairs often don't. The rules are local, so answer for the
areas you work in and know them well.</p>
<h3>"Who gets it?"</h3>
<p>Usually the roofing contractor pulls the permit and books the inspection. Say that you do; it reassures homeowners that the job
is done to code. A roofer who asks the homeowner to pull the permit themselves is a warning sign.</p>
<h3>"Does it cost extra?"</h3>
<p>Say whether the permit fee is included in your estimate.</p>
<h3>"Will there be an inspection?"</h3>
<p>Often, yes, during or after the job. Explain whether the homeowner needs to be there.</p>
<h2>HOA approval</h2>
<h3>"Does the HOA have to approve my roof?"</h3>
<p>Many HOAs control roof color, material and sometimes brand or style. The homeowner usually submits the request, often with your
product details and samples. Offer to provide those quickly.</p>
<h3>"How long does approval take?"</h3>
<p>It depends on the HOA's board or committee schedule. Build it into your timeline and don't order materials until it's approved.</p>
<h3>"Can the HOA stop a solar-ready or metal roof?"</h3>
<p>Rules vary by HOA and state. Point homeowners to their HOA documents and help them with the application.</p>
<h2>Put it in the estimate</h2>
<p>A line for "permit pulled by us, fee included" and "HOA approval to be obtained by homeowner; we provide product details"
answers both questions before they're asked.</p>
<h2>Answer it on the first call</h2>
<p>{brand} answers permit and HOA questions from your own wording for the areas you cover, asks whether the home is in an HOA (one of
your own questions) and books the estimate.</p>
""",
        "faq": [
            ("Do I need a permit to replace my roof?",
             "In many cities and counties, a full roof replacement needs a permit, while small repairs often don't. Rules are local; your roofer should know them for your area."),
            ("Who pulls the permit for a roof replacement?",
             "Usually the roofing contractor, who also arranges any inspection. Be cautious if a roofer asks you to pull the permit yourself."),
            ("Does my HOA need to approve a new roof?",
             "Many HOAs control roof color, material and style. The homeowner usually submits the request; a good roofer provides the product details and samples."),
            ("Can {brand} answer permit and HOA questions?",
             "Yes. It answers from your own wording for the areas you cover, asks whether the home is in an HOA and books the estimate."),
        ],
    },

    # ---------- roofing business questions, and more for other trades (December 2026) ----------
    "respond-to-negative-roofing-reviews": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "How roofers should respond to negative reviews",
        "title": "How roofing companies should respond to negative reviews (with examples)",
        "description": "How roofers reply to bad Google reviews without making it worse: what to say, what never to say, when a review can be flagged, and how to stop the next one.",
        "related": ["blog/get-more-roofing-reviews", "blog/google-business-profile-for-roofers",
                    "blog/roof-replacement-day-communication", "blog/roofing-seo-local-search"],
        "body": """
<p class="lead">Every roofing company that does enough jobs gets a bad review eventually. Homeowners know that. What they read
closely is your reply: it tells them how you'll treat them if something goes wrong on their roof.</p>
<h2>The rules for every reply</h2>
<ol><li><strong>Reply within a day or two</strong>, after you've calmed down.</li>
<li><strong>Thank them and acknowledge the problem</strong>, even if you disagree with their account.</li>
<li><strong>Keep it short and factual.</strong> Two to four sentences.</li>
<li><strong>Take it offline</strong>: give a name and a direct number.</li>
<li><strong>Never share private details</strong>: their address, invoice amounts, insurance details or what was said in private.</li>
<li><strong>Never argue, blame or threaten.</strong> Future customers are reading, not just the reviewer.</li></ol>
<h2>Examples</h2>
<h3>A real mistake</h3>
<p><em>"Thank you for telling us, Karen, and I'm sorry we left nails in your driveway. That's not our standard. I've spoken to the
crew and I'd like to come by this week to sweep again and check your tires. I'll call you today. – Mike, owner"</em></p>
<h3>A disagreement about price or scope</h3>
<p><em>"Thanks for the feedback. We price every roof after an inspection, and I'm sorry our estimate wasn't what you expected. I'm
happy to go through it line by line. Please call me directly at (303) 555-0100. – Mike"</em></p>
<h3>Missed calls or slow response</h3>
<p><em>"You're right, and I'm sorry. During last week's storm we couldn't answer every call. We've changed how we answer so it
doesn't happen again. If you'd still like an inspection, I'll make sure you're first on the list."</em></p>
<h3>Someone who was never a customer</h3>
<p><em>"We can't find a record of working with you under this name. If we've missed something, please call us so we can look into
it."</em> Then consider flagging it (below).</p>
<h2>When you can ask Google to remove a review</h2>
<p>Google removes reviews that break its policies, such as fake engagement, off-topic content, harassment, or conflicts of interest
(for example, a competitor). It doesn't remove reviews just because they're negative or unfair. Flag policy violations from your
Business Profile, and reply politely in the meantime.</p>
<p>Don't ask customers to sign contracts that stop them reviewing you: in the US, the Consumer Review Fairness Act makes most such
clauses unenforceable.</p>
<h2>Prevent the next one</h2>
<p>Most bad roofing reviews come from three things: unanswered calls, surprises on price or timing, and messy job sites. Answering
every call is the easiest of the three to fix. {brand} answers when you can't, so "they never called me back" stops appearing in
your reviews. And ask every happy customer for a review, so one bad one is surrounded by good ones.</p>
""",
        "faq": [
            ("Should a roofing company respond to bad reviews?",
             "Yes. Reply within a day or two, thank them, acknowledge the issue, keep it short and factual, and offer a direct way to talk. Future customers judge you by the reply."),
            ("Can I get a negative Google review removed?",
             "Only if it breaks Google's policies, for example fake engagement, off-topic content, harassment or a conflict of interest. Reviews aren't removed just for being negative."),
            ("What should I never say in a review reply?",
             "Never share the customer's private details, argue, blame, or threaten. Keep it calm and offer to resolve it offline."),
            ("How can {brand} help with reviews?",
             "It answers every call and chat, so customers aren't left waiting for a callback, a common reason for bad reviews. It doesn't post or reply to reviews."),
        ],
    },
    "should-roofers-charge-for-inspections": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Should roofers charge for roof inspections?",
        "title": "Free or paid? Should roofing companies charge for roof inspections",
        "description": "The case for free and for paid roof inspections, the middle ground most roofers use, and how to explain your inspection policy to homeowners on the phone.",
        "related": ["blog/roof-inspection-checklist", "blog/qualify-roofing-leads-on-the-phone",
                    "blog/roofing-price-questions", "blog/roof-certification-home-sale"],
        "body": """
<p class="lead">"Do you charge for inspections?" is one of the first questions homeowners ask. There's no single right answer,
but there should be a clear one, said the same way on every call.</p>
<h2>The case for free inspections</h2>
<ul><li>Homeowners expect them for replacement and storm-damage estimates.</li>
<li>They remove a barrier to booking, especially when competitors offer them.</li>
<li>Replacement jobs are large enough to cover the cost of the inspections you don't win.</li></ul>
<h2>The case for paid inspections</h2>
<ul><li>Your time and fuel are real costs; free inspections attract people collecting quotes with no intent to buy.</li>
<li>Some work is a service in itself: a detailed report for a home sale, a roof certification, or a leak diagnosis.</li>
<li>A fee signals expertise. Customers who pay tend to value the report.</li></ul>
<h2>The middle ground most roofers use</h2>
<table class="cmp"><thead><tr><th>Type of visit</th><th>Common approach</th></tr></thead><tbody>
<tr><td>Replacement estimate</td><td>Free</td></tr><tr><td>Storm or hail damage inspection</td><td>Free</td></tr>
<tr><td>Leak diagnosis and repair</td><td>Service call fee, often credited if they go ahead</td></tr>
<tr><td>Home-sale inspection or certification letter</td><td>Paid, with a written report</td></tr>
<tr><td>Annual maintenance inspection</td><td>Included in a <a href="/blog/roof-maintenance-plans">maintenance plan</a></td></tr></tbody></table>
<h2>Qualify before you drive</h2>
<p>Whether inspections are free or not, a few questions on the phone save wasted trips: the address (in your area?), what's
happening, the roof's age, whether there's a claim, the timeline and who decides. See
<a href="/blog/qualify-roofing-leads-on-the-phone">qualifying roofing leads on the first call</a>.</p>
<h2>Say it clearly on the phone</h2>
<p><em>"Estimates for a new roof or storm damage are free. For a leak, there's an $X service call, and it comes off the repair if you
go ahead."</em> One sentence, no surprises.</p>
<h2>The same answer every time</h2>
<p>{brand} gives your inspection policy in your words on every call and chat, asks your qualifying questions and books the visit,
so the answer doesn't depend on who picked up.</p>
""",
        "faq": [
            ("Do roofers charge for inspections?",
             "Many give free inspections for replacement and storm-damage estimates and charge for leak diagnosis, home-sale inspections and certification letters, sometimes crediting the fee against the repair."),
            ("Why do some roofers offer free inspections?",
             "Homeowners expect them for replacement estimates, they make booking easier, and replacement jobs are large enough to cover the cost of inspections that don't turn into work."),
            ("How do I avoid wasted roof inspections?",
             "Ask a few qualifying questions first: the address, the problem, the roof's age, any insurance claim, the timeline and who will decide."),
            ("Can {brand} explain my inspection policy?",
             "Yes. It gives your policy in your own words on every call and chat, asks your qualifying questions and books the inspection."),
        ],
    },
    "reduce-roof-inspection-no-shows": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "How to reduce no-shows for roof inspections",
        "title": "How to reduce no-shows and wasted trips for roof inspections",
        "description": "Why homeowners miss roof inspections and estimate appointments, and practical ways roofers cut no-shows: confirmations, arrival windows, decision-makers and fast booking.",
        "related": ["blog/book-roof-inspections-online", "blog/qualify-roofing-leads-on-the-phone",
                    "blog/should-roofers-charge-for-inspections", "blog/how-fast-to-respond-to-leads"],
        "body": """
<p class="lead">Driving 40 minutes to an empty house is one of the most frustrating parts of running a roofing company. Most
no-shows are preventable, and most of the fixes take two minutes.</p>
<h2>Why homeowners don't show</h2>
<ul><li>They booked with three roofers and someone else came first.</li><li>They forgot.</li>
<li>The time didn't really suit them, but they said yes anyway.</li>
<li>Their spouse or co-owner couldn't make it, so they canceled silently.</li>
<li>Booking took days, and by then the urgency had gone.</li></ul>
<h2>Fixes that work</h2>
<ol><li><strong>Book fast.</strong> The sooner the inspection, the less time for someone else to get there first. Offer a slot on
the first call.</li>
<li><strong>Offer two specific times</strong>, and let them choose. People keep appointments they chose.</li>
<li><strong>Confirm the day before</strong>, by text or a quick call, and ask them to reply.</li>
<li><strong>Text when you're on the way</strong> with a realistic arrival time.</li>
<li><strong>Use arrival windows you can keep.</strong> "Between 1 and 3" beats "at 2" when you're late.</li>
<li><strong>Ask who else should be there</strong> for replacement estimates, and book when they can both attend.</li>
<li><strong>Check whether they need to be home.</strong> For a roof-only inspection, sometimes they don't; say so.</li>
<li><strong>Track no-shows by lead source.</strong> Some sources produce far more than others.</li></ol>
<h2>Book the moment they call</h2>
<p>The biggest cause of no-shows is slow booking. {brand} offers real free slots from your Google Calendar on the first call or chat,
at any hour, and asks who else should be at the estimate (one of your own questions). It doesn't send reminder texts, so keep
confirmations in your scheduling tool or do them by hand.</p>
""",
        "faq": [
            ("Why do homeowners miss roof inspection appointments?",
             "Usually because another roofer came first, they forgot, the time didn't really suit them, a co-owner couldn't attend, or booking took too long."),
            ("How do roofers reduce no-shows?",
             "Book quickly, offer two specific times, confirm the day before, text when on the way, use arrival windows you can keep, and make sure decision-makers can attend."),
            ("Does the homeowner need to be home for a roof inspection?",
             "Not always. For an exterior-only inspection many roofers don't need them there, but for replacement estimates it helps to have every decision-maker present."),
            ("Can {brand} send appointment reminders?",
             "No, it doesn't send reminder texts. It books inspections into free slots in your Google Calendar on the first call or chat, which cuts the delay that causes many no-shows."),
        ],
    },
    "water-heater-replacement-questions": {
        "date": NEW3, "topic": "trades",
        "seo_title": "Water heater questions customers ask plumbers",
        "title": "Water heater questions customers ask plumbers, and answers that book the job",
        "description": "What homeowners ask plumbers about water heaters: repair or replace, tank vs tankless, lifespan, cost, leaks and install timing, with answers that win the job.",
        "related": ["industry/plumbers", "blog/plumbing-price-questions-on-the-phone", "blog/plumbing-emergency-call-triage",
                    "blog/how-plumbers-get-more-calls"],
        "body": """
<p class="lead">"No hot water" is one of the most common plumbing calls, and a water heater replacement is often one of the best
jobs of the week. The plumber who answers clearly, and can come soon, usually gets it.</p>
<h2>"Should I repair or replace it?"</h2>
<p>Explain the factors: a tank water heater commonly lasts somewhere around 8 to 12 years, depending on the water and maintenance. A
failed element, thermostat or igniter on a younger unit is usually worth repairing. A tank leaking from the bottom, or an old unit
with repeated problems, usually needs replacing.</p>
<h2>"Is it an emergency?"</h2>
<ul><li><strong>Leaking heavily</strong>: turn off the cold water supply to the heater and its power or gas, if they know how. Same day.</li>
<li><strong>Gas smell</strong>: leave the house and call the gas utility from outside, first.</li>
<li><strong>No hot water, no leak</strong>: same day or next day. Check the breaker (electric) or pilot light (gas) if safe.</li></ul>
<h2>"Tank or tankless?"</h2>
<table class="cmp"><thead><tr><th></th><th>Tank</th><th>Tankless</th></tr></thead><tbody>
<tr><td>Upfront cost</td><td>Lower</td><td>Higher, more if gas lines or venting change</td></tr>
<tr><td>Hot water</td><td>Limited to the tank size</td><td>Continuous, limited by flow rate</td></tr>
<tr><td>Space</td><td>Larger</td><td>Wall-mounted, compact</td></tr>
<tr><td>Lifespan</td><td>Shorter</td><td>Often longer, with maintenance</td></tr></tbody></table>
<h2>"How much will it cost?"</h2>
<p>Give a range for a like-for-like replacement of a standard tank, including removal of the old one, and say what adds to it: moving
the location, code upgrades (such as an expansion tank or venting), permits and switching to tankless.</p>
<h2>"How soon can you install it?"</h2>
<p>Nobody wants cold showers for a week. If you stock common sizes and can install the same or next day, say so: it wins the job.</p>
<h2>Take these details</h2>
<p>Gas or electric, tank size (on the label), age, where it's located, whether it's leaking, and a photo of the label if they can.</p>
<h2>Answer while you're under a sink</h2>
<p>{brand} answers water heater calls from your prices and wording, asks whether it's leaking, gas or electric, size and age, gives
your approved safety steps, books the visit and puts heavy leaks through to you.</p>
""",
        "faq": [
            ("How long does a water heater last?",
             "A tank water heater commonly lasts around 8 to 12 years, depending on water quality and maintenance. Tankless units often last longer with regular servicing."),
            ("Should I repair or replace my water heater?",
             "Repair a younger unit with a failed part such as an element, thermostat or igniter. Replace a tank that's leaking from the bottom or an older unit with repeated problems."),
            ("Is a leaking water heater an emergency?",
             "A heavy leak needs attention the same day: turn off the cold water supply and the power or gas if you know how. A gas smell means leaving the house and calling the gas utility from outside."),
            ("Can {brand} answer water heater calls for my plumbing business?",
             "Yes. It answers from your prices and wording, asks your questions (gas or electric, size, age, leaking), gives your safety advice, books the visit and puts heavy leaks through to you."),
        ],
    },
    "sewer-line-drain-questions": {
        "date": NEW3, "topic": "trades",
        "seo_title": "Sewer line and drain questions plumbers get asked",
        "title": "Sewer line and main drain questions: what plumbers should ask on the phone",
        "description": "How plumbers handle sewer and main drain calls: signs of a main line problem, camera inspections, hydro jetting vs snaking, who owns the line, and what to tell customers.",
        "related": ["industry/plumbers", "blog/plumbing-emergency-call-triage", "blog/plumbing-price-questions-on-the-phone",
                    "blog/water-heater-replacement-questions"],
        "body": """
<p class="lead">A slow sink is a small job. Several slow drains and gurgling toilets usually mean the main line, which is a bigger
job and often urgent. A few questions on the phone tell you which you're dealing with.</p>
<h2>Questions that point to the main line</h2>
<ul><li>Is more than one drain slow or backing up?</li>
<li>Does water come up in the shower or floor drain when the toilet is flushed or the washing machine drains?</li>
<li>Gurgling from toilets or drains?</li><li>Any sewage smell, or wet patches in the yard?</li>
<li>Is it an older home, or are there big trees near the sewer line?</li>
<li>Has this happened before? When was the line last cleaned or inspected?</li></ul>
<h2>What to tell them right away</h2>
<p>If sewage is backing up, stop running water and flushing until the line is cleared, and keep people and pets away from it.
That's urgent: see our <a href="/blog/plumbing-emergency-call-triage">plumbing triage guide</a>.</p>
<h2>Explaining the options</h2>
<ul><li><strong>Snaking (cabling)</strong> clears a blockage. Often the first step.</li>
<li><strong>Camera inspection</strong> shows what's actually wrong: roots, a belly, a collapse, grease. Worth it for repeat problems.</li>
<li><strong>Hydro jetting</strong> cleans the pipe walls more thoroughly, for grease and roots, where the pipe is sound.</li>
<li><strong>Repair or replacement</strong>, including trenchless options, when the pipe is broken.</li></ul>
<h2>"Is it my pipe or the city's?"</h2>
<p>Homeowners are usually responsible for the line from the house out to a point set by the city or utility, often the main or the
property line. The rules vary, so tell them to check with their city and explain what you'll find with a camera.</p>
<h2>Pricing on the phone</h2>
<p>Give your price for clearing a main line and for a camera inspection, and explain that repairs are quoted after seeing the
footage. Mention any after-hours rate.</p>
<h2>Answering drain calls consistently</h2>
<p>{brand} asks your main-line questions, tells customers with a backup to stop using water, gives your prices for clearing and
camera inspections, books routine calls and puts sewage backups through to you.</p>
""",
        "faq": [
            ("How do I know if my main sewer line is clogged?",
             "Several slow or backed-up drains, water coming up in the shower or floor drain when you flush or run the washer, gurgling, sewage smells or wet patches in the yard all point to the main line."),
            ("What is a sewer camera inspection?",
             "A plumber runs a waterproof camera through the line to see the problem, such as roots, a sag, grease or a collapse, before recommending a repair."),
            ("Who is responsible for the sewer line to my house?",
             "Usually the homeowner, from the house out to a point set by the city, often the main or the property line. Rules vary, so check with your city."),
            ("Can {brand} handle sewer and drain calls?",
             "Yes. It asks your questions, tells customers with a backup to stop using water, gives your prices, books routine visits and puts sewage backups through to you."),
        ],
    },
    "heat-pump-questions-hvac": {
        "date": NEW3, "topic": "trades",
        "seo_title": "Heat pump questions homeowners ask HVAC companies",
        "title": "Heat pump questions homeowners ask HVAC companies, answered",
        "description": "What homeowners ask before buying a heat pump: cold-climate performance, backup heat, sizing, cost, noise and incentives, and how HVAC companies can answer clearly.",
        "related": ["industry/hvac", "blog/hvac-no-heat-no-cool-call-script", "blog/hvac-maintenance-agreements",
                    "blog/hvac-seasonal-call-rush"],
        "body": """
<p class="lead">Heat pump inquiries keep growing, and the homeowners asking have usually read a lot online, not all of it right.
Clear, honest answers on the first call earn the in-home estimate.</p>
<h2>"Do heat pumps work in cold weather?"</h2>
<p>Modern cold-climate heat pumps keep heating well below freezing, though efficiency drops as temperatures fall. In very cold
areas, many systems include backup heat (electric strips or a furnace in a dual-fuel setup). Explain what you'd recommend for your
climate.</p>
<h2>"Will it replace my furnace and AC?"</h2>
<p>A heat pump both heats and cools. Some homes replace both; others keep the furnace as backup. Explain both options.</p>
<h2>"What size do I need?"</h2>
<p>Not the same as the old system, necessarily. A proper load calculation (often called Manual J) looks at the home's size,
insulation, windows and climate. Oversized systems cost more and can run less comfortably.</p>
<h2>"How much does it cost?"</h2>
<p>Give your ranges for common setups (ducted, ductless mini-split, single zone, multi-zone) and explain what moves the price:
ductwork changes, electrical upgrades and backup heat.</p>
<h2>"Are there rebates or tax credits?"</h2>
<p>Incentives change often and vary by state and utility. Point customers to their utility and current government sources, and
mention any rebates you help with, rather than promising a figure.</p>
<h2>"Is it noisy? Why is there steam outside?"</h2>
<p>Outdoor units are generally quiet. In winter, a heat pump periodically runs a defrost cycle, which can release steam and a
whooshing sound. It's normal; telling customers in advance saves worried calls.</p>
<h2>"Will my electricity bill go up?"</h2>
<p>Usually it rises while gas or oil bills fall. The overall effect depends on local energy prices and the old system. Be honest.</p>
<h2>Take these details</h2>
<p>Home size, current heating and cooling system and age, fuel type, ductwork or not, electrical panel size, and what they want to
achieve (lower bills, cooling, replacing an old furnace).</p>
<h2>Answer the research questions in the evening</h2>
<p>{brand} answers heat pump questions on your website and phone in your own words, asks your qualifying questions and books the
in-home estimate.</p>
""",
        "faq": [
            ("Do heat pumps work in cold climates?",
             "Modern cold-climate heat pumps keep heating well below freezing, though efficiency drops as it gets colder. Many systems in very cold areas include backup heat."),
            ("What size heat pump do I need?",
             "It should be based on a load calculation (often called Manual J) that considers the home's size, insulation, windows and climate, not just the old system's size."),
            ("Why is my heat pump steaming in winter?",
             "It's usually the defrost cycle, which melts frost from the outdoor coil. Steam and a whooshing sound during defrost are normal."),
            ("Can {brand} answer heat pump questions for my HVAC company?",
             "Yes. It answers in your own words from approved answers, asks your qualifying questions and books the in-home estimate."),
        ],
    },
    "electrical-panel-upgrade-questions": {
        "date": NEW3, "topic": "trades",
        "seo_title": "Electrical panel upgrade questions, answered",
        "title": "Electrical panel upgrade questions customers ask electricians",
        "description": "What homeowners ask about electrical panel upgrades: when they're needed, 100 vs 200 amps, cost, permits, utility coordination and how long the power is off.",
        "related": ["industry/electricians", "blog/ev-charger-installation-questions", "blog/how-electricians-get-more-leads",
                    "blog/electrical-emergency-calls"],
        "body": """
<p class="lead">Panel upgrades often come up because of something else: an EV charger, a heat pump, a remodel, an insurance
company or a home inspection. Customers want to know whether they really need one and what it involves.</p>
<h2>"Do I need a panel upgrade?"</h2>
<p>Common reasons: adding big loads (EV charger, heat pump, electric range, hot tub), breakers that trip often, a panel that's full,
an old or damaged panel, signs of overheating, or an insurer or inspector asking about an older panel model. A load calculation
tells you whether the existing service can handle what they're adding; sometimes a load management device avoids an upgrade.</p>
<h2>"100 or 200 amps?"</h2>
<p>Many older homes have 100-amp service. 200 amps is common for homes adding EV chargers, heat pumps or major appliances. Recommend
based on the load calculation, not by default.</p>
<h2>"How much does it cost?"</h2>
<p>Give your range for a straightforward panel swap and explain what adds to it: a service upgrade from the utility, a new meter
base, moving the panel, grounding and bonding updates, and permit fees.</p>
<h2>"Do I need a permit?"</h2>
<p>Almost always, with an inspection. Say that you pull the permit and arrange it.</p>
<h2>"How long will the power be off?"</h2>
<p>Often most of a working day for a panel swap. A service upgrade needs the utility to disconnect and reconnect, which affects
scheduling. Tell customers to plan around refrigerators, medical equipment and working from home.</p>
<h2>Take these details</h2>
<p>Current panel amperage and brand (from the label), age of the home, what they're adding, any tripping or warm breakers, and a
photo of the panel with the door open, if they can send one.</p>
<h2>Answer the question behind the question</h2>
<p>{brand} answers panel upgrade questions on your website and phone in your own words, asks what they're adding and the panel's
size, gives your ranges and books the estimate. Signs of overheating or burning smells are treated as urgent and sent to you.</p>
""",
        "faq": [
            ("When do I need an electrical panel upgrade?",
             "Often when adding big loads such as an EV charger or heat pump, when the panel is full or old, breakers trip often, there are signs of overheating, or an insurer or inspector raises concerns. A load calculation shows whether it's needed."),
            ("Do I need 200 amp service?",
             "Many homes adding EV chargers, heat pumps or major electric appliances move to 200 amps, but a load calculation should decide it. Sometimes a load management device avoids an upgrade."),
            ("Does a panel upgrade need a permit?",
             "Almost always, followed by an inspection. A licensed electrician usually pulls the permit and arranges the inspection."),
            ("Can {brand} answer panel upgrade questions?",
             "Yes. It answers in your words, asks what the customer is adding and their panel size, gives your price ranges, books estimates and sends urgent signs like burning smells to you."),
        ],
    },
    "salon-cancellation-policy-wording": {
        "date": NEW3, "topic": "appointments",
        "seo_title": "Salon cancellation policy: wording that works",
        "title": "Salon cancellation and deposit policy: wording that clients accept",
        "description": "How to write a salon cancellation, no-show and deposit policy clients understand and accept, with example wording, where to show it and how to enforce it kindly.",
        "related": ["industry/salons", "blog/salon-late-night-bookings-no-shows", "blog/salon-questions-before-booking",
                    "blog/salon-answer-phone-while-with-client"],
        "body": """
<p class="lead">A cancellation policy protects your time, but only if clients know about it before they book and it's enforced
consistently. The wording matters as much as the rules.</p>
<h2>What a good policy covers</h2>
<ul><li><strong>Notice period</strong>: often 24 or 48 hours to cancel or reschedule without a charge.</li>
<li><strong>Late cancellations and no-shows</strong>: what's charged (a percentage, the deposit, or the full service).</li>
<li><strong>Deposits</strong>: which services need one, how much, and when it's refunded or applied.</li>
<li><strong>Running late</strong>: how late is too late before the appointment is shortened or rescheduled.</li>
<li><strong>Exceptions</strong>: emergencies, illness. Decide how you'll handle them.</li></ul>
<h2>Example wording</h2>
<p><em>"We love seeing you, and we keep your time just for you. If you need to cancel or move your appointment, please let us know at
least 24 hours before. Cancellations with less notice, and missed appointments, are charged 50% of the service. Color and extension
appointments need a $30 deposit when booking, which comes off your bill on the day. If you're running more than 15 minutes late, we
may need to shorten or move your appointment."</em></p>
<p>Warm, short, specific. Adjust the numbers to yours.</p>
<h2>Where to show it</h2>
<ul><li>On your booking page, with a checkbox to accept.</li><li>In the confirmation and reminder messages.</li>
<li>On your website and Instagram highlights.</li><li>Said once on the phone when booking a new client.</li></ul>
<h2>Enforcing it kindly</h2>
<ul><li>Apply it the same way to everyone, or it stops meaning anything.</li>
<li>Waive it once for a loyal client with a genuine emergency, and say you're doing so.</li>
<li>Offer a reschedule before charging.</li><li>Fill gaps from a waiting list.</li></ul>
<h2>Tell every client before they book</h2>
<p>{brand} explains your cancellation, deposit and lateness policy in your own words when clients ask or book, on your website chat
and phone. It doesn't take deposits or charge cards, so keep those in your booking system.</p>
""",
        "faq": [
            ("What is a fair salon cancellation policy?",
             "Many salons ask for 24 or 48 hours' notice, charge a percentage or a deposit for late cancellations and no-shows, and require deposits for long services. Make it clear before booking and apply it consistently."),
            ("Should salons take deposits?",
             "Deposits for long or high-value services, such as color or extensions, reduce no-shows. Say how much, for which services, and when they're refunded or applied."),
            ("How do I tell clients about my cancellation policy?",
             "Show it on your booking page with a checkbox, in confirmations and reminders, on your website and social media, and mention it when booking new clients by phone."),
            ("Can {brand} explain my salon's cancellation policy?",
             "Yes. It explains your cancellation, deposit and lateness policy in your own words. It doesn't take deposits; keep those in your booking system."),
        ],
    },

    # ---------- dental, barbers, local marketing for roofers, US call recording (December 2026) ----------
    "dental-cancellations-no-shows": {
        "date": NEW3, "topic": "appointments",
        "seo_title": "How dental practices reduce no-shows and cancellations",
        "title": "How dental practices reduce no-shows and last-minute cancellations",
        "description": "Why dental patients miss appointments, and practical ways practices cut no-shows: confirmations, easy rescheduling, a short-notice list, policies and filling gaps quickly.",
        "related": ["industry/dentists", "blog/dental-new-patient-phone-calls", "blog/dental-practice-missed-calls",
                    "blog/dental-membership-plan-questions"],
        "body": """
<p class="lead">An empty chair is lost income that can't be recovered, and hygiene schedules are hit hardest. Most no-shows aren't
patients who don't care; they forgot, couldn't get through to reschedule, or booked months ago and their week changed.</p>
<h2>Why patients miss appointments</h2>
<ul><li>Recall appointments booked six months ahead and forgotten.</li>
<li>They wanted to reschedule but couldn't get through on the phone.</li>
<li>Worry about cost or treatment.</li><li>Work, childcare or transport problems on the day.</li></ul>
<h2>What works</h2>
<ol><li><strong>Confirm in advance</strong>, typically a few days before and again the day before, by text or email, with a way to
confirm or reschedule in one reply. Most practice management systems can automate this.</li>
<li><strong>Make rescheduling easier than not showing up.</strong> If changing an appointment means waiting on hold, some patients
simply don't come.</li>
<li><strong>Keep a short-notice list</strong> of patients who'd like an earlier slot, and call them when a gap opens.</li>
<li><strong>Talk about cost before the visit</strong>, so worry about the bill doesn't become a quiet no-show.</li>
<li><strong>Have a clear, kind policy</strong> for repeated no-shows, explained when booking, and apply it consistently.</li>
<li><strong>Track no-shows</strong> by appointment type, day and time. Patterns tell you where to focus.</li></ol>
<h2>Answer the calls that prevent no-shows</h2>
<p>A patient who calls at 7pm to move tomorrow's appointment and can't get through is a likely no-show. {brand} answers your website
chat and calls your team can't reach, takes reschedule and cancellation requests with the patient's preferred times for your team to
confirm, and answers practical questions like parking, hours and fees. It doesn't give clinical advice, send reminders or connect to
practice management software, and it isn't HIPAA compliant: see <a href="/blog/ai-receptionist-dental-hipaa">what that means for a
dental practice</a>.</p>
""",
        "faq": [
            ("How can a dental office reduce no-shows?",
             "Confirm appointments a few days ahead and the day before, make rescheduling easy, keep a short-notice list to fill gaps, discuss costs in advance, apply a clear policy consistently and track patterns."),
            ("Why do dental patients miss appointments?",
             "Most often they forget recall appointments booked months ahead, can't get through to reschedule, worry about cost or treatment, or have problems with work, childcare or transport on the day."),
            ("Should dental practices charge for missed appointments?",
             "Some do, especially for repeated no-shows or long appointments. Explain the policy when booking, apply it consistently, and check any rules that apply to insured or public patients."),
            ("Can {brand} take dental reschedule requests?",
             "It can take reschedule and cancellation requests with preferred times for your team to confirm, and answer practical questions. It doesn't send reminders, give clinical advice or connect to practice software, and it isn't HIPAA compliant."),
        ],
    },
    "dental-membership-plan-questions": {
        "date": NEW3, "topic": "appointments",
        "seo_title": "Dental membership plans: questions patients ask",
        "title": "In-house dental membership plans: the questions uninsured patients ask",
        "description": "How dental practices explain in-house membership plans to uninsured patients: what's included, how it differs from insurance, pricing and answers that lead to bookings.",
        "related": ["industry/dentists", "blog/dental-new-patient-phone-calls", "blog/dental-cancellations-no-shows",
                    "blog/hvac-maintenance-agreements"],
        "body": """
<p class="lead">"I don't have insurance. How much is a cleaning?" is one of the most common calls to a dental office, and one of the
easiest to lose. An in-house membership plan, explained clearly, turns that caller into a patient who comes back twice a year.</p>
<h2>What patients ask, and clear answers</h2>
<h3>"What is it?"</h3>
<p><em>"It's our own plan for patients without dental insurance. You pay a yearly or monthly fee, and your cleanings, exams and
X-rays for the year are included, with a discount on other treatment."</em></p>
<h3>"Is it insurance?"</h3>
<p>No, and say so clearly: it's an agreement with your practice, not an insurance policy. It only works at your practice, and there
are usually no deductibles, waiting periods or annual maximums.</p>
<h3>"What does it cost, and what's included?"</h3>
<p>Give the price and a short list: number of cleanings and exams, which X-rays, and the discount on other treatment. Compare it with
paying for the same visits without the plan, so the value is obvious.</p>
<h3>"Can I use it right away?"</h3>
<p>Explain when benefits start and whether there's any minimum term.</p>
<h3>"What if I need a crown or a root canal?"</h3>
<p>Explain the discount and any payment options for larger treatment.</p>
<h3>"Can my family join?"</h3>
<p>Say whether there are child, adult or family prices.</p>
<h2>Put it everywhere uninsured patients look</h2>
<p>A clear plan page on your website, a mention on the new-patients page, and the same one-sentence explanation from whoever answers
the phone. Uninsured patients often shop on price late in the evening.</p>
<h2>Answer the evening price shoppers</h2>
<p>{brand} explains your membership plan, price and what's included in your own words on your website chat and the calls your team
can't reach, and takes booking requests for your team to confirm. It doesn't take payments or enroll patients, and it isn't HIPAA
compliant.</p>
""",
        "faq": [
            ("What is an in-house dental membership plan?",
             "A practice's own plan for patients without insurance: a yearly or monthly fee covers routine cleanings, exams and X-rays, usually with a discount on other treatment. It's an agreement with the practice, not insurance."),
            ("Is a dental membership plan better than insurance?",
             "It depends on the patient. Membership plans often have no deductibles, waiting periods or annual maximums, but only work at that practice. Compare what each covers for your likely needs."),
            ("How should a dental office explain its membership plan?",
             "In one or two sentences: what it costs, what's included, the discount on other treatment, and how it compares with paying per visit. Use the same wording on the website and the phone."),
            ("Can {brand} explain my dental membership plan?",
             "Yes. It explains your plan in your own words and takes booking requests. It doesn't take payments or enroll patients, and it isn't HIPAA compliant."),
        ],
    },
    "barbershop-phone-calls-walk-ins": {
        "date": NEW3, "topic": "appointments",
        "seo_title": "Barbershops: phone calls, walk-ins and bookings",
        "title": "Barbershops: handling phone calls, walk-ins and bookings without stopping the clippers",
        "description": "How barbershops answer \"how long's the wait?\" and booking calls without stopping mid-cut: walk-in vs appointment policies, online booking, and covering missed calls.",
        "related": ["industry/salons", "blog/salon-answer-phone-while-with-client", "blog/salon-cancellation-policy-wording",
                    "blog/salon-questions-before-booking"],
        "body": """
<p class="lead">In a busy barbershop the phone rings mid-fade: "Are you open?", "How long's the wait?", "Can I get in at 4?"
Stopping to answer slows the cut; ignoring it loses the customer. Here's how to handle it.</p>
<h2>Decide: walk-ins, appointments or both</h2>
<table class="cmp"><thead><tr><th>Model</th><th>Works well when</th><th>Watch out for</th></tr></thead><tbody>
<tr><td>Walk-ins only</td><td>High traffic, quick cuts</td><td>Unpredictable waits; customers leave</td></tr>
<tr><td>Appointments only</td><td>Regulars, longer services</td><td>Empty chairs when people don't show</td></tr>
<tr><td>Both</td><td>Most shops</td><td>Be clear which barbers and times take walk-ins</td></tr></tbody></table>
<h2>The questions callers ask most</h2>
<ul><li><strong>"Are you open now?"</strong> Keep your Google hours exactly right, including holidays.</li>
<li><strong>"How long is the wait?"</strong> Give an honest estimate, or point to a live waitlist if you use one.</li>
<li><strong>"Can I book with a specific barber?"</strong> Link each barber's booking page.</li>
<li><strong>"How much is a fade / beard trim / kids' cut?"</strong> Put prices on your website, Google profile and wall.</li>
<li><strong>"Do you take cards?"</strong> and <strong>"Is there parking?"</strong></li></ul>
<h2>Cut the calls you don't need</h2>
<ul><li>Online booking linked from Instagram, Google and your website.</li>
<li>Prices and hours everywhere a customer looks.</li>
<li>A short voicemail greeting that says how to book online.</li></ul>
<h2>Answer the rest without stopping</h2>
<p>{brand} answers calls and website chats while you're cutting: it gives your prices, hours and walk-in policy, books appointments
into free slots in your Google Calendar or takes the request, and passes anything else to you. It can't see a live waitlist, so it
gives the general guidance you set, like "weekday mornings are quietest". It doesn't take payments.</p>
""",
        "faq": [
            ("Should a barbershop take walk-ins or appointments?",
             "Many do both, with clear rules about which barbers and times take walk-ins. Walk-ins suit busy shops with quick cuts; appointments suit regulars and longer services."),
            ("How can barbers answer the phone while cutting?",
             "Reduce calls with online booking and visible prices and hours, keep voicemail short, and forward the rest to someone or something that can answer questions and book, such as an AI receptionist."),
            ("What should a barbershop voicemail say?",
             "Keep it under 15 seconds: your shop name, your hours and how to book online, and that you'll call back if they leave a message."),
            ("Can {brand} book barbershop appointments?",
             "Yes. It answers questions about prices, hours and walk-ins and books into free slots in your Google Calendar. It can't see a live waitlist and doesn't take payments."),
        ],
    },
    "nextdoor-marketing-roofers": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Nextdoor for roofers: getting recommended",
        "title": "Nextdoor for roofing companies: how to get recommended by neighbors",
        "description": "How roofing companies use Nextdoor to get recommended: a complete business page, earning recommendations, posting helpfully, and answering the neighbors who reach out.",
        "related": ["blog/roofing-referral-program", "blog/roofing-social-media-what-to-post",
                    "blog/get-more-roofing-reviews", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">"Can anyone recommend a good roofer?" is one of the most common posts on Nextdoor after a storm. The roofer who
gets named in the replies, by real neighbors, often gets the job without competing on price.</p>
<h2>Set up your business page</h2>
<ul><li>Claim or create your free business page with your real name, service area, phone number and website.</li>
<li>Add photos of real jobs and your crew.</li><li>Describe what you do in plain words: repairs, replacements, storm damage, gutters.</li></ul>
<h2>Earn recommendations</h2>
<p>Recommendations from neighbors are what make Nextdoor work. After each job, ask happy customers who use Nextdoor to recommend you
there, just as you'd ask for a Google review. Make it easy with a direct link.</p>
<h2>Be helpful, not salesy</h2>
<ul><li>Reply to "who's a good roofer?" posts only where the platform's rules allow businesses to, and keep it short: who you
are, the area you cover, how to reach you.</li>
<li>Share genuinely useful posts: after a hailstorm, how to spot damage from the ground and why not to climb up; before winter, a
reminder to clear gutters.</li>
<li>Never use fear or pressure, and never pose as a neighbor to recommend yourself.</li></ul>
<h2>Consider paid options carefully</h2>
<p>Nextdoor offers paid local ads. Try a small budget in one area, track the calls, and compare the cost per job with your other
sources.</p>
<h2>Answer fast when neighbors call</h2>
<p>A neighbor's recommendation only works if you pick up. {brand} answers your calls and website chats when you're on a roof, asks how
they heard about you (so you can thank the neighbor who recommended you), and books the inspection.</p>
""",
        "faq": [
            ("Is Nextdoor good for roofing companies?",
             "It can be, especially after storms when neighbors ask for recommendations. Recommendations from real customers are what bring work."),
            ("How do I get recommended on Nextdoor?",
             "Do good work and ask happy customers who use Nextdoor to recommend your business page, the same way you'd ask for a Google review."),
            ("Should roofers advertise on Nextdoor?",
             "Paid local ads can work. Start with a small budget in one area, track the calls and jobs, and compare the cost with your other lead sources."),
            ("Can {brand} tell me which leads came from Nextdoor?",
             "Yes. Add 'How did you hear about us?' as one of your own questions, and the answer arrives with each lead."),
        ],
    },
    "roofing-truck-wraps-yard-signs": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Yard signs and truck wraps for roofers",
        "title": "Yard signs, truck wraps and door hangers: offline marketing that still works for roofers",
        "description": "How roofing companies get calls from yard signs, truck lettering and door hangers: what to put on them, where they work best, and how to track the calls they bring.",
        "related": ["blog/roofing-referral-program", "blog/nextdoor-marketing-roofers",
                    "blog/track-roofing-leads", "blog/how-roofers-get-more-leads"],
        "body": """
<p class="lead">Roofing is local and visible. A new roof, a yard sign and a lettered truck parked outside for two days are seen by
every neighbor on the street, the people most likely to need a roofer soon.</p>
<h2>Yard signs</h2>
<ul><li>Ask permission to place one during the job and for a week or two after.</li>
<li>Keep it readable from a moving car: your name, "Roofing", your phone number and one short line ("Free roof inspections").</li>
<li>Check HOA and local rules on signs.</li>
<li>Collect them afterward; a faded sign left for months looks careless.</li></ul>
<h2>Truck lettering and wraps</h2>
<ul><li>Name, what you do, phone number and website, readable at a glance.</li>
<li>Your license number if your state expects it on vehicles.</li>
<li>Keep the truck clean and parked considerately: it's a moving billboard for how you work.</li></ul>
<h2>Door hangers, the respectful way</h2>
<p>After finishing a job, leave a short note on the neighbors' doors: "We've just replaced the roof at number 14. If you'd like a free
check of yours while we're in the area, call…" Keep it honest. No fake "storm damage notices", no pressure, and follow local rules
on solicitation.</p>
<h2>Make every sign answerable</h2>
<p>A neighbor reading your sign on a Saturday evening calls once. If nobody answers, the sign worked for a competitor. {brand} answers
every call your signs bring in, at any hour, answers from your prices and service area and books the inspection.</p>
<h2>Track what works</h2>
<p>Ask every caller how they heard about you, or use a separate phone number on signs. After a few months you'll know whether signs,
trucks or door hangers bring jobs.</p>
""",
        "faq": [
            ("Do yard signs work for roofing companies?",
             "Often, yes: neighbors who see a new roof and your sign are likely customers. Ask the homeowner's permission, keep the sign readable from a car and remove it after a week or two."),
            ("What should be on a roofing truck wrap?",
             "Your business name, that you do roofing, your phone number and website, and your license number where expected, all readable at a glance."),
            ("Are door hangers OK for roofers?",
             "Done respectfully after a nearby job, they work well. Keep them honest, avoid fake 'storm damage notices', and follow local solicitation rules."),
            ("How do I track calls from yard signs?",
             "Ask every caller how they heard about you, or use a separate number on signs. {brand} can ask the question for you and include the answer with each lead."),
        ],
    },
    "us-call-recording-consent-ai-receptionist": {
        "date": NEW3, "topic": "start",
        "seo_title": "Call recording consent in the US: AI receptionists",
        "title": "Recording customer calls in the US: consent rules for small businesses using an AI receptionist",
        "description": "What US small businesses should know about recording calls: one-party vs all-party consent states, telling callers up front, and how AI receptionists handle it.",
        "related": ["blog/uk-ai-call-recording-gdpr-small-business", "blog/will-callers-know-its-ai",
                    "blog/questions-to-ask-before-buying-ai-receptionist", "blog/what-is-an-ai-receptionist"],
        "body": """
<p class="lead">Most AI receptionists record and transcribe calls, so you can check what was said. In the US, recording phone calls
is governed by federal and state law. Here's a plain-English overview. It isn't legal advice: check your own state's rules.</p>
<h2>One-party and all-party consent</h2>
<ul><li><strong>Federal law</strong> and most states use <strong>one-party consent</strong>: a call can be recorded if one person on
the call agrees.</li>
<li><strong>A minority of states</strong>, including California, Florida, Pennsylvania and Washington, require the consent of
<strong>everyone</strong> on the call, often called all-party or two-party consent.</li>
<li>When a call crosses state lines, the stricter rule may apply. Many businesses simply follow the strictest standard everywhere.</li></ul>
<h2>The simple, safe approach: tell callers first</h2>
<p>A short notice at the start ("This call may be recorded") lets callers decide whether to continue, which is how businesses
generally get consent in all-party states. It's also just good manners.</p>
<h2>Say it's an AI, too</h2>
<p>Callers deserve to know when they're talking to an AI. Some states have rules about disclosing AI or bots in certain situations,
and disclosure builds trust anyway. A good AI receptionist introduces itself as a virtual assistant and never claims to be a
person.</p>
<h2>Keep recordings safe</h2>
<ul><li>Limit who on your team can listen to recordings.</li>
<li>Don't collect what you don't need, such as card numbers by voice.</li>
<li>Delete recordings you no longer need, and honor deletion requests.</li></ul>
<h2>How {brand} handles it</h2>
<p>Calls are recorded, and phone callers hear a short notice first. {brand} introduces itself as your business's virtual
assistant and says plainly that it's an AI if asked. Recordings and transcripts are in your dashboard, seen only by your team, and you
can ask us to delete your data. It doesn't take card payments. In the UK, see our
<a href="/blog/uk-ai-call-recording-gdpr-small-business">UK GDPR and call recording guide</a>.</p>
""",
        "faq": [
            ("Is it legal to record business phone calls in the US?",
             "Generally yes, with consent. Federal law and most states require one party's consent; some states, including California, Florida, Pennsylvania and Washington, require everyone's consent. Telling callers at the start is the usual approach."),
            ("What are two-party consent states?",
             "States that require everyone on a call to consent to recording, also called all-party consent states. California, Florida, Pennsylvania and Washington are among them; check your state's current law."),
            ("Do I have to tell callers they're talking to an AI?",
             "It's good practice, and some states have rules about disclosing bots in certain situations. {brand} introduces itself as a virtual assistant and says it's an AI if asked."),
            ("Does {brand} tell callers the call is recorded?",
             "Yes. Phone callers hear a short recording notice first, and recordings and transcripts are only seen by your team."),
        ],
    },

    # ---------- the roofing question hub: what roofers ask about answering services and AI receptionists ----------
    "roofing-answering-service-faq": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing answering service & AI receptionist FAQ",
        "title": "Answering service and AI receptionist for roofers: 40 questions roofing companies ask, answered",
        "description": "Straight answers to the questions roofing contractors ask about AI receptionists and answering services: leaks, storms, quotes, inspections, cost, setup and data.",
        "related": ["industry/roofers", "blog/roofing-answering-service-vs-ai-receptionist", "blog/answering-service-for-roofers",
                    "blog/ai-receptionist-for-small-roofing-company"],
        "body": """
<p class="lead">These are the questions roofing company owners ask us most, before and after they sign up, with short, direct
answers. Where {brand} can't do something yet, we say so. If your question isn't here, ask the assistant on this page: it's
{brand}, answering for us.</p>
<p><strong>In one sentence:</strong> {brand} is an AI receptionist and 24/7 answering service for roofing companies. It answers
your calls and website chats, quotes from your own price ranges, checks the customer is in your service area, books roof inspections
into your calendar and puts active leaks and storm damage straight through to your phone.</p>
""",
        "faq_groups": [
            ("What it is and how it works for roofers", [
                ("What is an AI receptionist for roofing companies?",
                 "An AI receptionist answers a roofing company's phone calls and website chats automatically, 24/7. {brand} is one built for roofers: it answers questions from the company's own approved information, takes the details of every lead, books roof inspections and sends urgent leaks to the roofer's phone."),
                ("How is {brand} different from a regular answering service for roofers?",
                 "A traditional answering service puts operators on your phones, usually working from a script and taking messages. {brand} answers every call and chat at once, gives your actual price ranges and service area, books inspections into your calendar, and costs a fixed monthly price rather than per minute."),
                ("Does {brand} know about roofing, or is it a general chatbot?",
                 "{brand} was built for roofing companies first. It understands roofing calls such as leaks, storm and hail damage, repairs, replacements, gutters, flashing and inspections, and it treats active leaks as urgent. It answers about your business from the information you approve."),
                ("Will homeowners know they're talking to an AI?",
                 "{brand} introduces itself as your company's virtual assistant and never pretends to be a person. If a homeowner asks whether it's an AI, it says yes, and anyone who wants a person is handed to your team."),
                ("Which roofing companies is {brand} for?",
                 "Residential and commercial roofing contractors, gutter companies and exterior contractors in the US and UK, from owner-operators who are on roofs all day to companies with an office team. It suits any roofer who misses calls when busy, after hours or during storms."),
                ("Does {brand} work for gutter companies?",
                 "Yes. Gutter cleaning and installation companies use {brand} to answer price questions from their own ranges, check the customer's ZIP code, explain what's included and book visits into their calendar."),
                ("Does {brand} work in Spanish?",
                 "Not yet. {brand} answers in English only, on calls and in chat. If someone writes in another language, it politely asks them to continue in English."),
            ]),
            ("Leaks, storms and emergencies", [
                ("What does {brand} do when a homeowner calls with an active roof leak?",
                 "It treats the call as urgent: it gives the safety advice you approve (move valuables, catch drips, keep away from wet wiring and sagging ceilings), takes the address and puts the call straight through to your on-call phone, or sends an urgent alert."),
                ("Can {brand} handle a flood of calls after a hailstorm?",
                 "Yes. {brand} answers website chats side by side and takes several phone calls at once (up to three as standard), so homeowners don't get a busy tone after a storm. Active leaks go to your phone; the rest are booked or taken down with the same details every time."),
                ("Can I choose which calls come through to my phone?",
                 "Yes. With call forwarding rules you choose who gets which calls and when, for example active leaks to your on-call phone at any hour, and other calls to the office during office hours. If nobody picks up, {brand} takes a message."),
                ("Can I screen a transferred call before I take it?",
                 "Yes. With call whisper, your phone plays a short summary of who's calling and why before you're connected. Press 1 to take the call or 2 to send the caller back to {brand} for a callback note."),
                ("Will {brand} tell homeowners to climb on the roof?",
                 "No. It only gives the safety advice you approve, and it can tell homeowners not to go on the roof in wind, rain or the dark."),
                ("Does {brand} answer calls at night and on weekends?",
                 "Yes. {brand} answers 24/7, including nights, weekends and holidays. You set your office hours, and it uses them to tell homeowners when your team will get back to them."),
            ]),
            ("Prices, quotes and service area", [
                ("Can {brand} give homeowners roofing prices?",
                 "Yes, but only the prices and ranges you approve, such as a typical gutter repair or a price per square. It always says the final price is confirmed after an inspection and never makes a price up."),
                ("Will {brand} give discounts or agree to a homeowner's price?",
                 "No. {brand} won't invent discounts or accept a price outside your range. If a homeowner pushes on price, it takes the details for you to call back."),
                ("Does {brand} check whether a homeowner is in my service area?",
                 "Yes. You list the towns and ZIP codes you cover, or a radius, and {brand} checks every inquiry against them. If a caller is outside your area, it says so honestly instead of booking an inspection you'd have to cancel."),
                ("Can {brand} answer insurance claim questions?",
                 "It answers from the wording you approve, for example how your inspections work with insurance claims. It never promises that insurance will pay, and it passes claim-specific questions to your team."),
                ("Can {brand} explain my warranties and financing?",
                 "Yes, in your own words, from the answers you approve. It doesn't take credit applications or payments."),
            ]),
            ("Inspections, bookings and leads", [
                ("Can {brand} book roof inspections into my calendar?",
                 "Yes. {brand} books straight into Google Calendar and only offers times you're free, using your slot length, notice time and time off. Outlook and Apple calendars connect by their calendar address so it can see when you're busy."),
                ("What details does {brand} take from a roofing lead?",
                 "It always takes a name, a phone number and what the call is about. You can add up to 10 questions of your own, such as the address, roof type and age, number of stories, whether water is coming in, any insurance claim, and how they heard about you."),
                ("How do I get the leads?",
                 "Every new lead reaches you by email with the details and a summary, and all leads, calls and chats are in your dashboard with transcripts. Calls can be played back."),
                ("Does {brand} work with JobNimbus, AccuLynx or other roofing CRMs?",
                 "Not directly yet. Leads reach you by email and in your dashboard, where you can export them as a CSV file to import into a CRM or spreadsheet. Bookings sync with Google Calendar."),
                ("Does {brand} send text messages or call leads back?",
                 "No. {brand} answers incoming calls and website chats; it doesn't send text messages or make outbound follow-up calls. Lead alerts reach you by email."),
                ("Can {brand} tell me which marketing brings in roofing leads?",
                 "Yes. Add 'How did you hear about us?' as one of your own questions, and the answer arrives with every lead, so you can see which sources bring jobs."),
            ]),
            ("Phone numbers, setup and your website", [
                ("Do I have to change my roofing company's phone number?",
                 "No. On the Business plan your assistant gets its own US or UK number, and you forward your existing number to it, for example only the calls you don't answer, when your line is busy, or after hours."),
                ("How long does it take to set up {brand} for a roofing company?",
                 "About ten minutes. Paste your website and {brand} drafts your services, prices, service area and hours; you check and approve the answers, add the one-line chat code to your website and turn on call forwarding."),
                ("Does {brand} work on my roofing website?",
                 "Yes. The chat works on WordPress, Wix, Squarespace, Shopify, Webflow and any site where you can add a script tag, including through Google Tag Manager. Visitors can type, dictate or talk to it by voice in the browser."),
                ("Do I need a website to use {brand}?",
                 "The website chat needs one. The phone assistant doesn't: on the Business plan it answers calls on its own number, and you can write its answers in the dashboard."),
                ("Can my office team use {brand} too?",
                 "Yes. Team members are part of the Pro plan and above; the owner invites them and chooses what each can do. Your team can take over a live chat from their phone."),
                ("Can I use {brand} for more than one location?",
                 "The Business plan includes several websites. For more branches, the Enterprise plan is priced around your locations and volume."),
            ]),
            ("Cost, trial and contract", [
                ("How much does an AI receptionist for roofers cost?",
                 "{brand} plans are a fixed monthly price, {price_from}, with lower prices for yearly billing and {intro}% off your first month. Phone answering is on the Business plan."),
                ("Is {brand} cheaper than hiring a receptionist for my roofing company?",
                 "For most small roofing companies, yes. A receptionist costs a salary plus payroll taxes and only covers office hours; {brand} is a fixed monthly price and answers 24/7. Some companies use both: a person in the office, and {brand} for busy times and after hours."),
                ("Can I try {brand} before paying?",
                 "Yes. You can set up {brand} on your own roofing business and test it free in the playground. You only pay when you put it live, and every payment has a 14-day money-back guarantee."),
                ("Is there a contract or setup fee?",
                 "No. There's no setup fee, no contract and no cancellation fee. You can cancel any time, or pause your plan for up to three months in the slow season."),
                ("Can I pause {brand} in the winter slow season?",
                 "Yes. You can pause a paid plan for one, two or three months from your dashboard. You're not charged while it's paused, and your answers, leads and settings are kept."),
            ]),
            ("Accuracy, trust and data", [
                ("What if {brand} doesn't know the answer?",
                 "It says it doesn't know and offers a callback from your team, rather than guessing. The question appears in your dashboard so you can add the answer once."),
                ("Can I check what {brand} told my customers?",
                 "Yes. Every call and chat is in your dashboard with its transcript, and calls can be played back. Calls are recorded, and callers hear a short notice first."),
                ("Who can see my customers' conversations?",
                 "Only your team. {brand}'s AI runs on its own servers, so conversations aren't sent to outside AI companies or used to train other models. You can ask for your data to be deleted at any time."),
                ("What happens when a caller is angry or wants a person?",
                 "{brand} stays polite, takes complaints down for your team, and hands anyone who asks for a person to your team, telling them when to expect a reply."),
                ("Does {brand} handle sales calls and spam?",
                 "Sales calls are taken as a message rather than put through to you, and there's a limit on how many messages one website visitor can send, which stops misuse."),
            ]),
        ],
    },

    # ---------- roofing funnel and revenue (December 2026) ----------
    "roofing-sales-funnel": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "The roofing sales funnel: where jobs leak",
        "title": "The roofing sales funnel: where jobs leak between the first call and the signed contract",
        "description": "The eight stages of a roofing sales funnel, where homeowners drop out at each one, and which fixes recover the most revenue before you spend another dollar on ads.",
        "related": ["blog/roofing-missed-call-revenue-worksheet", "blog/roofing-kpis-monthly-numbers",
                    "blog/grow-roofing-revenue-without-more-ads", "blog/track-roofing-leads"],
        "body": """
<p class="lead">Most roofing companies try to grow by getting more leads. But every company already loses jobs between "the phone
rang" and "the contract was signed". Fixing those leaks is usually cheaper than buying more leads, and it makes every marketing
dollar you already spend work harder.</p>
<h2>The eight stages</h2>
<table class="cmp"><thead><tr><th>Stage</th><th>Where homeowners drop out</th><th>The usual fix</th></tr></thead><tbody>
<tr><td>1. Found you</td><td>Weak Google profile, few reviews</td><td>Reviews, photos, a complete profile</td></tr>
<tr><td>2. Contacted you</td><td>Website doesn't answer their question; no easy way to reach you at night</td><td>Prices, area and a chat that answers</td></tr>
<tr><td>3. Got an answer</td><td>Missed call, voicemail, busy line, slow reply</td><td>Answer every call and chat, at any hour</td></tr>
<tr><td>4. Qualified</td><td>Wrong area, wrong job, details missing</td><td>The same questions on every call</td></tr>
<tr><td>5. Inspection booked</td><td>"We'll call you to set a time" and then nobody does</td><td>Book a real slot on the first call</td></tr>
<tr><td>6. Inspection held</td><td>No-shows, decision-maker absent</td><td>Fast booking, confirmations, ask who decides</td></tr>
<tr><td>7. Estimate signed</td><td>Slow or confusing estimate, no follow-up</td><td>Clear options, photos, follow up within days</td></tr>
<tr><td>8. Paid, reviewed, referred</td><td>Never asked</td><td>Ask for the review and referral on the last day</td></tr></tbody></table>
<h2>Why stages 2 to 5 matter most</h2>
<p>Every stage after stage 3 depends on it. A homeowner who reaches voicemail never gets qualified, booked or quoted; they call the
next roofer and you never find out. And these are leads you've already paid for, through ads, a website, a truck wrap or years of
reputation. Losing them at the front door is the most expensive leak in the funnel.</p>
<h2>How to find your biggest leak</h2>
<ol><li>For one month, count: calls and chats received, calls answered, inspections booked, inspections held, estimates sent,
contracts signed.</li>
<li>Divide each number by the one before it. The stage with the biggest drop is where to start.</li>
<li>Fix one stage at a time and measure again next month.</li></ol>
<p>Our <a href="/blog/roofing-kpis-monthly-numbers">seven monthly numbers</a> article shows how to track it without software, and
<a href="/blog/roofing-lead-audit-call-your-own-company">calling your own company</a> shows the leaks in 30 minutes. For the
stage that's usually weakest after answering, see <a href="/blog/roofing-booking-rate">booking rate</a> and
<a href="/blog/roofing-callback-trap">the callback trap</a>. After the inspection, speed matters again:
<a href="/blog/roofing-estimate-turnaround-time">estimate turnaround</a>, and
<a href="/blog/recover-unbooked-roofing-leads">a recovery routine for leads that didn't book</a>.</p>
<h2>Funnels for different kinds of roofing work</h2>
<p>Insurance work has more stages than retail: see <a href="/blog/insurance-restoration-roofing-funnel">the insurance restoration
funnel</a>. Commercial work runs on accounts, not one-off jobs: see <a href="/blog/commercial-roofing-funnel-property-managers">the
commercial roofing funnel</a>. And the funnel itself changes as you grow: <a href="/blog/roofing-funnel-as-you-grow">from
owner-operator to three crews</a>.</p>
<h2>Where {brand} fits in the funnel</h2>
<p>{brand} fixes stages 2 to 5, the front of the funnel: it answers every call and website chat at any hour, answers price and
area questions from your own information, asks your qualifying questions, and books the inspection into a free slot in your
calendar or takes the details. Active leaks go straight to your phone. Stages 6 to 8 (the inspection, the estimate, the follow-up
and the review request) stay with you and your team, and the leads arrive with everything you need to do them well.</p>
""",
        "faq": [
            ("What is a roofing sales funnel?",
             "The stages a homeowner goes through from finding your company to signing and paying: found you, contacted you, got an answer, qualified, inspection booked, inspection held, estimate signed, and paid, reviewed and referred."),
            ("Where do roofing companies lose the most leads?",
             "Often at the front: missed calls, voicemail, slow replies and inspections that never get booked. Those leads never reach an estimate, so the loss is invisible unless you count calls answered."),
            ("How do I measure my roofing funnel?",
             "Count calls and chats, calls answered, inspections booked and held, estimates sent and contracts signed for a month, then divide each by the stage before to find the biggest drop."),
            ("Which part of the funnel does {brand} fix?",
             "The front: it answers every call and chat, answers questions from your information, qualifies the lead and books the inspection. Inspections, estimates and follow-up stay with your team."),
        ],
    },
    "roofing-missed-call-revenue-worksheet": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "How much revenue do missed calls cost a roofer?",
        "title": "How much revenue is your roofing company losing to missed calls? A worksheet with a worked example",
        "description": "A simple worksheet to estimate how much revenue missed calls cost your roofing company each year, using your own numbers, with a worked example.",
        "related": ["blog/roofing-sales-funnel", "blog/how-much-does-a-missed-call-cost-trades",
                    "blog/roofing-cost-per-signed-job", "blog/ai-receptionist-for-small-roofing-company"],
        "body": """
<p class="lead">Missed calls don't show up on a profit and loss statement, which is why they're easy to ignore. This worksheet turns
them into a number. Use your own figures; the example below is only an illustration.</p>
<h2>The five numbers you need</h2>
<ol><li><strong>Missed calls per month</strong> from new customers. Check your phone's call log for unanswered numbers you don't recognize.</li>
<li><strong>The share you'd have booked</strong> if you'd answered. Use your current booking rate for answered new-customer calls.</li>
<li><strong>Your close rate</strong>: of inspections held, how many become signed jobs.</li>
<li><strong>Your average job value</strong>, across repairs and replacements.</li>
<li><strong>The share of missed callers who never call back.</strong> Be honest; most don't.</li></ol>
<h2>The formula</h2>
<p><strong>Lost revenue per month = missed calls × share who never call back × booking rate × close rate × average job value</strong></p>
<h2>A worked example (made-up numbers)</h2>
<table class="cmp"><thead><tr><th>Input</th><th>Example</th></tr></thead><tbody>
<tr><td>Missed new-customer calls per month</td><td>30</td></tr>
<tr><td>Share who never call back</td><td>60%</td></tr>
<tr><td>Booking rate for answered calls</td><td>50%</td></tr>
<tr><td>Close rate after inspection</td><td>35%</td></tr>
<tr><td>Average job value</td><td>$6,000</td></tr>
<tr><td><strong>Lost revenue per month</strong></td><td><strong>30 × 0.6 × 0.5 × 0.35 × $6,000 = $18,900</strong></td></tr></tbody></table>
<p>That's about 3 jobs a month in this example. Even if your numbers are half of these, it's usually far more than the cost of
answering every call.</p>
<h2>Don't forget the hidden extras</h2>
<ul><li><strong>Marketing waste:</strong> if a missed call came from an ad, you paid for it twice.</li>
<li><strong>Lifetime value:</strong> a homeowner who'd have used you for gutters, repairs and a future roof.</li>
<li><strong>Referrals</strong> the job would have brought.</li>
<li><strong>Storm weeks</strong>, when missed calls spike exactly when jobs are most valuable.</li></ul>
<h2>What it costs to stop the leak</h2>
<p>Compare your number with the options: a receptionist's salary, an answering service's per-minute bill, or an AI receptionist.
{brand} costs {price_from}, answers every call and website chat 24/7, books inspections and puts leaks through to you. You can set it
up and test it free, and the first month is {intro}% off.</p>
<h2>Then measure it</h2>
<p>After a month, check your dashboard: calls answered, leads captured and inspections booked. Compare them with the month before.</p>
""",
        "faq": [
            ("How do I calculate the cost of missed calls for my roofing business?",
             "Multiply your missed new-customer calls per month by the share who never call back, your booking rate, your close rate and your average job value. Use your own numbers from your call log and records."),
            ("How many calls does a roofing company miss?",
             "It varies widely. Owner-operators on roofs and companies in storm season often miss many. Your phone's call log for a normal week gives your real number."),
            ("Is an AI receptionist worth it for a roofer?",
             "Work out your missed-call revenue with your own numbers and compare it with the monthly price. If one extra job a month covers the cost several times over, it usually is."),
            ("Can {brand} show how many calls it answered?",
             "Yes. Your dashboard shows conversations, leads captured and calls answered for the dates you choose, and every lead is listed with its details."),
        ],
    },
    "roofing-lead-response-first-five-minutes": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing lead response: the first five minutes",
        "title": "The first five minutes: a roofing lead response playbook",
        "description": "What should happen in the first five minutes after a homeowner contacts a roofing company, why speed decides who gets the inspection, and how to make it happen every time.",
        "related": ["blog/how-fast-to-respond-to-leads", "blog/roofing-sales-funnel",
                    "blog/qualify-roofing-leads-on-the-phone", "blog/book-roof-inspections-online"],
        "body": """
<p class="lead">A homeowner with a roofing problem often contacts more than one company. The first one that answers clearly and
offers a time usually gets the inspection, and once a roofer has been on the roof, the others rarely get a chance. That's why the
first five minutes matter more than almost anything else in your sales process.</p>
<h2>What should happen, minute by minute</h2>
<table class="cmp"><thead><tr><th>When</th><th>What happens</th></tr></thead><tbody>
<tr><td>Ring 1 to 3</td><td>The call is answered by name. No voicemail, no menu.</td></tr>
<tr><td>Minute 1</td><td>The homeowner explains the problem. Leak right now? That changes everything.</td></tr>
<tr><td>Minutes 1 to 2</td><td>Their questions answered: do you cover my area, roughly what does it cost, how soon can you come.</td></tr>
<tr><td>Minutes 2 to 4</td><td>The details taken: name, number, address, roof type and age, insurance, how they heard about you.</td></tr>
<tr><td>Minutes 4 to 5</td><td>A specific inspection time agreed, and what happens next explained.</td></tr></tbody></table>
<h2>Where it breaks down</h2>
<ul><li>The call goes to voicemail because you're on a roof.</li>
<li>Someone answers but can't give a price range or check the area, so it becomes "we'll call you back".</li>
<li>The details are taken, but the inspection isn't booked on the call.</li>
<li>A web form or chat message sits until the evening.</li></ul>
<h2>Web and chat leads too</h2>
<p>A website inquiry is a lead in its first five minutes too. A form that promises "a reply within 24 hours" competes with roofers
who answer in seconds. A chat assistant that answers questions and books turns those visitors into inspections while they're still
on your site.</p>
<h2>Make it the same every time</h2>
<ul><li>Write down your answers to the five questions homeowners ask first.</li>
<li>Use the same qualifying questions on every call (see <a href="/blog/qualify-roofing-leads-on-the-phone">qualifying roofing leads</a>).</li>
<li>Book on the call, from a calendar everyone can see.</li>
<li>Track your answer rate and how many calls end with a booked inspection.</li></ul>
<h2>Five minutes, every time, with {brand}</h2>
<p>{brand} runs this playbook on every call and website chat, at any hour: it answers on the first ring, answers price and area
questions from your information, asks your questions, offers real free slots from your calendar and books the inspection. Active
leaks go straight to your phone. You get every lead by email with the details.</p>
""",
        "faq": [
            ("How fast should a roofer respond to a new lead?",
             "Ideally right away: answer calls live and reply to website inquiries within minutes. Homeowners often contact several roofers, and the first to answer clearly and offer a time usually gets the inspection."),
            ("What should happen on the first call with a roofing lead?",
             "Answer by name, find out if water is coming in, answer their area, price and timing questions, take the details, and book a specific inspection time before the call ends."),
            ("How do I respond faster to roofing leads when I'm on a roof?",
             "Forward calls you can't take to someone or something that can answer questions and book, and add a chat assistant to your website so web inquiries are answered immediately."),
            ("Can {brand} book the inspection on the first call?",
             "Yes. It offers real free slots from your Google Calendar and books the inspection during the call or chat, or takes the details for your team to confirm."),
        ],
    },
    "after-hours-roofing-leads-revenue": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "After-hours roofing leads: revenue while you're closed",
        "title": "After-hours roofing leads: the revenue that arrives when your office is closed",
        "description": "Why evenings, weekends and storm nights bring some of a roofing company's best leads, what happens to them now, and how to turn them into booked inspections.",
        "related": ["blog/roofing-lead-response-first-five-minutes", "blog/after-hours-answering-options",
                    "blog/roofing-voicemail-greeting", "blog/roofing-website-chat"],
        "body": """
<p class="lead">Homeowners don't think about their roof during office hours. They notice the stain on the ceiling at 9pm, read
about hail damage on Sunday afternoon, and hear rain coming through the attic at 2am. If your company only answers 8 to 5, a share of
your best leads arrive when nobody's there.</p>
<h2>Who contacts you after hours</h2>
<ul><li><strong>Homeowners researching</strong> in the evening, after work, comparing roofers' websites.</li>
<li><strong>Weekend calls</strong> from people who finally have time to deal with it.</li>
<li><strong>Storm nights</strong>: active leaks that need help now.</li>
<li><strong>Busy professionals</strong> who can't make calls during their own working day.</li></ul>
<h2>What happens to them now</h2>
<p>Look at your own setup honestly. Voicemail: many callers don't leave a message and call the next roofer. A contact form: the
homeowner fills in three of them and books with whoever replies first in the morning. A cell phone that rings at dinner: you answer
some and miss others. In every case, the lead's next step is someone else.</p>
<h2>Check your own numbers</h2>
<ol><li>Pull your call log for a month and count calls outside office hours.</li>
<li>Check website form submissions by time of day.</li>
<li>Ask your last 20 customers when they first looked for a roofer.</li></ol>
<p>Most roofers are surprised by how much of their demand happens outside 8 to 5.</p>
<h2>Turn after-hours inquiries into morning inspections</h2>
<ul><li>Answer the question at the moment it's asked: price ranges, area, how inspections work.</li>
<li>Book the inspection then, into a real slot, so the homeowner stops shopping.</li>
<li>Put true emergencies through to whoever's on call, and only those.</li>
<li>Start the morning with a list of booked inspections, not a list of callbacks.</li></ul>
<h2>How {brand} covers the hours you're closed</h2>
<p>{brand} answers your calls and website chats 24/7. After hours, it answers from your prices and service area, books inspections
into free slots, tells homeowners when your team will be in touch, and only puts active leaks and storm damage through to your
on-call phone. You wake up to booked inspections and leads by email, not voicemails to return.</p>
""",
        "faq": [
            ("Do roofing companies get calls after hours?",
             "Yes. Homeowners often notice problems and research roofers in the evening and at weekends, and storms bring urgent calls at night. Check your call log and website inquiries by time of day to see your own pattern."),
            ("What should a roofer do with after-hours leads?",
             "Answer questions when they're asked, book inspections into real slots straight away, send only true emergencies to whoever is on call, and follow up first thing with anything that couldn't be booked."),
            ("Is it worth answering roofing calls 24/7?",
             "If a meaningful share of your inquiries arrive after hours, answering them, or having them answered, usually wins jobs that would otherwise go to the first roofer to reply in the morning."),
            ("Does {brand} wake me up for every after-hours call?",
             "No. Only the calls your forwarding rules send to you, such as active leaks. Routine inquiries are answered and booked, and reach you by email."),
        ],
    },
    "roofing-cost-per-signed-job": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Cost per lead vs cost per signed roofing job",
        "title": "Cost per lead vs cost per signed job: the roofing marketing number that actually matters",
        "description": "Why cost per lead misleads roofing companies, how to calculate cost per signed job, and why answering and booking every lead lowers it without more ad spend.",
        "related": ["blog/roofing-sales-funnel", "blog/google-local-services-ads-roofers",
                    "blog/shared-roofing-leads-worth-it", "blog/track-roofing-leads"],
        "body": """
<p class="lead">"Our leads cost $60 each" sounds like a useful number. It isn't, on its own. What matters is what it costs to get a
signed job, and that depends as much on what happens after the lead arrives as on the lead itself.</p>
<h2>The formula</h2>
<p><strong>Cost per signed job = marketing spend ÷ signed jobs from that source</strong></p>
<p>Or, broken down: cost per lead ÷ (answer rate × booking rate × show rate × close rate).</p>
<h2>A worked example (made-up numbers)</h2>
<table class="cmp"><thead><tr><th></th><th>Before</th><th>After answering every lead</th></tr></thead><tbody>
<tr><td>Monthly spend</td><td>$3,000</td><td>$3,000</td></tr><tr><td>Leads</td><td>50</td><td>50</td></tr>
<tr><td>Answered</td><td>65%</td><td>100%</td></tr><tr><td>Booked (of answered)</td><td>50%</td><td>55%</td></tr>
<tr><td>Inspections held</td><td>85%</td><td>85%</td></tr><tr><td>Closed</td><td>35%</td><td>35%</td></tr>
<tr><td><strong>Signed jobs</strong></td><td><strong>about 4.8</strong></td><td><strong>about 8.2</strong></td></tr>
<tr><td><strong>Cost per signed job</strong></td><td><strong>about $620</strong></td><td><strong>about $370</strong></td></tr></tbody></table>
<p>Same spend, same leads, same close rate. The only changes are answering every lead and booking a little more of them on the
first contact. These numbers are illustrations; run your own.</p>
<h2>What this means for your marketing decisions</h2>
<ul><li><strong>Compare sources by cost per signed job</strong>, not cost per lead. A "cheap" lead source that never closes is expensive.</li>
<li><strong>Fix answering before increasing spend.</strong> More leads into a leaky funnel just means more leaks.</li>
<li><strong>Track the source of every lead</strong>, by asking every caller how they heard about you.</li></ul>
<h2>Where {brand} moves the number</h2>
<p>{brand} raises the answer rate to every call and chat, 24/7, and books inspections on the first contact, the two steps in the
formula that you can change without spending more on ads. It also asks every lead how they heard about you, so you can work out
cost per signed job for each source. It costs {price_from}.</p>
""",
        "faq": [
            ("How do I calculate cost per job for roofing marketing?",
             "Divide what you spent on a marketing source by the number of signed jobs it produced. Track the source of every lead so you can do this for each channel."),
            ("Why is cost per lead misleading for roofers?",
             "Because a lead isn't a job. Missed calls, unbooked inspections, no-shows and low close rates all raise the real cost of each signed job, even when the cost per lead looks low."),
            ("How can a roofer lower cost per job without more ad spend?",
             "Answer every lead, book inspections on the first contact, reduce no-shows and follow up every estimate. Each improves how many paid leads become jobs."),
            ("Can {brand} track where my roofing leads come from?",
             "Yes. It asks callers how they heard about you, as one of your own questions, and the answer comes with every lead. You can export leads as a CSV file."),
        ],
    },
    "roofing-kpis-monthly-numbers": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing KPIs: 7 numbers to check every month",
        "title": "Roofing KPIs: the seven numbers every roofing company owner should check each month",
        "description": "The seven numbers that show whether a roofing company's funnel is healthy: answer rate, response time, booking rate, show rate, close rate, average job value and cost per job.",
        "related": ["blog/roofing-sales-funnel", "blog/roofing-cost-per-signed-job",
                    "blog/track-roofing-leads", "blog/roofing-crm-small-company"],
        "body": """
<p class="lead">You don't need a dashboard full of charts to run a roofing company well. Seven numbers, checked once a month,
tell you where revenue is leaking and whether last month's changes worked.</p>
<h2>The seven numbers</h2>
<table class="cmp"><thead><tr><th>Number</th><th>How to work it out</th><th>What it tells you</th></tr></thead><tbody>
<tr><td>1. Answer rate</td><td>Calls answered ÷ calls received</td><td>How many leads reach a conversation at all</td></tr>
<tr><td>2. Response time</td><td>Time from web inquiry to first reply</td><td>Whether web leads go cold before you reply</td></tr>
<tr><td>3. Booking rate</td><td>Inspections booked ÷ new-customer conversations</td><td>Whether conversations turn into appointments</td></tr>
<tr><td>4. Show rate</td><td>Inspections held ÷ booked</td><td>Whether booked inspections actually happen</td></tr>
<tr><td>5. Close rate</td><td>Signed jobs ÷ inspections held</td><td>Estimate quality, pricing and follow-up</td></tr>
<tr><td>6. Average job value</td><td>Revenue ÷ signed jobs</td><td>Your mix of repairs and replacements</td></tr>
<tr><td>7. Cost per signed job</td><td>Marketing spend ÷ signed jobs, by source</td><td>Which marketing is worth keeping</td></tr></tbody></table>
<h2>How to use them</h2>
<ul><li>Write them down on the first of every month, in a spreadsheet if nothing else.</li>
<li>Look for the weakest stage and fix one thing at a time.</li>
<li>Compare storm months with normal months separately.</li>
<li>Watch the trend, not one month.</li></ul>
<h2>Common patterns</h2>
<ul><li><strong>Low answer rate:</strong> calls missed on roofs, after hours or in storms. The cheapest fix in the list.</li>
<li><strong>Good answer rate, low booking rate:</strong> callers get answers but no time is offered. Book on the call.</li>
<li><strong>Low show rate:</strong> slow booking and no confirmation.</li>
<li><strong>Low close rate:</strong> estimates, pricing or follow-up. See <a href="/blog/follow-up-roofing-estimates">following up estimates</a>.</li></ul>
<h2>Where {brand} helps with the numbers</h2>
<p>{brand} lifts the first three: it answers every call and chat, replies to website visitors immediately and books inspections on the
first contact. Your dashboard shows conversations, leads captured and calls answered for any dates you choose, and leads export as a
CSV file for your spreadsheet. Show rate, close rate and job value are yours to measure in your own records or CRM.</p>
""",
        "faq": [
            ("What KPIs should a roofing company track?",
             "Answer rate, response time to web inquiries, booking rate, inspection show rate, close rate, average job value and cost per signed job by marketing source."),
            ("What is a good close rate for roofing?",
             "It varies by market, job type and lead source, so compare your own numbers month to month and by source rather than chasing an industry figure."),
            ("How do I track roofing KPIs without software?",
             "A simple monthly spreadsheet with calls received and answered, inspections booked and held, estimates, signed jobs, revenue and marketing spend by source is enough to start."),
            ("What does the {brand} dashboard show?",
             "Conversations, leads captured, calls answered and how much the AI handled, for the dates you choose. Every conversation has a transcript, and leads export as a CSV file."),
        ],
    },
    "grow-roofing-revenue-without-more-ads": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Grow roofing revenue without spending more on ads",
        "title": "How to grow a roofing company's revenue without spending more on ads",
        "description": "Six ways roofing companies grow revenue from the leads and customers they already have: answer every lead, book faster, follow up, raise job value, referrals and recurring work.",
        "related": ["blog/roofing-sales-funnel", "blog/roofing-referral-program",
                    "blog/roof-maintenance-plans", "blog/follow-up-roofing-estimates"],
        "body": """
<p class="lead">When revenue stalls, the reflex is to spend more on ads. But most roofing companies have more revenue sitting in the
leads and customers they already have. These six levers cost little and compound.</p>
<h2>1. Answer every lead you already get</h2>
<p>Missed calls, voicemail and slow web replies are revenue walking to competitors. Raising your answer rate is usually the single
fastest way to grow without new spend. Work out what it's worth with our
<a href="/blog/roofing-missed-call-revenue-worksheet">missed-call revenue worksheet</a>.</p>
<h2>2. Book the inspection on the first contact</h2>
<p>"We'll call you to set a time" loses homeowners to whoever offers one. Offer two specific times on every call and chat.</p>
<h2>3. Follow up every estimate</h2>
<p>Many estimates aren't lost; they're forgotten. A call or message two days later, and again a week later, wins jobs that were
drifting. See <a href="/blog/follow-up-roofing-estimates">how to follow up roofing estimates</a>.</p>
<h2>4. Raise the average job value, honestly</h2>
<p>Offer good, better and best options where they genuinely apply: material upgrades, gutters, ventilation, skylight replacement
while the roof is open. Homeowners often choose the middle option when they understand the difference.</p>
<h2>5. Turn customers into referrals and reviews</h2>
<p>Ask on the last day, every time. Leave the yard sign up. Thank every referrer. See
<a href="/blog/roofing-referral-program">building a roofing referral program</a>.</p>
<h2>6. Add recurring work</h2>
<p>Maintenance plans, gutter cleaning and annual inspections bring revenue in quiet months and keep you first in line for the next
roof. See <a href="/blog/roof-maintenance-plans">roof maintenance plans</a>.</p>
<h2>Start with the front door</h2>
<p>Levers 3 to 6 only work on leads that reached you. {brand} handles levers 1 and 2: it answers every call and website chat 24/7,
answers questions from your prices and service area, and books inspections into your calendar on the first contact. You and your
team take it from there.</p>
""",
        "faq": [
            ("How can a roofing company increase revenue without more advertising?",
             "Answer every lead, book inspections on the first contact, follow up every estimate, offer genuine good-better-best options, ask every customer for reviews and referrals, and add recurring work like maintenance plans."),
            ("What is the fastest way to grow a roofing business?",
             "For many companies it's answering the leads they already get, because missed calls and slow replies lose jobs that marketing has already paid for."),
            ("Should roofers offer good, better, best options?",
             "Where the options are genuine, yes. Clear choices help homeowners understand the difference, and many choose a middle option."),
            ("Which of these does {brand} do?",
             "It answers every call and chat and books inspections on the first contact. Estimates, follow-up, referrals and maintenance plans stay with your team."),
        ],
    },
    "roofing-owner-time-bottleneck": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing owners: what to hand off first",
        "title": "When the owner is the bottleneck: what a roofing company owner should hand off first",
        "description": "Why roofing company owners become the bottleneck to growth, which tasks to hand off first, and why answering the phone is usually the first and cheapest to delegate.",
        "related": ["blog/roofing-company-hire-receptionist", "blog/ai-receptionist-for-small-roofing-company",
                    "blog/grow-roofing-revenue-without-more-ads", "blog/starting-a-roofing-company"],
        "body": """
<p class="lead">In many small roofing companies, the owner inspects roofs, writes estimates, runs crews, orders materials and answers
the phone. The company can only grow as fast as one person's day allows. The fix isn't working longer; it's handing off the right
things first.</p>
<h2>List what fills your week</h2>
<p>For one week, write down every task and roughly how long it took. Then sort each into one of three groups:</p>
<ul><li><strong>Only you should do it</strong>: selling big jobs, pricing, key relationships, final quality checks.</li>
<li><strong>Someone else could do it with a checklist</strong>: ordering, scheduling, job photos, permit paperwork.</li>
<li><strong>Something could do it</strong>: answering routine calls and questions, booking inspections, reminders, invoices.</li></ul>
<h2>Why the phone usually comes first</h2>
<ul><li>It interrupts everything: inspections, estimates, time on the roof, family dinner.</li>
<li>Most calls ask the same handful of questions.</li>
<li>Missed calls cost jobs directly.</li><li>It's the cheapest task to hand off well.</li></ul>
<h2>Options for handing off the phone</h2>
<table class="cmp"><thead><tr><th>Option</th><th>Covers</th><th>Cost</th></tr></thead><tbody>
<tr><td>Family member or office help</td><td>Some hours</td><td>Their time</td></tr>
<tr><td>Receptionist</td><td>Office hours</td><td>A salary and payroll costs</td></tr>
<tr><td>Answering service</td><td>Messages, around the clock</td><td>Usually per minute or per call</td></tr>
<tr><td>AI receptionist</td><td>Answers, quotes ranges, books, around the clock</td><td>A fixed monthly price</td></tr></tbody></table>
<h2>What to hand off next</h2>
<ol><li>Scheduling and confirmations.</li><li>Material ordering, with a checklist.</li><li>Job photos and close-out paperwork.</li>
<li>Follow-up on estimates, with a simple schedule.</li></ol>
<h2>Start with {brand}</h2>
<p>{brand} takes the phone and the website chat off your hands: it answers every call and chat from your prices and service area,
books inspections into your calendar, and only interrupts you for active leaks or callers you choose. You get the leads by email
with everything you need, and your day goes back to selling and building roofs. It costs {price_from}, and you can test it free first.</p>
""",
        "faq": [
            ("What should a roofing company owner delegate first?",
             "Usually answering routine calls and booking inspections, because the phone interrupts everything, most calls ask the same questions, and missed calls cost jobs directly."),
            ("When should a roofer hire a receptionist?",
             "When missed calls and phone time are clearly costing jobs or the owner's selling time. Some start with an answering service or AI receptionist and hire a person as the office grows."),
            ("How do roofing owners free up their time?",
             "List a week of tasks, keep only what needs the owner, hand the rest to people with checklists or to tools, starting with the phone and scheduling."),
            ("Will {brand} interrupt me on the roof?",
             "Only for the calls your forwarding rules send to you, such as active leaks. Everything else is answered, booked or taken down and sent to you by email."),
        ],
    },

    # ---------- roofing funnel and revenue, part two (December 2026) ----------
    "roofing-lead-audit-call-your-own-company": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing lead audit: call your own company",
        "title": "The 30-minute roofing lead audit: call your own company like a homeowner would",
        "description": "A simple self-audit for roofing companies: call, chat and email your own business like a homeowner, score each step, and find where leads leak before they become inspections.",
        "related": ["blog/roofing-sales-funnel", "blog/roofing-lead-response-first-five-minutes",
                    "blog/roofing-callback-trap", "blog/roofing-kpis-monthly-numbers"],
        "body": """
<p class="lead">Most roofing owners have never experienced their own company the way a homeowner does. Spend 30 minutes doing
exactly that. It's the fastest way to find where your leads leak, and it costs nothing.</p>
<h2>The five tests</h2>
<p>Ask a friend to do these, or use a number your team won't recognize. Run them at different times.</p>
<ol><li><strong>Call during the working day</strong>, mid-morning, when crews are out.</li>
<li><strong>Call at 6:30pm</strong> on a weekday.</li><li><strong>Call on Saturday afternoon.</strong></li>
<li><strong>Use your website at 9pm</strong>: try to find a price range, check your area and book an inspection.</li>
<li><strong>Fill in your contact form</strong> and time how long the reply takes.</li></ol>
<h2>Score each test</h2>
<table class="cmp"><thead><tr><th>Question</th><th>Yes / No</th></tr></thead><tbody>
<tr><td>Answered by the third ring (or the chat replied instantly)?</td><td></td></tr>
<tr><td>Greeted with the company name?</td><td></td></tr><tr><td>Did they find out whether the address is in your area?</td><td></td></tr>
<tr><td>Did they get a price range or an honest explanation of pricing?</td><td></td></tr>
<tr><td>Were the details taken: name, number, address, the problem?</td><td></td></tr>
<tr><td>Was a specific inspection time offered?</td><td></td></tr>
<tr><td>Did they know exactly what happens next?</td><td></td></tr>
<tr><td>Would they have stopped calling other roofers?</td><td></td></tr></tbody></table>
<h2>What the results usually show</h2>
<ul><li><strong>Daytime calls</strong> go to voicemail because everyone's on a job.</li>
<li><strong>Evening and weekend calls</strong> reach voicemail or a full mailbox.</li>
<li><strong>The website</strong> has no prices, no area list, and a form with no instant reply.</li>
<li><strong>Answered calls</strong> end with "we'll call you back" instead of a booked time.</li></ul>
<p>Every "no" in the table is a place where a homeowner who was ready to book goes to the next roofer.</p>
<h2>Fix the biggest "no" first</h2>
<p>If calls weren't answered, nothing else matters yet. If they were answered but nothing was booked, train the booking step. If the
website failed, add prices, your area and a way to get answers at night.</p>
<h2>Run it again with {brand} in place</h2>
<p>{brand} is built to pass this audit at any hour: it answers calls and website chats immediately, greets with your company name,
checks the ZIP code against your area, gives your price ranges, takes the details, offers real inspection times from your calendar
and says what happens next. Set it up, run the five tests again, and compare the scores.</p>
""",
        "faq": [
            ("How do I check if my roofing company is losing leads?",
             "Call, chat and email your own business like a homeowner at different times, including evenings and weekends, and score whether you were answered, helped, qualified and booked."),
            ("What is mystery shopping for a roofing company?",
             "Having someone contact your business as a customer would, then scoring the experience: how fast they were answered, whether their questions were answered and whether an inspection was booked."),
            ("What should happen when a homeowner calls a roofer?",
             "They should be answered quickly by name, told whether you cover their area, given a price range or honest pricing explanation, have their details taken and be offered a specific inspection time."),
            ("Will {brand} pass a mystery shopper test?",
             "It's designed to: it answers immediately at any hour, uses your company name, checks the area, gives your price ranges, takes the details and offers real inspection times. Test it free before going live."),
        ],
    },
    "roofing-storm-week-phone-capacity": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Storm week: when roofing phone lines overflow",
        "title": "Storm week math: what happens to roofing revenue when the phones overflow",
        "description": "Why storm weeks bring a roofing company's most valuable calls and its worst answer rate, what overflow costs, and how to answer more callers at once.",
        "related": ["blog/storm-season-playbook-roofers", "blog/hail-damage-roof-calls",
                    "blog/roofing-missed-call-revenue-worksheet", "blog/emergency-roof-tarp-leak-dispatch-workflow"],
        "body": """
<p class="lead">After a hailstorm or windstorm, a roofing company can get more calls in a day than in a normal month. It's the most
valuable week of the year, and it's when the most calls go unanswered, because one person can only take one call at a time.</p>
<h2>Where storm calls go</h2>
<ul><li><strong>Busy signal or voicemail</strong> while you're on another call.</li><li><strong>Full voicemail box</strong> by evening.</li>
<li><strong>Callbacks that come too late</strong>: by the time you call back on day two, another roofer has been on the roof.</li></ul>
<h2>A worked example (made-up numbers)</h2>
<table class="cmp"><thead><tr><th></th><th>Normal week</th><th>Storm week</th></tr></thead><tbody>
<tr><td>New-customer calls</td><td>25</td><td>150</td></tr><tr><td>Answered</td><td>80%</td><td>35%</td></tr>
<tr><td>Calls that reached someone</td><td>20</td><td>about 52</td></tr>
<tr><td>Callers who never reached anyone</td><td>5</td><td>about 98</td></tr></tbody></table>
<p>In this example, more storm callers went unanswered in one week than the company normally hears from in a month, at the moment
when insurance-backed replacements are most likely. Run your own numbers from last storm's call log.</p>
<h2>How to answer more callers at once</h2>
<ol><li><strong>Separate answering from inspecting.</strong> The person on roofs shouldn't also be the phone.</li>
<li><strong>Use the same short script</strong> for every caller: leak now? address, roof type, claim, best time.</li>
<li><strong>Book inspections by neighborhood</strong> so you can see more roofs per day.</li>
<li><strong>Give honest arrival dates.</strong> Homeowners wait for a roofer who tells them when.</li>
<li><strong>Put active leaks first</strong>, every time.</li>
<li><strong>Add answering capacity before the storm</strong>, not during it.</li></ol>
<h2>What {brand} adds in a storm week</h2>
<p>{brand} answers website chats side by side with no limit on how many visitors at once, and takes up to three phone calls at once as
standard, every hour of the day. A caller who can't get through can leave a voicemail. It asks your storm questions, books inspections
into free slots, tells homeowners when to expect you and sends active leaks to your on-call phone. Point your website, Google
profile and storm posts to the chat, and forward your phone, so far fewer storm callers hit a dead end.</p>
""",
        "faq": [
            ("Why do roofing companies miss so many calls after storms?",
             "Call volume can multiply after a storm while the number of people answering stays the same, and the same people are out inspecting roofs. Callers who can't get through try the next roofer."),
            ("How can a roofing company handle more calls during storm season?",
             "Separate answering from inspecting, use a short consistent script, book by neighborhood, give honest dates, prioritize active leaks and add answering capacity before the storm arrives."),
            ("How many calls can {brand} take at once?",
             "Up to three phone calls at once as standard, plus website chats side by side without a queue. A caller who can't get through can leave a voicemail."),
            ("Does {brand} book storm inspections?",
             "Yes. It asks your storm questions, books inspections into free slots in your Google Calendar or takes the details, and puts active leaks through to your phone."),
        ],
    },
    "roofing-booking-rate": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing booking rate: calls that end without a booking",
        "title": "Booking rate: why roofing calls end without an inspection, and how to fix it",
        "description": "Why homeowners call a roofer, get their questions answered and still don't book an inspection, and the specific changes that turn more conversations into appointments.",
        "related": ["blog/roofing-sales-funnel", "blog/roofing-callback-trap",
                    "blog/book-roof-inspections-online", "blog/qualify-roofing-leads-on-the-phone"],
        "body": """
<p class="lead">Answering the phone is step one. The step many roofing companies don't measure is the next one: how many of those
conversations end with an inspection on the calendar. That's your booking rate, and small improvements to it add up fast.</p>
<h2>How to measure it</h2>
<p><strong>Booking rate = inspections booked ÷ conversations with new customers who need roofing work you do.</strong> Leave out
wrong numbers, sales calls and existing jobs.</p>
<h2>Why calls end without a booking</h2>
<table class="cmp"><thead><tr><th>What happened on the call</th><th>The fix</th></tr></thead><tbody>
<tr><td>"We'll call you to set up a time"</td><td>Offer two specific times on the call</td></tr>
<tr><td>Price question met with "it depends"</td><td>Give an honest range and explain what changes it</td></tr>
<tr><td>Couldn't confirm the area</td><td>Know your ZIP codes; check on the call</td></tr>
<tr><td>Caller wanted a quick answer, got a long pitch</td><td>Answer the question first, then offer the inspection</td></tr>
<tr><td>Earliest slot was next week, said vaguely</td><td>Say the real date; offer a waitlist for earlier</td></tr>
<tr><td>No reason given to book now</td><td>Explain what the inspection includes and that it's free (if it is)</td></tr></tbody></table>
<h2>The booking question that works</h2>
<p><em>"I can have someone look at it Tuesday at 10 or Wednesday at 2. Which is better for you?"</em> A choice between two times is
easier to say yes to than "when works for you?".</p>
<h2>Make it possible at night</h2>
<p>A homeowner on your website at 10pm who wants to book can't if the only option is "call us tomorrow". Online booking or a chat
that books into real slots keeps the booking rate up when nobody's in the office.</p>
<h2>How {brand} lifts the booking rate</h2>
<p>{brand} answers the question first, from your prices and area, then offers real free inspection times from your Google Calendar on
every call and chat, at any hour. If a homeowner isn't ready, it takes the details so your team can follow up. You can see every
conversation in your dashboard, including the ones that didn't book, and why.</p>
""",
        "faq": [
            ("What is a booking rate for a roofing company?",
             "The share of conversations with new customers who need your services that end with an inspection booked. Exclude wrong numbers, sales calls and existing jobs."),
            ("Why don't roofing leads book inspections?",
             "Common reasons are being told someone will call back, vague answers on price or area, no specific time offered, or a long pitch instead of a straight answer."),
            ("How do I get more homeowners to book a roof inspection?",
             "Answer their question first, check their area, give an honest price range, then offer two specific times. Make booking possible after hours too."),
            ("Can I see why a call didn't end in a booking with {brand}?",
             "Yes. Every call and chat is in your dashboard with its transcript, so you can read what the homeowner asked and what happened."),
        ],
    },
    "roofing-customer-lifetime-value": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Lifetime value of a roofing customer",
        "title": "The lifetime value of a roofing customer: why one missed call costs more than one job",
        "description": "How to estimate a roofing customer's lifetime value, from repairs and gutters to referrals and the next roof, and why it changes what a missed call really costs.",
        "related": ["blog/roofing-missed-call-revenue-worksheet", "blog/roofing-referral-program",
                    "blog/roof-maintenance-plans", "blog/roofing-cost-per-signed-job"],
        "body": """
<p class="lead">When a homeowner calls about a small repair and nobody answers, it looks like a few hundred dollars lost. But a
homeowner who trusts you is worth far more over the years: the repair, the gutters, the neighbor they send you, and eventually the
roof.</p>
<h2>What a roofing customer can bring over time</h2>
<ul><li>The first job, often a repair or inspection.</li><li>Gutter work, cleaning or guards.</li>
<li>A maintenance plan, if you offer one.</li><li>Storm repairs over the years.</li>
<li>Referrals: neighbors, family, colleagues.</li><li>The full replacement when the roof reaches the end of its life.</li></ul>
<h2>A simple way to estimate it</h2>
<p><strong>Lifetime value = first job + (repeat work per year × years as a customer) + (referred jobs × their value)</strong>, all at
your profit margin if you want a stricter number.</p>
<h2>A worked example (made-up numbers)</h2>
<table class="cmp"><thead><tr><th>Item</th><th>Example</th></tr></thead><tbody>
<tr><td>First job (repair)</td><td>$700</td></tr><tr><td>Gutter work over the years</td><td>$1,200</td></tr>
<tr><td>Storm repairs</td><td>$1,500</td></tr><tr><td>One referred replacement</td><td>$12,000</td></tr>
<tr><td>Their own replacement, later</td><td>$13,000</td></tr><tr><td><strong>Total over the relationship</strong></td><td><strong>$28,400</strong></td></tr></tbody></table>
<p>Not every customer becomes this, and some become more. The point is that the first call is the door to all of it.</p>
<h2>What it changes</h2>
<ul><li><strong>Small repair calls deserve fast answers too.</strong> They're how long-term customers start.</li>
<li><strong>Marketing can afford more per customer</strong> than the first job suggests, if you keep the customers you win.</li>
<li><strong>Follow-up, reviews and referrals</strong> are part of revenue, not extras.</li></ul>
<h2>Don't lose them at the first call</h2>
<p>{brand} answers every call and chat, including the small repair questions that are easy to ignore when you're busy, books the
visit and sends you the lead. It treats a homeowner asking about a $300 repair with the same care as a replacement, which is how
lifetime customers begin.</p>
""",
        "faq": [
            ("What is the lifetime value of a roofing customer?",
             "The total a customer brings over the relationship: the first job, repeat work like gutters and storm repairs, maintenance plans, referrals, and eventually a replacement. Estimate it from your own records."),
            ("Why do small roofing repair calls matter?",
             "They're how many long-term customers start. A homeowner who trusts you with a repair is likely to call you for the replacement and recommend you to neighbors."),
            ("How does lifetime value change roofing marketing?",
             "It shows you can afford to spend more to win a customer than the first job suggests, as long as you keep and serve them well."),
            ("Does {brand} handle small repair calls?",
             "Yes. It answers every call and chat, gives your repair price ranges, books the visit and sends you the lead, however small the job."),
        ],
    },
    "roofing-callback-trap": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "The callback trap: \"we'll call you back\" loses jobs",
        "title": "The callback trap: why \"we'll call you back\" loses roofing jobs",
        "description": "Why roofing leads that are promised a callback often book someone else first, what a callback really costs, and how to resolve more calls on the first contact.",
        "related": ["blog/roofing-booking-rate", "blog/roofing-lead-response-first-five-minutes",
                    "blog/answering-service-for-roofers", "blog/roofing-sales-funnel"],
        "body": """
<p class="lead">"Someone will call you back" sounds like good service. To a homeowner with a stained ceiling, it often means "keep
calling other roofers". Every callback is a window for a competitor.</p>
<h2>Why callbacks lose jobs</h2>
<ul><li><strong>The homeowner keeps shopping.</strong> They don't stop at the first roofer who takes a message.</li>
<li><strong>Callbacks arrive late.</strong> You finish the roof, drive to the next job, and call back hours later.</li>
<li><strong>They're missed.</strong> You call back; they're at work and don't answer an unknown number. Phone tag begins.</li>
<li><strong>Context is lost.</strong> "What was it about again?" isn't a good start.</li></ul>
<h2>Where callbacks come from</h2>
<table class="cmp"><thead><tr><th>Source</th><th>Why it creates a callback</th></tr></thead><tbody>
<tr><td>Voicemail</td><td>Nobody answered</td></tr><tr><td>Traditional answering service</td><td>Operators take messages but can't quote or book</td></tr>
<tr><td>Office staff without information</td><td>Can't give prices or check availability</td></tr>
<tr><td>Contact form</td><td>Reply comes later by design</td></tr></tbody></table>
<h2>Resolve on the first contact</h2>
<p>Most roofing calls can be resolved on the first contact with three things: answers to common questions (area, price ranges,
how inspections work), access to the calendar to book, and a clear rule for what's urgent. Give whoever answers your phone those
three things and callbacks drop.</p>
<h2>When a callback is right</h2>
<p>Some calls genuinely need you: a complex commercial job, a complaint, a detailed insurance question. Then set a time ("I'll have
Mike call you by 4pm today"), take the context, and keep the promise.</p>
<h2>How {brand} avoids the callback trap</h2>
<p>{brand} answers from your prices, area and policies, and books into your calendar, so most calls end with an inspection booked,
not a promise. When a call really needs you, it takes the full context and tells the homeowner when your team will be in touch, and
the lead reaches you by email with everything you need for the call.</p>
""",
        "faq": [
            ("Why do roofing leads go cold after a callback?",
             "Because homeowners keep calling other roofers while they wait, callbacks often come hours later, and missed callbacks turn into phone tag."),
            ("How can a roofer reduce callbacks?",
             "Give whoever answers the phone your common answers, access to the calendar and clear urgency rules, so most calls end with a booked inspection."),
            ("Do answering services cause callbacks?",
             "Traditional answering services usually take messages because operators can't quote or book, which creates a callback for every lead."),
            ("Does {brand} just take messages?",
             "No. It answers questions from your information and books inspections into your calendar. Only calls that genuinely need you are taken down for a callback, with full context."),
        ],
    },
    "what-is-a-roofing-phone-call-worth": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "What is one roofing phone call worth?",
        "title": "What is one roofing phone call worth? Work out your revenue per call",
        "description": "How to calculate what each new-customer phone call is worth to your roofing company, and why that number makes answering every call an easy decision.",
        "related": ["blog/roofing-missed-call-revenue-worksheet", "blog/roofing-cost-per-signed-job",
                    "blog/roofing-kpis-monthly-numbers", "blog/roofing-customer-lifetime-value"],
        "body": """
<p class="lead">If you knew every new-customer call was worth several hundred dollars, you'd never let one go to voicemail. Most
roofers have never worked the number out. It takes five minutes.</p>
<h2>The calculation</h2>
<p><strong>Revenue per call = revenue from new customers ÷ new-customer calls (answered and unanswered)</strong></p>
<p>Use three to six months so one big job doesn't skew it. Count only calls from people who weren't already customers.</p>
<h2>A worked example (made-up numbers)</h2>
<table class="cmp"><thead><tr><th>Six months</th><th>Example</th></tr></thead><tbody>
<tr><td>Revenue from new customers</td><td>$420,000</td></tr><tr><td>New-customer calls</td><td>700</td></tr>
<tr><td><strong>Revenue per call</strong></td><td><strong>$600</strong></td></tr></tbody></table>
<p>In this example, every new-customer call is worth $600 on average, even though most don't become jobs. Ten missed calls a week
would be about $6,000 a week of expected revenue.</p>
<h2>Why the average is the right way to think</h2>
<p>You can't tell on the first ring which call is the $15,000 replacement and which is a wrong number. Answering every call is how
you make sure the valuable ones get through.</p>
<h2>Use it to make decisions</h2>
<ul><li><strong>Is it worth answering at night?</strong> Count your after-hours calls and multiply.</li>
<li><strong>Is a receptionist or answering tool worth it?</strong> Compare its monthly cost with revenue per call × the extra calls it
would answer.</li>
<li><strong>Which marketing to keep?</strong> Calls from each source × revenue per call shows what each source is really worth.</li></ul>
<h2>Answer them all</h2>
<p>{brand} costs {price_from}. Divide that by your own revenue per call: in many roofing companies, it pays for itself with the first
few calls it answers that would otherwise have gone to voicemail. It answers every call and website chat 24/7, books inspections and
sends leaks to your phone.</p>
""",
        "faq": [
            ("How do I calculate revenue per call for a roofing company?",
             "Divide revenue from new customers over three to six months by the number of new-customer calls in the same period, answered and unanswered."),
            ("Why does revenue per call matter?",
             "It turns missed calls into a dollar figure and shows whether answering after hours, hiring help or using an answering tool pays for itself."),
            ("Should I answer every roofing call, even small jobs?",
             "Yes. You can't tell on the first ring which call is a replacement, and small jobs often lead to bigger ones and referrals."),
            ("How quickly does {brand} pay for itself?",
             "Divide the monthly price by your own revenue per call. For many roofers it's covered by a handful of calls that would otherwise have been missed."),
        ],
    },
    "what-homeowners-judge-on-first-call": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "What homeowners judge on the first call to a roofer",
        "title": "What homeowners judge on the first call to a roofer (it's not the price)",
        "description": "What homeowners decide in the first call to a roofing company, from being answered to feeling heard, and how small changes win the inspection before price comes up.",
        "related": ["blog/how-to-answer-the-phone-roofing-company", "blog/roofing-lead-response-first-five-minutes",
                    "blog/local-roofers-vs-storm-chasers", "blog/roofing-booking-rate"],
        "body": """
<p class="lead">Homeowners can't judge your workmanship from the ground. So on the first call, they judge what they can: whether you
answered, whether you listened, and whether you seemed like a company that will show up. Price usually comes later.</p>
<h2>What they're judging</h2>
<ol><li><strong>Did someone answer?</strong> The first sign you're a real, busy, organized company.</li>
<li><strong>Was it the company's name?</strong> "Hello?" from a cell phone in a truck doesn't inspire confidence.</li>
<li><strong>Did they listen?</strong> Homeowners want to tell their story: the stain, the storm, the age of the roof.</li>
<li><strong>Did they get a straight answer?</strong> About the area, a rough price, how inspections work.</li>
<li><strong>Did they feel safe?</strong> For a leak, practical advice right away matters more than a sales pitch.</li>
<li><strong>Do they know what happens next?</strong> A date and time, not "we'll be in touch".</li>
<li><strong>Did it feel local and legitimate?</strong> Especially after storms, when out-of-town crews are calling too.</li></ol>
<h2>Small changes that win the call</h2>
<ul><li>Answer with the company name and your own name.</li><li>Ask "what's going on with the roof?" and let them talk.</li>
<li>For leaks: safety advice before anything else.</li><li>Give honest ranges instead of "it depends".</li>
<li>End with a booked time and what to expect.</li></ul>
<h2>Consistency is the hard part</h2>
<p>Anyone can do this on a quiet Tuesday morning. The challenge is doing it at 7pm, on Saturday, in the middle of a storm, and when
you're on a roof.</p>
<h2>A first call that's always the good one</h2>
<p>{brand} answers with your company name, listens, gives the safety advice you approve for leaks, answers from your prices and area,
books a specific time and explains what happens next, on every call and chat, at any hour. It introduces itself as your virtual
assistant, never as a person.</p>
""",
        "faq": [
            ("What do homeowners look for when calling a roofer?",
             "Whether someone answers, uses the company's name, listens, gives straight answers about area and price, offers safety advice for leaks, and books a clear next step."),
            ("Is price the most important thing for homeowners choosing a roofer?",
             "Price matters, but on the first call homeowners mostly judge responsiveness, trust and clarity. Many decide which roofer to invite for an inspection before price is discussed."),
            ("How should a roofing company answer the phone?",
             "With the company name, a friendly question about the problem, safety advice first for leaks, honest answers, and a booked inspection time."),
            ("Does {brand} sound like a real receptionist?",
             "It answers naturally with your company name and your chosen voice and tone, but it introduces itself as your virtual assistant and says it's an AI if asked."),
        ],
    },
    "first-90-days-ai-receptionist-roofing": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "First 90 days with an AI receptionist: what to measure",
        "title": "Your first 90 days with an AI receptionist: what roofing companies should measure",
        "description": "A 90-day plan for roofing companies adding an AI receptionist: what to set up, what to measure each month, and how to tell whether it's adding booked inspections and revenue.",
        "related": ["blog/set-up-ai-receptionist-checklist", "blog/roofing-kpis-monthly-numbers",
                    "blog/roofing-answering-service-faq", "blog/roofing-missed-call-revenue-worksheet"],
        "body": """
<p class="lead">An AI receptionist is a business decision, so measure it like one. Here's a simple 90-day plan for a roofing company:
what to set up, what to watch and how to decide whether it's paying for itself.</p>
<h2>Before you start: write down your baseline</h2>
<p>For the month before, note: new-customer calls, how many you answered, inspections booked, website inquiries, and signed jobs.
Your call log and calendar are enough. Without a baseline, you won't know what changed.</p>
<h2>Days 1 to 14: set up and tune</h2>
<ul><li>Paste your website, check every answer, especially prices and anything that sounds like a promise.</li>
<li>Add your service area, urgent-call rules and your own qualifying questions.</li>
<li>Connect your calendar and set inspection length and notice time.</li>
<li>Test it yourself: common questions, a leak, an out-of-area address, "can I talk to a person?".</li>
<li>Go live on the website and on missed calls first.</li>
<li>Read every conversation and fill the gaps. See the <a href="/blog/set-up-ai-receptionist-checklist">setup checklist</a>.</li></ul>
<h2>Days 15 to 45: widen and watch</h2>
<ul><li>Forward more calls once you trust the answers, for example after hours and when you're busy.</li>
<li>Check weekly: conversations, leads captured, calls answered, inspections booked.</li>
<li>Ask every new customer how they found you (add it as one of your questions).</li></ul>
<h2>Days 46 to 90: measure the money</h2>
<table class="cmp"><thead><tr><th>Compare with your baseline</th><th>Where to find it</th></tr></thead><tbody>
<tr><td>Calls answered</td><td>Your dashboard and phone log</td></tr><tr><td>Leads captured after hours</td><td>Your lead list in the dashboard</td></tr>
<tr><td>Inspections booked</td><td>Your calendar</td></tr><tr><td>Signed jobs from those leads</td><td>Your own records or CRM</td></tr>
<tr><td>Revenue from those jobs vs the monthly price</td><td>Your accounts</td></tr></tbody></table>
<h2>How to decide</h2>
<p>If the extra signed jobs, or even one, cover the monthly price several times, keep it and widen it. If they don't, look at why:
calls not forwarded, answers that need work, or a calendar that isn't connected. Fix those before deciding.</p>
<h2>With {brand}</h2>
<p>{brand} is free to set up and test, and you only pay when you put it live, with {intro}% off the first month and a 14-day
money-back guarantee on every payment. Your dashboard shows conversations, leads captured and calls answered for any dates, and you
can pause or cancel at any time. That's what makes a fair 90-day test possible.</p>
""",
        "faq": [
            ("How do I know if an AI receptionist is working for my roofing company?",
             "Write down a baseline first, then compare calls answered, after-hours leads, inspections booked, signed jobs and revenue against the monthly price after 60 to 90 days."),
            ("How long does it take to see results from an AI receptionist?",
             "Calls are answered from day one. Allow a few weeks to tune the answers and widen call forwarding, then judge on two to three months of bookings and signed jobs."),
            ("What should I measure in the first month?",
             "Conversations, leads captured, calls answered, inspections booked, and any questions it couldn't answer, which you should add."),
            ("Can I cancel {brand} if it doesn't work for me?",
             "Yes. There's no contract; you can cancel or pause any time from your dashboard, and every payment has a 14-day money-back guarantee."),
        ],
    },

    # ---------- roofing funnel and revenue, part three (December 2026) ----------
    "insurance-restoration-roofing-funnel": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "The insurance restoration roofing funnel",
        "title": "The insurance restoration roofing funnel: from storm call to final payment",
        "description": "The stages of an insurance restoration roofing job, where storm leads and revenue leak at each one, and how contractors keep jobs moving to final payment.",
        "related": ["blog/roofing-insurance-claim-conversations", "blog/hail-damage-roof-calls",
                    "blog/roofing-storm-week-phone-capacity", "blog/roofing-sales-funnel"],
        "body": """
<p class="lead">Insurance restoration work has a longer funnel than a retail roof: more steps, more people involved and more weeks
between the first call and the final check. Every extra step is a place where jobs stall. Here's the funnel, and where it leaks.</p>
<h2>The stages</h2>
<table class="cmp"><thead><tr><th>Stage</th><th>Where it leaks</th><th>Keep it moving</th></tr></thead><tbody>
<tr><td>1. Storm call or inquiry</td><td>Unanswered calls during the surge</td><td>Answer every caller; book by neighborhood</td></tr>
<tr><td>2. Inspection</td><td>No-shows, slow scheduling</td><td>Book on the first call; confirm</td></tr>
<tr><td>3. Homeowner decides to file</td><td>Confusion, fear of premiums</td><td>Explain the process plainly; the decision is theirs</td></tr>
<tr><td>4. Adjuster meeting</td><td>Roofer not there, damage missed</td><td>Offer to attend if the homeowner wants you</td></tr>
<tr><td>5. Claim decision</td><td>Denials, partial approvals, silence</td><td>Help the homeowner understand the paperwork</td></tr>
<tr><td>6. Contract and build</td><td>Long gaps, poor communication</td><td>Firm dates; daily updates during the job</td></tr>
<tr><td>7. Supplements and final payment</td><td>Missed items, paperwork delays</td><td>Document everything; submit promptly</td></tr>
<tr><td>8. Review and referrals</td><td>Never asked</td><td>Ask on completion; storms hit whole streets</td></tr></tbody></table>
<h2>Stay on the right side of the rules</h2>
<p>Rules about what a contractor can do in an insurance claim vary by state. In many states, only a licensed public adjuster can
negotiate a claim on a homeowner's behalf, and offering to cover or waive a deductible is often illegal. Know your state's rules, and
never promise that insurance will pay.</p>
<h2>Why stage 1 decides everything</h2>
<p>Storm leads are perishable. Homeowners call several companies, and out-of-town crews knock on doors the same week. The company
that answers, books an inspection and shows up first is usually the one whose name goes on the contract. A missed storm call isn't one
lost repair; it can be a lost insurance-funded replacement and the neighbors who follow.</p>
<h2>Communication keeps jobs alive</h2>
<p>Most stalls in stages 3 to 7 are silence: the homeowner doesn't know what's happening, so they doubt you. A short update at each
step ("the adjuster is booked for Thursday", "we've submitted the supplement") keeps the job yours.</p>
<h2>Where {brand} fits</h2>
<p>{brand} handles stage 1 and the start of stage 2: it answers every storm call and website chat, asks your questions (leak now,
roof age, claim filed, adjuster date), books inspections into free slots and puts active leaks through to your phone. It answers
general questions about how your inspections work with insurance in your own words, and never promises a claim outcome. The claim,
the build and the paperwork stay with your team.</p>
""",
        "faq": [
            ("What are the steps in an insurance roofing job?",
             "Typically: the storm call, an inspection, the homeowner filing a claim, the adjuster meeting, the claim decision, the contract and build, supplements and final payment, and the review and referrals."),
            ("Can a roofing contractor negotiate an insurance claim?",
             "It depends on the state. In many states only a licensed public adjuster can negotiate a claim on a homeowner's behalf. Know your state's rules and never promise that insurance will pay."),
            ("Why do insurance roofing jobs stall?",
             "Usually because of silence: the homeowner doesn't know what's happening between the inspection, the adjuster, the decision and the build. Regular short updates keep jobs moving."),
            ("Does {brand} help with insurance claims?",
             "It answers storm calls, asks whether a claim is filed and the adjuster date, books inspections and explains your process in your words. It never promises claim outcomes; the claim stays with your team."),
        ],
    },
    "roof-repair-to-replacement-pipeline": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Turning roof repair customers into replacements",
        "title": "Turning roof repair customers into future replacements: a simple pipeline",
        "description": "How roofers turn small repair calls into a pipeline of future replacements: honest condition reports, records, check-ins and being the first call later.",
        "related": ["blog/roofing-customer-lifetime-value", "blog/roof-repair-or-replace-conversation",
                    "blog/roof-maintenance-plans", "blog/roofing-sales-funnel"],
        "body": """
<p class="lead">Many roofers treat repair calls as low-value interruptions. The smart ones treat them as the start of a
replacement pipeline: every repair customer has a roof that will need replacing one day, and they'll call the roofer they trust.</p>
<h2>Step 1: answer the repair call properly</h2>
<p>A $300 repair caller who reaches voicemail calls someone else, and that someone becomes their roofer. Answering small calls fast
is how the pipeline starts.</p>
<h2>Step 2: leave an honest condition report</h2>
<p>After every repair, give the homeowner a short note with photos: what you fixed, the overall condition of the roof, its rough age
and how many years you'd expect it to last. No pressure, just facts. When they're ready, they'll remember who told them the truth.</p>
<h2>Step 3: keep a simple record</h2>
<table class="cmp"><thead><tr><th>Field</th><th>Example</th></tr></thead><tbody>
<tr><td>Address and contact</td><td>Sam Jones, 80211</td></tr><tr><td>Roof type and age</td><td>Asphalt shingle, about 17 years</td></tr>
<tr><td>Work done</td><td>Replaced vent boot, 6 shingles</td></tr><tr><td>Condition</td><td>Fair; granule loss on south side</td></tr>
<tr><td>Expected replacement window</td><td>3 to 6 years</td></tr><tr><td>Next check-in</td><td>Next spring</td></tr></tbody></table>
<h2>Step 4: check in, lightly</h2>
<p>A once-a-year note before storm season or a free gutter check keeps you in mind. Offer a <a href="/blog/roof-maintenance-plans">
maintenance plan</a> to customers who want one.</p>
<h2>Step 5: be easy to reach when it's time</h2>
<p>Years later, the homeowner searches their email or Google for your name and calls. If nobody answers, the pipeline you built
leaks at the very end.</p>
<h2>Where {brand} fits</h2>
<p>{brand} answers repair calls as carefully as replacement calls, asks the roof's age (one of your own questions), books the visit and
sends you the lead, so the record starts with good information. And when past customers call back years later, it answers at any
hour. The condition reports and check-ins stay with your team.</p>
""",
        "faq": [
            ("How do roofers turn repair customers into replacement jobs?",
             "Answer repair calls quickly, leave an honest condition report with photos and an expected replacement window, keep a simple record, check in yearly and be easy to reach when the time comes."),
            ("Should roofers bother with small repair jobs?",
             "Yes. Repair customers have roofs that will need replacing, and many will call the roofer who helped them honestly before."),
            ("What should a roof condition report include?",
             "Photos, the work done, the roof's type and rough age, its overall condition and an honest estimate of how many years it has left."),
            ("Does {brand} treat small repair calls seriously?",
             "Yes. It answers every call, gives your repair price ranges, asks your questions such as roof age, books the visit and sends you the lead."),
        ],
    },
    "recover-unbooked-roofing-leads": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Recovering roofing leads that didn't book",
        "title": "Leads that didn't book: a simple recovery routine for roofing companies",
        "description": "What to do with roofing leads that called or chatted but didn't book an inspection: sort them, follow up at the right times, and win back jobs you've already paid for.",
        "related": ["blog/roofing-booking-rate", "blog/follow-up-roofing-estimates",
                    "blog/roofing-callback-trap", "blog/track-roofing-leads"],
        "body": """
<p class="lead">Every week, some homeowners get their questions answered and then don't book. Many aren't lost; they're busy,
waiting on a spouse or not quite ready. A simple recovery routine wins a share of them back, at no extra marketing cost.</p>
<h2>Sort them first</h2>
<table class="cmp"><thead><tr><th>Group</th><th>Example</th><th>Next step</th></tr></thead><tbody>
<tr><td>Ready soon</td><td>"Let me check with my husband"</td><td>Follow up in 1 to 2 days</td></tr>
<tr><td>Researching</td><td>"Just getting a ballpark"</td><td>Follow up in a week; send useful info</td></tr>
<tr><td>Waiting on something</td><td>Adjuster visit, selling the house, tax refund</td><td>Follow up after that date</td></tr>
<tr><td>Not a fit</td><td>Outside your area, work you don't do</td><td>Refer them on; no follow-up</td></tr></tbody></table>
<h2>The follow-up routine</h2>
<ol><li><strong>Day 1 or 2:</strong> a short call or message: "You asked about your roof leak on Tuesday. Would Thursday at 10 suit for
a free inspection?"</li>
<li><strong>Day 7:</strong> one more, with something useful: what to watch for, a link to your reviews.</li>
<li><strong>Their date:</strong> for people waiting on something, follow up when it's passed.</li>
<li><strong>Then stop.</strong> Two or three polite contacts, not ten.</li></ol>
<h2>Make it someone's job</h2>
<p>Recovery only happens if someone owns it. Twenty minutes, twice a week, with the list of unbooked leads in front of them.</p>
<h2>Respect the rules</h2>
<p>Follow-up calls and texts to people who contacted you are normal business, but automated texting and calling have legal rules
in the US. If you use automation, check the consent requirements first.</p>
<h2>Where {brand} fits</h2>
<p>{brand} captures every lead with the details and a summary of the conversation, including the ones that didn't book and why, and
emails each one to you. Your dashboard lists them all, and you can export them as a CSV file for your follow-up list. {brand}
doesn't make the follow-up calls or send texts: that part is yours.</p>
""",
        "faq": [
            ("What should I do with roofing leads that didn't book?",
             "Sort them by readiness, follow up within a day or two with a specific time, again after a week, and after any date they were waiting for. Stop after two or three polite contacts."),
            ("How many times should a roofer follow up with a lead?",
             "Two or three polite contacts is usually enough: soon after the inquiry, about a week later, and after any date they mentioned."),
            ("Are follow-up texts to roofing leads legal?",
             "Personal follow-up to people who contacted you is normal business, but automated calls and texts have US legal rules, including consent requirements. Check them before using automation."),
            ("Does {brand} follow up with leads?",
             "No. It captures every lead with a conversation summary, emails it to you and lists it in your dashboard for export. Follow-up calls and messages stay with your team."),
        ],
    },
    "roofing-estimate-turnaround-time": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing estimate turnaround: why speed wins jobs",
        "title": "Estimate turnaround: why fast roofing estimates win more jobs",
        "description": "Why the time between a roof inspection and the estimate decides many jobs, how to deliver same-day or next-day estimates, and how to free up the time to do it.",
        "related": ["blog/roofing-estimates-homeowners-accept", "blog/follow-up-roofing-estimates",
                    "blog/roofing-owner-time-bottleneck", "blog/roofing-sales-funnel"],
        "body": """
<p class="lead">You've answered the call, booked the inspection and been on the roof. Then the estimate takes five days, and the
homeowner signs with a roofer who sent theirs the next morning. Turnaround is one of the most overlooked stages of the roofing
funnel.</p>
<h2>Why slow estimates lose jobs</h2>
<ul><li>The homeowner is still getting other quotes. The first clear one sets the standard.</li>
<li>Urgency fades. A leak that was urgent on Monday is "we'll think about it" by Friday.</li>
<li>Silence feels like disinterest.</li></ul>
<h2>How to deliver estimates faster</h2>
<ol><li><strong>Use a template</strong> for your common jobs: repair, replacement by material, gutters.</li>
<li><strong>Measure efficiently</strong>: aerial measurement reports or apps can speed up replacements.</li>
<li><strong>Write it before you leave the driveway</strong> for simple repairs.</li>
<li><strong>Set a promise and keep it</strong>: "You'll have it by tomorrow at noon."</li>
<li><strong>Send photos with it</strong>, so the homeowner can see what you saw.</li>
<li><strong>Block estimate time</strong> in your day, so it doesn't get pushed to midnight.</li></ol>
<h2>Present it, don't just send it</h2>
<p>Where you can, walk through the estimate on the spot or on a short call: the options, what's included, the warranty and the timeline.
A PDF in an inbox competes with three others.</p>
<h2>Find the time for it</h2>
<p>The reason estimates are slow is usually the owner's day: inspections, crews and constant phone calls. Taking the routine calls
off your plate is often what makes same-day estimates possible.</p>
<h2>Where {brand} fits</h2>
<p>{brand} doesn't write estimates. It gives you back the time to write them: it answers your calls and website chats, answers routine
questions and books inspections, and only interrupts you for active leaks or the calls you choose. And when homeowners call to ask
"when will I get my estimate?", it can tell them your usual turnaround in your own words.</p>
""",
        "faq": [
            ("How fast should a roofing estimate be sent?",
             "As fast as you can do it well: same day for simple repairs and within a day or two for replacements. Tell the homeowner when to expect it, and keep the promise."),
            ("Why do slow roofing estimates lose jobs?",
             "Homeowners are comparing roofers, urgency fades, and silence feels like disinterest. The first clear, professional estimate often sets the standard."),
            ("How can roofers write estimates faster?",
             "Use templates for common jobs, efficient measuring, write simple ones on site, block time for estimates and reduce interruptions during the day."),
            ("Does {brand} write roofing estimates?",
             "No. It frees your time by answering calls and chats and booking inspections, and it can tell homeowners your usual estimate turnaround."),
        ],
    },
    "commercial-roofing-funnel-property-managers": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "The commercial roofing funnel: property managers",
        "title": "The commercial roofing funnel: winning property managers and building owners",
        "description": "How the commercial roofing sales funnel differs from residential, what property managers expect at each stage, and why responsiveness wins long-term accounts.",
        "related": ["blog/commercial-roofing-calls", "blog/commercial-vs-residential-roofing-phone-intake",
                    "blog/flat-roof-questions", "blog/roof-maintenance-plans"],
        "body": """
<p class="lead">Commercial roofing works differently from residential. Fewer, larger customers; repeat work across many
buildings; and decision-makers who value reliability over a slightly lower price. One property manager who trusts you can be worth more
than a hundred homeowners.</p>
<h2>The commercial funnel</h2>
<table class="cmp"><thead><tr><th>Stage</th><th>What the property manager expects</th></tr></thead><tbody>
<tr><td>1. First contact (often a leak)</td><td>Answered quickly, including after hours</td></tr>
<tr><td>2. Service call</td><td>A clear arrival time and a work order or PO process</td></tr>
<tr><td>3. Repair and report</td><td>Photos, a written report and an invoice that matches</td></tr>
<tr><td>4. Proposal for larger work</td><td>Options, budgets, and timing around tenants</td></tr>
<tr><td>5. Approval</td><td>Often by an owner or board; the paperwork must be complete</td></tr>
<tr><td>6. Project</td><td>Safety, tenant communication, minimal disruption</td></tr>
<tr><td>7. Ongoing account</td><td>Maintenance agreements, priority response, more buildings</td></tr></tbody></table>
<h2>Why responsiveness wins accounts</h2>
<p>A property manager with water dripping onto a tenant's inventory calls whoever answers. If that's you, and you show up when you
said, you've started a relationship. If it's voicemail, they've found another roofer, possibly for every building they manage.</p>
<h2>What property managers need from you</h2>
<ul><li>A certificate of insurance on request, quickly.</li><li>A clear process for work orders, purchase orders and not-to-exceed amounts.</li>
<li>Photos and short written reports for owners.</li><li>Invoices that match the work order.</li><li>A direct contact who answers.</li></ul>
<h2>Grow the account</h2>
<p>After a good first job, offer a roof survey of their other buildings and a <a href="/blog/roof-maintenance-plans">maintenance
agreement</a>. Regular inspections catch problems before tenants do, and they keep you as the first call.</p>
<h2>Where {brand} fits</h2>
<p>{brand} answers commercial calls at any hour: it asks for the building, the property manager's details, the problem, whether water
is reaching occupied space or equipment, and any work order or PO number (as your own questions), and puts urgent leaks through to
your phone. It answers general questions about your commercial services in your own words. Proposals and contracts stay with your team.</p>
""",
        "faq": [
            ("How is commercial roofing sales different from residential?",
             "Customers are fewer and larger, work repeats across buildings, decisions often involve owners or boards, and reliability and paperwork matter as much as price."),
            ("How do roofers win property management accounts?",
             "Answer leak calls quickly, show up when promised, provide clear reports, photos and matching invoices, supply certificates of insurance promptly, then offer surveys and maintenance agreements."),
            ("What do property managers expect from a roofing contractor?",
             "Fast response, a clear work order or PO process, photos and written reports, matching invoices, insurance certificates and a direct contact who answers."),
            ("Can {brand} take commercial roofing calls?",
             "Yes. It asks your commercial questions, such as the building, work order number and whether water is reaching occupied space, and puts urgent leaks through to your phone."),
        ],
    },
    "roofing-revenue-calendar": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "A roofing revenue calendar: month by month",
        "title": "A roofing revenue calendar: what homeowners call about, month by month",
        "description": "A month-by-month guide to what US homeowners call roofers about, from ice dams to hail season and fall gutter work, and how to prepare ahead of each.",
        "related": ["blog/roofing-slow-season-work", "blog/storm-season-playbook-roofers",
                    "blog/ice-dam-calls-roofers", "blog/roofing-storm-week-phone-capacity"],
        "body": """
<p class="lead">Roofing demand follows the weather. Knowing what homeowners will call about next month lets you prepare the
answers, the marketing and the capacity before the calls arrive, instead of scrambling when they do. Adjust this to your region.</p>
<h2>The calendar</h2>
<table class="cmp"><thead><tr><th>When</th><th>What homeowners call about</th><th>Prepare</th></tr></thead><tbody>
<tr><td>December to February</td><td>Ice dams, leaks from snow melt, wind damage, emergency repairs</td><td>Ice dam answers; on-call rota; book spring work</td></tr>
<tr><td>March to May</td><td>Spring inspections, winter damage, hail in many regions</td><td>Storm questions; inspection capacity</td></tr>
<tr><td>June to August</td><td>Replacements, storms; hurricane season begins on the Atlantic coast</td><td>Crew scheduling; storm-week plan</td></tr>
<tr><td>September to November</td><td>Pre-winter checks, gutter cleaning, last replacements before cold</td><td>Gutter offers; maintenance plan renewals</td></tr></tbody></table>
<h2>Use the quiet months</h2>
<ul><li>Contact past customers for inspections and gutter work.</li><li>Sell <a href="/blog/roof-maintenance-plans">maintenance plans</a>.</li>
<li>Update your website and Google profile with the season's questions.</li><li>Get reviews from the busy season's customers.</li></ul>
<h2>Prepare your answers before each season</h2>
<p>Each season brings its own questions: "Is this ice dam dangerous?", "Do I have hail damage?", "Can you do the roof before winter?"
Write the answers before the calls start, and put them on your website.</p>
<h2>Plan capacity for the peaks</h2>
<p>Storm peaks are when answering breaks down. Decide in advance who answers, what's urgent, and how inspections are booked. See
<a href="/blog/roofing-storm-week-phone-capacity">storm week math</a>.</p>
<h2>Where {brand} fits</h2>
<p>Before each season, add that season's answers to {brand}: ice dam advice in winter, hail questions in spring, gutter offers in fall.
It answers them on every call and chat at any hour, books the right visits and sends urgent calls to you, so each peak is answered and
each quiet month is booked.</p>
""",
        "faq": [
            ("When is roofing busy season?",
             "It varies by region, but many US roofers are busiest from spring through fall, with storm peaks after hail, wind and hurricanes. Winter brings ice dam and emergency calls in cold climates."),
            ("What do roofers do in winter?",
             "Emergency repairs, ice dam calls, booking spring work, selling maintenance plans, contacting past customers and updating their website and reviews."),
            ("How should a roofing company prepare for storm season?",
             "Write answers to storm questions in advance, plan who answers the phone and how inspections are booked, set urgency rules and add answering capacity before storms arrive."),
            ("Can I update {brand}'s answers for each season?",
             "Yes. You can add or edit answers in your dashboard at any time, such as ice dam advice in winter or hail questions in spring."),
        ],
    },
    "roofing-funnel-as-you-grow": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "How the roofing funnel changes as you grow",
        "title": "From owner-operator to three crews: how your roofing funnel changes as you grow",
        "description": "How a roofing company's lead handling must change as it grows, from the owner answering everything to an office team, and what breaks first at each step.",
        "related": ["blog/roofing-owner-time-bottleneck", "blog/roofing-company-hire-receptionist",
                    "blog/starting-a-roofing-company", "blog/roofing-sales-funnel"],
        "body": """
<p class="lead">The way you handle leads with one truck won't work with three crews, and what works with three crews will break at
ten. Knowing what breaks next lets you fix it before it costs you jobs.</p>
<h2>Stage 1: owner-operator</h2>
<p><strong>How leads are handled:</strong> the owner's cell phone, voicemail, texts at night.<br>
<strong>What breaks first:</strong> calls missed on roofs and while driving; estimates written at midnight.<br>
<strong>Fix:</strong> hand off the phone first (see <a href="/blog/roofing-owner-time-bottleneck">the owner as bottleneck</a>), keep
a simple lead list, book inspections on the first call.</p>
<h2>Stage 2: two or three crews</h2>
<p><strong>How leads are handled:</strong> the owner sells, a family member or part-timer answers some calls.<br>
<strong>What breaks first:</strong> inconsistent answers, leads lost between people, nobody owning follow-up.<br>
<strong>Fix:</strong> one set of answers and qualifying questions, one shared calendar, one lead list, and someone who owns follow-up.</p>
<h2>Stage 3: an office and sales team</h2>
<p><strong>How leads are handled:</strong> an office manager, estimators, maybe a CRM.<br>
<strong>What breaks first:</strong> after-hours and storm overflow; office hours don't match when homeowners call.<br>
<strong>Fix:</strong> cover evenings, weekends and surges; measure answer rate and booking rate by source.</p>
<h2>Stage 4: multiple locations</h2>
<p><strong>What breaks first:</strong> different answers in each branch, and no single view of leads.<br>
<strong>Fix:</strong> shared standards for answering and booking, reporting across branches.</p>
<h2>What stays the same at every stage</h2>
<p>Answer every lead, answer it well, and book the inspection on the first contact. The tools change; the principle doesn't.</p>
<h2>{brand} at each stage</h2>
<ul><li><strong>Owner-operator:</strong> answers every call and chat so you can stay on the roof.</li>
<li><strong>Small team:</strong> the same answers and questions on every lead, team members on the Pro plan and above.</li>
<li><strong>Office team:</strong> covers after hours and overflow, and hands calls to your office by your forwarding rules.</li>
<li><strong>Several locations:</strong> the Business plan covers several websites; Enterprise is priced around your branches.</li></ul>
""",
        "faq": [
            ("How should lead handling change as a roofing company grows?",
             "Owner-operators need to hand off the phone; small teams need one set of answers, one calendar and one lead list; office teams need after-hours and storm cover; multi-location companies need shared standards and reporting."),
            ("What breaks first when a roofing company grows?",
             "Usually answering: calls missed on roofs at first, then inconsistent answers between people, then after-hours and storm overflow once there's an office."),
            ("When should a roofing company get an office manager?",
             "When the owner's time on calls, scheduling and paperwork is clearly limiting sales and quality. Many hand off the phone to a service or AI receptionist first."),
            ("Does {brand} work for larger roofing companies?",
             "Yes. Team members are on the Pro plan and above, the Business plan covers several websites, and Enterprise is priced around multiple branches."),
        ],
    },
    "roofing-lead-sources-compared": {
        "date": NEW3, "topic": "roofing",
        "seo_title": "Roofing lead sources compared: which converts?",
        "title": "Inbound, door-knocking, referrals or bought leads: how roofing lead sources compare",
        "description": "How the main roofing lead sources compare on cost, trust, competition and how quickly you must respond, and why every source depends on answering the phone.",
        "related": ["blog/roofing-cost-per-signed-job", "blog/shared-roofing-leads-worth-it",
                    "blog/roofing-referral-program", "blog/google-local-services-ads-roofers"],
        "body": """
<p class="lead">Roofing leads come from many places, and they don't behave the same way. A referral who already trusts you is
nothing like a shared lead sold to four other roofers. Understanding the differences tells you where to spend and how to respond.</p>
<h2>How the sources compare</h2>
<table class="cmp"><thead><tr><th>Source</th><th>Trust at first contact</th><th>Competition</th><th>How fast you must respond</th></tr></thead><tbody>
<tr><td>Referrals</td><td>High</td><td>Low</td><td>Fast, but they'll often wait a little</td></tr>
<tr><td>Past customers</td><td>High</td><td>Low</td><td>Fast</td></tr>
<tr><td>Google Business Profile and organic search</td><td>Medium</td><td>Medium</td><td>Very fast: they're comparing</td></tr>
<tr><td>Google Local Services Ads</td><td>Medium</td><td>Medium</td><td>Very fast</td></tr>
<tr><td>Shared lead marketplaces</td><td>Low</td><td>High: sold to several roofers</td><td>Immediately</td></tr>
<tr><td>Door-knocking and canvassing</td><td>Low to medium</td><td>Varies</td><td>Follow up while it's fresh</td></tr>
<tr><td>Yard signs and trucks</td><td>Medium: they saw your work</td><td>Low</td><td>Fast</td></tr></tbody></table>
<h2>What the table means</h2>
<ul><li><strong>The higher the competition, the more speed matters.</strong> For shared leads and search, the first roofer to answer
usually wins.</li>
<li><strong>High-trust sources are the cheapest jobs you'll ever win</strong>, so invest in reviews, referrals and past customers.</li>
<li><strong>Every source ends in a phone call or a website visit.</strong> If that moment fails, the source doesn't matter.</li></ul>
<h2>Measure each source honestly</h2>
<p>Ask every lead how they found you, and calculate <a href="/blog/roofing-cost-per-signed-job">cost per signed job</a> for each source.
Cut the ones that don't produce jobs; spend more on the ones that do.</p>
<h2>Where {brand} fits</h2>
<p>Whatever the source, the lead arrives as a call or a website visit. {brand} answers both, at any hour, immediately, which matters
most for the competitive sources. It asks how they heard about you, so the source arrives with every lead, and it books the inspection
on the first contact.</p>
""",
        "faq": [
            ("What is the best lead source for roofing companies?",
             "Referrals and past customers usually convert best and cost least. Search, Google profiles and Local Services Ads bring volume. Shared leads are the most competitive. Measure cost per signed job for each."),
            ("Why do shared roofing leads convert poorly?",
             "Because the same homeowner is often sold to several roofers, so only the fastest responder usually wins, and trust at first contact is low."),
            ("How do I know which roofing marketing works?",
             "Ask every lead how they found you and calculate cost per signed job by source over a few months."),
            ("Does {brand} record where leads come from?",
             "Yes. Add 'How did you hear about us?' as one of your own questions and the answer arrives with every lead, ready to export."),
        ],
    },

    # ---------- roofing: buyer questions that support the roofer page (December 2026) ----------
    "roofing-answering-service-cost": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "How much does a roofing answering service cost?",
        "title": "How much does a roofing answering service cost? Pricing models, hidden costs and storm months",
        "description": "How roofing answering services and AI receptionists are priced, the costs that show up in storm months, and how to compare quotes on a busy month, not a quiet one.",
        "related": ["industry/roofers", "blog/answering-service-for-roofers",
                    "blog/roofing-answering-service-vs-ai-receptionist", "blog/ai-receptionist-cost"],
        "body": """
<p class="lead">Most roofers compare answering services on the monthly price. The bill that matters is the one after a hailstorm,
when the phone rings all evening. Here's how the main pricing models work, where the extra costs hide, and how to compare them
fairly.</p>
<h2>The three pricing models</h2>
<table class="cmp"><thead><tr><th>Model</th><th>How it's billed</th><th>What to watch in a roofing business</th></tr></thead><tbody>
<tr><td>Per minute (live answering service)</td><td>A monthly base plus minutes used</td><td>Storm weeks multiply minutes; long leak calls cost the most</td></tr>
<tr><td>Per call (live answering service)</td><td>A set fee for each call answered</td><td>Spam, wrong numbers and hang-ups may count as calls</td></tr>
<tr><td>Flat monthly (most AI receptionists)</td><td>A fixed price with an allowance of messages and minutes</td><td>What happens when you reach the allowance</td></tr></tbody></table>
<h2>The costs that don't show on the pricing page</h2>
<ul><li><strong>After-hours and weekend rates.</strong> Some live services charge more for nights and holidays, which is exactly when roof
leaks call.</li>
<li><strong>Setup and script fees.</strong> A one-off charge to write your call script, and sometimes another to change it.</li>
<li><strong>Spam and robocalls.</strong> Billed like any other call or minute on some plans.</li>
<li><strong>Minimum terms.</strong> A contract or notice period that outlasts a bad experience.</li>
<li><strong>The calls it still misses.</strong> A service that queues callers during a storm surge can be cheap and still cost you jobs.</li></ul>
<h2>Compare on a storm month, not a quiet one</h2>
<p>Ask every provider the same question: "What would my bill be in a month with three times our usual calls?" Here's an example
with made-up numbers, to show why it matters:</p>
<table class="cmp"><thead><tr><th></th><th>Quiet month</th><th>Storm month</th></tr></thead><tbody>
<tr><td>Calls answered</td><td>150</td><td>450</td></tr>
<tr><td>Per-minute service, 4 minutes a call at $1.50 a minute</td><td>$900</td><td>$2,700</td></tr>
<tr><td>Flat monthly plan</td><td>The plan price</td><td>The plan price, if the calls fit the allowance</td></tr></tbody></table>
<p>Your numbers will be different. The point is that a per-minute bill grows with your busiest weeks, and a flat price doesn't,
as long as the plan fits.</p>
<h2>What {brand} costs</h2>
{plans_table}
<p>Phone answering is on the Business plan: you keep your number and forward calls to your assistant's number, for example the ones
you miss or the ones after hours. There's no setup fee and no contract, your first month is {intro}% off, and you can set up and test
it on your own business free before you pay. See <a href="/ai-receptionist-for-roofers">how the AI receptionist for roofers
works</a>.</p>
<h2>Questions to ask any provider</h2>
<ol><li>What would my bill be in a storm month?</li><li>Do nights, weekends and holidays cost more?</li>
<li>Do spam calls and hang-ups count?</li><li>Is there a setup fee, and does changing my script cost extra?</li>
<li>What happens to the tenth caller in the same five minutes?</li><li>Is there a contract or notice period?</li></ol>
""",
        "faq": [
            ("How much does a roofing answering service cost?",
             "It depends on the model: live services usually charge per minute or per call on top of a monthly base, while most AI receptionists charge a flat monthly price with an allowance. {brand} plans start {price_from}."),
            ("Why do answering service bills go up after storms?",
             "Per-minute and per-call services bill for every call answered, so a storm week with several times the usual calls can multiply the bill. Flat monthly plans stay the same while calls fit the allowance."),
            ("Do answering services charge for spam calls?",
             "Some do, because a spam call uses minutes or counts as a call. Ask before you sign up."),
            ("Is there a setup fee for {brand}?",
             "No. There's no setup fee and no contract. You can set it up and test it free, and your first month is {intro}% off."),
        ],
    },
    "ai-receptionist-roofing-example-calls": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "AI receptionist for roofers: 6 example calls",
        "title": "What an AI receptionist sounds like on roofing calls: 6 example conversations",
        "description": "Six example calls to a roofing company answered by an AI receptionist: a leak at night, a hail inspection, a price question, a sales call and more.",
        "related": ["industry/roofers", "blog/roof-leak-call-script",
                    "blog/what-homeowners-judge-on-first-call", "blog/qualify-roofing-leads-on-the-phone"],
        "body": """
<p class="lead">It's hard to judge an AI receptionist from a feature list. Here are six calls a roofing company gets every week,
and how {brand} handles each one. These are examples written to show how it works: the company, names, numbers and prices are made
up. Yours answers from your own prices, service area and rules.</p>
<h2>1. A leak at 11 p.m.</h2>
<div class="convo" aria-label="Example conversation">
<p class="a">Thanks for calling Summit Roofing. This call is recorded. I'm Summit's virtual assistant: how can I help?</p>
<p class="c">Water's coming through my kitchen ceiling. It's pouring outside.</p>
<p class="a">I'm sorry, let's get you help now. If you can, move valuables away, put a bucket under the drip and keep away from any
wet outlets or light fittings. What's the address?</p>
<p class="c">412 Elm Street, 80211.</p>
<p class="a">Thank you. I'm putting you through to our on-call roofer now.</p></div>
<p>Active leaks follow your forwarding rules: straight through to your on-call phone, or an urgent alert to you right away if
nobody picks up, with the address and details already taken.</p>
<h2>2. Booking a hail inspection</h2>
<div class="convo" aria-label="Example conversation">
<p class="c">We had hail on Tuesday. Can someone check the roof?</p>
<p class="a">Yes, we do free storm inspections in your area. Is anything leaking inside right now?</p>
<p class="c">No, just dents on the gutters.</p>
<p class="a">Good. I have Thursday at 10 a.m. or Friday at 2 p.m. Which suits you?</p>
<p class="c">Thursday.</p>
<p class="a">Booked for Thursday at 10. Can I take your name, number and address?</p></div>
<p>It books into free slots in your calendar and sends you the lead with the answers to your own questions, such as roof age or
whether a claim is filed.</p>
<h2>3. "How much is a new roof?"</h2>
<div class="convo" aria-label="Example conversation">
<p class="c">Roughly what does a roof replacement cost?</p>
<p class="a">For an average home in our area, most asphalt shingle replacements are $9,000 to $16,000. The exact price depends on
size, pitch and materials, and we confirm it after a free inspection. Would you like to book one?</p></div>
<p>It only gives the price ranges you've approved, and always says the final price comes after the inspection. See
<a href="/blog/roofing-price-questions">how roofers should answer price questions</a>.</p>
<h2>4. A caller outside your area</h2>
<div class="convo" aria-label="Example conversation">
<p class="c">Do you cover Boulder?</p>
<p class="a">I'm sorry, Boulder is outside our service area, so we wouldn't be able to help with this one.</p></div>
<p>It checks the towns or ZIP codes you list, and doesn't book jobs you won't travel to.</p>
<h2>5. A sales call</h2>
<div class="convo" aria-label="Example conversation">
<p class="c">Hi, I'm calling about a lead generation offer for roofing companies.</p>
<p class="a">Thanks. I can take a message for the team: what's your name, company and number?</p></div>
<p>Sales calls are taken as a message, not put through to you, so they don't interrupt you on a roof.</p>
<h2>6. "Are you a real person?"</h2>
<div class="convo" aria-label="Example conversation">
<p class="c">Am I talking to a real person?</p>
<p class="a">No, I'm Summit Roofing's virtual assistant, an AI. I can answer questions, book an inspection, or take your details for
the team.</p></div>
<p>{brand} never pretends to be a person, and it says plainly that it's an AI if anyone asks.</p>
<h2>What you get after each call</h2>
<p>Every conversation is in your dashboard with its transcript, and calls can be played back. New leads are emailed to you with the
details and a summary. See <a href="/ai-receptionist-for-roofers">the AI receptionist for roofers</a> for the full picture, or set it
up and test it on your own business free.</p>
""",
        "faq": [
            ("What does an AI receptionist say when a roofing customer calls?",
             "It answers with your company name, says it's your virtual assistant, and then answers questions from your own information, books inspections or takes details, and puts urgent calls through to you."),
            ("Can an AI receptionist handle a roof leak emergency?",
             "Yes. {brand} gives simple safety advice you've approved, takes the address and puts the call through to your on-call phone, or sends you an urgent alert if nobody answers."),
            ("Does an AI receptionist tell callers it's not a person?",
             "{brand} introduces itself as your virtual assistant and says plainly that it's an AI if anyone asks. It never pretends to be a person."),
            ("Can I listen to the calls?",
             "Yes. Calls are recorded after a short notice to the caller, and every call is in your dashboard with its transcript and playback."),
        ],
    },
    "is-ai-receptionist-worth-it-roofers": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "Is an AI receptionist worth it for roofers?",
        "title": "Is an AI receptionist worth it for a roofing company? An honest break-even check",
        "description": "How to work out whether an AI receptionist pays for itself in a roofing company, using your own missed calls and job values, and the cases where it isn't worth it.",
        "related": ["industry/roofers", "blog/roofing-missed-call-revenue-worksheet",
                    "blog/what-is-a-roofing-phone-call-worth", "blog/roofing-answering-service-cost"],
        "body": """
<p class="lead">An AI receptionist is worth it for a roofing company if it wins back more jobs each month than it costs. You don't
need to guess: you can check it with three numbers from your own business.</p>
<h2>The three numbers you need</h2>
<ol><li><strong>Calls you don't answer in a month.</strong> Your phone provider's call log shows them. Count after-hours calls too.</li>
<li><strong>How many answered calls become signed jobs.</strong> If 10 answered calls usually produce 1 job, that's 1 in 10.</li>
<li><strong>Your average profit per job</strong>, not the job price: what's left after materials and labor.</li></ol>
<h2>The break-even check</h2>
<p>An example with made-up numbers:</p>
<table class="cmp"><thead><tr><th>Step</th><th>Example</th></tr></thead><tbody>
<tr><td>Missed calls a month</td><td>40</td></tr>
<tr><td>Of those, real roofing leads (not spam or existing customers)</td><td>20</td></tr>
<tr><td>Jobs you'd expect from 20 answered leads, at 1 in 10</td><td>2</td></tr>
<tr><td>Average profit per job</td><td>$1,500</td></tr>
<tr><td>Profit from those calls each month</td><td>$3,000</td></tr></tbody></table>
<p>If the monthly cost is well below that figure, it pays for itself, even if only half of those leads would have booked. Plug in
your own numbers with the <a href="/blog/roofing-missed-call-revenue-worksheet">missed-call revenue worksheet</a>.</p>
<h2>What's harder to count, but real</h2>
<ul><li>Time back: fewer calls answered from a ladder or while driving.</li>
<li>Storm weeks: every caller answered at once, instead of a full voicemail box.</li>
<li>The first impression: a homeowner who gets an answer at 9 p.m. remembers who picked up.</li></ul>
<h2>When it isn't worth it</h2>
<p>Be honest about these before you buy:</p>
<ul><li><strong>You already answer almost every call</strong>, day and night, and you're happy doing it.</li>
<li><strong>Most of your callers speak Spanish.</strong> {brand} answers in English only for now.</li>
<li><strong>You want outbound calling.</strong> It answers incoming calls and chats; it doesn't call leads back or make sales calls.</li>
<li><strong>Your work is mostly a few commercial accounts</strong> with a staffed office in your working hours.</li></ul>
<h2>Test it before you decide</h2>
<p>You can set {brand} up and test it on your own business free, then put it live with {intro}% off your first month and cancel any
time. Run it for a month on the calls you miss, count the leads it caught, and decide on real numbers. See
<a href="/ai-receptionist-for-roofers">what the AI receptionist for roofers handles</a>.</p>
""",
        "faq": [
            ("Is an AI receptionist worth it for a roofing company?",
             "It is if it wins back more profit each month than it costs. Count your missed calls, how many answered calls become jobs, and your average profit per job, then compare that with the monthly price."),
            ("How do I know how many calls my roofing company misses?",
             "Your phone provider's call log or app shows missed and unanswered calls. Include evenings and weekends, and leave out spam and existing customers."),
            ("When is an AI receptionist not worth it for roofers?",
             "When you already answer nearly every call, when most callers need another language, when you want outbound calling, or when your work is a few commercial accounts with a staffed office."),
            ("Can I try {brand} before paying?",
             "Yes. You can set it up and test it on your own business free. When you put it live, your first month is {intro}% off and you can cancel any time."),
        ],
    },
    "will-homeowners-talk-to-ai-receptionist": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "Will homeowners talk to an AI receptionist?",
        "title": "Will homeowners talk to an AI receptionist? Roofers' worries, answered honestly",
        "description": "Roofers worry that homeowners will hang up on an AI receptionist. Here's what callers care about, what the real alternative is, and how to keep the personal touch.",
        "related": ["industry/roofers", "blog/what-homeowners-judge-on-first-call",
                    "blog/ai-receptionist-roofing-example-calls", "blog/ai-receptionist-pros-and-cons"],
        "body": """
<p class="lead">"My customers want to talk to a person" is the most common worry roofers have about an AI receptionist. It's a fair
worry. Here's an honest look at what homeowners actually want when they call, and where an AI receptionist fits.</p>
<h2>Compare it with what really happens now</h2>
<p>The real choice is rarely "AI or you". When you're on a roof, driving or asleep, the caller gets voicemail. Many homeowners don't
leave a message: they call the next roofer. So the honest question is whether a homeowner prefers an AI that answers, helps and books
them in, or a voicemail greeting.</p>
<h2>What homeowners care about on the first call</h2>
<ul><li>Someone answers.</li><li>They get a straight answer: do you cover my area, roughly what does it cost, when can you come?</li>
<li>Something happens next: an inspection booked, or a clear promise of a call.</li><li>If it's an emergency, it reaches a person fast.</li></ul>
<p>An AI receptionist can do the first three on every call, and put emergencies through to you. See
<a href="/blog/what-homeowners-judge-on-first-call">what homeowners judge on the first call</a>.</p>
<h2>The worries, one by one</h2>
<h3>"Older customers won't like it."</h3>
<p>Some won't, and that's fine. Anyone who asks for a person is handed over to your team: put through when someone's available,
or their details taken for a quick call back when nobody is.</p>
<h3>"It'll sound robotic."</h3>
<p>You choose its name, voice and tone, and it answers with your company name. Listen to your own test calls before going live and
judge for yourself.</p>
<h3>"Customers will feel tricked."</h3>
<p>{brand} never pretends to be a person. It introduces itself as your virtual assistant and says it's an AI if asked. Callers also
hear a short notice that the call is recorded.</p>
<h3>"It'll get something wrong."</h3>
<p>It answers from the information you've approved, and when it doesn't know, it says so and takes the details for you. Every
conversation is in your dashboard, so you can check what it said and improve its answers.</p>
<h2>Keep the personal touch where it counts</h2>
<p>Let the AI receptionist handle the first contact, the routine questions and the booking. Keep the personal touch for the
inspection, the estimate and the job itself, which is where homeowners decide whether they trust you.</p>
<p>See <a href="/ai-receptionist-for-roofers">how the AI receptionist for roofers works</a>, and test it on your own business free.</p>
""",
        "faq": [
            ("Do homeowners mind talking to an AI receptionist?",
             "Some prefer a person, but most callers mainly want an answer, a straight reply and a next step. Compared with voicemail, which many callers hang up on, an AI that answers and books is often the better experience."),
            ("Can callers ask for a real person?",
             "Yes. {brand} hands anyone who asks for a person over to your team: put through when someone's available, or their details taken for a call back when nobody is."),
            ("Does the AI pretend to be a human?",
             "No. {brand} introduces itself as your virtual assistant and says plainly it's an AI if anyone asks."),
            ("Can I choose how it sounds?",
             "Yes. You choose its name, voice and tone, and it greets callers with your company name."),
        ],
    },
    "switch-roofing-answering-service-to-ai": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "Switching from an answering service to AI: roofers",
        "title": "Switching from a live answering service to an AI receptionist: a checklist for roofers",
        "description": "A checklist for roofers moving from a live answering service to an AI receptionist: what to copy over, how to test, and how to switch without missing calls.",
        "related": ["industry/roofers", "blog/roofing-answering-service-vs-ai-receptionist",
                    "blog/set-up-ai-receptionist-checklist", "blog/roofing-answering-service-cost"],
        "body": """
<p class="lead">If you already pay a live answering service, switching to an AI receptionist isn't a leap in the dark. Done in
order, you can test the new setup properly and move over without a single call going unanswered.</p>
<h2>Step 1: check your current contract</h2>
<p>Find the notice period and any end date, so you don't pay for both longer than you need to.</p>
<h2>Step 2: copy over what your service already knows</h2>
<ul><li>Your call script and greeting.</li><li>The questions they ask every caller.</li>
<li>Your service area, price ranges and the answers to common questions.</li>
<li>Your on-call list: who gets emergencies, at which times.</li>
<li>What counts as urgent: an active leak, storm damage, water near wiring.</li></ul>
<h2>Step 3: set up and test the AI receptionist</h2>
<p>Add your answers, questions and forwarding rules, then test it the way a homeowner would: a leak at night, a price question, an
out-of-area caller, a sales call. Read the transcripts and fix anything that isn't right. Testing is free.</p>
<h2>Step 4: start with one slice of calls</h2>
<p>Forward one kind of call first, such as after-hours calls, while your live service keeps the rest. Compare the results for a week
or two: leads captured, details taken, inspections booked.</p>
<h2>Step 5: move the rest, then give notice</h2>
<p>When you're happy, forward the remaining calls you want covered, and only then give notice to your old service. Keep your
business number throughout: customers notice nothing except that someone always answers.</p>
<h2>What changes for you</h2>
<table class="cmp"><thead><tr><th></th><th>Typical live service</th><th>{brand}</th></tr></thead><tbody>
<tr><td>Price</td><td>Often per minute or per call</td><td>Flat monthly plan with an allowance</td></tr>
<tr><td>Storm surges</td><td>Callers may queue</td><td>Every caller answered at once</td></tr>
<tr><td>Questions</td><td>Usually a message for you</td><td>Answered from your prices and service area</td></tr>
<tr><td>Inspections</td><td>Varies by service</td><td>Booked into free slots in your calendar</td></tr>
<tr><td>Website chat</td><td>Usually separate</td><td>Same assistant, same answers</td></tr>
<tr><td>Language</td><td>Some offer Spanish</td><td>English only for now</td></tr></tbody></table>
<p>See <a href="/ai-receptionist-for-roofers">the AI receptionist and answering service for roofers</a> for everything it handles.</p>
""",
        "faq": [
            ("How do I switch from an answering service to an AI receptionist?",
             "Check your contract's notice period, copy over your script, questions and on-call rules, set up and test the AI receptionist, forward one slice of calls first, then move the rest before giving notice."),
            ("Can I keep my phone number when I switch?",
             "Yes. You keep your business number and forward calls to your assistant's number, for example the ones you miss or the ones after hours."),
            ("Can I run both services at the same time?",
             "Yes. Many businesses forward one kind of call, such as after-hours calls, to the AI receptionist while the old service handles the rest, then compare."),
            ("Does {brand} answer in Spanish like some answering services?",
             "Not yet. {brand} answers in English only, on calls and in chat."),
        ],
    },

    # ---------- AI receptionist and AI virtual assistant: supporting guides (December 2026) ----------
    "ai-receptionist-features": {
        "date": NEW5, "topic": "start",
        "seo_title": "AI receptionist features: what each one does",
        "title": "AI receptionist features explained: what each one does and which ones matter",
        "description": "AI receptionist features in plain English: 24/7 answering, booking, lead capture, urgent routing, transcripts and more, and which ones matter most.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/questions-to-ask-before-buying-ai-receptionist",
                    "blog/ai-receptionist-glossary", "compare/ai-receptionist-vs-answering-service"],
        "body": """
<p class="lead">Every AI receptionist lists features. Not every feature matters to a small business that mostly needs its phone
answered and its leads captured. Here's what each common feature does, and what to ask about it. If you're new to the idea, start
with <a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is</a>.</p>
<h2>The core features</h2>
<table class="cmp"><thead><tr><th>Feature</th><th>What it does</th><th>What to ask</th></tr></thead><tbody>
<tr><td>24/7 answering</td><td>Picks up every call and chat, day and night</td><td>Does it answer several callers at once?</td></tr>
<tr><td>Answers from your information</td><td>Replies to questions about prices, area and services from what you've approved</td><td>What happens when it doesn't know?</td></tr>
<tr><td>Lead capture</td><td>Takes the name, number and what the caller needs</td><td>Can I add my own questions?</td></tr>
<tr><td>Booking</td><td>Offers free times and books the appointment</td><td>Which calendars does it work with?</td></tr>
<tr><td>Urgent routing</td><td>Puts emergencies through to a person</td><td>Who decides what's urgent: me or the software?</td></tr>
<tr><td>Hand-over to a person</td><td>Passes the caller to your team when they ask</td><td>What happens if nobody picks up?</td></tr>
<tr><td>Transcripts and recordings</td><td>Keeps every conversation for you to read or play back</td><td>Do callers hear a recording notice?</td></tr>
<tr><td>Website chat</td><td>The same assistant answers on your website</td><td>Is it a separate product and price?</td></tr>
<tr><td>Lead alerts</td><td>Tells you about each new lead</td><td>By email, text or app?</td></tr></tbody></table>
<h2>The features that matter most for a small business</h2>
<ol><li><strong>It answers everyone, at once.</strong> The busiest hour is when calls get missed.</li>
<li><strong>It doesn't guess.</strong> Prices and promises should come only from answers you've approved.</li>
<li><strong>It books, not just takes messages.</strong> A booked appointment is worth more than a callback request.</li>
<li><strong>Emergencies reach a person.</strong> Fast, by your rules.</li>
<li><strong>You can check its work.</strong> Every transcript, every call.</li></ol>
<h2>Features to look at closely</h2>
<ul><li><strong>"Unlimited" anything.</strong> Read what happens at the limit.</li>
<li><strong>Integrations.</strong> Useful if they connect to tools you already use; irrelevant if not.</li>
<li><strong>Languages.</strong> Check the ones your callers actually speak.</li>
<li><strong>Outbound calling.</strong> A different product: answering and calling out are separate jobs.</li></ul>
<h2>What {brand} includes, and what it doesn't</h2>
<p>{brand} is an <a href="/">AI receptionist</a> for roofing companies and other local businesses. It answers calls and website chats
24/7, answers from your approved information, asks your own questions, books into Google Calendar, puts urgent calls through by your
forwarding rules, emails you every lead and keeps every transcript and recording in your dashboard. It doesn't send text messages,
make outbound calls or connect to CRMs yet, and it answers in English only. You can test it free on your own business.</p>
""",
        "faq": [
            ("What features should an AI receptionist have?",
             "At minimum: 24/7 answering of several callers at once, answers from information you approve, lead capture with your own questions, booking, urgent routing to a person, and transcripts you can check."),
            ("Can an AI receptionist book appointments?",
             "Many can. {brand} books straight into Google Calendar and only offers times you're free."),
            ("Does an AI receptionist record calls?",
             "Many do. {brand} records calls after a short notice to the caller, and keeps every transcript and recording in your dashboard."),
            ("Does {brand} connect to my CRM?",
             "Not directly yet. Leads arrive by email and in your dashboard, where you can export them as a CSV file."),
        ],
    },
    "ai-receptionist-myths": {
        "date": NEW5, "topic": "start",
        "seo_title": "7 myths about AI receptionists",
        "title": "7 myths about AI receptionists, and what's actually true",
        "description": "Common beliefs about AI receptionists, from 'it pretends to be human' to 'callers always hang up', checked against how a well-built AI receptionist actually works.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-pros-and-cons",
                    "blog/will-callers-know-its-ai", "blog/will-homeowners-talk-to-ai-receptionist"],
        "body": """
<p class="lead">AI receptionists are new enough that most of what business owners hear about them is secondhand. Some of it is
true. A lot of it describes old phone menus or badly set-up chatbots. Here are seven common myths, and the reality.</p>
<h2>Myth 1: "It pretends to be a person"</h2>
<p>A good one doesn't. {brand} introduces itself as your virtual assistant and says plainly that it's an AI if anyone asks. Ask any
provider how theirs answers "Am I talking to a real person?"</p>
<h2>Myth 2: "It makes things up"</h2>
<p>General-purpose AI tools can invent answers. An AI receptionist built for business should answer only from information you've
approved, and say "I don't know, I'll have the team call you" when it isn't sure. Test this before you buy: ask it something it
shouldn't know.</p>
<h2>Myth 3: "Callers always hang up on AI"</h2>
<p>Some callers prefer a person, and they should be able to reach one. But the realistic alternative is usually voicemail, which many
callers hang up on too. Callers mostly want an answer and a next step.</p>
<h2>Myth 4: "It's the same as a phone menu"</h2>
<p>"Press 1 for sales" is a phone menu (an IVR). An AI receptionist holds a conversation: it understands the question, answers it,
and books or routes the caller. See <a href="/compare/ai-receptionist-vs-phone-menu">AI receptionist vs phone menu</a>.</p>
<h2>Myth 5: "It's only for big companies"</h2>
<p>The opposite is often true. A one-truck business misses the most calls, because the owner is the receptionist. A flat monthly
price makes it affordable for small teams.</p>
<h2>Myth 6: "It replaces your staff"</h2>
<p>It covers the calls your team can't get to: after hours, when the line is busy, or when everyone's on a job. Anything that needs a
person is handed to your team.</p>
<h2>Myth 7: "It takes weeks to set up"</h2>
<p>A modern AI receptionist learns from your website and the answers you approve. {brand} builds a draft profile from your site for you
to check, and you can test it on your own business before it answers a single customer.</p>
<h2>What's actually true</h2>
<p>An <a href="/">AI receptionist</a> is a practical tool with clear limits: it answers, captures and books well, and it hands off
what needs a person. Read <a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is and how it works</a>, or the honest
<a href="/blog/ai-receptionist-pros-and-cons">pros and cons</a>.</p>
""",
        "faq": [
            ("Do AI receptionists pretend to be human?",
             "Well-built ones don't. {brand} introduces itself as your virtual assistant and says it's an AI if anyone asks."),
            ("Do AI receptionists make up answers?",
             "They shouldn't. A business AI receptionist should answer only from information you've approved and offer a call back when it doesn't know."),
            ("Is an AI receptionist the same as an IVR phone menu?",
             "No. A phone menu asks callers to press buttons. An AI receptionist holds a conversation, answers questions and books or routes the caller."),
            ("Is an AI receptionist only for large businesses?",
             "No. Small businesses, where the owner often answers the phone, usually miss the most calls and benefit the most."),
        ],
    },
    "ai-receptionist-glossary": {
        "date": NEW5, "topic": "start",
        "seo_title": "AI receptionist glossary: terms explained",
        "title": "AI receptionist glossary: the terms explained in plain English",
        "description": "Plain-English definitions of AI receptionist terms: virtual receptionist, AI virtual assistant, answering service, IVR, call forwarding and more.",
        "related": ["blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-virtual-receptionist",
                    "compare/ai-receptionist-vs-answering-service", "blog/ai-receptionist-features"],
        "body": """
<p class="lead">Shopping for call answering means wading through jargon. Here's what the terms mean, in plain English, grouped by
where you'll meet them.</p>
<h2>Kinds of service</h2>
<p><strong>AI receptionist.</strong> Software that answers a business's phone calls and website chats, answers questions from the
business's own information, takes details, books appointments and passes urgent calls to a person. See
<a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is</a>.</p>
<p><strong>AI virtual receptionist, AI-powered receptionist, AI phone receptionist.</strong> Other names for an AI receptionist.</p>
<p><strong>AI virtual assistant.</strong> A broad term. It can mean an AI receptionist that talks to customers, or a general AI tool
that helps you with your own work. See <a href="/blog/ai-virtual-assistant-for-small-business">AI virtual assistants for small
business</a>.</p>
<p><strong>Virtual receptionist.</strong> Usually a real person, working remotely, who answers calls for several businesses.</p>
<p><strong>Answering service.</strong> A team of people answering calls for many businesses from a script, usually taking messages.</p>
<p><strong>Call center.</strong> A larger operation handling high call volumes, often for one company's customer service or sales.</p>
<p><strong>IVR (phone menu) or auto attendant.</strong> "Press 1 for sales, 2 for support." It routes calls by button presses but
doesn't hold a conversation.</p>
<h2>How calls reach it</h2>
<p><strong>Call forwarding.</strong> Sending calls from your number to another number, such as your AI receptionist's.</p>
<p><strong>No-answer forwarding.</strong> Forwarding only the calls you don't pick up after a few rings.</p>
<p><strong>After-hours forwarding.</strong> Forwarding calls outside your office hours.</p>
<p><strong>Porting.</strong> Moving your phone number to a different provider. Not needed if you forward calls instead.</p>
<h2>During the call</h2>
<p><strong>Greeting.</strong> The first words callers hear, usually with your business name.</p>
<p><strong>Recording notice.</strong> A short message telling callers the call is recorded.</p>
<p><strong>Qualifying questions.</strong> The questions that tell you whether a lead is a fit, such as location, budget or urgency.</p>
<p><strong>Triage.</strong> Sorting calls by urgency, such as an active leak versus a quote request.</p>
<p><strong>Warm transfer.</strong> Passing a caller to a person with an introduction. <strong>Cold transfer</strong> passes them
without one.</p>
<p><strong>Escalation or hand-over.</strong> Passing a conversation to a person, because it's urgent or the caller asked.</p>
<p><strong>Concurrent calls.</strong> How many calls can be answered at the same time.</p>
<h2>After the call</h2>
<p><strong>Lead.</strong> A potential customer's details and what they need.</p>
<p><strong>Transcript.</strong> A written record of the conversation.</p>
<p><strong>Call summary.</strong> A short version of what the caller wanted and what happens next.</p>
<p><strong>Booking rate.</strong> The share of calls that end in a booked appointment.</p>
<h2>Under the hood</h2>
<p><strong>Speech recognition.</strong> Turning the caller's spoken words into text.</p>
<p><strong>Large language model (LLM).</strong> The kind of AI that understands and writes language, used to understand callers and
phrase replies.</p>
<p><strong>Knowledge base or answer bank.</strong> The approved information an AI receptionist answers from.</p>
<p><strong>Hallucination.</strong> When an AI states something untrue with confidence. A business AI receptionist should answer only
from approved information to avoid it.</p>
<p><strong>Text-to-speech.</strong> Turning the reply into a spoken voice.</p>
<p>{brand} is an <a href="/">AI receptionist</a> for roofing companies and other local businesses.</p>
""",
        "faq": [
            ("What is the difference between a virtual receptionist and an AI receptionist?",
             "A virtual receptionist is usually a real person answering remotely. An AI receptionist is software that answers calls and chats, answers questions and books appointments."),
            ("What is a warm transfer?",
             "Passing a caller to a person with an introduction, so they don't have to repeat themselves. A cold transfer passes them without one."),
            ("What is no-answer call forwarding?",
             "A phone setting that forwards only the calls you don't pick up after a few rings, for example to an AI receptionist."),
            ("What is an AI hallucination?",
             "When an AI states something untrue with confidence. Business AI receptionists avoid it by answering only from information the business has approved."),
        ],
    },
    "ai-virtual-assistant-for-small-business": {
        "date": NEW5, "topic": "start",
        "seo_title": "AI virtual assistant for small business: which kind?",
        "title": "AI virtual assistant for small business: the kind that talks to customers vs the kind that helps you",
        "description": "'AI virtual assistant' means different things. Here's the difference between customer-facing AI assistants, back-office AI tools and human virtual assistants.",
        "related": ["blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-virtual-receptionist",
                    "blog/ai-receptionist-glossary", "blog/best-ai-receptionist-small-business"],
        "body": """
<p class="lead">Search for "AI virtual assistant" and you'll find three different things: tools that help you with your own work,
remote people who do admin, and AI that answers your customers. They solve different problems. Here's how to tell which one you
need.</p>
<h2>The three kinds</h2>
<table class="cmp"><thead><tr><th></th><th>Back-office AI assistant</th><th>Human virtual assistant</th><th>Customer-facing AI assistant</th></tr></thead><tbody>
<tr><td>Who it talks to</td><td>You</td><td>You, and sometimes customers</td><td>Your customers</td></tr>
<tr><td>Typical jobs</td><td>Drafting emails, summaries, ideas</td><td>Admin, inbox, scheduling, data entry</td><td>Answering calls and chats, booking, capturing leads</td></tr>
<tr><td>Hours</td><td>Whenever you use it</td><td>Their working hours</td><td>24/7</td></tr>
<tr><td>Several customers at once</td><td>Not its job</td><td>One at a time</td><td>Yes</td></tr>
<tr><td>Pricing</td><td>Usually a subscription</td><td>Usually hourly or monthly</td><td>Usually a flat monthly plan</td></tr></tbody></table>
<h2>Which problem are you solving?</h2>
<ul><li><strong>"I'm buried in admin."</strong> A back-office AI tool or a human virtual assistant.</li>
<li><strong>"I miss calls and website inquiries."</strong> A customer-facing AI assistant, often called an
<a href="/blog/what-is-an-ai-receptionist">AI receptionist</a>.</li>
<li><strong>"Both."</strong> Start with the one that loses you money. Missed inquiries are lost revenue; admin is lost time.</li></ul>
<h2>What a customer-facing AI virtual assistant should do</h2>
<ol><li>Answer every call and website chat, at any hour, several at once.</li>
<li>Answer questions only from information you've approved.</li><li>Take the details you need and ask your own questions.</li>
<li>Book appointments into your calendar.</li><li>Pass urgent calls, and anyone who asks for a person, to your team.</li>
<li>Say plainly that it's an AI if asked.</li><li>Show you every conversation.</li></ol>
<h2>What it shouldn't be expected to do</h2>
<p>Run your business. It won't write your estimates, chase late invoices or decide on refunds. Those stay with you or the tools you
use for them.</p>
<h2>Where {brand} fits</h2>
<p>{brand} is the customer-facing kind: an <a href="/">AI receptionist</a> that introduces itself to callers as your virtual
assistant. It answers calls and website chats 24/7, books into Google Calendar, emails you every lead and hands urgent calls to you.
It's built first for <a href="/ai-receptionist-for-roofers">roofing companies</a> and works for other local businesses too.</p>
""",
        "faq": [
            ("What is an AI virtual assistant for small business?",
             "It can mean a back-office AI tool that helps you with your own work, or a customer-facing AI that answers calls and chats, books appointments and captures leads, often called an AI receptionist."),
            ("Is an AI virtual assistant the same as an AI receptionist?",
             "A customer-facing AI virtual assistant that answers calls and chats is effectively an AI receptionist. Back-office AI assistants that help with your own work are different."),
            ("Should I hire a virtual assistant or use AI?",
             "It depends on the problem. For admin work, a human virtual assistant or back-office AI tool helps. For missed calls and inquiries, a customer-facing AI that answers 24/7 is usually the better fit."),
            ("Does {brand} work as a virtual assistant for my business?",
             "{brand} is a customer-facing AI assistant: it answers your calls and website chats, books appointments and sends you leads. It doesn't do back-office admin."),
        ],
    },
    "ai-virtual-assistant-for-roofers": {
        "date": NEW5, "topic": "roofing",
        "seo_title": "AI virtual assistant for roofers: what it takes over",
        "title": "AI virtual assistant for roofing companies: which office jobs it can take over, and which it can't",
        "description": "Which roofing office tasks an AI virtual assistant can take over (calls, chats, inspection booking, lead details) and which still need a person, with an honest split.",
        "related": ["industry/roofers", "blog/roofing-owner-time-bottleneck",
                    "blog/roofing-company-hire-receptionist", "blog/ai-virtual-assistant-for-small-business"],
        "body": """
<p class="lead">A roofing office runs on dozens of small jobs, and the owner often does most of them. An AI virtual assistant can
take some of them off your plate today. Others still need a person. Here's an honest split.</p>
<h2>The roofing office, task by task</h2>
<table class="cmp"><thead><tr><th>Task</th><th>AI assistant ({brand})</th><th>Still yours</th></tr></thead><tbody>
<tr><td>Answering calls, day and night</td><td>Yes, every caller at once</td><td></td></tr>
<tr><td>Website chat</td><td>Yes, with the same answers</td><td></td></tr>
<tr><td>"Do you cover my area?"</td><td>Yes, from your towns or ZIP codes</td><td></td></tr>
<tr><td>"Roughly what does it cost?"</td><td>Yes, from your approved price ranges</td><td>The final price</td></tr>
<tr><td>Booking inspections</td><td>Yes, into free slots in Google Calendar</td><td></td></tr>
<tr><td>Active leaks and storm damage</td><td>Safety advice, the address, then straight to your on-call phone</td><td>The repair</td></tr>
<tr><td>Lead details and summaries</td><td>Yes, emailed to you and in your dashboard</td><td></td></tr>
<tr><td>Writing estimates</td><td>No</td><td>Yes</td></tr>
<tr><td>Follow-up calls and texts</td><td>No: it doesn't call out or send texts</td><td>Yes</td></tr>
<tr><td>Insurance paperwork and supplements</td><td>No</td><td>Yes</td></tr>
<tr><td>Invoices and payments</td><td>No</td><td>Yes</td></tr>
<tr><td>Updating your CRM</td><td>Not directly: export leads as CSV</td><td>Yes</td></tr>
<tr><td>Spanish-speaking callers</td><td>Not yet: English only</td><td>Yes</td></tr></tbody></table>
<h2>How to split the work</h2>
<p>Give the AI assistant the first contact: every call and chat answered, questions handled, inspections booked, emergencies routed.
Keep the people for what wins and delivers jobs: the inspection, the estimate, the follow-up and the work itself. For many small
roofing companies, that's the difference between needing a full-time office hire now and later. See
<a href="/blog/roofing-owner-time-bottleneck">what roofing owners should hand off first</a>.</p>
<h2>What the first week looks like</h2>
<ol><li>{brand} reads your website and builds a draft profile for you to check.</li>
<li>You add your price ranges, service area, questions and on-call rules.</li>
<li>You test it with your own calls and chats, free.</li>
<li>You forward the calls you want covered, such as missed and after-hours calls, and add the chat to your website.</li></ol>
<p>See everything it handles on the <a href="/ai-receptionist-for-roofers">roofing answering service and AI receptionist</a> page.</p>
""",
        "faq": [
            ("What can an AI virtual assistant do for a roofing company?",
             "Answer calls and website chats 24/7, answer area and price questions from your information, book inspections, route active leaks to your on-call phone and send you every lead with the details."),
            ("What can't an AI assistant do for roofers?",
             "Write estimates, make follow-up calls or send texts, handle insurance paperwork, invoice customers or update your CRM directly. {brand} also answers in English only for now."),
            ("Can an AI assistant replace a roofing office manager?",
             "Not entirely. It can take over first contact (calls, chats, booking and lead details), which often delays the need for a full-time office hire, but estimates, follow-up and paperwork still need a person."),
            ("How long does it take to set up?",
             "{brand} builds a draft from your website for you to check; you add prices, area and rules, test it free and then forward your calls."),
        ],
    },
}


def post_faqs(p):
    """Every (question, answer) on a post or comparison: its grouped questions (`faq_groups`, a question hub) then `faq`."""
    return [qa for _, items in p.get("faq_groups") or [] for qa in items] + list(p.get("faq") or [])


# the order on /blog within each topic heading (TOPICS); the 404 page suggests the first three
POST_ORDER = ["what-is-an-ai-receptionist", "ai-receptionist-cost", "best-ai-receptionist-small-business",
              "ai-receptionist-pros-and-cons", "questions-to-ask-before-buying-ai-receptionist", "set-up-ai-receptionist-checklist",
              "will-callers-know-its-ai", "forward-calls-to-ai-receptionist",
              "ai-receptionist-emergencies-angry-callers", "uk-ai-call-recording-gdpr-small-business", "us-call-recording-consent-ai-receptionist",
              "stop-missing-calls-on-the-job", "how-fast-to-respond-to-leads", "how-much-does-a-missed-call-cost-trades",
              "after-hours-answering-options", "after-hours-call-script",
              "does-my-website-need-a-chatbot", "add-chat-to-your-website", "ai-voice-agent-vs-missed-call-text-back",
              "website-visitors-to-booked-jobs", "google-local-services-ads-calls",
              "roofing-answering-service-faq", "roofing-sales-funnel", "roofing-missed-call-revenue-worksheet",
              "roofing-lead-response-first-five-minutes", "after-hours-roofing-leads-revenue", "roofing-cost-per-signed-job",
              "roofing-kpis-monthly-numbers", "grow-roofing-revenue-without-more-ads", "roofing-owner-time-bottleneck",
              "what-is-a-roofing-phone-call-worth", "roofing-callback-trap", "roofing-booking-rate", "roofing-storm-week-phone-capacity",
              "roofing-customer-lifetime-value", "what-homeowners-judge-on-first-call", "roofing-lead-audit-call-your-own-company",
              "first-90-days-ai-receptionist-roofing", "insurance-restoration-roofing-funnel", "roof-repair-to-replacement-pipeline", "recover-unbooked-roofing-leads", "roofing-estimate-turnaround-time", "commercial-roofing-funnel-property-managers", "roofing-revenue-calendar", "roofing-funnel-as-you-grow", "roofing-lead-sources-compared", "roofing-answering-service-cost", "ai-receptionist-roofing-example-calls", "is-ai-receptionist-worth-it-roofers", "will-homeowners-talk-to-ai-receptionist", "switch-roofing-answering-service-to-ai", "ai-receptionist-features", "ai-receptionist-myths", "ai-receptionist-glossary", "ai-virtual-assistant-for-small-business", "ai-virtual-assistant-for-roofers",
              "how-roofers-get-more-leads", "roofing-answering-service-vs-ai-receptionist",
              "emergency-roof-tarp-leak-dispatch-workflow", "commercial-vs-residential-roofing-phone-intake",
              "ai-receptionist-for-small-roofing-company", "answering-service-for-roofers",
              "roof-leak-call-script", "storm-season-playbook-roofers", "hail-damage-roof-calls", "google-local-services-ads-roofers",
              "roofing-price-questions", "google-business-profile-for-roofers", "get-more-roofing-reviews", "roofing-website-that-gets-calls",
              "roofing-insurance-claim-conversations", "how-to-answer-the-phone-roofing-company", "roof-inspection-checklist",
              "roofing-estimates-homeowners-accept", "follow-up-roofing-estimates", "roofing-markup-vs-margin",
              "shared-roofing-leads-worth-it", "roofing-slow-season-work", "questions-customers-ask-roofers",
              "qualify-roofing-leads-on-the-phone", "book-roof-inspections-online", "roofing-website-chat",
              "roofing-voicemail-greeting", "local-roofers-vs-storm-chasers", "roof-financing-questions",
              "roofing-seo-local-search", "roofing-social-media-what-to-post", "roofing-referral-program", "roofing-crm-small-company",
              "roof-repair-or-replace-conversation", "roofing-warranty-questions", "roof-replacement-day-communication",
              "metal-roofing-questions", "gutter-company-calls",
              "ice-dam-calls-roofers", "flat-roof-questions", "chimney-skylight-leak-calls", "solar-panels-roof-replacement",
              "roof-certification-home-sale", "roofing-permit-hoa-questions", "roof-maintenance-plans", "starting-a-roofing-company",
              "should-roofers-charge-for-inspections", "reduce-roof-inspection-no-shows", "respond-to-negative-roofing-reviews",
              "nextdoor-marketing-roofers", "roofing-truck-wraps-yard-signs",
              "commercial-roofing-calls", "track-roofing-leads", "roofing-company-hire-receptionist",
              "how-plumbers-get-more-calls", "plumbing-emergency-call-triage", "plumbing-price-questions-on-the-phone",
              "water-heater-replacement-questions", "sewer-line-drain-questions",
              "hvac-no-heat-no-cool-call-script", "hvac-seasonal-call-rush", "hvac-maintenance-agreements", "heat-pump-questions-hvac",
              "how-electricians-get-more-leads", "electrical-emergency-calls", "ev-charger-installation-questions", "electrical-panel-upgrade-questions",
              "24-7-emergency-answering-plumbers-hvac-roofers",
              "dental-new-patient-phone-calls", "dental-practice-missed-calls", "dental-after-hours-calls", "ai-receptionist-dental-hipaa",
              "dental-cancellations-no-shows", "dental-membership-plan-questions",
              "salon-questions-before-booking", "salon-answer-phone-while-with-client", "salon-late-night-bookings-no-shows",
              "salon-cancellation-policy-wording", "barbershop-phone-calls-walk-ins"]
TOPICS = [("roofing", "For roofing companies"), ("start", "AI receptionists explained"), ("leads", "Never miss an inquiry"),
          ("trades", "For plumbers, HVAC and electricians"), ("appointments", "For dental practices and salons")]

SITE_FAQS = [
    ("Pricing, trials & billing", [
        ("How much does {brand} cost?",
         "Monthly plans start {price_from}, with lower annual billing rates and {intro}% off your first month. There are no setup fees or long-term contracts."),
        ("Can I try {brand} before paying?",
         "Yes. You can create your account, paste your website, inspect your drafted business profile and answers, and test conversations free in the playground before paying to go live."),
        ("Are there any setup fees, hidden call charges or cancellation penalties?",
         "No setup fees and no lock-in contracts. Every plan is covered by a 14-day money-back guarantee and can be paused or canceled from your dashboard."),
        ("What currencies and payment methods do you accept?",
         "Plans are billed in USD ($) or GBP (£) by card (and supported checkout methods on our billing page). Prices exclude sales tax or VAT where applicable."),
    ]),
    ("Setup, website widget & phone numbers", [
        ("How fast can I get {brand} live on my website and phone line?",
         "Most businesses take around ten minutes: paste your website so {brand} drafts your profile and Q&As, verify anything important, paste one script tag onto your site and optionally forward calls."),
        ("Do I need a website to use {brand}?",
         "No. Even without a website you can fill in your services, price ranges and hours manually in the dashboard to power phone answering and bookings."),
        ("Can I keep my existing phone number?",
         "Yes. Set up conditional call forwarding from your cell phone or landline so {brand} picks up only when you're busy, unanswered after a few rings, or after hours—or assign a dedicated number in your dashboard."),
        ("How do website visitors interact with the widget?",
         "Visitors can type in the chat panel, dictate voice messages, or hold a live spoken call directly in their browser without downloading an app."),
    ]),
    ("Calls, emergencies & calendar booking", [
        ("What happens when an emergency call comes in outside business hours?",
         "{brand} identifies urgent situations (such as active water leaks, wet wiring, burst pipes or heating failures), shares calm safety advice, logs an urgent lead and forwards the call 24/7 to your on-call phone if connected."),
        ("Can I screen transferred calls before accepting them?",
         "Yes. With call whisper enabled, your phone plays a short summary of who's calling and why; press 1 to connect or 2 to send them back to the assistant for a callback note."),
        ("How does appointment booking work?",
         "Connect Google Calendar for direct two-way booking (plus Outlook or Apple calendar addresses to check busy times and subscribe to your bookings), set office hours, slot duration and time-off dates so {brand} only offers free slots."),
        ("How many calls and chats can it handle at the same time?",
         "Multiple concurrent phone calls and unlimited website chats simultaneously—customers aren't stuck on hold because your line is busy."),
    ]),
    ("Accuracy, security & data privacy", [
        ("Can {brand} quote exact prices from my price book without hallucinating?",
         "Yes. Every quote comes strictly from your approved price book and business facts. It refuses unauthorized discounts, won't promise excluded services, and turns unknown questions into a team callback request."),
        ("Does {brand} train third-party AI models on my customers' calls?",
         "No. Models run on dedicated infrastructure; your customers' calls and chats are never sent to external AI companies for model training or shared with other businesses."),
        ("Is {brand} suitable for US HIPAA medical records?",
         "No. {brand} is not HIPAA compliant and should not be used to collect or store protected patient health information."),
        ("How do team roles and account security work?",
         "Dashboards support role-based access (Owner, Manager, Rep), breached-password screening, login brute-force lockouts, and TOTP two-factor authentication (2FA)."),
    ]),
]
