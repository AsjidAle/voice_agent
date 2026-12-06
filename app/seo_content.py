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

# when the home page and index pages last changed (sitemap lastmod)
HOME_UPDATED = date(2026, 12, 6)

# ---------- industries: /ai-receptionist-for-<slug> ----------

INDUSTRIES = {
    "roofers": {
        "name": "Roofers", "updated": NEW, "guides": ['blog/how-roofers-get-more-leads', 'blog/answering-service-for-roofers', 'blog/roof-leak-call-script',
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
        "name": "Plumbers", "updated": NEW, "guides": ['blog/after-hours-answering-options', 'blog/forward-calls-to-ai-receptionist', 'blog/how-fast-to-respond-to-leads'],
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
        "name": "Electricians", "updated": NEW, "guides": ['blog/stop-missing-calls-on-the-job', 'blog/how-fast-to-respond-to-leads', 'blog/forward-calls-to-ai-receptionist'],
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
        "name": "Heating & air conditioning", "updated": NEW, "guides": ['blog/hvac-seasonal-call-rush', 'blog/after-hours-answering-options', 'blog/ai-receptionist-emergencies-angry-callers'],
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
        "name": "Dental practices", "updated": NEW, "guides": ['blog/dental-practice-missed-calls', 'blog/will-callers-know-its-ai', 'compare/ai-receptionist-vs-hiring-a-receptionist'],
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
        "name": "Salons & beauty", "updated": NEW, "guides": ['blog/salon-late-night-bookings-no-shows', 'blog/does-my-website-need-a-chatbot', 'blog/add-chat-to-your-website'],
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
        "date": NEW, "topic": "roofing",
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
<p>Step by step: <a href="/blog/google-business-profile-for-roofers">Google Business Profile for roofers</a>.</p>
<h2>3. Ask every customer for a review</h2>
<p>Reviews are what homeowners read before they call. Ask every customer on the day the job is finished, while they're pleased,
and send a direct link so it takes them thirty seconds (asking only the ones you expect to be positive is against Google's rules).
See <a href="/blog/get-more-roofing-reviews">how roofers get more Google reviews</a>. Mentioning the town and the job ("new roof in Littleton") helps the next customer from that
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
<a href="/blog/local-roofers-vs-storm-chasers">how local roofers win against storm chasers</a>.</p>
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
<p>A simple way to keep score: <a href="/blog/track-roofing-leads">tracking roofing leads from first call to signed contract</a>.</p>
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
        "date": NEW, "topic": "trades",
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
        "date": NEW, "topic": "trades",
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
<p>Check that it connects directly to Google Calendar or your calendar feed (iCal), respects buffer notice hours and time-off
blocks, and only offers open slots rather than emailing back and forth.</p>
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
             "Connect your Google Calendar or iCal feed and set office hours, notice time and time-off dates in the dashboard; slots that overlap existing events or blocked days are never offered."),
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
<li><strong>Standard quotes &amp; inspections:</strong> Booked directly into open survey slots in Google Calendar or iCal.</li>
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
}
# the order on /blog within each topic heading (TOPICS); the 404 page suggests the first three
POST_ORDER = ["what-is-an-ai-receptionist", "ai-receptionist-cost", "best-ai-receptionist-small-business",
              "will-callers-know-its-ai", "forward-calls-to-ai-receptionist",
              "ai-receptionist-emergencies-angry-callers", "uk-ai-call-recording-gdpr-small-business",
              "stop-missing-calls-on-the-job", "how-fast-to-respond-to-leads", "how-much-does-a-missed-call-cost-trades",
              "after-hours-answering-options", "after-hours-call-script",
              "does-my-website-need-a-chatbot", "add-chat-to-your-website", "ai-voice-agent-vs-missed-call-text-back",
              "website-visitors-to-booked-jobs",
              "how-roofers-get-more-leads", "ai-receptionist-for-small-roofing-company", "answering-service-for-roofers",
              "roof-leak-call-script", "storm-season-playbook-roofers",
              "roofing-price-questions", "google-business-profile-for-roofers", "get-more-roofing-reviews", "roofing-website-that-gets-calls",
              "roofing-insurance-claim-conversations", "how-to-answer-the-phone-roofing-company", "roof-inspection-checklist",
              "roofing-estimates-homeowners-accept", "follow-up-roofing-estimates", "roofing-markup-vs-margin",
              "shared-roofing-leads-worth-it", "roofing-slow-season-work", "questions-customers-ask-roofers",
              "qualify-roofing-leads-on-the-phone", "book-roof-inspections-online", "roofing-website-chat",
              "roofing-voicemail-greeting", "local-roofers-vs-storm-chasers", "roof-financing-questions",
              "commercial-roofing-calls", "track-roofing-leads", "roofing-company-hire-receptionist",
              "24-7-emergency-answering-plumbers-hvac-roofers", "hvac-seasonal-call-rush",
              "dental-practice-missed-calls", "salon-late-night-bookings-no-shows"]
TOPICS = [("start", "AI receptionists explained"), ("leads", "Never miss an inquiry"), ("roofing", "For roofing companies"),
          ("trades", "For other trades")]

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
         "Connect Google Calendar or an iCal feed and set office hours, slot duration and time-off dates. {brand} only offers free slots and writes confirmed appointments straight to your calendar."),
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
