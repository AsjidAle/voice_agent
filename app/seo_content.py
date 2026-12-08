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

# when the home page and index pages last changed (sitemap lastmod)
HOME_UPDATED = date(2026, 12, 8)

# ---------- industries: /ai-receptionist-for-<slug> ----------

INDUSTRIES = {
    "roofers": {
        "name": "Roofers", "updated": date(2026, 12, 8), "guides": ['blog/how-roofers-get-more-leads', 'blog/roofing-answering-service-vs-ai-receptionist',
                                                       'blog/emergency-roof-tarp-leak-dispatch-workflow', 'blog/commercial-vs-residential-roofing-phone-intake',
                                                       'blog/hail-damage-roof-calls', 'blog/google-local-services-ads-roofers', 'blog/roofing-seo-local-search',
                                                       'blog/roof-repair-or-replace-conversation', 'blog/gutter-company-calls', 'blog/answering-service-for-roofers', 'blog/roof-leak-call-script',
                                                       'blog/storm-season-playbook-roofers', 'blog/roofing-price-questions',
                                                       'blog/google-business-profile-for-roofers', 'blog/get-more-roofing-reviews',
                                                       'blog/roofing-website-that-gets-calls', 'blog/qualify-roofing-leads-on-the-phone'],
        "title": "AI receptionist for roofers",
        "description": "An AI receptionist and 24/7 answering service for roofing companies. {brand} answers calls and website "
                       "chats while you're up a ladder, quotes from your price list, books inspections and puts leaks through to you.",
        "kicker": "For roofing and gutter companies",
        "lead": "You can't answer the phone from a roof. {brand} picks up every call and website chat for you, answers from "
                "your own prices and service area, books the inspection and sends you the job with the details already taken.",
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
        "faq": [("Will it give homeowners the wrong price?", "No. It only quotes from the price ranges you set, always says the final "
                 "price is confirmed after an inspection, and if a customer names a price outside your range it passes them to you."),
                ("Can it book roof inspections?", "Yes. Connect your calendar and it offers real free slots, or it takes the details "
                 "and your team confirms the time."),
                ("Does it know which areas we cover?", "Yes. You list your towns and ZIP codes (or a radius) and it checks every "
                 "inquiry against them before booking."),
                ("What if a customer wants to talk to a person?", "It hands the conversation to your team and tells the customer "
                 "when to expect a reply. You can take over a live chat from your phone.")],
    },
    "plumbers": {
        "name": "Plumbers", "updated": NEW2, "guides": ['blog/how-plumbers-get-more-calls', 'blog/plumbing-emergency-call-triage', 'blog/plumbing-price-questions-on-the-phone',
                                                         'blog/google-local-services-ads-calls', 'blog/after-hours-answering-options', 'blog/forward-calls-to-ai-receptionist'],
        "title": "AI receptionist for plumbers",
        "description": "Never miss a plumbing job again. {brand} is an AI receptionist that answers calls and chats 24/7, "
                       "triages burst pipes and leaks, books service calls and sends you every lead with the details.",
        "kicker": "For plumbers and heating contractors",
        "lead": "Plumbing calls don't wait for you to finish the job you're on. {brand} answers right away, works out "
                "what's urgent, books the routine work and gets emergencies to you in seconds.",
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
        "faq": [("Will it tell people to do repairs themselves?", "No. It only gives the safety steps you approve, like finding "
                 "the main water shut-off, and never attempts DIY advice beyond that."),
                ("Can it tell a dripping faucet from a burst pipe?", "Yes. You decide what counts as urgent, and it asks the right "
                 "questions before deciding whether to wake you."),
                ("Does it work on my website and my phone line?", "Yes. It answers your website chat, can speak with callers in "
                 "the browser, and with a phone number connected it answers real calls."),
                ("How long does it take to set up?", "About ten minutes. It reads your website to learn your services and prices, "
                 "then you check its answers before it goes live.")],
    },
    "electricians": {
        "name": "Electricians", "updated": NEW2, "guides": ['blog/how-electricians-get-more-leads', 'blog/electrical-emergency-calls', 'blog/ev-charger-installation-questions',
                                                             'blog/google-local-services-ads-calls', 'blog/stop-missing-calls-on-the-job', 'blog/forward-calls-to-ai-receptionist'],
        "title": "AI receptionist for electricians",
        "description": "An AI receptionist for electricians that answers calls and website chats 24/7, quotes from your rates, "
                       "books jobs and sends power-loss emergencies straight to you.",
        "kicker": "For electricians and electrical contractors",
        "lead": "Working on a live circuit isn't the moment to answer the phone. {brand} takes the call, answers the everyday "
                "questions from your own information and books the job, so you never lose work to voicemail.",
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
        "faq": [("Will it give electrical advice?", "Only the safety steps you approve, like shutting off the main breaker. It never "
                 "talks customers through repairs."),
                ("Can it quote EV charger installs?", "It gives the price range you set and explains that the final price follows a "
                 "survey, then books the survey."),
                ("Can my team see every inquiry?", "Yes. Every chat, call and lead is in your dashboard, and you get an email for each "
                 "new lead."),
                ("What if it doesn't know an answer?", "It says it will check with the team, takes the customer's details and adds "
                 "the question to your list so you can teach it the answer once.")],
    },
    "hvac": {
        "name": "Heating & air conditioning", "updated": NEW2, "guides": ['blog/hvac-no-heat-no-cool-call-script', 'blog/hvac-seasonal-call-rush', 'blog/hvac-maintenance-agreements',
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
        "name": "Dental practices", "updated": NEW2, "guides": ['blog/dental-new-patient-phone-calls', 'blog/dental-practice-missed-calls', 'blog/dental-after-hours-calls',
                                                                 'blog/ai-receptionist-dental-hipaa', 'blog/will-callers-know-its-ai', 'compare/ai-receptionist-vs-hiring-a-receptionist'],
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
        "name": "Salons & beauty", "updated": NEW2, "guides": ['blog/salon-questions-before-booking', 'blog/salon-answer-phone-while-with-client', 'blog/salon-late-night-bookings-no-shows',
                                                                'blog/does-my-website-need-a-chatbot', 'blog/add-chat-to-your-website'],
        "title": "AI receptionist for salons and beauty businesses",
        "description": "An AI receptionist for hair salons, barbers and beauty clinics. {brand} answers calls and Instagram-hour "
                       "website chats, explains prices and books appointments 24/7.",
        "kicker": "For hair salons, barbers and beauty clinics",
        "lead": "You can't put down the scissors every time the phone rings. {brand} answers every call and chat, explains "
                "your services and prices, and fills your calendar while you work.",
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
        "faq": [("Can it take bookings into my calendar?", "Yes. With Google Calendar connected it offers real free slots; Outlook and Apple "
                 "slots."),
                ("Can it explain patch tests?", "Yes, using your own policy, and it books the patch test before color appointments."),
                ("Does it work with Instagram?", "It runs on your website. Put your website link in your Instagram bio and it "
                 "answers people who click through."),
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
        "updated": NEW,
        "seo_title": "AI receptionist vs answering service",
        "title": "AI receptionist vs answering service: which is right for your business?",
        "short": "AI receptionist vs answering service",
        "description": "An honest comparison of AI receptionists and human answering services for small businesses: cost, "
                       "availability, accuracy, bookings and when each one makes sense.",
        "lead": "Both stop you missing calls. They work very differently, and the right choice depends on how many calls you get, "
                "what callers ask, and what you want to happen next.",
        "rows": [("Availability", "24/7, every call and chat at once", "Set hours or 24/7 at a higher price; callers may wait on hold"),
                 ("What it knows", "Your prices, area, hours and answers, learned from your website", "A script; detailed questions go to a message"),
                 ("Bookings", "Books into your calendar or takes the details", "Usually takes a message for you to call back"),
                 ("Website chat", "Included", "Usually a separate service"),
                 ("Cost", "A fixed monthly plan", "Often charged per call or per minute"),
                 ("Unusual situations", "Passes them to your team", "A person can use judgment"),
                 ("Consistency", "Same accurate answer every time", "Depends on who picks up")],
        "body": """
<h2>When an AI receptionist is the better fit</h2>
<p>If most of your calls are the same handful of questions (prices, availability, whether you cover an area, how to book) an AI
receptionist answers them instantly and accurately, at any hour, without a per-minute bill. It also answers your website chat,
so visitors who would never phone still become leads.</p>
<p>{brand} is built this way: it learns from your own website, only quotes from the prices you approve, and hands anything it
can't answer to your team with the customer's details already taken.</p>
<h2>When a human answering service is the better fit</h2>
<p>If your calls are often complicated, emotional or need judgment, such as legal intake, or callers who need a lot of
reassurance, a trained person can be worth the higher cost. Many businesses use both: AI for the everyday questions and out of
hours, people for the rest.</p>
<h2>Questions to ask before you choose</h2>
<ul><li>What do most of my callers actually ask?</li><li>What happens to a call at 10pm on a Sunday today?</li>
<li>Do I want a message, or a booked job?</li><li>How do I see what was said to each customer?</li></ul>
""",
        "faq": [
            ("Is an AI receptionist cheaper than a human answering service?",
             "Usually yes, especially in busy months. Answering services normally charge per minute or per call, whereas {brand} charges a predictable monthly plan ({price_from}) with zero setup fees."),
            ("Can an AI receptionist transfer urgent calls to a real person?",
             "Yes. With call forwarding set up, {brand} spots urgent issues like an active roof leak or no heating and puts those callers through to your on-call phone right away."),
            ("Will an AI receptionist handle website chat as well as phone calls?",
             "Yes. {brand} answers phone calls, browser voice calls and website chat from the same approved profile and price book, whereas answering services normally charge separately or only answer the phone."),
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
        "updated": NEW,
        "seo_title": "AI receptionist vs virtual receptionist",
        "title": "AI receptionist vs virtual receptionist: what's the difference?",
        "short": "AI receptionist vs virtual receptionist",
        "description": "Virtual receptionists are people answering remotely; AI receptionists are software. How they compare on cost, hours, bookings and calls.",
        "lead": "The names sound alike, but they're different things. A virtual receptionist is usually a person working "
                "remotely for an answering company. An AI receptionist is software that answers for you.",
        "related": ["blog/what-is-an-ai-receptionist", "compare/ai-receptionist-vs-answering-service", "blog/ai-receptionist-cost"],
        "rows": [("Who answers", "Software, in your business's name", "A person at an answering company, in your business's name"),
                 ("Hours", "24/7 on every plan", "Set hours; nights and weekends often cost more"),
                 ("Pricing", "A fixed monthly plan", "Usually per minute or per call, with monthly minimums"),
                 ("Busy times", "Answers several calls at once", "Callers may wait while agents are busy"),
                 ("What it knows", "Your prices, area and answers, from your website and your approved answers", "A script you provide"),
                 ("Bookings", "Books into your calendar or takes the details", "Depends on the service; often takes a message"),
                 ("Website chat", "Included", "Usually a separate product"),
                 ("Unusual calls", "Hands them to your team", "A person can use judgment")],
        "body": """
<h2>How a virtual receptionist works</h2>
<p>You forward your calls to an answering company. One of their receptionists picks up in your business's name, follows a
script you've agreed, takes a message or books an appointment, and sends you the details. You pay for their time, usually by the
minute or by the call.</p>
<h2>How an AI receptionist works</h2>
<p>You forward your calls (or the ones you miss) to the AI. It answers right away, understands what the caller wants, answers
from information you've approved, takes the details and sends you the lead. It also answers your website chat. See
<a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is</a> for the detail.</p>
<h2>Which to choose</h2>
<p><strong>A virtual receptionist</strong> suits businesses whose calls often need a human touch: sensitive conversations,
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
}
COMPARE_ORDER = ["ai-receptionist-vs-answering-service", "ai-receptionist-vs-voicemail", "ai-receptionist-vs-hiring-a-receptionist",
                 "ai-receptionist-vs-virtual-receptionist", "ai-chatbot-vs-live-chat"]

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
        "date": NEW, "topic": "start",
        "title": "What is an AI receptionist, and how does it work?",
        "description": "What an AI receptionist does on calls and website chat, how it learns your business, what it can't do, and whether it can replace a receptionist.",
        "related": ["blog/ai-receptionist-cost", "blog/will-callers-know-its-ai", "compare/ai-receptionist-vs-virtual-receptionist",
                    "blog/ai-receptionist-emergencies-angry-callers"],
        "body": """
<p class="lead">An AI receptionist is software that answers your business's phone calls and website chats for you. It talks to
customers in plain language, answers their questions from your own information, takes their details and books appointments,
then sends you each inquiry. It works around the clock and doesn't put anyone on hold.</p>
<h2>What an AI receptionist does</h2>
<ul><li><strong>Answers every call and chat right away</strong>, including nights, weekends and the moments you're busy.</li>
<li><strong>Answers questions</strong> about your prices, services, opening hours and the areas you cover.</li>
<li><strong>Takes the details</strong> you need from every inquiry: name, number, address and what the job is.</li>
<li><strong>Books appointments</strong> into your calendar, or takes the request for your team to confirm.</li>
<li><strong>Spots urgent calls</strong>, like a leak or no heating, and gets them to you right away.</li>
<li><strong>Sends you everything</strong>: an email for each new lead and a dashboard with every conversation.</li></ul>
<h2>How it works on a call</h2>
<ol><li>A customer calls your number. If you've set it up that way, calls you don't answer are forwarded to the AI.</li>
<li>It greets them in your business's name and listens. Speech is turned into text as they talk.</li>
<li>It works out what they want (a price, a booking, an emergency) and answers from the information you've approved.</li>
<li>It asks for the details you need, reads the important ones back, and agrees the next step.</li>
<li>You get the lead by email, with a transcript and a recording in your dashboard.</li></ol>
<p>On your website it does the same in a chat window, and visitors can talk to it out loud in the browser too.</p>
<h2>How it learns your business</h2>
<p>You don't write a script. With {brand} you paste your website address; it reads your pages and drafts your business profile
(services, prices, service area, hours) and answers to the questions customers usually ask. You check them, change anything that's
wrong, and nothing goes live until you're happy. When a customer asks something it can't answer, the question is added to a list
for you, so you can answer it once and it knows from then on.</p>
<h2>AI receptionist vs virtual receptionist</h2>
<p>A "virtual receptionist" usually means a person at an answering company who picks up your calls remotely. An AI receptionist
is software. The person can use judgment on unusual calls; the AI answers every call at once, at any hour, for a fixed price. We
compare them side by side in <a href="/compare/ai-receptionist-vs-virtual-receptionist">AI receptionist vs virtual receptionist</a>.</p>
<h2>What it can't do</h2>
<p>A good AI receptionist is honest about its limits. {brand}, for example:</p>
<ul><li>Only quotes prices you've approved, and says when a price depends on seeing the job.</li>
<li>Doesn't take card payments or deposits.</li><li>Doesn't make sales calls or call leads back; you do that.</li>
<li>Speaks English only for now.</li><li>Isn't for collecting patients' health information (it isn't HIPAA compliant).</li>
<li>Hands anything that needs judgment (a complaint, a negotiation) to your team.</li></ul>
<h2>Can AI replace a receptionist?</h2>
<p>For a business where nobody answers the phone while you're working, an AI receptionist <em>is</em> the receptionist. Where you
already have one, it covers what they can't: after hours, lunch breaks, vacations, and the second and third call when the line is
busy. People are still better at greeting walk-ins, calming an upset customer and doing the admin. See
<a href="/compare/ai-receptionist-vs-hiring-a-receptionist">AI receptionist vs hiring a receptionist</a>.</p>
<h2>Is it worth it?</h2>
<p>It's worth it if you miss calls or chats that would have become paid work. Count your missed calls for a week and multiply by how
often a caller books and what a typical job is worth. We walk through that sum in
<a href="/blog/ai-receptionist-cost">how much an AI receptionist costs</a>.</p>
""",
        "faq": [
            ("How does an AI receptionist learn my business without writing long scripts?",
             "Paste your website URL into {brand}. It reads your services, prices, hours and service area, then builds a draft profile and Answer Bank for you to approve before anything goes live."),
            ("Can callers tell whether an AI receptionist uses their own phone number?",
             "No change is needed for customers: forward unanswered or after-hours calls from your existing business number, or connect a dedicated local number in {brand}."),
            ("What does an AI receptionist do when someone asks a question it doesn't know?",
             "Instead of guessing, {brand} says it doesn't have that figure, offers a team callback, takes the caller's details and logs the question in your dashboard so you can answer it once."),
            ("Does an AI receptionist work outside of office hours?",
             "Yes—24 hours a day, 7 days a week, including holidays, nights and weekends, with no extra charge for after-hours calls."),
        ],
    },
    "ai-receptionist-cost": {
        "date": NEW, "topic": "start",
        "seo_title": "How much does an AI receptionist cost?",
        "title": "How much does an AI receptionist cost? Prices, hidden fees and what a missed call costs you",
        "description": "What AI receptionists cost, how pricing works (per minute, per call or monthly), fees to check, and how to tell whether it pays for itself.",
        "related": ["compare/ai-receptionist-vs-hiring-a-receptionist", "compare/ai-receptionist-vs-answering-service",
                    "blog/what-is-an-ai-receptionist", "blog/stop-missing-calls-on-the-job"],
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
<a href="/blog/how-fast-to-respond-to-leads">how fast to reply to a lead</a>.</li></ul>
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
See <a href="/blog/get-more-roofing-reviews">how roofers get more Google reviews</a>, and turn happy customers into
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
<p>Before the estimate comes the first call: <a href="/blog/qualify-roofing-leads-on-the-phone">the questions that qualify a
roofing lead</a>, and <a href="/blog/book-roof-inspections-online">letting homeowners book inspections online</a>.</p>
<h2>7. Spend on ads last, and track them</h2>
<p>Paid ads (including Google's Local Services Ads where they're available) can bring steady leads, but every one you pay for and
then miss is money thrown away. Fix answering and follow-up first, then ask every new customer how they found you, so you know
what's paying for itself.</p>
<p>If you do buy leads, start with <a href="/blog/google-local-services-ads-roofers">Google Local Services Ads for roofers</a>.
A simple way to keep score: <a href="/blog/track-roofing-leads">tracking roofing leads from first call to signed contract</a>.</p>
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
        "seo_title": "Answering service for roofers: what to look for",
        "title": "Answering service for roofing companies: what to look for before you sign up",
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
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-cost", "compare/ai-receptionist-vs-answering-service",
                    "blog/uk-ai-call-recording-gdpr-small-business"],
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
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-cost", "blog/questions-to-ask-before-buying-ai-receptionist",
                    "compare/ai-receptionist-vs-hiring-a-receptionist"],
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
        "related": ["blog/best-ai-receptionist-small-business", "blog/ai-receptionist-pros-and-cons", "blog/ai-receptionist-cost",
                    "blog/will-callers-know-its-ai"],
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
        "related": ["industry/roofers", "compare/ai-receptionist-vs-answering-service", "blog/ai-receptionist-for-small-roofing-company",
                    "blog/hail-damage-roof-calls"],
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
}
# the order on /blog within each topic heading (TOPICS); the 404 page suggests the first three
POST_ORDER = ["what-is-an-ai-receptionist", "ai-receptionist-cost", "best-ai-receptionist-small-business",
              "ai-receptionist-pros-and-cons", "questions-to-ask-before-buying-ai-receptionist", "set-up-ai-receptionist-checklist",
              "will-callers-know-its-ai", "forward-calls-to-ai-receptionist",
              "ai-receptionist-emergencies-angry-callers", "uk-ai-call-recording-gdpr-small-business",
              "stop-missing-calls-on-the-job", "how-fast-to-respond-to-leads", "how-much-does-a-missed-call-cost-trades",
              "after-hours-answering-options", "after-hours-call-script",
              "does-my-website-need-a-chatbot", "add-chat-to-your-website", "ai-voice-agent-vs-missed-call-text-back",
              "website-visitors-to-booked-jobs", "google-local-services-ads-calls",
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
              "commercial-roofing-calls", "track-roofing-leads", "roofing-company-hire-receptionist",
              "how-plumbers-get-more-calls", "plumbing-emergency-call-triage", "plumbing-price-questions-on-the-phone",
              "hvac-no-heat-no-cool-call-script", "hvac-seasonal-call-rush", "hvac-maintenance-agreements",
              "how-electricians-get-more-leads", "electrical-emergency-calls", "ev-charger-installation-questions",
              "24-7-emergency-answering-plumbers-hvac-roofers",
              "dental-new-patient-phone-calls", "dental-practice-missed-calls", "dental-after-hours-calls", "ai-receptionist-dental-hipaa",
              "salon-questions-before-booking", "salon-answer-phone-while-with-client", "salon-late-night-bookings-no-shows"]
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
