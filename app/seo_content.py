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
HOME_UPDATED = date(2026, 11, 19)

# ---------- industries: /ai-receptionist-for-<slug> ----------

INDUSTRIES = {
    "roofers": {
        "name": "Roofers", "updated": NEW, "guides": ['blog/how-roofers-get-more-leads', 'blog/follow-up-roofing-estimates', 'blog/questions-customers-ask-roofers'],
        "title": "AI receptionist for roofers",
        "description": "An AI receptionist and 24/7 answering service for roofing companies. {brand} answers calls and website "
                       "chats while you're up a ladder, quotes from your price list, books inspections and puts leaks through to you.",
        "kicker": "For roofing and guttering companies",
        "lead": "You can't answer the phone from a roof. {brand} picks up every call and website chat for you, answers from "
                "your own prices and service area, books the inspection and sends you the job with the details already taken.",
        "missed": [
            ("You're on a roof or driving between jobs", "The phone rings out, and a homeowner with a leaking ceiling rings the next roofer on Google."),
            ("Storm nights bring a flood of calls", "Everyone wants a callback at once, and the ones you can't reach first are gone by morning."),
            ("Quote requests arrive after hours", "Website visitors ask about prices at 9pm. Without an answer, they shortlist someone else."),
        ],
        "handles": ["How much a gutter clean or roof repair usually costs, from your own price ranges",
                    "Whether you cover their town or postcode", "Free quotes, inspections and how long a quote takes",
                    "Flat roofs, slate, tiles, fascias, soffits and chimneys", "Insurance and storm-damage work",
                    "Guarantees and accreditations you list"],
        "convo": [("c", "Hi, do you do gutter repairs in Leeds? One's hanging off."),
                  ("a", "We do, and Leeds is in our area. Most gutter repairs are £150 to £450, confirmed when we see it. "
                        "Can I take your name, number and postcode to book a visit?"),
                  ("c", "Sam Jones, LS6 2AB, 07700 900123."),
                  ("a", "Thanks Sam. I've sent that to the team and they'll confirm a time with you today.")],
        "urgent": "A leak through the ceiling or storm damage is treated as urgent: {brand} gives simple safety advice "
                  "(move valuables, catch drips, keep away from wet electrics), takes the address and puts the call straight "
                  "through to your on-call phone, or sends you an urgent alert straight away.",
        "faq": [("Will it give homeowners the wrong price?", "No. It only quotes from the price ranges you set, always says the final "
                 "price is confirmed after an inspection, and if a customer names a price outside your range it passes them to you."),
                ("Can it book roof inspections?", "Yes. Connect your calendar and it offers real free slots, or it takes the details "
                 "and your team confirms the time."),
                ("Does it know which areas we cover?", "Yes. You list your towns and postcodes (or a radius) and it checks every "
                 "enquiry against them before booking."),
                ("What if a customer wants to talk to a person?", "It hands the conversation to your team and tells the customer "
                 "when to expect a reply. You can take over a live chat from your phone.")],
    },
    "plumbers": {
        "name": "Plumbers", "updated": NEW, "guides": ['blog/after-hours-answering-options', 'blog/forward-calls-to-ai-receptionist', 'blog/how-fast-to-respond-to-leads'],
        "title": "AI receptionist for plumbers",
        "description": "Never miss a plumbing job again. {brand} is an AI receptionist that answers calls and chats 24/7, "
                       "triages burst pipes and leaks, books callouts and sends you every lead with the details.",
        "kicker": "For plumbers and heating engineers",
        "lead": "Plumbing calls don't wait for you to finish the job you're on. {brand} answers straight away, works out "
                "what's urgent, books the routine work and gets emergencies to you in seconds.",
        "missed": [
            ("Your hands are full, literally", "Under a sink or in a loft, you can't take a call, and the customer rings the next plumber."),
            ("Emergencies come at night", "A burst pipe at 11pm needs an answer now, not a voicemail you hear at 7am."),
            ("Small jobs clog your day", "Questions about callout fees and availability take time you could spend on paid work."),
        ],
        "handles": ["Callout fees and hourly rates, from your own price list", "Leaks, blocked drains, taps, toilets and showers",
                    "Boiler and heating questions you choose to answer", "Whether you cover their area",
                    "Booking routine jobs into your calendar", "Opening hours and emergency availability"],
        "convo": [("c", "Water is coming through my kitchen ceiling!"),
                  ("a", "Sorry to hear that. If you can, turn off the water at the stopcock (usually under the kitchen sink) and "
                        "keep away from any wet sockets. What's your address? I'm getting you through to our engineer now."),
                  ("c", "12 Park Road, M14 5RT."),
                  ("a", "Thanks. I've marked this urgent and the engineer has your details. Please keep your phone close.")],
        "urgent": "Burst pipes, leaks through ceilings and no water are flagged urgent. {brand} gives the basic safety steps you "
                  "approve (stopcock, electrics), takes the address and number, and puts the call through to your on-call phone "
                  "or sends you an instant alert.",
        "faq": [("Will it tell people to do repairs themselves?", "No. It only gives the safety steps you approve, like finding "
                 "the stopcock, and never attempts DIY advice beyond that."),
                ("Can it tell a dripping tap from a burst pipe?", "Yes. You decide what counts as urgent, and it asks the right "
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
            ("You're mid-install", "Stopping to answer means losing your place, so calls ring out and customers move on."),
            ("Quote requests pile up", "EV chargers, rewires and consumer units all start with the same questions."),
            ("Power cuts don't keep office hours", "Customers with no power want someone now, whatever the time."),
        ],
        "handles": ["Prices for common jobs like sockets, lighting and consumer units, from your ranges",
                    "EV charger and rewire enquiries", "Safety certificates and inspection bookings",
                    "Which areas you cover", "Your availability and booking a visit", "Accreditations you list"],
        "convo": [("c", "How much to fit an EV charger?"),
                  ("a", "Most home EV charger installs are within the range on our price list, and the exact price depends on "
                        "your fuse board and cable run, so we confirm it after a quick survey. Shall I book one?"),
                  ("c", "Yes please, next week."),
                  ("a", "I have Tuesday at 10am or Thursday at 2pm. Which suits you?")],
        "urgent": "No power, burning smells or sparking sockets are urgent. {brand} tells the caller to switch off at the main "
                  "fuse box if it's safe and to call the emergency services if there's fire or smoke, then puts the call through "
                  "to you straight away.",
        "faq": [("Will it give electrical advice?", "Only the safety steps you approve, like switching off at the fuse box. It never "
                 "talks customers through repairs."),
                ("Can it quote EV charger installs?", "It gives the price range you set and explains that the final price follows a "
                 "survey, then books the survey."),
                ("Can my team see every enquiry?", "Yes. Every chat, call and lead is in your dashboard, and you get an email for each "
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
                    "Boiler, heat pump and air conditioning enquiries", "New installation quotes",
                    "Whether you cover their area", "What to check before you arrive"],
        "convo": [("c", "Our boiler stopped working and we have a baby at home."),
                  ("a", "I'm sorry, that's worrying. Is the boiler showing an error code or a red light? I'm marking this as a "
                        "priority and passing it to our on-call engineer now. What's your address?"),
                  ("c", "4 Elm Close, S10 3QP. It says F28."),
                  ("a", "Thanks. The engineer has your details and the error code, and will call you shortly.")],
        "urgent": "No heating with vulnerable people at home, gas smells or carbon monoxide alarms are handled as emergencies. "
                  "For gas or CO it always tells the caller to leave the building and call the gas emergency line first, then "
                  "alerts you.",
        "faq": [("Will it give gas safety advice?", "For a gas smell or CO alarm it always gives the official emergency steps "
                 "first. Beyond that it only says what you approve."),
                ("Can it book annual services?", "Yes, into your calendar's free slots, or it takes the details for your team to "
                 "confirm."),
                ("Can it handle a seasonal rush?", "Yes. It answers every caller and chat at the same time, so nobody waits in a queue."),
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
            ("The front desk is serving patients", "Calls ring out while reception checks someone in, and new patients book elsewhere."),
            ("Patients look you up in the evening", "Questions about fees and new patient appointments come in after you close."),
            ("The same questions, all day", "Opening hours, prices, parking and finance options take staff time."),
        ],
        "handles": ["Treatment and fee questions from your own price list", "New patient registration and appointments",
                    "Opening hours, location and parking", "Payment plans and finance options you offer",
                    "Cosmetic treatments like whitening and aligners", "Rescheduling requests for your team"],
        "convo": [("c", "Are you taking new patients? I need a check-up."),
                  ("a", "Yes, we are. A new patient check-up includes an exam and is listed on our fees page. Would you like "
                        "the first available appointment?"),
                  ("c", "Yes, something on a Saturday if possible."),
                  ("a", "I can take your name, number and preferred time, and the team will confirm your Saturday appointment.")],
        "urgent": "Severe pain, swelling or a knocked-out tooth are flagged urgent and passed to your team straight away. "
                  "{brand} never gives clinical advice: it tells patients to call emergency services for breathing difficulty or "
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
                "your services and prices, and fills your diary while you work.",
        "missed": [
            ("You're with a client", "Answering mid-cut is rude to the client in the chair, and ignoring the call loses a booking."),
            ("Bookings happen late at night", "People browse treatments in the evening and book with whoever replies."),
            ("Price questions take up the day", "How much is a balayage, how long does it take, do you do patch tests?"),
        ],
        "handles": ["Service prices and durations from your list", "Booking, rescheduling and cancellations",
                    "Patch tests and consultations", "Opening hours and location",
                    "Gift vouchers and packages you offer", "Which stylist or therapist does what"],
        "convo": [("c", "How much is a full head of highlights?"),
                  ("a", "Full head highlights start from the price on our list, depending on hair length, and take about two and a "
                        "half hours. New colour clients need a quick patch test 48 hours before. Shall I book that first?"),
                  ("c", "Yes, this week please."),
                  ("a", "I have Wednesday at 4pm or Friday at 11am for the patch test. Which works?")],
        "urgent": "Reactions after a treatment are passed straight to your team, with the client told to seek medical help if "
                  "they have swelling or difficulty breathing.",
        "faq": [("Can it take bookings into my diary?", "Yes, with Google, Outlook or Apple calendars connected, it offers real free "
                 "slots."),
                ("Can it explain patch tests?", "Yes, using your own policy, and it books the patch test before colour appointments."),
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
        "updated": date(2026, 11, 19),
        "seo_title": "AI receptionist vs answering service",
        "title": "AI receptionist vs answering service: which is right for your business?",
        "short": "AI receptionist vs answering service",
        "description": "An honest comparison of AI receptionists and human answering services for small businesses: cost, "
                       "availability, accuracy, bookings and when each one makes sense.",
        "lead": "Both stop you missing calls. They work very differently, and the right choice depends on how many calls you get, "
                "what callers ask, and what you want to happen next.",
        "rows": [("Availability", "24/7, every call and chat at once", "Set hours or 24/7 at a higher price; callers may queue"),
                 ("What it knows", "Your prices, area, hours and answers, learned from your website", "A script; detailed questions go to a message"),
                 ("Bookings", "Books into your calendar or takes the details", "Usually takes a message for you to call back"),
                 ("Website chat", "Included", "Usually a separate service"),
                 ("Cost", "A fixed monthly plan", "Often charged per call or per minute"),
                 ("Unusual situations", "Passes them to your team", "A person can use judgement"),
                 ("Consistency", "Same accurate answer every time", "Depends on who picks up")],
        "body": """
<h2>When an AI receptionist is the better fit</h2>
<p>If most of your calls are the same handful of questions (prices, availability, whether you cover an area, how to book) an AI
receptionist answers them instantly and accurately, at any hour, without a per-minute bill. It also answers your website chat,
so visitors who would never phone still become leads.</p>
<p>{brand} is built this way: it learns from your own website, only quotes from the prices you approve, and hands anything it
can't answer to your team with the customer's details already taken.</p>
<h2>When a human answering service is the better fit</h2>
<p>If your calls are often complicated, emotional or need judgement, such as legal intake, or callers who need a lot of
reassurance, a trained person can be worth the higher cost. Many businesses use both: AI for the everyday questions and out of
hours, people for the rest.</p>
<h2>Questions to ask before you choose</h2>
<ul><li>What do most of my callers actually ask?</li><li>What happens to a call at 10pm on a Sunday today?</li>
<li>Do I want a message, or a booked job?</li><li>How do I see what was said to each customer?</li></ul>
""",
    },
    "ai-receptionist-vs-voicemail": {
        "updated": date(2026, 11, 19),
        "seo_title": "AI receptionist vs voicemail",
        "title": "AI receptionist vs voicemail: why callers hang up and what to do instead",
        "short": "AI receptionist vs voicemail",
        "description": "Why many callers won't leave a voicemail, what that costs a small business, and how an AI receptionist "
                       "answers, qualifies and books the job instead.",
        "lead": "Voicemail is free, but it asks the customer to do the work: wait for the beep, leave details, and hope you call "
                "back before they find someone else.",
        "rows": [("Customer experience", "Answered straight away, questions answered", "Hear a greeting, leave a message, wait"),
                 ("Details taken", "Name, number, postcode and the job, every time", "Whatever the caller remembers to say"),
                 ("Urgent calls", "Recognised and put through to you", "Sit in the inbox until you listen"),
                 ("Out of hours", "Handled like office hours", "Wait until the morning"),
                 ("Your time", "Read a summary", "Listen to every message and call back")],
        "body": """
<h2>Why callers don't leave messages</h2>
<p>Someone with a problem usually wants an answer, not a callback. If they reach voicemail, the easiest next step is to try the
next business in their search results. You rarely find out it happened.</p>
<h2>What an AI receptionist does instead</h2>
<p>{brand} answers the call, answers the question from your own information, takes the details in a consistent format and
either books the job or sends it to you as a ready-to-go lead. Urgent calls are put through to your phone straight away.</p>
<h2>Keep voicemail as a backup</h2>
<p>You don't need to remove voicemail. Many businesses forward calls they can't answer to {brand} after a few rings, so they
still pick up when they're free.</p>
""",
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
        "rows": [("Cost", "A fixed monthly plan", "A wage plus taxes, holiday pay, pension or benefits, equipment and recruiting"),
                 ("Hours", "24/7, including nights, weekends and holidays", "Their working hours; evenings and weekends cost extra"),
                 ("Calls at once", "Several calls and any number of chats together", "One call at a time; the rest ring or queue"),
                 ("Sick days and holidays", "None", "Someone has to cover, or calls go to voicemail"),
                 ("Getting started", "About ten minutes, learning from your website", "Recruiting, then weeks of learning your business"),
                 ("Judgement and empathy", "Follows your answers; hands difficult calls to your team", "Reads the situation and adapts"),
                 ("Other work", "Calls and website chat only", "Greets visitors, does admin, chases payments, orders stock"),
                 ("Website chat", "Included", "Usually not, or only in their hours")],
        "body": """
<h2>The real cost of hiring</h2>
<p>The salary is only part of it. Add employer taxes, holiday pay, pension or health benefits, a desk, a phone, software, the
time it takes to recruit and train, and someone to cover lunch breaks, holidays and sick days. Then look at the hours: a
receptionist working nine to five covers about a quarter of the week. Calls at 7am, 7pm and on Sundays still go to voicemail.</p>
<p>An AI receptionist like {brand} costs {price_from}, answers every hour of every day, and takes several calls and
any number of website chats at once. See <a href="/blog/ai-receptionist-cost">what an AI receptionist costs</a> for the plans.</p>
<h2>When hiring a person is the right call</h2>
<ul><li>People walk in: a reception desk, a showroom, a waiting room.</li>
<li>Most calls need judgement: complaints, negotiations, upset or vulnerable callers.</li>
<li>The role is bigger than the phone: admin, invoicing, scheduling crews, chasing suppliers.</li>
<li>Your callers expect a familiar voice who knows them by name.</li></ul>
<h2>When an AI receptionist is the better fit</h2>
<ul><li>You're out on jobs and the phone rings while your hands are full.</li>
<li>Most calls are the same questions: prices, areas, availability, booking.</li>
<li>Lots of enquiries come in the evening and at weekends.</li>
<li>You can't justify a full-time wage for the phone alone.</li></ul>
<h2>Many businesses use both</h2>
<p>An AI receptionist doesn't have to replace anyone. It's often there for the calls and chats your team can't get to:
before opening, after closing, at lunch, or when the line is busy. Your receptionist handles the conversations that need a person,
and {brand} hands those over with the customer's details already taken.</p>
""",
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
                 ("Unusual calls", "Hands them to your team", "A person can use judgement")],
        "body": """
<h2>How a virtual receptionist works</h2>
<p>You forward your calls to an answering company. One of their receptionists picks up in your business's name, follows a
script you've agreed, takes a message or books an appointment, and sends you the details. You pay for their time, usually by the
minute or by the call.</p>
<h2>How an AI receptionist works</h2>
<p>You forward your calls (or the ones you miss) to the AI. It answers straight away, understands what the caller wants, answers
from information you've approved, takes the details and sends you the lead. It also answers your website chat. See
<a href="/blog/what-is-an-ai-receptionist">what an AI receptionist is</a> for the detail.</p>
<h2>Which to choose</h2>
<p><strong>A virtual receptionist</strong> suits businesses whose calls often need a human touch: sensitive conversations,
complicated intake, or callers who need a lot of reassurance.</p>
<p><strong>An AI receptionist</strong> suits businesses whose calls are mostly the same questions (prices, areas, availability,
booking) and who get enquiries at all hours. It costs the same at 3am as at 3pm, and every caller gets the same accurate answer.</p>
<h2>Questions to ask either provider</h2>
<ul><li>What does it cost in a busy month, not an average one?</li><li>What happens to a call when everyone is busy?</li>
<li>Can I read or listen to every conversation?</li><li>How do urgent calls reach me?</li>
<li>Is there a contract or a cancellation fee?</li></ul>
<p>With {brand} there's no contract and no setup fee: you set it up and test it free, and pay only when it goes live.</p>
""",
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
    },
}
COMPARE_ORDER = ["ai-receptionist-vs-answering-service", "ai-receptionist-vs-voicemail", "ai-receptionist-vs-hiring-a-receptionist",
                 "ai-receptionist-vs-virtual-receptionist", "ai-chatbot-vs-live-chat"]

# ---------- blog: /blog/<slug> ----------

POSTS = {
    "stop-missing-calls-on-the-job": {
        "date": date(2026, 11, 19), "topic": "leads",
        "title": "How to stop missing calls when you're on a job",
        "description": "Practical ways for tradespeople and small businesses to stop losing work to missed calls, from call "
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
<p>Many callers hang up at the beep. Someone with a leak, a broken boiler or a question about price wants an answer now, and the
next business in their search results is one tap away. If voicemail is your only backup, assume a good share of those callers
never leave a message.</p>
<h2>4. Answer your website, not just your phone</h2>
<p>Plenty of customers never ring at all. They look at your website in the evening, have a question about price or availability,
and leave if they can't get an answer. A contact form that promises a reply "within 24 hours" loses to a competitor who answers
in seconds. A chat assistant that actually answers questions turns those visitors into leads.</p>
<h2>5. Make urgent calls stand out</h2>
<p>Decide what counts as urgent in your business (a leak, no heating, a client reaction after treatment) and make sure those calls
reach you even when routine questions can wait. Write the list down; it's also exactly what you'd tell a receptionist on their
first day.</p>
<h2>6. Take the same details every time</h2>
<p>A lead is only useful if you can act on it. Agree the details you need for every enquiry (name, number, postcode, what the job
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
        "date": date(2026, 11, 19), "topic": "leads",
        "seo_title": "After-hours call scripts for small businesses",
        "title": "What to say when a customer calls after hours (with scripts)",
        "description": "Simple after-hours phone and chat scripts for small businesses: what to say, what to ask, and how to "
                       "turn an out-of-hours enquiry into a booked job.",
        "body": """
<p class="lead">An out-of-hours enquiry is often a customer who needs help soon and is choosing who to call. A good reply does
three things: reassures them, answers their question, and agrees the next step. Here's a script you can use on the phone, in
chat or in a voicemail greeting.</p>
<h2>The four-part script</h2>
<ol><li><strong>Greet and reassure.</strong> "Hi, you're through to Tileford Roofing. We're closed right now, but I can help you."</li>
<li><strong>Answer the question.</strong> Give the price range, confirm the area you cover, or say how soon you can usually visit.
Customers decide on answers, not on promises of a callback.</li>
<li><strong>Take the details.</strong> Name, phone number, postcode and a short description of the job. Read the number back.</li>
<li><strong>Agree the next step.</strong> "The team will call you before 9am to confirm a time." Then make sure they do.</li></ol>
<h2>Example: a price question</h2>
<p><em>"How much is a gutter clean?"</em><br>"Most gutter cleans are between £80 and £150 depending on the size of the house, and we
confirm the exact price before we start. Can I take your postcode to check we cover you and book you in?"</p>
<h2>Example: an urgent problem</h2>
<p><em>"Water is coming through my ceiling."</em><br>"I'm sorry, that's stressful. If it's safe, move anything valuable and put
a bucket under the drip, and keep away from any wet sockets. What's your address? I'm passing this to our on-call engineer now."</p>
<p>For urgent calls, give one or two safety steps you're comfortable with, take the address, and get the details to whoever is
on call straight away. Never leave an emergency waiting until the morning.</p>
<h2>Example: a question you can't answer</h2>
<p>"That's a good question for the team. I'll pass it on with your details, and they'll get back to you first thing." Then add
the answer to your notes so next time it can be answered straight away.</p>
<h2>Mistakes to avoid</h2>
<ul><li>Promising a callback time you can't keep.</li><li>Giving an exact price for work you haven't seen.</li>
<li>Forgetting to ask for a postcode, so you can't tell if the job is in your area.</li>
<li>Long voicemail greetings. Keep it under fifteen seconds.</li></ul>
<h2>Making it automatic</h2>
<p>An AI receptionist like {brand} follows this script on every call and chat, at any hour, using your own prices and wording. It
recognises urgent problems, puts them through to you, and sends you a summary of every new lead with the details already taken.</p>
""",
    },
    "add-chat-to-your-website": {
        "date": date(2026, 11, 19), "topic": "leads",
        "seo_title": "Add an AI chat assistant to your website in 10 minutes",
        "title": "How to add an AI chat assistant to your website in 10 minutes",
        "description": "Step-by-step: add an AI chat assistant to a WordPress, Wix, Squarespace, Shopify or Webflow website, "
                       "teach it your prices and services, and start capturing leads.",
        "body": """
<p class="lead">You don't need a developer. If you can edit your website, you can add an assistant that answers visitors around
the clock, from your own information, and sends you every lead.</p>
<h2>Before you start</h2>
<p>Have three things to hand: your website address, a rough price list for your most common jobs, and the list of towns or
postcodes you cover. Everything else the assistant can learn from your site.</p>
<h2>1. Let it learn your business</h2>
<p>Paste your website address into {brand}. It reads your pages and fills in your services, prices, service area and opening
hours, then drafts answers to the questions customers usually ask. Anything it isn't sure about is marked for you to check
rather than guessed.</p>
<h2>2. Check its answers</h2>
<p>Go through the business profile and the drafted answers and correct anything. Three things are worth a minute each:</p>
<ul><li><strong>Price ranges.</strong> The assistant only quotes from these and always says the final price is confirmed.</li>
<li><strong>Your service area.</strong> List towns and postcodes, or a radius, so it can tell customers whether you cover them.</li>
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
        "date": date(2026, 11, 19), "topic": "trades",
        "seo_title": "10 questions homeowners ask roofers before booking",
        "title": "10 questions homeowners ask roofers before booking (and how to answer them)",
        "description": "The questions homeowners ask roofing companies before they book, with clear ways to answer each one "
                       "on the phone, on your website and in chat.",
        "body": """
<p class="lead">Homeowners usually ask the same questions before they choose a roofer. Answering them clearly, quickly and the
same way every time wins more jobs, because the customer stops shopping around once they have what they need.</p>
<h2>The ten questions</h2>
<ol><li><strong>Do you cover my area?</strong> List your towns and postcodes clearly on your website, and answer this first on
the phone. Nothing else matters if you can't get there.</li>
<li><strong>How much will it cost?</strong> Give honest ranges for common jobs (gutter clean, slipped tiles, flat roof repair) and
explain that the exact price follows an inspection. Ranges build trust; refusing to give any figure sends people elsewhere.</li>
<li><strong>Are quotes free?</strong> If they are, say so plainly. If there's a charge for surveys, explain what's included.</li>
<li><strong>How soon can you come?</strong> Give your usual lead time, and explain how urgent jobs like leaks are handled.</li>
<li><strong>Are you insured?</strong> State your public liability cover. Homeowners increasingly ask.</li>
<li><strong>Do you offer a guarantee?</strong> Say how long and what it covers, in plain words.</li>
<li><strong>Can you help with an insurance claim?</strong> Explain whether you provide reports and photos for insurers.</li>
<li><strong>Do you work on my type of roof?</strong> List the roofs and materials you work with: flat, slate, tile, felt, fascias,
soffits, chimneys.</li>
<li><strong>Will you tidy up afterwards?</strong> Customers care about their gardens and driveways; tell them what you do.</li>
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
        "date": date(2026, 11, 19), "topic": "leads",
        "seo_title": "Turn website visitors into booked jobs: a checklist",
        "title": "Turning website visitors into booked jobs: a checklist for local businesses",
        "description": "A simple checklist to turn more website visitors into enquiries and booked jobs: clear prices, fast "
                       "answers, easy booking and follow-up.",
        "body": """
<p class="lead">Most local business websites get visitors who leave without getting in touch. Usually it isn't the design: it's
that the visitor couldn't quickly find out whether you can help, roughly what it costs, and how to book. Small changes fix that.</p>
<h2>The checklist</h2>
<h3>Can they tell you're right for them in five seconds?</h3>
<ul><li>Your main service and your area are in the first heading, not just your business name.</li>
<li>Your phone number is visible at the top of every page and tappable on a phone.</li>
<li>Your towns or postcodes are listed somewhere obvious.</li></ul>
<h3>Can they see what it costs?</h3>
<ul><li>Honest price ranges for your most common jobs.</li><li>What's included, and when a visit or inspection is needed first.</li></ul>
<h3>Is the next step obvious?</h3>
<ul><li>One clear action on every page: call, chat or book.</li><li>Booking takes under a minute, without a long form.</li>
<li>Forms ask only for what you need: name, number, postcode, the job.</li></ul>
<h3>Do questions get answered straight away?</h3>
<ul><li>Someone (or something) replies within minutes, including evenings and weekends.</li>
<li>Urgent problems reach you immediately.</li></ul>
<h3>Do you follow up?</h3>
<ul><li>Every enquiry reaches you with the details already taken.</li><li>You reply the same day, ideally within the hour.</li>
<li>You ask happy customers for a review, which helps the next visitor decide.</li></ul>
<h2>Where to start</h2>
<p>If you only do two things this week, add price ranges to your services page and make sure evening visitors get an answer. Those
two fix the most common reasons visitors leave.</p>
<h2>Where an AI receptionist helps</h2>
<p>{brand} answers visitors' questions from your own information, checks they're in your area, books the visit or takes the details,
and emails you each lead, so the visitor who would have left becomes a job in your diary.</p>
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
then sends you each enquiry. It works around the clock and doesn't put anyone on hold.</p>
<h2>What an AI receptionist does</h2>
<ul><li><strong>Answers every call and chat straight away</strong>, including nights, weekends and the moments you're busy.</li>
<li><strong>Answers questions</strong> about your prices, services, opening hours and the areas you cover.</li>
<li><strong>Takes the details</strong> you need from every enquiry: name, number, address and what the job is.</li>
<li><strong>Books appointments</strong> into your calendar, or takes the request for your team to confirm.</li>
<li><strong>Spots urgent calls</strong>, like a leak or no heating, and gets them to you straight away.</li>
<li><strong>Sends you everything</strong>: an email for each new lead and a dashboard with every conversation.</li></ul>
<h2>How it works on a call</h2>
<ol><li>A customer rings your number. If you've set it up that way, calls you don't answer are forwarded to the AI.</li>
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
is software. The person can use judgement on unusual calls; the AI answers every call at once, at any hour, for a fixed price. We
compare them side by side in <a href="/compare/ai-receptionist-vs-virtual-receptionist">AI receptionist vs virtual receptionist</a>.</p>
<h2>What it can't do</h2>
<p>A good AI receptionist is honest about its limits. {brand}, for example:</p>
<ul><li>Only quotes prices you've approved, and says when a price depends on seeing the job.</li>
<li>Doesn't take card payments or deposits.</li><li>Doesn't make sales calls or call leads back; you do that.</li>
<li>Speaks English only for now.</li><li>Isn't for collecting patients' health information (it isn't HIPAA compliant).</li>
<li>Hands anything that needs judgement (a complaint, a negotiation) to your team.</li></ul>
<h2>Can AI replace a receptionist?</h2>
<p>For a business where nobody answers the phone while you're working, an AI receptionist <em>is</em> the receptionist. Where you
already have one, it covers what they can't: out of hours, lunch breaks, holidays, and the second and third call when the line is
busy. People are still better at greeting walk-ins, calming an upset customer and doing the admin. See
<a href="/compare/ai-receptionist-vs-hiring-a-receptionist">AI receptionist vs hiring a receptionist</a>.</p>
<h2>Is it worth it?</h2>
<p>It's worth it if you miss calls or chats that would have become paid work. Count your missed calls for a week and multiply by how
often a caller books and what a typical job is worth. We walk through that sum in
<a href="/blog/ai-receptionist-cost">how much an AI receptionist costs</a>.</p>
""",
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
<p>Almost always, once you count everything a hire costs: wages, employer taxes, holiday pay, benefits, recruiting, training and
cover for sick days. A person also covers only their working hours. A person brings things software can't, though, so we've
written an honest comparison: <a href="/compare/ai-receptionist-vs-hiring-a-receptionist">AI receptionist vs hiring a receptionist</a>.</p>
<h2>What does a missed call cost you?</h2>
<p>No one can give you a true figure for your business except you, but it's quick to estimate:</p>
<ol><li>Count the calls you miss in a normal week (your phone's call log shows them).</li>
<li>Estimate how many of those callers would have booked if someone had answered. Be conservative.</li>
<li>Multiply by the value of a typical job.</li></ol>
<p>For example, with made-up numbers: 6 missed calls a week, 1 in 4 would have booked, and a typical job worth $400 (or £300) is
about $600 a week of work going elsewhere. Even a fraction of that covers a monthly plan. Website visitors who leave without asking
anything are on top of this, and they're harder to count.</p>
<h2>Is there a free AI receptionist?</h2>
<p>Some tools have free tiers, usually a basic chat widget with limits on what it knows or how many conversations it takes. Check
whether a free plan answers phone calls, learns your prices and books appointments, or just collects messages. With {brand} the
setup and testing are free, so you can see exactly how it answers your customers before you pay anything.</p>
""",
    },
    "will-callers-know-its-ai": {
        "date": NEW, "topic": "start",
        "seo_title": "Will callers know they're talking to an AI?",
        "title": "Will callers know they're talking to an AI? (and do you have to tell them?)",
        "description": "Whether customers can tell they're talking to an AI receptionist, whether you have to tell them, call "
                       "recording notices, and how to make callers comfortable with it.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/ai-receptionist-emergencies-angry-callers", "blog/forward-calls-to-ai-receptionist"],
        "body": """
<p class="lead">Many callers won't notice at first: modern AI voices sound natural and answer quickly. But they should never be
misled. The approach that works best, and that the rules are heading towards, is simple: be open that it's an AI, and make it
good enough that nobody minds.</p>
<h2>Does an AI receptionist sound robotic?</h2>
<p>Not any more. Today's voices have natural rhythm and tone, and a good assistant keeps its answers short, like a person on the
phone would. What gives AI away is usually behaviour rather than the voice: long-winded answers, talking over people, or not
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
<p>Most callers want one thing: their question answered and their problem sorted. An honest assistant that does that, at 9pm on a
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
a few rings, or you're on another call, it goes to the assistant instead of voicemail. The most popular option for tradespeople.</li>
<li><strong>Every call</strong> (unconditional forwarding). The assistant answers everything and puts urgent calls through to you.
Good for busy offices and for weekends.</li>
<li><strong>After hours only.</strong> Most business phone systems can forward on a schedule: you answer in the day, the
assistant answers at night.</li></ul>
<h2>On a mobile phone</h2>
<p>Most networks accept these codes: dial them like a phone number, with the assistant's number in place of NUMBER (in the form
your network expects, often with the country code).</p>
<table class="cmp"><thead><tr><th>Forward when</th><th>Turn on</th><th>Turn off</th></tr></thead><tbody>
<tr><td>You don't answer</td><td>**61*NUMBER#</td><td>##61#</td></tr>
<tr><td>You're busy on another call</td><td>**67*NUMBER#</td><td>##67#</td></tr>
<tr><td>Your phone is off or has no signal</td><td>**62*NUMBER#</td><td>##62#</td></tr>
<tr><td>All three of the above</td><td>**004*NUMBER#</td><td>##004#</td></tr>
<tr><td>Every call</td><td>**21*NUMBER#</td><td>##21#</td></tr></tbody></table>
<p>These work on most UK networks and on GSM-based US carriers such as AT&amp;T and T-Mobile. On Verizon, dial *71 followed by the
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
<ol><li>From another phone, ring your business number and let it ring out. The assistant should answer.</li>
<li>Ask a price question and give a test name and number. Check the lead arrives by email.</li>
<li>Try an urgent problem and check it reaches you the way you expect.</li>
<li>Turn your phone off and ring again, to check the "unreachable" case.</li></ol>
<p>On the {brand} Business plan your assistant has its own UK or US number to forward to. Setting up and testing is free.</p>
""",
    },
    "ai-receptionist-emergencies-angry-callers": {
        "date": NEW, "topic": "start",
        "seo_title": "Can an AI receptionist handle emergencies?",
        "title": "Can an AI receptionist handle emergencies, angry callers and price questions?",
        "description": "How a well-built AI receptionist deals with the hard calls: emergencies, upset customers, price "
                       "questions, things it doesn't know, and callers who want a person.",
        "related": ["blog/what-is-an-ai-receptionist", "blog/will-callers-know-its-ai", "blog/after-hours-call-script"],
        "body": """
<p class="lead">Routine questions are the easy part. What business owners really want to know is what happens on the difficult
calls. Here's how a well-built AI receptionist should handle each one, and how {brand} does it.</p>
<h2>Emergencies</h2>
<p>You decide what counts as urgent in your business: water through a ceiling, no heating with a baby at home, a burning smell,
severe pain. When a caller describes one, the assistant gives only the safety steps you approve (turn off the stopcock, switch off
at the fuse box), takes the address and number, and gets it to you straight away, by putting the call through to your on-call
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

    # ---------- never miss an enquiry ----------
    "after-hours-answering-options": {
        "date": NEW, "topic": "leads",
        "seo_title": "After-hours call answering: 5 options compared",
        "title": "After-hours call answering for small businesses: 5 options compared",
        "description": "Voicemail, your mobile, an on-call rota, an answering service or an AI receptionist: five ways to answer business calls after hours, compared.",
        "related": ["blog/after-hours-call-script", "blog/forward-calls-to-ai-receptionist", "compare/ai-receptionist-vs-answering-service"],
        "body": """
<p class="lead">Customers don't stop needing you at 5pm. Evenings and weekends are when homeowners notice the leak, browse for a
new boiler, or finally get round to booking. Here are the five ways to handle those calls, with the honest pros and cons of each.</p>
<h2>1. Voicemail</h2>
<p><strong>Good:</strong> free and already set up. <strong>Bad:</strong> many callers hang up at the beep and ring the next
business; urgent problems wait until morning; you spend the first hour of the day returning calls. Fine as a last resort, poor as
your only plan. See <a href="/compare/ai-receptionist-vs-voicemail">AI receptionist vs voicemail</a>.</p>
<h2>2. Forward calls to your own mobile</h2>
<p><strong>Good:</strong> customers reach a real person who knows the business. <strong>Bad:</strong> you're never off duty, you
take calls at dinner and on holiday, and you still miss the ones that come in while you're busy or asleep.</p>
<h2>3. An on-call rota</h2>
<p><strong>Good:</strong> shares the load across the team, ideal for genuine emergencies. <strong>Bad:</strong> needs a team big
enough to rota, and on-call pay; whoever is on call still fields routine price questions at 10pm.</p>
<h2>4. A human answering service</h2>
<p><strong>Good:</strong> a person answers in your business's name. <strong>Bad:</strong> usually charged per minute or per call,
with higher rates out of hours; agents work from a script and often just take a message.</p>
<h2>5. An AI receptionist</h2>
<p><strong>Good:</strong> answers every call and website chat at any hour for a fixed monthly price, answers questions from your
own information, books the job and gets urgent calls to you. <strong>Bad:</strong> it follows your approved answers, so it hands
unusual situations to your team rather than improvising.</p>
<h2>At a glance</h2>
<table class="cmp"><thead><tr><th>Option</th><th>Cost</th><th>Answers questions</th><th>Urgent calls</th><th>Your evenings</th></tr></thead><tbody>
<tr><td>Voicemail</td><td>Free</td><td>No</td><td>Wait till morning</td><td>Free, but calls back in the morning</td></tr>
<tr><td>Your mobile</td><td>Free</td><td>Yes</td><td>Straight to you</td><td>Always on call</td></tr>
<tr><td>On-call rota</td><td>On-call pay</td><td>Yes</td><td>To whoever is on call</td><td>Shared</td></tr>
<tr><td>Answering service</td><td>Per minute or call</td><td>From a script</td><td>Passed on</td><td>Free</td></tr>
<tr><td>AI receptionist</td><td>Monthly plan</td><td>From your approved answers</td><td>Put through or alerted</td><td>Free</td></tr></tbody></table>
<h2>The combination most small businesses end up with</h2>
<p>Let the AI receptionist answer everything after hours, and only put genuine emergencies through to whoever is on call. Routine
enquiries are answered and booked while you sleep, urgent ones still reach a person, and you start the morning with a list of leads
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
quickly companies responded to web enquiries. Firms that tried to contact a lead within an hour were nearly seven times as likely
to have a meaningful conversation with the decision maker as those that waited longer, and many companies took more than a day.
The exact numbers will differ for a local business, but the direction doesn't: interest fades fast.</p>
<h2>How fast is fast enough?</h2>
<ul><li><strong>Phone calls:</strong> answered live. A call that rings out is often a customer already dialling the next number.</li>
<li><strong>Website chat:</strong> a reply within seconds. Visitors leave pages quickly.</li>
<li><strong>Contact forms and emails:</strong> within the hour in working hours, and first thing the next morning otherwise.</li></ul>
<h2>Why callers don't leave voicemails</h2>
<p>Leaving a message asks the customer to do the work and then wait, with no idea when, or whether, you'll call back. Someone with
a leak or a broken boiler would rather try another number. You rarely find out it happened, because a missed call with no message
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
<p>For a fortnight, note when each enquiry arrived and when you first replied. Most owners are surprised by the gaps, especially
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
<li>You get enquiries you can't act on because they're missing details.</li>
<li>Your contact form promises a reply "within 24 hours".</li></ul>
<h2>You probably don't if</h2>
<ul><li>Visitors almost always know exactly what they want and book online already.</li>
<li>You have someone answering live chat all day and enquiries are low.</li></ul>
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
        "date": NEW, "topic": "trades",
        "seo_title": "How roofing companies get more leads",
        "title": "How roofing companies get more leads (and stop losing the ones they already have)",
        "description": "How roofing companies get more leads: Google Business Profile, reviews, a website that answers questions, storm-season planning and never missing a call.",
        "related": ["blog/follow-up-roofing-estimates", "blog/questions-customers-ask-roofers", "industry/roofers",
                    "blog/how-fast-to-respond-to-leads"],
        "body": """
<p class="lead">Most roofing companies don't have a lead problem so much as a leak: calls that ring out while the crew is on a
roof, website visitors who leave without asking, and quotes that are never followed up. Fix those first, because they're the
cheapest leads you'll ever get. Then bring more in.</p>
<h2>1. Stop losing the leads you already get</h2>
<ul><li><strong>Answer every call.</strong> A homeowner with water coming through the ceiling rings the next roofer on Google if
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
<h2>3. Ask every happy customer for a review</h2>
<p>Reviews are what homeowners read before they call. Ask on the day the job is finished, while they're pleased, and send a direct
link so it takes them thirty seconds. Mentioning the town and the job ("new flat roof in Leeds") helps the next customer from that
area.</p>
<h2>4. Build a website that answers questions</h2>
<ul><li>A page for each main service: roof repairs, replacements, flat roofs, gutters, chimneys.</li>
<li>A page for each main town or area you cover, with real jobs you've done there, not the same text with the name swapped.</li>
<li>Honest price ranges for common jobs. Homeowners who can't find any figure often go elsewhere.</li>
<li>Answers to the questions homeowners ask: see <a href="/blog/questions-customers-ask-roofers">the ten they ask most</a>.</li></ul>
<h2>5. Plan for storm season before it arrives</h2>
<p>After a storm, calls arrive all at once, everyone wants a visit first, and the roofer who answers gets the work. Before the
season:</p>
<ul><li>Decide how you'll prioritise: active leaks and safety first, then inspections, then quotes.</li>
<li>Write what you'll tell people about waiting times, and keep it honest.</li>
<li>Make sure every call and message is answered and logged with the address and the damage, so nothing is lost in the rush.</li>
<li>If you do insurance work, say so, and explain what photos and reports you provide.</li></ul>
<p>An AI receptionist answers every caller at the same time, takes the details, and puts the urgent ones through to you, so a
storm night fills your diary instead of your voicemail.</p>
<h2>6. Follow up every quote</h2>
<p>Many roofing quotes go unanswered simply because nobody followed up. A short, friendly follow-up wins jobs you'd otherwise lose:
see <a href="/blog/follow-up-roofing-estimates">how to follow up on roofing estimates</a>.</p>
<h2>7. Spend on ads last, and track them</h2>
<p>Paid ads (including Google's Local Services Ads where they're available) can bring steady leads, but every one you pay for and
then miss is money thrown away. Fix answering and follow-up first, then ask every new customer how they found you, so you know
what's paying for itself.</p>
""",
    },
    "follow-up-roofing-estimates": {
        "date": NEW, "topic": "trades",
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
<p><strong>Day 2 call:</strong> "Hi, it's Sam from Tileford Roofing. I sent over the quote for your roof on Tuesday and wanted to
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
<p>Customers often decide in the evening, then ring or visit your website with one last question. If nobody answers, the moment can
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
and out. Every call that rings out could be a new patient booking somewhere else, or an existing one with a problem.</p>
<h2>Where practices miss calls</h2>
<ul><li>Reception is serving a patient at the desk.</li><li>The morning rush, when patients ring about same-day problems.</li>
<li>Lunch breaks and staff holidays.</li><li>Evenings and weekends, when people finally have time to book.</li></ul>
<h2>Quick fixes</h2>
<ul><li><strong>Put the answers on your website</strong>: fees for common treatments, whether you're taking new patients,
finance options, parking and opening hours. Every question answered there is a call you don't have to take.</li>
<li><strong>Give urgent calls a clear path</strong>: tell patients in pain exactly what to do and when the practice can see them.</li>
<li><strong>Offer online booking requests</strong>, so evening visitors can ask for a slot instead of ringing tomorrow.</li>
<li><strong>Set a call-back promise you can keep</strong>, like "the same morning", and keep it.</li></ul>
<h2>Where an AI receptionist helps</h2>
<p>An AI receptionist can take the practical calls and chats while your team looks after the patients in front of them: opening
hours, location and parking, whether you're taking new patients, fees from your price list, finance options, and booking or
rescheduling requests for your team to confirm. Urgent cases like severe pain or swelling are flagged and passed to your team
straight away.</p>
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
        "description": "Practical ways for hair salons, barbers and beauty businesses to answer booking requests at any hour and "
                       "reduce no-shows with deposits, reminders and clear policies.",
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
<li><strong>Explain patch tests up front</strong>, so new colour clients book the test before the appointment, not on the day.</li></ul>
<h2>Cut no-shows</h2>
<ul><li><strong>Take a deposit</strong> for long or high-value appointments, through your booking system. Clients who've paid
something turn up.</li>
<li><strong>Send reminders</strong> two days and a few hours before, by text or email. Most booking systems do this automatically.</li>
<li><strong>Make your cancellation policy clear when they book</strong>, not afterwards, and apply it consistently.</li>
<li><strong>Make rescheduling easy.</strong> Clients who can move an appointment in one message don't simply not come.</li>
<li><strong>Keep a waiting list</strong> and offer cancelled slots to the next person straight away.</li></ul>
<h2>Where {brand} fits</h2>
<p>{brand} answers your website chat and calls while you're with a client: it explains your services, prices, durations and patch
test policy, tells clients your cancellation terms, and books into your Google Calendar or takes the request for you to confirm. It
doesn't take deposits or send reminders, so keep those in your booking system; it makes sure the evening enquiry becomes a booking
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
<ul><li><strong>Fill the quiet months with servicing.</strong> Contact last year's customers in spring and autumn to book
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
simple checks they can do meanwhile: thermostat settings, the boiler pressure gauge, the breaker, a blocked filter.</p>
<h2>Answer every caller</h2>
<p>In a rush, the phone is the bottleneck. One person can take one call at a time; the rest ring out and try your competitor. An AI
receptionist answers every caller at the same time, asks your triage questions, takes the address and the error code, books
servicing into free slots and puts genuine emergencies through to your on-call engineer.</p>
<h2>Cover nights and weekends</h2>
<p>Breakdowns don't wait for Monday. Decide what's handled out of hours and by whom, and make sure routine calls are answered and
booked without waking anyone. See <a href="/blog/after-hours-answering-options">after-hours answering options</a>.</p>
<h2>After the rush</h2>
<p>Look back at what came in: how many calls, how many you missed, which questions came up again and again. Put those answers on
your website and in your assistant's answers before next season.</p>
""",
    },
}
# the order on /blog within each topic heading (TOPICS); the 404 page suggests the first three
POST_ORDER = ["what-is-an-ai-receptionist", "ai-receptionist-cost", "will-callers-know-its-ai", "forward-calls-to-ai-receptionist",
              "ai-receptionist-emergencies-angry-callers",
              "stop-missing-calls-on-the-job", "how-fast-to-respond-to-leads", "after-hours-answering-options", "after-hours-call-script",
              "does-my-website-need-a-chatbot", "add-chat-to-your-website", "website-visitors-to-booked-jobs",
              "how-roofers-get-more-leads", "follow-up-roofing-estimates", "questions-customers-ask-roofers", "hvac-seasonal-call-rush",
              "dental-practice-missed-calls", "salon-late-night-bookings-no-shows"]
TOPICS = [("start", "AI receptionists explained"), ("leads", "Never miss an enquiry"), ("trades", "For your trade")]
