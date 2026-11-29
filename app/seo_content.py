"""Words for the search pages (app/api/guides.py): one page per industry, comparison guides and blog articles.

Written to be genuinely useful to the business owner reading them, about what the product really does. No
invented statistics or customer quotes. `{brand}` is filled in with config.BRAND_NAME. Bump a page's
`updated` date when you change its words: the sitemap and IndexNow use it to tell search engines.
"""
from datetime import date

# when the home page and index pages last changed (sitemap lastmod)
HOME_UPDATED = date(2026, 11, 19)

# ---------- industries: /ai-receptionist-for-<slug> ----------

INDUSTRIES = {
    "roofers": {
        "name": "Roofers", "updated": date(2026, 11, 19),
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
        "name": "Plumbers", "updated": date(2026, 11, 19),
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
        "name": "Electricians", "updated": date(2026, 11, 19),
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
        "name": "Heating & air conditioning", "updated": date(2026, 11, 19),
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
        "name": "Dental practices", "updated": date(2026, 11, 19),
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
        "name": "Salons & beauty", "updated": date(2026, 11, 19),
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
}
COMPARE_ORDER = ["ai-receptionist-vs-answering-service", "ai-receptionist-vs-voicemail"]

# ---------- blog: /blog/<slug> ----------

POSTS = {
    "stop-missing-calls-on-the-job": {
        "date": date(2026, 11, 19),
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
        "date": date(2026, 11, 19),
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
        "date": date(2026, 11, 19),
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
        "date": date(2026, 11, 19),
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
        "date": date(2026, 11, 19),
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
}
POST_ORDER = ["stop-missing-calls-on-the-job", "after-hours-call-script", "add-chat-to-your-website",
              "questions-customers-ask-roofers", "website-visitors-to-booked-jobs"]
